"""
52-Week Breakout Signal

Breakout detection with pullback entry for fewer false breaks.
"""

from __future__ import annotations
import pandas as pd
import numpy as np
from typing import Optional


def breakout_52w(
    prices: pd.DataFrame,
    lookback: int = 252,  # ~1 year
    min_periods: int = 200,
    **kwargs,
) -> pd.DataFrame:
    """
    Compute 52-week breakout signal.

    Args:
        prices: DataFrame with OHLCV data, index=date, columns=symbols
        lookback: Number of days to look back for breakout
        min_periods: Minimum periods required for calculation

    Returns:
        DataFrame with breakout scores [date x symbol]
    """
    if "high" not in prices.columns or "close" not in prices.columns:
        raise ValueError("prices must contain 'high' and 'close' columns")

    # Rolling maximum high over lookback period
    rolling_high = prices["high"].rolling(window=lookback, min_periods=min_periods).max()

    # Breakout signal (close relative to rolling high)
    signal = prices["close"] / rolling_high - 1

    # Handle NaN values
    signal = signal.fillna(0)

    return signal


def breakout_52w_pullback(
    prices: pd.DataFrame,
    lookback: int = 252,
    pullback_days: int = 5,
    min_periods: int = 200,
    **kwargs,
) -> pd.DataFrame:
    """
    52-week breakout with pullback entry.

    Args:
        prices: DataFrame with OHLCV data
        lookback: Days for breakout calculation
        pullback_days: Days to wait for pullback
        min_periods: Minimum periods required

    Returns:
        DataFrame with pullback breakout scores
    """
    # Get base breakout signal
    signal = breakout_52w(prices, lookback, min_periods, **kwargs)

    # Calculate rolling high
    rolling_high = prices["high"].rolling(window=lookback, min_periods=min_periods).max()

    # Pullback filter: only signal when price has pulled back from high
    pullback_filter = prices["close"] < rolling_high * 0.98  # 2% pullback

    # Apply pullback filter
    signal = signal * pullback_filter.astype(float)

    # Handle NaN values
    signal = signal.fillna(0)

    return signal


def breakout_52w_volume_confirmed(
    prices: pd.DataFrame,
    lookback: int = 252,
    vol_lookback: int = 20,
    min_periods: int = 200,
    vol_threshold: float = 1.5,
    **kwargs,
) -> pd.DataFrame:
    """
    52-week breakout with volume confirmation.

    Args:
        prices: DataFrame with OHLCV data
        lookback: Days for breakout calculation
        vol_lookback: Days for volume calculation
        min_periods: Minimum periods required
        vol_threshold: Volume threshold multiplier

    Returns:
        DataFrame with volume-confirmed breakout scores
    """
    # Get base breakout signal
    signal = breakout_52w(prices, lookback, min_periods, **kwargs)

    # Calculate volume confirmation
    if "volume" in prices.columns:
        avg_volume = prices["volume"].rolling(window=vol_lookback, min_periods=min_periods).mean()

        volume_ratio = prices["volume"] / avg_volume
        volume_filter = (volume_ratio > vol_threshold).astype(float)

        # Apply volume filter
        signal = signal * volume_filter
    else:
        # No volume data, use base signal
        signal = signal

    # Handle NaN values
    signal = signal.fillna(0)

    return signal


def breakout_52w_multi_timeframe(
    prices: pd.DataFrame,
    short_lookback: int = 20,
    long_lookback: int = 252,
    min_periods: int = 200,
    **kwargs,
) -> pd.DataFrame:
    """
    Multi-timeframe 52-week breakout.

    Args:
        prices: DataFrame with OHLCV data
        short_lookback: Short-term breakout window
        long_lookback: Long-term breakout window
        min_periods: Minimum periods required

    Returns:
        DataFrame with multi-timeframe breakout scores
    """
    # Short-term breakout
    short_signal = breakout_52w(prices, short_lookback, min_periods, **kwargs)

    # Long-term breakout
    long_signal = breakout_52w(prices, long_lookback, min_periods, **kwargs)

    # Combine signals (both must be positive)
    signal = short_signal * long_signal

    # Handle NaN values
    signal = signal.fillna(0)

    return signal
