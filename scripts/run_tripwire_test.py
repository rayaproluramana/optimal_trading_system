#!/usr/bin/env python3
"""
Quick tripwire test for backtest validation.
Run this after any backtest to catch common issues.
"""

import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pandas as pd
import numpy as np
import logging
from core_functionality.evaluation.quick_audit import quick_tripwire_test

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
            daily_return = base_return + np.random.normal(0, 0.02, n_days)
        elif signal_quality < 40:
            daily_return = base_return + np.random.normal(-0.001, 0.02, n_days)
        else:
            daily_return = base_return + np.random.normal(0, 0.01, n_days)
        
        # Calculate metrics
        total_return = (1 + daily_return).prod() - 1
        sharpe_ratio = np.mean(daily_return) / np.std(daily_return) * np.sqrt(252)
        
        return {
            'sharpe_ratio_nw': sharpe_ratio,
            'total_return': total_return,
            'max_drawdown': -0.1,  # Mock 10% max drawdown
            'obs_days': n_days,
            'attribution': {
                'R0_Selection': 0.1,
                'R2_Risk_Shaping': 0.05,
                'R4_Vol_Targeting': -0.02,
                'R5_Costs': -0.01
            }
        }
    
    return mock_backtest

def main():
    """Run quick tripwire test."""
    logger.info("Running quick tripwire test...")
    
    # Create mock data
    dates = pd.date_range('2025-07-01', '2025-09-30', freq='D')
    symbols = ['ADANIGREEN.NS']
    
    # Mock signals
    signals_df = pd.DataFrame({
        'symbol': np.random.choice(symbols, 100),
        'date': np.random.choice(dates, 100),
        'score': np.random.uniform(30, 70, 100),
        'rec': 'BUY',
        'pass_quality_gates': True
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
    
    # Run tripwire test
    try:
        results = quick_tripwire_test(signals_df, price_panel, backtest_func, config)
        
        if results['overall_pass']:
            logger.info("✅ Tripwire test PASSED - strategy appears robust")
        else:
            logger.warning("❌ Tripwire test FAILED - potential issues detected")
            
    except Exception as e:
        logger.error(f"Tripwire test failed with error: {e}")
        return 1
    
    return 0

if __name__ == "__main__":
    sys.exit(main())

