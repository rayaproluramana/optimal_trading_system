"""
Volume Thrust Signal

ADV-z thrust without OBV complexity.
Captures volume-based momentum.
"""

from __future__ import annotations
import pandas as pd
import numpy as np
from typing import Optional


def volume_thrust(
    prices: pd.DataFrame, lookback: int = 20, min_periods: int = 10, **kwargs
) -> pd.DataFrame:
    """
    Compute volume thrust signal.

    Args:
        prices: DataFrame with OHLCV data, index=date, columns=symbols
        lookback: Number of days to look back for volume calculation
        min_periods: Minimum periods required for calculation

    Returns:
        DataFrame with volume thrust scores [date x symbol]
    """
    if "volume" not in prices.columns:
        raise ValueError("prices must contain 'volume' column")

    # Rolling average volume
    avg_volume = prices["volume"].rolling(window=lookback, min_periods=min_periods).mean()

    # Volume thrust (current volume vs average)
    signal = prices["volume"] / avg_volume - 1

    # Handle NaN values
    signal = signal.fillna(0)

    return signal


def volume_thrust_price_confirmed(
    prices: pd.DataFrame, lookback: int = 20, min_periods: int = 10, **kwargs
) -> pd.DataFrame:
    """
    Volume thrust with price confirmation.

    Args:
        prices: DataFrame with OHLCV data
        lookback: Days for volume calculation
        min_periods: Minimum periods required

    Returns:
        DataFrame with price-confirmed volume thrust scores
    """
    # Get base volume thrust
    signal = volume_thrust(prices, lookback, min_periods, **kwargs)

    # Price confirmation (positive returns)
    if "close" in prices.columns:
        returns = prices["close"].pct_change()
        price_filter = (returns > 0).astype(float)

        # Apply price filter
        signal = signal * price_filter
    else:
        # No price data, use base signal without price filter
        signal = signal * 0.8  # Reduce signal strength when no price data

    # Handle NaN values
    signal = signal.fillna(0)

    return signal


def volume_thrust_volatility_adjusted(
    prices: pd.DataFrame,
    lookback: int = 20,
    vol_lookback: int = 20,
    min_periods: int = 10,
    **kwargs,
) -> pd.DataFrame:
    """
    Volatility-adjusted volume thrust.

    Args:
        prices: DataFrame with OHLCV data
        lookback: Days for volume calculation
        vol_lookback: Days for volatility calculation
        min_periods: Minimum periods required

    Returns:
        DataFrame with vol-adjusted volume thrust scores
    """
    # Get base volume thrust
    signal = volume_thrust(prices, lookback, min_periods, **kwargs)

    # Calculate volatility adjustment
    if "close" in prices.columns:
        returns = prices["close"].pct_change()
        volatility = returns.rolling(window=vol_lookback, min_periods=min_periods).std()

        # Volatility adjustment (higher vol = lower signal)
        vol_adj = 1 / (1 + volatility * 10)
        signal = signal * vol_adj
    else:
        # No price data, use base signal without price filter
        signal = signal * 0.8  # Reduce signal strength when no price data

    # Handle NaN values
    signal = signal.fillna(0)

    return signal


def volume_thrust_momentum(
    prices: pd.DataFrame,
    volume_lookback: int = 20,
    momentum_lookback: int = 5,
    min_periods: int = 10,
    **kwargs,
) -> pd.DataFrame:
    """
    Volume thrust with momentum component.

    Args:
        prices: DataFrame with OHLCV data
        volume_lookback: Days for volume calculation
        momentum_lookback: Days for momentum calculation
        min_periods: Minimum periods required

    Returns:
        DataFrame with momentum-enhanced volume thrust scores
    """
    # Get base volume thrust
    signal = volume_thrust(prices, volume_lookback, min_periods, **kwargs)

    # Add momentum component
    if "close" in prices.columns:
        returns = prices["close"].pct_change()
        momentum = returns.rolling(window=momentum_lookback, min_periods=min_periods).mean()

        # Combine volume thrust with momentum
        signal = signal + momentum * 0.5  # Weight momentum component
    else:
        # No price data, use base signal without price filter
        signal = signal * 0.8  # Reduce signal strength when no price data

    # Handle NaN values
    signal = signal.fillna(0)

    return signal
