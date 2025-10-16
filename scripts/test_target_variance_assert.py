#!/usr/bin/env python3
"""
Test if _assert_target_variance is being called and what happens when it fails.
"""

import pandas as pd
import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from alphas.labeling.targets import _assert_target_variance


def test_target_variance_assert():
    """Test the target variance assertion."""
    print("=== TARGET VARIANCE ASSERT TEST ===")

    # Test with empty series
    print("\n--- Testing with empty series ---")
    empty_series = pd.Series([], dtype=float)
    try:
        _assert_target_variance(empty_series, "empty_test")
        print("ERROR: Should have raised ValueError for empty series!")
    except ValueError as e:
        print(f"SUCCESS: Correctly raised ValueError: {e}")
    except Exception as e:
        print(f"ERROR: Unexpected exception: {e}")

    # Test with constant series
    print("\n--- Testing with constant series ---")
    constant_series = pd.Series([1.0, 1.0, 1.0, 1.0], dtype=float)
    try:
        _assert_target_variance(constant_series, "constant_test")
        print("ERROR: Should have raised ValueError for constant series!")
    except ValueError as e:
        print(f"SUCCESS: Correctly raised ValueError: {e}")
    except Exception as e:
        print(f"ERROR: Unexpected exception: {e}")

    # Test with valid series
    print("\n--- Testing with valid series ---")
    valid_series = pd.Series([1.0, 2.0, 3.0, 4.0, 5.0], dtype=float)
    try:
        _assert_target_variance(valid_series, "valid_test")
        print("SUCCESS: No error raised for valid series")
    except Exception as e:
        print(f"ERROR: Unexpected exception for valid series: {e}")

    # Test with series that has too few unique values
    print("\n--- Testing with few unique values ---")
    few_unique = pd.Series([1.0, 1.0, 2.0, 2.0], dtype=float)  # Only 2 unique values
    try:
        _assert_target_variance(few_unique, "few_unique_test")
        print("ERROR: Should have raised ValueError for few unique values!")
    except ValueError as e:
        print(f"SUCCESS: Correctly raised ValueError: {e}")
    except Exception as e:
        print(f"ERROR: Unexpected exception: {e}")


if __name__ == "__main__":
    test_target_variance_assert()
