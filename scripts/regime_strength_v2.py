#!/usr/bin/env python3
"""
Missing-Safe Regime Combiner v2 - Drop-in replacement for Q3 silent failure fix
Prevents regime filter from hard-gating all trades due to missing data
"""
import numpy as np
import pandas as pd
from typing import Dict, List, Tuple, Optional

def _zscore(x: pd.Series, L: int = 252) -> pd.Series:
    """Compute rolling z-scores with winsorization."""
    mu = x.rolling(L, min_periods=max(20, L//5)).mean()
    sd = x.rolling(L, min_periods=max(20, L//5)).std(ddof=1)
    z = (x - mu) / sd
    
    # Winsorize to prevent extreme values
    z = z.clip(lower=z.quantile(0.01), upper=z.quantile(0.99))
    return z

def combine_regime(components: Dict[str, pd.Series], weights: Dict[str, float], 
                  L: int = 252, min_components: int = 2) -> pd.Series:
    """
    Missing-safe regime combination.
    
    Args:
        components: Dict[name -> pd.Series], aligned on date
        weights: Dict[name -> float], sum can be != 1 (we normalize)
        L: Rolling window for z-score calculation
        min_components: Minimum components required for regime calculation
    
    Returns:
        pd.Series: Missing-safe composite regime z-score, not thresholded
    """
    zs, ws = [], []
    
    for k, s in components.items():
        z = _zscore(s.astype(float), L=L)
        valid = z.notna()
        
        if valid.any():
            zs.append(z.where(valid))
            ws.append(pd.Series(weights.get(k, 1.0), index=z.index))
    
    if len(zs) == 0:
        # No valid components - return NaN series
        return pd.Series(np.nan, index=list(components.values())[0].index)
    
    # Combine components
    Z = pd.concat(zs, axis=1)
    W = pd.concat(ws, axis=1)
    
    # Calculate availability
    avail = Z.notna().sum(axis=1)
    
    # Weighted average of available components
    Zhat = (Z.fillna(0) * W.fillna(0)).sum(axis=1) / W.notna().sum(axis=1).clip(lower=1)
    
    # Set to NaN if insufficient components (triggers neutral downstream)
    Zhat[avail < min_components] = np.nan
    
    return Zhat

def regime_scalar(z: pd.Series, perc: float = 0.65, lookback: int = 252,
                 neutral: float = 0.5, floor: float = 0.25) -> pd.Series:
    """
    Convert regime z-score to position size scalar.
    
    Args:
        z: Regime z-score series
        perc: Percentile for adaptive threshold
        lookback: Rolling window for threshold calculation
        neutral: Scalar for unknown regimes
        floor: Minimum position size scalar
    
    Returns:
        pd.Series: Position size scalar in [floor, 1.0]
    """
    # Calculate adaptive threshold
    thr = z.rolling(lookback, min_periods=max(40, lookback//6)).quantile(perc)
    
    # Calculate regime strength relative to threshold
    s = (z - thr)
    
    # Smooth via sigmoid; tune k to adjust steepness
    k = 1.5
    scalar = 1 / (1 + np.exp(-k * s.fillna(0)))
    
    # Map to [floor, 1]
    scaled = floor + (1 - floor) * scalar
    
    # Handle unknown regimes (NaN)
    scaled[z.isna()] = neutral
    
    return scaled.clip(lower=floor, upper=1.0)

def extreme_breakout_bypass(df: pd.DataFrame, vol_q: float = 0.95, 
                           price_q: float = 0.90, size_scale: float = 0.5) -> pd.Series:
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

def stress_day_bypass(df: pd.DataFrame, stress_threshold: float = 0.90) -> pd.Series:
    """
    Detect stress days for bypass rules.
    
    Args:
        df: DataFrame with market return data
        stress_threshold: Quantile threshold for stress days
    
    Returns:
        pd.Series: Stress day flags
    """
    # Check for available return columns
    if 'mkt_ret' in df.columns:
        stress_threshold_value = df['mkt_ret'].abs().quantile(stress_threshold)
        return df['mkt_ret'].abs() >= stress_threshold_value
    elif 'ret' in df.columns:
        # Fallback to strategy returns
        stress_threshold_value = df['ret'].abs().quantile(stress_threshold)
        return df['ret'].abs() >= stress_threshold_value
    else:
        # No return data available - return all False
        return pd.Series([False] * len(df), index=df.index)

def apply_regime_filter_v2(df: pd.DataFrame, regime_components: Dict[str, str],
                          regime_weights: Dict[str, float], config: Dict) -> pd.Series:
    """
    Apply missing-safe regime filter v2.
    
    Args:
        df: DataFrame with regime components
        regime_components: Dict mapping component names to column names
        regime_weights: Dict mapping component names to weights
        config: Configuration dict
    
    Returns:
        pd.Series: Position size scalars
    """
    # Extract regime components
    components = {}
    for name, col in regime_components.items():
        if col in df.columns:
            components[name] = df[col]
    
    # Combine regime components
    regime_z = combine_regime(
        components, 
        regime_weights,
        L=config.get('lookback_days', 252),
        min_components=config.get('min_components', 2)
    )
    
    # Convert to position size scalar
    position_scalar = regime_scalar(
        regime_z,
        perc=config.get('percentile', 0.65),
        lookback=config.get('lookback_days', 252),
        neutral=config.get('neutral_scalar', 0.5),
        floor=config.get('floor_scalar', 0.25)
    )
    
    # Apply extreme breakout bypass
    if config.get('extreme_breakout_bypass', {}).get('enabled', True):
        bypass_flags = extreme_breakout_bypass(
            df,
            vol_q=config.get('extreme_breakout_bypass', {}).get('vol_q', 0.95),
            price_q=config.get('extreme_breakout_bypass', {}).get('price_q', 0.90),
            size_scale=config.get('extreme_breakout_bypass', {}).get('size_scale', 0.5)
        )
        
        # Apply bypass
        position_scalar = position_scalar.where(~bypass_flags, 
                                              config.get('extreme_breakout_bypass', {}).get('size_scale', 0.5))
    
    # Apply stress day overrides
    if config.get('stress_day_overrides', {}).get('enabled', True):
        stress_flags = stress_day_bypass(df, config.get('stress_day_overrides', {}).get('threshold', 0.90))
        
        # On stress days, reduce position size
        stress_scalar = config.get('stress_day_overrides', {}).get('scalar', 0.3)
        position_scalar = position_scalar.where(~stress_flags, stress_scalar)
    
    return position_scalar

# Configuration for regime filter v2
REGIME_CONFIG_V2 = {
    'enabled': True,
    'method': 'missing_safe_scalar',
    'lookback_days': 252,
    'percentile': 0.65,
    'min_components': 2,
    'neutral_scalar': 0.5,
    'floor_scalar': 0.25,
    'extreme_breakout_bypass': {
        'enabled': True,
        'vol_q': 0.95,
        'price_q': 0.90,
        'size_scale': 0.5
    },
    'stress_day_overrides': {
        'enabled': True,
        'threshold': 0.90,
        'scalar': 0.3
    }
}

# Regime components mapping
REGIME_COMPONENTS_V2 = {
    'trend_sma': 'price_vs_sma200',
    'volatility': 'volatility_20',
    'volume': 'volume_ratio',
    'breadth': 'price_vs_sma50'
}

# Regime weights
REGIME_WEIGHTS_V2 = {
    'trend_sma': 0.3,
    'volatility': 0.2,
    'volume': 0.2,
    'breadth': 0.3
}

if __name__ == "__main__":
    print("Missing-Safe Regime Combiner v2")
    print("This fixes the Q3 silent failure by:")
    print("1. Using missing-safe regime combination")
    print("2. Converting to position size scalars (not binary gates)")
    print("3. Handling unknown regimes as neutral (not zero)")
    print("4. Adding extreme breakout bypasses")
    print("5. Adding stress day overrides")
    print("6. Preventing regime filter from hard-gating all trades")
