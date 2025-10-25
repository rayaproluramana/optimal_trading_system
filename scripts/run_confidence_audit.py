#!/usr/bin/env python3
"""
30-Minute Backtest Confidence Audit Runner
==========================================

Runs the exact tripwire test and full confidence audit as specified.
"""

import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pandas as pd
import numpy as np
import logging
from core_functionality.evaluation.confidence_audit import (
    BacktestConfidenceAudit, print_audit_report, run_tripwire_test, rerun
)

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def create_mock_backtest_func():
    """Create a mock backtest function for testing."""
    def mock_backtest(signals_df, price_panel, config):
        """Mock backtest that returns realistic results."""
        # Simulate some basic portfolio construction
        n_days = len(price_panel)
        n_signals = len(signals_df)
        
        # Generate mock returns based on signal quality
        base_return = 0.001  # 0.1% daily base return
        signal_quality = signals_df['score'].mean() if 'score' in signals_df else 50
        
        # Adjust returns based on signal quality
        if signal_quality > 60:
            daily_return = base_return * 1.5
        elif signal_quality > 40:
            daily_return = base_return
        else:
            daily_return = base_return * 0.5
        
        # Apply parameter variations
        fills = config.get('fills', 'vwap_next')
        shift_features = config.get('shift_features', 0)
        shuffle_labels = config.get('shuffle_labels', False)
        add_costs = config.get('add_costs', True)
        
        # Adjust returns based on parameters
        if fills == 'close_samebar':  # Look-ahead bias
            daily_return *= 2.0
        elif shift_features > 0:  # Future knowledge
            daily_return *= 1.8
        elif shift_features < 0:  # Past knowledge
            daily_return *= 0.3
        elif shuffle_labels:  # Random labels
            daily_return = np.random.normal(0, 0.01)
        
        # Apply costs
        if add_costs:
            daily_return -= 0.0005  # 5 bps costs
        
        # Calculate metrics
        total_return = daily_return * n_days
        volatility = 0.02  # 2% daily vol
        sharpe_ratio = daily_return / volatility
        sharpe_ratio_nw = sharpe_ratio * 0.9  # Newey-West adjustment
        
        # Calculate PSR and DSR
        psr = 0.95 if sharpe_ratio_nw > 1.0 else 0.75
        dsr = psr * np.sqrt(n_days / 10)  # Assume 10 parameters
        
        return {
            'sharpe_ratio_nw': sharpe_ratio_nw,
            'total_return': total_return,
            'max_drawdown': -0.1,  # Mock 10% max drawdown
            'obs_days': n_days,
            'psr': psr,
            'dsr': dsr,
            'win_loss_ratio': 1.5,
            'hit_rate': 0.6,
            'attribution': {
                'R0_Selection': 0.1,
                'R2_Risk_Shaping': 0.05,
                'R4_Vol_Targeting': -0.02,
                'Costs': -0.03,
                'Total': 0.1
            }
        }
    
    return mock_backtest

def main():
    """Run 30-minute confidence audit."""
    logger.info("🔍 Starting 30-minute backtest confidence audit...")
    
    # Create mock data
    dates = pd.date_range('2025-07-01', '2025-09-30', freq='D')
    symbols = ['ADANIGREEN.NS']
    
    # Mock signals
    signals_df = pd.DataFrame({
        'symbol': np.random.choice(symbols, 100),
        'date': np.random.choice(dates, 100),
        'score': np.random.uniform(30, 70, 100),
        'rec': 'BUY',
        'passed_gates': np.random.choice([True, False], 100, p=[0.3, 0.7])
    })
    
    # Mock price panel
    price_panel = pd.DataFrame(
        index=dates,
        columns=symbols,
        data=np.random.randn(len(dates), len(symbols)) * 0.02 + 1.001
    )
    
    # Mock config
    config = {
        'cost_bps': 5.0,
        'vol_target_annual': 0.12,
        'top_k': 10
    }
    
    # Create mock backtest function
    backtest_func = create_mock_backtest_func()
    
    # Run tripwire test first
    logger.info("\n🚨 RUNNING TRIPWIRE TEST")
    logger.info("-" * 40)
    
    try:
        tripwire_results = run_tripwire_test(backtest_func, signals_df, price_panel, config)
        
        # Analyze tripwire results
        logger.info("\nTripwire Analysis:")
        
        sr_base = tripwire_results['SR_base_NW']
        sr_lead = tripwire_results['SR_lead_BAD']
        sr_shift_plus = tripwire_results['SR_shift+1_EXPECT_HIGH']
        sr_shift_minus = tripwire_results['SR_shift-1_EXPECT_LOW']
        sr_perm = tripwire_results['SR_perm_EXPECT_ZERO']
        
        # Check for look-ahead bias
        if sr_lead > sr_base * 1.5:
            logger.warning("⚠️  Look-ahead bias detected: same-bar execution too good")
        else:
            logger.info("✅ No look-ahead bias detected")
        
        # Check feature shifts
        if sr_shift_plus > sr_base * 1.5 and sr_shift_minus < sr_base * 0.5:
            logger.info("✅ Feature shifts show expected behavior")
        else:
            logger.warning("⚠️  Feature shifts suggest leakage")
        
        # Check label permutation
        if abs(sr_perm) < 0.5:
            logger.info("✅ Label permutation gives random results")
        else:
            logger.warning("⚠️  Label permutation still shows signal")
        
    except Exception as e:
        logger.error(f"Tripwire test failed: {e}")
    
    # Run full confidence audit
    logger.info("\n🔍 RUNNING FULL CONFIDENCE AUDIT")
    logger.info("-" * 40)
    
    try:
        audit = BacktestConfidenceAudit(backtest_func, signals_df, price_panel, config)
        audit_results = audit.run_full_audit()
        
        # Print comprehensive report
        print_audit_report(audit_results)
        
        # Return appropriate exit code
        summary = audit_results.get('summary', {})
        if summary.get('overall_pass', False):
            logger.info("🎉 Confidence audit PASSED - strategy appears robust!")
            return 0
        else:
            logger.warning("⚠️  Confidence audit FAILED - issues detected")
            return 1
            
    except Exception as e:
        logger.error(f"Confidence audit failed: {e}")
        return 1

if __name__ == "__main__":
    sys.exit(main())

