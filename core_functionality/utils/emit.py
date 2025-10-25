"""
CENTRALIZED NUMERIC EMISSION UTILITIES
Drop-in pattern to permanently silence pandas block-manager issues.
"""

import pandas as pd
import numpy as np
from typing import Dict, Any, Union
import logging

logger = logging.getLogger(__name__)


def assign_numeric(df: pd.DataFrame, cols: Dict[str, Any]) -> pd.DataFrame:
    """
    Add many columns at once, coercing to float64 so pandas allocates a numeric block.
    
    This prevents "Buffer dtype mismatch" warnings by ensuring all new columns
    are properly typed as float64 from the start.
    
    Args:
        df: DataFrame to add columns to
        cols: Dictionary of {column_name: series_or_array} pairs
        
    Returns:
        DataFrame with new numeric columns added
        
    Usage:
        df = assign_numeric(df, {
            "adx_14": adx,
            "dmi_pos_14": di_plus,
            "dmi_neg_14": di_minus,
        })
    """
    try:
        # Coerce all values to numeric and ensure float64 dtype
        new_cols = {}
        for k, v in cols.items():
            if isinstance(v, (pd.Series, np.ndarray)):
                # Ensure index alignment for Series
                if isinstance(v, pd.Series) and not v.index.equals(df.index):
                    v = v.reindex(df.index, fill_value=0.0)
                new_cols[k] = pd.to_numeric(v, errors="coerce").astype("float64")
            else:
                # Scalar or other types
                new_cols[k] = pd.to_numeric(v, errors="coerce").astype("float64")
        
        # Batch assign all columns at once
        result = df.assign(**new_cols)
        
        logger.debug(f"Added {len(new_cols)} numeric columns via assign_numeric")
        return result
        
    except Exception as e:
        logger.error(f"assign_numeric failed: {e}")
        # Fallback: add columns individually with error handling
        result = df.copy()
        for k, v in cols.items():
            try:
                if isinstance(v, pd.Series) and not v.index.equals(df.index):
                    v = v.reindex(df.index, fill_value=0.0)
                result[k] = pd.to_numeric(v, errors="coerce").astype("float64")
            except Exception as col_error:
                logger.warning(f"Failed to add column {k}: {col_error}")
                result[k] = 0.0
        return result


def concat_numeric(df: pd.DataFrame, cols: Dict[str, Any]) -> pd.DataFrame:
    """
    Alternative to assign_numeric using concat for better performance with many columns.
    
    Args:
        df: DataFrame to add columns to
        cols: Dictionary of {column_name: series_or_array} pairs
        
    Returns:
        DataFrame with new numeric columns concatenated
        
    Usage:
        df = concat_numeric(df, {
            "bb_upper_20_2": bb_u,
            "bb_middle_20_2": bb_m,
            "bb_lower_20_2": bb_l,
            "bb_width_20_2": bb_w,
        })
    """
    try:
        # Create a DataFrame with the new columns
        new_df = pd.DataFrame(cols, index=df.index)
        
        # Coerce all columns to numeric and ensure float64 dtype
        new_df = new_df.apply(pd.to_numeric, errors="coerce").astype("float64")
        
        # Concatenate with original DataFrame
        result = pd.concat([df, new_df], axis=1)
        
        logger.debug(f"Added {len(cols)} numeric columns via concat_numeric")
        return result
        
    except Exception as e:
        logger.error(f"concat_numeric failed: {e}")
        # Fallback to assign_numeric
        return assign_numeric(df, cols)


def ensure_numeric_column(df: pd.DataFrame, col_name: str) -> pd.DataFrame:
    """
    Ensure a single column is numeric (float64) - useful for scalar backfills.
    
    Args:
        df: DataFrame containing the column
        col_name: Name of column to ensure is numeric
        
    Returns:
        DataFrame with column coerced to float64
        
    Usage:
        df.loc[mask, "some_col"] = 0  # scalar backfill
        df = ensure_numeric_column(df, "some_col")  # ensure numeric
    """
    if col_name in df.columns:
        df[col_name] = pd.to_numeric(df[col_name], errors="coerce").astype("float64")
    return df


def validate_numeric_columns(df: pd.DataFrame, expected_cols: list) -> bool:
    """
    Validate that expected columns are all float64 numeric.
    
    Args:
        df: DataFrame to validate
        expected_cols: List of column names that should be float64
        
    Returns:
        True if all columns are float64, False otherwise
    """
    try:
        for col in expected_cols:
            if col in df.columns:
                if not pd.api.types.is_numeric_dtype(df[col]):
                    logger.warning(f"Column {col} is not numeric: {df[col].dtype}")
                    return False
                if str(df[col].dtype) != "float64":
                    logger.warning(f"Column {col} is not float64: {df[col].dtype}")
                    return False
        return True
    except Exception as e:
        logger.error(f"validate_numeric_columns failed: {e}")
        return False



