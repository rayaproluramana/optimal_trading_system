"""
Extra Lag Tripwire Implementation
================================

The extra lag tripwire detects if the system is using future information by
testing performance with additional lag. If performance degrades significantly
with extra lag, it suggests the system was using future information.
"""

import numpy as np
import pandas as pd
import logging
from typing import Dict, Any, Tuple, Optional

logger = logging.getLogger(__name__)


def extra_lag_tripwire(
    features: pd.DataFrame,
    returns: pd.Series,
    predictions: pd.Series,
    lag_days: int = 1,
    performance_threshold: float = 0.1,
    min_samples: int = 100
) -> Dict[str, Any]:
    """
    Extra lag tripwire: Test if performance degrades significantly with extra lag.
    
    Args:
        features: Feature matrix
        returns: Actual returns
        predictions: Model predictions
        lag_days: Number of extra lag days to test
        performance_threshold: Maximum acceptable performance degradation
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
        
        # Apply extra lag to predictions
        lagged_predictions = predictions.shift(lag_days).dropna()
        lagged_returns = returns.iloc[lag_days:]  # Align with lagged predictions
        
        if len(lagged_predictions) < min_samples:
            return {
                "passed": True,
                "reason": f"Insufficient samples after lag ({len(lagged_predictions)} < {min_samples})",
                "test_performed": False
            }
        
        # Calculate performance with extra lag
        lagged_corr = np.corrcoef(lagged_returns, lagged_predictions)[0, 1]
        lagged_ir = np.mean(lagged_predictions * lagged_returns) / np.std(lagged_predictions * lagged_returns) if np.std(lagged_predictions * lagged_returns) > 0 else 0
        
        # Calculate performance degradation
        corr_degradation = abs(original_corr - lagged_corr)
        ir_degradation = abs(original_ir - lagged_ir)
        
        # Determine if tripwire is triggered
        corr_triggered = corr_degradation > performance_threshold
        ir_triggered = ir_degradation > performance_threshold
        overall_triggered = corr_triggered or ir_triggered
        
        result = {
            "passed": not overall_triggered,
            "original_correlation": original_corr,
            "original_information_ratio": original_ir,
            "lagged_correlation": lagged_corr,
            "lagged_information_ratio": lagged_ir,
            "correlation_degradation": corr_degradation,
            "ir_degradation": ir_degradation,
            "correlation_triggered": corr_triggered,
            "ir_triggered": ir_triggered,
            "overall_triggered": overall_triggered,
            "lag_days": lag_days,
            "performance_threshold": performance_threshold,
            "test_performed": True
        }
        
        if overall_triggered:
            result["reason"] = f"Extra lag test failed: corr_degradation={corr_degradation:.4f}, ir_degradation={ir_degradation:.4f} > {performance_threshold}"
            logger.warning(f"Extra lag tripwire triggered: {result['reason']}")
        else:
            result["reason"] = f"Extra lag test passed: corr_degradation={corr_degradation:.4f}, ir_degradation={ir_degradation:.4f} <= {performance_threshold}"
            logger.info(f"Extra lag tripwire passed: {result['reason']}")
        
        return result
        
    except Exception as e:
        logger.error(f"Extra lag tripwire failed with error: {e}")
        return {
            "passed": False,
            "reason": f"Extra lag tripwire error: {str(e)}",
            "test_performed": False,
            "error": str(e)
        }


def extra_lag_tripwire_batch(
    features_list: list,
    returns_list: list,
    predictions_list: list,
    lag_days: int = 1,
    performance_threshold: float = 0.1
) -> Dict[str, Any]:
    """
    Run extra lag tripwire on multiple datasets.
    
    Args:
        features_list: List of feature matrices
        returns_list: List of return series
        predictions_list: List of prediction series
        lag_days: Number of extra lag days
        performance_threshold: Maximum acceptable degradation
        
    Returns:
        Aggregated results
    """
    results = []
    
    for i, (features, returns, predictions) in enumerate(zip(features_list, returns_list, predictions_list)):
        result = extra_lag_tripwire(features, returns, predictions, lag_days, performance_threshold)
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
        "summary": f"{passed_count}/{total_count} datasets passed extra lag test"
    }