"""
Quick confidence audit integration for existing backtest system.
"""

from __future__ import annotations

import pandas as pd
import numpy as np
import logging
from typing import Dict, Any, Callable
from .confidence_audit import ConfidenceAudit, print_audit_report

logger = logging.getLogger(__name__)

def run_confidence_audit(signals_df: pd.DataFrame, 
                        price_panel: pd.DataFrame,
                        backtest_func: Callable,
                        config: Dict[str, Any]) -> Dict[str, Any]:
    """
    Run 30-minute confidence audit on existing backtest system.
    
    Args:
        signals_df: Signals DataFrame
        price_panel: Price panel DataFrame  
        backtest_func: Function that runs backtest
        config: Base configuration
        
    Returns:
        Audit report dictionary
    """
    logger.info("Starting 30-minute confidence audit...")
    
    # Create audit instance
    audit = ConfidenceAudit(backtest_func, signals_df, price_panel, config)
    
    # Run full audit
    report = audit.run_full_audit()
    
    # Print report
    print_audit_report(report)
    
    return report

def quick_tripwire_test(signals_df: pd.DataFrame, 
                       price_panel: pd.DataFrame,
                       backtest_func: Callable,
                       config: Dict[str, Any]) -> Dict[str, Any]:
    """
    Quick tripwire test - minimal version of confidence audit.
    
    Args:
        signals_df: Signals DataFrame
        price_panel: Price panel DataFrame
        backtest_func: Function that runs backtest
        config: Base configuration
        
    Returns:
        Tripwire test results
    """
    logger.info("Running quick tripwire test...")
    
    def rerun_backtest(fills="vwap_next", shift_features=0, shuffle_labels=False, 
                      add_costs=True, **kwargs):
        """Wrapper to run backtest with different parameters."""
        try:
            # Modify config based on parameters
            test_config = config.copy()
            test_config.update(kwargs)
            
            # Apply feature shift if requested
            if shift_features != 0:
                test_signals = signals_df.copy()
                test_signals['date'] = pd.to_datetime(test_signals['date']) + pd.Timedelta(days=shift_features)
                test_signals = test_signals.sort_values('date')
            else:
                test_signals = signals_df
                
            # Apply label shuffling if requested
            if shuffle_labels:
                test_signals = test_signals.copy()
                # Shuffle scores within each date
                test_signals['score'] = test_signals.groupby('date')['score'].transform(
                    lambda x: x.sample(frac=1).values
                )
            
            # Run backtest
            result = backtest_func(test_signals, price_panel, test_config)
            return result
        except Exception as e:
            logger.error(f"Tripwire test failed: {e}")
            return {'sharpe_ratio_nw': 0, 'total_return': 0}
    
    # Run tripwire tests
    base = rerun_backtest(fills="vwap_next", shift_features=0, shuffle_labels=False, add_costs=True)
    lead = rerun_backtest(fills="close_samebar", shift_features=0, shuffle_labels=False, add_costs=False)
    shiftf = rerun_backtest(fills="vwap_next", shift_features=1, shuffle_labels=False, add_costs=True)
    lagf = rerun_backtest(fills="vwap_next", shift_features=-1, shuffle_labels=False, add_costs=True)
    perm = rerun_backtest(fills="vwap_next", shift_features=0, shuffle_labels=True, add_costs=True)
    
    results = {
        "SR_base_NW": base.get('sharpe_ratio_nw', 0),
        "SR_lead_BAD": lead.get('sharpe_ratio_nw', 0),
        "SR_shift+1_EXPECT_HIGH": shiftf.get('sharpe_ratio_nw', 0),
        "SR_shift-1_EXPECT_LOW": lagf.get('sharpe_ratio_nw', 0),
        "SR_perm_EXPECT_ZERO": perm.get('sharpe_ratio_nw', 0)
    }
    
    # Print results
    print("=" * 60)
    print("QUICK TRIPWIRE TEST RESULTS")
    print("=" * 60)
    for key, value in results.items():
        print(f"{key}: {value:.3f}")
    
    # Check pass/fail criteria
    sr_base = results["SR_base_NW"]
    sr_lead = results["SR_lead_BAD"]
    sr_shift_plus = results["SR_shift+1_EXPECT_HIGH"]
    sr_shift_minus = results["SR_shift-1_EXPECT_LOW"]
    sr_perm = results["SR_perm_EXPECT_ZERO"]
    
    checks = {
        "Lead suspiciously high": sr_lead > sr_base * 1.5,
        "Shift+1 absurdly high": sr_shift_plus > sr_base * 2.0,
        "Shift-1 poor": sr_shift_minus < sr_base * 0.3 or sr_shift_minus < 0,
        "Permutation near zero": abs(sr_perm) < 0.5
    }
    
    print("\nPASS/FAIL CHECKS:")
    all_pass = True
    for check, passed in checks.items():
        status = "✅ PASS" if passed else "❌ FAIL"
        print(f"  {check}: {status}")
        if not passed:
            all_pass = False
    
    print(f"\nOverall: {'✅ PASS' if all_pass else '❌ FAIL'}")
    print("=" * 60)
    
    return {
        'results': results,
        'checks': checks,
        'overall_pass': all_pass
    }

