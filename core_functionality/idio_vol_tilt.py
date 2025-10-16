"""
Idiosyncratic Volatility Tilt Signal

Prefer stable names when executing to improve realized EV.
"""

from __future__ import annotations
import pandas as pd
import numpy as np
from typing import Optional


def idio_vol_tilt(
    prices: pd.DataFrame, lookback: int = 20, min_periods: int = 10, **kwargs
) -> pd.DataFrame:
    """
    Compute idiosyncratic volatility tilt signal.

    Args:
        prices: DataFrame with OHLCV data, index=date, columns=symbols
        lookback: Number of days to look back for volatility calculation
        min_periods: Minimum periods required for calculation

    Returns:
        DataFrame with idio vol tilt scores [date x symbol]
    """
    if "close" not in prices.columns:
        raise ValueError("prices must contain 'close' column")

    # Calculate returns
    returns = prices["close"].pct_change()

    # Rolling volatility
    volatility = returns.rolling(window=lookback, min_periods=min_periods).std()

    # Idio vol tilt (negative = prefer lower vol)
    signal = -volatility

    # Handle NaN values
    signal = signal.fillna(0)

    return signal


def idio_vol_tilt_relative(
    prices: pd.DataFrame, lookback: int = 20, min_periods: int = 10, **kwargs
) -> pd.DataFrame:
    """
    Relative idiosyncratic volatility tilt.

    Args:
        prices: DataFrame with OHLCV data
        lookback: Days for volatility calculation
        min_periods: Minimum periods required

    Returns:
        DataFrame with relative idio vol tilt scores
    """
    # Get base idio vol tilt
    signal = idio_vol_tilt(prices, lookback, min_periods, **kwargs)

    # Calculate cross-sectional rank
    signal = signal.rank(axis=1, pct=True)

    # Center around 0.5 (neutral)
    signal = signal - 0.5

    # Handle NaN values
    signal = signal.fillna(0)

    return signal


def idio_vol_tilt_regime(
    prices: pd.DataFrame,
    lookback: int = 20,
    regime_lookback: int = 60,
    min_periods: int = 10,
    **kwargs,
) -> pd.DataFrame:
    """
    Regime-aware idiosyncratic volatility tilt.

    Args:
        prices: DataFrame with OHLCV data
        lookback: Days for volatility calculation
        regime_lookback: Days for regime detection
        min_periods: Minimum periods required

    Returns:
        DataFrame with regime-aware idio vol tilt scores
    """
    # Get base idio vol tilt
    signal = idio_vol_tilt(prices, lookback, min_periods, **kwargs)

    # Calculate market regime
    if "close" in prices.columns:
        returns = prices["close"].pct_change()
        market_vol = (
            returns.rolling(window=regime_lookback, min_periods=min_periods).std().mean(axis=1)
        )  # Average across symbols

        # Regime adjustment (stronger tilt in high vol regimes)
        regime_filter = 1 + market_vol * 10
        signal = signal * regime_filter
    else:
        # No price data, use base signal without regime filter
        signal = signal * 0.6  # Reduce signal strength when no price data

    # Handle NaN values
    signal = signal.fillna(0)

    return signal


def idio_vol_tilt_momentum(
    prices: pd.DataFrame,
    vol_lookback: int = 20,
    momentum_lookback: int = 5,
    min_periods: int = 10,
    **kwargs,
) -> pd.DataFrame:
    """
    Idio vol tilt with momentum component.

    Args:
        prices: DataFrame with OHLCV data
        vol_lookback: Days for volatility calculation
        momentum_lookback: Days for momentum calculation
        min_periods: Minimum periods required

    Returns:
        DataFrame with momentum-enhanced idio vol tilt scores
    """
    # Get base idio vol tilt
    signal = idio_vol_tilt(prices, vol_lookback, min_periods, **kwargs)

    # Add momentum component
    if "close" in prices.columns:
        returns = prices["close"].pct_change()
        momentum = returns.rolling(window=momentum_lookback, min_periods=min_periods).mean()

        # Combine idio vol tilt with momentum
        signal = signal + momentum * 0.3  # Weight momentum component
    else:
        # No price data, use base signal without regime filter
        signal = signal * 0.6  # Reduce signal strength when no price data

    # Handle NaN values
    signal = signal.fillna(0)

    return signal
