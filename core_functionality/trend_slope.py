"""
Trend Slope Signal

OLS slope of log-price for steadier trend detection.
More stable than raw EMAs for regime gating.
"""

from __future__ import annotations
import pandas as pd
import numpy as np
from typing import Optional
from scipy import stats


def trend_slope(
    prices: pd.DataFrame, lookback: int = 20, min_periods: int = 10, **kwargs
) -> pd.DataFrame:
    """
    Compute trend slope signal using OLS.

    Args:
        prices: DataFrame with OHLCV data, index=date, columns=symbols
        lookback: Number of days to look back for trend calculation
        min_periods: Minimum periods required for calculation

    Returns:
        DataFrame with trend slope scores [date x symbol]
    """
    if "close" not in prices.columns:
        raise ValueError("prices must contain 'close' column")

    # Log prices for better trend detection
    log_prices = np.log(prices["close"])

    # Calculate OLS slope for each symbol
    signal = pd.DataFrame(index=prices.index, columns=prices.columns, dtype=float)

    for col in prices.columns:
        if col == "close":
            continue

        # Get log prices for this symbol
        y = log_prices[col].dropna()

        if len(y) < min_periods:
            continue

        # Rolling OLS slope
        for i in range(lookback - 1, len(y)):
            window_y = y.iloc[i - lookback + 1 : i + 1]
            window_x = np.arange(len(window_y))

            if len(window_y) >= min_periods:
                slope, _, _, _, _ = stats.linregress(window_x, window_y)
                signal.loc[y.index[i], col] = slope

    # Handle NaN values
    signal = signal.fillna(0)

    return signal


def trend_slope_robust(
    prices: pd.DataFrame,
    lookback: int = 20,
    min_periods: int = 10,
    winsorize_pct: float = 0.05,
    **kwargs,
) -> pd.DataFrame:
    """
    Robust trend slope with winsorization.

    Args:
        prices: DataFrame with OHLCV data
        lookback: Days for trend calculation
        min_periods: Minimum periods required
        winsorize_pct: Percentile to winsorize at

    Returns:
        DataFrame with robust trend slope scores
    """
    # Get base trend slope
    signal = trend_slope(prices, lookback, min_periods, **kwargs)

    # Winsorize extreme values
    lower = signal.quantile(winsorize_pct, axis=1)
    upper = signal.quantile(1 - winsorize_pct, axis=1)

    signal = signal.clip(lower=lower, upper=upper, axis=0)

    return signal


def trend_slope_volatility_adjusted(
    prices: pd.DataFrame,
    lookback: int = 20,
    vol_lookback: int = 20,
    min_periods: int = 10,
    **kwargs,
) -> pd.DataFrame:
    """
    Volatility-adjusted trend slope.

    Args:
        prices: DataFrame with OHLCV data
        lookback: Days for trend calculation
        vol_lookback: Days for volatility calculation
        min_periods: Minimum periods required

    Returns:
        DataFrame with vol-adjusted trend slope scores
    """
    # Get base trend slope
    signal = trend_slope(prices, lookback, min_periods, **kwargs)

    # Calculate volatility adjustment
    if "close" in prices.columns:
        returns = prices["close"].pct_change()
        volatility = returns.rolling(window=vol_lookback, min_periods=min_periods).std()

        # Volatility adjustment (higher vol = lower signal)
        vol_adj = 1 / (1 + volatility * 10)
        signal = signal * vol_adj
    else:
        # No price data, use base signal without volatility adjustment
        signal = signal * 0.5  # Reduce signal strength when no price data

    # Handle NaN values
    signal = signal.fillna(0)

    return signal


def trend_slope_momentum_filter(
    prices: pd.DataFrame,
    trend_lookback: int = 20,
    momentum_lookback: int = 5,
    min_periods: int = 10,
    **kwargs,
) -> pd.DataFrame:
    """
    Trend slope with momentum filter.

    Args:
        prices: DataFrame with OHLCV data
        trend_lookback: Days for trend calculation
        momentum_lookback: Days for momentum calculation
        min_periods: Minimum periods required

    Returns:
        DataFrame with momentum-filtered trend slope scores
    """
    # Get base trend slope
    signal = trend_slope(prices, trend_lookback, min_periods, **kwargs)

    # Add momentum filter
    if "close" in prices.columns:
        returns = prices["close"].pct_change()
        momentum = returns.rolling(window=momentum_lookback, min_periods=min_periods).mean()

        # Apply momentum filter (only when momentum aligns with trend)
        momentum_filter = np.sign(momentum) * np.abs(momentum)
        signal = signal * momentum_filter
    else:
        # No price data, use base signal without volatility adjustment
        signal = signal * 0.5  # Reduce signal strength when no price data

    # Handle NaN values
    signal = signal.fillna(0)

    return signal
