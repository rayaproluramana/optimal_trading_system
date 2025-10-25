"""
PIT-Safe Technical Indicators
=============================

Drop-in replacement for broken indicator calculations.
All indicators are computed per symbol, then shifted(1) where used for entry-day gating to prevent leakage.

Assumptions:
- Long format dataframe df with columns: date, symbol, open, high, low, close, volume
- Data sorted by symbol, date. One row per symbol,date.
- All indicators computed per symbol, then shifted(1) where used for entry-day gating
"""

import numpy as np
import pandas as pd
import logging
from typing import Dict, List, Tuple

logger = logging.getLogger(__name__)

def _zscore_rolling(x: pd.Series, L: int = 252) -> pd.Series:
    """
    Computes rolling z-score and winsorizes the tails.
    """
    if len(x) < max(20, L // 5):
        return pd.Series(np.nan, index=x.index)
    
    mu = x.rolling(L, min_periods=max(20, L // 5)).mean()
    sd = x.rolling(L, min_periods=max(20, L // 5)).std(ddof=1)
    z = (x - mu) / sd
    
    # Winsorize to prevent single-component spikes
    lower_bound = z.quantile(0.01)
    upper_bound = z.quantile(0.99)
    return z.clip(lower=lower_bound, upper=upper_bound)

def combine_regime_components(components_data: Dict[str, pd.Series],
                              weights: Dict[str, float],
                              lookback_days_zscore: int = 252,
                              winsorize_limits: float = 0.01,
                              min_components_for_composite: int = 2) -> pd.Series:
    """
    Combines multiple regime components into a single, missing-safe composite regime strength.
    Each component is z-scored and winsorized before combination.
    """
    if not components_data:
        return pd.Series(dtype=float)

    # Align all series by date
    aligned_index = None
    for s in components_data.values():
        if aligned_index is None:
            aligned_index = s.index
        else:
            aligned_index = aligned_index.union(s.index)
    
    if aligned_index is None or aligned_index.empty:
        return pd.Series(dtype=float)

    z_scores = {}
    for name, series in components_data.items():
        # Ensure series is float type for calculations
        series_float = series.astype(float)
        z = _zscore_rolling(series_float, L=lookback_days_zscore)
        
        # Winsorize again after z-scoring to handle any extreme values
        if not z.empty and z.count() > 0:
            lower_bound = z.quantile(winsorize_limits)
            upper_bound = z.quantile(1 - winsorize_limits)
            z_scores[name] = z.clip(lower=lower_bound, upper=upper_bound).reindex(aligned_index)
        else:
            z_scores[name] = pd.Series(np.nan, index=aligned_index)

    # Combine z-scores using weights, handling NaNs gracefully
    composite_series = pd.Series(np.nan, index=aligned_index)
    
    for date in aligned_index:
        daily_vals = []
        daily_weights = []
        for name in components_data.keys():
            if name in z_scores and pd.notna(z_scores[name].get(date)):
                daily_vals.append(z_scores[name].get(date))
                daily_weights.append(weights.get(name, 1.0)) # Default weight 1.0 if not specified

        if len(daily_vals) >= min_components_for_composite:
            composite_series.loc[date] = np.average(daily_vals, weights=daily_weights)
        # If less than min_components_for_composite, it remains NaN, triggering neutral handling downstream

    return composite_series

def regime_scalar(composite_regime_z: pd.Series,
                  percentile_threshold: float = 0.65,
                  lookback_days_threshold: int = 252,
                  neutral_scalar_value: float = 0.5,
                  floor_scalar_value: float = 0.25,
                  steepness_k: float = 1.5) -> pd.Series:
    """
    Converts a composite regime z-score into a scalar between floor_scalar_value and 1.0.
    Uses an adaptive rolling percentile threshold. NaN inputs result in neutral_scalar_value.
    """
    if composite_regime_z.empty:
        return pd.Series(dtype=float)

    # Calculate adaptive rolling threshold
    adaptive_threshold = composite_regime_z.rolling(
        lookback_days_threshold, min_periods=max(40, lookback_days_threshold // 6)
    ).quantile(percentile_threshold)

    # Calculate difference from threshold
    s = (composite_regime_z - adaptive_threshold)

    # Apply sigmoid to smooth the transition
    scalar = 1 / (1 + np.exp(-steepness_k * s.fillna(0)))

    # Map to [floor_scalar_value, 1]
    scaled_scalar = floor_scalar_value + (1 - floor_scalar_value) * scalar

    # Handle unknown (NaN) regimes
    scaled_scalar[composite_regime_z.isna()] = neutral_scalar_value

    return scaled_scalar.clip(lower=floor_scalar_value, upper=1.0)

def compute_atr(df: pd.DataFrame, n: int = 14, eps: float = 1e-8) -> pd.DataFrame:
    """
    Wilder ATR (never zeroed by flat bars)
    
    Args:
        df: DataFrame with OHLCV data
        n: ATR period (default 14)
        eps: Small epsilon to prevent exact zeros
    
    Returns:
        DataFrame with 'atr' and 'atr_entry' columns added
    """
    df = df.copy()
    df['prev_close'] = df.groupby('symbol')['close'].shift(1)

    tr1 = df['high'] - df['low']
    tr2 = (df['high'] - df['prev_close']).abs()
    tr3 = (df['low']  - df['prev_close']).abs()
    df['tr'] = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)

    # Wilder smoothing (EMA(alpha=1/n)) with safe warmup
    def _wilder(x):
        if x.isna().all():
            return x
        s = x.ewm(alpha=1.0/n, adjust=False, min_periods=n).mean()
        return s

    df['atr_raw'] = df.groupby('symbol')['tr'].apply(_wilder).reset_index(level=0, drop=True)
    # Guard against exact zeros from flat data
    df['atr'] = (df['atr_raw'].fillna(0) + eps)

    # If you reference ATR for today's entry sizing, use atr_entry = atr.shift(1) to be PIT-safe
    df['atr_entry'] = df.groupby('symbol')['atr'].shift(1)
    
    logger.info(f"ATR computed: min={df['atr'].min():.6f}, max={df['atr'].max():.6f}, non_zero={df['atr'].gt(eps).sum()}")
    
    return df.drop(columns=['prev_close','tr','atr_raw'])


def compute_regime_strength(
    df: pd.DataFrame,
    symbol_col="symbol",
    date_col="date",
    price_col="close",            # or "adj_close" if you use adjusted prices everywhere
    fast_win=50,
    slow_win=200,
    fast_min=30,                  # min_periods for fast MA
    slow_min=100,                 # min_periods for slow MA
    smooth_ewm_halflife=5,        # smooth the ts_flag per-name
    breadth_ewm_halflife=5,       # smooth breadth over days
    adaptive=True,                # adapt windows if history is short
    missing_safe=True,            # use missing-safe regime combiner
) -> pd.DataFrame:
    """
    Drop-in: PIT-safe adaptive regime strength
    
    Returns a DataFrame with regime_strength column aligned to df.index with values in [0,1].
    PIT-safe: everything shift(1) before use.
    
    Args:
        df: DataFrame with OHLCV data
        symbol_col: Column name for symbol grouping
        date_col: Column name for date grouping  
        price_col: Column name for price (close or adj_close)
        fast_win: Fast MA window (default 50)
        slow_win: Slow MA window (default 200)
        fast_min: Min periods for fast MA (default 30)
        slow_min: Min periods for slow MA (default 100)
        smooth_ewm_halflife: Smoothing halflife for time-series flag (default 5)
        breadth_ewm_halflife: Smoothing halflife for breadth (default 5)
        adaptive: Adapt windows if history is short (default True)
    
    Returns:
        DataFrame with regime_strength and regime_strength_entry columns added
    """
    df = df.copy()
    df = df.sort_values([symbol_col, date_col]).copy()
    g  = df.groupby(symbol_col, sort=False)

    # --- helper: adaptive rolling per symbol ---
    def _ma_pair(x: pd.Series):
        n = len(x)
        if adaptive:
            if n < slow_min:             # very short history
                f = max(10, int(round(0.20 * n)))
                s = max(30, int(round(0.60 * n)))
                fmin = max(7, int(0.6 * f))
                smin = max(20, int(0.6 * s))
            elif n < slow_win:           # medium history
                f = max(fast_min, int(round(0.30 * n)))
                s = max(slow_min, int(round(0.75 * n)))
                fmin = max(int(0.6*f), fast_min)
                smin = max(int(0.6*s), slow_min)
            else:                         # full history
                f, s, fmin, smin = fast_win, slow_win, fast_min, slow_min
        else:
            f, s, fmin, smin = fast_win, slow_win, fast_min, slow_min

        sma_fast = x.rolling(f, min_periods=fmin).mean()
        sma_slow = x.rolling(s, min_periods=smin).mean()
        return pd.DataFrame({"sma_fast": sma_fast, "sma_slow": sma_slow})

    ma_results = []
    for symbol, group in g:
        ma_pair = _ma_pair(group[price_col])
        ma_pair.index = group.index
        ma_results.append(ma_pair)
    
    ma = pd.concat(ma_results)
    # align back to df index
    ma = ma.reindex(df.index)
    # PIT-safe: compare on t using data up to t-1
    sma_f = ma["sma_fast"].shift(1)
    sma_s = ma["sma_slow"].shift(1)

    ts_flag = (sma_f > sma_s).astype(float)
    # keep NaN where either MA is NaN; don't fill with 0 yet
    ts_flag[~np.isfinite(sma_f) | ~np.isfinite(sma_s)] = np.nan

    # smooth per name to dampen whipsaws (still PIT-safe due to shift above)
    ts_flag_smooth_results = []
    for symbol, group in g:
        # Get ts_flag values for this group
        group_ts_flag = ts_flag.loc[group.index]
        smooth_series = group_ts_flag.ewm(halflife=smooth_ewm_halflife, adjust=False).mean()
        ts_flag_smooth_results.append(smooth_series)
    
    ts_flag_smooth = pd.concat(ts_flag_smooth_results)
    ts_flag_smooth = ts_flag_smooth.reindex(df.index)

    # cross-sectional breadth: mean of valid ts_flags per day
    breadth = ts_flag.groupby(df[date_col]).mean()
    # smooth and broadcast back to rows
    breadth_smooth = breadth.ewm(halflife=breadth_ewm_halflife, adjust=False).mean()
    breadth_on_rows = df[date_col].map(breadth_smooth)

    # Use missing-safe regime combiner if enabled
    if missing_safe:
        # Prepare components for missing-safe combination
        components_data = {
            'ts_flag': ts_flag_smooth,
            'breadth': breadth_on_rows
        }
        weights = {
            'ts_flag': 0.7,
            'breadth': 0.3
        }
        
        # Combine using missing-safe approach
        composite_z = combine_regime_components(
            components_data, 
            weights,
            lookback_days_zscore=252,
            min_components_for_composite=1  # Allow single component
        )
        
        # Convert to scalar regime strength
        regime = regime_scalar(
            composite_z,
            percentile_threshold=0.65,
            neutral_scalar_value=0.5,
            floor_scalar_value=0.25
        )
    else:
        # Original composite regime ∈ [0,1]
        regime = 0.7 * ts_flag_smooth.fillna(0.5) + 0.3 * breadth_on_rows.fillna(0.5)
        regime = regime.clip(0.0, 1.0)

    df['regime_strength'] = regime
    
    # For gating on entry-day, use shifted version (PIT-safe)
    df['regime_strength_entry'] = df.groupby(symbol_col)['regime_strength'].shift(1)
    
    logger.info(f"Regime strength computed: min={df['regime_strength'].min():.3f}, max={df['regime_strength'].max():.3f}, std={df['regime_strength'].std():.3f}")
    
    return df


def compute_breakout_up_score(
    df: pd.DataFrame,
    lookback: int = 20,  # typical 20-day high
    near_band_atr: float = 0.30
) -> pd.DataFrame:
    """
    Breakout score (Donchian + ATR normalization + near-break band)
    
    Args:
        df: DataFrame with OHLCV data and ATR
        lookback: Days for rolling high (default 20)
        near_band_atr: ATR multiple for near-breakout band (default 0.30)
    
    Returns:
        DataFrame with breakout_up_score added
    """
    df = df.copy()
    g = df.groupby('symbol')

    # Prior breakout level (yesterday's rolling high)
    df['prior_high'] = g['high'].transform(lambda s: s.rolling(lookback, min_periods=max(5, lookback//3)).max()).shift(1)

    # Distance to breakout expressed in ATRs (PIT-safe atr_entry)
    # Requires compute_atr called earlier
    atr = df['atr_entry'].replace(0, np.nan)
    dist_atr = (df['close'] - df['prior_high']) / atr
    # Score: >0 if above prior high; ~0 near; negative below (clip to 0 for "up" score)
    raw_score = dist_atr.clip(lower=-5, upper=5)

    # Near-breakout uplift: inside 0..near_band_atr below prior_high counts proportionally
    near_mask = (df['close'] < df['prior_high']) & (df['prior_high'] - df['close'] <= near_band_atr*atr.fillna(np.inf))
    near_part = ((near_band_atr*atr - (df['prior_high'] - df['close'])) / (near_band_atr*atr)).where(near_mask, 0.0)

    # Final 0..1 score: sigmoid-ish normalization of raw_score plus near weight
    # Simple bounded mapping without fancy constants
    base = (raw_score + 1.0) / 2.0  # maps [-1, +1] -> [0,1]; above +1 ATR over high saturates near 1
    df['breakout_up_score'] = (base.clip(0,1) + 0.25*near_part.clip(0,1)).clip(0,1)

    logger.info(f"Breakout score computed: min={df['breakout_up_score'].min():.3f}, max={df['breakout_up_score'].max():.3f}, q90={df['breakout_up_score'].quantile(0.9):.3f}")
    
    return df.drop(columns=['prior_high'])


def compute_volume_multiple(df: pd.DataFrame) -> pd.DataFrame:
    """
    Volume multiple (PIT-safe median reference)
    
    Args:
        df: DataFrame with OHLCV data
    
    Returns:
        DataFrame with volume_multiple added
    """
    df = df.copy()
    g = df.groupby('symbol')
    
    # Adaptive window based on available data
    def _adaptive_vol_ref(s: pd.Series):
        n = len(s)
        if n < 10:
            # Very short history - use simple mean
            return s.rolling(n, min_periods=max(1, n//2)).mean()
        elif n < 30:
            # Short history - use shorter window
            return s.rolling(min(20, n), min_periods=max(5, n//3)).median()
        else:
            # Full history - use standard 60-day window
            return s.rolling(60, min_periods=30).median()
    
    vol_ref = g['volume'].transform(_adaptive_vol_ref).shift(1)
    df['volume_multiple'] = (df['volume'] / vol_ref).clip(lower=0.01, upper=10.0)
    
    logger.info(f"Volume multiple computed: min={df['volume_multiple'].min():.3f}, max={df['volume_multiple'].max():.3f}, p95={df['volume_multiple'].quantile(0.95):.3f}")
    
    return df


def enrich_and_gate(df: pd.DataFrame, cfg) -> pd.DataFrame:
    """
    Stitching & gating (vectorized, no boolean traps)
    
    Args:
        df: DataFrame with OHLCV data
        cfg: Configuration object with threshold parameters
    
    Returns:
        DataFrame with all indicators and gate results
    """
    logger.info("Starting indicator computation and gating...")
    
    # Compute all indicators
    df = compute_atr(df, n=14)
    df = compute_regime_strength(df)
    df = compute_volume_multiple(df)
    df = compute_breakout_up_score(df, lookback=20, near_band_atr=0.30)

    # PIT-safe entry fields
    score = df['breakout_up_score']
    volm  = df['volume_multiple']
    reg   = df['regime_strength_entry']  # shifted(1)
    wkly  = (df['close'] > df.groupby('symbol')['close'].transform(lambda s: s.rolling(100, min_periods=30).mean()).shift(1)).fillna(False)

    # Vectorized gating (no boolean traps)
    passed = (score >= cfg.breakout_thr) & (volm >= cfg.volume_thr) & (reg >= cfg.regime_thr) & wkly

    # Tripwires
    assert (df['atr_entry'] > 0).any(), "ATR is zero across board."
    assert df['regime_strength'].std() > 0.05, "Regime strength not varying."
    assert score.quantile(0.9) > 0.2, "Breakout scores too compressed."
    assert passed.any(), "No passers; check thresholds and indicator plumbing."

    df['passed_gates'] = passed
    
    logger.info(f"Gating complete: {passed.sum()} passers out of {len(df)} total signals")
    
    return df


def sanity_check_indicators(df: pd.DataFrame) -> dict:
    """
    Sanity prints (instant validation before any backtest)
    
    Args:
        df: DataFrame with computed indicators
    
    Returns:
        Dictionary with sanity check results
    """
    # Get latest date data
    q = df[df['date'] == df['date'].max()]
    
    results = {
        'atr_positive_share': (q['atr_entry'] > 0).mean(),
        'regime_mean': q['regime_strength'].mean(),
        'regime_std': q['regime_strength'].std(),
        'breakout_q50': q['breakout_up_score'].quantile(0.5),
        'breakout_q90': q['breakout_up_score'].quantile(0.9),
        'vol_mult_mean': q['volume_multiple'].mean(),
        'vol_mult_p95': q['volume_multiple'].quantile(0.95),
        'passers_today': int(q['passed_gates'].sum())
    }
    
    print("=== INDICATOR SANITY CHECK ===")
    print(f"ATR>0 share: {results['atr_positive_share']:.3f}")
    print(f"Regime mean/std: {results['regime_mean']:.3f} / {results['regime_std']:.3f}")
    print(f"Breakout score q50/q90: {results['breakout_q50']:.3f} / {results['breakout_q90']:.3f}")
    print(f"Vol mult mean/p95: {results['vol_mult_mean']:.3f} / {results['vol_mult_p95']:.3f}")
    print(f"Passers today: {results['passers_today']}")
    
    # Health checks
    health_checks = {
        'atr_healthy': results['atr_positive_share'] >= 0.95,
        'regime_healthy': results['regime_std'] >= 0.10,
        'breakout_healthy': results['breakout_q90'] >= 0.35,
        'volume_healthy': results['vol_mult_p95'] >= 1.5,
        'flow_healthy': 4 <= results['passers_today'] <= 12
    }
    
    print("\n=== HEALTH CHECKS ===")
    for check, passed in health_checks.items():
        status = "PASS" if passed else "FAIL"
        print(f"{status} {check}: {passed}")
    
    results['health_checks'] = health_checks
    results['overall_healthy'] = all(health_checks.values())
    
    return results


# Configuration class for thresholds
class IndicatorConfig:
    def __init__(self, breakout_thr=0.35, volume_thr=1.20, regime_thr=0.60):
        self.breakout_thr = breakout_thr
        self.volume_thr = volume_thr
        self.regime_thr = regime_thr
