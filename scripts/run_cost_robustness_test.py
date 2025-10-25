#!/usr/bin/env python3
"""
Cost Robustness Testing for Champion v2
=========================================

Test Champion v2 with +5 bps and +10 bps total costs.
Pass gate: Sharpe stays >= 1.3 and no DD blow-ups.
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


def run_cost_robustness_test(start_date: str, end_date: str, config: dict, 
                            cost_adjustment_bps: int) -> dict:
    """
    Run backtest with adjusted costs.
    
    Args:
        start_date: Start date
        end_date: End date
        config: Configuration dictionary
        cost_adjustment_bps: Cost adjustment in basis points
        
    Returns:
        Dictionary with backtest results
    """
    try:
        # Extract parameters from config
        risk_params = config.get('risk_management', {})
        signal_params = config.get('signal_generation', {})
        data_config = config.get('data_config', {})
        
        # Build command with cost adjustment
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
            "--cost-adjustment-bps", str(cost_adjustment_bps)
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
            
            # Add test info
            metrics.update({
                'cost_adjustment_bps': cost_adjustment_bps,
                'start_date': start_date,
                'end_date': end_date,
                'status': 'SUCCESS'
            })
            
            return metrics
            
        else:
            return {
                'cost_adjustment_bps': cost_adjustment_bps,
                'start_date': start_date,
                'end_date': end_date,
                'status': 'FAILED',
                'error': result.stderr
            }
            
    except subprocess.TimeoutExpired:
        return {
            'cost_adjustment_bps': cost_adjustment_bps,
            'start_date': start_date,
            'end_date': end_date,
            'status': 'FAILED',
            'error': 'Timeout'
        }
    except Exception as e:
        return {
            'cost_adjustment_bps': cost_adjustment_bps,
            'start_date': start_date,
            'end_date': end_date,
            'status': 'FAILED',
            'error': str(e)
        }


def run_cost_robustness_analysis(config_path: str, start_date: str, end_date: str, 
                                out_dir: str) -> pd.DataFrame:
    """
    Run cost robustness analysis.
    
    Args:
        config_path: Path to configuration file
        start_date: Start date
        end_date: End date
        out_dir: Output directory
        
    Returns:
        DataFrame with cost robustness results
    """
    logger.info("Starting cost robustness analysis")
    logger.info(f"Config: {config_path}")
    logger.info(f"Period: {start_date} to {end_date}")
    
    # Load configuration
    config = load_config(config_path)
    
    # Create output directory
    out_path = Path(out_dir)
    out_path.mkdir(exist_ok=True)
    
    # Test different cost adjustments
    cost_adjustments = [0, 5, 10]  # 0 bps (baseline), +5 bps, +10 bps
    results = []
    
    for cost_adj in cost_adjustments:
        logger.info(f"Testing cost adjustment: {cost_adj:+d} bps")
        
        result = run_cost_robustness_test(start_date, end_date, config, cost_adj)
        results.append(result)
        
        if result['status'] == 'SUCCESS':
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
        baseline_result = successful_results[successful_results['cost_adjustment_bps'] == 0]
        cost_5_result = successful_results[successful_results['cost_adjustment_bps'] == 5]
        cost_10_result = successful_results[successful_results['cost_adjustment_bps'] == 10]
        
        # Validation gates
        baseline_sharpe = baseline_result['sharpe'].iloc[0] if len(baseline_result) > 0 else 0
        cost_5_sharpe = cost_5_result['sharpe'].iloc[0] if len(cost_5_result) > 0 else 0
        cost_10_sharpe = cost_10_result['sharpe'].iloc[0] if len(cost_10_result) > 0 else 0
        
        baseline_dd = baseline_result['max_drawdown'].iloc[0] if len(baseline_result) > 0 else 0
        cost_5_dd = cost_5_result['max_drawdown'].iloc[0] if len(cost_5_result) > 0 else 0
        cost_10_dd = cost_10_result['max_drawdown'].iloc[0] if len(cost_10_result) > 0 else 0
        
        # Pass criteria: Sharpe >= 1.3 and no DD blow-ups (DD <= -20%)
        sharpe_pass_5 = cost_5_sharpe >= 1.3
        sharpe_pass_10 = cost_10_sharpe >= 1.3
        dd_pass_5 = cost_5_dd >= -20.0
        dd_pass_10 = cost_10_dd >= -20.0
        
        overall_pass = sharpe_pass_5 and sharpe_pass_10 and dd_pass_5 and dd_pass_10
        
        summary_stats = {
            "baseline_sharpe": baseline_sharpe,
            "baseline_drawdown": baseline_dd,
            "cost_5_sharpe": cost_5_sharpe,
            "cost_5_drawdown": cost_5_dd,
            "cost_10_sharpe": cost_10_sharpe,
            "cost_10_drawdown": cost_10_dd,
            "sharpe_pass_5": sharpe_pass_5,
            "sharpe_pass_10": sharpe_pass_10,
            "dd_pass_5": dd_pass_5,
            "dd_pass_10": dd_pass_10,
            "overall_pass": overall_pass
        }
    else:
        summary_stats = {
            "baseline_sharpe": 0.0,
            "baseline_drawdown": 0.0,
            "cost_5_sharpe": 0.0,
            "cost_5_drawdown": 0.0,
            "cost_10_sharpe": 0.0,
            "cost_10_drawdown": 0.0,
            "sharpe_pass_5": False,
            "sharpe_pass_10": False,
            "dd_pass_5": False,
            "dd_pass_10": False,
            "overall_pass": False
        }
    
    # Save detailed results
    results_file = out_path / f"cost_robustness_results_{start_date}_{end_date}.csv"
    results_df.to_csv(results_file, index=False)
    
    # Save summary
    summary_file = out_path / f"cost_robustness_summary_{start_date}_{end_date}.json"
    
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
    
    logger.info(f"Cost robustness results saved to: {results_file}")
    logger.info(f"Cost robustness summary saved to: {summary_file}")
    
    # Print summary
    print("\n" + "="*80)
    print("COST ROBUSTNESS ANALYSIS SUMMARY")
    print("="*80)
    
    if len(successful_results) > 0:
        print("BASELINE PERFORMANCE:")
        print(f"Sharpe: {summary_stats['baseline_sharpe']:.3f}")
        print(f"Max Drawdown: {summary_stats['baseline_drawdown']:.1f}%")
        print()
        
        print("COST ADJUSTMENT RESULTS:")
        print(f"+5 bps - Sharpe: {summary_stats['cost_5_sharpe']:.3f}, DD: {summary_stats['cost_5_drawdown']:.1f}%")
        print(f"+10 bps - Sharpe: {summary_stats['cost_10_sharpe']:.3f}, DD: {summary_stats['cost_10_drawdown']:.1f}%")
        print()
        
        print("VALIDATION GATES:")
        print(f"+5 bps Sharpe >= 1.3: {'PASS' if summary_stats['sharpe_pass_5'] else 'FAIL'} ({summary_stats['cost_5_sharpe']:.3f})")
        print(f"+10 bps Sharpe >= 1.3: {'PASS' if summary_stats['sharpe_pass_10'] else 'FAIL'} ({summary_stats['cost_10_sharpe']:.3f})")
        print(f"+5 bps DD >= -20%: {'PASS' if summary_stats['dd_pass_5'] else 'FAIL'} ({summary_stats['cost_5_drawdown']:.1f}%)")
        print(f"+10 bps DD >= -20%: {'PASS' if summary_stats['dd_pass_10'] else 'FAIL'} ({summary_stats['cost_10_drawdown']:.1f}%)")
        print()
        
        # Overall assessment
        if summary_stats['overall_pass']:
            print("OVERALL VALIDATION: PASSED")
            print("Champion v2 passes cost robustness validation")
        else:
            print("OVERALL VALIDATION: FAILED")
            print("Champion v2 does not meet cost robustness criteria")
    else:
        print("OVERALL VALIDATION: FAILED")
        print("No successful tests - cannot validate")
    
    print("="*80)
    
    return results_df


def main():
    """Main function for cost robustness analysis."""
    parser = argparse.ArgumentParser(description="Cost robustness analysis for Champion v2 validation")
    
    parser.add_argument("--config", required=True, help="Path to configuration file")
    parser.add_argument("--start-date", required=True, help="Start date (YYYY-MM-DD)")
    parser.add_argument("--end-date", required=True, help="End date (YYYY-MM-DD)")
    parser.add_argument("--out-dir", required=True, help="Output directory")
    
    args = parser.parse_args()
    
    try:
        # Run cost robustness analysis
        results_df = run_cost_robustness_analysis(
            config_path=args.config,
            start_date=args.start_date,
            end_date=args.end_date,
            out_dir=args.out_dir
        )
        
        print(f"\nCost robustness analysis completed successfully!")
        print(f"Results saved to: {args.out_dir}")
        
    except Exception as e:
        logger.error(f"Cost robustness analysis failed: {e}")
        print(f"\nCost robustness analysis failed: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()


