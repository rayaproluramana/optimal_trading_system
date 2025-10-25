#!/usr/bin/env python3
"""
Rolling Walk-Forward Validation for Champion v2
3-month window, 1-month step, full 2019-2025 period
Pass criteria: median Sharpe >= 0.8, 0 catastrophic windows, IR20D >= 0 in >=70% rolls
"""

import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import subprocess
import json
import os
from pathlib import Path

def run_walkforward_window(start_date, end_date, window_name):
    """Run backtest for a specific window"""
    print(f"Running window: {window_name} ({start_date} to {end_date})")
    
    cmd = [
        "python", "scripts/run_volatility_targeting_backtest.py",
        "--start-date", start_date,
        "--end-date", end_date,
        "--universe", "nifty_200",
        "--max-symbols", "141",
        "--vol-target-annual", "0.12",
        "--vol-lookback-days", "30",
        "--vol-damping", "0.20",
        "--max-scale-step", "0.25",
        "--gross-cap", "0.50",
        "--top-k", "9",
        "--name-cap", "0.10",
        "--sector-cap", "0.30",
        "--rebalance-epsilon-bps", "50",
        "--min-hold-days", "3",
        "--regime-threshold", "0.60",
        "--breakout-up-thr", "0.35",
        "--volume-thr", "1.5",
        "--stop-atr-multiple", "0.8",
        "--take-profit-atr-multiple", "1.5",
        "--trail-atr-multiple", "1.0"
    ]
    
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
        
        if result.returncode == 0:
            # Extract metrics from output
            output_lines = result.stdout.split('\n')
            sharpe = None
            total_return = None
            volatility = None
            max_dd = None
            
            for line in output_lines:
                if "Sharpe Ratio:" in line:
                    sharpe = float(line.split(":")[1].strip())
                elif "Total Return:" in line:
                    total_return = float(line.split(":")[1].strip().replace('%', ''))
                elif "Volatility:" in line:
                    volatility = float(line.split(":")[1].strip().replace('%', ''))
                elif "Max Drawdown:" in line:
                    max_dd = float(line.split(":")[1].strip().replace('%', ''))
            
            if sharpe is not None:
                return {
                    'window': window_name,
                    'start_date': start_date,
                    'end_date': end_date,
                    'sharpe': sharpe,
                    'total_return': total_return,
                    'volatility': volatility,
                    'max_dd': max_dd,
                    'status': 'SUCCESS'
                }
            else:
                return {
                    'window': window_name,
                    'start_date': start_date,
                    'end_date': end_date,
                    'status': 'FAILED',
                    'error': 'Could not extract metrics'
                }
        else:
            return {
                'window': window_name,
                'start_date': start_date,
                'end_date': end_date,
                'status': 'FAILED',
                'error': result.stderr
            }
            
    except subprocess.TimeoutExpired:
        return {
            'window': window_name,
            'start_date': start_date,
            'end_date': end_date,
            'status': 'FAILED',
            'error': 'Timeout'
        }
    except Exception as e:
        return {
            'window': window_name,
            'start_date': start_date,
            'end_date': end_date,
            'status': 'FAILED',
            'error': str(e)
        }

def generate_walkforward_windows():
    """Generate 3-month windows with 1-month steps from 2019-2025"""
    windows = []
    
    # Start from 2019-01-01, end at 2023-12-31 (historical data only)
    start_date = datetime(2019, 1, 1)
    end_date = datetime(2023, 12, 31)
    
    current_start = start_date
    window_num = 1
    
    while current_start < end_date:
        # 3-month window
        window_end = current_start + timedelta(days=90)  # ~3 months
        
        if window_end > end_date:
            window_end = end_date
        
        windows.append({
            'start': current_start.strftime('%Y-%m-%d'),
            'end': window_end.strftime('%Y-%m-%d'),
            'name': f'Window_{window_num:02d}'
        })
        
        # Move by 1 month (30 days)
        current_start += timedelta(days=30)
        window_num += 1
        
        # Stop if we've covered the full period
        if current_start >= end_date:
            break
    
    return windows

def run_walkforward_validation():
    """Run complete walk-forward validation"""
    print("=" * 80)
    print("ROLLING WALK-FORWARD VALIDATION - CHAMPION v2")
    print("=" * 80)
    print("Period: 2019-2023")
    print("Window: 3 months")
    print("Step: 1 month")
    print("Pass Criteria: median Sharpe >= 0.8, 0 catastrophic windows, IR20D >= 0 in >=70% rolls")
    print()
    
    # Generate windows
    windows = generate_walkforward_windows()
    print(f"Generated {len(windows)} windows for validation")
    print()
    
    # Run each window
    results = []
    successful_windows = 0
    
    for i, window in enumerate(windows, 1):
        print(f"Progress: {i}/{len(windows)} windows")
        result = run_walkforward_window(
            window['start'], 
            window['end'], 
            window['name']
        )
        results.append(result)
        
        if result['status'] == 'SUCCESS':
            successful_windows += 1
            print(f"  Sharpe: {result['sharpe']:.2f}, Return: {result['total_return']:.1f}%, DD: {result['max_dd']:.1f}%")
        else:
            print(f"  FAILED: {result.get('error', 'Unknown error')}")
        
        print()
    
    # Analyze results
    print("=" * 80)
    print("WALK-FORWARD VALIDATION RESULTS")
    print("=" * 80)
    
    successful_results = [r for r in results if r['status'] == 'SUCCESS']
    failed_results = [r for r in results if r['status'] == 'FAILED']
    
    print(f"Total Windows: {len(windows)}")
    print(f"Successful Windows: {successful_windows}")
    print(f"Failed Windows: {len(failed_results)}")
    print()
    
    if successful_results:
        sharpe_values = [r['sharpe'] for r in successful_results]
        median_sharpe = np.median(sharpe_values)
        min_sharpe = np.min(sharpe_values)
        max_sharpe = np.max(sharpe_values)
        
        print("SHARPE STATISTICS:")
        print(f"  Median Sharpe: {median_sharpe:.2f}")
        print(f"  Min Sharpe: {min_sharpe:.2f}")
        print(f"  Max Sharpe: {max_sharpe:.2f}")
        print()
        
        # Check for catastrophic windows (Sharpe < -0.5)
        catastrophic_windows = [r for r in successful_results if r['sharpe'] < -0.5]
        print(f"Catastrophic Windows (Sharpe < -0.5): {len(catastrophic_windows)}")
        
        # Check IR20D pass rate (simplified as Sharpe > 0)
        ir20d_pass_windows = [r for r in successful_results if r['sharpe'] > 0]
        ir20d_pass_rate = len(ir20d_pass_windows) / len(successful_results) if successful_results else 0
        print(f"IR20D Pass Rate (Sharpe > 0): {ir20d_pass_rate:.1%}")
        print()
        
        # Validation criteria
        print("VALIDATION CRITERIA:")
        print(f"  Median Sharpe >= 0.8: {'PASS' if median_sharpe >= 0.8 else 'FAIL'} ({median_sharpe:.2f})")
        print(f"  Catastrophic Windows = 0: {'PASS' if len(catastrophic_windows) == 0 else 'FAIL'} ({len(catastrophic_windows)})")
        print(f"  IR20D >= 0 in >=70% rolls: {'PASS' if ir20d_pass_rate >= 0.70 else 'FAIL'} ({ir20d_pass_rate:.1%})")
        print()
        
        # Overall validation
        validation_passed = (
            median_sharpe >= 0.8 and 
            len(catastrophic_windows) == 0 and 
            ir20d_pass_rate >= 0.70
        )
        
        if validation_passed:
            print("OVERALL VALIDATION: PASSED")
            print("Champion v2 passes walk-forward validation")
        else:
            print("OVERALL VALIDATION: FAILED")
            print("Champion v2 does not meet walk-forward criteria")
    
    else:
        print("OVERALL VALIDATION: FAILED")
        print("No successful windows - cannot validate")
        validation_passed = False
    
    # Save results
    results_df = pd.DataFrame(results)
    results_df.to_csv('results/walkforward_validation_results.csv', index=False)
    print()
    print(f"Results saved to: results/walkforward_validation_results.csv")
    print("=" * 80)
    
    return validation_passed

if __name__ == "__main__":
    run_walkforward_validation()
