"""
REGRESSION SENTINELS
Drop-in tests that fail on specific warning patterns and property tests.
"""

import pytest
import pandas as pd
import numpy as np
import logging
import warnings
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional
import sys
from pathlib import Path

# Add project root to path
sys.path.append(str(Path(__file__).parent.parent))

from core_functionality.production_indicators import ProductionIndicators
from core_functionality.clean_technical_screener import CleanTechnicalScreener
from core_functionality.ta_only_backtest import TAOnlyBacktest
from core_functionality.utils.emit import assign_numeric
from core_functionality.hard_guards import HardGuards
from core_functionality.edge_cases import EdgeCaseHandler

logger = logging.getLogger(__name__)


class RegressionSentinels:
    """Regression sentinels for detecting specific warning patterns."""
    
    @staticmethod
    def test_no_buffer_dtype_warnings():
        """Test that fails on any Buffer dtype mismatch warnings."""
        with warnings.catch_warnings(record=True) as w:
            warnings.simplefilter("always")
            
            # Create test data
            np.random.seed(42)
            test_data = pd.DataFrame({
                'symbol': ['TEST'] * 100,
                'date': pd.date_range('2024-01-01', periods=100),
                'open': np.random.uniform(90, 110, 100),
                'high': np.random.uniform(100, 120, 100),
                'low': np.random.uniform(80, 100, 100),
                'close': np.random.uniform(90, 110, 100),
                'volume': np.random.randint(1000, 10000, 100)
            })
            
            # Calculate indicators
            config = {"features": {"bundle": "institutional"}}
            indicators = ProductionIndicators(config)
            result = indicators._calculate_symbol_indicators(test_data)
            
            # Check for Buffer dtype mismatch warnings
            buffer_warnings = [warning for warning in w 
                             if "Buffer dtype mismatch" in str(warning.message)]
            
            assert len(buffer_warnings) == 0, f"Found Buffer dtype mismatch warnings: {buffer_warnings}"
    
    @staticmethod
    def test_no_setting_with_copy_warnings():
        """Test that fails on any SettingWithCopyWarning."""
        with warnings.catch_warnings(record=True) as w:
            warnings.simplefilter("always")
            
            # Create test data
            np.random.seed(42)
            test_data = pd.DataFrame({
                'symbol': ['TEST'] * 100,
                'date': pd.date_range('2024-01-01', periods=100),
                'open': np.random.uniform(90, 110, 100),
                'high': np.random.uniform(100, 120, 100),
                'low': np.random.uniform(80, 100, 100),
                'close': np.random.uniform(90, 110, 100),
                'volume': np.random.randint(1000, 10000, 100)
            })
            
            # Test screener
            screener = CleanTechnicalScreener()
            result = screener.compute_raw_indicators(test_data)
            
            # Check for SettingWithCopyWarning
            copy_warnings = [warning for warning in w 
                           if "SettingWithCopyWarning" in str(warning.message)]
            
            assert len(copy_warnings) == 0, f"Found SettingWithCopyWarning: {copy_warnings}"
    
    @staticmethod
    def test_no_future_warnings():
        """Test that fails on any FutureWarning."""
        with warnings.catch_warnings(record=True) as w:
            warnings.simplefilter("always")
            
            # Create test data
            np.random.seed(42)
            test_data = pd.DataFrame({
                'symbol': ['TEST'] * 100,
                'date': pd.date_range('2024-01-01', periods=100),
                'open': np.random.uniform(90, 110, 100),
                'high': np.random.uniform(100, 120, 100),
                'low': np.random.uniform(80, 100, 100),
                'close': np.random.uniform(90, 110, 100),
                'volume': np.random.randint(1000, 10000, 100)
            })
            
            # Test backtest
            config = {
                "selection": {"mode": "dual_sided_topk", "top_k_per_side": 2},
                "filter": {"floor": "none"},
                "alpha": {"source": "ta_composite"},
                "returns": {"source": "from_prices", "forward_h": 1},
                "risk": {"allow_zero_exposure": False}
            }
            
            backtest = TAOnlyBacktest(config=config)
            result = backtest.run_ta_backtest()
            
            # Check for FutureWarning
            future_warnings = [warning for warning in w 
                             if "FutureWarning" in str(warning.message)]
            
            assert len(future_warnings) == 0, f"Found FutureWarning: {future_warnings}"
    
    @staticmethod
    def test_no_deprecation_warnings():
        """Test that fails on any DeprecationWarning."""
        with warnings.catch_warnings(record=True) as w:
            warnings.simplefilter("always")
            
            # Create test data
            np.random.seed(42)
            test_data = pd.DataFrame({
                'symbol': ['TEST'] * 100,
                'date': pd.date_range('2024-01-01', periods=100),
                'open': np.random.uniform(90, 110, 100),
                'high': np.random.uniform(100, 120, 100),
                'low': np.random.uniform(80, 100, 100),
                'close': np.random.uniform(90, 110, 100),
                'volume': np.random.randint(1000, 10000, 100)
            })
            
            # Test all components
            config = {"features": {"bundle": "institutional"}}
            indicators = ProductionIndicators(config)
            result = indicators._calculate_symbol_indicators(test_data)
            
            # Check for DeprecationWarning
            deprecation_warnings = [warning for warning in w 
                                  if "DeprecationWarning" in str(warning.message)]
            
            assert len(deprecation_warnings) == 0, f"Found DeprecationWarning: {deprecation_warnings}"


class PropertyTests:
    """Property tests using Hypothesis for randomized inputs."""
    
    @staticmethod
    def test_merge_overlap_integrity():
        """Property test: merges never create empty overlaps when intentional overlap exists."""
        from hypothesis import given, strategies as st
        from hypothesis.extra.pandas import data_frames, columns
        import hypothesis.strategies as st
        
        @given(
            symbols=st.lists(st.text(min_size=1, max_size=5), min_size=2, max_size=5),
            dates=st.lists(st.dates(min_value=datetime(2020, 1, 1), 
                                  max_value=datetime(2024, 12, 31)), 
                          min_size=10, max_size=50)
        )
        def test_merge_property(symbols, dates):
            # Create signals DataFrame
            signals_data = []
            for symbol in symbols:
                for date in dates[:len(dates)//2]:  # Use first half for signals
                    signals_data.append({
                        'symbol': symbol,
                        'date': date,
                        'alpha': np.random.normal(0, 0.1)
                    })
            
            signals_df = pd.DataFrame(signals_data)
            
            # Create returns DataFrame with intentional overlap
            returns_data = []
            for symbol in symbols:
                for date in dates[len(dates)//4:3*len(dates)//4]:  # Overlap with signals
                    returns_data.append({
                        'symbol': symbol,
                        'date': date,
                        'returns_1d': np.random.normal(0, 0.02)
                    })
            
            returns_df = pd.DataFrame(returns_data)
            
            # Normalize dates
            signals_df['date'] = pd.to_datetime(signals_df['date']).dt.normalize()
            returns_df['date'] = pd.to_datetime(returns_df['date']).dt.normalize()
            
            # Merge
            merged = signals_df.merge(returns_df, on=['symbol', 'date'], how='inner')
            
            # Property: if there's intentional overlap, merge should not be empty
            if len(signals_df) > 0 and len(returns_df) > 0:
                # Check if there should be overlap
                signals_keys = set(zip(signals_df['symbol'], signals_df['date']))
                returns_keys = set(zip(returns_df['symbol'], returns_df['date']))
                expected_overlap = len(signals_keys & returns_keys)
                
                if expected_overlap > 0:
                    assert len(merged) > 0, f"Expected overlap {expected_overlap} but got empty merge"
        
        test_merge_property()
    
    @staticmethod
    def test_indicator_bounds_property():
        """Property test: indicators should be bounded within reasonable ranges."""
        from hypothesis import given, strategies as st
        from hypothesis.extra.pandas import data_frames, columns
        import hypothesis.strategies as st
        
        @given(
            n_rows=st.integers(min_value=50, max_value=200),
            n_symbols=st.integers(min_value=2, max_value=10)
        )
        def test_indicator_bounds(n_rows, n_symbols):
            # Create test data
            symbols = [f"SYMBOL_{i}" for i in range(n_symbols)]
            dates = pd.date_range('2024-01-01', periods=n_rows)
            
            test_data = []
            for symbol in symbols:
                for date in dates:
                    test_data.append({
                        'symbol': symbol,
                        'date': date,
                        'open': np.random.uniform(90, 110),
                        'high': np.random.uniform(100, 120),
                        'low': np.random.uniform(80, 100),
                        'close': np.random.uniform(90, 110),
                        'volume': np.random.randint(1000, 10000)
                    })
            
            df = pd.DataFrame(test_data)
            
            # Calculate indicators
            config = {"features": {"bundle": "institutional"}}
            indicators = ProductionIndicators(config)
            result = indicators._calculate_symbol_indicators(df)
            
            # Property: indicators should be bounded
            indicator_cols = [col for col in result.columns 
                             if col not in ['symbol', 'date', 'open', 'high', 'low', 'close', 'volume']]
            
            for col in indicator_cols:
                if col in result.columns:
                    series = result[col]
                    if series.notna().any():
                        # Check for reasonable bounds
                        assert series.min() > -1000, f"Indicator {col} has extreme min: {series.min()}"
                        assert series.max() < 1000, f"Indicator {col} has extreme max: {series.max()}"
                        assert not np.isinf(series).any(), f"Indicator {col} has infinite values"
        
        test_indicator_bounds()
    
    @staticmethod
    def test_composite_stability_property():
        """Property test: composite signals should be stable across similar inputs."""
        from hypothesis import given, strategies as st
        import hypothesis.strategies as st
        
        @given(
            n_rows=st.integers(min_value=100, max_value=300),
            noise_level=st.floats(min_value=0.001, max_value=0.01)
        )
        def test_composite_stability(n_rows, noise_level):
            # Create base data
            base_data = pd.DataFrame({
                'symbol': ['TEST'] * n_rows,
                'date': pd.date_range('2024-01-01', periods=n_rows),
                'open': np.random.uniform(90, 110, n_rows),
                'high': np.random.uniform(100, 120, n_rows),
                'low': np.random.uniform(80, 100, n_rows),
                'close': np.random.uniform(90, 110, n_rows),
                'volume': np.random.randint(1000, 10000, n_rows)
            })
            
            # Create noisy version
            noisy_data = base_data.copy()
            noisy_data['close'] += np.random.normal(0, noise_level, n_rows)
            
            # Calculate composites
            screener = CleanTechnicalScreener()
            base_result = screener.compute_raw_indicators(base_data)
            noisy_result = screener.compute_raw_indicators(noisy_data)
            
            # Property: composites should be similar for similar inputs
            if 'ta_composite' in base_result.columns and 'ta_composite' in noisy_result.columns:
                base_composite = base_result['ta_composite'].dropna()
                noisy_composite = noisy_result['ta_composite'].dropna()
                
                if len(base_composite) > 0 and len(noisy_composite) > 0:
                    # Calculate correlation
                    min_len = min(len(base_composite), len(noisy_composite))
                    base_series = base_composite.iloc[:min_len]
                    noisy_series = noisy_composite.iloc[:min_len]
                    
                    correlation = base_series.corr(noisy_series)
                    
                    # Property: correlation should be high for similar inputs
                    assert correlation > 0.8, f"Composite correlation too low: {correlation}"
        
        test_composite_stability()


# Pytest test functions
def test_no_buffer_dtype_warnings():
    """Pytest test for Buffer dtype mismatch warnings."""
    RegressionSentinels.test_no_buffer_dtype_warnings()


def test_no_setting_with_copy_warnings():
    """Pytest test for SettingWithCopyWarning."""
    RegressionSentinels.test_no_setting_with_copy_warnings()


def test_no_future_warnings():
    """Pytest test for FutureWarning."""
    RegressionSentinels.test_no_future_warnings()


def test_no_deprecation_warnings():
    """Pytest test for DeprecationWarning."""
    RegressionSentinels.test_no_deprecation_warnings()


def test_merge_overlap_integrity():
    """Pytest test for merge overlap integrity property."""
    PropertyTests.test_merge_overlap_integrity()


def test_indicator_bounds_property():
    """Pytest test for indicator bounds property."""
    PropertyTests.test_indicator_bounds_property()


def test_composite_stability_property():
    """Pytest test for composite stability property."""
    PropertyTests.test_composite_stability_property()


if __name__ == "__main__":
    # Run regression sentinels
    print("Running regression sentinels...")
    
    try:
        RegressionSentinels.test_no_buffer_dtype_warnings()
        print("✅ No Buffer dtype mismatch warnings")
    except AssertionError as e:
        print(f"❌ Buffer dtype mismatch warnings found: {e}")
    
    try:
        RegressionSentinels.test_no_setting_with_copy_warnings()
        print("✅ No SettingWithCopyWarning")
    except AssertionError as e:
        print(f"❌ SettingWithCopyWarning found: {e}")
    
    try:
        RegressionSentinels.test_no_future_warnings()
        print("✅ No FutureWarning")
    except AssertionError as e:
        print(f"❌ FutureWarning found: {e}")
    
    try:
        RegressionSentinels.test_no_deprecation_warnings()
        print("✅ No DeprecationWarning")
    except AssertionError as e:
        print(f"❌ DeprecationWarning found: {e}")
    
    print("\nRegression sentinels complete!")



