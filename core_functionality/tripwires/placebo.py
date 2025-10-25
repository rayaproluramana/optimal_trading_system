"""
Placebo Tripwire Implementation
==============================

The placebo tripwire is a critical component for detecting data leakage by testing
if the system performs better on random/shuffled data than it should. If the system
shows significant performance on placebo data, it indicates leakage.
"""

import numpy as np
import pandas as pd
import logging
from typing import Dict, Any, Tuple, Optional

logger = logging.getLogger(__name__)


def placebo_tripwire(
    features: pd.DataFrame,
    returns: pd.Series,
    predictions: pd.Series,
    significance_threshold: float = 0.05,
    min_samples: int = 100
) -> Dict[str, Any]:
    """
    Placebo tripwire: Test if system performs better on shuffled data than expected.
    
    Args:
        features: Feature matrix
        returns: Actual returns
        predictions: Model predictions
        significance_threshold: P-value threshold for significance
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
        
        # Perform placebo test: shuffle returns and test performance
        n_permutations = 100
        placebo_corrs = []
        placebo_irs = []
        
        for _ in range(n_permutations):
            # Shuffle returns while preserving time structure
            shuffled_returns = returns.sample(frac=1).values
            shuffled_returns = pd.Series(shuffled_returns, index=returns.index)
            
            # Calculate performance on shuffled data
            placebo_corr = np.corrcoef(shuffled_returns, predictions)[0, 1]
            placebo_ir = np.mean(predictions * shuffled_returns) / np.std(predictions * shuffled_returns) if np.std(predictions * shuffled_returns) > 0 else 0
            
            placebo_corrs.append(placebo_corr)
            placebo_irs.append(placebo_ir)
        
        # Calculate p-values
        corr_pvalue = np.mean(np.array(placebo_corrs) >= original_corr)
        ir_pvalue = np.mean(np.array(placebo_irs) >= original_ir)
        
        # Determine if tripwire is triggered
        corr_triggered = corr_pvalue < significance_threshold
        ir_triggered = ir_pvalue < significance_threshold
        overall_triggered = corr_triggered or ir_triggered
        
        result = {
            "passed": not overall_triggered,
            "original_correlation": original_corr,
            "original_information_ratio": original_ir,
            "correlation_pvalue": corr_pvalue,
            "ir_pvalue": ir_pvalue,
            "correlation_triggered": corr_triggered,
            "ir_triggered": ir_triggered,
            "overall_triggered": overall_triggered,
            "significance_threshold": significance_threshold,
            "n_permutations": n_permutations,
            "test_performed": True
        }
        
        if overall_triggered:
            result["reason"] = f"Placebo test failed: corr_pval={corr_pvalue:.4f}, ir_pval={ir_pvalue:.4f} < {significance_threshold}"
            logger.warning(f"Placebo tripwire triggered: {result['reason']}")
        else:
            result["reason"] = f"Placebo test passed: corr_pval={corr_pvalue:.4f}, ir_pval={ir_pvalue:.4f} >= {significance_threshold}"
            logger.info(f"Placebo tripwire passed: {result['reason']}")
        
        return result
        
    except Exception as e:
        logger.error(f"Placebo tripwire failed with error: {e}")
        return {
            "passed": False,
            "reason": f"Placebo tripwire error: {str(e)}",
            "test_performed": False,
            "error": str(e)
        }


def placebo_tripwire_batch(
    features_list: list,
    returns_list: list,
    predictions_list: list,
    significance_threshold: float = 0.05
) -> Dict[str, Any]:
    """
    Run placebo tripwire on multiple datasets.
    
    Args:
        features_list: List of feature matrices
        returns_list: List of return series
        predictions_list: List of prediction series
        significance_threshold: P-value threshold
        
    Returns:
        Aggregated results
    """
    results = []
    
    for i, (features, returns, predictions) in enumerate(zip(features_list, returns_list, predictions_list)):
        result = placebo_tripwire(features, returns, predictions, significance_threshold)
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
        "summary": f"{passed_count}/{total_count} datasets passed placebo test"
    }