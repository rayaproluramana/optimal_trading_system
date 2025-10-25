"""
Jackknife Tripwire Implementation
================================

The jackknife tripwire detects overfitting by testing the stability of performance
across different subsets of the data. High variance in performance suggests overfitting.
"""

import numpy as np
import pandas as pd
import logging
from typing import Dict, Any, Tuple, Optional

logger = logging.getLogger(__name__)


def jackknife_tripwire(
    features: pd.DataFrame,
    returns: pd.Series,
    predictions: pd.Series,
    n_subsets: int = 10,
    stability_threshold: float = 0.2,
    min_samples: int = 100
) -> Dict[str, Any]:
    """
    Jackknife tripwire: Test stability of performance across data subsets.
    
    Args:
        features: Feature matrix
        returns: Actual returns
        predictions: Model predictions
        n_subsets: Number of jackknife subsets to test
        stability_threshold: Maximum acceptable coefficient of variation
        min_samples: Minimum samples required for test
        
    Returns:
        Dict with tripwire results
    """
    try:
        if len(features) < min_samples:
            return {
                "passed": True,
                "reason": f"Insufficient samples ({len(features)} < {min_samples})",
                "test_performed": False
            }
        
        # Calculate original performance metrics
        original_corr = np.corrcoef(returns, predictions)[0, 1]
        original_ir = np.mean(predictions * returns) / np.std(predictions * returns) if np.std(predictions * returns) > 0 else 0
        
        # Create jackknife subsets
        subset_size = len(features) // n_subsets
        if subset_size < 10:  # Ensure minimum subset size
            n_subsets = len(features) // 10
            subset_size = 10
        
        correlations = []
        information_ratios = []
        
        for i in range(n_subsets):
            # Create subset by removing one segment
            start_idx = i * subset_size
            end_idx = min((i + 1) * subset_size, len(features))
            
            # Create mask excluding this subset
            mask = np.ones(len(features), dtype=bool)
            mask[start_idx:end_idx] = False
            
            if np.sum(mask) < 10:  # Skip if remaining subset too small
                continue
            
            # Calculate performance on subset
            subset_returns = returns[mask]
            subset_predictions = predictions[mask]
            
            if len(subset_returns) > 1 and np.std(subset_predictions) > 0:
                subset_corr = np.corrcoef(subset_returns, subset_predictions)[0, 1]
                subset_ir = np.mean(subset_predictions * subset_returns) / np.std(subset_predictions * subset_returns)
                
                correlations.append(subset_corr)
                information_ratios.append(subset_ir)
        
        if len(correlations) < 3:  # Need at least 3 subsets for meaningful test
            return {
                "passed": True,
                "reason": f"Insufficient subsets ({len(correlations)} < 3)",
                "test_performed": False
            }
        
        # Calculate stability metrics
        corr_mean = np.mean(correlations)
        corr_std = np.std(correlations)
        corr_cv = corr_std / abs(corr_mean) if corr_mean != 0 else float('inf')
        
        ir_mean = np.mean(information_ratios)
        ir_std = np.std(information_ratios)
        ir_cv = ir_std / abs(ir_mean) if ir_mean != 0 else float('inf')
        
        # Determine if tripwire is triggered
        corr_triggered = corr_cv > stability_threshold
        ir_triggered = ir_cv > stability_threshold
        overall_triggered = corr_triggered or ir_triggered
        
        result = {
            "passed": not overall_triggered,
            "original_correlation": original_corr,
            "original_information_ratio": original_ir,
            "correlation_mean": corr_mean,
            "correlation_std": corr_std,
            "correlation_cv": corr_cv,
            "ir_mean": ir_mean,
            "ir_std": ir_std,
            "ir_cv": ir_cv,
            "correlation_triggered": corr_triggered,
            "ir_triggered": ir_triggered,
            "overall_triggered": overall_triggered,
            "n_subsets": len(correlations),
            "stability_threshold": stability_threshold,
            "test_performed": True
        }
        
        if overall_triggered:
            result["reason"] = f"Jackknife test failed: corr_cv={corr_cv:.4f}, ir_cv={ir_cv:.4f} > {stability_threshold}"
            logger.warning(f"Jackknife tripwire triggered: {result['reason']}")
        else:
            result["reason"] = f"Jackknife test passed: corr_cv={corr_cv:.4f}, ir_cv={ir_cv:.4f} <= {stability_threshold}"
            logger.info(f"Jackknife tripwire passed: {result['reason']}")
        
        return result
        
    except Exception as e:
        logger.error(f"Jackknife tripwire failed with error: {e}")
        return {
            "passed": False,
            "reason": f"Jackknife tripwire error: {str(e)}",
            "test_performed": False,
            "error": str(e)
        }


def jackknife_tripwire_batch(
    features_list: list,
    returns_list: list,
    predictions_list: list,
    n_subsets: int = 10,
    stability_threshold: float = 0.2
) -> Dict[str, Any]:
    """
    Run jackknife tripwire on multiple datasets.
    
    Args:
        features_list: List of feature matrices
        returns_list: List of return series
        predictions_list: List of prediction series
        n_subsets: Number of jackknife subsets
        stability_threshold: Maximum acceptable CV
        
    Returns:
        Aggregated results
    """
    results = []
    
    for i, (features, returns, predictions) in enumerate(zip(features_list, returns_list, predictions_list)):
        result = jackknife_tripwire(features, returns, predictions, n_subsets, stability_threshold)
        result["dataset_index"] = i
        results.append(result)
    
    # Aggregate results
    passed_count = sum(1 for r in results if r["passed"])
    total_count = len(results)
    
    return {
        "overall_passed": passed_count == total_count,
        "passed_count": passed_count,
        "total_count": total_count,
        "individual_results": results,
        "summary": f"{passed_count}/{total_count} datasets passed jackknife test"
    }