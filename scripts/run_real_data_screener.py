"""
Real Data Production Screener

This script uses the actual data from your dataset to run the production screener
and generate real trading recommendations.
"""

import sys
import os
import pandas as pd
import numpy as np
import logging
import argparse
import pytz
from typing import Dict, List
from datetime import datetime, timedelta, timezone

# Add the project root to the Python path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

def ascii_safe(s: str) -> str:
    """Convert Unicode characters to ASCII-safe equivalents for Windows compatibility."""
    return (s.replace("₹", "Rs ")
             .replace("•", "-")
             .replace("✅", "[OK]")
             .replace("📈", "[UP]")
             .replace("📉", "[DN]")
             .replace("→", "->"))

from core_functionality.unified_production_screener import UnifiedProductionScreener
from core_functionality.evaluation.screener_interface import UnifiedScreenerInterface, create_unified_screener_from_args
from core_functionality.evaluation.eval_config import create_eval_config_from_args
from core_functionality.data_freshness_warnings import generate_freshness_report, suggest_data_update
from core_functionality.gap_fill import gap_fill_prices
from core_functionality.providers.yf_nse import fetch_eod as yf_fetch_eod, test_connection
from core_functionality.data_freshness import last_bar_info
from core_functionality.evaluation.window_eval import load_window_data, grade_with_volatility_bands

# --- Windows/console Unicode safety ---
def _supports_unicode_stdout() -> bool:
    enc = (sys.stdout.encoding or "").upper()
    return "UTF-8" in enc or "UTF8" in enc

def _make_stdout_utf8():
    try:
        # Python 3.7+; if console supports UTF-8 it'll "just work".
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

if not _supports_unicode_stdout():
    _make_stdout_utf8()
UNICODE_OK = _supports_unicode_stdout()

# Unicode-safe emoji fallbacks
EMOJI = {
    "check": "✅" if UNICODE_OK else "[OK]",
    "antenna": "📡" if UNICODE_OK else "[DATA]",
    "refresh": "🔄" if UNICODE_OK else "[REFRESH]",
    "zap": "⚡" if UNICODE_OK else "[LIVE]",
    "warn": "⚠️" if UNICODE_OK else "[WARN]",
    "bullet": "•" if UNICODE_OK else "-",
}

# Currency symbol
RUPEE = "₹" if UNICODE_OK else "Rs "

def refresh_symbol(sym: str, start, end):
    """Refresh symbol data using yfinance provider."""
    try:
        return yf_fetch_eod(sym, start, end)  # single, known-good fetcher
    except Exception as e:
        logger.warning("Failed to refresh %s: %s", sym, e)
        return None

# Configure logging with UTF-8 encoding
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger(__name__)

def _next_trading_close(provider, symbol: str, asof_ts: pd.Timestamp):
    """
    Return next available close after asof_ts (IST). If the next calendar day
    has no bar (weekend/holiday), keep stepping.
    """
    IST = pytz.timezone("Asia/Kolkata")
    day = (asof_ts + pd.Timedelta(days=1)).normalize()
    for _ in range(7):  # look ahead up to a week
        end = day + pd.Timedelta(hours=23, minutes=59, seconds=59)
        df = provider(symbol, day.tz_convert("UTC"), end.tz_convert("UTC"))
        if df is not None and not df.empty:
            # take last row's close
            last = df.sort_values("date").iloc[-1]["close"]
            last_dt = df.sort_values("date").iloc[-1]["date"]
            return float(last), last_dt
        day = day + pd.Timedelta(days=1)
    return None, None

def _verdict(rec: str, ret_pct: float, df=None, asof_idx=None) -> bool:
    """
    Enhanced verdict with dynamic noise bands for HOLD evaluation.
    """
    AVOID_OK_BAND = 0.20  # %
    
    if rec == "BUY":
        return ret_pct >= 0.0
    if rec == "HOLD":
        # Use dynamic noise band if data is available
        if df is not None and asof_idx is not None:
            try:
                from utils.eval_noise import calc_noise_band_pct
                band = calc_noise_band_pct(df, asof_idx, price_col="close", atr_col="atr_14",
                                         floor_bps=50, cap_bps=250, k_atr=0.35, k_stdev=1.0)
                return abs(ret_pct) <= (band * 100)  # convert to percentage
            except Exception:
                # Fallback to fixed band
                pass
        return abs(ret_pct) <= 0.5
    return ret_pct <= AVOID_OK_BAND  # Consider small upticks as 'flat' noise

def detect_breakout_within(
    df,
    asof_idx: int,
    price_col: str = "close",
    vol_col: str = "volume",
    lookback: int = 20,
    ahead: int = 5,
    eps_bps: float = 10.0,       # 10 bps = 0.10% above level
    vol_mult: float = 1.5,       # >=1.5x 20D average volume; set <=0 to ignore
) -> tuple[bool, int | None, str]:
    """
    Check if a breakout happens within 'ahead' days after 'asof_idx'.
    Breakout = close >= (1 + eps) * prior_lookback_high [AND volume thrust if enabled].
    Returns: (hit, days_to_trigger, rule_str)
    """
    import numpy as np
    
    if asof_idx <= 0 or asof_idx >= len(df) - 1:
        return (False, None, "")

    # Past window (strictly prior to as-of)
    start = max(0, asof_idx - lookback)
    past = df.iloc[start:asof_idx]
    if past.empty:
        return (False, None, "")

    level = float(past[price_col].max())
    if not np.isfinite(level) or level <= 0:
        return (False, None, "")

    eps = eps_bps / 10000.0
    threshold = level * (1.0 + eps)

    # Volume baseline from past window
    vol_baseline = None
    if vol_mult and vol_mult > 0 and vol_col in df:
        if len(past) >= 20 and np.isfinite(past[vol_col].iloc[-20:].mean()):
            vol_baseline = float(past[vol_col].iloc[-20:].mean())

    # Future window (t+1 .. t+ahead)
    future = df.iloc[asof_idx+1 : asof_idx+1+ahead]
    if future.empty:
        return (False, None, "")

    price_hit = future[price_col] >= threshold
    if vol_baseline and vol_baseline > 0:
        vol_hit = future[vol_col] >= (vol_mult * vol_baseline)
        cond = price_hit & vol_hit
        rule = f"price≥{eps_bps:.0f}bps above {lookback}D high & vol≥{vol_mult:.1f}×20D"
    else:
        cond = price_hit
        rule = f"price≥{eps_bps:.0f}bps above {lookback}D high"

    if cond.any():
        # first trigger offset (1..ahead)
        first_offset = int(np.argmax(cond.values) + 1)
        return (True, first_offset, rule)

    # Debug logging
    import logging
    logger = logging.getLogger(__name__)
    logger.debug(f"Breakout check: level={level:.2f}, threshold={threshold:.2f}, future_prices={future[price_col].tolist()}")
    logger.debug(f"Price hits: {price_hit.tolist()}, vol_baseline={vol_baseline}")

    return (False, None, "")

def detect_return_pop_within(df, asof_idx, ahead=5, price_col="close", pct=0.02):
    """
    Fallback momentum detector when volume history is incomplete.
    Returns: (hit, days_to_trigger, rule_str)
    """
    import numpy as np
    
    if asof_idx >= len(df) - 1: 
        return (False, None, "")
    base = float(df[price_col].iloc[asof_idx])
    future = df.iloc[asof_idx+1:asof_idx+1+ahead]
    if future.empty or not np.isfinite(base) or base <= 0: 
        return (False, None, "")
    rel = (future[price_col] / base) - 1.0
    if (rel >= pct).any():
        first = int(np.argmax((rel >= pct).values) + 1)
        return (True, first, f"return≥{pct*100:.1f}% within {ahead}d")
    return (False, None, "")

def grade_with_windows(
    df,
    asof_idx: int,
    rec: str,                   # AVOID/HOLD/BUY from as-of day
    horizons: list[int],
    breakout_kwargs: dict,
    allow_override: bool = True,
) -> dict:
    """
    Returns dict with: verdict ('HIT'/'MISS'), hit_horizon (None or int),
    trigger ('breakout', 'return_pop', or ''), rule (str).
    """
    # Default immediate next-day grading can remain (if you want to keep it)
    verdict = "MISS"
    hit_horizon = None
    trigger = ""
    rule = ""

    for h in sorted(horizons):
        hit, d, r = detect_breakout_within(df, asof_idx, ahead=h, **breakout_kwargs)
        if hit:
            verdict = "HIT"
            hit_horizon = h
            trigger = "breakout"
            rule = r
            break

        # Optional fallback: pure return pop if volume baseline missing
        hit2, d2, r2 = detect_return_pop_within(df, asof_idx, ahead=h, pct=0.02)
        if hit2:
            verdict = "HIT"
            hit_horizon = h
            trigger = "return_pop"
            rule = r2
            break

    # If you want to restrict overrides (e.g., only upgrade HOLD/BUY setups),
    # change allow_override logic here. As requested: mark ALL such cases as HIT.
    return {
        "verdict": verdict if allow_override else ("MISS" if rec == "AVOID" else verdict),
        "hit_horizon": hit_horizon,
        "trigger": trigger,
        "rule": rule,
    }

def save_snapshot(results: List, breadth: Dict, regime: str, asof_ts: pd.Timestamp, output_file: str = None):
    """
    Save snapshot of recommendations to JSON file.
    
    Args:
        results: List of ScreenerResult objects
        breadth: Breadth indicators
        regime: Market regime
        asof_ts: As-of timestamp
        output_file: Optional output file path
    """
    if output_file is None:
        output_file = f"out/recos-{asof_ts.strftime('%Y-%m-%d')}.json"
    
    import os
    os.makedirs(os.path.dirname(output_file), exist_ok=True)
    
    snapshot = {
        "asof_timestamp": asof_ts.isoformat(),
        "market_regime": regime,
        "breadth": breadth,
        "recommendations": []
    }
    
    for result in results:
        rec_data = {
            "symbol": result.symbol,
            "score": result.score,
            "recommendation": result.recommendation,
            "risk": result.risk,
            "price": result.price,
            "price_change_pct": result.price_change_pct,
            "freshness": result.freshness,
            "range_position": result.range_position
        }
        snapshot["recommendations"].append(rec_data)
    
    import json
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(snapshot, f, indent=2, ensure_ascii=False)
    
    logger.info(f"Saved snapshot to {output_file}")
    return output_file

def evaluate_next_day_performance(results: List, asof_ts: pd.Timestamp, horizons: list[int] = None,
                                 breakout_kwargs: dict = None, allow_override: bool = True, 
                                 regime_name: str = "NEUTRAL", regime_strength: float = 0.5,
                                 allow_any_breakout: bool = False):
    """
    Evaluate recommendations against next trading day's performance using robust windowed breakout detection.
    """
    if horizons is None:
        horizons = [1, 2, 3, 5]
    if breakout_kwargs is None:
        breakout_kwargs = {
            "lookback_high": 20,
            "eps_bps": 10.0,
            "vol_roll": 20,
            "vol_lo": 0.75,
            "vol_hi": 1.30,
            "vol_k": 3.0,
            "min_hit_score": 1.0,
            "min_hit_score_long": 0.8,
            "price_col": "close",
            "vol_col": "volume",
        }
    
    logger.info(f"\nEvaluating windowed performance for as-of {asof_ts.date()}...")
    logger.info(f"Horizons: {horizons}, Breakout params: {breakout_kwargs}")
    
    rows = []
    for r in results:
        sym = r.symbol if hasattr(r, "symbol") else r["symbol"]
        rec = r.recommendation if hasattr(r, "recommendation") else r["recommendation"]
        px0 = r.price if hasattr(r, "price") else r["price"]

        # Get next day price for display
        px1, dt1 = _next_trading_close(yf_fetch_eod, sym, asof_ts)
        if px1 is None or px0 is None:
            rows.append((sym, rec, None, None, None, "NO_DATA", None, "", ""))
            continue

        ret_pct = round((px1 / px0 - 1.0) * 100.0, 2)
        
        # Use robust window evaluator
        try:
            # Load data with sufficient history for windowed evaluation
            df, asof_idx, eff_lookback = load_window_data(
                sym, asof_ts, yf_fetch_eod, 
                lookback_high=breakout_kwargs.get("lookback_high", 20),
                vol_lookback=breakout_kwargs.get("vol_lookback", 20),
                horizons=horizons
            )
            
            if df is None or df.empty:
                rows.append((sym, rec, px0, px1, ret_pct, "NO_DATA", None, "", ""))
                continue
            
            # Use effective lookback in breakout kwargs
            breakout_kwargs_eff = breakout_kwargs.copy()
            breakout_kwargs_eff["lookback_high"] = eff_lookback
            
            # Grade with volatility-aware bands (use passed regime name and strength)
            win_grade = grade_with_volatility_bands(
                df, asof_idx, rec=rec, horizons=horizons,
                breakout_kwargs=breakout_kwargs_eff, regime_name=regime_name,
                regime_strength=regime_strength, allow_any_breakout=allow_any_breakout,
                provider_func=yf_fetch_eod, symbol=sym, asof_ts=asof_ts
            )
            
            verdict = win_grade["verdict"]
            hit_horizon = win_grade["hit_horizon"]
            trigger = win_grade["trigger"]
            rule = win_grade["rule"]
            w_vol = win_grade.get("w_vol")
            score = win_grade.get("score")
            
            logger.debug(f"{sym}: eff_lookback={eff_lookback}, verdict={verdict}, trigger={trigger}, w_vol={w_vol}, score={score}")
            
        except Exception as e:
            logger.warning(f"Windowed evaluation failed for {sym}: {e}")
            # Fallback to simple 1-day evaluation
            ok = _verdict(rec, ret_pct)
            verdict = "HIT" if ok else "MISS"
            hit_horizon = None
            trigger = ""
            rule = ""
            w_vol = None
            score = None
        
        rows.append((sym, rec, px0, px1, ret_pct, verdict, hit_horizon, trigger, rule, w_vol, score))

    # Pretty print summary
    hits = sum(1 for *_, flag, _, _, _ in rows if flag == "HIT")
    total = sum(1 for *_, flag, _, _, _ in rows if flag in ("HIT","MISS"))
    hit_rate = (hits / total * 100.0) if total else 0.0

    print(f"\n================  AS-OF {asof_ts.date()} -> WINDOWED CHECK  ================")
    print("Symbol       Rec    Px@16th   Px@17th   1D%   Window Verdict  Trigger  T(days)  Rule                    w_vol  score")
    for sym, rec, px0, px1, ret, flag, horizon, trigger, rule, w_vol, score in rows:
        if px0 is None:
            print(f"{sym:11} {rec:6}   n/a       n/a       n/a    {flag:13} {trigger:7} {horizon or '':7}  {rule:<25} {w_vol or '':5}  {score or '':5}")
        else:
            print(f"{sym:11} {rec:6}   {px0:8.2f}  {px1:8.2f}  {ret:>5}   {flag:13} {trigger:7} {horizon or '':7}  {rule:<25} {w_vol or '':5}  {score or '':5}")
    print(f"\nHit rate: {hit_rate:.1f}%  (HIT/MISS only)\n")

def load_real_data(symbols: List[str], start_date: str = "2025-09-01", end_date: str = "2025-10-10", refresh: bool = True, end_ts: pd.Timestamp = None) -> Dict[str, pd.DataFrame]:
    """
    Load real data from your dataset, respecting the asof_ts boundary to prevent look-ahead bias.
    """
    # Calculate proper date range based on end_ts
    if end_ts is not None:
        # Convert end_ts to string for comparison
        end_date_str = end_ts.strftime("%Y-%m-%d")
        # Calculate start date as 30 days before end date to ensure we have enough data
        start_ts = end_ts - pd.Timedelta(days=30)
        start_date_str = start_ts.strftime("%Y-%m-%d")
        logger.info(f"Loading data with look-ahead bias prevention: end_date clamped to {end_date_str}")
    else:
        end_date_str = end_date
        start_date_str = start_date
        
    logger.info(f"Loading real data for {len(symbols)} symbols from {start_date_str} to {end_date_str}")
    
    # Load the main prices dataset
    df = pd.read_parquet('data/prices.parquet')
    
    # Filter by date range - respect end_ts to prevent look-ahead bias
    df['date'] = pd.to_datetime(df['date'])
    df = df[(df['date'] >= start_date_str) & (df['date'] <= end_date_str)]
    
    # Filter by symbols
    df = df[df['symbol'].isin(symbols)]
    
    # Convert to the format expected by the screener
    stock_universe = {}
    
    for symbol in symbols:
        symbol_data = df[df['symbol'] == symbol].copy()
        
        # If symbol not in original dataset, fetch directly from yfinance
        if symbol_data.empty:
            logger.info(f"Symbol {symbol} not in original dataset, fetching from yfinance...")
            try:
                from core_functionality.providers.yf_nse import fetch_eod
                import pytz
                
                # Fetch data for the date range
                ist = pytz.timezone('Asia/Kolkata')
                start_ts = pd.Timestamp(start_date_str, tz=ist)
                end_ts = pd.Timestamp(end_date_str, tz=ist)
                
                yf_data = yf_fetch_eod(symbol, start_ts, end_ts)
                if yf_data is not None and not yf_data.empty:
                    # Convert to the expected format
                    symbol_data = yf_data.reset_index()
                    symbol_data['symbol'] = symbol
                    logger.info(f"Fetched {len(symbol_data)} days of data for {symbol} from yfinance")
                else:
                    logger.warning(f"Failed to fetch data for {symbol} from yfinance")
            except Exception as e:
                logger.error(f"Error fetching {symbol} from yfinance: {e}")
        
        if not symbol_data.empty:
            # Ensure we have the required columns
            required_cols = ['open', 'high', 'low', 'close', 'volume']
            if all(col in symbol_data.columns for col in required_cols):
                # Sort by date
                symbol_data = symbol_data.sort_values('date')
                
                # Create a proper DataFrame with date as index and OHLCV columns
                ohlcv_data = pd.DataFrame({
                    'open': symbol_data['open'].values,
                    'high': symbol_data['high'].values,
                    'low': symbol_data['low'].values,
                    'close': symbol_data['close'].values,
                    'volume': symbol_data['volume'].values
                }, index=symbol_data['date'].values)
                
                # Ensure index is datetime
                ohlcv_data.index = pd.to_datetime(ohlcv_data.index)
                
                # Apply gap-fill if refresh is enabled
                if refresh:
                    try:
                        logger.info(f"Refreshing data for {symbol}...")
                        # Convert to the format expected by gap_fill_prices
                        ohlcv_for_gap_fill = ohlcv_data.reset_index().rename(columns={'index': 'date'})
                        ohlcv_data_refreshed = gap_fill_prices(
                            ohlcv_for_gap_fill,
                            fetch_func=yf_fetch_eod,
                            symbol=symbol,
                            max_days=15,
                            end_ts=end_ts
                        )
                        if not ohlcv_data_refreshed.empty:
                            ohlcv_data = ohlcv_data_refreshed.set_index('date')
                            logger.info(f"Refreshed {symbol}: {len(ohlcv_data)} total bars")
                            
                            # Sanity check: warn if still stale after refresh
                            meta = last_bar_info(ohlcv_data)
                            if meta["days_lag"] > 0:
                                # Use date-based staleness check to avoid timezone drift
                                from core_functionality.market_breadth import staleness_label
                                staleness = staleness_label(meta["as_of_utc"], end_ts or pd.Timestamp.now(tz="Asia/Kolkata"))
                                if "STALE" in staleness:
                                    logger.warning(f"{symbol}: still stale after refresh ({staleness})")
                    except Exception as e:
                        logger.warning(f"Failed to refresh {symbol}: {e}")
                        logger.info(f"Using existing data for {symbol}")
                
                # Store the OHLCV data
                stock_universe[symbol] = ohlcv_data
                logger.info(f"Loaded {len(symbol_data)} days of data for {symbol}")
            else:
                logger.warning(f"Missing required columns for {symbol}: {required_cols}")
        else:
            logger.warning(f"No data found for {symbol}")
    
    return stock_universe

def create_market_data(start_date: str = "2025-09-01", end_date: str = "2025-10-10") -> pd.DataFrame:
    """
    Create market data using Nifty 50 data from your dataset.
    """
    logger.info("Creating market data from Nifty 50 stocks")
    
    # Load the main prices dataset
    df = pd.read_parquet('data/prices.parquet')
    
    # Filter by date range
    df['date'] = pd.to_datetime(df['date'])
    df = df[(df['date'] >= start_date) & (df['date'] <= end_date)]
    
    # Use a subset of major stocks as market proxy
    market_symbols = ['RELIANCE', 'TCS', 'HDFCBANK', 'ICICIBANK', 'INFY', 'SBIN', 
                     'HINDUNILVR', 'ITC', 'BHARTIARTL', 'KOTAKBANK']
    
    market_df = df[df['symbol'].isin(market_symbols)].copy()
    
    # Calculate market-wide metrics
    market_data = []
    for date in market_df['date'].unique():
        date_data = market_df[market_df['date'] == date]
        
        # Calculate advances/declines (simplified)
        advances = len(date_data[date_data['close'] > date_data['open']])
        declines = len(date_data[date_data['close'] < date_data['open']])
        total_issues = len(date_data)
        
        # Calculate average close price as market proxy
        avg_close = date_data['close'].mean()
        
        market_data.append({
            'date': date,
            'close': avg_close,
            'advances': advances,
            'declines': declines,
            'total_issues': total_issues
        })
    
    market_df = pd.DataFrame(market_data)
    market_df = market_df.set_index('date')
    
    logger.info(f"Created market data with {len(market_df)} days")
    return market_df

def create_production_config() -> Dict:
    """
    Create production configuration for the screener.
    """
    return {
        "screener_weights": {
            "market_regime": 0.25,      # Market context is crucial
            "vcp_pattern": 0.20,        # VCP patterns are high-probability
            "relative_strength": 0.20,   # RS is key for momentum
            "timeframe_confirmation": 0.15,  # Multi-timeframe alignment
            "technical_indicators": 0.10,    # Technical confirmation
            "chart_patterns": 0.10      # Pattern recognition
        },
        "risk_thresholds": {
            "min_score": 60.0,          # Minimum score for consideration
            "high_risk_max_position": 0.1,  # Max position in high-risk regime
            "medium_risk_max_position": 0.3,  # Max position in medium-risk regime
            "low_risk_max_position": 0.5   # Max position in low-risk regime
        },
        "market_regime": {
            "breadth_thresholds": {
                "breadth_thrust_min": 0.65,
                "advance_decline_min": 0.55,
                "volume_thrust_min": 1.5,
                "regime_lookback": 20
            }
        },
        "vcp_pattern": {
            "parameters": {
                "trend_ma_long": 150,
                "trend_ma_medium": 200,
                "min_pullbacks": 2,
                "max_pullbacks": 4,
                "min_contraction": 0.6,
                "volume_dryup_threshold": 0.5,
                "breakout_volume_threshold": 1.5,
                "tight_range_threshold": 0.15
            }
        },
        "rsrs": {
            "lookback": 20,
            "min_correlation": 0.5
        }
    }

def load_all_symbols() -> List[str]:
    """Load all available symbols from the dataset."""
    try:
        # Load the comprehensive returns data to get all symbols
        df = pd.read_parquet("data/comprehensive_returns.parquet")
        symbols = sorted(df['symbol'].unique().tolist())
        logger.info(f"Found {len(symbols)} symbols in dataset")
        return symbols
    except Exception as e:
        logger.error(f"Failed to load symbols: {e}")
        # Fallback to the original hardcoded list
        return ['RELIANCE', 'TCS', 'HDFCBANK', 'ICICIBANK', 'INFY', 'SBIN', 
                'HINDUNILVR', 'ITC', 'BHARTIARTL', 'KOTAKBANK', 'ASIANPAINT']

def run_real_data_screener(asof_ts: pd.Timestamp = None, snapshot_file: str = None, eval_next_day: bool = False,
                          horizons: list[int] = None, symbols: List[str] = None, max_symbols: int = None,
                          breakout_kwargs: dict = None, allow_override: bool = True):
    """
    Run the production screener with real data.
    """
    logger.info("Starting Real Data Production Screener...")
    
    # Load symbols - use provided symbols or load all available
    if symbols is None:
        symbols = load_all_symbols()
        logger.info(f"Analyzing {len(symbols)} symbols from the full universe")
    else:
        logger.info(f"Analyzing {len(symbols)} specified symbols: {symbols}")
    
    # Limit symbols if max_symbols is specified
    if max_symbols is not None and len(symbols) > max_symbols:
        symbols = symbols[:max_symbols]
        logger.info(f"Limited to first {max_symbols} symbols for testing")
    
    # Set default asof_ts if not provided
    if asof_ts is None:
        IST = pytz.timezone("Asia/Kolkata")
        asof_ts = pd.Timestamp.now(tz=IST)
    
    # Load real data with refresh enabled, clamped to asof_ts
    stock_universe = load_real_data(symbols, refresh=True, end_ts=asof_ts)
    
    # Build universe DataFrame for breadth computation
    from core_functionality.market_breadth import build_universe_df, compute_simple_breadth
    
    # Convert stock_universe to the format expected by build_universe_df
    data_by_symbol = {}
    for symbol, df in stock_universe.items():
        if df is not None and not df.empty:
            # Ensure we have a 'date' column
            if isinstance(df.index, pd.DatetimeIndex):
                df_copy = df.reset_index()
                if 'index' in df_copy.columns:
                    df_copy = df_copy.rename(columns={'index': 'date'})
            else:
                df_copy = df.copy()
            data_by_symbol[symbol] = df_copy
    
    universe_df = build_universe_df(data_by_symbol, asof_ts)
    logger.info(f"Built universe DataFrame with {len(universe_df)} rows for {len(data_by_symbol)} symbols")
    
    # Compute breadth indicators
    breadth = compute_simple_breadth(universe_df, asof_ts)
    logger.info(f"Computed breadth: {breadth}")
    
    market_data = create_market_data()
    
    # Create configuration
    config = create_production_config()
    
    # Initialize screener with breadth and universe data
    screener = UnifiedProductionScreener(config, breadth=breadth, universe_df=universe_df, asof_ts=asof_ts)
    
    # Run screening
    logger.info("Running screening analysis...")
    results = []
    
    for symbol, stock_data in stock_universe.items():
        try:
            logger.info(f"Analyzing {symbol}...")
            
            # Analyze individual stock
            analysis_result = screener.analyze_stock(symbol, stock_data, market_data)
            
            if analysis_result:
                results.append(analysis_result)
                
                # Use ASCII-safe price display to avoid Unicode issues
                price_display = f"Rs {getattr(analysis_result, 'price', getattr(analysis_result, 'current_price', 0)):.2f}"
                price_change = getattr(analysis_result, 'price_change_pct', 0)
                if price_change > 0:
                    price_display += f" (+{price_change:.1f}%)"
                elif price_change < 0:
                    price_display += f" ({price_change:.1f}%)"
                
                freshness = getattr(analysis_result, 'freshness', 'UNKNOWN')
                price_label = getattr(analysis_result, 'price_label', 'last close')
                range_pos = getattr(analysis_result, 'range_position', '')
                
                price_display += f" - {range_pos}" if range_pos else ""
                price_display += f" | {price_label} - {freshness}"
                
                logger.info(f"{symbol}: Score = {getattr(analysis_result, 'score', analysis_result['score']):.1f}, "
                           f"Recommendation = {getattr(analysis_result, 'recommendation', analysis_result['recommendation'])}, "
                           f"Price = {price_display}")
            else:
                logger.warning(f"Failed to analyze {symbol}")
                
        except Exception as e:
            logger.error(f"Error analyzing {symbol}: {e}")
    
    # Apply regime-aware scoring if we have results
    if results:
        logger.info("Applying regime-aware scoring...")
        # Get the actual regime detected by the screener
        if hasattr(screener, 'market_regime') and hasattr(screener.market_regime, 'label'):
            current_regime = screener.market_regime.label
        else:
            current_regime = "neutral"
        results = screener.apply_regime_scoring(results, current_regime)
        logger.info(f"Applied {current_regime.lower()} regime scoring to {len(results)} stocks")
    
    # Sort results by score
    results.sort(key=lambda x: getattr(x, "score", x["score"]), reverse=True)
    
    # Display results
    logger.info("\n" + "="*60)
    logger.info("PRODUCTION SCREENER RESULTS")
    logger.info("="*60)
    
    if results:
        logger.info(f"Successfully analyzed {len(results)} stocks")
        logger.info(f"Average score: {np.mean([getattr(r, 'score', r['score']) for r in results]):.1f}")
        
        # Show top picks
        logger.info("\nTOP PICKS:")
        for i, result in enumerate(results[:10], 1):
            score = getattr(result, "score", result["score"])
            symbol = getattr(result, "symbol", result["symbol"])
            reco = getattr(result, "recommendation", result["recommendation"])
            risk = getattr(result, "risk", result["risk"])
            
            # Use new freshness-aware fields
            price = getattr(result, "price", getattr(result, "current_price", 0))
            price_change = getattr(result, "price_change_pct", 0)
            freshness = getattr(result, "freshness", "UNKNOWN")
            price_label = getattr(result, "price_label", "last close")
            range_pos = getattr(result, "range_position", "")
            
            price_str = f"Rs {price:.2f}"
            if price_change > 0:
                price_str += f" (+{price_change:.1f}%)"
            elif price_change < 0:
                price_str += f" ({price_change:.1f}%)"
            
            price_str += f" - {range_pos}" if range_pos else ""
            price_str += f" | {freshness}"
            
            logger.info(f"{i:2d}. {symbol:<12} | Score: {score:5.1f} | {reco} | {risk} | {price_str}")
        
        # Show buy recommendations
        buy_recommendations = [r for r in results if getattr(r, 'recommendation', r['recommendation']) == 'BUY']
        if buy_recommendations:
            logger.info(f"\nBUY RECOMMENDATIONS ({len(buy_recommendations)} stocks):")
            for rec in buy_recommendations:
                symbol = getattr(rec, "symbol", rec["symbol"])
                score = getattr(rec, "score", rec["score"])
                current_price = getattr(rec, "current_price", 0)
                price_change = getattr(rec, "price_change_pct", 0)
                
                price_str = f"₹{current_price:.2f}"
                if price_change > 0:
                    price_str += f" (+{price_change:.1f}%)"
                elif price_change < 0:
                    price_str += f" ({price_change:.1f}%)"
                
                logger.info(f"  {symbol:<12} | Score: {score:5.1f} | {price_str}")
        else:
            logger.info("\nNo BUY recommendations at this time.")
            
    else:
        logger.warning("No successful analyses completed.")
    
    # Evaluate next-day performance if requested
    if eval_next_day and results:
        # Use passed parameters or defaults
        if breakout_kwargs is None:
            breakout_kwargs = {
                "lookback": 20,
                "eps_bps": 10.0,
                "vol_mult": 1.5,
                "price_col": "close",
                "vol_col": "volume",
            }
        
        if horizons is None:
            horizons = [1, 2, 3, 5]
        
        # Get regime name and strength from screener
        regime_name = "NEUTRAL"  # Default
        regime_strength = 0.5  # Default
        if hasattr(screener, 'market_regime') and hasattr(screener.market_regime, 'label'):
            regime_name = screener.market_regime.label.upper()
            # Try to get strength from the regime info
            if hasattr(screener.market_regime, 'strength'):
                regime_strength = screener.market_regime.strength
            elif hasattr(screener, '_last_regime_info'):
                regime_strength = screener._last_regime_info.get('strength', 0.5)
        
        evaluate_next_day_performance(
            results, asof_ts, 
            horizons=horizons,
            breakout_kwargs=breakout_kwargs,
            allow_override=allow_override,
            regime_name=regime_name,
            regime_strength=regime_strength,
            allow_any_breakout=getattr(args, 'eval_allow_any_breakout', False)
        )
    
    return results

if __name__ == "__main__":
    # Parse command line arguments
    parser = argparse.ArgumentParser(description="Run production screener with optional time-travel evaluation")
    parser.add_argument("--asof", type=str, default=None,
        help="As-of date in YYYY-MM-DD (interpreted as EOD IST). If omitted, use 'now'.")
    parser.add_argument("--eval-next-day", action="store_true",
        help="After producing as-of recommendations, evaluate against next trading day's close.")
    parser.add_argument("--snapshot", type=str, default=None,
        help="Save snapshot to specified JSON file (e.g., out/recos-2025-10-16.json)")
    parser.add_argument("--no-unicode", action="store_true",
        help="ASCII-only logs (disable Unicode emojis)")
    
    # Windowed evaluation flags
    parser.add_argument("--eval-horizons", type=str, default="1,2,3,5",
        help="Comma-separated ahead-day horizons to grade hits over (e.g., 1,2,3,5)")
    parser.add_argument("--breakout-lookback", type=int, default=20,
        help="Lookback window (days) for pre-breakout high level")
    parser.add_argument("--breakout-eps-bps", type=float, default=10.0,
        help="Price buffer in basis points above the breakout level (e.g., 10 bps = 0.10%)")
    parser.add_argument("--breakout-vol-lo", type=float, default=0.75,
        help="Lower bound for volume weight multiplier")
    parser.add_argument("--breakout-vol-hi", type=float, default=1.30,
        help="Upper bound for volume weight multiplier")
    parser.add_argument("--breakout-vol-k", type=float, default=3.0,
        help="Steepness parameter for sigmoid volume weighting")
    parser.add_argument("--breakout-min-score", type=float, default=1.0,
        help="Minimum breakout score for T+1/T+2 horizons")
    parser.add_argument("--breakout-min-score-long", type=float, default=0.8,
        help="Minimum breakout score for T+3/T+5 horizons")
    parser.add_argument("--symbols", type=str, nargs="+", default=None,
        help="Specific symbols to analyze (default: all available symbols)")
    parser.add_argument("--max-symbols", type=int, default=None,
        help="Maximum number of symbols to analyze (for testing)")
    parser.add_argument("--eval-allow-any-breakout", action="store_true",
        help="Count any upside breakout inside the window as HIT, regardless of recommendation type")
    parser.add_argument("--grade-breakout-overrides", action="store_true",
        help="If set, any breakout within the horizon counts as HIT regardless of original recommendation")
    args = parser.parse_args()
    
    # Parse horizons
    horizons = sorted({int(x) for x in args.eval_horizons.split(",") if x.strip()})
    
    # Override Unicode support if requested
    if args.no_unicode:
        UNICODE_OK = False
        # Update emoji dictionary
        EMOJI.update({
            "check": "[OK]",
            "antenna": "[DATA]",
            "refresh": "[REFRESH]",
            "zap": "[LIVE]",
            "warn": "[WARN]",
            "bullet": "-",
        })
        RUPEE = "Rs "
    
    # Compute asof_ts in IST (no look-ahead beyond this)
    IST = pytz.timezone("Asia/Kolkata")
    if args.asof:
        # end-of-day 23:59:59.999 on the chosen date in IST
        asof_ts = IST.localize(pd.Timestamp(args.asof) + pd.Timedelta(hours=23, minutes=59, seconds=59, milliseconds=999))
        logger.info(f"Running screener as-of: {asof_ts.strftime('%Y-%m-%d %H:%M:%S %Z')}")
    else:
        # live mode: now()
        asof_ts = pd.Timestamp.now(tz=IST)
        logger.info(f"Running screener live mode: {asof_ts.strftime('%Y-%m-%d %H:%M:%S %Z')}")
    
    try:
        results = run_real_data_screener(
            asof_ts=asof_ts, 
            snapshot_file=args.snapshot, 
            eval_next_day=args.eval_next_day,
            horizons=horizons,
            symbols=args.symbols,
            max_symbols=args.max_symbols,
            breakout_kwargs={
                "lookback_high": args.breakout_lookback,
                "eps_bps": args.breakout_eps_bps,
                "vol_roll": 20,
                "vol_lo": args.breakout_vol_lo,
                "vol_hi": args.breakout_vol_hi,
                "vol_k": args.breakout_vol_k,
                "min_hit_score": args.breakout_min_score,
                "min_hit_score_long": args.breakout_min_score_long,
                "price_col": "close",
                "vol_col": "volume",
            },
            allow_override=args.grade_breakout_overrides
        )
        logger.info("\nReal data screener completed successfully!")
        
        # Generate freshness report
        logger.info("\n" + generate_freshness_report(results))
        
        # Suggest data update if needed
        stale_symbols = [getattr(r, "symbol", r["symbol"]) for r in results 
                        if getattr(r, "freshness", "UNKNOWN") == "STALE"]
        if stale_symbols:
            logger.info("\n" + suggest_data_update(stale_symbols, 7))  # 7 days behind
        
        if results:
            logger.info(f"\nSummary: {len(results)} stocks analyzed")
            buy_count = len([r for r in results if getattr(r, 'recommendation', r['recommendation']) == 'BUY'])
            logger.info(f"Buy recommendations: {buy_count}")
            
    except Exception as e:
        logger.error(f"Screener failed: {e}")
        import traceback
        traceback.print_exc()
