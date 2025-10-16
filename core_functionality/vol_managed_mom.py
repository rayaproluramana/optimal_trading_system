"""
Volatility-Managed Momentum Signal

Normalize momentum by recent volatility to lift IR.
Tends to improve risk-adjusted returns.
"""

from __future__ import annotations
import pandas as pd
import numpy as np
from typing import Optional


def vol_managed_mom(
    prices: pd.DataFrame,
    mom_lookback: int = 20,
    vol_lookback: int = 20,
    min_periods: int = 10,
    **kwargs
) -> pd.DataFrame:
    """
    Compute volatility-managed momentum signal.
    
    Args:
        prices: DataFrame with OHLCV data, index=date, columns=symbols
        mom_lookback: Number of days for momentum calculation
        vol_lookback: Number of days for volatility calculation
        min_periods: Minimum periods required for calculation
        
    Returns:
        DataFrame with vol-managed momentum scores [date x symbol]
    """
    if 'close' not in prices.columns:
        raise ValueError("prices must contain 'close' column")
    
    # Calculate returns
    returns = prices['close'].pct_change()
    
    # Rolling momentum
    momentum = returns.rolling(
        window=mom_lookback,
        min_periods=min_periods
    ).mean()
    
    # Rolling volatility
    volatility = returns.rolling(
        window=vol_lookback,
        min_periods=min_periods
    ).std()
    
    # Volatility-managed signal
    signal = momentum / (volatility + 1e-8)  # Add small epsilon to avoid division by zero
    
    # Handle NaN values
    signal = signal.fillna(0)
    
    return signal


def vol_managed_mom_adaptive(
    prices: pd.DataFrame,
    mom_lookback: int = 20,
    vol_lookback: int = 20,
    min_periods: int = 10,
    vol_floor: float = 0.01,
    vol_ceiling: float = 0.05,
    **kwargs
) -> pd.DataFrame:
    """
    Adaptive volatility-managed momentum with vol bounds.
    
    Args:
        prices: DataFrame with OHLCV data
        mom_lookback: Days for momentum calculation
        vol_lookback: Days for volatility calculation
        min_periods: Minimum periods required
        vol_floor: Minimum volatility threshold
        vol_ceiling: Maximum volatility threshold
        
    Returns:
        DataFrame with adaptive vol-managed momentum scores
    """
    # Get base vol-managed signal
    signal = vol_managed_mom(
        prices, mom_lookback, vol_lookback, min_periods, **kwargs
    )
    
    # Calculate returns and volatility
    returns = prices['close'].pct_change()
    volatility = returns.rolling(
        window=vol_lookback,
        min_periods=min_periods
    ).std()
    
    # Apply volatility bounds
    vol_bounded = volatility.clip(lower=vol_floor, upper=vol_ceiling)
    
    # Recalculate signal with bounded volatility
    momentum = returns.rolling(
        window=mom_lookback,
        min_periods=min_periods
    ).mean()
    
    signal = momentum / (vol_bounded + 1e-8)
    
    # Handle NaN values
    signal = signal.fillna(0)
    
    return signal


def vol_managed_mom_regime(
    prices: pd.DataFrame,
    mom_lookback: int = 20,
    vol_lookback: int = 20,
    regime_lookback: int = 60,
    min_periods: int = 10,
    **kwargs
) -> pd.DataFrame:
    """
    Regime-aware volatility-managed momentum.
    
    Args:
        prices: DataFrame with OHLCV data
        mom_lookback: Days for momentum calculation
        vol_lookback: Days for volatility calculation
        regime_lookback: Days for regime detection
        min_periods: Minimum periods required
        
    Returns:
        DataFrame with regime-aware vol-managed momentum scores
    """
    # Get base vol-managed signal
    signal = vol_managed_mom(
        prices, mom_lookback, vol_lookback, min_periods, **kwargs
    )
    
    # Calculate returns and volatility
    returns = prices['close'].pct_change()
    volatility = returns.rolling(
        window=vol_lookback,
        min_periods=min_periods
    ).std()
    
    # Regime detection (high vol = stress regime)
    regime_vol = volatility.rolling(
        window=regime_lookback,
        min_periods=min_periods
    ).mean()
    
    # Regime adjustment (reduce signal in high vol regimes)
    regime_filter = 1 / (1 + regime_vol * 10)  # Scale factor
    signal = signal * regime_filter
    
    # Handle NaN values
    signal = signal.fillna(0)
    
    return signal




