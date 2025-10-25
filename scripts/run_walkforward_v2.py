#!/usr/bin/env python3
"""
Walk-Forward Analysis Script for Champion v2 Validation
=======================================================

Rolling windows analysis with proper backtest integration for robustness validation.
"""

import argparse
import pandas as pd
import numpy as np
import logging
import sys
import subprocess
import json
from pathlib import Path
from datetime import datetime, timedelta
import yaml

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def load_config(config_path: str) -> dict:
    """Load configuration from YAML file."""
    with open(config_path, 'r') as f:
        return yaml.safe_load(f)


def run_single_backtest(start_date: str, end_date: str, config: dict) -> dict:
    """
    Run a single backtest window using the volatility targeting backtest script.
    
    Args:
        start_date: Start date
        end_date: End date
        config: Configuration dictionary
        
    Returns:
        Dictionary with backtest results
    """
    try:
        # Extract parameters from config
        risk_params = config.get('risk_management', {})
        signal_params = config.get('signal_generation', {})
        data_config = config.get('data_config', {})
        
        # Build command
        cmd = [
            "python", "scripts/run_volatility_targeting_backtest.py",
            "--start-date", start_date,
            "--end-date", end_date,
            "--universe", data_config.get('universe', 'nifty_200'),
            "--max-symbols", str(data_config.get('max_symbols', 141)),
            "--vol-target-annual", str(risk_params.get('vol_target_annual', 0.12)),
            "--vol-lookback-days", str(risk_params.get('vol_lookback_days', 30)),
            "--vol-damping", str(risk_params.get('vol_damping', 0.20)),
            "--max-scale-step", str(risk_params.get('max_scale_step', 0.25)),
            "--gross-cap", str(risk_params.get('gross_cap', 0.50)),
            "--top-k", str(risk_params.get('top_k', 9)),
            "--name-cap", str(risk_params.get('name_cap', 0.10)),
            "--sector-cap", str(risk_params.get('sector_cap', 0.30)),
            "--rebalance-epsilon-bps", str(risk_params.get('rebalance_epsilon_bps', 50)),
            "--min-hold-days", str(risk_params.get('min_hold_days', 3)),
            "--regime-threshold", str(signal_params.get('regime_threshold', 0.60)),
            "--breakout-up-thr", str(signal_params.get('breakout_up_thr', 0.35)),
            "--volume-thr", str(signal_params.get('volume_thr', 1.5))
        ]
        
        # Run backtest
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
        
        if result.returncode == 0:
            # Extract metrics from output
            output_lines = result.stdout.split('\n')
            metrics = {}
            
            for line in output_lines:
                if "Sharpe Ratio:" in line:
                    metrics['sharpe'] = float(line.split(":")[1].strip())
                elif "Total Return:" in line:
                    metrics['total_return'] = float(line.split(":")[1].strip().replace('%', ''))
                elif "Volatility:" in line:
                    metrics['volatility'] = float(line.split(":")[1].strip().replace('%', ''))
                elif "Max Drawdown:" in line:
                    metrics['max_drawdown'] = float(line.split(":")[1].strip().replace('%', ''))
                elif "Win Rate:" in line:
                    metrics['win_rate'] = float(line.split(":")[1].strip().replace('%', ''))
                elif "Total Costs:" in line:
                    metrics['total_costs'] = float(line.split(":")[1].strip())
                elif "Signals Generated:" in line:
                    metrics['num_signals'] = int(line.split(":")[1].strip())
            
            # Add window info
            metrics.update({
                'start_date': start_date,
                'end_date': end_date,
                'status': 'SUCCESS'
            })
            
            return metrics
            
        else:
            return {
                'start_date': start_date,
                'end_date': end_date,
                'status': 'FAILED',
                'error': result.stderr
            }
            
    except subprocess.TimeoutExpired:
        return {
            'start_date': start_date,
            'end_date': end_date,
            'status': 'FAILED',
            'error': 'Timeout'
        }
    except Exception as e:
        return {
            'start_date': start_date,
            'end_date': end_date,
            'status': 'FAILED',
            'error': str(e)
        }


def run_walkforward_analysis(config_path: str, start_date: str, end_date: str, 
                            window_days: int, step_days: int, out_dir: str) -> pd.DataFrame:
    """
    Run walk-forward analysis with rolling windows.
    
    Args:
        config_path: Path to configuration file
        start_date: Start date
        end_date: End date
        window_days: Window size in days
        step_days: Step size in days
        out_dir: Output directory
        
    Returns:
        DataFrame with walk-forward results
    """
    logger.info("Starting walk-forward analysis")
    logger.info(f"Config: {config_path}")
    logger.info(f"Period: {start_date} to {end_date}")
    logger.info(f"Window: {window_days} days, Step: {step_days} days")
    
    # Load configuration
    config = load_config(config_path)
    
    # Create output directory
    out_path = Path(out_dir)
    out_path.mkdir(exist_ok=True)
    
    # Generate date windows
    start_dt = pd.to_datetime(start_date)
    end_dt = pd.to_datetime(end_date)
    
    windows = []
    current_start = start_dt
    
    while current_start + timedelta(days=window_days) <= end_dt:
        current_end = current_start + timedelta(days=window_days)
        windows.append({
            "start": current_start.strftime("%Y-%m-%d"),
            "end": current_end.strftime("%Y-%m-%d")
        })
        current_start += timedelta(days=step_days)
    
    logger.info(f"Generated {len(windows)} windows")
    
    # Run backtests for each window
    results = []
    successful_windows = 0
    
    for i, window in enumerate(windows):
        logger.info(f"Running window {i+1}/{len(windows)}: {window['start']} to {window['end']}")
        
        result = run_single_backtest(window['start'], window['end'], config)
        results.append(result)
        
        if result['status'] == 'SUCCESS':
            successful_windows += 1
            logger.info(f"  Sharpe: {result.get('sharpe', 'N/A'):.2f}, "
                       f"Return: {result.get('total_return', 'N/A'):.1f}%, "
                       f"DD: {result.get('max_drawdown', 'N/A'):.1f}%")
        else:
            logger.warning(f"  FAILED: {result.get('error', 'Unknown error')}")
    
    # Convert to DataFrame
    results_df = pd.DataFrame(results)
    
    # Calculate summary statistics
    successful_results = results_df[results_df['status'] == 'SUCCESS']
    
    if len(successful_results) > 0:
        summary_stats = {
            "total_windows": len(results_df),
            "successful_windows": len(successful_results),
            "failed_windows": len(results_df) - len(successful_results),
            "median_sharpe": successful_results['sharpe'].median(),
            "mean_sharpe": successful_results['sharpe'].mean(),
            "std_sharpe": successful_results['sharpe'].std(),
            "min_sharpe": successful_results['sharpe'].min(),
            "max_sharpe": successful_results['sharpe'].max(),
            "median_drawdown": successful_results['max_drawdown'].median(),
            "max_drawdown_overall": successful_results['max_drawdown'].max(),
            "catastrophic_windows": (successful_results['sharpe'] < -0.5).sum(),
            "excellent_windows": (successful_results['sharpe'] >= 1.0).sum(),
            "good_windows": (successful_results['sharpe'] >= 0.5).sum(),
            "ir20d_pass_rate": (successful_results['sharpe'] > 0).mean(),
            "robustness_score": (successful_results['sharpe'] >= 0.5).mean()
        }
    else:
        summary_stats = {
            "total_windows": len(results_df),
            "successful_windows": 0,
            "failed_windows": len(results_df),
            "median_sharpe": 0.0,
            "mean_sharpe": 0.0,
            "std_sharpe": 0.0,
            "min_sharpe": 0.0,
            "max_sharpe": 0.0,
            "median_drawdown": 0.0,
            "max_drawdown_overall": 0.0,
            "catastrophic_windows": 0,
            "excellent_windows": 0,
            "good_windows": 0,
            "ir20d_pass_rate": 0.0,
            "robustness_score": 0.0
        }
    
    # Save detailed results
    results_file = out_path / f"walkforward_results_{window_days}d_{start_date}_{end_date}.csv"
    results_df.to_csv(results_file, index=False)
    
    # Save summary
    summary_file = out_path / f"walkforward_summary_{window_days}d_{start_date}_{end_date}.json"
    
    # Convert numpy types to Python types for JSON serialization
    summary_stats_serializable = {}
    for key, value in summary_stats.items():
        if hasattr(value, 'item'):  # numpy scalar
            summary_stats_serializable[key] = value.item()
        elif isinstance(value, (np.integer, np.floating)):
            summary_stats_serializable[key] = float(value)
        else:
            summary_stats_serializable[key] = value
    
    with open(summary_file, 'w') as f:
        json.dump(summary_stats_serializable, f, indent=2)
    
    logger.info(f"Walk-forward results saved to: {results_file}")
    logger.info(f"Walk-forward summary saved to: {summary_file}")
    
    # Print summary
    print("\n" + "="*80)
    print("WALK-FORWARD ANALYSIS SUMMARY")
    print("="*80)
    print(f"Total windows: {summary_stats['total_windows']}")
    print(f"Successful windows: {summary_stats['successful_windows']}")
    print(f"Failed windows: {summary_stats['failed_windows']}")
    print()
    
    if len(successful_results) > 0:
        print("PERFORMANCE STATISTICS:")
        print(f"Median Sharpe: {summary_stats['median_sharpe']:.3f}")
        print(f"Mean Sharpe: {summary_stats['mean_sharpe']:.3f}")
        print(f"Sharpe range: {summary_stats['min_sharpe']:.3f} to {summary_stats['max_sharpe']:.3f}")
        print(f"Median drawdown: {summary_stats['median_drawdown']:.1%}")
        print(f"Max drawdown: {summary_stats['max_drawdown_overall']:.1%}")
        print()
        print("WINDOW CLASSIFICATION:")
        print(f"Catastrophic windows (Sharpe < -0.5): {summary_stats['catastrophic_windows']}")
        print(f"Excellent windows (Sharpe >= 1.0): {summary_stats['excellent_windows']}")
        print(f"Good windows (Sharpe >= 0.5): {summary_stats['good_windows']}")
        print(f"IR20D pass rate (Sharpe > 0): {summary_stats['ir20d_pass_rate']:.1%}")
        print(f"Robustness score: {summary_stats['robustness_score']:.1%}")
        print()
        
        # Validation gates
        print("VALIDATION GATES:")
        median_sharpe_pass = summary_stats['median_sharpe'] >= 0.8
        catastrophic_pass = summary_stats['catastrophic_windows'] == 0
        ir20d_pass = summary_stats['ir20d_pass_rate'] >= 0.70
        
        print(f"Median Sharpe >= 0.8: {'PASS' if median_sharpe_pass else 'FAIL'} ({summary_stats['median_sharpe']:.3f})")
        print(f"Catastrophic Windows = 0: {'PASS' if catastrophic_pass else 'FAIL'} ({summary_stats['catastrophic_windows']})")
        print(f"IR20D >= 0 in >=70% rolls: {'PASS' if ir20d_pass else 'FAIL'} ({summary_stats['ir20d_pass_rate']:.1%})")
        print()
        
        # Overall assessment
        overall_pass = median_sharpe_pass and catastrophic_pass and ir20d_pass
        
        if overall_pass:
            print("OVERALL VALIDATION: PASSED")
            print("Champion v2 passes walk-forward validation")
        else:
            print("OVERALL VALIDATION: FAILED")
            print("Champion v2 does not meet walk-forward criteria")
    else:
        print("OVERALL VALIDATION: FAILED")
        print("No successful windows - cannot validate")
    
    print("="*80)
    
    return results_df


def main():
    """Main function for walk-forward analysis."""
    parser = argparse.ArgumentParser(description="Walk-forward analysis for Champion v2 validation")
    
    parser.add_argument("--config", required=True, help="Path to configuration file")
    parser.add_argument("--start-date", required=True, help="Start date (YYYY-MM-DD)")
    parser.add_argument("--end-date", required=True, help="End date (YYYY-MM-DD)")
    parser.add_argument("--window", type=int, required=True, help="Window size in days")
    parser.add_argument("--step", type=int, default=21, help="Step size in days (default: 21)")
    parser.add_argument("--out-dir", required=True, help="Output directory")
    
    args = parser.parse_args()
    
    try:
        # Run walk-forward analysis
        results_df = run_walkforward_analysis(
            config_path=args.config,
            start_date=args.start_date,
            end_date=args.end_date,
            window_days=args.window,
            step_days=args.step,
            out_dir=args.out_dir
        )
        
        print(f"\nWalk-forward analysis completed successfully!")
        print(f"Results saved to: {args.out_dir}")
        
    except Exception as e:
        logger.error(f"Walk-forward analysis failed: {e}")
        print(f"\nWalk-forward analysis failed: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()


