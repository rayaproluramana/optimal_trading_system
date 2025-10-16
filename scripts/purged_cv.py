#!/usr/bin/env python3
"""
Purged, Embargoed Cross-Validation
Prevents data leakage in time series by purging overlapping periods and embargoing future data
"""

import numpy as np
import pandas as pd
from typing import Generator, Tuple, Union
import warnings
warnings.filterwarnings('ignore')

def purged_time_series_split(t_idx: np.ndarray, 
                           n_splits: int = 5, 
                           embargo_frac: float = 0.01) -> Generator[Tuple[np.ndarray, np.ndarray], None, None]:
    """
    Generate purged time series cross-validation splits
    
    Args:
        t_idx: Array of timestamps sorted ascending
        n_splits: Number of CV folds
        embargo_frac: Fraction of data to embargo between train/test
        
    Yields:
        Tuple of (train_indices, test_indices) for each fold
    """
    N = len(t_idx)
    fold_sizes = np.full(n_splits, N // n_splits, dtype=int)
    fold_sizes[:N % n_splits] += 1
    
    start = 0
    for k in range(n_splits):
        test_start, test_end = start, start + fold_sizes[k]
        start = test_end
        
        # Calculate embargo period
        emb = int(np.ceil(embargo_frac * N))
        
        # Purge overlapping periods
        train_end = max(0, test_start - emb)
        train_start = min(N, test_end + emb)
        
        # Create train indices (before test - embargo, after test + embargo)
        train_idx = np.r_[np.arange(0, train_end), np.arange(train_start, N)]
        test_idx = np.arange(test_start, test_end)
        
        yield train_idx, test_idx

def validate_purged_split(t_idx: np.ndarray, 
                         train_idx: np.ndarray, 
                         test_idx: np.ndarray,
                         embargo_frac: float = 0.01) -> bool:
    """
    Validate that a split is properly purged and embargoed
    
    Args:
        t_idx: Array of timestamps
        train_idx: Training indices
        test_idx: Test indices
        embargo_frac: Expected embargo fraction
        
    Returns:
        True if split is valid (no leakage)
    """
    if len(train_idx) == 0 or len(test_idx) == 0:
        return False
    
    # Get timestamps for train and test
    train_times = t_idx[train_idx]
    test_times = t_idx[test_idx]
    
    # Check for temporal ordering
    if np.max(train_times) >= np.min(test_times):
        return False
    
    # Check embargo period
    embargo_period = embargo_frac * (np.max(t_idx) - np.min(t_idx))
    gap = np.min(test_times) - np.max(train_times)
    
    return gap >= embargo_period

def purged_cv_with_validation(t_idx: np.ndarray,
                            n_splits: int = 5,
                            embargo_frac: float = 0.01) -> Generator[Tuple[np.ndarray, np.ndarray], None, None]:
    """
    Generate purged CV splits with validation
    
    Args:
        t_idx: Array of timestamps sorted ascending
        n_splits: Number of CV folds
        embargo_frac: Fraction of data to embargo
        
    Yields:
        Validated tuple of (train_indices, test_indices)
    """
    for train_idx, test_idx in purged_time_series_split(t_idx, n_splits, embargo_frac):
        if validate_purged_split(t_idx, train_idx, test_idx, embargo_frac):
            yield train_idx, test_idx
        else:
            print(f"Warning: Invalid split detected, skipping fold")

def demo_purged_cv():
    """Demonstrate purged cross-validation"""
    # Generate synthetic timestamps
    dates = pd.date_range('2020-01-01', periods=1000, freq='D')
    t_idx = dates.values
    
    print("=== Purged Cross-Validation Demo ===")
    print(f"Total samples: {len(t_idx)}")
    print(f"Date range: {dates[0]} to {dates[-1]}")
    
    fold_count = 0
    for train_idx, test_idx in purged_cv_with_validation(t_idx, n_splits=5, embargo_frac=0.01):
        fold_count += 1
        
        train_dates = dates[train_idx]
        test_dates = dates[test_idx]
        
        print(f"\nFold {fold_count}:")
        print(f"  Train: {len(train_idx)} samples ({train_dates[0]} to {train_dates[-1]})")
        print(f"  Test:  {len(test_idx)} samples ({test_dates[0]} to {test_dates[-1]})")
        print(f"  Gap:   {test_dates[0] - train_dates[-1]} days")
        
        # Validate no leakage
        is_valid = validate_purged_split(t_idx, train_idx, test_idx, 0.01)
        print(f"  Valid: {is_valid}")

if __name__ == "__main__":
    demo_purged_cv()




