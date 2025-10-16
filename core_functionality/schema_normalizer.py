#!/usr/bin/env python3
"""
Schema Normalizer
=================

Provides robust schema normalization functions to ensure consistent data formats
across diagnostic modules and prevent silent failures.
"""

import pandas as pd
import numpy as np
import logging
from typing import Union, Optional
from core_functionality.datetime_utils import to_trade_date

logger = logging.getLogger(__name__)


def wide_to_long_coerce(df: pd.DataFrame, value_name: str = "value") -> pd.DataFrame:
    """
    Coerce any DataFrame to long format with guaranteed symbol/date/value columns.

    Args:
        df: DataFrame that might be wide or long format
        value_name: Name for the value column in long format

    Returns:
        DataFrame in long format with columns ['date', 'symbol', value_name]
    """
    # If already long with required columns:
    if {"symbol", "date"}.issubset(df.columns):
        logger.debug(f"DataFrame already in long format: {df.shape}")
        return df.copy()

    # Wide: DatetimeIndex rows, symbol columns
    if isinstance(df.index, pd.DatetimeIndex):
        logger.info(f"Converting wide DataFrame to long: {df.shape} -> long format")
        out = df.stack(dropna=False).rename(value_name).reset_index()
        out.columns = ["date", "symbol", value_name]
        return out

    # Wide with MultiIndex on rows containing date/symbol
    if isinstance(df.index, pd.MultiIndex) and {"date", "symbol"}.issubset(set(df.index.names)):
        logger.info(f"Converting MultiIndex DataFrame to long: {df.shape} -> long format")
        out = df.reset_index()
        # Ensure date column is properly formatted
        if "date" in out.columns:
            out["date"] = pd.to_datetime(out["date"], errors="coerce")
        return out

    # Try to infer from columns
    if "date" in df.columns and any(col not in ["date", "symbol"] for col in df.columns):
        # Assume first non-date column is symbol, rest are values
        value_cols = [col for col in df.columns if col not in ["date", "symbol"]]
        if len(value_cols) == 1:
            logger.info(f"Converting single-value DataFrame to long: {df.shape} -> long format")
            return df.rename(columns={value_cols[0]: value_name})
        else:
            # Multiple value columns - melt them
            logger.info(f"Melting multi-value DataFrame to long: {df.shape} -> long format")
            return df.melt(
                id_vars=["date"], value_vars=value_cols, var_name="symbol", value_name=value_name
            )

    raise ValueError(
        f"Cannot normalize schema for diagnostics; unexpected shape: {df.shape}, columns: {df.columns.tolist()}"
    )


def ensure_unique_keys(df: pd.DataFrame, key_cols: list = ["date", "symbol"]) -> pd.DataFrame:
    """
    Ensure unique keys in DataFrame by removing duplicates.

    Args:
        df: DataFrame to deduplicate
        key_cols: Columns that should be unique together

    Returns:
        DataFrame with unique keys
    """
    if not df.columns.is_unique:
        logger.warning(f"DataFrame has duplicate columns, removing duplicates")
        df = df.loc[:, ~df.columns.duplicated()].copy()

    initial_rows = len(df)
    df = df.drop_duplicates(subset=key_cols, keep="last")
    final_rows = len(df)

    if initial_rows != final_rows:
        logger.warning(f"Removed {initial_rows - final_rows} duplicate rows based on {key_cols}")

    return df


def normalize_diagnostic_input(df: pd.DataFrame, value_name: str = "value") -> pd.DataFrame:
    """
    Complete normalization pipeline for diagnostic modules.

    Args:
        df: Input DataFrame (wide or long)
        value_name: Name for the value column

    Returns:
        Normalized DataFrame with guaranteed schema
    """
    # Step 1: Coerce to long format
    df_long = wide_to_long_coerce(df, value_name)

    # Step 2: Normalize dates
    if "date" in df_long.columns:
        df_long["date"] = to_trade_date(df_long["date"])

    # Step 3: Ensure unique keys
    df_long = ensure_unique_keys(df_long)

    # Step 4: Validate schema
    assert {"symbol", "date"}.issubset(df_long.columns), (
        f"Missing required columns: {df_long.columns.tolist()}"
    )

    logger.debug(f"Normalized diagnostic input: {df.shape} -> {df_long.shape}")
    return df_long


def prefix_columns_for_concat(df: pd.DataFrame, prefix: str) -> pd.DataFrame:
    """
    Add prefix to DataFrame columns to avoid conflicts during concatenation.

    Args:
        df: DataFrame to prefix
        prefix: Prefix to add to column names

    Returns:
        DataFrame with prefixed columns
    """
    df_prefixed = df.copy()
    df_prefixed.columns = df_prefixed.columns.map(lambda c: f"{prefix}_{c}")
    return df_prefixed


def safe_concat_with_prefixes(dfs: list, prefixes: list) -> pd.DataFrame:
    """
    Safely concatenate DataFrames with prefixes to avoid duplicate keys.

    Args:
        dfs: List of DataFrames to concatenate
        prefixes: List of prefixes for each DataFrame

    Returns:
        Concatenated DataFrame with unique columns
    """
    if len(dfs) != len(prefixes):
        raise ValueError(
            f"Number of DataFrames ({len(dfs)}) must match number of prefixes ({len(prefixes)})"
        )

    prefixed_dfs = []
    for df, prefix in zip(dfs, prefixes):
        prefixed_df = prefix_columns_for_concat(df, prefix)
        prefixed_dfs.append(prefixed_df)

    result = pd.concat(prefixed_dfs, axis=1)
    logger.debug(f"Concatenated {len(dfs)} DataFrames with prefixes: {prefixes}")
    return result
