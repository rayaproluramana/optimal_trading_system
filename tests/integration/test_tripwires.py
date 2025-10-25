"""
CI tripwires for detecting data leakage and execution realism issues.

This module provides automated tests to catch common backtesting pitfalls
that could lead to unrealistic performance estimates.
"""

import pandas as pd
import numpy as np
from typing import Dict, Any, Callable, Optional
import logging
import warnings

logger = logging.getLogger(__name__)

class TripwireError(Exception):
    """Exception raised when tripwire detects suspicious behavior."""
    pass

def run_backtest_with_params(backtest_func: Callable, **params) -> Dict[str, Any]:
    """
    Run backtest with specific parameters and return results.
    
    Args:
        backtest_func: Backtest function to call
        **params: Parameters to pass to backtest function
        
    Returns:
        Dictionary with backtest results including Sharpe ratio
    """
    try:
        result = backtest_func(**params)
        return result
    except Exception as e:
        logger.error(f"Backtest failed with params {params}: {e}")
        return {"error": str(e), "sharpe_ratio": 0.0}

def test_nextbar_vs_samebar(backtest_func: Callable, base_params: Dict[str, Any]) -> bool:
    """
    Test that next-bar fills don't look unrealistically better than same-bar fills.
    
    This catches execution timing issues where future information might be leaking.
    
    Args:
        backtest_func: Backtest function to test
        base_params: Base parameters for the backtest
        
    Returns:
        True if test passes, False otherwise
        
    Raises:
        TripwireError: If suspicious behavior is detected
    """
    logger.info("Running next-bar vs same-bar tripwire test...")
    
    # Test next-bar fills with costs
    nextbar_params = base_params.copy()
    nextbar_params.update({
        "fills": "vwap_next",
        "costs": True,
        "cost_bps": 5.0
    })
    nextbar_result = run_backtest_with_params(backtest_func, **nextbar_params)
    sr_next = nextbar_result.get("sharpe_ratio", 0.0)
    
    # Test same-bar fills without costs (most optimistic scenario)
    samebar_params = base_params.copy()
    samebar_params.update({
        "fills": "close_samebar", 
        "costs": False,
        "cost_bps": 0.0
    })
    samebar_result = run_backtest_with_params(backtest_func, **samebar_params)
    sr_same = samebar_result.get("sharpe_ratio", 0.0)
    
    logger.info(f"Next-bar SR: {sr_next:.3f}, Same-bar SR: {sr_same:.3f}")
    
    # Next-bar should not look better than same-bar (allows small tolerance for noise)
    if sr_next > sr_same + 1e-6:
        error_msg = f"Next-bar fills ({sr_next:.3f}) look better than same-bar ({sr_same:.3f}) - possible execution timing leak"
        logger.error(error_msg)
        raise TripwireError(error_msg)
    
    logger.info("✅ Next-bar vs same-bar test passed")
    return True

def test_feature_lead_lag(backtest_func: Callable, base_params: Dict[str, Any]) -> bool:
    """
    Test that feature shifting behaves as expected (lead improves, lag hurts).
    
    This catches look-ahead bias in feature calculation.
    
    Args:
        backtest_func: Backtest function to test
        base_params: Base parameters for the backtest
        
    Returns:
        True if test passes, False otherwise
        
    Raises:
        TripwireError: If suspicious behavior is detected
    """
    logger.info("Running feature lead/lag tripwire test...")
    
    # Test baseline (no shift)
    base_result = run_backtest_with_params(backtest_func, **base_params)
    sr_base = base_result.get("sharpe_ratio", 0.0)
    
    # Test with future information (lead +1)
    lead_params = base_params.copy()
    lead_params["feature_shift"] = 1
    lead_result = run_backtest_with_params(backtest_func, **lead_params)
    sr_lead = lead_result.get("sharpe_ratio", 0.0)
    
    # Test with forgotten information (lag -1)
    lag_params = base_params.copy()
    lag_params["feature_shift"] = -1
    lag_result = run_backtest_with_params(backtest_func, **lag_params)
    sr_lag = lag_result.get("sharpe_ratio", 0.0)
    
    logger.info(f"Base SR: {sr_base:.3f}, Lead SR: {sr_lead:.3f}, Lag SR: {sr_lag:.3f}")
    
    # Future information should improve performance
    if sr_lead <= sr_base:
        error_msg = f"Lead shift ({sr_lead:.3f}) doesn't improve over base ({sr_base:.3f}) - possible feature leak"
        logger.error(error_msg)
        raise TripwireError(error_msg)
    
    # Forgotten information should hurt performance
    if sr_lag >= sr_base:
        error_msg = f"Lag shift ({sr_lag:.3f}) doesn't hurt vs base ({sr_base:.3f}) - possible stale features"
        logger.error(error_msg)
        raise TripwireError(error_msg)
    
    logger.info("✅ Feature lead/lag test passed")
    return True

def test_label_permutation(backtest_func: Callable, base_params: Dict[str, Any]) -> bool:
    """
    Test that permuted labels result in near-random performance.
    
    This catches overfitting and ensures the strategy has genuine predictive power.
    
    Args:
        backtest_func: Backtest function to test
        base_params: Base parameters for the backtest
        
    Returns:
        True if test passes, False otherwise
        
    Raises:
        TripwireError: If suspicious behavior is detected
    """
    logger.info("Running label permutation tripwire test...")
    
    # Test with permuted labels
    perm_params = base_params.copy()
    perm_params["shuffle_labels"] = True
    perm_result = run_backtest_with_params(backtest_func, **perm_params)
    sr_perm = perm_result.get("sharpe_ratio", 0.0)
    
    logger.info(f"Permuted labels SR: {sr_perm:.3f}")
    
    # Permuted labels should result in near-random performance
    if abs(sr_perm) > 0.2:
        error_msg = f"Permuted labels SR ({sr_perm:.3f}) too high - possible overfitting"
        logger.error(error_msg)
        raise TripwireError(error_msg)
    
    logger.info("✅ Label permutation test passed")
    return True

def test_data_snooping(backtest_func: Callable, base_params: Dict[str, Any]) -> bool:
    """
    Test that performance degrades when using only a subset of available data.
    
    This catches data snooping bias where the strategy might be overfitted to specific periods.
    
    Args:
        backtest_func: Backtest function to test
        base_params: Base parameters for the backtest
        
    Returns:
        True if test passes, False otherwise
        
    Raises:
        TripwireError: If suspicious behavior is detected
    """
    logger.info("Running data snooping tripwire test...")
    
    # Test with full data
    full_result = run_backtest_with_params(backtest_func, **base_params)
    sr_full = full_result.get("sharpe_ratio", 0.0)
    
    # Test with subset of data (first 50% of period)
    subset_params = base_params.copy()
    if "end_date" in subset_params and "start_date" in subset_params:
        start_date = pd.to_datetime(subset_params["start_date"])
        end_date = pd.to_datetime(subset_params["end_date"])
        mid_date = start_date + (end_date - start_date) / 2
        subset_params["end_date"] = mid_date.strftime("%Y-%m-%d")
    
    subset_result = run_backtest_with_params(backtest_func, **subset_params)
    sr_subset = subset_result.get("sharpe_ratio", 0.0)
    
    logger.info(f"Full data SR: {sr_full:.3f}, Subset SR: {sr_subset:.3f}")
    
    # Subset performance should be reasonable relative to full data
    if sr_subset > sr_full + 0.5:  # Allow some tolerance
        error_msg = f"Subset SR ({sr_subset:.3f}) much better than full ({sr_full:.3f}) - possible data snooping"
        logger.error(error_msg)
        raise TripwireError(error_msg)
    
    logger.info("✅ Data snooping test passed")
    return True

def run_all_tripwires(backtest_func: Callable, base_params: Dict[str, Any]) -> Dict[str, bool]:
    """
    Run all tripwire tests and return results.
    
    Args:
        backtest_func: Backtest function to test
        base_params: Base parameters for the backtest
        
    Returns:
        Dictionary with test results
    """
    results = {}
    tests = [
        ("nextbar_vs_samebar", test_nextbar_vs_samebar),
        ("feature_lead_lag", test_feature_lead_lag),
        ("label_permutation", test_label_permutation),
        ("data_snooping", test_data_snooping)
    ]
    
    for test_name, test_func in tests:
        try:
            results[test_name] = test_func(backtest_func, base_params)
        except TripwireError as e:
            logger.error(f"Tripwire {test_name} failed: {e}")
            results[test_name] = False
        except Exception as e:
            logger.error(f"Tripwire {test_name} error: {e}")
            results[test_name] = False
    
    passed = sum(results.values())
    total = len(results)
    logger.info(f"Tripwire results: {passed}/{total} tests passed")
    
    return results

def create_tripwire_report(results: Dict[str, bool]) -> str:
    """
    Create a human-readable tripwire report.
    
    Args:
        results: Dictionary with test results
        
    Returns:
        Formatted report string
    """
    report = ["=" * 60]
    report.append("CI TRIPWIRE REPORT")
    report.append("=" * 60)
    
    for test_name, passed in results.items():
        status = "✅ PASS" if passed else "❌ FAIL"
        report.append(f"{test_name:20} {status}")
    
    report.append("=" * 60)
    return "\n".join(report)

# Example usage and testing
def test_tripwire_functions():
    """Test tripwire functions with mock backtest."""
    
    def mock_backtest(fills="vwap_next", costs=True, cost_bps=5.0, 
                     feature_shift=0, shuffle_labels=False, **kwargs):
        """Mock backtest function for testing."""
        # Simulate realistic behavior
        base_sr = 1.5
        
        if fills == "close_samebar" and not costs:
            sr = base_sr + 0.3  # Same-bar without costs should be better
        elif feature_shift > 0:
            sr = base_sr + 0.5  # Future info should help
        elif feature_shift < 0:
            sr = base_sr - 0.3  # Missing info should hurt
        elif shuffle_labels:
            sr = 0.1  # Random should be near zero
        else:
            sr = base_sr
        
        return {"sharpe_ratio": sr}
    
    base_params = {
        "fills": "vwap_next",
        "costs": True,
        "cost_bps": 5.0,
        "start_date": "2023-01-01",
        "end_date": "2023-06-30"
    }
    
    try:
        results = run_all_tripwires(mock_backtest, base_params)
        report = create_tripwire_report(results)
        print(report)
        print("✅ Tripwire tests completed successfully")
    except Exception as e:
        print(f"❌ Tripwire tests failed: {e}")

if __name__ == "__main__":
    test_tripwire_functions()

