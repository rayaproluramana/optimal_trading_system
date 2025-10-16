"""
Day-of-Week Seasonality Signal

Day-of-week effect detection.
Small but additive; gate with FDR to avoid noise.
"""

from __future__ import annotations
import pandas as pd
import numpy as np
from typing import Optional


def seasonality_doW(
    prices: pd.DataFrame,
    lookback: int = 252,  # ~1 year
    min_periods: int = 200,
    **kwargs,
) -> pd.DataFrame:
    """
    Compute day-of-week seasonality signal.

    Args:
        prices: DataFrame with OHLCV data, index=date, columns=symbols
        lookback: Number of days to look back for seasonality calculation
        min_periods: Minimum periods required for calculation

    Returns:
        DataFrame with day-of-week seasonality scores [date x symbol]
    """
    if "close" not in prices.columns:
        raise ValueError("prices must contain 'close' column")

    # Calculate returns
    returns = prices["close"].pct_change()

    # Get day of week (0=Monday, 6=Sunday)
    dow = returns.index.dayofweek

    # Calculate day-of-week effects
    signal = pd.DataFrame(index=returns.index, columns=returns.columns, dtype=float)

    for col in returns.columns:
        if col == "close":
            continue

        # Get returns for this symbol
        y = returns[col].dropna()

        if len(y) < min_periods:
            continue

        # Calculate day-of-week effects
        for i in range(lookback - 1, len(y)):
            window_y = y.iloc[i - lookback + 1 : i + 1]
            window_dow = dow[i - lookback + 1 : i + 1]

            if len(window_y) >= min_periods:
                # Calculate average return by day of week
                dow_effects = {}
                for day in range(7):
                    day_mask = window_dow == day
                    if day_mask.sum() > 0:
                        dow_effects[day] = window_y[day_mask].mean()

                # Current day effect
                current_dow = dow[i]
                if current_dow in dow_effects:
                    signal.loc[y.index[i], col] = dow_effects[current_dow]

    # Handle NaN values
    signal = signal.fillna(0)

    return signal


def seasonality_doW_robust(
    prices: pd.DataFrame,
    lookback: int = 252,
    min_periods: int = 200,
    winsorize_pct: float = 0.05,
    **kwargs,
) -> pd.DataFrame:
    """
    Robust day-of-week seasonality with winsorization.

    Args:
        prices: DataFrame with OHLCV data
        lookback: Days for seasonality calculation
        min_periods: Minimum periods required
        winsorize_pct: Percentile to winsorize at

    Returns:
        DataFrame with robust day-of-week seasonality scores
    """
    # Get base day-of-week seasonality
    signal = seasonality_doW(prices, lookback, min_periods, **kwargs)

    # Winsorize extreme values
    lower = signal.quantile(winsorize_pct, axis=1)
    upper = signal.quantile(1 - winsorize_pct, axis=1)

    signal = signal.clip(lower=lower, upper=upper, axis=0)

    return signal


def seasonality_doW_volatility_adjusted(
    prices: pd.DataFrame,
    lookback: int = 252,
    vol_lookback: int = 20,
    min_periods: int = 200,
    **kwargs,
) -> pd.DataFrame:
    """
    Volatility-adjusted day-of-week seasonality.

    Args:
        prices: DataFrame with OHLCV data
        lookback: Days for seasonality calculation
        vol_lookback: Days for volatility calculation
        min_periods: Minimum periods required

    Returns:
        DataFrame with vol-adjusted day-of-week seasonality scores
    """
    # Get base day-of-week seasonality
    signal = seasonality_doW(prices, lookback, min_periods, **kwargs)

    # Calculate volatility adjustment
    if "close" in prices.columns:
        returns = prices["close"].pct_change()
        volatility = returns.rolling(window=vol_lookback, min_periods=min_periods).std()

        # Volatility adjustment (higher vol = lower signal)
        vol_adj = 1 / (1 + volatility * 10)
        signal = signal * vol_adj
    else:
        # No price data, use base signal without volatility adjustment
        # Keep original signal strength - let the model learn from data
        signal = signal

    # Handle NaN values
    signal = signal.fillna(0)

    return signal


def seasonality_doW_momentum_filter(
    prices: pd.DataFrame,
    seasonality_lookback: int = 252,
    momentum_lookback: int = 5,
    min_periods: int = 200,
    **kwargs,
) -> pd.DataFrame:
    """
    Day-of-week seasonality with momentum filter.

    Args:
        prices: DataFrame with OHLCV data
        seasonality_lookback: Days for seasonality calculation
        momentum_lookback: Days for momentum calculation
        min_periods: Minimum periods required

    Returns:
        DataFrame with momentum-filtered day-of-week seasonality scores
    """
    # Get base day-of-week seasonality
    signal = seasonality_doW(prices, seasonality_lookback, min_periods, **kwargs)

    # Add momentum filter
    if "close" in prices.columns:
        returns = prices["close"].pct_change()
        momentum = returns.rolling(window=momentum_lookback, min_periods=min_periods).mean()

        # Apply momentum filter (only when momentum aligns with seasonality)
        momentum_filter = np.sign(momentum) * np.abs(momentum)
        signal = signal * momentum_filter
    else:
        # No price data, use base signal without momentum filter
        # Keep original signal strength - let the model learn from data
        signal = signal

    # Handle NaN values
    signal = signal.fillna(0)

    return signal
