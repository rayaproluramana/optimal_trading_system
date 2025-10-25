#!/usr/bin/env python3
"""
Point-in-Time (PIT) Safety Module
=================================

Ensures no look-ahead bias by implementing proper data lagging and PIT safety checks.
This is critical for production backtesting to avoid inflated performance metrics.
"""

import pandas as pd
import numpy as np
import logging
from typing import Dict, List, Any, Optional, Tuple
from datetime import datetime, timedelta

logger = logging.getLogger(__name__)

def lag_features(df: pd.DataFrame, k: int = 1, exclude_cols: List[str] = None) -> pd.DataFrame:
    """
    Lag all features by k periods to prevent look-ahead bias.
    
    Args:
        df: DataFrame with features
        k: Number of periods to lag (default: 1)
        exclude_cols: Columns to exclude from lagging (e.g., ['date', 'symbol'])
        
    Returns:
        DataFrame with lagged features
    """
    if exclude_cols is None:
        exclude_cols = ['date', 'symbol', 'index']
    
    df_lagged = df.copy()
    
    # Identify feature columns (exclude metadata columns)
    feature_cols = [col for col in df.columns if col not in exclude_cols]
    
    # Lag each feature column
    for col in feature_cols:
        df_lagged[col] = df[col].shift(k)
    
    # Remove rows with NaN values (first k rows)
    df_lagged = df_lagged.dropna()
    
    logger.info(f"Lagged {len(feature_cols)} features by {k} period(s)")
    logger.info(f"Removed {k} rows due to lagging, {len(df_lagged)} rows remaining")
    
    return df_lagged

def validate_pit_safety(df: pd.DataFrame, asof_date: datetime, 
                       feature_cols: List[str] = None) -> Dict[str, Any]:
    """
    Validate that no future data is used at the as-of date.
    
    Args:
        df: DataFrame with features
        asof_date: Point-in-time date
        feature_cols: List of feature columns to check
        
    Returns:
        Dictionary with validation results
    """
    if feature_cols is None:
        feature_cols = [col for col in df.columns if col not in ['date', 'symbol', 'index']]
    
    # Filter data up to asof_date
    df_asof = df[df['date'] <= asof_date].copy()
    
    violations = []
    
    for col in feature_cols:
        # Check for any non-null values that shouldn't exist at asof_date
        null_count = df_asof[col].isnull().sum()
        total_count = len(df_asof)
        
        if null_count == 0 and total_count > 0:
            # All values are non-null - this might indicate look-ahead bias
            violations.append({
                'column': col,
                'issue': 'No null values found - possible look-ahead bias',
                'null_count': null_count,
                'total_count': total_count
            })
    
    return {
        'asof_date': asof_date,
        'total_rows': len(df_asof),
        'feature_columns_checked': len(feature_cols),
        'violations': violations,
        'is_safe': len(violations) == 0
    }

def create_pit_dataset(df: pd.DataFrame, asof_date: datetime, 
                      lookback_days: int = 252) -> pd.DataFrame:
    """
    Create a point-in-time dataset with proper lookback window.
    
    Args:
        df: Full dataset
        asof_date: Point-in-time date
        lookback_days: Number of days to look back
        
    Returns:
        PIT-safe dataset
    """
    # Calculate start date
    start_date = asof_date - timedelta(days=lookback_days)
    
    # Filter data to PIT window
    df_pit = df[(df['date'] >= start_date) & (df['date'] <= asof_date)].copy()
    
    # Sort by date to ensure proper order
    df_pit = df_pit.sort_values('date')
    
    logger.info(f"Created PIT dataset: {len(df_pit)} rows from {start_date} to {asof_date}")
    
    return df_pit

def check_feature_lagging(df: pd.DataFrame, feature_cols: List[str] = None) -> Dict[str, Any]:
    """
    Check if features are properly lagged by examining correlation with future returns.
    
    Args:
        df: DataFrame with features and returns
        feature_cols: List of feature columns to check
        
    Returns:
        Dictionary with lagging analysis results
    """
    if feature_cols is None:
        feature_cols = [col for col in df.columns if col not in ['date', 'symbol', 'index', 'return']]
    
    results = {}
    
    for col in feature_cols:
        if col in df.columns and 'return' in df.columns:
            # Calculate correlation with future returns (should be low if properly lagged)
            corr = df[col].corr(df['return'])
            results[col] = {
                'correlation_with_return': corr,
                'is_properly_lagged': abs(corr) < 0.1,  # Threshold for proper lagging
                'lagging_quality': 'good' if abs(corr) < 0.05 else 'acceptable' if abs(corr) < 0.1 else 'poor'
            }
    
    return results

def enforce_pit_constraints(df: pd.DataFrame, asof_date: datetime, 
                           max_lookback: int = 252) -> pd.DataFrame:
    """
    Enforce PIT constraints by removing any data that violates look-ahead rules.
    
    Args:
        df: DataFrame to process
        asof_date: Point-in-time date
        max_lookback: Maximum lookback period
        
    Returns:
        PIT-compliant DataFrame
    """
    # Remove any data after asof_date
    df_pit = df[df['date'] <= asof_date].copy()
    
    # Ensure we don't exceed max lookback
    start_date = asof_date - timedelta(days=max_lookback)
    df_pit = df_pit[df_pit['date'] >= start_date].copy()
    
    # Sort by date
    df_pit = df_pit.sort_values('date')
    
    logger.info(f"Enforced PIT constraints: {len(df_pit)} rows from {start_date} to {asof_date}")
    
    return df_pit

def create_rolling_features(df: pd.DataFrame, window: int, 
                           feature_cols: List[str] = None) -> pd.DataFrame:
    """
    Create rolling features with proper PIT safety.
    
    Args:
        df: DataFrame with features
        window: Rolling window size
        feature_cols: Columns to create rolling features for
        
    Returns:
        DataFrame with rolling features
    """
    if feature_cols is None:
        feature_cols = [col for col in df.columns if col not in ['date', 'symbol', 'index']]
    
    df_rolling = df.copy()
    
    for col in feature_cols:
        # Create rolling mean
        df_rolling[f'{col}_rolling_{window}'] = df[col].rolling(window=window, min_periods=1).mean()
        
        # Create rolling std
        df_rolling[f'{col}_rolling_{window}_std'] = df[col].rolling(window=window, min_periods=1).std()
    
    logger.info(f"Created rolling features for {len(feature_cols)} columns with window {window}")
    
    return df_rolling

def validate_no_future_data(df: pd.DataFrame, asof_date: datetime) -> bool:
    """
    Validate that no data exists after the as-of date.
    
    Args:
        df: DataFrame to validate
        asof_date: Point-in-time date
        
    Returns:
        True if no future data exists
    """
    if 'date' not in df.columns:
        logger.warning("No 'date' column found in DataFrame, skipping PIT validation")
        return True
    
    # Ensure date column is datetime
    try:
        if not pd.api.types.is_datetime64_any_dtype(df['date']):
            df['date'] = pd.to_datetime(df['date'], errors='coerce')
        
        # Ensure timezone consistency
        if df['date'].dt.tz is not None:
            df['date'] = df['date'].dt.tz_convert('UTC').dt.tz_localize(None)
        
        # Convert asof_date to same timezone if needed
        if asof_date.tzinfo is not None:
            asof_date = asof_date.replace(tzinfo=None)
        
    except Exception as e:
        logger.error(f"Error processing date column for PIT validation: {e}")
        return False
    
    future_data = df[df['date'] > asof_date]
    
    if len(future_data) > 0:
        logger.error(f"Found {len(future_data)} rows with future data after {asof_date}")
        logger.error(f"Future dates: {future_data['date'].min()} to {future_data['date'].max()}")
        return False
    
    logger.info(f"PIT validation passed: No future data found after {asof_date}")
    return True

def create_feature_panel(df: pd.DataFrame, asof_date: datetime, 
                        lookback_days: int = 252) -> pd.DataFrame:
    """
    Create a feature panel with proper PIT safety for backtesting.
    
    Args:
        df: Full dataset
        asof_date: Point-in-time date
        lookback_days: Lookback period
        
    Returns:
        PIT-safe feature panel
    """
    # Create PIT dataset
    df_pit = create_pit_dataset(df, asof_date, lookback_days)
    
    # Validate no future data
    if not validate_no_future_data(df_pit, asof_date):
        raise ValueError("PIT validation failed: Future data detected")
    
    # Apply feature lagging
    df_lagged = lag_features(df_pit, k=1)
    
    # Create rolling features
    df_features = create_rolling_features(df_lagged, window=20)
    
    logger.info(f"Created PIT-safe feature panel: {len(df_features)} rows")
    
    return df_features
