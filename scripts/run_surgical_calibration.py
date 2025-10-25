#!/usr/bin/env python3
"""
Surgical Calibration Script: Fix baseline to achieve realistic Sharpe ~1.5-2.0
Implements leak audit and sanity checks to identify calibration issues
"""

import json
import pandas as pd
import numpy as np
from pathlib import Path
import argparse
from datetime import datetime
import subprocess
import sys

def run_calibrated_baseline(config_path, start_date="2023-08-14", end_date="2025-10-21"):
    """Run the calibrated baseline backtest"""
    
    print("=" * 80)
    print("SURGICAL CALIBRATION BASELINE")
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
        '--no-guards'  # Baseline only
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

def leak_audit(results):
    """Run leak audit to identify calibration issues"""
    
    if not results:
        return None
    
    metrics = {
        'total_return': results.get('total_return', 0),
        'annualized_return': results.get('annualized_return', 0),
        'volatility': results.get('volatility', 0),
        'sharpe_ratio': results.get('sharpe_ratio', 0),
        'max_drawdown': results.get('max_drawdown', 0),
        'total_days': results.get('total_days', 0),
        'positive_days': results.get('positive_days', 0)
    }
    
    print("CALIBRATED BASELINE RESULTS:")
    print("-" * 60)
    print(f"Total Return:     {metrics['total_return']:.2%}")
    print(f"Annualized Return: {metrics['annualized_return']:.2%}")
    print(f"Volatility:       {metrics['volatility']:.2%}")
    print(f"Sharpe Ratio:     {metrics['sharpe_ratio']:.3f}")
    print(f"Max Drawdown:     {metrics['max_drawdown']:.2%}")
    print(f"Trading Days:     {metrics['total_days']}")
    print(f"Positive Days:    {metrics['positive_days']}")
    print()
    
    # Sanity tripwires
    print("SANITY TRIPWIRES:")
    print("-" * 60)
    
    unrealistic_vol = metrics['volatility'] > 0.20
    unrealistic_sharpe = metrics['sharpe_ratio'] > 3.0
    unrealistic_arr = metrics['annualized_return'] > 0.50
    
    print(f"Realized Vol > 20%: {'FAIL' if unrealistic_vol else 'PASS'} ({metrics['volatility']:.2%})")
    print(f"Sharpe > 3.0:       {'FAIL' if unrealistic_sharpe else 'PASS'} ({metrics['sharpe_ratio']:.3f})")
    print(f"ARR > 50%:          {'FAIL' if unrealistic_arr else 'PASS'} ({metrics['annualized_return']:.2%})")
    print()
    
    # Overall assessment
    if unrealistic_vol or unrealistic_sharpe or unrealistic_arr:
        print("FAIL: UNREALISTIC RESULTS DETECTED")
        print("Need to run leak audit and apply calibration fixes")
        
        # Leak audit recommendations
        print()
        print("LEAK AUDIT RECOMMENDATIONS:")
        print("-" * 60)
        
        if unrealistic_sharpe or unrealistic_arr:
            print("1. Same-day credit: Check weight timestamp vs return timestamp")
            print("2. Entry fills: Verify fill_price < open_{t+1} on gap-up stops")
            print("3. Costs: Check realized bps per trade vs participation")
            print("4. Survivorship: Run sector-neutral RS prefilter")
            print("5. Turnover: Check if annualized turnover > 10-15x")
        
        if unrealistic_vol:
            print("6. Volatility targeting: Check if vol-targeter is centering realized vol")
            print("7. Scaling: Verify scalers aren't binding on benign days")
        
        # Minimal knobs to try
        print()
        print("MINIMAL KNOBS TO TRY (in order):")
        print("-" * 60)
        print("1. Costs: +10 bps RT (30 -> 40 bps)")
        print("2. Vol target: 0.13 -> 0.12 if realized > 15%")
        print("3. Turnover: epsilon 50 -> 75 bps, min_hold_days 5 -> 7")
        print("4. Participation cap: reduce notional to keep <= 10% p95")
        
        return False
    else:
        print("PASS: REALISTIC RESULTS")
        print("Baseline is properly calibrated")
        return True

def analyze_calibration(results):
    """Analyze calibration results"""
    
    if not results:
        return None
    
    metrics = {
        'total_return': results.get('total_return', 0),
        'annualized_return': results.get('annualized_return', 0),
        'volatility': results.get('volatility', 0),
        'sharpe_ratio': results.get('sharpe_ratio', 0),
        'max_drawdown': results.get('max_drawdown', 0),
        'total_days': results.get('total_days', 0),
        'positive_days': results.get('positive_days', 0)
    }
    
    # Expected ranges after calibration
    expected_vol_range = (0.12, 0.15)  # 12-15%
    expected_sharpe_range = (1.5, 2.0)  # 1.5-2.0
    expected_arr_range = (0.18, 0.25)  # 18-25%
    expected_maxdd_range = (-0.18, -0.10)  # -18% to -10%
    
    print("CALIBRATION ANALYSIS:")
    print("-" * 60)
    
    # Check if results are within expected ranges
    vol_ok = expected_vol_range[0] <= metrics['volatility'] <= expected_vol_range[1]
    sharpe_ok = expected_sharpe_range[0] <= metrics['sharpe_ratio'] <= expected_sharpe_range[1]
    arr_ok = expected_arr_range[0] <= metrics['annualized_return'] <= expected_arr_range[1]
    maxdd_ok = expected_maxdd_range[0] <= metrics['max_drawdown'] <= expected_maxdd_range[1]
    
    print(f"Volatility 12-15%: {'PASS' if vol_ok else 'FAIL'} ({metrics['volatility']:.2%})")
    print(f"Sharpe 1.5-2.0:   {'PASS' if sharpe_ok else 'FAIL'} ({metrics['sharpe_ratio']:.3f})")
    print(f"ARR 18-25%:       {'PASS' if arr_ok else 'FAIL'} ({metrics['annualized_return']:.2%})")
    print(f"MaxDD -18% to -10%: {'PASS' if maxdd_ok else 'FAIL'} ({metrics['max_drawdown']:.2%})")
    print()
    
    # Overall calibration status
    all_ok = vol_ok and sharpe_ok and arr_ok and maxdd_ok
    
    if all_ok:
        print("SUCCESS: BASELINE PROPERLY CALIBRATED")
        print("Ready to proceed with guardrail parity test")
    else:
        print("PARTIAL: BASELINE NEEDS FINE-TUNING")
        print("Some metrics outside expected ranges")
    
    return {
        'metrics': metrics,
        'expected_ranges': {
            'volatility': expected_vol_range,
            'sharpe': expected_sharpe_range,
            'arr': expected_arr_range,
            'maxdd': expected_maxdd_range
        },
        'calibration_status': {
            'vol_ok': vol_ok,
            'sharpe_ok': sharpe_ok,
            'arr_ok': arr_ok,
            'maxdd_ok': maxdd_ok,
            'all_ok': all_ok
        }
    }

def main():
    parser = argparse.ArgumentParser(description='Surgical Calibration Baseline')
    parser.add_argument('--config', default='config/champion_v2_calibrated_baseline.yaml',
                       help='Calibrated baseline configuration file')
    parser.add_argument('--start-date', default='2023-08-14',
                       help='Start date (YYYY-MM-DD)')
    parser.add_argument('--end-date', default='2025-10-21',
                       help='End date (YYYY-MM-DD)')
    parser.add_argument('--output-dir', default='results',
                       help='Output directory for results')
    
    args = parser.parse_args()
    
    try:
        # Run calibrated baseline
        results, results_file = run_calibrated_baseline(args.config, args.start_date, args.end_date)
        
        if not results:
            print("Failed to run calibrated baseline")
            return 1
        
        # Run leak audit
        audit_passed = leak_audit(results)
        
        if not audit_passed:
            print("Leak audit failed - need calibration fixes")
            return 1
        
        # Analyze calibration
        analysis = analyze_calibration(results)
        
        if not analysis:
            print("Failed to analyze calibration")
            return 1
        
        # Save analysis
        output_file = f"{args.output_dir}/calibrated_baseline_analysis_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        with open(output_file, 'w') as f:
            json.dump({
                'analysis': analysis,
                'results_file': str(results_file),
                'timestamp': datetime.now().isoformat()
            }, f, indent=2, default=str)
        
        print(f"\nAnalysis saved to: {output_file}")
        
        return 0 if analysis['calibration_status']['all_ok'] else 1
        
    except Exception as e:
        print(f"Error: {e}")
        return 1

if __name__ == "__main__":
    exit(main())
