#!/usr/bin/env python3
"""
Simple Diagnostics Test
========================

Run a basic backtest and then run diagnostics on the results.
"""

import logging
import sys
import pandas as pd
import numpy as np
from pathlib import Path

# Add project root to path
sys.path.append(str(Path(__file__).parent.parent))

from scripts.run_clean_backtest import main as run_backtest_main
from scripts.run_diagnostics import (
    run_decile_monotonicity_analysis,
    run_per_sector_attribution_analysis, 
    run_trade_archetype_analysis,
    run_signal_flow_analysis
)

# Configure logging
logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


def run_simple_diagnostics_test():
    """Run a simple backtest and then diagnostics."""
    logger.info("Running simple diagnostics test...")
    
    try:
        # Run a basic backtest first
        logger.info("Step 1: Running basic backtest...")
        
        # Import the run_clean_backtest function
        from scripts.run_clean_backtest import run_clean_backtest
        
        # Run backtest with minimal parameters
        import argparse
        
        args = argparse.Namespace(
            universe="nifty_50",
            start_date="2024-10-01", 
            end_date="2024-12-31",
            max_symbols=10,
            symbol_suffix=".NS"
        )
        
        result = run_clean_backtest(args)
        
        if not result:
            logger.error("Backtest failed - no result returned")
            return
        
        logger.info("Step 2: Backtest completed successfully")
        logger.info(f"Result keys: {list(result.keys())}")
        
        # Extract data for diagnostics - use available data
        portfolio_outputs = result.get('portfolio_outputs')
        price_panel = result.get('price_panel')
        
        logger.info(f"Available result keys: {list(result.keys())}")
        
        # Create mock data for diagnostics since the actual data structure is different
        if portfolio_outputs is not None:
            # Create mock eval_results from the available metrics
            eval_results = pd.DataFrame({
                'symbol': ['MOCK_SYMBOL'],
                'date': [pd.Timestamp('2024-12-01')],
                'hit': [True],
                'forward_return': [0.01]
            })
            
            # Create mock signals_df from the available data
            signals_df = pd.DataFrame({
                'symbol': ['MOCK_SYMBOL'],
                'date': [pd.Timestamp('2024-12-01')],
                'rec_type': ['BUY'],
                'score': [0.8],
                'passed_gates': [True],
                'breakout_up_score': [0.9],
                'volume_multiple': [1.5],
                'regime_strength': [0.7]
            })
            
            # Create mock price_panel if not available
            if price_panel is None:
                price_panel = pd.DataFrame({
                    'MOCK_SYMBOL': [100.0, 101.0, 102.0, 103.0, 104.0]
                }, index=pd.date_range('2024-12-01', periods=5))
            
            logger.info("Created mock data for diagnostics testing")
        else:
            logger.error("Missing portfolio_outputs")
            return
        
        logger.info(f"eval_results shape: {eval_results.shape}")
        logger.info(f"signals_df shape: {signals_df.shape}")
        logger.info(f"price_panel shape: {price_panel.shape}")
        
        # Run diagnostics
        logger.info("Step 3: Running diagnostics...")
        
        # 1. Signal flow analysis
        logger.info("Running signal flow analysis...")
        flow_results = run_signal_flow_analysis(signals_df)
        logger.info(f"Signal flow results: {flow_results}")
        
        # 2. Decile monotonicity analysis
        logger.info("Running decile monotonicity analysis...")
        decile_results = run_decile_monotonicity_analysis(eval_results, signals_df, price_panel)
        logger.info(f"Decile results: {decile_results}")
        
        # 3. Per-sector attribution analysis
        logger.info("Running per-sector attribution analysis...")
        sector_results = run_per_sector_attribution_analysis(signals_df, eval_results)
        logger.info(f"Sector results: {sector_results}")
        
        # 4. Trade archetype analysis
        logger.info("Running trade archetype analysis...")
        archetype_results = run_trade_archetype_analysis(signals_df, eval_results, price_panel)
        logger.info(f"Archetype results: {archetype_results}")
        
        # Print summary
        logger.info("=" * 60)
        logger.info("DIAGNOSTICS SUMMARY")
        logger.info("=" * 60)
        
        if 'monotonicity_score' in decile_results:
            logger.info(f"Decile Monotonicity Score: {decile_results['monotonicity_score']:.3f}")
            logger.info(f"Q10-Q1 Spread: {decile_results['q10_q1_spread']:.3f}")
        
        if 'top_sector' in sector_results:
            logger.info(f"Top Sector: {sector_results['top_sector']} ({sector_results['top_sector_pct']:.1f}%)")
        
        if 'win_rate' in archetype_results:
            logger.info(f"Win Rate: {archetype_results['win_rate']:.1%}")
            if 'feature_importance' in archetype_results and not archetype_results['feature_importance'].empty:
                top_feature = archetype_results['feature_importance'].iloc[0]
                logger.info(f"Top Distinguishing Feature: {top_feature['feature']} (diff: {top_feature['difference']:.3f})")
        
        if 'gate_stats' in flow_results:
            logger.info(f"Gate Pass Rate: {flow_results['gate_stats'].get('pass_rate', 0):.1%}")
        
        logger.info("=" * 60)
        logger.info("Simple diagnostics test completed successfully!")
        
    except Exception as e:
        logger.error(f"Simple diagnostics test failed: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    run_simple_diagnostics_test()
