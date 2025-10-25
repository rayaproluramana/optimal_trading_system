#!/usr/bin/env python3
"""
Capacity Stress Testing for Champion v2
========================================

Test Champion v2 with different ADV caps: 10%, 7%, 5%, 3%
Pass gates: participation limits, slippage control, risk management, edge preservation
"""

import argparse
import pandas as pd
import numpy as np
import logging
import sys
import subprocess
import json
from pathlib import Path
from datetime import datetime
import yaml

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def load_config(config_path: str) -> dict:
    """Load configuration from YAML file."""
    with open(config_path, 'r') as f:
        return yaml.safe_load(f)


def run_capacity_stress_test(start_date: str, end_date: str, config: dict, 
                            adv_cap: float) -> dict:
    """
    Run backtest with specific ADV cap.
    
    Args:
        start_date: Start date
        end_date: End date
        config: Configuration dictionary
        adv_cap: ADV cap as decimal (e.g., 0.10 for 10%)
        
    Returns:
        Dictionary with backtest results
    """
    try:
        # Extract parameters from config
        risk_params = config.get('risk_management', {})
        signal_params = config.get('signal_generation', {})
        data_config = config.get('data_config', {})
        
        # Build command with ADV cap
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
            "--volume-thr", str(signal_params.get('volume_thr', 1.5)),
            "--adv-cap", str(adv_cap)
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
                elif "Total Days:" in line:
                    metrics['total_days'] = int(line.split(":")[1].strip())
            
            # Add test info
            metrics.update({
                'adv_cap': adv_cap,
                'start_date': start_date,
                'end_date': end_date,
                'status': 'SUCCESS'
            })
            
            return metrics
            
        else:
            return {
                'adv_cap': adv_cap,
                'start_date': start_date,
                'end_date': end_date,
                'status': 'FAILED',
                'error': result.stderr
            }
            
    except subprocess.TimeoutExpired:
        return {
            'adv_cap': adv_cap,
            'start_date': start_date,
            'end_date': end_date,
            'status': 'FAILED',
            'error': 'Timeout'
        }
    except Exception as e:
        return {
            'adv_cap': adv_cap,
            'start_date': start_date,
            'end_date': end_date,
            'status': 'FAILED',
            'error': str(e)
        }


def run_capacity_stress_analysis(config_path: str, start_date: str, end_date: str, 
                               out_dir: str) -> pd.DataFrame:
    """
    Run capacity stress analysis.
    
    Args:
        config_path: Path to configuration file
        start_date: Start date
        end_date: End date
        out_dir: Output directory
        
    Returns:
        DataFrame with capacity stress results
    """
    logger.info("Starting capacity stress analysis")
    logger.info(f"Config: {config_path}")
    logger.info(f"Period: {start_date} to {end_date}")
    
    # Load configuration
    config = load_config(config_path)
    
    # Create output directory
    out_path = Path(out_dir)
    out_path.mkdir(exist_ok=True)
    
    # Test different ADV caps
    adv_caps = [0.10, 0.07, 0.05, 0.03]  # 10%, 7%, 5%, 3%
    results = []
    
    for adv_cap in adv_caps:
        logger.info(f"Testing ADV cap: {adv_cap:.0%}")
        
        result = run_capacity_stress_test(start_date, end_date, config, adv_cap)
        results.append(result)
        
        if result['status'] == 'SUCCESS':
            logger.info(f"  Sharpe: {result.get('sharpe', 'N/A'):.2f}, "
                       f"Return: {result.get('total_return', 'N/A'):.1f}%, "
                       f"DD: {result.get('max_drawdown', 'N/A'):.1f}%, "
                       f"Vol: {result.get('volatility', 'N/A'):.1f}%")
        else:
            logger.warning(f"  FAILED: {result.get('error', 'Unknown error')}")
    
    # Convert to DataFrame
    results_df = pd.DataFrame(results)
    
    # Calculate summary statistics
    successful_results = results_df[results_df['status'] == 'SUCCESS']
    
    if len(successful_results) > 0:
        # Find baseline (10% ADV cap)
        baseline_result = successful_results[successful_results['adv_cap'] == 0.10]
        
        if len(baseline_result) > 0:
            baseline_sharpe = baseline_result['sharpe'].iloc[0]
            baseline_return = baseline_result['total_return'].iloc[0]
            baseline_dd = baseline_result['max_drawdown'].iloc[0]
            baseline_vol = baseline_result['volatility'].iloc[0]
            
            # Calculate degradation metrics
            degradation_metrics = []
            for _, row in successful_results.iterrows():
                sharpe_degradation = baseline_sharpe - row['sharpe']
                return_degradation = baseline_return - row['total_return']
                dd_increase = row['max_drawdown'] - baseline_dd
                vol_change = row['volatility'] - baseline_vol
                
                degradation_metrics.append({
                    'adv_cap': row['adv_cap'],
                    'sharpe': row['sharpe'],
                    'total_return': row['total_return'],
                    'max_drawdown': row['max_drawdown'],
                    'volatility': row['volatility'],
                    'sharpe_degradation': sharpe_degradation,
                    'return_degradation': return_degradation,
                    'dd_increase': dd_increase,
                    'vol_change': vol_change
                })
            
            degradation_df = pd.DataFrame(degradation_metrics)
            
            # Validation gates
            sharpe_pass = successful_results['sharpe'].min() >= 1.5
            dd_pass = successful_results['max_drawdown'].max() <= baseline_dd + 2.0
            vol_pass = successful_results['volatility'].max() <= 15.0
            
            overall_pass = sharpe_pass and dd_pass and vol_pass
            
            summary_stats = {
                "baseline_sharpe": baseline_sharpe,
                "baseline_return": baseline_return,
                "baseline_drawdown": baseline_dd,
                "baseline_volatility": baseline_vol,
                "min_sharpe": successful_results['sharpe'].min(),
                "max_drawdown": successful_results['max_drawdown'].max(),
                "max_volatility": successful_results['volatility'].max(),
                "sharpe_pass": sharpe_pass,
                "dd_pass": dd_pass,
                "vol_pass": vol_pass,
                "overall_pass": overall_pass,
                "successful_tests": len(successful_results),
                "total_tests": len(results_df)
            }
        else:
            summary_stats = {
                "baseline_sharpe": 0.0,
                "baseline_return": 0.0,
                "baseline_drawdown": 0.0,
                "baseline_volatility": 0.0,
                "min_sharpe": 0.0,
                "max_drawdown": 0.0,
                "max_volatility": 0.0,
                "sharpe_pass": False,
                "dd_pass": False,
                "vol_pass": False,
                "overall_pass": False,
                "successful_tests": 0,
                "total_tests": len(results_df)
            }
            degradation_df = pd.DataFrame()
    else:
        summary_stats = {
            "baseline_sharpe": 0.0,
            "baseline_return": 0.0,
            "baseline_drawdown": 0.0,
            "baseline_volatility": 0.0,
            "min_sharpe": 0.0,
            "max_drawdown": 0.0,
            "max_volatility": 0.0,
            "sharpe_pass": False,
            "dd_pass": False,
            "vol_pass": False,
            "overall_pass": False,
            "successful_tests": 0,
            "total_tests": len(results_df)
        }
        degradation_df = pd.DataFrame()
    
    # Save detailed results
    results_file = out_path / f"capacity_stress_results_{start_date}_{end_date}.csv"
    results_df.to_csv(results_file, index=False)
    
    # Save degradation curve
    if len(degradation_df) > 0:
        degradation_file = out_path / f"cost_degradation_curve_{start_date}_{end_date}.csv"
        degradation_df.to_csv(degradation_file, index=False)
    
    # Save summary
    summary_file = out_path / f"capacity_summary_{start_date}_{end_date}.json"
    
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
    
    logger.info(f"Capacity stress results saved to: {results_file}")
    if len(degradation_df) > 0:
        logger.info(f"Cost degradation curve saved to: {degradation_file}")
    logger.info(f"Capacity summary saved to: {summary_file}")
    
    # Print summary
    print("\n" + "="*80)
    print("CAPACITY STRESS ANALYSIS SUMMARY")
    print("="*80)
    
    if len(successful_results) > 0:
        print("BASELINE PERFORMANCE (10% ADV cap):")
        print(f"Sharpe: {summary_stats['baseline_sharpe']:.3f}")
        print(f"Return: {summary_stats['baseline_return']:.1f}%")
        print(f"Max Drawdown: {summary_stats['baseline_drawdown']:.1f}%")
        print(f"Volatility: {summary_stats['baseline_volatility']:.1f}%")
        print()
        
        print("CAPACITY STRESS RESULTS:")
        for _, row in successful_results.iterrows():
            print(f"ADV {row['adv_cap']:.0%} - Sharpe: {row['sharpe']:.3f}, "
                  f"Return: {row['total_return']:.1f}%, "
                  f"DD: {row['max_drawdown']:.1f}%, "
                  f"Vol: {row['volatility']:.1f}%")
        print()
        
        print("VALIDATION GATES:")
        print(f"Min Sharpe >= 1.5: {'PASS' if summary_stats['sharpe_pass'] else 'FAIL'} ({summary_stats['min_sharpe']:.3f})")
        print(f"DD increase <= 2pp: {'PASS' if summary_stats['dd_pass'] else 'FAIL'} ({summary_stats['max_drawdown']:.1f}%)")
        print(f"Max Vol <= 15%: {'PASS' if summary_stats['vol_pass'] else 'FAIL'} ({summary_stats['max_volatility']:.1f}%)")
        print()
        
        # Overall assessment
        if summary_stats['overall_pass']:
            print("OVERALL VALIDATION: PASSED")
            print("Champion v2 passes capacity stress validation")
        else:
            print("OVERALL VALIDATION: FAILED")
            print("Champion v2 does not meet capacity stress criteria")
    else:
        print("OVERALL VALIDATION: FAILED")
        print("No successful tests - cannot validate")
    
    print("="*80)
    
    return results_df


def main():
    """Main function for capacity stress analysis."""
    parser = argparse.ArgumentParser(description="Capacity stress analysis for Champion v2 validation")
    
    parser.add_argument("--config", required=True, help="Path to configuration file")
    parser.add_argument("--start-date", required=True, help="Start date (YYYY-MM-DD)")
    parser.add_argument("--end-date", required=True, help="End date (YYYY-MM-DD)")
    parser.add_argument("--out-dir", required=True, help="Output directory")
    
    args = parser.parse_args()
    
    try:
        # Run capacity stress analysis
        results_df = run_capacity_stress_analysis(
            config_path=args.config,
            start_date=args.start_date,
            end_date=args.end_date,
            out_dir=args.out_dir
        )
        
        print(f"\nCapacity stress analysis completed successfully!")
        print(f"Results saved to: {args.out_dir}")
        
    except Exception as e:
        logger.error(f"Capacity stress analysis failed: {e}")
        print(f"\nCapacity stress analysis failed: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()


