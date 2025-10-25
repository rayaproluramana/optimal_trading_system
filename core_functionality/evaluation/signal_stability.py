"""
Signal stability metrics for analyzing signal quality and consistency.

This module provides tools to measure signal stability through rank autocorrelation,
top-K turnover, and score half-life analysis.
"""

import numpy as np
import pandas as pd
import logging
from scipy.stats import spearmanr

logger = logging.getLogger(__name__)

def signal_stability_metrics(signals: pd.DataFrame, score_col: str = "score", top_k: int = 10) -> dict:
    """
    Calculate comprehensive signal stability metrics.
    
    Args:
        signals: DataFrame with signal data (columns: asof, symbol, score_col)
        score_col: Name of the score column to analyze
        top_k: Number of top signals for turnover calculation
        
    Returns:
        Dictionary with stability metrics
    """
    logger.info(f"Calculating signal stability metrics for {len(signals)} signals")
    
    # Prepare data with column name tolerance
    df = signals.copy()
    if "asof" not in df.columns and "date" in df.columns:
        df = df.rename(columns={"date": "asof"})
    
    missing = {"asof", "symbol", score_col} - set(df.columns)
    if missing:
        raise ValueError(
            f"signal_stability_metrics: missing {missing}; have {sorted(df.columns)}"
        )
    
    df = df[["asof", "symbol", score_col]].copy()
    df = df[df[score_col].notna()]  # Ignore NaNs for stability calculation
    
    if len(df) == 0:
        logger.warning("No valid signals for stability calculation")
        return {
            "rank_autocorr_mean": np.nan,
            "rank_autocorr_median": np.nan,
            "turnover_mean": np.nan,
            "turnover_median": np.nan,
            "score_half_life_days_median": np.nan,
            "rsa_days": 0,
            "turnover_days": 0,
            "hl_symbols": 0,
        }
    
    logger.info(f"Using {len(df)} valid signals for stability analysis")
    
    # 1) Rank-autocorr across symbols per day
    daily_rsa = []
    prev_index = np.sort(df["asof"].unique())
    prev_map = dict(zip(prev_index[1:], prev_index[:-1]))
    
    for t, g in df.groupby("asof"):
        if t not in prev_map:
            continue
            
        g_prev = df[df["asof"] == prev_map[t]]
        merged = (g[["symbol", score_col]]
                  .merge(g_prev[["symbol", score_col]], on="symbol", suffixes=("", "_prev")))
        
        if len(merged) >= 5:  # Need at least 5 symbols for correlation
            try:
                rho, _ = spearmanr(merged[score_col], merged[f"{score_col}_prev"])
                if np.isfinite(rho):
                    daily_rsa.append((t, rho))
            except Exception as e:
                logger.debug(f"Error calculating rank autocorr for {t}: {e}")
    
    rsa_series = pd.Series({t: v for t, v in daily_rsa}).sort_index()
    
    # 2) Top-K turnover per day
    turnover = []
    ranked = (df.assign(rank=df.groupby("asof")[score_col]
                       .rank(ascending=False, method="first"))
                .query("rank <= @top_k"))
    
    by_day = {t: set(g["symbol"]) for t, g in ranked.groupby("asof")}
    prev = None
    
    for t in sorted(by_day.keys()):
        cur = by_day[t]
        if prev is not None and (len(cur | prev) > 0):
            to = 1.0 - len(cur & prev) / len(cur | prev)
            turnover.append((t, to))
        prev = cur
    
    turnover_series = pd.Series({t: v for t, v in turnover}).sort_index()
    
    # 3) Score half-life (per symbol AR(1); then median across symbols)
    hl = []
    for sym, g in df.groupby("symbol"):
        s = g.sort_values("asof")[score_col].astype(float)
        
        if len(s) < 10:  # Need at least 10 observations for AR(1)
            continue
            
        # Standardize scores
        s_mean = s.mean()
        s_std = s.std(ddof=0)
        if s_std < 1e-12:  # Avoid division by zero
            continue
            
        s_std = (s - s_mean) / s_std
        
        # Calculate AR(1) coefficient
        try:
            num = np.dot(s_std[1:], s_std[:-1])
            den = np.dot(s_std[:-1], s_std[:-1]) + 1e-12
            phi = np.clip(num / den, 0.0, 0.999)
            
            # Calculate half-life
            if phi > 0:
                h = np.log(2) / np.abs(np.log(phi))
                if np.isfinite(h):
                    hl.append(h)
        except Exception as e:
            logger.debug(f"Error calculating half-life for {sym}: {e}")
    
    hl_median = float(np.median(hl)) if hl else np.nan
    
    # Compile results
    results = {
        "rank_autocorr_mean": float(rsa_series.mean()) if not rsa_series.empty else np.nan,
        "rank_autocorr_median": float(rsa_series.median()) if not rsa_series.empty else np.nan,
        "turnover_mean": float(turnover_series.mean()) if not turnover_series.empty else np.nan,
        "turnover_median": float(turnover_series.median()) if not turnover_series.empty else np.nan,
        "score_half_life_days_median": hl_median,
        "rsa_days": int(rsa_series.size),
        "turnover_days": int(turnover_series.size),
        "hl_symbols": int(len(hl)),
    }
    
    logger.info(f"Signal stability metrics calculated:")
    logger.info(f"  Rank autocorr: {results['rank_autocorr_mean']:.3f} mean, {results['rank_autocorr_median']:.3f} median")
    logger.info(f"  Top-K turnover: {results['turnover_mean']:.3f} mean, {results['turnover_median']:.3f} median")
    logger.info(f"  Score half-life: {results['score_half_life_days_median']:.1f} days")
    
    return results

def rank_decile(s: pd.Series, q: int = 10) -> tuple:
    """
    Create rank-based deciles that are stable even with ties.
    
    Args:
        s: Series to create deciles for
        q: Number of deciles (default 10)
        
    Returns:
        Tuple of (deciles, effective_q)
    """
    r = s.rank(method="first", na_option="keep")
    
    # Guard: need at least q unique finite values to form q deciles
    uniq = r.dropna().nunique()
    if uniq < q:
        # Fall back to equal-count bins with smaller q
        q_eff = max(2, min(int(uniq), q))
    else:
        q_eff = q
    
    # Use integer cut on ranks (stable even with ties)
    pct = r / r.max()
    dec = (pct * q_eff).apply(np.floor).clip(0, q_eff - 1).astype("Int64")  # 0..q_eff-1
    
    return dec, q_eff

def log_signal_stability_summary(stability_results: dict):
    """
    Log a formatted summary of signal stability metrics.
    
    Args:
        stability_results: Results from signal_stability_metrics()
    """
    logger.info("=" * 60)
    logger.info("SIGNAL STABILITY METRICS")
    logger.info("=" * 60)
    
    # Rank autocorrelation
    rsa_mean = stability_results.get("rank_autocorr_mean", np.nan)
    rsa_median = stability_results.get("rank_autocorr_median", np.nan)
    rsa_days = stability_results.get("rsa_days", 0)
    
    if np.isfinite(rsa_mean):
        logger.info(f"Rank Autocorr (1D): mean={rsa_mean:.3f}, median={rsa_median:.3f}, days={rsa_days}")
    else:
        logger.info(f"Rank Autocorr (1D): N/A (insufficient overlap)")
    
    # Top-K turnover
    turnover_mean = stability_results.get("turnover_mean", np.nan)
    turnover_median = stability_results.get("turnover_median", np.nan)
    turnover_days = stability_results.get("turnover_days", 0)
    
    if np.isfinite(turnover_mean):
        logger.info(f"Top-K Turnover:     mean={turnover_mean:.3f}, median={turnover_median:.3f}, days={turnover_days}")
    else:
        logger.info(f"Top-K Turnover:     N/A (insufficient overlap)")
    
    # Score half-life
    hl_median = stability_results.get("score_half_life_days_median", np.nan)
    hl_symbols = stability_results.get("hl_symbols", 0)
    
    if np.isfinite(hl_median):
        logger.info(f"Score Half-Life:    median={hl_median:.1f} days (symbols={hl_symbols})")
    else:
        logger.info(f"Score Half-Life:    N/A (insufficient data)")
    
    logger.info("=" * 60)
