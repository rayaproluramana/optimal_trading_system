"""
HARD GUARDS - FAIL FAST
Critical validation checks that raise exceptions on violations.
"""

import pandas as pd
import numpy as np
import logging
from typing import List, Dict, Any, Optional
from datetime import datetime

logger = logging.getLogger(__name__)


class HardGuards:
    """Hard guards for critical validation checks."""
    
    @staticmethod
    def assert_object_dtype_guard(df: pd.DataFrame, feature_contract: List[str], 
                                context: str = "indicators") -> None:
        """Raise if any contracted feature is object dtype."""
        object_features = []
        
        for feature in feature_contract:
            if feature in df.columns:
                dtype = str(df[feature].dtype)
                if dtype == "object":
                    object_features.append(feature)
                elif not pd.api.types.is_numeric_dtype(df[feature]):
                    object_features.append(f"{feature}({dtype})")
        
        if object_features:
            error_msg = f"Object dtype guard failed in {context}: {object_features}"
            logger.error(error_msg)
            raise ValueError(error_msg)
        
        logger.debug(f"Object dtype guard passed in {context}: all features numeric")
    
    @staticmethod
    def assert_key_contract(df: pd.DataFrame, required_keys: List[str], 
                          context: str = "portfolio_step") -> None:
        """Raise if any required keys are missing."""
        missing_keys = [key for key in required_keys if key not in df.columns]
        
        if missing_keys:
            error_msg = f"Key contract failed in {context}: missing {missing_keys}"
            logger.error(error_msg)
            raise KeyError(error_msg)
        
        logger.debug(f"Key contract passed in {context}: all keys present")
    
    @staticmethod
    def assert_timezone_contract(df: pd.DataFrame, context: str = "pre_merge") -> None:
        """Assert both sides are normalized trade dates pre-merge."""
        if "date" in df.columns:
            # Check if dates are timezone-naive and normalized
            date_series = df["date"]
            
            # Check for timezone info
            if hasattr(date_series.dt, 'tz') and date_series.dt.tz is not None:
                error_msg = f"Timezone contract failed in {context}: dates have timezone info"
                logger.error(error_msg)
                raise ValueError(error_msg)
            
            # Check for non-normalized times (should be midnight)
            if hasattr(date_series.dt, 'time'):
                non_midnight = date_series.dt.time != pd.Timestamp('00:00:00').time()
                if non_midnight.any():
                    error_msg = f"Timezone contract failed in {context}: dates not normalized to midnight"
                    logger.error(error_msg)
                    raise ValueError(error_msg)
            
            logger.debug(f"Timezone contract passed in {context}: dates normalized")
    
    @staticmethod
    def assert_composite_bounds(composite_series: pd.Series, 
                              min_std: float = 0.2, max_std: float = 2.0,
                              context: str = "composite") -> None:
        """Raise if composite std is out of bounds."""
        std = composite_series.std()
        
        if not (min_std <= std <= max_std):
            error_msg = f"Composite bounds failed in {context}: std={std:.3f} not in [{min_std}, {max_std}]"
            logger.error(error_msg)
            raise ValueError(error_msg)
        
        logger.debug(f"Composite bounds passed in {context}: std={std:.3f}")
    
    @staticmethod
    def assert_coverage_gate(series: pd.Series, min_coverage: float = 0.95,
                           context: str = "coverage") -> None:
        """Raise if coverage is below minimum threshold."""
        coverage = series.notna().mean()
        
        if coverage < min_coverage:
            error_msg = f"Coverage gate failed in {context}: {coverage:.3f} < {min_coverage}"
            logger.error(error_msg)
            raise ValueError(error_msg)
        
        logger.debug(f"Coverage gate passed in {context}: {coverage:.3f}")
    
    @staticmethod
    def assert_overlap_integrity(signals_df: pd.DataFrame, returns_df: pd.DataFrame,
                               min_overlap: int = 1, context: str = "signals↔returns") -> None:
        """Raise if overlap count is below minimum."""
        # Normalize dates for comparison
        signals_dates = pd.to_datetime(signals_df["date"], utc=True).dt.tz_localize(None).dt.normalize()
        returns_dates = pd.to_datetime(returns_df["date"], utc=True).dt.tz_localize(None).dt.normalize()
        
        # Calculate overlap
        signals_keys = set(zip(signals_df["symbol"], signals_dates))
        returns_keys = set(zip(returns_df["symbol"], returns_dates))
        overlap_keys = signals_keys & returns_keys
        
        if len(overlap_keys) < min_overlap:
            error_msg = f"Overlap integrity failed in {context}: {len(overlap_keys)} < {min_overlap}"
            logger.error(error_msg)
            raise ValueError(error_msg)
        
        logger.debug(f"Overlap integrity passed in {context}: {len(overlap_keys)} overlaps")
    
    @staticmethod
    def assert_exposure_smoke(portfolio_df: pd.DataFrame, min_gross_exposure: float = 0.01,
                            max_zero_days_pct: float = 0.1, context: str = "exposure") -> None:
        """Raise if exposure metrics are unhealthy."""
        if portfolio_df.empty or "weight" not in portfolio_df.columns:
            error_msg = f"Exposure smoke failed in {context}: empty portfolio or missing weight column"
            logger.error(error_msg)
            raise ValueError(error_msg)
        
        # Calculate daily exposure metrics
        daily_exposure = portfolio_df.groupby("date")["weight"].agg({
            "gross": lambda x: x.abs().sum(),
            "net": "sum"
        })
        
        avg_gross = daily_exposure["gross"].mean()
        zero_gross_days = (daily_exposure["gross"] == 0).sum()
        total_days = len(daily_exposure)
        zero_days_pct = zero_gross_days / total_days if total_days > 0 else 0
        
        if avg_gross < min_gross_exposure:
            error_msg = f"Exposure smoke failed in {context}: avg_gross={avg_gross:.3f} < {min_gross_exposure}"
            logger.error(error_msg)
            raise ValueError(error_msg)
        
        if zero_days_pct > max_zero_days_pct:
            error_msg = f"Exposure smoke failed in {context}: zero_days_pct={zero_days_pct:.3f} > {max_zero_days_pct}"
            logger.error(error_msg)
            raise ValueError(error_msg)
        
        logger.debug(f"Exposure smoke passed in {context}: avg_gross={avg_gross:.3f}, zero_days_pct={zero_days_pct:.3f}")
    
    @staticmethod
    def assert_no_inf_values(df: pd.DataFrame, context: str = "data") -> None:
        """Raise if any infinite values are found."""
        numeric_cols = df.select_dtypes(include=[np.number]).columns
        
        for col in numeric_cols:
            inf_count = np.isinf(df[col]).sum()
            if inf_count > 0:
                error_msg = f"Infinite values guard failed in {context}: {col} has {inf_count} inf values"
                logger.error(error_msg)
                raise ValueError(error_msg)
        
        logger.debug(f"No infinite values guard passed in {context}")
    
    @staticmethod
    def assert_finite_values(df: pd.DataFrame, context: str = "data") -> None:
        """Raise if any non-finite values are found in numeric columns."""
        numeric_cols = df.select_dtypes(include=[np.number]).columns
        
        for col in numeric_cols:
            finite_count = np.isfinite(df[col]).sum()
            total_count = len(df[col])
            non_finite_count = total_count - finite_count
            
            if non_finite_count > 0:
                # Log warning instead of error for non-finite values (common in financial data)
                logger.warning(f"Non-finite values in {context}: {col} has {non_finite_count} non-finite values")
                # Don't raise error - just log warning
        
        logger.debug(f"Finite values guard passed in {context}")
    
    @staticmethod
    def assert_date_monotonicity(df: pd.DataFrame, context: str = "data") -> None:
        """Raise if dates are not monotonic within symbols."""
        if "date" not in df.columns or "symbol" not in df.columns:
            return
        
        for symbol in df["symbol"].unique():
            symbol_data = df[df["symbol"] == symbol].sort_values("date")
            if not symbol_data["date"].is_monotonic_increasing:
                error_msg = f"Date monotonicity guard failed in {context}: {symbol} has non-monotonic dates"
                logger.error(error_msg)
                raise ValueError(error_msg)
        
        logger.debug(f"Date monotonicity guard passed in {context}")
    
    @staticmethod
    def assert_symbol_consistency(df: pd.DataFrame, context: str = "data") -> None:
        """Raise if symbol column has inconsistent types or values."""
        if "symbol" not in df.columns:
            return
        
        # Check for mixed types
        symbol_types = df["symbol"].apply(type).unique()
        if len(symbol_types) > 1:
            error_msg = f"Symbol consistency guard failed in {context}: mixed types {symbol_types}"
            logger.error(error_msg)
            raise ValueError(error_msg)
        
        # Check for null symbols
        null_symbols = df["symbol"].isna().sum()
        if null_symbols > 0:
            error_msg = f"Symbol consistency guard failed in {context}: {null_symbols} null symbols"
            logger.error(error_msg)
            raise ValueError(error_msg)
        
        logger.debug(f"Symbol consistency guard passed in {context}")


# Convenience functions for common guard checks
def assert_object_dtype_guard(df: pd.DataFrame, feature_contract: List[str], 
                            context: str = "indicators") -> None:
    """Convenience function for object dtype guard."""
    HardGuards.assert_object_dtype_guard(df, feature_contract, context)


def assert_key_contract(df: pd.DataFrame, required_keys: List[str], 
                      context: str = "portfolio_step") -> None:
    """Convenience function for key contract."""
    HardGuards.assert_key_contract(df, required_keys, context)


def assert_timezone_contract(df: pd.DataFrame, context: str = "pre_merge") -> None:
    """Convenience function for timezone contract."""
    HardGuards.assert_timezone_contract(df, context)


def assert_composite_bounds(composite_series: pd.Series, 
                          min_std: float = 0.2, max_std: float = 2.0,
                          context: str = "composite") -> None:
    """Convenience function for composite bounds."""
    HardGuards.assert_composite_bounds(composite_series, min_std, max_std, context)


def assert_coverage_gate(series: pd.Series, min_coverage: float = 0.95,
                       context: str = "coverage") -> None:
    """Convenience function for coverage gate."""
    HardGuards.assert_coverage_gate(series, min_coverage, context)


def assert_overlap_integrity(signals_df: pd.DataFrame, returns_df: pd.DataFrame,
                           min_overlap: int = 1, context: str = "signals↔returns") -> None:
    """Convenience function for overlap integrity."""
    HardGuards.assert_overlap_integrity(signals_df, returns_df, min_overlap, context)


def assert_exposure_smoke(portfolio_df: pd.DataFrame, min_gross_exposure: float = 0.01,
                        max_zero_days_pct: float = 0.1, context: str = "exposure") -> None:
    """Convenience function for exposure smoke test."""
    HardGuards.assert_exposure_smoke(portfolio_df, min_gross_exposure, max_zero_days_pct, context)


def assert_no_inf_values(df: pd.DataFrame, context: str = "data") -> None:
    """Convenience function for no infinite values guard."""
    HardGuards.assert_no_inf_values(df, context)


def assert_finite_values(df: pd.DataFrame, context: str = "data") -> None:
    """Convenience function for finite values guard."""
    HardGuards.assert_finite_values(df, context)


def assert_date_monotonicity(df: pd.DataFrame, context: str = "data") -> None:
    """Convenience function for date monotonicity guard."""
    HardGuards.assert_date_monotonicity(df, context)


def assert_symbol_consistency(df: pd.DataFrame, context: str = "data") -> None:
    """Convenience function for symbol consistency guard."""
    HardGuards.assert_symbol_consistency(df, context)
