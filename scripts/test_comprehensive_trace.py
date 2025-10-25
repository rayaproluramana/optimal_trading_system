#!/usr/bin/env python3
"""
Test Comprehensive Trace Diagnostics
====================================

Test the comprehensive trace diagnostics with a simple backtest run.
"""

import logging
import sys
from pathlib import Path

# Add project root to path
sys.path.append(str(Path(__file__).parent.parent))

from scripts.run_clean_backtest import run_clean_backtest
import argparse

# Configure logging
logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


def test_comprehensive_trace_diagnostics():
    """Test comprehensive trace diagnostics with a simple backtest."""
    logger.info("Testing comprehensive trace diagnostics...")
    
    # Create test arguments
    args = argparse.Namespace(
        universe="nifty_50",
        start_date="2024-10-01",
        end_date="2024-12-31",
        max_symbols=5,
        symbol_suffix=".NS",
        # Conservative fix pack parameters
        regime_lookback=50,
        regime_threshold=0.6,
        vol_hi=1.5,  # Conservative volume threshold
        vcp_min_contraction=0.3,
        vcp_max_contraction=0.7,
        primary_timeframe="daily",
        tail_trim=True,
        min_adx_trend=25.0,
        max_adx_ranging=15.0,
        pattern_sensitivity="medium",
        enable_talib_patterns=False,
        enable_sector_rotation=False,
        sector_lookback=20,
        # Evaluation parameters
        direction_adaptor=False,
        ic_lookback=20,
        ic_threshold=0.02,
        weighting="ew_topk",
        top_k=None,
        rank_buffer=2
    )
    
    try:
        # Run backtest
        logger.info("Running backtest with comprehensive trace diagnostics...")
        result = run_clean_backtest(args)
        
        if result and 'error' not in result:
            logger.info("Backtest completed successfully!")
            
            # Check if comprehensive diagnostics were run
            if 'signals_raw' in result:
                logger.info(f"Signals data available: {len(result['signals_raw'])} rows")
            
            # Check for comprehensive diagnostic files
            results_dir = Path("results")
            if results_dir.exists():
                comprehensive_files = list(results_dir.glob("*comprehensive*"))
                trace_files = list(results_dir.glob("*trace*"))
                missed_files = list(results_dir.glob("*missed*"))
                
                logger.info(f"Comprehensive diagnostic files created:")
                logger.info(f"  Comprehensive files: {len(comprehensive_files)}")
                logger.info(f"  Trace files: {len(trace_files)}")
                logger.info(f"  Missed breakout files: {len(missed_files)}")
                
                for file in comprehensive_files + trace_files + missed_files:
                    logger.info(f"    {file.name}")
            
            return True
        else:
            logger.error(f"Backtest failed: {result.get('error', 'Unknown error')}")
            return False
            
    except Exception as e:
        logger.error(f"Test failed: {e}")
        import traceback
        traceback.print_exc()
        return False


if __name__ == "__main__":
    success = test_comprehensive_trace_diagnostics()
    if success:
        print("\n✅ Comprehensive trace diagnostics test completed successfully!")
    else:
        print("\n❌ Comprehensive trace diagnostics test failed!")
        sys.exit(1)

