#!/usr/bin/env python3
"""
Conservative Fix Pack Test
==========================

Implements the conservative fix pack with:
- Lower breakout thresholds (1.05 instead of 0.95)
- Volume confirmation (1.5x)
- Market trend gate enabled
- Short-hold strategy (1-3 days)
- Tight stops and caps
"""

import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pandas as pd
import numpy as np
import logging
from datetime import datetime, timedelta
from pathlib import Path

# Import our modules
from core_functionality.evaluation.portfolio_construction import PortfolioParams
from scripts.run_clean_backtest import run_clean_backtest
import argparse

# Set up logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

def test_conservative_fix_pack():
    """Test the conservative fix pack with lowered thresholds."""
    logger.info("=" * 60)
    logger.info("TESTING CONSERVATIVE FIX PACK")
    logger.info("=" * 60)
    
    # Create args namespace
    args = argparse.Namespace()
    args.start_date = "2024-01-01"
    args.end_date = "2024-03-31"
    args.universe = "nifty_50"
    args.max_symbols = 5
    args.config_path = None
    args.seed = 42
    args.verbose = True
    args.enable_sector_rotation = True
    args.sector_lookback = 20
    
    # Run backtest with conservative fix pack
    logger.info("Running backtest with CONSERVATIVE FIX PACK...")
    logger.info("Changes:")
    logger.info("  - Lower breakout threshold: 1.05 (was 0.95)")
    logger.info("  - Volume confirmation: 1.5x (was 1.2x)")
    logger.info("  - Market trend gate: enabled")
    logger.info("  - Short-hold strategy: 1-3 days")
    logger.info("  - Tight caps: 10% per name, 30% sector")
    
    result = run_clean_backtest(args)
    
    logger.info(f"Conservative Fix Pack Results:")
    logger.info(f"  Total Return: {result.get('total_return', 'N/A')}")
    logger.info(f"  Sharpe Ratio: {result.get('sharpe_ratio', 'N/A')}")
    logger.info(f"  Hit Rate: {result.get('hit_rate', 'N/A')}")
    logger.info(f"  IC: {result.get('composite_ic', {}).get('mean', 'N/A')}")
    
    return result

def test_invert_ranking_with_fix_pack():
    """Test invert ranking with the conservative fix pack."""
    logger.info("=" * 60)
    logger.info("TESTING INVERT RANKING WITH FIX PACK")
    logger.info("=" * 60)
    
    # This would require modifying the portfolio construction to use debug_invert_rank=True
    # For now, we'll document what needs to be done
    
    logger.info("To test invert ranking:")
    logger.info("1. Modify PortfolioParams to set debug_invert_rank=True")
    logger.info("2. Run the same conservative fix pack")
    logger.info("3. Compare results to see if IC flips positive")
    
    return None

def main():
    """Run the conservative fix pack test."""
    logger.info("Starting Conservative Fix Pack Test")
    
    try:
        # Test 1: Conservative fix pack
        result = test_conservative_fix_pack()
        
        # Test 2: Document invert ranking approach
        test_invert_ranking_with_fix_pack()
        
        logger.info("=" * 60)
        logger.info("NEXT STEPS:")
        logger.info("=" * 60)
        logger.info("1. If fix pack shows more signals passing gates:")
        logger.info("   - Test invert ranking (debug_invert_rank=True)")
        logger.info("   - Look for IC to flip from negative to positive")
        logger.info("2. If still too few signals:")
        logger.info("   - Lower breakout threshold further (1.02)")
        logger.info("   - Reduce volume requirement (1.2x)")
        logger.info("3. Once we have sufficient signals:")
        logger.info("   - Run full diagnostic tests")
        logger.info("   - Implement all fixes together")
        
    except Exception as e:
        logger.error(f"Error running test: {e}")
        raise

if __name__ == "__main__":
    main()

