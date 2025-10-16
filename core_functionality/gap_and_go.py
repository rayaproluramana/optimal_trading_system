"""
Gap and Go Signal

Capture news/flow without explicit news feed.
Gap detection with volume filter.
"""

from __future__ import annotations
import pandas as pd
import numpy as np
from typing import Optional


def gap_and_go(
    prices: pd.DataFrame,
    gap_threshold: float = 0.02,  # 2% gap threshold
    **kwargs,
) -> pd.DataFrame:
    """
    Compute gap and go signal.

    Args:
        prices: DataFrame with OHLCV data, index=date, columns=symbols
        gap_threshold: Minimum gap size to trigger signal

    Returns:
        DataFrame with gap and go scores [date x symbol]
    """
    if "open" not in prices.columns or "close" not in prices.columns:
        raise ValueError("prices must contain 'open' and 'close' columns")

    # Calculate gap (open vs previous close)
    prev_close = prices["close"].shift(1)
    gap = prices["open"] / prev_close - 1

    # Gap signal (only positive gaps above threshold)
    signal = np.where(gap > gap_threshold, gap, 0)

    # Convert to DataFrame
    signal_df = pd.DataFrame(signal, index=prices.index, columns=prices.columns)

    # Handle NaN values
    signal_df = signal_df.fillna(0)

    return signal_df


def gap_and_go_volume_filtered(
    prices: pd.DataFrame,
    gap_threshold: float = 0.02,
    vol_lookback: int = 20,
    vol_threshold: float = 1.5,
    min_periods: int = 10,
    **kwargs,
) -> pd.DataFrame:
    """
    Gap and go with volume filter.

    Args:
        prices: DataFrame with OHLCV data
        gap_threshold: Minimum gap size
        vol_lookback: Days for volume calculation
        vol_threshold: Volume threshold multiplier
        min_periods: Minimum periods required

    Returns:
        DataFrame with volume-filtered gap and go scores
    """
    # Get base gap signal
    signal = gap_and_go(prices, gap_threshold, **kwargs)

    # Volume filter
    if "volume" in prices.columns:
        avg_volume = prices["volume"].rolling(window=vol_lookback, min_periods=min_periods).mean()

        volume_ratio = prices["volume"] / avg_volume
        volume_filter = (volume_ratio > vol_threshold).astype(float)

        # Apply volume filter
        signal = signal * volume_filter
    else:
        # No volume data, use base signal without volume filter
        signal = signal * 0.7  # Reduce signal strength when no volume data

    # Handle NaN values
    signal = signal.fillna(0)

    return signal


def gap_and_go_persistence(
    prices: pd.DataFrame, gap_threshold: float = 0.02, persistence_days: int = 3, **kwargs
) -> pd.DataFrame:
    """
    Gap and go with persistence filter.

    Args:
        prices: DataFrame with OHLCV data
        gap_threshold: Minimum gap size
        persistence_days: Days to check for persistence

    Returns:
        DataFrame with persistence-filtered gap and go scores
    """
    # Get base gap signal
    signal = gap_and_go(prices, gap_threshold, **kwargs)

    # Persistence filter (gap must persist for N days)
    if "close" in prices.columns:
        # Calculate returns after gap
        returns = prices["close"].pct_change()

        # Check if returns remain positive for persistence_days
        positive_returns = (returns > 0).astype(float)
        persistence = positive_returns.rolling(window=persistence_days, min_periods=1).sum()

        # Apply persistence filter
        persistence_filter = (persistence >= persistence_days).astype(float)
        signal = signal * persistence_filter
    else:
        # No price data, use base signal without price filter
        signal = signal * 0.8  # Reduce signal strength when no price data

    # Handle NaN values
    signal = signal.fillna(0)

    return signal


def gap_and_go_reversal(
    prices: pd.DataFrame, gap_threshold: float = 0.02, reversal_threshold: float = 0.01, **kwargs
) -> pd.DataFrame:
    """
    Gap and go with reversal detection.

    Args:
        prices: DataFrame with OHLCV data
        gap_threshold: Minimum gap size
        reversal_threshold: Reversal threshold

    Returns:
        DataFrame with reversal-filtered gap and go scores
    """
    # Get base gap signal
    signal = gap_and_go(prices, gap_threshold, **kwargs)

    # Reversal filter (avoid gaps that reverse quickly)
    if "open" in prices.columns and "close" in prices.columns:
        # Calculate gap
        prev_close = prices["close"].shift(1)
        gap = prices["open"] / prev_close - 1

        # Calculate intraday return
        intraday_return = prices["close"] / prices["open"] - 1

        # Reversal filter (gap must not reverse by more than threshold)
        reversal_filter = (intraday_return > -reversal_threshold).astype(float)

        # Apply reversal filter
        signal = signal * reversal_filter
    else:
        # No price data, use base signal without price filter
        signal = signal * 0.8  # Reduce signal strength when no price data

    # Handle NaN values
    signal = signal.fillna(0)

    return signal
