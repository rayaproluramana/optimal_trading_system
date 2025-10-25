#!/usr/bin/env python3
"""
Replay Original Baseline: Recreate the exact v2 setup that achieved 1.91 Sharpe
This script replays the original baseline configuration to establish a proper benchmark
"""

import json
import pandas as pd
import numpy as np
from pathlib import Path
import argparse
from datetime import datetime
import subprocess
import sys

def run_original_baseline(config_path, start_date="2022-01-01", end_date="2023-12-31"):
    """Run the original baseline backtest"""
    
    print("=" * 80)
    print("REPLAYING ORIGINAL BASELINE")
    print("=" * 80)
    print(f"Config: {config_path}")
    print(f"Period: {start_date} to {end_date}")
    print()
    
    # Run the backtest
    cmd = [
        'python', 'scripts/run_guarded_backtest.py',
        '--config', config_path,
        '--start-date', start_date,
        '--end-date', end_date,
        '--no-guards'  # Original baseline had no guardrails
    ]
    
    print(f"Running: {' '.join(cmd)}")
    
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
        if result.returncode != 0:
            print(f"Error running backtest: {result.stderr}")
            return None
            
        # Find the results file
        results_dir = Path("results")
        result_files = list(results_dir.glob("guarded_backtest_results_*.json"))
        if not result_files:
            print("No results file found")
            return None
            
        latest_file = max(result_files, key=lambda x: x.stat().st_mtime)
        
        with open(latest_file, 'r') as f:
            results = json.load(f)
            
        return results, latest_file
        
    except subprocess.TimeoutExpired:
        print(f"Backtest timed out for {start_date} to {end_date}")
        return None
    except Exception as e:
        print(f"Error running backtest: {e}")
        return None

def analyze_baseline_results(results):
    """Analyze the baseline results against original expectations"""
    
    if not results:
        return None
    
    # Extract metrics
    metrics = {
        'total_return': results.get('total_return', 0),
        'annualized_return': results.get('annualized_return', 0),
        'volatility': results.get('volatility', 0),
        'sharpe_ratio': results.get('sharpe_ratio', 0),
        'max_drawdown': results.get('max_drawdown', 0),
        'total_days': results.get('total_days', 0),
        'positive_days': results.get('positive_days', 0)
    }
    
    print("ORIGINAL BASELINE RESULTS:")
    print("-" * 60)
    print(f"Total Return:     {metrics['total_return']:.2%}")
    print(f"Annualized Return: {metrics['annualized_return']:.2%}")
    print(f"Volatility:       {metrics['volatility']:.2%}")
    print(f"Sharpe Ratio:     {metrics['sharpe_ratio']:.3f}")
    print(f"Max Drawdown:     {metrics['max_drawdown']:.2%}")
    print(f"Trading Days:     {metrics['total_days']}")
    print(f"Positive Days:    {metrics['positive_days']}")
    print()
    
    # Compare against original expectations
    print("COMPARISON TO ORIGINAL EXPECTATIONS:")
    print("-" * 60)
    
    # Original expectations
    expected_sharpe = 1.91
    expected_vol = 0.085  # ~8.5% realized vol
    expected_ret = 0.15   # ~15% annual return
    
    sharpe_diff = metrics['sharpe_ratio'] - expected_sharpe
    vol_diff = metrics['volatility'] - expected_vol
    ret_diff = metrics['annualized_return'] - expected_ret
    
    print(f"Expected Sharpe:  {expected_sharpe:.3f}")
    print(f"Actual Sharpe:    {metrics['sharpe_ratio']:.3f}")
    print(f"Difference:       {sharpe_diff:+.3f}")
    print()
    
    print(f"Expected Vol:     {expected_vol:.2%}")
    print(f"Actual Vol:       {metrics['volatility']:.2%}")
    print(f"Difference:       {vol_diff:+.2%}")
    print()
    
    print(f"Expected Return:  {expected_ret:.2%}")
    print(f"Actual Return:    {metrics['annualized_return']:.2%}")
    print(f"Difference:       {ret_diff:+.2%}")
    print()
    
    # Diagnostic analysis
    print("DIAGNOSTIC ANALYSIS:")
    print("-" * 60)
    
    # Check if we're under-scaled
    if metrics['volatility'] < 0.06:
        print("WARNING: UNDER-SCALED: Realized vol < 6% - some scaler still binding")
    elif metrics['volatility'] < 0.08:
        print("WARNING: SLIGHTLY UNDER-SCALED: Realized vol 6-8% - check scaling parameters")
    elif metrics['volatility'] <= 0.12:
        print("PASS: VOLATILITY OK: Realized vol 8-12% - within expected range")
    else:
        print("WARNING: OVER-SCALED: Realized vol > 12% - too hot")
    
    # Check Sharpe performance
    if metrics['sharpe_ratio'] >= 1.7:
        print("PASS: SHARPE OK: >= 1.7 - good performance")
    elif metrics['sharpe_ratio'] >= 1.5:
        print("WARNING: SHARPE MODERATE: 1.5-1.7 - acceptable but below target")
    else:
        print("FAIL: SHARPE LOW: < 1.5 - significant underperformance")
    
    # Overall assessment
    print()
    print("OVERALL ASSESSMENT:")
    print("-" * 60)
    
    if metrics['sharpe_ratio'] >= 1.7 and 0.08 <= metrics['volatility'] <= 0.12:
        print("PASS: BASELINE REPLAY SUCCESSFUL")
        print("Results match original expectations")
        print("Ready to proceed with guardrail parity test")
    elif metrics['sharpe_ratio'] >= 1.5:
        print("WARNING: BASELINE PARTIALLY SUCCESSFUL")
        print("Results are acceptable but below original target")
        print("Consider investigating configuration differences")
    else:
        print("FAIL: BASELINE REPLAY FAILED")
        print("Significant deviation from original expectations")
        print("Need to investigate configuration differences")
    
    return {
        'metrics': metrics,
        'expected_sharpe': expected_sharpe,
        'expected_vol': expected_vol,
        'expected_ret': expected_ret,
        'sharpe_diff': sharpe_diff,
        'vol_diff': vol_diff,
        'ret_diff': ret_diff,
        'success': metrics['sharpe_ratio'] >= 1.7 and 0.08 <= metrics['volatility'] <= 0.12
    }

def main():
    parser = argparse.ArgumentParser(description='Replay Original Baseline')
    parser.add_argument('--config', default='config/champion_v2_original_baseline.yaml',
                       help='Original baseline configuration file')
    parser.add_argument('--start-date', default='2022-01-01',
                       help='Start date (YYYY-MM-DD)')
    parser.add_argument('--end-date', default='2023-12-31',
                       help='End date (YYYY-MM-DD)')
    parser.add_argument('--output-dir', default='results',
                       help='Output directory for results')
    
    args = parser.parse_args()
    
    try:
        # Run original baseline
        results, results_file = run_original_baseline(args.config, args.start_date, args.end_date)
        
        if not results:
            print("Failed to run baseline backtest")
            return 1
        
        # Analyze results
        analysis = analyze_baseline_results(results)
        
        if not analysis:
            print("Failed to analyze results")
            return 1
        
        # Save analysis
        output_file = f"{args.output_dir}/original_baseline_analysis_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        with open(output_file, 'w') as f:
            json.dump({
                'analysis': analysis,
                'results_file': str(results_file),
                'timestamp': datetime.now().isoformat()
            }, f, indent=2, default=str)
        
        print(f"\nAnalysis saved to: {output_file}")
        
        return 0 if analysis['success'] else 1
        
    except Exception as e:
        print(f"Error: {e}")
        return 1

if __name__ == "__main__":
    exit(main())
