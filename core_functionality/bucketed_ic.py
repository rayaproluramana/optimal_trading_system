"""
Bucketed IC Analysis Module
===========================

Implements bucketed IC analysis and isotonic mapping for alpha capture.
"""

from __future__ import annotations
import pandas as pd
import numpy as np
from sklearn.isotonic import IsotonicRegression
from typing import Dict, Any, Tuple


def compute_bucketed_ic(
    scores: pd.DataFrame, returns: pd.DataFrame, n_buckets: int = 10
) -> Dict[str, Any]:
    """
    Compute IC by score buckets for each day.

    Args:
        scores: DataFrame [date x symbol] with signal scores
        returns: DataFrame [date x symbol] with forward returns
        n_buckets: Number of buckets to create

    Returns:
        Dictionary with bucketed IC results
    """
    results = []

    for date in scores.index:
        if date not in returns.index:
            continue

        day_scores = scores.loc[date].dropna()
        day_returns = returns.loc[date].dropna()

        # Align scores and returns
        common_symbols = day_scores.index.intersection(day_returns.index)
        if len(common_symbols) < n_buckets:
            continue

        aligned_scores = day_scores[common_symbols]
        aligned_returns = day_returns[common_symbols]

        # Create buckets based on score quantiles
        bucket_labels = pd.qcut(aligned_scores, q=n_buckets, labels=False, duplicates="drop")

        # Compute bucket statistics
        bucket_stats = []
        for bucket in range(n_buckets):
            bucket_mask = bucket_labels == bucket
            if bucket_mask.sum() == 0:
                continue

            bucket_scores = aligned_scores[bucket_mask]
            bucket_returns = aligned_returns[bucket_mask]

            bucket_stats.append(
                {
                    "date": date,
                    "bucket": bucket,
                    "n_symbols": len(bucket_scores),
                    "avg_score": bucket_scores.mean(),
                    "avg_return": bucket_returns.mean(),
                    "ic": bucket_scores.corr(bucket_returns),
                    "score_std": bucket_scores.std(),
                    "return_std": bucket_returns.std(),
                }
            )

        results.extend(bucket_stats)

    return pd.DataFrame(results)


def compute_isotonic_mapping(
    scores: pd.DataFrame, returns: pd.DataFrame, min_periods: int = 252
) -> Dict[str, Any]:
    """
    Compute isotonic mapping from scores to expected returns.

    Args:
        scores: DataFrame [date x symbol] with signal scores
        returns: DataFrame [date x symbol] with forward returns
        min_periods: Minimum periods for mapping

    Returns:
        Dictionary with isotonic mapping results
    """
    # Flatten data for isotonic regression
    score_values = []
    return_values = []

    for date in scores.index:
        if date not in returns.index:
            continue

        day_scores = scores.loc[date].dropna()
        day_returns = returns.loc[date].dropna()

        # Align scores and returns
        common_symbols = day_scores.index.intersection(day_returns.index)
        if len(common_symbols) < 10:  # Need minimum observations
            continue

        aligned_scores = day_scores[common_symbols]
        aligned_returns = day_returns[common_symbols]

        score_values.extend(aligned_scores.values)
        return_values.extend(aligned_returns.values)

    if len(score_values) < min_periods:
        return {"mapping": None, "r2": 0.0, "n_obs": len(score_values)}

    # Fit isotonic regression
    iso_reg = IsotonicRegression(out_of_bounds="clip")
    iso_reg.fit(score_values, return_values)

    # Compute R-squared
    predicted = iso_reg.predict(score_values)
    ss_res = np.sum((return_values - predicted) ** 2)
    ss_tot = np.sum((return_values - np.mean(return_values)) ** 2)
    r2 = 1 - (ss_res / ss_tot) if ss_tot > 0 else 0.0

    return {
        "mapping": iso_reg,
        "r2": r2,
        "n_obs": len(score_values),
        "score_range": (min(score_values), max(score_values)),
        "return_range": (min(return_values), max(return_values)),
    }


def apply_isotonic_sizing(
    scores: pd.DataFrame, isotonic_mapping: Any, base_weight: float = 0.05, max_weight: float = 0.15
) -> pd.DataFrame:
    """
    Apply isotonic mapping to size positions based on expected returns.

    Args:
        scores: DataFrame [date x symbol] with signal scores
        isotonic_mapping: Fitted isotonic regression model
        base_weight: Base weight for zero expected return
        max_weight: Maximum weight cap

    Returns:
        DataFrame with sized weights
    """
    if isotonic_mapping is None:
        return scores * base_weight

    # Predict expected returns
    expected_returns = isotonic_mapping.predict(scores.values.flatten())
    expected_returns = expected_returns.reshape(scores.shape)
    expected_returns = pd.DataFrame(expected_returns, index=scores.index, columns=scores.columns)

    # Clip negative expected returns to zero
    expected_returns = expected_returns.clip(lower=0.0)

    # Scale to weights
    weights = base_weight + (expected_returns * (max_weight - base_weight))
    weights = weights.clip(upper=max_weight)

    return weights


def analyze_bucketed_performance(bucketed_ic_df: pd.DataFrame) -> Dict[str, Any]:
    """
    Analyze bucketed IC performance.

    Args:
        bucketed_ic_df: DataFrame from compute_bucketed_ic

    Returns:
        Dictionary with performance analysis
    """
    if bucketed_ic_df.empty:
        return {"error": "No bucketed IC data"}

    # Aggregate by bucket
    bucket_summary = (
        bucketed_ic_df.groupby("bucket")
        .agg({"avg_score": "mean", "avg_return": "mean", "ic": "mean", "n_symbols": "mean"})
        .reset_index()
    )

    # Compute monotonicity
    bucket_summary = bucket_summary.sort_values("bucket")
    score_monotonic = bucket_summary["avg_score"].is_monotonic_increasing
    return_monotonic = bucket_summary["avg_return"].is_monotonic_increasing

    # Top decile performance
    top_decile = bucket_summary[bucket_summary["bucket"] == bucket_summary["bucket"].max()]
    top_decile_return = top_decile["avg_return"].iloc[0] if not top_decile.empty else 0.0

    return {
        "bucket_summary": bucket_summary,
        "score_monotonic": score_monotonic,
        "return_monotonic": return_monotonic,
        "top_decile_return": top_decile_return,
        "avg_ic": bucketed_ic_df["ic"].mean(),
        "ic_std": bucketed_ic_df["ic"].std(),
        "total_observations": len(bucketed_ic_df),
    }
