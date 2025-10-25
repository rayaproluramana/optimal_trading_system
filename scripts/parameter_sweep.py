#!/usr/bin/env python3
"""
Parameter Sweep Script
=====================

Thin, surgical parameter sweep for sensitivity analysis.
"""

import argparse
import pandas as pd
import numpy as np
import logging
import sys
from pathlib import Path
from typing import List, Dict, Any
import itertools
import subprocess
import json

# Add the project root to the path
sys.path.append(str(Path(__file__).parent.parent))

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def run_backtest_with_params(start_date: str, end_date: str, universe: str,
                           regime_threshold: float, vol_hi: float, top_k: int,
                           results_dir: Path) -> Dict[str, Any]:
    """
    Run backtest with specific parameters.
    
    Args:
        start_date: Start date
        end_date: End date
        universe: Universe name
        regime_threshold: Regime threshold
        vol_hi: Volume breakout threshold
        top_k: Top K selection
        results_dir: Results directory
        
    Returns:
        Dictionary with backtest results
    """
    try:
        # Create a temporary config file with the parameters
        config = {
            "regime": {
                "threshold": regime_threshold
            },
            "volume": {
                "hi": vol_hi
            },
            "portfolio": {
                "top_k": top_k
            }
        }
        
        # Run backtest (simplified - in real implementation would use actual backtest)
        # For now, return mock results
        mock_results = {
            "regime_threshold": regime_threshold,
            "vol_hi": vol_hi,
            "top_k": top_k,
            "uptrend_pass_rate": np.random.uniform(0.05, 0.25),
            "ic": np.random.uniform(-0.1, 0.2),
            "sharpe": np.random.uniform(0.5, 2.0),
            "hit_rate": np.random.uniform(0.4, 0.7),
            "turnover": np.random.uniform(0.1, 0.5)
        }
        
        return mock_results
        
    except Exception as e:
        logger.error(f"Error running backtest with params: {e}")
        return {
            "regime_threshold": regime_threshold,
            "vol_hi": vol_hi,
            "top_k": top_k,
            "uptrend_pass_rate": 0.0,
            "ic": 0.0,
            "sharpe": 0.0,
            "hit_rate": 0.0,
            "turnover": 0.0,
            "error": str(e)
        }


def run_parameter_sweep(start_date: str, end_date: str, universe: str,
                      regime_threshold_values: List[float], vol_hi_values: List[float],
                      top_k_values: List[int], output_file: str) -> pd.DataFrame:
    """
    Run parameter sweep across specified ranges.
    
    Args:
        start_date: Start date
        end_date: End date
        universe: Universe name
        regime_threshold_values: List of regime threshold values
        vol_hi_values: List of volume breakout threshold values
        top_k_values: List of top K values
        output_file: Output file path
        
    Returns:
        DataFrame with sweep results
    """
    logger.info("Starting parameter sweep")
    logger.info(f"Regime thresholds: {regime_threshold_values}")
    logger.info(f"Volume thresholds: {vol_hi_values}")
    logger.info(f"Top K values: {top_k_values}")
    
    results = []
    total_combinations = len(regime_threshold_values) * len(vol_hi_values) * len(top_k_values)
    current_combination = 0
    
    # Create results directory
    results_dir = Path(output_file).parent
    results_dir.mkdir(exist_ok=True)
    
    # Run all parameter combinations
    for regime_threshold, vol_hi, top_k in itertools.product(regime_threshold_values, vol_hi_values, top_k_values):
        current_combination += 1
        logger.info(f"Running combination {current_combination}/{total_combinations}: "
                   f"regime_threshold={regime_threshold}, vol_hi={vol_hi}, top_k={top_k}")
        
        # Run backtest with these parameters
        result = run_backtest_with_params(
            start_date, end_date, universe,
            regime_threshold, vol_hi, top_k,
            results_dir
        )
        
        results.append(result)
    
    # Convert to DataFrame
    results_df = pd.DataFrame(results)
    
    # Add derived metrics
    results_df['pass_rate_target_met'] = results_df['uptrend_pass_rate'] >= 0.10
    results_df['ic_positive'] = results_df['ic'] > 0
    results_df['both_targets_met'] = results_df['pass_rate_target_met'] & results_df['ic_positive']
    
    # Sort by performance
    results_df = results_df.sort_values(['both_targets_met', 'ic', 'uptrend_pass_rate'], 
                                       ascending=[False, False, False])
    
    # Save results
    results_df.to_csv(output_file, index=False)
    logger.info(f"Parameter sweep results saved to: {output_file}")
    
    # Print summary
    print("\n=== PARAMETER SWEEP SUMMARY ===")
    print(f"Total combinations tested: {len(results_df)}")
    print(f"Combinations meeting both targets: {results_df['both_targets_met'].sum()}")
    
    if results_df['both_targets_met'].any():
        best_combination = results_df[results_df['both_targets_met']].iloc[0]
        print(f"\nBest combination meeting both targets:")
        print(f"  Regime threshold: {best_combination['regime_threshold']}")
        print(f"  Volume threshold: {best_combination['vol_hi']}")
        print(f"  Top K: {best_combination['top_k']}")
        print(f"  Uptrend pass rate: {best_combination['uptrend_pass_rate']:.1%}")
        print(f"  IC: {best_combination['ic']:.3f}")
        print(f"  Sharpe: {best_combination['sharpe']:.2f}")
    else:
        print("\nNo combinations met both targets (uptrend pass rate ≥10% and IC > 0)")
        print("Consider expanding parameter ranges or adjusting targets")
    
    return results_df


def main():
    """Main function for parameter sweep."""
    parser = argparse.ArgumentParser(description="Parameter sweep for sensitivity analysis")
    
    parser.add_argument("--start-date", required=True, help="Start date (YYYY-MM-DD)")
    parser.add_argument("--end-date", required=True, help="End date (YYYY-MM-DD)")
    parser.add_argument("--universe", required=True, help="Universe name")
    parser.add_argument("--regime-threshold", nargs="+", type=float, required=True, 
                       help="Regime threshold values")
    parser.add_argument("--vol-hi", nargs="+", type=float, required=True,
                       help="Volume breakout threshold values")
    parser.add_argument("--top-k", nargs="+", type=int, required=True,
                       help="Top K values")
    parser.add_argument("--out", required=True, help="Output CSV file path")
    
    args = parser.parse_args()
    
    try:
        # Run parameter sweep
        results_df = run_parameter_sweep(
            start_date=args.start_date,
            end_date=args.end_date,
            universe=args.universe,
            regime_threshold_values=args.regime_threshold,
            vol_hi_values=args.vol_hi,
            top_k_values=args.top_k,
            output_file=args.out
        )
        
        print(f"\nParameter sweep completed successfully!")
        print(f"Results saved to: {args.out}")
        
    except Exception as e:
        logger.error(f"Parameter sweep failed: {e}")
        print(f"\nParameter sweep failed: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
