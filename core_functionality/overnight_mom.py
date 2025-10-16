"""
Overnight Momentum Signal

Close-to-next-open momentum, robust and often underused.
Pairs well with day reversal strategies.
"""

from __future__ import annotations
import pandas as pd
import numpy as np
from typing import Optional


def overnight_mom(
    prices: pd.DataFrame,
    lookback: int = 5,
    min_periods: int = 3,
    **kwargs
) -> pd.DataFrame:
    """
    Compute overnight momentum signal.
    
    Args:
        prices: DataFrame with OHLCV data, index=date, columns=symbols
        lookback: Number of days to look back for momentum
        min_periods: Minimum periods required for calculation
        
    Returns:
        DataFrame with overnight momentum scores [date x symbol]
    """
    if 'close' not in prices.columns or 'open' not in prices.columns:
        raise ValueError("prices must contain 'close' and 'open' columns")
    
    # Calculate overnight returns (close to next open)
    overnight_ret = prices['open'] / prices['close'].shift(1) - 1
    
    # Rolling mean of overnight returns
    signal = overnight_ret.rolling(
        window=lookback, 
        min_periods=min_periods
    ).mean()
    
    # Handle NaN values
    signal = signal.fillna(0)
    
    return signal


def overnight_mom_robust(
    prices: pd.DataFrame,
    lookback: int = 5,
    min_periods: int = 3,
    winsorize_pct: float = 0.05,
    **kwargs
) -> pd.DataFrame:
    """
    Robust overnight momentum with winsorization.
    
    Args:
        prices: DataFrame with OHLCV data
        lookback: Number of days to look back
        min_periods: Minimum periods required
        winsorize_pct: Percentile to winsorize at
        
    Returns:
        DataFrame with robust overnight momentum scores
    """
    # Get base signal
    signal = overnight_mom(prices, lookback, min_periods, **kwargs)
    
    # Winsorize extreme values
    lower = signal.quantile(winsorize_pct, axis=1)
    upper = signal.quantile(1 - winsorize_pct, axis=1)
    
    signal = signal.clip(lower=lower, upper=upper, axis=0)
    
    return signal




