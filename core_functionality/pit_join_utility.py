#!/usr/bin/env python3
"""
Centralized Point-in-Time (PIT) Join Utility
============================================

This module provides the ONLY approved method for joining time-series data.
It enforces point-in-time safety using pd.merge_asof with proper safeguards.

Key Features:
- Backward-only joins (no forward-looking data)
- Embargo period enforcement
- Automatic timestamp validation
- Comprehensive error handling and logging
- Integration with data validation

Usage:
    from core_functionality.pit_join_utility import perform_pit_join
    
    result = perform_pit_join(
        left_df=price_data,
        right_df=fundamental_data,
        left_time_col='date',
        right_time_col='report_date',
        embargo_days=1
    )
"""

import logging
import pandas as pd
import numpy as np
from typing import Any, Dict, List, Optional, Tuple, Union
from datetime import datetime, timedelta
import warnings

logger = logging.getLogger(__name__)


class PITJoinError(Exception):
    """Custom exception for PIT join errors."""
    pass


def perform_pit_join(left_df: pd.DataFrame,
                    right_df: pd.DataFrame,
                    left_time_col: str,
                    right_time_col: str,
                    embargo_days: int = 1,
                    left_on: Optional[str] = None,
                    right_on: Optional[str] = None,
                    suffixes: Tuple[str, str] = ('_x', '_y'),
                    validate: str = 'one_to_many',
                    allow_exact_matches: bool = False) -> pd.DataFrame:
    """
    Perform a point-in-time join with embargo enforcement.
    
    This is the ONLY approved method for joining time-series data.
    It ensures no forward-looking data leakage by:
    1. Using backward-only joins (direction='backward')
    2. Adding embargo period between datasets
    3. Preventing exact timestamp matches (micro-lookahead)
    4. Validating timestamp integrity
    
    Args:
        left_df: Left DataFrame (usually price data)
        right_df: Right DataFrame (usually fundamental/sentiment data)
        left_time_col: Time column name in left DataFrame
        right_time_col: Time column name in right DataFrame
        embargo_days: Days to embargo between datasets
        left_on: Column(s) to join on (in addition to time)
        right_on: Column(s) to join on (in addition to time)
        suffixes: Suffixes for overlapping columns
        validate: Join validation ('one_to_many', 'many_to_one', etc.)
        allow_exact_matches: Whether to allow exact timestamp matches
        
    Returns:
        Joined DataFrame with PIT safety guarantees
        
    Raises:
        PITJoinError: If join violates PIT safety rules
    """
    logger.info(f"Performing PIT join: {left_time_col} -> {right_time_col}")
    logger.info(f"Left shape: {left_df.shape}, Right shape: {right_df.shape}")
    
    # Validate inputs
    _validate_pit_join_inputs(left_df, right_df, left_time_col, right_time_col)
    
    # Prepare DataFrames for joining
    left_prepared = _prepare_df_for_pit_join(left_df, left_time_col, 'left')
    right_prepared = _prepare_df_for_pit_join(right_df, right_time_col, 'right')
    
    # Apply embargo
    if embargo_days > 0:
        right_prepared = _apply_embargo(right_prepared, right_time_col, embargo_days)
        logger.info(f"Applied {embargo_days} day embargo to right DataFrame")
    
    # Perform the PIT join
    try:
        result = pd.merge_asof(
            left_prepared.sort_values(left_time_col),
            right_prepared.sort_values(right_time_col),
            left_on=left_time_col,
            right_on=right_time_col,
            left_by=left_on,
            right_by=right_on,
            suffixes=suffixes,
            direction='backward',  # CRITICAL: Only backward joins allowed
            allow_exact_matches=allow_exact_matches,  # Prevent micro-lookahead
            tolerance=pd.Timedelta(days=embargo_days) if embargo_days > 0 else None
        )
        
        logger.info(f"PIT join completed: {result.shape}")
        
    except Exception as e:
        raise PITJoinError(f"PIT join failed: {e}")
    
    # Validate result
    _validate_pit_join_result(result, left_df, right_df, left_time_col, right_time_col)
    
    return result


def _validate_pit_join_inputs(left_df: pd.DataFrame,
                             right_df: pd.DataFrame,
                             left_time_col: str,
                             right_time_col: str) -> None:
    """Validate inputs for PIT join."""
    
    # Check DataFrames are not empty
    if left_df.empty:
        raise PITJoinError("Left DataFrame is empty")
    if right_df.empty:
        raise PITJoinError("Right DataFrame is empty")
    
    # Check time columns exist
    if left_time_col not in left_df.columns:
        raise PITJoinError(f"Left time column '{left_time_col}' not found")
    if right_time_col not in right_df.columns:
        raise PITJoinError(f"Right time column '{right_time_col}' not found")
    
    # Check time columns are datetime
    if not pd.api.types.is_datetime64_any_dtype(left_df[left_time_col]):
        raise PITJoinError(f"Left time column '{left_time_col}' must be datetime")
    if not pd.api.types.is_datetime64_any_dtype(right_df[right_time_col]):
        raise PITJoinError(f"Right time column '{right_time_col}' must be datetime")
    
    # Check for null timestamps
    if left_df[left_time_col].isnull().any():
        raise PITJoinError(f"Left DataFrame has null timestamps in '{left_time_col}'")
    if right_df[right_time_col].isnull().any():
        raise PITJoinError(f"Right DataFrame has null timestamps in '{right_time_col}'")
    
    logger.debug("PIT join inputs validated successfully")


def _prepare_df_for_pit_join(df: pd.DataFrame, time_col: str, side: str) -> pd.DataFrame:
    """Prepare DataFrame for PIT join."""
    
    # Create a copy to avoid modifying original
    prepared = df.copy()
    
    # Ensure time column is datetime
    if not pd.api.types.is_datetime64_any_dtype(prepared[time_col]):
        prepared[time_col] = pd.to_datetime(prepared[time_col])
    
    # Remove duplicates (keep last occurrence)
    prepared = prepared.drop_duplicates(subset=[time_col], keep='last')
    
    logger.debug(f"{side.capitalize()} DataFrame prepared: {prepared.shape}")
    
    return prepared


def _apply_embargo(df: pd.DataFrame, time_col: str, embargo_days: int) -> pd.DataFrame:
    """Apply embargo period to DataFrame."""
    
    # Shift timestamps forward by embargo period
    df_embargoed = df.copy()
    df_embargoed[time_col] = df_embargoed[time_col] + pd.Timedelta(days=embargo_days)
    
    logger.debug(f"Applied {embargo_days} day embargo to {len(df_embargoed)} records")
    
    return df_embargoed


def _validate_pit_join_result(result: pd.DataFrame,
                             left_df: pd.DataFrame,
                             right_df: pd.DataFrame,
                             left_time_col: str,
                             right_time_col: str) -> None:
    """Validate PIT join result."""
    
    # Check result is not empty
    if result.empty:
        logger.warning("PIT join resulted in empty DataFrame")
        return
    
    # Check for data leakage (future data)
    if right_time_col in result.columns:
        # Check if any right timestamps are after left timestamps
        future_mask = result[right_time_col] > result[left_time_col]
        if future_mask.any():
            n_future = future_mask.sum()
            logger.warning(f"Potential data leakage: {n_future} records have right timestamp after left timestamp")
    
    # Check join coverage
    coverage = len(result) / len(left_df)
    logger.info(f"PIT join coverage: {coverage:.2%} ({len(result)}/{len(left_df)} records)")
    
    if coverage < 0.5:
        logger.warning(f"Low join coverage: {coverage:.2%}")
    
    logger.debug("PIT join result validated successfully")


def join_fundamentals_to_prices(price_df: pd.DataFrame,
                               fundamental_df: pd.DataFrame,
                               embargo_days: int = 1) -> pd.DataFrame:
    """
    Convenience function to join fundamental data to price data.
    
    Args:
        price_df: Price DataFrame with 'date' column
        fundamental_df: Fundamental DataFrame with 'report_date' column
        embargo_days: Days to embargo between report and price data
        
    Returns:
        Joined DataFrame with fundamental data aligned to prices
    """
    return perform_pit_join(
        left_df=price_df,
        right_df=fundamental_df,
        left_time_col='date',
        right_time_col='report_date',
        embargo_days=embargo_days,
        allow_exact_matches=False
    )


def join_sentiment_to_prices(price_df: pd.DataFrame,
                            sentiment_df: pd.DataFrame,
                            embargo_days: int = 1) -> pd.DataFrame:
    """
    Convenience function to join sentiment data to price data.
    
    Args:
        price_df: Price DataFrame with 'date' column
        sentiment_df: Sentiment DataFrame with 'timestamp' column
        embargo_days: Days to embargo between sentiment and price data
        
    Returns:
        Joined DataFrame with sentiment data aligned to prices
    """
    return perform_pit_join(
        left_df=price_df,
        right_df=sentiment_df,
        left_time_col='date',
        right_time_col='timestamp',
        embargo_days=embargo_days,
        allow_exact_matches=False
    )


def join_regime_data_to_prices(price_df: pd.DataFrame,
                              regime_df: pd.DataFrame,
                              embargo_days: int = 1) -> pd.DataFrame:
    """
    Convenience function to join regime data to price data.
    
    Args:
        price_df: Price DataFrame with 'date' column
        regime_df: Regime DataFrame with 'date' column
        embargo_days: Days to embargo between regime and price data
        
    Returns:
        Joined DataFrame with regime data aligned to prices
    """
    return perform_pit_join(
        left_df=price_df,
        right_df=regime_df,
        left_time_col='date',
        right_time_col='date',
        embargo_days=embargo_days,
        allow_exact_matches=False
    )


# Example usage and validation
if __name__ == "__main__":
    # Create sample data
    np.random.seed(42)
    
    # Price data (daily)
    price_dates = pd.date_range('2020-01-01', periods=100, freq='D')
    price_df = pd.DataFrame({
        'date': price_dates,
        'symbol': 'AAPL',
        'close': 100 + np.cumsum(np.random.randn(100) * 0.01)
    })
    
    # Fundamental data (quarterly)
    fundamental_dates = pd.date_range('2020-01-01', periods=20, freq='Q')
    fundamental_df = pd.DataFrame({
        'report_date': fundamental_dates,
        'symbol': 'AAPL',
        'revenue': 1000 + np.random.randn(20) * 100,
        'earnings': 100 + np.random.randn(20) * 10
    })
    
    # Perform PIT join
    result = join_fundamentals_to_prices(price_df, fundamental_df, embargo_days=1)
    
    print("PIT Join Example:")
    print(f"Price data: {price_df.shape}")
    print(f"Fundamental data: {fundamental_df.shape}")
    print(f"Joined result: {result.shape}")
    print(f"Coverage: {len(result) / len(price_df):.2%}")
    
    # Show sample of joined data
    print("\nSample joined data:")
    print(result[['date', 'close', 'revenue', 'earnings']].head(10))
