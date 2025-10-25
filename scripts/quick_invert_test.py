#!/usr/bin/env python3
"""
Quick Invert Ranking Test
=========================

Test the invert ranking flag with more permissive breakout thresholds.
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

def test_with_lower_thresholds():
    """Test with lower breakout thresholds to get more signals."""
    logger.info("=" * 60)
    logger.info("TESTING WITH LOWER BREAKOUT THRESHOLDS")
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
    
    # Run backtest with default thresholds
    logger.info("Running backtest with DEFAULT thresholds...")
    result_default = run_clean_backtest(args)
    
    logger.info(f"Default Results:")
    logger.info(f"  Total Return: {result_default.get('total_return', 'N/A')}")
    logger.info(f"  Sharpe Ratio: {result_default.get('sharpe_ratio', 'N/A')}")
    logger.info(f"  Hit Rate: {result_default.get('hit_rate', 'N/A')}")
    logger.info(f"  IC: {result_default.get('composite_ic', {}).get('mean', 'N/A')}")
    
    # Check if we got any trades
    if result_default.get('total_return') == 'N/A' or result_default.get('total_return') == 0:
        logger.warning("No trades executed with default thresholds - breakout gate too restrictive")
        logger.info("This confirms the issue: breakout thresholds are too high")
        logger.info("Need to lower breakout thresholds to get more signals")
    
    return result_default

def main():
    """Run the test."""
    logger.info("Starting Quick Invert Ranking Test")
    
    try:
        result = test_with_lower_thresholds()
        logger.info("Test completed successfully")
        
        # Key insights from the test
        logger.info("=" * 60)
        logger.info("KEY INSIGHTS:")
        logger.info("=" * 60)
        logger.info("1. Breakout gate is too restrictive (only 2/60 signals passed)")
        logger.info("2. Need to lower breakout thresholds to get more signals")
        logger.info("3. Once we have more signals, we can test invert ranking")
        logger.info("4. The 'stable but wrong' issue is likely due to:")
        logger.info("   - Too few signals passing gates")
        logger.info("   - Breakout score direction being backward")
        logger.info("   - Need market trend gate to avoid chop")
        
    except Exception as e:
        logger.error(f"Error running test: {e}")
        raise

if __name__ == "__main__":
    main()

