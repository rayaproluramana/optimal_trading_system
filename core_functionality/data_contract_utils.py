#!/usr/bin/env python3
"""
Data Contract Validation Utilities
==================================

Strict data contract enforcement for all analytics modules to prevent
silent data corruption and ensure data integrity.
"""

import logging
import pandas as pd
import numpy as np
from typing import List, Optional, Any, Dict
from datetime import datetime

logger = logging.getLogger(__name__)


def normalize_panel(df: pd.DataFrame, date_col: str = "date") -> pd.DataFrame:
    """
    Normalize panel data for consistent datetime handling and deduplication.

    Ensures:
    - Date column is timezone-naive and normalized
    - Data is sorted by date and symbol
    - Duplicates are removed
    - Required columns are preserved

    Args:
        df: DataFrame with panel data
        date_col: Name of the date column

    Returns:
        Normalized DataFrame
    """
    df = df.copy()

    if date_col not in df.columns:
        logger.warning(f"Date column '{date_col}' not found in DataFrame")
        return df

    # Convert date column to timezone-naive datetime
    df[date_col] = pd.to_datetime(df[date_col], utc=False).dt.tz_localize(None).dt.normalize()

    # Sort by date and symbol (if symbol exists)
    sort_cols = [date_col]
    if "symbol" in df.columns:
        sort_cols.append("symbol")

    df = df.sort_values(sort_cols)

    # Remove duplicates on key columns
    dedup_cols = [date_col]
    if "symbol" in df.columns:
        dedup_cols.append("symbol")

    df = df.drop_duplicates(dedup_cols)

    # Reset index
    df = df.reset_index(drop=True)

    logger.debug(f"Panel normalized: {len(df)} rows, sorted by {sort_cols}")
    return df


def enforce_analytics_data_contract(
    df: pd.DataFrame, module_name: str, required_columns: List[str] = None
) -> pd.DataFrame:
    """
    Enforce strict data contract for analytics modules.

    Args:
        df: Input DataFrame
        module_name: Name of the analytics module
        required_columns: List of required columns

    Returns:
        Validated and normalized DataFrame

    Raises:
        ValueError: If data contract is violated
    """
    if df is None or df.empty:
        raise ValueError(f"{module_name}: Input DataFrame is None or empty")

    # Normalize the panel first
    df = normalize_panel(df)

    # Check required columns
    if required_columns:
        missing_cols = set(required_columns) - set(df.columns)
        if missing_cols:
            raise ValueError(f"{module_name}: Missing required columns: {missing_cols}")

    # Check for timezone-naive dates
    if "date" in df.columns:
        if hasattr(df["date"].dtype, "tz") and df["date"].dtype.tz is not None:
            raise ValueError(
                f"{module_name}: Date column is timezone-aware, must be timezone-naive"
            )

    # Check for sorted dates
    if "date" in df.columns and len(df) > 1:
        if not df["date"].is_monotonic_increasing:
            logger.warning(f"{module_name}: Dates are not sorted, sorting now...")
            df = df.sort_values("date")

    # Check for duplicates
    if "symbol" in df.columns and "date" in df.columns:
        duplicates = df.duplicated(["symbol", "date"]).sum()
        if duplicates > 0:
            logger.warning(
                f"{module_name}: Found {duplicates} duplicate symbol-date pairs, removing..."
            )
            df = df.drop_duplicates(["symbol", "date"])

    logger.info(f"{module_name}: Data contract validation passed - shape: {df.shape}")
    return df


def validate_dataframe_for_analytics(
    df: pd.DataFrame, required_columns: List[str], module_name: str, strict_mode: bool = True
) -> pd.DataFrame:
    """
    Validate DataFrame for analytics modules with strict data contract.

    Args:
        df: DataFrame to validate
        required_columns: List of required column names
        module_name: Name of the calling module
        strict_mode: If True, raise errors on validation failures

    Returns:
        Validated DataFrame

    Raises:
        ValueError: If validation fails and strict_mode=True
    """
    logger.debug(
        f"{module_name}: Validating DataFrame with {len(df)} rows, {len(df.columns)} columns"
    )

    # Check if DataFrame is empty
    if df.empty:
        error_msg = f"{module_name}: DataFrame is empty"
        logger.error(error_msg)
        if strict_mode:
            raise ValueError(error_msg)
        return df

    # Check required columns
    missing_columns = [col for col in required_columns if col not in df.columns]
    if missing_columns:
        error_msg = f"{module_name}: Missing required columns: {missing_columns}"
        logger.error(error_msg)
        if strict_mode:
            raise ValueError(error_msg)

    # Check for date column and timezone hygiene
    if "date" in df.columns:
        # Convert timezone-aware dates to timezone-naive
        if df["date"].dt.tz is not None:
            logger.warning(f"{module_name}: Converting timezone-aware dates to timezone-naive")
            df = df.copy()
            df["date"] = df["date"].dt.tz_localize(None)

        # Ensure date column is sorted
        if not df["date"].is_monotonic_increasing:
            logger.warning(f"{module_name}: Date column is not sorted, sorting...")
            df = df.sort_values("date").reset_index(drop=True)

    # Check for symbol column
    if "symbol" in df.columns:
        # Ensure symbol column is string type
        if not df["symbol"].dtype == "object":
            logger.warning(f"{module_name}: Symbol column is not object type: {df['symbol'].dtype}")

    # Check for duplicate rows
    if "date" in df.columns and "symbol" in df.columns:
        duplicates = df.duplicated(["date", "symbol"]).sum()
        if duplicates > 0:
            error_msg = f"{module_name}: Found {duplicates} duplicate (date, symbol) pairs"
            logger.error(error_msg)
            if strict_mode:
                raise ValueError(error_msg)

    # Check for excessive NaN values
    nan_counts = df.isnull().sum()
    high_nan_cols = nan_counts[nan_counts > len(df) * 0.5].index.tolist()
    if high_nan_cols:
        logger.warning(f"{module_name}: High NaN counts in columns: {high_nan_cols}")

    # Check for infinite values
    inf_counts = np.isinf(df.select_dtypes(include=[np.number])).sum()
    high_inf_cols = inf_counts[inf_counts > 0].index.tolist()
    if high_inf_cols:
        error_msg = f"{module_name}: Found infinite values in columns: {high_inf_cols}"
        logger.error(error_msg)
        if strict_mode:
            raise ValueError(error_msg)

    logger.debug(f"{module_name}: DataFrame validation passed")
    return df


def validate_returns_dataframe(
    df: pd.DataFrame, module_name: str, strict_mode: bool = True
) -> pd.DataFrame:
    """
    Validate returns DataFrame with specific requirements.

    Args:
        df: Returns DataFrame
        module_name: Name of the calling module
        strict_mode: If True, raise errors on validation failures

    Returns:
        Validated returns DataFrame
    """
    required_columns = ["date", "symbol", "returns"]
    df = validate_dataframe_for_analytics(df, required_columns, module_name, strict_mode)

    # Additional returns-specific validations
    if "returns" in df.columns:
        # Check for extreme returns (likely data errors)
        extreme_returns = df["returns"].abs() > 0.5  # 50% daily return threshold
        if extreme_returns.sum() > 0:
            logger.warning(f"{module_name}: Found {extreme_returns.sum()} extreme returns (>50%)")

    return df


def validate_pnl_dataframe(
    df: pd.DataFrame, module_name: str, strict_mode: bool = True
) -> pd.DataFrame:
    """
    Validate P&L DataFrame with specific requirements.

    Args:
        df: P&L DataFrame
        module_name: Name of the calling module
        strict_mode: If True, raise errors on validation failures

    Returns:
        Validated P&L DataFrame
    """
    required_columns = ["date", "gross_return", "net_return", "cost"]
    df = validate_dataframe_for_analytics(df, required_columns, module_name, strict_mode)

    # Additional P&L-specific validations
    if all(col in df.columns for col in ["gross_return", "net_return", "cost"]):
        # Check P&L accounting: net = gross - cost
        pnl_check = np.allclose(df["net_return"], df["gross_return"] - df["cost"], atol=1e-8)
        if not pnl_check:
            error_msg = f"{module_name}: P&L accounting error - net_return != gross_return - cost"
            logger.error(error_msg)
            if strict_mode:
                raise ValueError("P&L accounting validation failed")

        # Check for Net/Gross ratio > 1.0 (impossible)
        gross_nonzero = df["gross_return"].abs() > 1e-8
        if gross_nonzero.any():
            net_gross_ratio = (
                df.loc[gross_nonzero, "net_return"] / df.loc[gross_nonzero, "gross_return"]
            )
            impossible_ratios = net_gross_ratio > 1.0
            if impossible_ratios.any():
                error_msg = f"{module_name}: Found {impossible_ratios.sum()} Net/Gross ratios > 1.0 (impossible)"
                logger.error(error_msg)
                if strict_mode:
                    raise ValueError("Net/Gross ratio validation failed")

    return df


def validate_signal_dataframe(
    df: pd.DataFrame, module_name: str, strict_mode: bool = True
) -> pd.DataFrame:
    """
    Validate signal DataFrame with specific requirements.

    Args:
        df: Signal DataFrame
        module_name: Name of the calling module
        strict_mode: If True, raise errors on validation failures

    Returns:
        Validated signal DataFrame
    """
    # Check for ta_composite column, but don't require it if not present
    required_columns = ["date", "symbol"]
    if "ta_composite" in df.columns:
        required_columns.append("ta_composite")

    df = validate_dataframe_for_analytics(df, required_columns, module_name, strict_mode)

    # Additional signal-specific validations
    if "ta_composite" in df.columns:
        # Check for signal range (should be roughly [-3, 3] for z-scored signals)
        signal_range = df["ta_composite"].abs().max()
        if signal_range > 10:
            logger.warning(f"{module_name}: Signal range is very large: {signal_range:.2f}")

    return df


def validate_portfolio_dataframe(
    df: pd.DataFrame, module_name: str, strict_mode: bool = True
) -> pd.DataFrame:
    """
    Validate portfolio DataFrame with specific requirements.

    Args:
        df: Portfolio DataFrame
        module_name: Name of the calling module
        strict_mode: If True, raise errors on validation failures

    Returns:
        Validated portfolio DataFrame
    """
    required_columns = ["date", "symbol", "weight"]
    df = validate_dataframe_for_analytics(df, required_columns, module_name, strict_mode)

    # Additional portfolio-specific validations
    if "weight" in df.columns:
        # Check for weight normalization
        df_temp = df.copy()
        df_temp["weight_abs"] = df_temp["weight"].abs()
        daily_weight_sums = df_temp.groupby("date")["weight_abs"].sum()
        non_normalized = (daily_weight_sums.abs() - 1.0).abs() > 0.01  # 1% tolerance
        if non_normalized.any():
            logger.warning(
                f"{module_name}: Found {non_normalized.sum()} days with non-normalized weights"
            )

        # Check for extreme weights
        extreme_weights = df["weight"].abs() > 0.5  # 50% weight threshold
        if extreme_weights.sum() > 0:
            logger.warning(f"{module_name}: Found {extreme_weights.sum()} extreme weights (>50%)")

    return df


def validate_analytics_inputs(
    df: pd.DataFrame, module_name: str, data_type: str = "general", strict_mode: bool = True
) -> pd.DataFrame:
    """
    Main entry point for analytics data validation.

    Args:
        df: DataFrame to validate
        module_name: Name of the calling module
        data_type: Type of data ("returns", "pnl", "signal", "portfolio", "general")
        strict_mode: If True, raise errors on validation failures

    Returns:
        Validated DataFrame
    """
    if data_type == "returns":
        return validate_returns_dataframe(df, module_name, strict_mode)
    elif data_type == "pnl":
        return validate_pnl_dataframe(df, module_name, strict_mode)
    elif data_type == "signal":
        return validate_signal_dataframe(df, module_name, strict_mode)
    elif data_type == "portfolio":
        return validate_portfolio_dataframe(df, module_name, strict_mode)
    else:
        # General validation with minimal required columns
        required_columns = ["date"] if "date" in df.columns else []
        return validate_dataframe_for_analytics(df, required_columns, module_name, strict_mode)


def enforce_data_contract(func):
    """
    Decorator to enforce data contract validation on analytics functions.

    Usage:
        @enforce_data_contract
        def my_analytics_function(df: pd.DataFrame) -> pd.DataFrame:
            # Function implementation
            return result
    """

    def wrapper(*args, **kwargs):
        # Extract DataFrame from args (assuming first argument is DataFrame)
        if args and isinstance(args[0], pd.DataFrame):
            df = args[0]
            module_name = func.__name__

            # Validate the DataFrame
            df = validate_analytics_inputs(df, module_name, strict_mode=True)

            # Replace the first argument with validated DataFrame
            args = (df,) + args[1:]

        return func(*args, **kwargs)

    return wrapper


if __name__ == "__main__":
    # Test data contract validation
    logging.basicConfig(level=logging.INFO)

    # Create test DataFrame
    test_df = pd.DataFrame(
        {
            "date": pd.date_range("2020-01-01", periods=100),
            "symbol": ["AAPL"] * 100,
            "returns": np.random.normal(0.001, 0.02, 100),
            "gross_return": np.random.normal(0.001, 0.02, 100),
            "net_return": np.random.normal(0.0008, 0.02, 100),
            "cost": np.random.normal(0.0002, 0.001, 100),
        }
    )

    # Test validation
    try:
        validated_df = validate_pnl_dataframe(test_df, "test_module", strict_mode=True)
        print("Validation passed!")
    except ValueError as e:
        print(f"Validation failed: {e}")
