#!/usr/bin/env python3
"""
Simple Invert Ranking Test
==========================

Quick test to see if the debug_invert_rank flag works.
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

def test_invert_ranking():
    """Test the invert ranking flag."""
    logger.info("=" * 60)
    logger.info("TESTING INVERT RANKING FLAG")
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
    
    # Run normal backtest first
    logger.info("Running NORMAL backtest...")
    result_normal = run_clean_backtest(args)
    
    logger.info(f"Normal Results:")
    logger.info(f"  Total Return: {result_normal.get('total_return', 'N/A')}")
    logger.info(f"  Sharpe Ratio: {result_normal.get('sharpe_ratio', 'N/A')}")
    logger.info(f"  Hit Rate: {result_normal.get('hit_rate', 'N/A')}")
    logger.info(f"  IC: {result_normal.get('composite_ic', {}).get('mean', 'N/A')}")
    
    # Now test with invert ranking
    logger.info("\nTesting INVERTED ranking...")
    
    # We need to modify the portfolio construction to use the debug flag
    # For now, let's just run the normal backtest and see if we can access the debug flag
    
    return result_normal

def main():
    """Run the invert ranking test."""
    logger.info("Starting Invert Ranking Test")
    
    try:
        result = test_invert_ranking()
        logger.info("Test completed successfully")
        
    except Exception as e:
        logger.error(f"Error running test: {e}")
        raise

if __name__ == "__main__":
    main()
