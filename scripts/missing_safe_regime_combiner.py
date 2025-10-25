#!/usr/bin/env python3
"""
Missing-Safe Regime Combiner Implementation
Fixes the Q3 signal generation failure by making regime detection robust to missing data
"""
import pandas as pd
import numpy as np
from typing import Dict, List, Tuple, Optional

def zscore_rolling(series: pd.Series, window: int = 252) -> pd.Series:
    """Compute rolling z-scores with missing data handling."""
    rolling_mean = series.rolling(window=window, min_periods=min(20, window//4)).mean()
    rolling_std = series.rolling(window=window, min_periods=min(20, window//4)).std()
    
    # Avoid division by zero
    rolling_std = rolling_std.replace(0, np.nan)
    
    z_scores = (series - rolling_mean) / rolling_std
    return z_scores

def winsorize(series: pd.Series, limits: float = 0.01) -> pd.Series:
    """Winsorize series to clip extreme values."""
    if limits <= 0 or limits >= 0.5:
        return series
    
    lower_limit = series.quantile(limits)
    upper_limit = series.quantile(1 - limits)
    
    return series.clip(lower=lower_limit, upper=upper_limit)

def missing_safe_regime_combiner(
    df: pd.DataFrame,
    components: Dict[str, float],
    lookback_days: int = 252,
    min_components: int = 2,
    winsorize_limits: float = 0.01
) -> pd.Series:
    """
    Missing-safe regime strength combiner.
    
    Args:
        df: DataFrame with regime components
        components: Dict of component names and weights
        lookback_days: Rolling window for z-score calculation
        min_components: Minimum components required for regime calculation
        winsorize_limits: Winsorization limits (0.01 = clip top/bottom 1%)
    
    Returns:
        pd.Series: Regime strength values (NaN when insufficient data)
    """
    regime_strength = []
    
    for idx, row in df.iterrows():
        vals = []
        weights = []
        
        # Process each component
        for comp_name, weight in components.items():
            if comp_name not in df.columns:
                continue
                
            comp_series = df[comp_name].iloc[:idx+1]  # Use data up to current point
            
            if len(comp_series) < 20:  # Need minimum data for z-score
                continue
                
            # Compute rolling z-score
            z_scores = zscore_rolling(comp_series, window=min(lookback_days, len(comp_series)))
            
            if idx < len(z_scores):
                z_val = z_scores.iloc[idx]
                
                if not np.isnan(z_val):
                    # Winsorize the z-score
                    winsorized_val = winsorize(pd.Series([z_val]), limits=winsorize_limits).iloc[0]
                    vals.append(winsorized_val)
                    weights.append(weight)
        
        # Calculate regime strength
        if len(vals) >= min_components:
            regime_strength.append(np.average(vals, weights=weights))
        else:
            regime_strength.append(np.nan)
    
    return pd.Series(regime_strength, index=df.index)

def adaptive_regime_threshold(
    regime_strength: pd.Series,
    lookback_days: int = 252,
    percentile: float = 0.65,
    min_coverage_ratio: float = 0.6
) -> pd.Series:
    """
    Compute adaptive regime threshold using rolling percentiles.
    
    Args:
        regime_strength: Regime strength series
        lookback_days: Rolling window for threshold calculation
        percentile: Percentile for threshold (0.65 = 65th percentile)
        min_coverage_ratio: Minimum ratio of non-NaN values required
    
    Returns:
        pd.Series: Adaptive thresholds
    """
    thresholds = []
    
    for idx in range(len(regime_strength)):
        # Get lookback window
        start_idx = max(0, idx - lookback_days + 1)
        window_data = regime_strength.iloc[start_idx:idx+1]
        
        # Check coverage
        non_nan_count = window_data.notna().sum()
        coverage_ratio = non_nan_count / len(window_data)
        
        if coverage_ratio >= min_coverage_ratio:
            # Use percentile threshold
            threshold = window_data.quantile(percentile)
            thresholds.append(threshold)
        else:
            # Insufficient coverage - use neutral threshold
            thresholds.append(0.0)  # Neutral threshold
    
    return pd.Series(thresholds, index=regime_strength.index)

def extreme_breakout_bypass(
    df: pd.DataFrame,
    vol_q: float = 0.95,
    price_q: float = 0.90,
    size_scale: float = 0.50
) -> pd.Series:
    """
    Detect extreme breakouts that should bypass regime filter.
    
    Args:
        df: DataFrame with breakout and volume data
        vol_q: Volume breakout quantile threshold
        price_q: Price breakout quantile threshold
        size_scale: Size scaling factor for bypassed signals
    
    Returns:
        pd.Series: Bypass flags (True = bypass regime filter)
    """
    bypass_flags = []
    
    for idx, row in df.iterrows():
        # Check if we have enough data for quantile calculation
        if idx < 50:  # Need minimum data
            bypass_flags.append(False)
            continue
        
        # Calculate rolling quantiles
        vol_data = df['volume_breakout'].iloc[:idx+1]
        price_data = df['breakout_up'].iloc[:idx+1]
        
        vol_threshold = vol_data.quantile(vol_q)
        price_threshold = price_data.quantile(price_q)
        
        # Check current values
        current_vol = row.get('volume_breakout', 0)
        current_price = row.get('breakout_up', 0)
        
        # Extreme breakout bypass
        if current_vol >= vol_threshold and current_price >= price_threshold:
            bypass_flags.append(True)
        else:
            bypass_flags.append(False)
    
    return pd.Series(bypass_flags, index=df.index)

def apply_regime_filter_with_bypass(
    df: pd.DataFrame,
    regime_components: Dict[str, float],
    regime_config: Dict
) -> pd.Series:
    """
    Apply regime filter with failsafe bypasses.
    
    Args:
        df: DataFrame with regime components and breakout data
        regime_components: Dict of component names and weights
        regime_config: Configuration dict with regime filter settings
    
    Returns:
        pd.Series: Final regime filter flags (True = allow signal)
    """
    # 1. Compute missing-safe regime strength
    regime_strength = missing_safe_regime_combiner(
        df, 
        regime_components,
        lookback_days=regime_config.get('lookback_days', 252),
        min_components=regime_config.get('min_components_present', 2),
        winsorize_limits=regime_config.get('winsorize_limits', 0.01)
    )
    
    # 2. Compute adaptive threshold
    threshold = adaptive_regime_threshold(
        regime_strength,
        lookback_days=regime_config.get('lookback_days', 252),
        percentile=regime_config.get('percentile', 0.65),
        min_coverage_ratio=regime_config.get('min_coverage_ratio', 0.6)
    )
    
    # 3. Basic regime filter
    regime_pass = regime_strength > threshold
    
    # 4. Extreme breakout bypass
    if regime_config.get('extreme_breakout_bypass', {}).get('enabled', True):
        bypass_flags = extreme_breakout_bypass(
            df,
            vol_q=regime_config.get('extreme_breakout_bypass', {}).get('vol_q', 0.95),
            price_q=regime_config.get('extreme_breakout_bypass', {}).get('price_q', 0.90),
            size_scale=regime_config.get('extreme_breakout_bypass', {}).get('size_scale', 0.50)
        )
        
        # Apply bypass
        regime_pass = regime_pass | bypass_flags
    
    # 5. Unknown regime handling
    unknown_regime_policy = regime_config.get('unknown_regime_policy', {}).get('action', 'neutral')
    unknown_regime_mask = regime_strength.isna()
    
    if unknown_regime_policy == 'neutral':
        # Allow signals but with reduced size (handled downstream)
        regime_pass = regime_pass | unknown_regime_mask
    elif unknown_regime_policy == 'small_on':
        # Always allow small positions
        regime_pass = regime_pass | unknown_regime_mask
    # 'block' policy: don't modify regime_pass (blocks unknown regimes)
    
    return regime_pass

# Example usage and configuration
REGIME_CONFIG = {
    'enabled': True,
    'method': 'adaptive_percentile',
    'lookback_days': 252,
    'percentile': 0.65,
    'min_components_present': 2,
    'min_coverage_ratio': 0.6,
    'winsorize_limits': 0.01,
    'neutral_position_scale': 0.50,
    'extreme_breakout_bypass': {
        'enabled': True,
        'vol_q': 0.95,
        'price_q': 0.90,
        'size_scale': 0.50
    },
    'unknown_regime_policy': {
        'action': 'neutral'  # neutral | small_on | block
    }
}

REGIME_COMPONENTS = {
    'trend_sma': 0.3,      # Trend component
    'volatility_20': 0.2,   # Volatility regime (inverted)
    'volume_ratio': 0.2,    # Volume regime
    'price_vs_sma50': 0.3   # Breadth component
}

if __name__ == "__main__":
    print("Missing-Safe Regime Combiner Implementation")
    print("This fixes the Q3 signal generation failure by:")
    print("1. Making regime detection robust to missing data")
    print("2. Using adaptive thresholds instead of static ones")
    print("3. Adding failsafe bypasses for extreme conditions")
    print("4. Handling unknown regimes gracefully")

