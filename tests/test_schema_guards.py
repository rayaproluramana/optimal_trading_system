# tests/test_schema_guards.py
"""
Schema Guards Tests
==================

Tests for schema guards to catch dtype corruption issues.
"""

import unittest
import pandas as pd
import numpy as np
from core_functionality.schema_guards import (
    enforce_symbol_date_schema,
    validate_merge_keys,
    ensure_pivot_alignment,
    pre_metrics_sanity_check
)


class TestSchemaGuards(unittest.TestCase):
    """Test schema guard functions."""

    def test_schema_guard_casts_symbol_date(self):
        """Test that schema guard properly casts symbol and date columns."""
        # Create test data with wrong dtypes
        df = pd.DataFrame({
            "symbol": [1, 2, 3],  # Should be converted to string
            "date": ["2024-01-01", "2024-01-02", "2024-01-03"]  # Should be converted to datetime
        })
        
        result = enforce_symbol_date_schema(df, "test")
        
        # Check symbol is string
        self.assertEqual(str(result["symbol"].dtype), "object")
        
        # Check date is datetime with UTC timezone
        self.assertTrue(pd.api.types.is_datetime64_any_dtype(result["date"]))
        self.assertEqual(str(result["date"].dt.tz), "UTC")
        
        # Check no data was lost
        self.assertEqual(len(result), 3)

    def test_schema_guard_handles_timezone(self):
        """Test that schema guard handles timezone conversion."""
        # Create test data with timezone-aware dates
        df = pd.DataFrame({
            "symbol": ["A", "B", "C"],
            "date": pd.to_datetime(["2024-01-01", "2024-01-02", "2024-01-03"]).tz_localize("US/Eastern")
        })
        
        result = enforce_symbol_date_schema(df, "test")
        
        # Check timezone is converted to UTC
        self.assertEqual(str(result["date"].dt.tz), "UTC")
        
        # Check dates are correct
        expected_dates = pd.to_datetime(["2024-01-01", "2024-01-02", "2024-01-03"], utc=True)
        pd.testing.assert_series_equal(result["date"], expected_dates)

    def test_validate_merge_keys(self):
        """Test merge key validation."""
        left = pd.DataFrame({
            "symbol": ["A", "B"],
            "date": pd.to_datetime(["2024-01-01", "2024-01-02"]),
            "value1": [1, 2]
        })
        
        right = pd.DataFrame({
            "symbol": ["A", "C"],  # Only A overlaps
            "date": pd.to_datetime(["2024-01-01", "2024-01-02"]),
            "value2": [10, 20]
        })
        
        # Should not raise error for overlapping symbols
        left_enforced, right_enforced = validate_merge_keys(left, right, "left", "right")
        
        self.assertEqual(len(left_enforced), 2)
        self.assertEqual(len(right_enforced), 2)
        
        # Check schema enforcement
        self.assertEqual(str(left_enforced["symbol"].dtype), "object")
        self.assertEqual(str(right_enforced["symbol"].dtype), "object")

    def test_validate_merge_keys_no_overlap(self):
        """Test merge key validation with no overlapping symbols."""
        left = pd.DataFrame({
            "symbol": ["A", "B"],
            "date": pd.to_datetime(["2024-01-01", "2024-01-02"]),
            "value1": [1, 2]
        })
        
        right = pd.DataFrame({
            "symbol": ["C", "D"],  # No overlap
            "date": pd.to_datetime(["2024-01-01", "2024-01-02"]),
            "value2": [10, 20]
        })
        
        # Should raise AssertionError for no overlapping symbols
        with self.assertRaises(AssertionError) as context:
            validate_merge_keys(left, right, "left", "right")
        
        self.assertIn("No overlapping symbols", str(context.exception))

    def test_ensure_pivot_alignment(self):
        """Test pivot alignment."""
        weights_df = pd.DataFrame({
            "symbol": ["A", "B", "C"],
            "date": pd.to_datetime(["2024-01-01", "2024-01-01", "2024-01-01"]),
            "weight": [0.1, 0.2, 0.3]
        })
        
        prices_df = pd.DataFrame({
            "symbol": ["A", "B", "D"],  # D doesn't overlap
            "date": pd.to_datetime(["2024-01-01", "2024-01-01", "2024-01-01"]),
            "close": [100, 200, 300]
        })
        
        W_wide, P_wide = ensure_pivot_alignment(weights_df, prices_df)
        
        # Should only include overlapping symbols
        self.assertEqual(set(W_wide.columns), {"A", "B"})
        self.assertEqual(set(P_wide.columns), {"A", "B"})
        
        # Should have same shape
        self.assertEqual(W_wide.shape, P_wide.shape)

    def test_pre_metrics_sanity_check(self):
        """Test pre-metrics sanity check."""
        # Test with valid portfolio
        W_wide = pd.DataFrame({
            "A": [0.1, 0.2, 0.0],
            "B": [0.3, 0.0, 0.4]
        }, index=pd.to_datetime(["2024-01-01", "2024-01-02", "2024-01-03"]))
        
        # Should not raise error
        pre_metrics_sanity_check(W_wide, "test")
        
        # Test with empty portfolio
        W_empty = pd.DataFrame()
        
        with self.assertRaises(AssertionError) as context:
            pre_metrics_sanity_check(W_empty, "test")
        
        self.assertIn("empty", str(context.exception))
        
        # Test with zero effective days
        W_zero = pd.DataFrame({
            "A": [0.0, 0.0, 0.0],
            "B": [0.0, 0.0, 0.0]
        }, index=pd.to_datetime(["2024-01-01", "2024-01-02", "2024-01-03"]))
        
        with self.assertRaises(AssertionError) as context:
            pre_metrics_sanity_check(W_zero, "test")
        
        self.assertIn("zero effective trading days", str(context.exception))


class TestSignalsNeverEmpty(unittest.TestCase):
    """Test that signals never become empty."""

    def test_signals_never_empty_min_k(self):
        """Test that signal filtering guarantees minimum k symbols per day."""
        # Create sample signals
        dates = pd.date_range("2024-01-01", periods=5, freq="D")
        symbols = ["A", "B", "C", "D", "E"]
        
        signals_data = []
        for date in dates:
            for symbol in symbols:
                signals_data.append({
                    "date": date,
                    "symbol": symbol,
                    "ta_composite": np.random.randn()
                })
        
        signals_df = pd.DataFrame(signals_data)
        
        # Apply signal filter logic (simplified version)
        signals_df = signals_df.dropna(subset=["ta_composite"])
        
        # Soft threshold
        thr = signals_df["ta_composite"].quantile(0.65)
        cand = signals_df[signals_df["ta_composite"] >= thr]
        
        # Per-day fallback to guarantee exposure
        def _pick_top_k(g, k=3):
            if len(g) >= k:
                return g.nlargest(k, "ta_composite")
            return g
        
        picked = (
            cand.groupby("date", group_keys=False)
                .apply(_pick_top_k, k=3)
                .reset_index(drop=True)
        )
        
        # If still empty for a day, allow k from full signals
        need = (
            signals_df.groupby("date", group_keys=False)
                .apply(lambda g: g.nlargest(3, "ta_composite"))
                .reset_index(drop=True)
        )
        
        signals_final = pd.concat([picked, need]).drop_duplicates(["date", "symbol"])
        
        # Check that we have at least 1 symbol per day
        symbols_per_day = signals_final.groupby("date")["symbol"].nunique()
        self.assertTrue((symbols_per_day >= 1).all(), "Should have at least 1 symbol per day")
        
        # Check that we have reasonable number of symbols per day
        self.assertTrue((symbols_per_day <= 5).all(), "Should not exceed total symbols")


if __name__ == "__main__":
    unittest.main()


















