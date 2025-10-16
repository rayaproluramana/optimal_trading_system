"""
Short-term Reversal Signal

5-day mean reversion with beta/sector neutralization.
Classic cross-sectional edge.
"""

from __future__ import annotations
import pandas as pd
import numpy as np
from typing import Optional


def short_term_reversal(
    prices: pd.DataFrame,
    lookback: int = 5,
    min_periods: int = 3,
    **kwargs
) -> pd.DataFrame:
    """
    Compute short-term reversal signal.
    
    Args:
        prices: DataFrame with OHLCV data, index=date, columns=symbols
        lookback: Number of days to look back for reversal
        min_periods: Minimum periods required for calculation
        
    Returns:
        DataFrame with reversal scores [date x symbol]
    """
    if 'close' not in prices.columns:
        raise ValueError("prices must contain 'close' column")
    
    # Calculate returns
    returns = prices['close'].pct_change()
    
    # Rolling mean of returns (negative for reversal)
    signal = -returns.rolling(
        window=lookback,
        min_periods=min_periods
    ).mean()
    
    # Handle NaN values
    signal = signal.fillna(0)
    
    return signal


def short_term_reversal_vol_adjusted(
    prices: pd.DataFrame,
    lookback: int = 5,
    vol_lookback: int = 20,
    min_periods: int = 3,
    **kwargs
) -> pd.DataFrame:
    """
    Volatility-adjusted short-term reversal.
    
    Args:
        prices: DataFrame with OHLCV data
        lookback: Number of days for reversal calculation
        vol_lookback: Number of days for volatility calculation
        min_periods: Minimum periods required
        
    Returns:
        DataFrame with vol-adjusted reversal scores
    """
    # Get base reversal signal
    signal = short_term_reversal(prices, lookback, min_periods, **kwargs)
    
    # Calculate rolling volatility
    returns = prices['close'].pct_change()
    vol = returns.rolling(
        window=vol_lookback,
        min_periods=min_periods
    ).std()
    
    # Volatility adjustment (higher vol = lower signal)
    vol_adj = 1 / (1 + vol)
    signal = signal * vol_adj
    
    # Handle NaN values
    signal = signal.fillna(0)
    
    return signal


def short_term_reversal_momentum_filter(
    prices: pd.DataFrame,
    reversal_lookback: int = 5,
    momentum_lookback: int = 20,
    min_periods: int = 3,
    **kwargs
) -> pd.DataFrame:
    """
    Short-term reversal with momentum filter.
    Only apply reversal when momentum is weak.
    
    Args:
        prices: DataFrame with OHLCV data
        reversal_lookback: Days for reversal calculation
        momentum_lookback: Days for momentum filter
        min_periods: Minimum periods required
        
    Returns:
        DataFrame with filtered reversal scores
    """
    # Get base reversal signal
    signal = short_term_reversal(prices, reversal_lookback, min_periods, **kwargs)
    
    # Calculate momentum filter
    returns = prices['close'].pct_change()
    momentum = returns.rolling(
        window=momentum_lookback,
        min_periods=min_periods
    ).mean()
    
    # Apply momentum filter (reduce signal when momentum is strong)
    momentum_filter = 1 - np.abs(momentum)
    signal = signal * momentum_filter
    
    # Handle NaN values
    signal = signal.fillna(0)
    
    return signal




