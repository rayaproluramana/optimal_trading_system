"""
Signals contract validation using Pandera schema.

This module enforces a single signals contract before quality gates are applied,
preventing schema drift and ensuring consistent data quality.
"""

import pandas as pd
import pandera as pa
from pandera import Column, DataFrameSchema, Check
from typing import Optional
import logging

logger = logging.getLogger(__name__)

# Signals contract schema - enforces data quality and consistency
SignalsSchema = DataFrameSchema({
    "date": Column(pa.DateTime, nullable=False),
    "symbol": Column(pa.String, nullable=False, checks=Check.str_length(min_value=1)),
    "price": Column(float, nullable=False, checks=Check.gt(0)),
    "score": Column(float, nullable=False),
    "rec_type": Column(pa.String, nullable=False, checks=Check.isin(["BUY","HOLD","SELL"])),
    "risk": Column(pa.String, nullable=False),
    "breakout_up_score": Column(float, nullable=True, checks=Check.ge(0)),
    "breakout_dn_score": Column(float, nullable=True, checks=Check.ge(0)),
    "volume": Column(float, nullable=True, checks=Check.ge(0)),
    "atr_pct": Column(float, nullable=True, checks=Check.ge(0)),
    "stdev20_pct": Column(float, nullable=True, checks=Check.ge(0)),
    "regime": Column(pa.String, nullable=False),
    "regime_strength": Column(float, nullable=True, checks=Check.within_range(0,1)),
    "regime_str": Column(pa.String, nullable=False),
})

def validate_signals(df: pd.DataFrame, strict: bool = True) -> pd.DataFrame:
    """
    Validate signals DataFrame against the contract schema.
    
    Args:
        df: Signals DataFrame to validate
        strict: If True, raises exception on validation failure. If False, logs warnings.
        
    Returns:
        Validated DataFrame
        
    Raises:
        pa.errors.SchemaError: If validation fails and strict=True
    """
    try:
        validated_df = SignalsSchema.validate(df, lazy=True)
        logger.info(f"Signals contract validation passed: {len(df)} signals")
        return validated_df
    except pa.errors.SchemaError as e:
        error_msg = f"Signals contract validation failed: {e}"
        if strict:
            logger.error(error_msg)
            raise
        else:
            logger.warning(error_msg)
            return df

def validate_signals_contract(df: pd.DataFrame) -> bool:
    """
    Check if signals DataFrame conforms to contract without raising exceptions.
    
    Args:
        df: Signals DataFrame to check
        
    Returns:
        True if valid, False otherwise
    """
    try:
        SignalsSchema.validate(df, lazy=True)
        return True
    except pa.errors.SchemaError:
        return False

def get_signals_validation_report(df: pd.DataFrame) -> dict:
    """
    Get detailed validation report for signals DataFrame.
    
    Args:
        df: Signals DataFrame to analyze
        
    Returns:
        Dictionary with validation results and statistics
    """
    report = {
        "total_signals": len(df),
        "valid": False,
        "errors": [],
        "warnings": [],
        "column_stats": {}
    }
    
    try:
        SignalsSchema.validate(df, lazy=True)
        report["valid"] = True
        logger.info("Signals contract validation passed")
    except pa.errors.SchemaError as e:
        report["errors"].append(str(e))
        logger.error(f"Signals contract validation failed: {e}")
    
    # Additional quality checks
    if len(df) == 0:
        report["warnings"].append("Empty signals DataFrame")
    
    # Check for duplicate signals
    duplicates = df.duplicated(subset=['date', 'symbol']).sum()
    if duplicates > 0:
        report["warnings"].append(f"{duplicates} duplicate signals found")
    
    # Column statistics
    for col in df.columns:
        if col in SignalsSchema.columns:
            col_stats = {
                "dtype": str(df[col].dtype),
                "null_count": df[col].isnull().sum(),
                "null_pct": df[col].isnull().mean() * 100,
                "unique_count": df[col].nunique()
            }
            report["column_stats"][col] = col_stats
    
    return report

# Test functions for contract validation
def test_signals_schema_validation():
    """Test signals schema validation with sample data."""
    # Create valid sample data
    sample_data = {
        "date": pd.date_range("2023-01-01", periods=5),
        "symbol": ["AAPL", "GOOGL", "MSFT", "TSLA", "AMZN"],
        "price": [150.0, 2800.0, 300.0, 200.0, 3200.0],
        "score": [75.5, 82.3, 68.9, 91.2, 77.8],
        "rec_type": ["BUY", "BUY", "HOLD", "BUY", "SELL"],
        "risk": ["MEDIUM", "HIGH", "LOW", "HIGH", "MEDIUM"],
        "breakout_up_score": [0.8, 0.0, 0.3, 1.0, 0.0],
        "breakout_dn_score": [0.0, 0.2, 0.0, 0.0, 0.5],
        "volume": [1000000, 500000, 2000000, 1500000, 800000],
        "atr_pct": [2.5, 3.2, 1.8, 4.1, 2.9],
        "stdev20_pct": [2.1, 2.8, 1.5, 3.5, 2.4],
        "regime": ["BULLISH", "NEUTRAL", "BULLISH", "BULLISH", "BEARISH"],
        "regime_strength": [0.8, 0.3, 0.7, 0.9, 0.6],
        "regime_str": ["Strong Bull", "Weak Neutral", "Moderate Bull", "Strong Bull", "Moderate Bear"]
    }
    
    df = pd.DataFrame(sample_data)
    
    # Test validation
    validated_df = validate_signals(df)
    assert len(validated_df) == 5
    assert validate_signals_contract(df) == True
    
    # Test validation report
    report = get_signals_validation_report(df)
    assert report["valid"] == True
    assert report["total_signals"] == 5
    
    print("✅ Signals contract validation tests passed")

if __name__ == "__main__":
    test_signals_schema_validation()

