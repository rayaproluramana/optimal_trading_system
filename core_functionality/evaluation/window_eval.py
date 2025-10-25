# core_functionality/evaluation/window_eval.py
import pandas as pd
import numpy as np
import pytz
from typing import Tuple, List, Dict, Any
import logging

logger = logging.getLogger(__name__)

# Import unified evaluation modules
from core_functionality.evaluation.eval_config import EvaluationConfig
from core_functionality.evaluation.hit_rules import judge_recommendation
from core_functionality.evaluation.soft_volume import (
    volume_weight, decay_w_vol, breakout_score, breakdown_score, 
    horizon_noise_band
)
from core_functionality.evaluation.soft_volume import compute_atr_pct
from utils.eval_noise import calc_noise_band_pct

# Functions moved to unified modules - using imports above

def _eff_lookback(asof_idx, want):
    """Shrink to available bars up to as-of (inclusive)."""
    return int(max(3, min(want, asof_idx + 1)))

def _ref_hi(closes, asof_idx, lookback_high):
    """Get reference high with graceful lookback shrink."""
    L = _eff_lookback(asof_idx, lookback_high)
    lo = max(0, asof_idx - L + 1)
    return float(np.nanmax(closes[lo:asof_idx+1]))

def _ref_lo(closes, asof_idx, lookback_low):
    """Get reference low with graceful lookback shrink."""
    L = _eff_lookback(asof_idx, lookback_low)
    lo = max(0, asof_idx - L + 1)
    return float(np.nanmin(closes[lo:asof_idx+1]))

# Functions moved to unified modules - using imports above

def scan_window_for_trigger(
    closes, vols, asof_idx, h,
    lookback_high=20, lookback_low=20,
    eps_bps=10.0, vol_roll=20,
    min_hit_score_short=0.95, min_hit_score_long=0.80,
    mode="directional",   # "directional" | "any_breakout"
    rec_type="HOLD"       # "HOLD" | "AVOID" | "BUY"
):
    """
    Scan each day inside the window for breakout/breakdown triggers.
    
    Returns: hit(bool), reason(str), t(int or None), w_vol(float or None), score(float or None)
    """
    n = len(closes)
    ref_hi = _ref_hi(closes, asof_idx, lookback_high)
    ref_lo = _ref_lo(closes, asof_idx, lookback_low)
    v_ma = float(np.nanmean(vols[max(0, asof_idx - vol_roll + 1):asof_idx+1]))
    min_score = min_hit_score_short if h <= 2 else min_hit_score_long

    for d in range(1, h+1):
        i = asof_idx + d
        if i >= n: 
            break
        w_raw = volume_weight(vols[i], v_ma)
        w_d = decay_w_vol(w_raw, d)

        # Upside breakout
        s_up = breakout_score(ref_hi, closes[i], eps_bps=eps_bps, w_vol=w_d)
        # Downside breakdown
        s_dn = breakdown_score(ref_lo, closes[i], eps_bps=eps_bps, w_vol=w_d)

        if mode == "any_breakout":
            # Count ANY upside breakout as HIT regardless of rec_type
            if s_up >= min_score:
                return True, f"BO@T={d}", d, round(w_d,3), round(s_up,3)

        # Directional logic
        if rec_type in ("HOLD","BUY"):
            if s_up >= min_score:
                return True, f"BO@T={d}", d, round(w_d,3), round(s_up,3)
        if rec_type == "AVOID":
            if s_dn >= min_score:
                return True, f"DD@T={d}", d, round(w_d,3), round(s_dn,3)

    return False, "", None, None, None

def _compute_prebars_needed(lookback_high=20, vol_lookback=20, horizons=(1,2,3,5)):
    """Calculate minimum bars needed before as-of date for robust evaluation."""
    return lookback_high + vol_lookback + max(horizons) + 5  # safety cushion

def load_window_data(symbol: str, asof_ts: pd.Timestamp, provider_func, 
                    lookback_high=20, vol_lookback=20, horizons=(1,2,3,5)) -> Tuple[pd.DataFrame, int, int]:
    """
    Load data with enough history for windowed evaluation.
    
    Args:
        provider_func: Function that takes (symbol, start, end) and returns DataFrame
    
    Returns:
        df: DataFrame with price data
        asof_idx: Index of the as-of bar
        eff_lookback: Effective lookback (may be reduced if insufficient data)
    """
    prebars = _compute_prebars_needed(lookback_high, vol_lookback, horizons)
    # fetch more calendar days than bars (holidays/weekends)
    cal_days = int(prebars * 3)  # 3x cushion
    start = asof_ts.tz_convert("Asia/Kolkata") - pd.Timedelta(days=cal_days)
    
    # Fetch data clamped to asof to avoid look-ahead bias
    df = provider_func(symbol, start, asof_ts)
    df = df.sort_values("date")
    
    # Locate asof index
    if "date" in df.columns:
        asof_mask = df["date"] <= asof_ts
        if asof_mask.any():
            asof_idx = df[asof_mask].index[-1]
        else:
            asof_idx = len(df) - 1
    else:
        asof_idx = len(df) - 1

    available = asof_idx + 1
    eff_lookback = min(lookback_high, max(10, available - max(horizons) - 5))
    
    logger.debug(f"{symbol}: loaded {len(df)} bars, asof_idx={asof_idx}, eff_lookback={eff_lookback}")
    
    return df, asof_idx, eff_lookback

def breakout_within_window(df: pd.DataFrame, asof_idx: int, horizons=(1,2,3,5),
                          price_col="close", vol_col="volume",
                          lookback_high=20, eps_bps=10.0, vol_mult=1.3, vol_lookback=20) -> List[Tuple[int, str, str]]:
    """
    Check for breakouts within the specified horizons.
    
    Returns:
        List of (days_to_trigger, trigger_type, rule_description)
    """
    eps = eps_bps / 10000.0
    wins = []
    
    for h in horizons:
        if asof_idx + h >= len(df): 
            continue
            
        # High-before-window, exclude as-of bar
        lb_start = max(0, asof_idx - lookback_high)
        ref = df[price_col].iloc[lb_start:asof_idx].max()
        px = float(df[price_col].iloc[asof_idx + h])
        brk_ok = (np.isfinite(ref) and np.isfinite(px) and px >= ref * (1.0 + eps))

        vol_ok = True
        if vol_col in df:
            sub = df[vol_col].iloc[max(0, asof_idx - vol_lookback):asof_idx]
            vavg = float(sub.mean()) if len(sub) else np.nan
            v = float(df[vol_col].iloc[asof_idx + h])
            if np.isfinite(vavg) and vavg > 0:
                vol_ok = (v >= vol_mult * vavg)
            else:
                vol_ok = True  # no penalization if avg missing

        if brk_ok and vol_ok:
            wins.append((h, "BO", f"BO{lookback_high}D+{int(eps_bps)}bps"))
            
    return wins  # list of (T, 'BO', 'rule')

def grade_with_volatility_bands(df: pd.DataFrame, asof_idx: int, rec: str, 
                               horizons=(1,2,3,5), breakout_kwargs: Dict[str, Any] = None,
                               regime_name: str = "NEUTRAL", allow_any_breakout: bool = False,
                               provider_func=None, symbol: str = None, asof_ts: pd.Timestamp = None,
                               regime_strength: float = 0.5, config: EvaluationConfig = None) -> Dict[str, Any]:
    """
    Grade recommendation with regime-aware asymmetric bands and multi-day breakout scanning.
    
    Args:
        provider_func: Function to fetch future data (e.g., yf_fetch_eod)
        symbol: Symbol to fetch future data for
        asof_ts: As-of timestamp for fetching future data
    
    Returns:
        Dict with verdict, hit_horizon, trigger, rule, w_vol, score
    """
    if breakout_kwargs is None:
        breakout_kwargs = {}

    price_col = breakout_kwargs.get("price_col", "close")
    vol_col = breakout_kwargs.get("vol_col", "volume")
    lookback_high = breakout_kwargs.get("lookback_high", 20)
    eps_bps = breakout_kwargs.get("eps_bps", 10.0)
    vol_roll = breakout_kwargs.get("vol_roll", 20)
    min_hit_score_short = breakout_kwargs.get("min_hit_score", 0.95)  # Easier than 1.0
    min_hit_score_long = breakout_kwargs.get("min_hit_score_long", 0.80)

    # Default verdict
    verdict = "MISS"
    hit_horizon = None
    trigger = ""
    rule = ""
    final_w_vol = None
    final_score = None

    # Calculate ATR for noise bands
    atr_pct = 0.01  # Default 1%
    try:
        # Use our improved ATR computation
        if 'high' in df and 'low' in df:
            atr_pct = compute_atr_pct(df['high'].values, df['low'].values, 
                                     df[price_col].values, asof_idx)
        else:
            # Fallback to existing method
            from utils.eval_noise import calc_noise_band_pct
            atr_pct = calc_noise_band_pct(df, asof_idx, price_col=price_col, atr_col="atr_14",
                                           floor_bps=50, cap_bps=250, k_atr=0.35, k_stdev=1.0)
    except Exception as e:
        logger.debug(f"Could not calculate dynamic noise band: {e}. Using default ATR pct.")

    # Convert DataFrame to numpy arrays for efficient scanning
    closes = df[price_col].values
    vols = df[vol_col].values if vol_col in df else np.ones(len(df))

    # Check each horizon
    for h in sorted(horizons):
        idx = asof_idx + h
        px0 = float(df[price_col].iloc[asof_idx])
        
        # Get future price - either from loaded data or fetch it
        if idx < len(df):
            px_h = float(df[price_col].iloc[idx])
        elif provider_func and symbol and asof_ts is not None:
            # Fetch future data
            try:
                from scripts.run_real_data_screener import _next_trading_close
                px_h, dt_h = _next_trading_close(provider_func, symbol, asof_ts)
                if px_h is None:
                    continue  # Skip if we can't get future data
            except Exception as e:
                logger.debug(f"Failed to fetch future data for T+{h}: {e}")
                continue
        else:
            continue  # Skip if no future data available

        # Calculate return for this horizon
        ret_h = (px_h / px0) - 1.0
        
        # Return sanity check (per horizon)
        if h == 1 and abs(ret_h) > 0.20:  # >20% in a day
            logger.warning(f"[SANITY] {symbol} T+{h} ret={ret_h:.4%} looks suspicious (splits/percent-scaling?).")
        
        # Percent duplication guard
        if ret_h > 1.0 and ret_h < 100.0:
            logger.warning(f"[SANITY] {symbol} ret={ret_h:.4%} looks like percent; dividing by 100")
            ret_h /= 100.0

        # Normalize rec_type
        rec_type_norm = (rec or "").strip().upper()

        # Calculate breakout scores for this horizon
        breakout_up_score = 0.0
        breakout_dn_score = 0.0
        w_vol = 1.0
        
        # Check for breakout/breakdown within window
        mode = "any_breakout" if allow_any_breakout else "directional"
        hit, reason, t, wv, sc = scan_window_for_trigger(
            closes, vols, asof_idx, h,
            lookback_high=lookback_high, lookback_low=lookback_high,
            eps_bps=eps_bps, vol_roll=vol_roll,
            min_hit_score_short=min_hit_score_short,
            min_hit_score_long=min_hit_score_long,
            mode=mode,
            rec_type=rec_type_norm
        )

        if hit:
            verdict = "HIT"
            hit_horizon = h
            trigger = reason.split("@")[0] if "@" in reason else reason
            rule = reason
            final_w_vol = wv
            final_score = sc
            break  # Take first hit

        # Use unified hit rules for evaluation
        hit, reason = judge_recommendation(
            ret_h=ret_h,
            atr_pct=atr_pct,
            horizon=h,
            rec_type=rec_type_norm,
            regime_name=regime_name,
            regime_strength=regime_strength,
            breakout_up_score=breakout_up_score,
            breakout_dn_score=breakout_dn_score,
            min_hit_score=min_hit_score_short if h <= 2 else min_hit_score_long,
            min_hit_score_long=min_hit_score_long,
            min_hold_upside_frac=config.eval.min_hold_upside_frac if config else 0.25,
            allow_any_breakout=allow_any_breakout
        )

        if hit:
            verdict = "HIT"
            hit_horizon = h
            trigger = "RETURN_BASED"
            rule = reason
            final_w_vol = w_vol
            final_score = 0.0
            break

        # Debug logging for ADANIPOWER
        if symbol == "ADANIPOWER" and h in (1, 2, 5):
            logger.info(f"[DBG] {symbol} T+{h} ret={ret_h:.4%} rec={rec_type_norm} "
                       f"regime={regime_name}({regime_strength:.2f}) "
                       f"atr_pct={atr_pct:.4%} band={horizon_noise_band(atr_pct,h):.4%} "
                       f"hit={hit} reason={reason}")

    return {
        "verdict": verdict,
        "hit_horizon": hit_horizon,
        "trigger": trigger,
        "rule": rule,
        "w_vol": final_w_vol,
        "score": final_score,
    }
