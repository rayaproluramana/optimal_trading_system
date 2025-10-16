# core_functionality/data_contract_validation.py
"""
Data Contract Validation Utilities

Enforces strict data contracts for all analytics modules to prevent
silent data corruption and ensure deterministic results.
"""

import pandas as pd
import numpy as np
import logging
from typing import Dict, Any, List, Optional, Union

logger = logging.getLogger(__name__)


def validate_dataframe_for_analytics(
    df: pd.DataFrame,
    required_columns: List[str],
    module_name: str,
    strict_mode: bool = True
) -> pd.DataFrame:
    """
    Validate DataFrame for analytics modules with strict data contract.
    
    Args:
        df: DataFrame to validate
        required_columns: List of required column names
        module_name: Name of the calling module (for error messages)
        strict_mode: If True, raise errors on validation failures
        
    Returns:
        Validated DataFrame
        
    Raises:
        ValueError: If validation fails and strict_mode=True
    """
    logger.info(f"Validating DataFrame for {module_name}")
    
    # 1. Check DataFrame is not empty
    if df.empty:
        error_msg = f"{module_name}: DataFrame is empty"
        if strict_mode:
            raise ValueError(error_msg)
        logger.warning(error_msg)
        return df
    
    # 2. Check required columns exist
    missing_columns = set(required_columns) - set(df.columns)
    if missing_columns:
        error_msg = f"{module_name}: Missing required columns: {missing_columns}"
        if strict_mode:
            raise ValueError(error_msg)
        logger.warning(error_msg)
    
    # 3. Check for date column and ensure it's sorted
    if 'date' in df.columns:
        if not df['date'].is_monotonic_increasing:
            logger.warning(f"{module_name}: Date column not sorted, sorting...")
            df = df.sort_values('date').reset_index(drop=True)
        
        # Check for duplicate dates
        if df['date'].duplicated().any():
            logger.warning(f"{module_name}: Duplicate dates found, keeping last occurrence")
            df = df.drop_duplicates(subset=['date'], keep='last').reset_index(drop=True)
    
    # 4. Check for symbol column if present
    if 'symbol' in df.columns:
        if df['symbol'].isna().any():
            logger.warning(f"{module_name}: NaN values found in symbol column")
    
    # 5. Ensure timezone-naive datetimes
    datetime_columns = df.select_dtypes(include=['datetime64[ns, UTC]']).columns
    if len(datetime_columns) > 0:
        logger.warning(f"{module_name}: Timezone-aware datetime columns found: {datetime_columns}")
        for col in datetime_columns:
            df[col] = df[col].dt.tz_localize(None)
    
    # 6. Check for infinite values
    numeric_columns = df.select_dtypes(include=[np.number]).columns
    for col in numeric_columns:
        if np.isinf(df[col]).any():
            logger.warning(f"{module_name}: Infinite values found in {col}, replacing with NaN")
            df[col] = df[col].replace([np.inf, -np.inf], np.nan)
    
    logger.info(f"{module_name}: DataFrame validation completed - shape: {df.shape}")
    return df


def validate_portfolio_dataframe(
    df: pd.DataFrame,
    module_name: str,
    strict_mode: bool = True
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
    required_columns = ['symbol', 'date', 'weight']
    df = validate_dataframe_for_analytics(df, required_columns, module_name, strict_mode)
    
    # Additional portfolio-specific validations
    if 'weight' in df.columns:
        # Check weight sum by date
        weight_sums = df.groupby('date')['weight'].sum()
        if not np.allclose(weight_sums, 1.0, atol=1e-6):
            logger.warning(f"{module_name}: Weight sums not equal to 1.0, range: [{weight_sums.min():.6f}, {weight_sums.max():.6f}]")
    
    return df


def validate_returns_dataframe(
    df: pd.DataFrame,
    module_name: str,
    strict_mode: bool = True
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
    required_columns = ['symbol', 'date', 'returns']
    df = validate_dataframe_for_analytics(df, required_columns, module_name, strict_mode)
    
    # Additional returns-specific validations
    if 'returns' in df.columns:
        # Check for extreme returns (>100% daily)
        extreme_returns = np.abs(df['returns']) > 1.0
        if extreme_returns.any():
            logger.warning(f"{module_name}: Extreme returns found: {extreme_returns.sum()} values > 100%")
    
    return df


def validate_pnl_dataframe(
    df: pd.DataFrame,
    module_name: str,
    strict_mode: bool = True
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
    required_columns = ['date', 'gross_return', 'net_return', 'cost']
    df = validate_dataframe_for_analytics(df, required_columns, module_name, strict_mode)
    
    # Additional P&L-specific validations
    if all(col in df.columns for col in ['gross_return', 'net_return', 'cost']):
        # Check P&L accounting: net = gross - cost
        pnl_check = np.allclose(df['net_return'], df['gross_return'] - df['cost'], atol=1e-8)
        if not pnl_check:
            logger.error(f"{module_name}: P&L accounting error - net_return != gross_return - cost")
            if strict_mode:
                raise ValueError("P&L accounting validation failed")
    
    return df


def validate_signal_dataframe(
    df: pd.DataFrame,
    module_name: str,
    strict_mode: bool = True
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
    required_columns = ['symbol', 'date', 'signal']
    df = validate_dataframe_for_analytics(df, required_columns, module_name, strict_mode)
    
    # Additional signal-specific validations
    if 'signal' in df.columns:
        # Check for reasonable signal ranges
        signal_range = [df['signal'].min(), df['signal'].max()]
        if abs(signal_range[0]) > 10 or abs(signal_range[1]) > 10:
            logger.warning(f"{module_name}: Extreme signal values found: range {signal_range}")
    
    return df


def validate_factor_dataframe(
    df: pd.DataFrame,
    module_name: str,
    strict_mode: bool = True
) -> pd.DataFrame:
    """
    Validate factor DataFrame with specific requirements.
    
    Args:
        df: Factor DataFrame
        module_name: Name of the calling module
        strict_mode: If True, raise errors on validation failures
        
    Returns:
        Validated factor DataFrame
    """
    required_columns = ['date']
    df = validate_dataframe_for_analytics(df, required_columns, module_name, strict_mode)
    
    # Additional factor-specific validations
    factor_columns = [col for col in df.columns if col != 'date']
    for col in factor_columns:
        if df[col].isna().all():
            logger.warning(f"{module_name}: Factor {col} is all NaN")
    
    return df


def create_data_contract_validator(module_name: str):
    """
    Create a data contract validator for a specific module.
    
    Args:
        module_name: Name of the module
        
    Returns:
        Validator function
    """
    def validator(df: pd.DataFrame, required_columns: List[str], strict_mode: bool = True):
        return validate_dataframe_for_analytics(df, required_columns, module_name, strict_mode)
    
    return validator


# Pre-configured validators for common modules
TRUST_VERIFY_VALIDATOR = create_data_contract_validator("TrustVerifyPack")
PNL_ATTRIBUTION_VALIDATOR = create_data_contract_validator("PnLAttributionAnalysis")
RISK_MANAGEMENT_VALIDATOR = create_data_contract_validator("AggressiveRiskManagement")
SECTOR_ANALYTICS_VALIDATOR = create_data_contract_validator("SectorAnalytics")


def validate_all_analytics_inputs(
    portfolio: pd.DataFrame,
    returns: pd.DataFrame,
    signals: pd.DataFrame,
    factors: Optional[pd.DataFrame] = None
) -> Dict[str, pd.DataFrame]:
    """
    Validate all inputs for analytics modules.
    
    Args:
        portfolio: Portfolio DataFrame
        returns: Returns DataFrame
        signals: Signals DataFrame
        factors: Optional factors DataFrame
        
    Returns:
        Dictionary of validated DataFrames
    """
    logger.info("Validating all analytics inputs...")
    
    validated = {}
    
    # Validate portfolio
    validated['portfolio'] = validate_portfolio_dataframe(portfolio, "AnalyticsInput")
    
    # Validate returns
    validated['returns'] = validate_returns_dataframe(returns, "AnalyticsInput")
    
    # Validate signals
    validated['signals'] = validate_signal_dataframe(signals, "AnalyticsInput")
    
    # Validate factors if provided
    if factors is not None:
        validated['factors'] = validate_factor_dataframe(factors, "AnalyticsInput")
    
    logger.info("All analytics inputs validated successfully")
    return validated

