#!/usr/bin/env python3
"""
Diagnostic Fixes Test Script
============================

Tests the diagnostic fixes to address the "stable but wrong" issue:
1. Invert ranking test
2. Market trend gate
3. Tighter breakout thresholds
4. Short-hold breakout strategy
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

def run_backtest_wrapper(start_date, end_date, universe, max_symbols, portfolio_params=None, config_override=None):
    """Wrapper function to run backtest with custom parameters."""
    
    # Create args namespace
    args = argparse.Namespace()
    args.start_date = start_date
    args.end_date = end_date
    args.universe = universe
    args.max_symbols = max_symbols
    args.config_path = None
    args.seed = 42
    args.verbose = True
    
    # Set default values for other args
    args.enable_sector_rotation = True
    args.sector_lookback = 20
    
    # Run the backtest
    result = run_clean_backtest(args)
    
    return result

def test_invert_ranking():
    """Test 1: Invert ranking to see if breakout score is directionally backward."""
    logger.info("=" * 60)
    logger.info("TEST 1: INVERT RANKING (Debug Flag)")
    logger.info("=" * 60)
    
    # Create portfolio params with invert ranking enabled
    params = PortfolioParams(
        debug_invert_rank=True,
        top_k=5,
        breadth_floor=3,
        min_hold_days=1,
        vol_target_annual=0.10,
        vol_lookback_days=20
    )
    
    # Run backtest with inverted ranking
    result = run_backtest_wrapper(
        start_date="2024-01-01",
        end_date="2024-03-31",
        universe="nifty_50",
        max_symbols=5,
        portfolio_params=params
    )
    
    logger.info(f"Inverted Ranking Results:")
    logger.info(f"  Total Return: {result.get('total_return', 'N/A'):.1%}")
    logger.info(f"  Sharpe Ratio: {result.get('sharpe_ratio', 'N/A')}")
    logger.info(f"  Hit Rate: {result.get('hit_rate', 'N/A'):.1%}")
    logger.info(f"  IC: {result.get('composite_ic', {}).get('mean', 'N/A')}")
    
    return result

def test_market_trend_gate():
    """Test 2: Market trend gate to avoid chop."""
    logger.info("=" * 60)
    logger.info("TEST 2: MARKET TREND GATE")
    logger.info("=" * 60)
    
    # Create config with market trend gate enabled
    config = {
        "gates": {
            "market_trend": {
                "enabled": True,
                "use_index_trend": True,
                "breadth_threshold": 0.6
            },
            "breakout": {
                "min_score": 0.55,
                "volume_threshold": 1.0
            },
            "regime": {
                "enabled": True,
                "min_strength_threshold": 0.3
            },
            "liquidity": {
                "enabled": True,
                "min_volume": 100000,
                "min_price": 10.0,
                "max_atr_pct": 0.15
            }
        }
    }
    
    params = PortfolioParams(
        top_k=5,
        breadth_floor=3,
        min_hold_days=1,
        vol_target_annual=0.10
    )
    
    # Run backtest with market trend gate
    result = run_backtest_wrapper(
        start_date="2024-01-01",
        end_date="2024-03-31",
        universe="nifty_50",
        max_symbols=5,
        portfolio_params=params,
        config_override=config
    )
    
    logger.info(f"Market Trend Gate Results:")
    logger.info(f"  Total Return: {result.get('total_return', 'N/A'):.1%}")
    logger.info(f"  Sharpe Ratio: {result.get('sharpe_ratio', 'N/A')}")
    logger.info(f"  Hit Rate: {result.get('hit_rate', 'N/A'):.1%}")
    logger.info(f"  IC: {result.get('composite_ic', {}).get('mean', 'N/A')}")
    
    return result

def test_tighter_breakouts():
    """Test 3: Tighter breakout thresholds and volume confirmation."""
    logger.info("=" * 60)
    logger.info("TEST 3: TIGHTER BREAKOUTS")
    logger.info("=" * 60)
    
    # Create config with tighter breakout thresholds
    config = {
        "gates": {
            "breakout": {
                "min_score": 1.10,  # Raised from 0.55 to 1.10
                "volume_threshold": 1.5  # Raised from 1.0 to 1.5
            },
            "regime": {
                "enabled": True,
                "min_strength_threshold": 0.3
            },
            "liquidity": {
                "enabled": True,
                "min_volume": 100000,
                "min_price": 10.0,
                "max_atr_pct": 0.15
            }
        }
    }
    
    params = PortfolioParams(
        top_k=5,
        breadth_floor=3,
        min_hold_days=1,
        vol_target_annual=0.10
    )
    
    # Run backtest with tighter breakouts
    result = run_backtest_wrapper(
        start_date="2024-01-01",
        end_date="2024-03-31",
        universe="nifty_50",
        max_symbols=5,
        portfolio_params=params,
        config_override=config
    )
    
    logger.info(f"Tighter Breakouts Results:")
    logger.info(f"  Total Return: {result.get('total_return', 'N/A'):.1%}")
    logger.info(f"  Sharpe Ratio: {result.get('sharpe_ratio', 'N/A')}")
    logger.info(f"  Hit Rate: {result.get('hit_rate', 'N/A'):.1%}")
    logger.info(f"  IC: {result.get('composite_ic', {}).get('mean', 'N/A')}")
    
    return result

def test_short_hold_strategy():
    """Test 4: Short-hold breakout strategy with tight stops."""
    logger.info("=" * 60)
    logger.info("TEST 4: SHORT-HOLD BREAKOUT STRATEGY")
    logger.info("=" * 60)
    
    params = PortfolioParams(
        top_k=5,
        breadth_floor=3,
        min_hold_days=1,  # Short hold
        vol_target_annual=0.10,
        # Add tight stops (if available in params)
        per_name_cap=0.10,
        sector_cap_pct=0.30
    )
    
    # Run backtest with short-hold strategy
    result = run_backtest_wrapper(
        start_date="2024-01-01",
        end_date="2024-03-31",
        universe="nifty_50",
        max_symbols=5,
        portfolio_params=params
    )
    
    logger.info(f"Short-Hold Strategy Results:")
    logger.info(f"  Total Return: {result.get('total_return', 'N/A'):.1%}")
    logger.info(f"  Sharpe Ratio: {result.get('sharpe_ratio', 'N/A')}")
    logger.info(f"  Hit Rate: {result.get('hit_rate', 'N/A'):.1%}")
    logger.info(f"  IC: {result.get('composite_ic', {}).get('mean', 'N/A')}")
    
    return result

def test_conservative_fix_pack():
    """Test 5: Conservative fix pack combining multiple improvements."""
    logger.info("=" * 60)
    logger.info("TEST 5: CONSERVATIVE FIX PACK")
    logger.info("=" * 60)
    
    # Create config with conservative fix pack
    config = {
        "gates": {
            "breakout": {
                "min_score": 1.10,  # Raised threshold
                "volume_threshold": 1.5  # Volume confirmation
            },
            "market_trend": {
                "enabled": True,
                "use_index_trend": True,
                "breadth_threshold": 0.6
            },
            "regime": {
                "enabled": True,
                "min_strength_threshold": 0.3
            },
            "liquidity": {
                "enabled": True,
                "min_volume": 100000,
                "min_price": 10.0,
                "max_atr_pct": 0.15
            }
        }
    }
    
    params = PortfolioParams(
        top_k=5,
        breadth_floor=1,  # Lower breadth floor
        min_hold_days=1,  # Short hold
        vol_target_annual=0.10,
        per_name_cap=0.10,
        sector_cap_pct=0.30
    )
    
    # Run backtest with conservative fix pack
    result = run_backtest_wrapper(
        start_date="2024-01-01",
        end_date="2024-03-31",
        universe="nifty_50",
        max_symbols=5,
        portfolio_params=params,
        config_override=config
    )
    
    logger.info(f"Conservative Fix Pack Results:")
    logger.info(f"  Total Return: {result.get('total_return', 'N/A'):.1%}")
    logger.info(f"  Sharpe Ratio: {result.get('sharpe_ratio', 'N/A')}")
    logger.info(f"  Hit Rate: {result.get('hit_rate', 'N/A'):.1%}")
    logger.info(f"  IC: {result.get('composite_ic', {}).get('mean', 'N/A')}")
    
    return result

def main():
    """Run all diagnostic tests."""
    logger.info("Starting Diagnostic Fixes Tests")
    logger.info("Testing period: 2024 Q1 (Jan-Mar)")
    
    results = {}
    
    try:
        # Test 1: Invert ranking
        results['invert_ranking'] = test_invert_ranking()
        
        # Test 2: Market trend gate
        results['market_trend_gate'] = test_market_trend_gate()
        
        # Test 3: Tighter breakouts
        results['tighter_breakouts'] = test_tighter_breakouts()
        
        # Test 4: Short-hold strategy
        results['short_hold_strategy'] = test_short_hold_strategy()
        
        # Test 5: Conservative fix pack
        results['conservative_fix_pack'] = test_conservative_fix_pack()
        
        # Summary
        logger.info("=" * 60)
        logger.info("DIAGNOSTIC TESTS SUMMARY")
        logger.info("=" * 60)
        
        for test_name, result in results.items():
            logger.info(f"{test_name}:")
            logger.info(f"  Return: {result.get('total_return', 'N/A'):.1%}")
            logger.info(f"  Sharpe: {result.get('sharpe_ratio', 'N/A')}")
            logger.info(f"  Hit Rate: {result.get('hit_rate', 'N/A'):.1%}")
            logger.info(f"  IC: {result.get('composite_ic', {}).get('mean', 'N/A')}")
            logger.info("")
        
        # Find best performing test
        best_test = max(results.items(), key=lambda x: x[1].get('sharpe_ratio', -999))
        logger.info(f"Best performing test: {best_test[0]} (Sharpe: {best_test[1].get('sharpe_ratio', 'N/A')})")
        
    except Exception as e:
        logger.error(f"Error running diagnostic tests: {e}")
        raise

if __name__ == "__main__":
    main()
