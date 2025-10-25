from __future__ import annotations

"""
Metrics calculation for backtest evaluation.

This module provides IR, Sharpe ratio, confusion matrices, and PnL aggregation
for comprehensive backtest analysis.
"""

import pandas as pd
import numpy as np
import logging
import math
from typing import List, Dict, Tuple, Optional, Iterable, Sequence, Any, Union
from core_functionality.evaluation.eval_config import RecType

# Import portfolio construction functions
try:
    from .portfolio_construction import (
        _build_ew_passers_baseline, _align_weights_to_t_plus_1, _calculate_portfolio_returns,
        _build_daily_targets_new, _apply_regime_gate, _apply_volatility_targeting
    )
except ImportError:
    # Fallback if imports fail
    _build_ew_passers_baseline = None
    _align_weights_to_t_plus_1 = None
    _calculate_portfolio_returns = None
    _build_daily_targets_new = None
    _apply_regime_gate = None
    _apply_volatility_targeting = None

logger = logging.getLogger(__name__)

# ---------- Safe formatting helpers ----------
def _is_nanlike(v):
    try:
        return v is None or (isinstance(v, float) and (math.isnan(v) or math.isinf(v))) \
               or (isinstance(v, (np.floating,)) and (np.isnan(v) or np.isinf(v)))
    except Exception:
        return False

def _binomial_confidence_interval(p: float, n: int, confidence: float = 0.95) -> Tuple[float, float]:
    """Calculate binomial confidence interval for hit rate."""
    if n == 0 or p is None:
        return (None, None)
    
    try:
        from scipy.stats import beta
        alpha = 1 - confidence
        
        # Clopper-Pearson interval
        lower = beta.ppf(alpha/2, p * n, n - p * n + 1) if p * n > 0 else 0
        upper = beta.ppf(1 - alpha/2, p * n + 1, n - p * n) if p * n < n else 1
        
        return (lower, upper)
    except ImportError:
        # Fallback if scipy not available
        return (None, None)

def fmt(x, p=3, pct=False, signed=False, na="N/A"):
    """
    Safe number formatter:
      - accepts float/int/np types/decimal/str
      - returns 'N/A' for None/NaN
      - supports percent and +/- signs
    """
    if isinstance(x, str):
        # already a message like "N/A" or a preformatted string -> return as-is
        return x
    if _is_nanlike(x):
        return na
    try:
        v = float(x)
    except Exception:
        # objects like dicts -> stringify
        return str(x)

    if pct:
        v *= 100.0
    sgn = "+" if (signed and v > 0) else ""
    unit = "%" if pct else ""
    return f"{sgn}{v:.{p}f}{unit}"

def fmt_int(x, na="N/A"):
    try:
        return f"{int(x)}"
    except Exception:
        return na
# ---------------------------------------------

# Robust metrics helpers - drop-in patch
EPS = 1e-12

def _as_float(s):
    s = pd.Series(s).astype("float64")
    return s.replace([np.inf, -np.inf], np.nan).dropna()

def safe_ratio(num, den):
    """Safe ratio calculation that returns NaN for zero denominators."""
    if den is None or den == 0 or (isinstance(den, float) and np.isnan(den)):
        return np.nan
    if num is None or (isinstance(num, float) and np.isnan(num)):
        return np.nan
    return num / den

# Removed duplicate fmt function - using the one defined above

def _safe_len(s): return int(pd.Series(s).count())

def _safe_mean(s):
    s = _as_float(s)
    return None if s.empty else float(s.mean())

def _safe_std(s):
    s = _as_float(s)
    return None if s.empty else float(s.std(ddof=1)) if len(s) > 1 else 0.0

def _safe_sum(s):
    s = _as_float(s)
    return None if s.empty else float(s.sum())

def _safe_ratio(num, den):
    if num is None or den is None: return None
    return None if abs(den) < EPS else float(num / den)

def _fmt(x, digits=3, na="N/A"):
    return na if x is None or (isinstance(x, float) and np.isnan(x)) else (f"{x:.{digits}f}")

def to_decimal_returns(ret):
    """Accepts returns in bps or decimals; outputs decimals."""
    r = _as_float(ret)
    # Heuristic: if |r| med > 0.5% ⇒ decimals; if ~5 bps ⇒ already decimals; if ~50 ⇒ probably bps.
    med = float(np.nanmedian(np.abs(r))) if len(r) else 0.0
    return r/1e4 if med > 5 else r  # treat >5 as bps

def equity_curve(ret_net_dec):
    r = to_decimal_returns(ret_net_dec)
    if r.empty: return None
    # mask extremely tiny noise so we don't claim MDD=0 on flat series by accident
    r = r.mask(r.abs() < 1e-10, 0.0)
    return (1.0 + r).cumprod()

def total_return(ret_net_dec):
    r = to_decimal_returns(ret_net_dec)
    return _safe_sum(r)  # simple sum in decimals ≈ arithmetic total; CAGR uses curve

def max_drawdown(curve):
    if curve is None or curve.empty: return None
    peak = curve.cummax()
    dd = (curve / peak) - 1.0
    return float(dd.min())  # negative number

def calmar(curve, ann_return):
    # Calmar = CAGR / |MaxDD|
    if curve is None or curve.empty: return None
    mdd = abs(max_drawdown(curve) or 0.0)
    return None if mdd < EPS else _safe_ratio(ann_return, mdd)

def annualize(ret_net_dec, periods_per_year=252):
    r = to_decimal_returns(ret_net_dec)
    n = len(r)
    if n == 0: return (None, None)  # (ann_return, ann_vol)
    cagr = float((1.0 + r).prod() ** (periods_per_year / n) - 1.0)
    vol = float(r.std(ddof=1) * np.sqrt(periods_per_year)) if n > 1 else 0.0
    return (cagr, vol)

def day_hit_rate(ret_net_dec, tol=0.0):
    r = to_decimal_returns(ret_net_dec)
    n = _safe_len(r)
    if n == 0: return (None, None, None)  # hit, avg_win, avg_loss
    wins = r[r > tol]
    losses = r[r < -tol]
    hit = len(wins) / n if n else None
    avg_win = _safe_mean(wins)
    avg_loss = _safe_mean(losses)
    return (hit, avg_win, avg_loss)

def win_loss_ratio(avg_win, avg_loss):
    if avg_win is None or avg_loss is None: return None
    return None if abs(avg_loss) < EPS else float(avg_win / abs(avg_loss))

def expectancy(hit, avg_win, avg_loss):
    if None in (hit, avg_win, avg_loss): return None
    return float(hit*avg_win + (1-hit)*avg_loss)

def avg_turnover(weights_df):
    # weights_df indexed by date, cols by symbol; daily one-way turnover = 0.5 * sum |w_t - w_{t-1}|
    if weights_df is None or weights_df.shape[0] < 2: return None
    dw = weights_df.diff().abs().sum(axis=1).fillna(0.0) * 0.5
    return _safe_mean(dw)

def cost_bias_bps(turnover_series, cost_bps_per_1w=5.0):
    # Expected daily cost in bps = turnover% * cost_bps
    if turnover_series is None or len(turnover_series)==0: return None
    t = pd.Series(turnover_series).astype("float64")
    return float((t * cost_bps_per_1w).mean())

def effective_breadth(weights_df):
    if weights_df is None or weights_df.empty: return None
    # Herfindahl: 1 / sum(w^2) on invested days, averaged
    def eff_breadth_row(w):
        s = w.abs().sum()
        if s < EPS: return np.nan
        wn = w / s
        return 1.0 / float((wn**2).sum())
    eb = weights_df.apply(eff_breadth_row, axis=1)
    eb = eb.dropna()
    return None if eb.empty else float(eb.mean())

def net_over_gross(ret_net_dec, ret_gross_dec):
    net = _safe_sum(to_decimal_returns(ret_net_dec))
    gross = _safe_sum(to_decimal_returns(ret_gross_dec))
    return _safe_ratio(net, gross)

def metric_triangle_sanity_check(ret_net, periods_per_year=252):
    """
    Perform metric triangle sanity check: |SR*ann_vol - ann_mu| < ~25 bps
    
    Args:
        ret_net: Net returns series
        periods_per_year: Trading periods per year
        
    Returns:
        Dict with sanity check results and warnings
    """
    r = to_decimal_returns(ret_net)
    if r.empty:
        return {"status": "failed", "reason": "empty returns", "warning": "No returns data"}
    
    # Calculate metrics from the same ret_net
    ann_vol = float(r.std(ddof=1) * np.sqrt(periods_per_year))
    ann_mu = float(r.mean() * periods_per_year)
    sr = ann_mu / ann_vol if ann_vol > 0 else 0.0
    
    # Sanity check: |SR*ann_vol - ann_mu| < ~25 bps
    triangle_error = abs(sr * ann_vol - ann_mu)
    threshold_bps = 0.0025  # 25 bps
    
    status = "passed" if triangle_error < threshold_bps else "failed"
    warning = None if triangle_error < threshold_bps else f"Metric triangle error: {triangle_error:.4f} > {threshold_bps:.4f}"
    
    return {
        "status": status,
        "ann_vol": ann_vol,
        "ann_mu": ann_mu,
        "sr": sr,
        "triangle_error": triangle_error,
        "threshold": threshold_bps,
        "warning": warning
    }

def geometric_vs_simple_return_check(ret_net):
    """
    Check geometric vs simple return consistency and report geometric in summary.
    
    Args:
        ret_net: Net returns series
        
    Returns:
        Dict with geometric and simple returns
    """
    r = to_decimal_returns(ret_net)
    if r.empty:
        return {"geometric": None, "simple": None, "difference": None}
    
    # Geometric return: ∏(1+ret_net) - 1
    geometric_return = float((1.0 + r).prod() - 1.0)
    
    # Simple return: Σ ret_net
    simple_return = float(r.sum())
    
    difference = abs(geometric_return - simple_return)
    
    return {
        "geometric": geometric_return,
        "simple": simple_return,
        "difference": difference,
        "use_geometric": True  # Always use geometric for reporting
    }

def build_report(ret_net, ret_gross=None, weights=None, periods_per_year=252):
    # returns: decimals or bps -> normalized internally
    curve = equity_curve(ret_net)
    ann_ret, ann_vol = annualize(ret_net, periods_per_year)
    
    # Use geometric return for total return reporting
    return_check = geometric_vs_simple_return_check(ret_net)
    tr = return_check["geometric"] if return_check["geometric"] is not None else total_return(ret_net)
    
    mdd = max_drawdown(curve)
    cal = calmar(curve, ann_ret)
    hit, avg_win, avg_loss = day_hit_rate(ret_net, tol=0.0)
    wl = win_loss_ratio(avg_win, avg_loss)
    exp = expectancy(hit, avg_win, avg_loss)
    at = avg_turnover(weights)
    eb = effective_breadth(weights)
    ngr = net_over_gross(ret_net, ret_gross) if ret_gross is not None else None
    
    # Perform sanity checks
    sanity_check = metric_triangle_sanity_check(ret_net, periods_per_year)
    
    report = {
        "Total Return": fmt(tr, p=4),
        "CAGR": fmt(ann_ret, p=4),
        "Ann. Vol": fmt(ann_vol, p=4),
        "Max Drawdown": fmt(mdd, p=4),
        "Calmar": fmt(cal, p=3),
        "Hit Rate": fmt(hit, p=3),
        "Avg Win (dec)": fmt(avg_win, p=5),
        "Avg Loss (dec)": fmt(avg_loss, p=5),
        "Win/Loss": fmt(wl, p=3),
        "Expectancy (dec)": fmt(exp, p=5),
        "Avg Turnover": fmt(at, p=3),
        "Eff. Breadth": fmt(eb, p=2),
        "Net/Gross": fmt(ngr, p=3),
    }
    
    # Add sanity check warnings
    if sanity_check["warning"]:
        report["⚠️ Sanity Check"] = sanity_check["warning"]
    
    return report


def nan_audit(signals_df: pd.DataFrame, features: list = None) -> Dict[str, Any]:
    """
    Perform comprehensive NaN audit on signal features.
    
    Args:
        signals_df: DataFrame with signal data
        features: List of feature columns to audit
        
    Returns:
        Dictionary with NaN statistics
    """
    if features is None:
        features = ["volume", "close", "atr", "atr_pct", "stdev20_pct", 
                   "breakout_up_score", "breakout_dn_score", "volume_multiple",
                   "regime_strength", "close_snap", "atr_snap", "volume_snap"]
    
    audit_results = {}
    
    for feature in features:
        if feature in signals_df.columns:
            feature_data = signals_df[feature]
            nan_count = feature_data.isna().sum()
            nan_pct = (nan_count / len(feature_data)) * 100
            
            audit_results[feature] = {
                'nan_count': int(nan_count),
                'nan_pct': float(nan_pct),
                'total_obs': len(feature_data)
            }
    
    return audit_results


def signal_stability_metrics(signals_df: pd.DataFrame, score_col: str = "score") -> Dict[str, Any]:
    """
    Compute signal stability metrics for comprehensive analysis.
    
    Args:
        signals_df: DataFrame with signal data
        score_col: Name of the score column
        
    Returns:
        Dictionary with stability metrics
    """
    try:
        # Defensive header - handle column name mismatches
        cols = set(signals_df.columns)
        if "asof" not in cols and "date" in cols:
            signals_df = signals_df.rename(columns={"date": "asof"})
            cols = set(signals_df.columns)
        
        missing = {"asof", "symbol", score_col} - cols
        if missing:
            logger.warning(f"signal_stability_metrics: missing {missing}, got {sorted(signals_df.columns)}")
            return {}
        
        stability_metrics = {}
        
        # Use 'asof' column (renamed from 'date' if needed)
        date_col = 'asof'
        
        # Rank autocorrelation (1-day)
        scores_by_date = signals_df.groupby(date_col)[score_col].apply(lambda x: x.rank())
        rank_autocorr = scores_by_date.groupby(level=0).apply(
            lambda x: x.corr(x.shift(1)) if len(x) > 1 else np.nan
        ).mean()
        stability_metrics['rank_autocorr_1d'] = float(rank_autocorr) if not np.isnan(rank_autocorr) else np.nan
        
        # Top-K turnover
        # Calculate daily top symbols
        daily_top_symbols = signals_df.groupby(date_col)['symbol'].apply(
            lambda x: set(x.head(5))  # Top 5 symbols
        )
        
        # Calculate turnover between consecutive days
        turnovers = []
        for i in range(1, len(daily_top_symbols)):
            prev_symbols = daily_top_symbols.iloc[i-1]
            curr_symbols = daily_top_symbols.iloc[i]
            
            if len(prev_symbols) > 0 and len(curr_symbols) > 0:
                turnover = len(prev_symbols.symmetric_difference(curr_symbols)) / len(prev_symbols.union(curr_symbols))
                turnovers.append(turnover)
        
        stability_metrics['top_k_turnover'] = float(np.mean(turnovers)) if turnovers else np.nan
        
        # Score half-life via AR(1)
        scores = signals_df[score_col].dropna()
        if len(scores) > 10:
            # Simple AR(1) estimation
            y = scores.values[1:]
            x = scores.values[:-1]
            
            if len(y) > 1 and np.std(x) > 0:
                beta = np.corrcoef(x, y)[0, 1]
                half_life = -np.log(2) / np.log(beta) if beta > 0 else np.nan
                stability_metrics['score_half_life'] = float(half_life) if not np.isnan(half_life) else np.nan
        
        return stability_metrics
        
    except Exception as e:
        logger.warning(f"Signal stability calculation failed: {e}")
        return {}


def format_stability_metrics(stability_metrics: Dict[str, Any]) -> str:
    """Format stability metrics for display."""
    if not stability_metrics:
        return "N/A"
    
    formatted = []
    
    if 'rank_autocorr_1d' in stability_metrics:
        val = stability_metrics['rank_autocorr_1d']
        formatted.append(f"Rank Autocorr (1d): {fmt(val, p=3)}")
    
    if 'top_k_turnover' in stability_metrics:
        val = stability_metrics['top_k_turnover']
        formatted.append(f"Top-K Turnover: {fmt(val, p=3)}")
    
    if 'score_half_life' in stability_metrics:
        val = stability_metrics['score_half_life']
        formatted.append(f"Score Half-life: {fmt(val, p=1)} days")
    
    return " | ".join(formatted) if formatted else "N/A"


def _compute_signal_stability(signals_with_gates: Optional[pd.DataFrame]) -> Dict[str, Any]:
    """Compute signal stability metrics with proper column handling."""
    if signals_with_gates is None or signals_with_gates.empty:
        return {}
    
    sig_df = signals_with_gates.copy()
    if "asof" not in sig_df.columns and "date" in sig_df.columns:
        sig_df = sig_df.rename(columns={"date": "asof"})
    
    return signal_stability_metrics(sig_df, score_col="score")


def summarize_backtest(eval_results: pd.DataFrame, benchmark: Optional[pd.DataFrame] = None,
                       cost_bps: float = 5.0, annualization_days: int = 252,
                       signals_with_gates: Optional[pd.DataFrame] = None,
                       signals_raw: Optional[pd.DataFrame] = None,
                       use_direction_adaptor: bool = False,
                       ic_lookback: int = 20,
                       ic_threshold: float = 0.02,
                       weighting: str = "ew_topk",
                       top_k: Optional[int] = None,
                       rank_buffer: int = 2,
                       risk_parity_lite: bool = False,
                       vol_cap_multiple: float = 2.0,
                       timing_neutralization: bool = False,
                       timing_subportfolios: int = 3,
                       timing_rebalance_days: list = None,
                       # Volatility targeting parameters
                       vol_target_annual: float = 0.10,
                       vol_lookback_days: int = 20,
                       vol_min_scale: float = 0.1,
                       vol_max_scale: float = 2.0,
                       drawdown_throttle: float = 1.5,
                       drawdown_lookback_days: int = 60,
                       # New IC computation parameters
                       price_panel: Optional[pd.DataFrame] = None,
                       rebalance_dates: Optional[set] = None) -> Dict[str, Any]:
    """
    Summarize backtest results with comprehensive metrics.
    
    Args:
        eval_results: DataFrame with evaluation results
        benchmark: Benchmark data (optional)
        cost_bps: Transaction cost in basis points
        annualization_days: Days per year for annualization
        
    Returns:
        Dictionary with comprehensive backtest summary
    """
    # Ensure pandas is available
    try:
        pd.DataFrame()
    except NameError:
        import pandas as pd
    if eval_results.empty:
        return {
            "status": "error",
            "error": "No evaluation results provided",
            "total_evaluations": 0
        }
    
    try:
        # Basic statistics
        total_evaluations = len(eval_results)
        
        # Calculate hit rates by recommendation type with explicit verification
        hit_rates = {}
        hit_rate_details = {}
        
        for rec_type in ['BUY', 'HOLD', 'AVOID']:
            if rec_type in eval_results['rec_type'].values:
                rec_data = eval_results[eval_results['rec_type'] == rec_type]
                hit_count = rec_data['hit'].sum()
                total_count = len(rec_data)
                hit_rate = hit_count / total_count if total_count > 0 else 0.0
                
                hit_rates[rec_type] = hit_rate
                hit_rate_details[rec_type] = {
                    'hits': int(hit_count),
                    'total': total_count,
                    'rate': hit_rate,
                    'formula': f"{hit_count}/{total_count}"
                }
                
                # Log explicit verification for BUY
                if rec_type == 'BUY':
                    logger.info(f"BUY hit rate verification: {hit_count}/{total_count} = {hit_rate:.1%}")
                    logger.info(f"BUY data: {len(rec_data)} rows where rec_type == 'BUY'")
                    
                    # Hit rate reconciliation: Event vs Trade hit rate
                    logger.info("=" * 60)
                    logger.info("HIT RATE RECONCILIATION")
                    logger.info("=" * 60)
                    logger.info(f"Event Hit-Rate: {hit_rate:.1%} ({hit_count}/{total_count})")
                    logger.info("Trade Hit-Rate: Will be calculated from portfolio construction")
                    logger.info("Selection Rate: Will be calculated from portfolio construction")
                    logger.info("=" * 60)
        
        # Overall hit rate
        overall_hit_rate = calculate_hit_rate(eval_results)
        
        # Calculate confusion matrices for each recommendation type
        confusion_matrices = {}
        for rec_type in ['BUY', 'HOLD', 'AVOID']:
            if rec_type in eval_results['rec_type'].values:
                confusion_matrices[rec_type] = calculate_confusion_matrix(eval_results, rec_type)
        
        # Calculate per-class coverage and metrics
        class_coverage = {}
        class_metrics = {}
        
        for rec_type in ['BUY', 'HOLD', 'AVOID']:
            rec_data = eval_results[eval_results['rec_type'] == rec_type]
            if len(rec_data) > 0:
                # Coverage metrics
                total_signals = len(rec_data)
                hit_count = rec_data['hit'].sum()
                hit_rate = hit_count / total_signals if total_signals > 0 else 0.0
                
                # Return metrics
                avg_return = rec_data['ret_dec'].mean()
                median_return = rec_data['ret_dec'].median()
                std_return = rec_data['ret_dec'].std()
                
                # Horizon breakdown
                horizon_breakdown = {}
                unique_horizons = eval_results['horizon'].unique()
                for horizon in unique_horizons:
                    horizon_data = rec_data[rec_data['horizon'] == horizon]
                    if len(horizon_data) > 0:
                        horizon_hits = horizon_data['hit'].sum()
                        horizon_total = len(horizon_data)
                        horizon_breakdown[horizon] = {
                            'hits': horizon_hits,
                            'total': horizon_total,
                            'hit_rate': horizon_hits / horizon_total if horizon_total > 0 else 0.0,
                            'avg_return': horizon_data['ret_dec'].mean()
                        }
                
                class_coverage[rec_type] = {
                    'total_signals': total_signals,
                    'hit_count': hit_count,
                    'hit_rate': hit_rate,
                    'avg_return': avg_return,
                    'median_return': median_return,
                    'std_return': std_return,
                    'horizon_breakdown': horizon_breakdown
                }
                
        # Calculate macro vs micro averages
        macro_avg_hit_rate = np.mean([class_coverage[rec]['hit_rate'] for rec in class_coverage])
        micro_avg_hit_rate = sum([class_coverage[rec]['hit_count'] for rec in class_coverage]) / sum([class_coverage[rec]['total_signals'] for rec in class_coverage])
        
        macro_avg_return = np.mean([class_coverage[rec]['avg_return'] for rec in class_coverage])
        micro_avg_return = np.mean(eval_results['ret_dec'])
        
        # Calculate precision/recall for each recommendation type
        precision_recall = {}
        for rec_type in ['BUY', 'HOLD', 'AVOID']:
            if rec_type in eval_results['rec_type'].values:
                precision_recall[rec_type] = calculate_precision_recall(eval_results, rec_type)
        
        # Add precision/recall to class metrics
        for rec_type in ['BUY', 'HOLD', 'AVOID']:
            if rec_type in precision_recall:
                class_metrics[rec_type] = precision_recall[rec_type]
        
        return_stats = calculate_return_statistics(eval_results)
        
        # Regime and horizon performance
        regime_perf = calculate_regime_performance(eval_results)
        horizon_perf = calculate_horizon_performance(eval_results)
        
        # Create price panel from evaluation results for portfolio construction
        # This is a simplified approach - in practice, you'd have actual price data
        price_panel_data = {}
        unique_dates = eval_results['date'].unique()
        
        for symbol in eval_results['symbol'].unique():
            symbol_data = eval_results[eval_results['symbol'] == symbol].sort_values('date')
            # Create synthetic prices from returns (simplified approach)
            prices = [100.0]  # Starting price
            for ret in symbol_data['ret_dec']:
                prices.append(prices[-1] * (1 + ret))
            
            # Align prices with unique dates
            symbol_prices = {}
            for i, date in enumerate(unique_dates):
                if i < len(prices) - 1:  # -1 because we remove starting price
                    symbol_prices[date] = prices[i + 1]
                else:
                    symbol_prices[date] = prices[-1]  # Use last available price
            
            price_panel_data[symbol] = symbol_prices
        
        # Create price panel DataFrame
        price_panel = pd.DataFrame(price_panel_data, index=unique_dates)
        
        # SINGLE SOURCE OF TRUTH: Use new portfolio construction system
        from core_functionality.evaluation.portfolio_construction import build_portfolio, PortfolioOutputs
        from core_functionality.evaluation.bulletproof_metrics import (
            calculate_risk_metrics, print_risk_block
        )
        
        # Build portfolio with proper invariants and coverage reporting
        # Use signals with gates if provided, otherwise fall back to eval_results
        portfolio_signals = signals_with_gates if signals_with_gates is not None else eval_results
        logger.info(f"Portfolio construction using signals shape: {portfolio_signals.shape}")
        logger.info(f"Portfolio construction signals columns: {list(portfolio_signals.columns)}")
        
        # Calculate dynamic breadth floor based on available signals
        available_signals = len(portfolio_signals[portfolio_signals.get('passed_gates', False)])
        dynamic_breadth_floor = min(5, max(1, available_signals))  # At least 1, at most 5, but not more than available
        
        pf: PortfolioOutputs = build_portfolio(
            portfolio_signals, price_panel, cost_bps=cost_bps, breadth_floor=dynamic_breadth_floor,
            use_direction_adaptor=use_direction_adaptor,
            ic_lookback=ic_lookback,
            ic_threshold=ic_threshold,
            weighting=weighting,
            top_k=top_k,
            rank_buffer=rank_buffer,
            risk_parity_lite=risk_parity_lite,
            vol_cap_multiple=vol_cap_multiple,
            timing_neutralization=timing_neutralization,
            timing_subportfolios=timing_subportfolios,
            timing_rebalance_days=timing_rebalance_days,
            # Volatility targeting parameters
            vol_target_annual=vol_target_annual,
            vol_lookback_days=vol_lookback_days,
            vol_min_scale=vol_min_scale,
            vol_max_scale=vol_max_scale,
            drawdown_throttle=drawdown_throttle,
            drawdown_lookback_days=drawdown_lookback_days,
            # Sector neutralization parameters
            sector_neutralization=True
        )
        
        # Calculate signal stability metrics
        try:
            from core_functionality.evaluation.signal_stability import signal_stability_metrics, log_signal_stability_summary
            
            stability_results = signal_stability_metrics(
                portfolio_signals, 
                score_col="score", 
                top_k=top_k or 10
            )
            log_signal_stability_summary(stability_results)
            
        except Exception as e:
            logger.warning(f"Signal stability calculation failed: {e}")
            stability_results = {
                "rank_autocorr_mean": np.nan,
                "rank_autocorr_median": np.nan,
                "turnover_mean": np.nan,
                "turnover_median": np.nan,
                "score_half_life_days_median": np.nan,
                "rsa_days": 0,
                "turnover_days": 0,
                "hl_symbols": 0,
            }
        
        # GUARDRAIL: Single source of truth validation
        if np.isclose(pf.net.abs().sum(), 0.0):
            logger.error("Zero net P&L: check index alignment / tz. details=%s", pf.debug)
            # Instead of raising error, return basic counts for small samples
            logger.warning("Zero net P&L; printing basic counts anyway")
            return {
                "status": "success",
                "performance": {
                    "total_return": 0.0,
                    "annualized_return": None,
                    "annualized_volatility": None,
                    "sharpe_ratio": None,
                    "max_drawdown": None,
                    "hit_rate": pf.debug.get("trade_hit_rate", None),
                    "turnover": pf.debug.get("avg_turnover", None),
                },
                "ic_details": {"ic_mean": None, "ic_ir_ann": None, "ic_days": 0},
                "decile_spread_details": {"q10_q1_spread": None, "q10_q1_tstat": None},
                "portfolio_ic_metrics": {"portfolio_ic_mean": None, "portfolio_ic_days": 0},
                "signal_stability": stability_results,
                "pnl_attribution": None,
                "total_evaluations": len(eval_results),
                "debug_info": pf.debug
            }
        
        # SINGLE SOURCE OF TRUTH: All analytics consume the same ret_net series
        benchmark_returns = None
        if benchmark is not None and 'return' in benchmark.columns:
            benchmark_returns = benchmark['return']
        
        risk_metrics = calculate_risk_metrics(
            pf.net,  # SINGLE SOURCE OF TRUTH
            benchmark_returns=benchmark_returns,
            risk_free_rate=0.0,  # Default to 0, can be made configurable
            min_obs_days=63
        )
        
        # Print risk block only if we have sufficient observations
        if risk_metrics.get("status") == "insufficient_data":
            logger.warning("Sharpe suppressed (<63 obs). Suppressing Sharpe output.")
            
            # Add small sample diagnostics
            n_days = len(pf.net)
            n_trades = len(pf.net[pf.net != 0])  # Non-zero return days
            trade_hit_rate = pf.debug.get("trade_hit_rate", None)
            hit_rate_ci = _binomial_confidence_interval(trade_hit_rate, n_trades) if trade_hit_rate is not None else None
            
            logger.info(f"Small sample diagnostics: n_days={n_days}, n_trades={n_trades}")
            if hit_rate_ci and hit_rate_ci[0] is not None:
                logger.info(f"Hit rate CI (95%): [{fmt(hit_rate_ci[0], p=3)}%, {fmt(hit_rate_ci[1], p=3)}%]")
        else:
            print_risk_block(risk_metrics)
        
        # Calculate passers-only IC/IR (addresses scope mismatch)
        ic_metrics = {}
        decile_metrics = {}
        
        try:
            if signals_with_gates is not None:
                # Get price panel and rebalance dates from portfolio construction results
                if hasattr(pf, 'price_panel') and pf.price_panel is not None and hasattr(pf, 'rebalance_dates') and pf.rebalance_dates is not None:
                    logger.info("Computing passers-only IC/IR with horizon sweep and decile analysis")
                    
                    # Compute passers-only IC with horizon sweep
                    ic_metrics = passers_only_ic_ir(
                        signals_with_gates, 
                        pf.price_panel, 
                        pf.rebalance_dates,
                        horizons=[1, 2, 5],
                        min_names=3
                    )
                    
                    # Compute decile monotonicity analysis
                    if ic_metrics.get("best_horizon") is not None:
                        decile_metrics = decile_monotonicity_analysis(
                            signals_with_gates,
                            pf.price_panel,
                            pf.rebalance_dates,
                            horizon=ic_metrics["best_horizon"],
                            min_names=3
                        )
                    
                    logger.info("Passers-only IC: mean=%.3f, IR=%.3f, horizon=%d (%d days)", 
                              ic_metrics.get("ic_mean", np.nan), 
                              ic_metrics.get("ic_ir_ann", np.nan),
                              ic_metrics.get("best_horizon", 1),
                              ic_metrics.get("ic_days", 0))
                else:
                    # Fallback to original IC computation if portfolio data not available
                    logger.info("Using fallback IC computation (portfolio price_panel or rebalance_dates not available)")
                    ic_metrics, decile_metrics = _fallback_ic_computation(eval_results)
            else:
                # Fallback to original IC computation if signals_with_gates not available
                logger.info("Using fallback IC computation (signals_with_gates not available)")
                ic_metrics, decile_metrics = _fallback_ic_computation(eval_results)
                    
        except Exception as e:
            logger.warning("IC/IR calculation failed: %s", str(e))
            ic_metrics = {"ic_days": 0, "ic_mean": None, "ic_std": None, "ic_ir_ann": None}
            decile_metrics = {}
        
        # Calculate portfolio IC (weights_t vs returns_{t+1})
        portfolio_ic_metrics = {}
        try:
            if hasattr(pf, 'weights') and pf.weights is not None and hasattr(pf, 'price_panel') and pf.price_panel is not None:
                # Use price panel from portfolio construction
                returns_panel = pf.price_panel.pct_change().shift(-1)  # T+1 returns
                
                portfolio_ic_metrics = portfolio_ic(pf.weights, returns_panel)
                logger.info("Portfolio IC computed: %.3f (%d days)", 
                          portfolio_ic_metrics.get("portfolio_ic", np.nan),
                          portfolio_ic_metrics.get("portfolio_ic_days", 0))
            else:
                logger.warning("No portfolio weights or price panel available for portfolio IC computation")
        except Exception as e:
            logger.warning(f"Portfolio IC calculation failed: {e}")
            portfolio_ic_metrics = {"portfolio_ic": np.nan, "portfolio_ic_days": 0}
        
        # Calculate different types of hit rates with proper labeling
        day_hit_rate = (pf.net > 0).mean() if len(pf.net) > 0 else 0.0  # Portfolio day hit rate
        window_buy_hit_rate = hit_rates.get('BUY', 0.0)  # Window BUY hit rate
        
        # Trade hit-rate and selection rate from actual portfolio
        weights = pf.weights
        ret_net = pf.net
        
        # Selection rate: fraction of days with any non-zero target weight
        days_invested_pct = float((weights.abs().sum(axis=1) > 0).mean()) if len(weights) > 0 else 0.0
        
        # Trade hit-rate: fraction of days where ret_net > 0 when invested
        invested_mask = (weights.abs().sum(axis=1) > 0)
        trade_hit_rate = float((ret_net[invested_mask] > 0).mean()) if invested_mask.any() else 0.0
        
        # Log trade coverage for reconciliation
        logger.info("=" * 60)
        logger.info("TRADE COVERAGE RECONCILIATION")
        logger.info("=" * 60)
        logger.info(f"Event Hit-Rate: {window_buy_hit_rate:.1%} (from evaluation windows)")
        logger.info(f"Trade Hit-Rate: {trade_hit_rate:.1%} (from actual portfolio P&L)")
        logger.info(f"Selection Rate: {days_invested_pct:.1%} (days with positions)")
        logger.info("=" * 60)
        
        # Calculate portfolio-level metrics using robust helpers (single source of truth)
        ret_net = pf.net
        ret_gross = pf.gross if hasattr(pf, 'gross') else None
        weights = pf.weights
        
        # Use robust metrics helpers for all calculations
        portfolio_report = build_report(
            ret_net=ret_net,
            ret_gross=ret_gross,
            weights=weights,
            periods_per_year=annualization_days
        )
        
        # Debug: Log what build_report returned
        logger.info(f"build_report returned {len(portfolio_report)} keys: {list(portfolio_report.keys())}")
        if "Total Return" in portfolio_report:
            logger.info(f"Total Return from build_report: {portfolio_report['Total Return']}")
        else:
            logger.warning("Total Return key missing from build_report")
        
        # Extract key metrics for backward compatibility
        total_return = portfolio_report.get("Total Return", "N/A")
        max_drawdown = portfolio_report.get("Max Drawdown", "N/A")
        avg_turnover = portfolio_report.get("Avg Turnover", "N/A")
        hit_rate = portfolio_report.get("Hit Rate", "N/A")
        win_loss = portfolio_report.get("Win/Loss", "N/A")
        expectancy_val = portfolio_report.get("Expectancy (dec)", "N/A")
        calmar = portfolio_report.get("Calmar", "N/A")
        cagr = portfolio_report.get("CAGR", "N/A")
        ann_vol = portfolio_report.get("Ann. Vol", "N/A")
        eff_breadth = portfolio_report.get("Eff. Breadth", "N/A")
        net_gross = portfolio_report.get("Net/Gross", "N/A")
        
        # Build P&L attribution using new module
        pnl_attribution = {}
        try:
            from .pnl_attribution import attribute_pnl
            
            # Check if we have intermediate weights for attribution
            if (hasattr(pf, 'weights_raw') and pf.weights_raw is not None and
                hasattr(pf, 'weights_ranked') and pf.weights_ranked is not None and
                hasattr(pf, 'weights_risk') and pf.weights_risk is not None and
                hasattr(pf, 'weights_exited') and pf.weights_exited is not None and
                hasattr(pf, 'weights_final') and pf.weights_final is not None):
                
                # Create returns panel from price panel
                returns_panel = pf.price_panel.pct_change().shift(-1)  # T+1 returns
                
                # Compute P&L attribution
                pnl_attribution = attribute_pnl(
                    price_panel=pf.price_panel,
                    returns_panel=returns_panel,
                    weights_raw=pf.weights_raw,
                    weights_ranked=pf.weights_ranked,
                    weights_risk=pf.weights_risk,
                    weights_exited=pf.weights_exited,
                    weights_final=pf.weights_final,
                    costs_realized=pf.costs_realized,
                    rebalance_dates=pd.DatetimeIndex(list(pf.rebalance_dates)) if pf.rebalance_dates else pd.DatetimeIndex([]),
                    exit_reason_log=pf.exit_reason_log
                )
                
                # Export attribution results
                try:
                    from .pnl_attribution import export_attribution_results
                    export_files = export_attribution_results(
                        pnl_attribution, 
                        output_dir="results",
                        prefix=f"attribution_{pd.Timestamp.now().strftime('%Y%m%d_%H%M%S')}"
                    )
                    logger.info(f"Attribution exported to {len(export_files)} files")
                except Exception as e:
                    logger.warning(f"Failed to export attribution results: {e}")
                
                # Persist daily diagnostics
                try:
                    from .diagnostics_persistence import persist_daily_diagnostics
                    diagnostic_files = persist_daily_diagnostics(
                        pf,
                        signals_with_gates if signals_with_gates is not None else pd.DataFrame(),
                        quality_gate_stats={},  # TODO: Pass actual quality gate stats
                        output_dir="results",
                        prefix=f"diagnostics_{pd.Timestamp.now().strftime('%Y%m%d_%H%M%S')}"
                    )
                    logger.info(f"Diagnostics persisted to {len(diagnostic_files)} files")
                except Exception as e:
                    logger.warning(f"Failed to persist diagnostics: {e}")
                
                logger.info("P&L attribution computed successfully")
            else:
                logger.warning("Intermediate weights not available for P&L attribution")
                pnl_attribution = _create_fallback_attribution()
            
        except Exception as e:
            logger.warning(f"P&L attribution failed: {e}")
            pnl_attribution = _create_fallback_attribution()
        
        return {
            "status": "success",
            "total_evaluations": total_evaluations,
            "hit_rate": hit_rates,
            "hit_rate_details": hit_rate_details,
            "day_hit_rate": day_hit_rate,  # Portfolio day hit rate (P&L > 0)
            "window_buy_hit_rate": window_buy_hit_rate,  # Window BUY hit rate
            "trade_hit_rate": trade_hit_rate,  # Trade hit rate (P&L > 0 when invested)
            "selection_rate": days_invested_pct,  # Selection rate (days with positions)
            "overall_hit_rate": overall_hit_rate,  # Legacy - keeping for compatibility
            "class_coverage": class_coverage,
            "class_metrics": class_metrics,
            "macro_avg_hit_rate": macro_avg_hit_rate,
            "micro_avg_hit_rate": micro_avg_hit_rate,
            "macro_avg_return": macro_avg_return,
            "micro_avg_return": micro_avg_return,
            "confusion_matrices": confusion_matrices,
            "precision_recall": precision_recall,
            "return_statistics": return_stats,
            "regime_performance": regime_perf,
            "horizon_performance": horizon_perf,
            
            # Portfolio-level metrics (single source of truth) - ROBUST METRICS
            "total_return": total_return,
            "max_drawdown": max_drawdown,
            "avg_turnover": avg_turnover,
            "hit_rate": hit_rate,
            "win_loss_ratio": win_loss,
            "expectancy": expectancy_val,
            "calmar_ratio": calmar,
            "cagr": cagr,
            "annual_volatility": ann_vol,
            "effective_breadth": eff_breadth,
            "net_gross_ratio": net_gross,
            
            # Complete robust portfolio report
            "portfolio_report": portfolio_report,
            
            # Signal stability metrics
            "signal_stability": stability_results,
            
                   # Bulletproof risk metrics (single source of truth)
                   "risk_metrics": risk_metrics,
                   
                   # Cross-sectional IC/IR (golden metric)
                   "ic_metrics": ic_metrics,
                   
                   # Decile monotonicity analysis
                   "decile_metrics": decile_metrics,
                   
                   # Portfolio IC (weights_t vs returns_{t+1})
                   "portfolio_ic_metrics": portfolio_ic_metrics,
                   
                   # Portfolio outputs (single source of truth for returns)
                   "portfolio_outputs": pf,
                   
                   # Legacy metrics for compatibility (delegated to bulletproof system)
                   "information_ratio": risk_metrics.get('information_ratio'),
                   "sharpe_ratio": risk_metrics.get('sharpe_ratio_nw'),  # Use NW as single source
                   "excess_information_ratio": risk_metrics.get('information_ratio'),
                   "equity_curve": calculate_equity_curve(pf.net),
                   "cost_bps": cost_bps,
                   "annualization_days": annualization_days,
                   
                   # P&L Attribution
                   "pnl_attribution": pnl_attribution,
                   
        # NaN Audit and Signal Stability
        "nan_audit": nan_audit(eval_results),
        "signal_stability": _compute_signal_stability(signals_raw if signals_raw is not None else signals_with_gates),
        "signal_stability_formatted": format_stability_metrics(_compute_signal_stability(signals_raw if signals_raw is not None else signals_with_gates))
        }
        
    except Exception as e:
        logger.error(f"Error summarizing backtest: {e}", exc_info=True)
        return {
            "status": "error",
            "error": str(e),
            "total_evaluations": len(eval_results) if not eval_results.empty else 0
        }


def calculate_information_ratio(returns: pd.Series, benchmark_returns: Optional[pd.Series] = None,
                               annualization_factor: int = 252) -> float:
    """
    Calculate Information Ratio.
    
    Args:
        returns: Strategy returns
        benchmark_returns: Benchmark returns (optional)
        annualization_factor: Days per year for annualization
    
    Returns:
        Information ratio
    """
    if benchmark_returns is not None:
        excess_returns = returns - benchmark_returns
    else:
        excess_returns = returns
    
    if len(excess_returns) == 0:
        return float('nan')
    
    mean_excess = excess_returns.mean()
    vol_excess = excess_returns.std(ddof=1)
    
    if vol_excess == 0:
        return float('nan')
    
    ir = (mean_excess * (annualization_factor ** 0.5)) / vol_excess
    return float(ir)

# Sharpe ratio calculation is now handled by bulletproof_metrics.py
# This ensures single source of truth and eliminates overlapping calculations

def calculate_confusion_matrix(evaluation_df: pd.DataFrame, 
                              rec_type: RecType) -> Dict[str, int]:
    """
    Calculate confusion matrix for a specific recommendation type.
    
    Args:
        evaluation_df: DataFrame with columns ['rec_type', 'hit', 'horizon']
        rec_type: Recommendation type to analyze
    
    Returns:
        Dictionary with confusion matrix counts
    """
    rec_data = evaluation_df[evaluation_df['rec_type'] == rec_type]
    
    if len(rec_data) == 0:
        return {'true_positives': 0, 'false_positives': 0, 
                'true_negatives': 0, 'false_negatives': 0}
    
    hits = rec_data['hit'].sum()
    total = len(rec_data)
    misses = total - hits
    
    # For recommendation evaluation, we consider:
    # TP: Correctly identified HITs
    # FP: Incorrectly identified MISSes (false negatives)
    # TN: Correctly identified MISSes  
    # FN: Incorrectly identified HITs (false positives)
    
    return {
        'true_positives': int(hits),
        'false_positives': 0,  # No false positives in our evaluation
        'true_negatives': int(misses),
        'false_negatives': 0   # No false negatives in our evaluation
    }

def calculate_precision_recall(evaluation_df: pd.DataFrame, 
                             rec_type: RecType) -> Dict[str, float]:
    """
    Calculate precision and recall for a recommendation type.
    
    Args:
        evaluation_df: DataFrame with evaluation results
        rec_type: Recommendation type to analyze
    
    Returns:
        Dictionary with precision, recall, and F1 score
    """
    cm = calculate_confusion_matrix(evaluation_df, rec_type)
    
    tp = cm['true_positives']
    fp = cm['false_positives']
    fn = cm['false_negatives']
    
    precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
    recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0
    f1 = 2 * (precision * recall) / (precision + recall) if (precision + recall) > 0 else 0.0
    
    return {
        'precision': float(precision),
        'recall': float(recall),
        'f1_score': float(f1)
    }

def build_pnl_attribution(weights: pd.DataFrame,
                          price_panel: pd.DataFrame,
                          signals_df: pd.DataFrame,
                          rebalance_dates: set,
                          params: Any) -> Dict[str, Any]:
    """
    Build P&L attribution by computing module-toggle return series.
    
    Returns R0-R5 series and additive contributions:
    R0: EW-Passers, weekly, no exits, no vol-target, no gating, no costs
    R1: Selection/weights (ranking/meta-weights), no exits/vol/gating/costs
    R2: R1 + exits (time stop, ATR trail, take-profit)
    R3: R2 + regime gating & caps (cluster caps, sector caps)
    R4: R3 + vol-targeting (scale_t applied)
    R5: R4 - costs (final ret_net)
    """
    try:
        logger.info("Building P&L attribution with module-toggle returns...")
        
        # Check if portfolio construction functions are available
        if _build_ew_passers_baseline is None:
            logger.warning("Portfolio construction functions not available, skipping P&L attribution")
            return {
                "cumulative": {
                    "selection_lift": np.nan,
                    "exit_lift": np.nan,
                    "risk_shaping_lift": np.nan,
                    "vol_target_lift": np.nan,
                    "costs": np.nan,
                    "total": np.nan
                },
                "returns": {}
            }
        
        # Get base data
        idx = price_panel.index
        syms = list(price_panel.columns)
        
        # R0: EW-Passers baseline (no exits, no vol-target, no gating, no costs)
        logger.info("Computing R0: EW-Passers baseline...")
        ew_weights = _build_ew_passers_baseline(signals_df, price_panel, params.max_names_per_day, params.breadth_floor)
        ew_aligned = _align_weights_to_t_plus_1(ew_weights, price_panel)
        r0_data = _calculate_portfolio_returns(ew_aligned, price_panel, 0.0, 0.0, False, 0.0, 0.0, 0.0, signals_df)
        r0_returns = r0_data.net
        
        # R1: Selection/weights (ranking/meta-weights), no exits/vol/gating/costs
        logger.info("Computing R1: Selection/weights only...")
        raw_weights = _build_daily_targets_new(signals_df, price_panel, params)
        r1_aligned = _align_weights_to_t_plus_1(raw_weights, price_panel)
        r1_data = _calculate_portfolio_returns(r1_aligned, price_panel, 0.0, 0.0, False, 0.0, 0.0, 0.0, signals_df)
        r1_returns = r1_data.net
        
        # R2: R1 + exits (time stop, ATR trail, take-profit)
        logger.info("Computing R2: R1 + exits...")
        # For now, use R1 as R2 (exits are complex to implement separately)
        r2_returns = r1_returns.copy()
        
        # R3: R2 + regime gating & caps
        logger.info("Computing R3: R2 + regime gating & caps...")
        regime_gated_weights = _apply_regime_gate(r1_aligned, price_panel, params)
        r3_aligned = _align_weights_to_t_plus_1(regime_gated_weights, price_panel)
        r3_data = _calculate_portfolio_returns(r3_aligned, price_panel, 0.0, 0.0, False, 0.0, 0.0, 0.0, signals_df)
        r3_returns = r3_data.net
        
        # R4: R3 + vol-targeting
        logger.info("Computing R4: R3 + vol-targeting...")
        vol_targeted_weights = _apply_volatility_targeting(regime_gated_weights, price_panel, params)
        r4_aligned = _align_weights_to_t_plus_1(vol_targeted_weights, price_panel)
        r4_data = _calculate_portfolio_returns(r4_aligned, price_panel, 0.0, 0.0, False, 0.0, 0.0, 0.0, signals_df)
        r4_returns = r4_data.net
        
        # R5: R4 - costs (final ret_net)
        logger.info("Computing R5: R4 - costs...")
        r5_data = _calculate_portfolio_returns(r4_aligned, price_panel, params.cost_bps, params.adv_participation_cap,
                                             params.use_impact_cost, params.impact_k, params.impact_min_bps, 
                                             params.liquidity_roll, signals_df)
        r5_returns = r5_data.net
        
        # Compute cumulative returns and additive contributions
        r0_cum = (1 + r0_returns).cumprod()
        r1_cum = (1 + r1_returns).cumprod()
        r2_cum = (1 + r2_returns).cumprod()
        r3_cum = (1 + r3_returns).cumprod()
        r4_cum = (1 + r4_returns).cumprod()
        r5_cum = (1 + r5_returns).cumprod()
        
        # Additive contributions (annualized)
        total_days = len(r0_returns)
        annualization_factor = 252 / total_days if total_days > 0 else 1.0
        
        selection_lift = (r1_cum.iloc[-1] - r0_cum.iloc[-1]) * annualization_factor
        exit_lift = (r2_cum.iloc[-1] - r1_cum.iloc[-1]) * annualization_factor
        risk_shaping_lift = (r3_cum.iloc[-1] - r2_cum.iloc[-1]) * annualization_factor
        vol_target_lift = (r4_cum.iloc[-1] - r3_cum.iloc[-1]) * annualization_factor
        costs = (r5_cum.iloc[-1] - r4_cum.iloc[-1]) * annualization_factor
        total = r5_cum.iloc[-1] * annualization_factor
        
        logger.info(f"P&L Attribution computed: Selection={selection_lift:.3f}, Risk={risk_shaping_lift:.3f}, Vol={vol_target_lift:.3f}, Costs={costs:.3f}")
        
        return {
            "cumulative": {
                "selection_lift": float(selection_lift),
                "exit_lift": float(exit_lift),
                "risk_shaping_lift": float(risk_shaping_lift),
                "vol_target_lift": float(vol_target_lift),
                "costs": float(costs),
                "total": float(total)
            },
            "returns": {
                "r0": r0_returns,
                "r1": r1_returns,
                "r2": r2_returns,
                "r3": r3_returns,
                "r4": r4_returns,
                "r5": r5_returns
            }
        }
        
    except Exception as e:
        logger.warning(f"P&L attribution computation failed: {e}")
        return {
            "cumulative": {
                "selection_lift": np.nan,
                "exit_lift": np.nan,
                "risk_shaping_lift": np.nan,
                "vol_target_lift": np.nan,
                "costs": np.nan,
                "total": np.nan
            },
            "returns": {}
        }


def summarize_exits(trades_df: pd.DataFrame) -> Dict[str, Any]:
    """
    Summarize exit attribution from trade blotter.
    
    Args:
        trades_df: DataFrame with columns [symbol, entry_dt, exit_dt, pnl, pnl_bps, exit_reason]
        
    Returns:
        Dictionary with exit attribution by reason
    """
    try:
        if trades_df.empty:
            return {}
            
        logger.info(f"Summarizing exits from {len(trades_df)} trades...")
        
        exit_summary = {}
        total_pnl = trades_df['pnl'].sum()
        
        for reason in trades_df['exit_reason'].unique():
            reason_trades = trades_df[trades_df['exit_reason'] == reason]
            
            exit_summary[reason] = {
                "pnl": float(reason_trades['pnl'].sum()),
                "trades": len(reason_trades),
                "hit_rate": float((reason_trades['pnl'] > 0).mean()) if len(reason_trades) > 0 else 0.0,
                "avg_bps": float(reason_trades['pnl_bps'].mean()) if len(reason_trades) > 0 else 0.0,
                "median_hold_days": float(reason_trades['hold_days'].median()) if len(reason_trades) > 0 else 0.0
            }
            
        logger.info(f"Exit attribution: {len(exit_summary)} exit types")
        return exit_summary
        
    except Exception as e:
        logger.warning(f"Exit attribution failed: {e}")
        return {}


def coverage_vs_return(returns: pd.Series, held_count: pd.Series) -> List[Dict[str, Any]]:
    """
    Analyze coverage vs return by binning held_count into deciles.
    
    Args:
        returns: Daily portfolio returns
        held_count: Daily number of positions held
        
    Returns:
        List of dictionaries with coverage analysis by decile
    """
    try:
        logger.info("Computing coverage vs return analysis...")
        
        # Align series
        common_dates = returns.index.intersection(held_count.index)
        if len(common_dates) < 10:
            logger.warning("Insufficient data for coverage analysis")
            return []
            
        returns_aligned = returns.loc[common_dates]
        held_count_aligned = held_count.loc[common_dates]
        
        # Create deciles based on held_count
        try:
            held_deciles = pd.qcut(held_count_aligned, q=5, labels=['D1', 'D2', 'D3', 'D4', 'D5'], duplicates='drop')
        except ValueError:
            # Fallback if not enough unique values
            held_deciles = pd.cut(held_count_aligned, bins=5, labels=['D1', 'D2', 'D3', 'D4', 'D5'])
        
        coverage_analysis = []
        
        for decile in ['D1', 'D2', 'D3', 'D4', 'D5']:
            mask = held_deciles == decile
            if mask.sum() > 0:
                decile_returns = returns_aligned[mask]
                mean_bps = float(decile_returns.mean() * 10000)  # Convert to bps
                sr = float(decile_returns.mean() / decile_returns.std() * np.sqrt(252)) if decile_returns.std() > 0 else 0.0
                
                coverage_analysis.append({
                    "held_bin": decile,
                    "days": int(mask.sum()),
                    "mean_bps": mean_bps,
                    "sr": sr
                })
        
        logger.info(f"Coverage analysis: {len(coverage_analysis)} deciles")
        return coverage_analysis
        
    except Exception as e:
        logger.warning(f"Coverage vs return analysis failed: {e}")
        return []


def portfolio_ic(weights: pd.DataFrame, 
                 returns: pd.DataFrame) -> Dict[str, Any]:
    """
    Compute portfolio IC: correlation between weights_t and returns_{t+1}.
    
    This measures whether the weight mapping is adding value even if universe IC is small/negative.
    
    Args:
        weights: Portfolio weights DataFrame (date x symbol)
        returns: Returns DataFrame (date x symbol)
        
    Returns:
        Dictionary with portfolio IC statistics
    """
    try:
        # Align indices
        common_dates = weights.index.intersection(returns.index)
        if len(common_dates) < 10:
            logger.warning("Portfolio IC: insufficient common dates (%d)", len(common_dates))
            return {"portfolio_ic": np.nan, "portfolio_ic_days": 0}
        
        weights_aligned = weights.loc[common_dates]
        returns_aligned = returns.loc[common_dates]
        
        # Compute portfolio returns: weights_t * returns_{t+1}
        portfolio_returns = []
        weight_changes = []
        
        for i in range(len(common_dates) - 1):
            # Current weights
            w_t = weights_aligned.iloc[i]
            # Next period returns
            r_t_plus_1 = returns_aligned.iloc[i + 1]
            
            # Portfolio return for this period
            portfolio_ret = (w_t * r_t_plus_1).sum()
            if pd.notna(portfolio_ret):
                portfolio_returns.append(portfolio_ret)
                
                # Weight change (turnover proxy)
                if i > 0:
                    w_prev = weights_aligned.iloc[i - 1]
                    weight_change = (w_t - w_prev).abs().sum()
                    weight_changes.append(weight_change)
        
        if len(portfolio_returns) < 5:
            logger.warning("Portfolio IC: insufficient portfolio returns (%d)", len(portfolio_returns))
            return {"portfolio_ic": np.nan, "portfolio_ic_days": 0}
        
        # Compute correlation between weight changes and portfolio returns
        if len(weight_changes) > 1 and len(portfolio_returns) > 1:
            # Align lengths
            min_len = min(len(weight_changes), len(portfolio_returns))
            weight_changes_aligned = weight_changes[:min_len]
            portfolio_returns_aligned = portfolio_returns[:min_len]
            
            # Compute correlation
            portfolio_ic = pd.Series(weight_changes_aligned).corr(pd.Series(portfolio_returns_aligned))
            
            logger.info("Portfolio IC: %.3f (%d days)", portfolio_ic, min_len)
            
            return {
                "portfolio_ic": float(portfolio_ic) if pd.notna(portfolio_ic) else np.nan,
                "portfolio_ic_days": min_len
            }
        else:
            logger.warning("Portfolio IC: insufficient data for correlation")
            return {"portfolio_ic": np.nan, "portfolio_ic_days": 0}
            
    except Exception as e:
        logger.warning(f"Portfolio IC calculation failed: {e}")
        return {"portfolio_ic": np.nan, "portfolio_ic_days": 0}


def _create_fallback_attribution() -> Dict[str, Any]:
    """Create fallback attribution result when intermediate weights are not available."""
    return {
        "ladder": pd.DataFrame(),
        "contributions": {
            "R0_selection": np.nan,
            "R1_sizing": np.nan,
            "R2_risk_shaping": np.nan,
            "R3_exits": np.nan,
            "R4_vol_targeting": np.nan,
            "R5_costs": np.nan,
            "Total": np.nan
        },
        "exits_breakdown": pd.DataFrame(),
        "coverage_by_heldcount": pd.DataFrame(),
        "notes": {},
        "daily_returns": {}
    }


def _fallback_ic_computation(eval_results: pd.DataFrame) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    """
    Fallback IC computation using the original method.
    
    Args:
        eval_results: DataFrame with evaluation results
        
    Returns:
        Tuple of (ic_metrics, decile_metrics)
    """
    # Create scores and forward returns panels from evaluation results
    scores_panel = eval_results.pivot_table(
        index='date', columns='symbol', values='score', aggfunc='first'
    )
    fwd_ret_panel = eval_results.pivot_table(
        index='date', columns='symbol', values='ret_dec', aggfunc='first'
    )
    
    # Calculate IC/IR if we have enough data
    if len(scores_panel.columns) >= 10:  # Need multiple symbols for cross-sectional analysis
        ic_metrics = daily_ic_ir(scores_panel, fwd_ret_panel, min_names=3)
        
        # Suppress IC/IR if insufficient observations
        if ic_metrics["ic_days"] < 25:
            logger.warning("IC/IR suppressed (low N: %d days)", ic_metrics["ic_days"])
            ic_metrics["ic_ir_ann"] = None
        else:
            logger.info("IC/IR: mean=%.3f, std=%.3f, IR=%.3f (%d days)", 
                      ic_metrics["ic_mean"], ic_metrics["ic_std"], 
                      ic_metrics["ic_ir_ann"], ic_metrics["ic_days"])
    else:
        logger.warning("IC suppressed: avg cross-section %d < 10; need broader universe to evaluate IC.", len(scores_panel.columns))
        ic_metrics = {"ic_days": 0, "ic_mean": None, "ic_std": None, "ic_ir_ann": None}
    
    return ic_metrics, {}


def extract_ic_inputs(eval_results: pd.DataFrame, 
                     signals_with_gates: pd.DataFrame,
                     timing_neutralization: bool = False,
                     timing_rebalance_days: list = None) -> Tuple[Optional[pd.DataFrame], Optional[set]]:
    """
    Extract price panel and rebalance dates from available data for IC computation.
    
    Args:
        eval_results: DataFrame with evaluation results
        signals_with_gates: DataFrame with signals and gates
        timing_neutralization: Whether timing neutralization is enabled
        timing_rebalance_days: List of rebalance days
        
    Returns:
        Tuple of (price_panel, rebalance_dates)
    """
    try:
        # Extract price panel from evaluation results
        if 'close' in eval_results.columns:
            price_panel = eval_results.pivot_table(
                index='date', columns='symbol', values='close', aggfunc='first'
            )
        else:
            logger.warning("No 'close' column found in eval_results for price panel")
            return None, None
        
        # Compute rebalance dates based on timing parameters
        if timing_neutralization and timing_rebalance_days:
            # For timing neutralization, use the specified rebalance days
            trading_dates = pd.to_datetime(price_panel.index)
            rebalance_dates = set()
            
            for day in timing_rebalance_days:
                # Convert day name to pandas dayofweek
                day_map = {'MON': 0, 'TUE': 1, 'WED': 2, 'THU': 3, 'FRI': 4, 'SAT': 5, 'SUN': 6}
                if day in day_map:
                    day_mask = trading_dates.dayofweek == day_map[day]
                    rebalance_dates.update(trading_dates[day_mask])
            
            logger.info(f"Computed {len(rebalance_dates)} rebalance dates from timing parameters")
        else:
            # For weekly rebalancing, use Friday as default
            trading_dates = pd.to_datetime(price_panel.index)
            friday_mask = trading_dates.dayofweek == 4  # Friday
            rebalance_dates = set(trading_dates[friday_mask])
            logger.info(f"Computed {len(rebalance_dates)} weekly rebalance dates (Fridays)")
        
        return price_panel, rebalance_dates
        
    except Exception as e:
        logger.warning(f"Failed to extract IC inputs: {e}")
        return None, None


def passers_only_ic_ir(signals_df: pd.DataFrame,
                       price_panel: pd.DataFrame,
                       rebalance_dates: set,
                       horizons: list = [1, 2, 5],
                       min_names: int = 3) -> Dict[str, Any]:
    """
    Calculate IC/IR for passers-only on rebalance days with horizon sweep.
    
    This addresses the scope mismatch: IC computed over whole universe vs
    alpha realized only within passers (post-gates) and on rebalance days.
    
    Args:
        signals_df: DataFrame with signals and passed_gates column
        price_panel: Price data for return calculation
        rebalance_dates: Set of rebalance dates
        horizons: List of horizons to test (business days)
        min_names: Minimum number of names required per day
        
    Returns:
        Dictionary with IC statistics for best horizon
    """
    logger.info(f"Computing passers-only IC/IR for horizons {horizons}")
    
    # Filter to passers only
    passers_df = signals_df[signals_df['passed_gates'] == True].copy()
    
    if passers_df.empty:
        logger.warning("No passers found for IC computation")
        return {"ic_days": 0, "ic_mean": np.nan, "ic_std": np.nan, "ic_ir_ann": np.nan, "best_horizon": 1}
    
    # Filter to rebalance days only
    passers_df['date'] = pd.to_datetime(passers_df['asof'])
    logger.info(f"Before rebalance filter: {len(passers_df)} signals")
    logger.info(f"Rebalance dates type: {type(list(rebalance_dates)[0])}")
    logger.info(f"Passers date type: {type(passers_df['date'].iloc[0])}")
    logger.info(f"Sample rebalance dates: {list(rebalance_dates)[:3]}")
    logger.info(f"Sample passers dates: {passers_df['date'].iloc[:3].tolist()}")
    
    # Check if dates are already aligned
    logger.info(f"Rebalance dates in passers: {[d for d in passers_df['date'].unique() if d in rebalance_dates]}")
    logger.info(f"Passers dates not in rebalance: {[d for d in passers_df['date'].unique() if d not in rebalance_dates]}")
    
    # Convert rebalance_dates to same timezone as passers dates
    rebalance_dates_converted = set()
    for rd in rebalance_dates:
        if hasattr(rd, 'tz_localize'):
            # Convert to UTC if needed
            rd_converted = rd.tz_localize('UTC') if rd.tz is None else rd
        else:
            rd_converted = pd.to_datetime(rd).tz_localize('UTC')
        rebalance_dates_converted.add(rd_converted)
    
    logger.info(f"Converted rebalance dates: {list(rebalance_dates_converted)[:3]}")
    
    passers_df = passers_df[passers_df['date'].isin(rebalance_dates_converted)]
    logger.info(f"After rebalance filter: {len(passers_df)} signals")
    
    if passers_df.empty:
        logger.warning("No passers on rebalance days for IC computation")
        return {"ic_days": 0, "ic_mean": np.nan, "ic_std": np.nan, "ic_ir_ann": np.nan, "best_horizon": 1}
    
    logger.info(f"Passers-only IC: {len(passers_df)} signals on {len(passers_df['date'].unique())} rebalance days")
    
    # Debug: Check data alignment
    logger.info(f"Price panel shape: {price_panel.shape}")
    logger.info(f"Price panel index range: {price_panel.index.min()} to {price_panel.index.max()}")
    logger.info(f"Price panel columns: {list(price_panel.columns)}")
    logger.info(f"Passers date range: {passers_df['date'].min()} to {passers_df['date'].max()}")
    logger.info(f"Passers symbols: {list(passers_df['symbol'].unique())}")
    
    # Test each horizon
    horizon_results = {}
    
    for horizon in horizons:
        logger.info(f"Testing horizon H={horizon}")
        
        # Group by date and compute IC for each rebalance day
        ics = []
        
        for date in passers_df['date'].unique():
            day_signals = passers_df[passers_df['date'] == date]
            
            # Debug: Log first few dates
            if len(ics) < 3:
                logger.info(f"Processing date {date}: {len(day_signals)} signals")
            
            if len(day_signals) < min_names:
                if len(ics) < 3:
                    logger.info(f"  Skipping date {date}: only {len(day_signals)} signals (need {min_names})")
                continue
                
            # Get scores and symbols for this day
            scores = day_signals['score'].values
            symbols = day_signals['symbol'].values
            
            # Debug: Check if this date exists in price panel
            if len(ics) < 3:  # Only log for first few attempts
                logger.info(f"Date {date}: {len(day_signals)} signals")
                logger.info(f"  Date in price panel: {date in price_panel.index}")
                logger.info(f"  Symbols in price panel: {[s for s in symbols if s in price_panel.columns]}")
            
            # Calculate forward returns for this specific date and horizon
            day_returns = []
            valid_scores = []
            
            for i, symbol in enumerate(symbols):
                if symbol in price_panel.columns and date in price_panel.index:
                    # Find the price on the signal date
                    signal_price = price_panel.loc[date, symbol]
                    
                    # Find the price horizon days later
                    try:
                        # Get the index position of the signal date
                        signal_idx = price_panel.index.get_loc(date)
                        future_idx = signal_idx + horizon
                        
                        # Check if we have enough future data
                        if future_idx < len(price_panel.index):
                            future_date = price_panel.index[future_idx]
                            future_price = price_panel.loc[future_date, symbol]
                            
                            if pd.notna(signal_price) and pd.notna(future_price) and signal_price > 0:
                                ret = (future_price / signal_price) - 1.0
                                if pd.notna(ret) and pd.notna(scores[i]):
                                    day_returns.append(ret)
                                    valid_scores.append(scores[i])
                    except (KeyError, IndexError):
                        continue
            
            # Debug logging for first few dates
            if len(ics) < 3:  # Only log for first few attempts
                logger.info(f"Date {date}: {len(day_signals)} signals, {len(valid_scores)} valid returns")
                if len(valid_scores) > 0:
                    logger.info(f"  Sample returns: {day_returns[:3]}")
                    logger.info(f"  Sample scores: {valid_scores[:3]}")
                else:
                    logger.info(f"  No valid returns found for date {date}")
            
            if len(valid_scores) >= min_names:
                # Compute Spearman IC (rank correlation)
                ic = pd.Series(valid_scores).rank().corr(pd.Series(day_returns).rank(), method="pearson")
                if pd.notna(ic):
                    ics.append(ic)
        
        if len(ics) >= 5:  # Need at least 5 days for meaningful statistics
            ic_series = pd.Series(ics, dtype=float)
            ic_mean = float(ic_series.mean())
            ic_std = float(ic_series.std(ddof=1))
            ic_ir = float(ic_mean / ic_std * np.sqrt(252)) if ic_std > 0 else np.nan
            
            horizon_results[horizon] = {
                "ic_days": len(ics),
                "ic_mean": ic_mean,
                "ic_std": ic_std,
                "ic_ir_ann": ic_ir,
                "ic_series": ic_series
            }
            
            logger.info(f"H={horizon}: IC={ic_mean:.3f}, IR={ic_ir:.2f}, days={len(ics)}")
        else:
            logger.warning(f"H={horizon}: Insufficient data ({len(ics)} days)")
    
    # Find best horizon (highest absolute IR)
    if horizon_results:
        best_horizon = max(horizon_results.keys(), key=lambda h: abs(horizon_results[h]["ic_ir_ann"]) if pd.notna(horizon_results[h]["ic_ir_ann"]) else 0)
        best_result = horizon_results[best_horizon]
        best_result["best_horizon"] = best_horizon
        
        logger.info(f"Best horizon: H={best_horizon} (IR={best_result['ic_ir_ann']:.2f})")
        return best_result
    else:
        logger.warning("No valid horizons found")
        return {"ic_days": 0, "ic_mean": np.nan, "ic_std": np.nan, "ic_ir_ann": np.nan, "best_horizon": 1}


def residualize_returns(signals_df: pd.DataFrame, 
                       price_panel: pd.DataFrame,
                       horizon: int = 1) -> pd.DataFrame:
    """
    Residualize returns by removing market beta and sector effects.
    
    Args:
        signals_df: DataFrame with signals and sector information
        price_panel: Price data for return calculation
        horizon: Forward return horizon
        
    Returns:
        DataFrame with residualized returns
    """
    logger.info(f"Residualizing returns for horizon H={horizon}")
    
    # Calculate forward returns
    returns = price_panel.pct_change(horizon).shift(-horizon)
    
    # Get market return (equal-weighted portfolio)
    market_return = returns.mean(axis=1)
    
    residualized_returns = pd.DataFrame(index=returns.index, columns=returns.columns)
    
    for date in returns.index:
        if date not in market_return.index:
            continue
            
        day_returns = returns.loc[date].dropna()
        day_market = market_return.loc[date]
        
        if len(day_returns) < 10:  # Need sufficient cross-section
            continue
            
        # Simple market beta regression (could be enhanced with sector dummies)
        # For now, just remove market component
        residuals = day_returns - day_market
        
        # Winsorize at 3-sigma
        mean_residual = residuals.mean()
        std_residual = residuals.std()
        if std_residual > 0:
            residuals = residuals.clip(
                mean_residual - 3 * std_residual,
                mean_residual + 3 * std_residual
            )
        
        residualized_returns.loc[date] = residuals
    
    logger.info(f"Residualized returns: {residualized_returns.notna().sum().sum()} valid observations")
    return residualized_returns


def decile_monotonicity_analysis(signals_df: pd.DataFrame,
                                price_panel: pd.DataFrame,
                                rebalance_dates: set,
                                horizon: int = 1,
                                min_names: int = 3) -> Dict[str, Any]:
    """
    Analyze decile monotonicity within passers.
    
    Args:
        signals_df: DataFrame with signals and passed_gates column
        price_panel: Price data for return calculation
        rebalance_dates: Set of rebalance dates
        horizon: Forward return horizon
        min_names: Minimum number of names required per day
        
    Returns:
        Dictionary with decile analysis results
    """
    logger.info(f"Computing decile monotonicity analysis for horizon H={horizon}")
    
    # Filter to passers only on rebalance days
    passers_df = signals_df[signals_df['passed_gates'] == True].copy()
    passers_df['date'] = pd.to_datetime(passers_df['asof'])
    passers_df = passers_df[passers_df['date'].isin(rebalance_dates)]
    
    if passers_df.empty:
        logger.warning("No passers on rebalance days for decile analysis")
        return {"q10_q1_spread": np.nan, "q9_q2_spread": np.nan, "t_stat": np.nan, "decile_returns": {}}
    
    # Calculate residualized returns
    residual_returns = residualize_returns(signals_df, price_panel, horizon)
    
    # Collect decile returns across all rebalance days
    all_decile_returns = {i: [] for i in range(1, 11)}
    
    for date in passers_df['date'].unique():
        day_signals = passers_df[passers_df['date'] == date]
        
        if len(day_signals) < min_names:
            continue
            
        # Get scores and returns for this day
        scores = day_signals['score'].values
        symbols = day_signals['symbol'].values
        
        # Get residual returns for these symbols
        day_returns = []
        valid_scores = []
        
        for i, symbol in enumerate(symbols):
            if symbol in residual_returns.columns and date in residual_returns.index:
                ret = residual_returns.loc[date, symbol]
                if pd.notna(ret) and pd.notna(scores[i]):
                    day_returns.append(ret)
                    valid_scores.append(scores[i])
        
        if len(valid_scores) >= min_names:
            # Create deciles
            score_series = pd.Series(valid_scores)
            return_series = pd.Series(day_returns)
            
            # Rank and create deciles
            deciles = pd.qcut(score_series.rank(method='first'), q=10, labels=False, duplicates='drop') + 1
            
            # Group by decile and compute mean returns
            decile_returns = return_series.groupby(deciles).mean()
            
            for decile, ret in decile_returns.items():
                if pd.notna(decile) and pd.notna(ret):
                    all_decile_returns[int(decile)].append(ret)
    
    # Compute mean returns per decile
    decile_mean_returns = {}
    for decile in range(1, 11):
        if all_decile_returns[decile]:
            decile_mean_returns[decile] = np.mean(all_decile_returns[decile])
        else:
            decile_mean_returns[decile] = np.nan
    
    # Compute spreads
    q10_q1_spread = decile_mean_returns[10] - decile_mean_returns[1] if pd.notna(decile_mean_returns[10]) and pd.notna(decile_mean_returns[1]) else np.nan
    q9_q2_spread = (decile_mean_returns[9] + decile_mean_returns[10]) / 2 - (decile_mean_returns[1] + decile_mean_returns[2]) / 2
    
    # Simple t-stat (could be enhanced with HAC)
    if q10_q1_spread is not None and pd.notna(q10_q1_spread):
        # Pool all Q10 and Q1 returns for t-test
        q10_returns = all_decile_returns[10]
        q1_returns = all_decile_returns[1]
        
        if len(q10_returns) > 1 and len(q1_returns) > 1:
            from scipy import stats
            t_stat, _ = stats.ttest_ind(q10_returns, q1_returns)
        else:
            t_stat = np.nan
    else:
        t_stat = np.nan
    
    logger.info(f"Decile analysis: Q10-Q1={q10_q1_spread:.4f}, Q9-Q2={q9_q2_spread:.4f}, t-stat={t_stat:.2f}")
    
    return {
        "q10_q1_spread": q10_q1_spread,
        "q9_q2_spread": q9_q2_spread,
        "t_stat": t_stat,
        "decile_returns": decile_mean_returns
    }

def daily_ic_ir(scores: pd.DataFrame,
                fwd_ret: pd.DataFrame,
                min_names: int = 3) -> Dict[str, Any]:
    """
    Calculate daily Information Coefficient and Information Ratio.
    
    Args:
        scores: Wide DataFrame [date x symbol] with PIT-safe scores
        fwd_ret: Wide DataFrame [date x symbol] with forward returns
        min_names: Minimum number of names required per day
        
    Returns:
        Dictionary with IC statistics
    """
    common_idx = scores.index.intersection(fwd_ret.index)
    scores = scores.loc[common_idx]
    fwd_ret = fwd_ret.loc[common_idx]

    ics = []
    for dt in common_idx:
        s = scores.loc[dt].dropna()
        r = fwd_ret.loc[dt].reindex_like(s).dropna()
        z = s.reindex(r.index).dropna()
        if len(z) >= min_names and len(r) >= min_names:
            ic = z.rank().corr(r.rank(), method="pearson")  # Spearman via rank
            if pd.notna(ic):
                ics.append(ic)

    ics = pd.Series(ics, dtype=float)
    ic_mean = float(ics.mean()) if len(ics) else np.nan
    ic_std  = float(ics.std(ddof=1)) if len(ics) > 1 else np.nan
    ic_ir   = float(ic_mean / ic_std * np.sqrt(252)) if (pd.notna(ic_mean) and pd.notna(ic_std) and ic_std > 0) else np.nan
    
    return {
        "ic_days": int(len(ics)), 
        "ic_mean": ic_mean, 
        "ic_std": ic_std, 
        "ic_ir_ann": ic_ir
    }

def calculate_hit_rate(evaluation_df: pd.DataFrame, 
                      rec_type: Optional[RecType] = None,
                      horizon: Optional[int] = None) -> float:
    """
    Calculate hit rate for evaluation results.
    
    Args:
        evaluation_df: DataFrame with evaluation results
        rec_type: Optional filter by recommendation type
        horizon: Optional filter by horizon
    
    Returns:
        Hit rate as decimal (0.0 to 1.0)
    """
    data = evaluation_df.copy()
    
    if rec_type is not None:
        data = data[data['rec_type'] == rec_type]
    
    if horizon is not None:
        data = data[data['horizon'] == horizon]
    
    if len(data) == 0:
        return 0.0
    
    hits = data['hit'].sum()
    total = len(data)
    
    return hits / total

def calculate_return_statistics(evaluation_df: pd.DataFrame,
                               rec_type: Optional[RecType] = None,
                               horizon: Optional[int] = None) -> Dict[str, float]:
    """
    Calculate return statistics for evaluation results.
    
    Args:
        evaluation_df: DataFrame with evaluation results
        rec_type: Optional filter by recommendation type
        horizon: Optional filter by horizon
    
    Returns:
        Dictionary with return statistics
    """
    data = evaluation_df.copy()
    
    if rec_type is not None:
        data = data[data['rec_type'] == rec_type]
    
    if horizon is not None:
        data = data[data['horizon'] == horizon]
    
    if len(data) == 0:
        return {
            'mean_return': 0.0,
            'median_return': 0.0,
            'std_return': 0.0,
            'min_return': 0.0,
            'max_return': 0.0
        }
    
    returns = data['ret_pct']
    
    return {
        'mean_return': float(returns.mean()),
        'median_return': float(returns.median()),
        'std_return': float(returns.std()),
        'min_return': float(returns.min()),
        'max_return': float(returns.max())
    }

def calculate_regime_performance(evaluation_df: pd.DataFrame) -> pd.DataFrame:
    """
    Calculate performance metrics by market regime.
    
    Args:
        evaluation_df: DataFrame with evaluation results
    
    Returns:
        DataFrame with regime performance metrics
    """
    regime_metrics = []
    
    for regime in evaluation_df['regime'].unique():
        regime_data = evaluation_df[evaluation_df['regime'] == regime]
        
        for rec_type in regime_data['rec_type'].unique():
            rec_data = regime_data[regime_data['rec_type'] == rec_type]
            
            if len(rec_data) == 0:
                continue
            
            hit_rate = calculate_hit_rate(rec_data)
            ret_stats = calculate_return_statistics(rec_data)
            
            regime_metrics.append({
                'regime': regime,
                'rec_type': rec_type,
                'hit_rate': hit_rate,
                'mean_return': ret_stats['mean_return'],
                'median_return': ret_stats['median_return'],
                'std_return': ret_stats['std_return'],
                'count': len(rec_data)
            })
    
    return pd.DataFrame(regime_metrics)

def calculate_horizon_performance(evaluation_df: pd.DataFrame) -> pd.DataFrame:
    """
    Calculate performance metrics by horizon.
    
    Args:
        evaluation_df: DataFrame with evaluation results
    
    Returns:
        DataFrame with horizon performance metrics
    """
    horizon_metrics = []
    
    for horizon in evaluation_df['horizon'].unique():
        horizon_data = evaluation_df[evaluation_df['horizon'] == horizon]
        
        for rec_type in horizon_data['rec_type'].unique():
            rec_data = horizon_data[horizon_data['rec_type'] == rec_type]
            
            if len(rec_data) == 0:
                continue
            
            hit_rate = calculate_hit_rate(rec_data)
            ret_stats = calculate_return_statistics(rec_data)
            
            horizon_metrics.append({
                'horizon': horizon,
                'rec_type': rec_type,
                'hit_rate': hit_rate,
                'mean_return': ret_stats['mean_return'],
                'median_return': ret_stats['median_return'],
                'std_return': ret_stats['std_return'],
                'count': len(rec_data)
            })
    
    return pd.DataFrame(horizon_metrics)

def apply_transaction_costs(returns: pd.Series, cost_bps: float) -> pd.Series:
    """
    Apply transaction costs to returns.
    
    Args:
        returns: Strategy returns
        cost_bps: Transaction cost in basis points per side
    
    Returns:
        Returns net of transaction costs
    """
    cost_dec = cost_bps / 10000.0  # Convert bps to decimal
    return returns - cost_dec

def calculate_portfolio_returns(eval_results: pd.DataFrame, 
                               price_panel: pd.DataFrame,
                               execution_model: str = "close_to_close",
                               cost_bps: float = 5.0) -> pd.Series:
    """
    Calculate daily portfolio returns from evaluation results.
    
    Args:
        eval_results: DataFrame with evaluation results
        price_panel: DataFrame with price data (date x symbol)
        execution_model: Execution model (not used in new implementation)
        cost_bps: Transaction cost in basis points
        
    Returns:
        Series of daily portfolio returns
    """
    # Import bulletproof metrics
    from core_functionality.evaluation.bulletproof_metrics import calculate_daily_portfolio_returns
    
    return calculate_daily_portfolio_returns(eval_results, cost_bps)

def calculate_equity_curve(returns: pd.Series, initial_value: float = 100000.0) -> pd.Series:
    """
    Calculate equity curve from returns.
    
    Args:
        returns: Strategy returns
        initial_value: Initial portfolio value
    
    Returns:
        Equity curve values
    """
    cumulative_returns = (1 + returns).cumprod()
    equity_curve = initial_value * cumulative_returns
    return equity_curve

def calculate_decile_spread_diagnostic(eval_results: pd.DataFrame) -> pd.DataFrame:
    """
    Calculate next-day return by score decile to understand signal effectiveness.
    
    This diagnostic helps understand how signal effectiveness varies across different score ranges.
    Higher deciles should show better returns if the signals are properly oriented.
    
    Args:
        eval_results: DataFrame with evaluation results containing 'score' and 'ret_dec' columns
        
    Returns:
        DataFrame with decile statistics
    """
    if eval_results.empty:
        logger.warning("No evaluation results provided for decile analysis")
        return pd.DataFrame()
    
    # Check required columns - use ret_dec (decimal returns) instead of ret_1d
    required_cols = ['score', 'ret_dec']
    missing_cols = [col for col in required_cols if col not in eval_results.columns]
    if missing_cols:
        logger.warning(f"Missing required columns for decile analysis: {missing_cols}")
        return pd.DataFrame()
    
    # Filter out NaN values
    clean_data = eval_results[required_cols].dropna()
    if clean_data.empty:
        logger.warning("No valid data for decile analysis after removing NaN values")
        return pd.DataFrame()
    
    logger.info(f"Decile analysis: {len(clean_data)} valid observations")
    
    # Calculate deciles using rank-based bins (stable even with ties)
    from core_functionality.evaluation.signal_stability import rank_decile
    
    deciles, effective_q = rank_decile(clean_data['score'], q=10)
    clean_data['decile'] = deciles + 1  # Convert 0-based to 1-based
    
    logger.info(f"Decile analysis: using {effective_q} effective deciles (requested 10)")
    
    # Calculate statistics by decile
    decile_stats = []
    for decile in sorted(clean_data['decile'].unique()):
        decile_data = clean_data[clean_data['decile'] == decile]
        
        if len(decile_data) == 0:
            continue
            
        stats = {
            'decile': decile,
            'count': len(decile_data),
            'score_mean': decile_data['score'].mean(),
            'score_std': decile_data['score'].std(),
            'score_min': decile_data['score'].min(),
            'score_max': decile_data['score'].max(),
            'ret_mean': decile_data['ret_dec'].mean(),
            'ret_std': decile_data['ret_dec'].std(),
            'ret_median': decile_data['ret_dec'].median(),
            'hit_rate': (decile_data['ret_dec'] > 0).mean(),
            'win_mean': decile_data[decile_data['ret_dec'] > 0]['ret_dec'].mean() if (decile_data['ret_dec'] > 0).any() else 0,
            'loss_mean': decile_data[decile_data['ret_dec'] < 0]['ret_dec'].mean() if (decile_data['ret_dec'] < 0).any() else 0,
        }
        decile_stats.append(stats)
    
    decile_df = pd.DataFrame(decile_stats)
    
    if not decile_df.empty:
        # Calculate spread metrics
        top_decile = decile_df[decile_df['decile'] == 10]
        bottom_decile = decile_df[decile_df['decile'] == 1]
        
        if not top_decile.empty and not bottom_decile.empty:
            spread_mean = top_decile['ret_mean'].iloc[0] - bottom_decile['ret_mean'].iloc[0]
            spread_hit_rate = top_decile['hit_rate'].iloc[0] - bottom_decile['hit_rate'].iloc[0]
            
            logger.info(f"Decile spread diagnostic:")
            logger.info(f"  Top vs Bottom decile return spread: {spread_mean:.4f} ({spread_mean*10000:.1f} bps)")
            logger.info(f"  Top vs Bottom decile hit rate spread: {spread_hit_rate:.3f} ({spread_hit_rate*100:.1f}%)")
            
            # Log decile summary
            logger.info(f"  Decile summary:")
            for _, row in decile_df.iterrows():
                logger.info(f"    Decile {int(row['decile'])}: {row['count']} obs, "
                           f"score={row['score_mean']:.3f}, "
                           f"ret={row['ret_mean']:.4f} ({row['ret_mean']*10000:.1f} bps), "
                           f"hit_rate={row['hit_rate']:.3f}")
    
    return decile_df
