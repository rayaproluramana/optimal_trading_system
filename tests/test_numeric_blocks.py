"""
PYTEST TESTS FOR NUMERIC BLOCK BEHAVIOR
Lock in the centralized assign_numeric pattern to prevent regressions.
"""

import pytest
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import sys
from pathlib import Path

# Add project root to path
sys.path.append(str(Path(__file__).parent.parent))

from core_functionality.production_indicators import ProductionIndicators
from core_functionality.utils.emit import assign_numeric, validate_numeric_columns


@pytest.fixture
def prices_sample():
    """Create a sample price DataFrame for testing."""
    np.random.seed(42)
    end_date = datetime.now()
    start_date = end_date - timedelta(days=100)
    date_range = pd.date_range(start=start_date, end=end_date, freq='D')
    date_range = date_range[date_range.weekday < 5]  # Business days only
    
    n_days = len(date_range)
    base_price = 100.0
    trend = np.linspace(0, 0.1, n_days)
    noise = np.random.normal(0, 0.02, n_days)
    returns = trend + noise
    
    data = []
    current_price = base_price
    for i, date in enumerate(date_range):
        daily_return = returns[i]
        new_price = current_price * (1 + daily_return)
        
        volatility = abs(np.random.normal(0, 0.01))
        high = new_price * (1 + volatility)
        low = new_price * (1 - volatility)
        open_price = current_price * (1 + np.random.normal(0, 0.005))
        volume = int(np.random.lognormal(10, 1))
        
        data.append({
            'symbol': 'TEST_STOCK',
            'date': date,
            'open': open_price,
            'high': high,
            'low': low,
            'close': new_price,
            'volume': volume
        })
        current_price = new_price
    
    return pd.DataFrame(data)


@pytest.fixture
def production_indicators():
    """Create ProductionIndicators instance for testing."""
    config = {
        "features": {
            "bundle": "institutional",
            "min_coverage_pct": 95.0
        },
        "filters": {
            "adx_min": 20,
            "vol_confirm": True,
            "squeeze_only": False
        },
        "patterns": {
            "confirm_bars": 2,
            "min_quality": "strict"
        }
    }
    return ProductionIndicators(config)


def test_emit_is_numeric_block(prices_sample, production_indicators):
    """Test that all indicators are emitted as float64 numeric blocks."""
    df = prices_sample.copy()
    out = production_indicators._calculate_symbol_indicators(df)
    
    # Must be float64 columns
    must_be_float = [
        "adx_14", "dmi_pos_14", "dmi_neg_14", "cci_20", "mfi_14", 
        "obv", "vpt", "bb_width_20_2", "keltner_width_20_1_5",
        "pivot_high_5_5", "pivot_low_5_5", "vol_breakout", "squeeze",
        "rsi_14", "macd", "ema_50", "ema_200", "golden_cross", "death_cross"
    ]
    
    # Check that all expected columns exist and are float64
    for col in must_be_float:
        if col in out.columns:
            assert str(out[col].dtype) == "float64", f"Column {col} is not float64: {out[col].dtype}"
            assert pd.api.types.is_numeric_dtype(out[col]), f"Column {col} is not numeric"
    
    # Validate using the utility function
    assert validate_numeric_columns(out, must_be_float), "Numeric validation failed"


def test_assign_numeric_basic():
    """Test basic assign_numeric functionality."""
    df = pd.DataFrame({'a': [1, 2, 3]})
    
    # Test with Series
    series_data = pd.Series([4, 5, 6])
    result = assign_numeric(df, {'b': series_data})
    
    assert 'b' in result.columns
    assert str(result['b'].dtype) == "float64"
    assert pd.api.types.is_numeric_dtype(result['b'])
    
    # Test with array
    array_data = np.array([7, 8, 9])
    result = assign_numeric(df, {'c': array_data})
    
    assert 'c' in result.columns
    assert str(result['c'].dtype) == "float64"
    assert pd.api.types.is_numeric_dtype(result['c'])


def test_assign_numeric_index_alignment():
    """Test assign_numeric handles index alignment correctly."""
    df = pd.DataFrame({'a': [1, 2, 3]}, index=[0, 1, 2])
    
    # Series with different index
    series_data = pd.Series([4, 5, 6], index=[1, 2, 3])
    result = assign_numeric(df, {'b': series_data})
    
    assert 'b' in result.columns
    assert str(result['b'].dtype) == "float64"
    # Should be aligned with df index
    assert result['b'].iloc[0] == 0.0  # Filled with 0.0 for missing index
    assert result['b'].iloc[1] == 4.0
    assert result['b'].iloc[2] == 5.0


def test_assign_numeric_error_handling():
    """Test assign_numeric handles errors gracefully."""
    df = pd.DataFrame({'a': [1, 2, 3]})
    
    # Test with invalid data that should be coerced
    invalid_data = ['x', 'y', 'z']
    result = assign_numeric(df, {'b': invalid_data})
    
    assert 'b' in result.columns
    assert str(result['b'].dtype) == "float64"
    # Should be NaN for invalid data
    assert result['b'].isna().all()


def test_filter_masks_numeric(prices_sample, production_indicators):
    """Test that filter masks are emitted as float64."""
    df = prices_sample.copy()
    
    # First calculate indicators
    df_with_indicators = production_indicators._calculate_symbol_indicators(df)
    
    # Then create filter masks
    result = production_indicators.create_filter_masks(df_with_indicators)
    
    # Check filter columns are float64
    filter_cols = ["adx_filter", "vol_confirm_filter", "squeeze_filter", "combined_filter"]
    for col in filter_cols:
        if col in result.columns:
            assert str(result[col].dtype) == "float64", f"Filter column {col} is not float64: {result[col].dtype}"
            assert pd.api.types.is_numeric_dtype(result[col]), f"Filter column {col} is not numeric"


def test_no_buffer_dtype_warnings(prices_sample, production_indicators, caplog):
    """Test that no Buffer dtype mismatch warnings are emitted."""
    df = prices_sample.copy()
    
    # Clear any existing log records
    caplog.clear()
    
    # Calculate indicators - should not emit dtype warnings
    result = production_indicators._calculate_symbol_indicators(df)
    
    # Check that no dtype mismatch warnings were logged
    warning_messages = [record.message for record in caplog.records if record.levelname == "WARNING"]
    dtype_warnings = [msg for msg in warning_messages if "Buffer dtype mismatch" in msg]
    
    assert len(dtype_warnings) == 0, f"Found dtype warnings: {dtype_warnings}"


def test_coverage_gates_work(prices_sample, production_indicators):
    """Test that coverage gates work correctly."""
    df = prices_sample.copy()
    result = production_indicators._calculate_symbol_indicators(df)
    
    # Apply feature contract and coverage gates
    feature_contract = production_indicators.get_feature_contract()
    final_result = production_indicators._apply_feature_contract_and_gates(result)
    
    # Check that coverage gates were applied
    for feature in feature_contract:
        if feature in final_result.columns:
            coverage_pct = (final_result[feature].notna().sum() / len(final_result)) * 100
            assert coverage_pct >= 95.0, f"Feature {feature} has coverage {coverage_pct:.1f}% < 95%"


def test_composite_bounds_validation(prices_sample, production_indicators):
    """Test that composite bounds validation works."""
    df = prices_sample.copy()
    result = production_indicators._calculate_symbol_indicators(df)
    
    # Apply feature contract
    feature_contract = production_indicators.get_feature_contract()
    final_result = production_indicators._apply_feature_contract_and_gates(result)
    
    # Check that all numeric columns are properly bounded
    numeric_cols = [col for col in final_result.columns if pd.api.types.is_numeric_dtype(final_result[col])]
    
    for col in numeric_cols:
        series = final_result[col]
        if series.notna().any():
            std = series.std()
            assert np.isfinite(std), f"Column {col} has non-finite std: {std}"
            # Most indicators should have reasonable std (not too extreme)
            # Price/volume columns can have higher std due to financial data nature
            if col in ['open', 'high', 'low', 'close', 'volume']:
                # Price/volume columns can have much higher std (financial data)
                assert std < 100000, f"Column {col} has extreme std: {std}"
            else:
                # Indicator columns should be more bounded
                assert std < 100, f"Column {col} has extreme std: {std}"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
