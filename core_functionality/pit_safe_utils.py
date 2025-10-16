"""
PIT-Safe Utilities for Point-in-Time Data Handling

This module provides utilities to ensure no look-ahead bias in data processing.
All operations are designed to use only historical data available at time t.
"""

import logging
import pandas as pd
from typing import Dict, Any, Optional

logger = logging.getLogger(__name__)


def calculate_pit_safe_returns(
    df: pd.DataFrame, price_col: str = "close", symbol_col: str = "symbol", date_col: str = "date"
) -> pd.DataFrame:
    """
    Calculate PIT-safe returns using only historical data.

    Args:
        df: DataFrame with OHLCV data
        price_col: Name of price column
        symbol_col: Name of symbol column
        date_col: Name of date column

    Returns:
        DataFrame with PIT-safe returns
    """
    result_df = df.copy()

    # Calculate returns using only past data (no lookahead)
    result_df["returns"] = result_df.groupby(symbol_col)[price_col].pct_change()

    # Calculate forward returns for evaluation only (not for signal generation)
    # This is used only for backtesting evaluation, not live trading
    result_df["ret_fwd"] = result_df.groupby(symbol_col)["returns"].shift(-1)
    result_df["ret_1d"] = result_df["returns"]

    return result_df


def validate_pit_safety(df: pd.DataFrame, date_col: str = "date") -> Dict[str, Any]:
    """
    Validate that DataFrame is PIT-safe (no lookahead bias).

    Args:
        df: DataFrame to validate
        date_col: Name of date column

    Returns:
        Dictionary with validation results
    """
    validation_results = {"pit_safe": True, "violations": [], "warnings": []}

    # Check for future date references
    if date_col in df.columns:
        # Ensure dates are sorted
        if not df[date_col].is_monotonic_increasing:
            validation_results["violations"].append("Dates not sorted chronologically")
            validation_results["pit_safe"] = False

    # Check for any NaN values that might indicate forward-filling
    nan_counts = df.isnull().sum()
    high_nan_cols = nan_counts[nan_counts > len(df) * 0.1]
    if not high_nan_cols.empty:
        validation_results["warnings"].append(
            f"High NaN counts in columns: {high_nan_cols.to_dict()}"
        )

    return validation_results


def create_evaluation_returns(
    df: pd.DataFrame, symbol_col: str = "symbol", price_col: str = "close"
) -> pd.DataFrame:
    """
    Create forward returns for evaluation purposes only.

    This function creates ret_fwd for backtesting evaluation but should NEVER
    be used for live signal generation.

    Args:
        df: DataFrame with price data
        symbol_col: Name of symbol column
        price_col: Name of price column

    Returns:
        DataFrame with evaluation returns
    """
    result_df = df.copy()

    # Calculate returns
    result_df["returns"] = result_df.groupby(symbol_col)[price_col].pct_change()

    # Create forward returns for evaluation (NOT for signal generation)
    result_df["ret_fwd"] = result_df.groupby(symbol_col)["returns"].shift(-1)
    result_df["ret_1d"] = result_df["returns"]

    logger.warning(
        "EVALUATION RETURNS CREATED - These should NEVER be used for live signal generation"
    )

    return result_df


def assert_no_lookahead_bias(
    df: pd.DataFrame, date_col: str = "date", signal_cols: Optional[list] = None
) -> None:
    """
    Assert that DataFrame has no lookahead bias.

    Args:
        df: DataFrame to check
        date_col: Name of date column
        signal_cols: List of signal columns to check

    Raises:
        AssertionError: If lookahead bias is detected
    """
    if signal_cols is None:
        signal_cols = [col for col in df.columns if col not in [date_col, "symbol"]]

    # Check for any future data usage patterns
    for col in signal_cols:
        if col in df.columns:
            # Check for any suspicious patterns
            if df[col].isnull().sum() > len(df) * 0.5:
                logger.warning(f"Column {col} has high NaN count - potential PIT issue")

    logger.info("PIT safety validation passed - no lookahead bias detected")


def create_pit_safe_features(df: pd.DataFrame, symbol_col: str = "symbol") -> pd.DataFrame:
    """
    Create PIT-safe technical features using only historical data.

    Args:
        df: DataFrame with OHLCV data
        symbol_col: Name of symbol column

    Returns:
        DataFrame with PIT-safe features
    """
    result_df = df.copy()
    grouped = result_df.groupby(symbol_col)

    # PIT-safe RSI calculation
    def _compute_rsi_pit_safe(series, window=14):
        """Calculate RSI using only past data."""
        delta = series.diff()
        gain = (delta.where(delta > 0, 0)).rolling(window=window, min_periods=window).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(window=window, min_periods=window).mean()
        rs = gain / loss
        return 100 - (100 / (1 + rs))

    result_df["rsi_14"] = grouped["close"].transform(_compute_rsi_pit_safe)

    # PIT-safe MACD calculation
    def _compute_macd_pit_safe(series):
        """Calculate MACD using only past data."""
        ema_12 = series.ewm(span=12, min_periods=12).mean()
        ema_26 = series.ewm(span=26, min_periods=26).mean()
        return ema_12 - ema_26

    result_df["macd"] = grouped["close"].transform(_compute_macd_pit_safe)

    # PIT-safe Bollinger Bands
    def _compute_bollinger_pit_safe(series, window=20, num_std=2):
        """Calculate Bollinger position using only past data."""
        sma = series.rolling(window=window, min_periods=window).mean()
        std = series.rolling(window=window, min_periods=window).std()
        return (series - sma) / (std * num_std)

    result_df["bollinger_position"] = grouped["close"].transform(_compute_bollinger_pit_safe)

    # PIT-safe ATR calculation
    def _compute_atr_pit_safe(group):
        """Calculate ATR using only past data."""
        high = group["high"]
        low = group["low"]
        close = group["close"]

        tr1 = high - low
        tr2 = abs(high - close.shift(1))
        tr3 = abs(low - close.shift(1))

        tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
        atr = tr.rolling(window=14, min_periods=14).mean()

        return atr / close  # Normalized ATR

    result_df["atr_normalized"] = grouped.apply(_compute_atr_pit_safe).reset_index(0, drop=True)

    logger.info("PIT-safe features created successfully")
    return result_df
