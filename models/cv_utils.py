"""
Cross-Validation Utilities for Robust Model Training
==================================================

Handles tiny sample sizes gracefully by adapting CV strategy to available data.
"""

from collections import Counter
import numpy as np
from sklearn.model_selection import StratifiedKFold, KFold
import logging

logger = logging.getLogger(__name__)

def choose_cv_strategy(y, task_kind="classification", requested_folds=3, min_folds=2):
    """
    Returns (cv, effective_n_splits, note)
    - For classification: uses StratifiedKFold if feasible, else plain KFold
    - Reduces folds to <= min_class_count
    - If even 2 folds aren't possible, return None (no-CV fit)
    """
    if task_kind != "classification":
        # regression: allow KFold; shrink to len(y)//2 minimum 2; else None
        y_arr = np.asarray(y)
        if y_arr.ndim > 1:
            y_arr = y_arr.ravel()  # Flatten if it's a 2D array
        n = len(y_arr)
        n_splits = max(min(requested_folds, max(2, n // 5)), min_folds) if n >= 10 else min_folds if n >= 4 else None
        if n_splits and n_splits >= 2:
            return KFold(n_splits=n_splits, shuffle=False), n_splits, f"KFold({n_splits})"
        return None, 0, "no_cv"

    # classification path
    y_arr = np.asarray(y)
    if y_arr.ndim > 1:
        y_arr = y_arr.ravel()  # Flatten if it's a 2D array
    counts = Counter(y_arr)
    min_class = min(counts.values()) if counts else 0
    n_splits = min(requested_folds, max(min_class, min_folds))
    if n_splits < 2:
        return None, 0, "no_cv"

    try:
        cv = StratifiedKFold(n_splits=n_splits, shuffle=False)
        return cv, n_splits, f"StratifiedKFold({n_splits})"
    except Exception:
        cv = KFold(n_splits=n_splits, shuffle=False)
        return cv, n_splits, f"KFold({n_splits})"

