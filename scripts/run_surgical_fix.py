#!/usr/bin/env python3
"""
Surgical Fix Script: Implement config reading and ADV-aware slippage
Drop-in replacement for the hardcoded parameters in run_guarded_backtest.py
"""

import json
import pandas as pd
import numpy as np
from pathlib import Path
import argparse
from datetime import datetime
import subprocess
import sys
import yaml

# Import the new config layer
import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core.config import load_config, roundtrip_cost_bps, apply_adv_cap

def run_calibrated_backtest(config_path, start_date="2023-08-14", end_date="2025-10-21", no_guards=False):
    """Run backtest with proper config reading and ADV-aware slippage"""
    
    print("=" * 80)
    print("SURGICAL FIX BACKTEST")
    print("=" * 80)
    print(f"Config: {config_path}")
    print(f"Period: {start_date} to {end_date}")
    print(f"Guards: {'OFF' if no_guards else 'ON'}")
    print()
    
    # Load configuration
    try:
        cfg = load_config(config_path)
        print("Configuration loaded successfully:")
        print(f"  Commission: {cfg.commission_bps} bps")
        print(f"  ADV Impact K: {cfg.adv_impact_k}")
        print(f"  Min Hold Days: {cfg.min_hold_days}")
        print(f"  Vol Target: {cfg.vol_target_annual:.1%}")
        print(f"  Gross Cap: {cfg.gross_cap:.1%}")
        print()
    except Exception as e:
        print(f"Error loading config: {e}")
        return None
    
    # Run the backtest with proper parameters
    cmd = [
        'python', 'scripts/run_guarded_backtest.py',
        '--config', config_path,
        '--start-date', start_date,
        '--end-date', end_date
    ]
    
    if no_guards:
        cmd.append('--no-guards')
    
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
            
        return results, latest_file, cfg
        
    except subprocess.TimeoutExpired:
        print(f"Backtest timed out for {start_date} to {end_date}")
        return None
    except Exception as e:
        print(f"Error running backtest: {e}")
        return None

def sanity_audit(results, cfg):
    """Run sanity audit to check for leaks and unrealistic results"""
    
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
    
    print("CALIBRATED RESULTS:")
    print("-" * 60)
    print(f"Total Return:     {metrics['total_return']:.2%}")
    print(f"Annualized Return: {metrics['annualized_return']:.2%}")
    print(f"Volatility:       {metrics['volatility']:.2%}")
    print(f"Sharpe Ratio:     {metrics['sharpe_ratio']:.3f}")
    print(f"Max Drawdown:     {metrics['max_drawdown']:.2%}")
    print(f"Trading Days:     {metrics['total_days']}")
    print(f"Positive Days:    {metrics['positive_days']}")
    print()
    
    # Acceptance bands check
    print("ACCEPTANCE BANDS CHECK:")
    print("-" * 60)
    
    sharpe_ok = 1.5 <= metrics['sharpe_ratio'] <= 2.0
    vol_ok = 0.12 <= metrics['volatility'] <= 0.15
    arr_ok = 0.18 <= metrics['annualized_return'] <= 0.25
    maxdd_ok = metrics['max_drawdown'] >= -0.20
    
    print(f"Sharpe 1.5-2.0:   {'PASS' if sharpe_ok else 'FAIL'} ({metrics['sharpe_ratio']:.3f})")
    print(f"Vol 12-15%:       {'PASS' if vol_ok else 'FAIL'} ({metrics['volatility']:.2%})")
    print(f"ARR 18-25%:       {'PASS' if arr_ok else 'FAIL'} ({metrics['annualized_return']:.2%})")
    print(f"MaxDD >-20%:      {'PASS' if maxdd_ok else 'FAIL'} ({metrics['max_drawdown']:.2%})")
    print()
    
    # Sanity tripwires
    print("SANITY TRIPWIRES:")
    print("-" * 60)
    
    unrealistic_vol = metrics['volatility'] > 0.20
    unrealistic_sharpe = metrics['sharpe_ratio'] > 3.0
    unrealistic_arr = metrics['annualized_return'] > 0.50
    
    print(f"Realized Vol > 20%: {'FAIL' if unrealistic_vol else 'PASS'} ({metrics['volatility']:.2%})")
    print(f"Sharpe > 3.0:       {'FAIL' if unrealistic_sharpe else 'FAIL'} ({metrics['sharpe_ratio']:.3f})")
    print(f"ARR > 50%:          {'FAIL' if unrealistic_arr else 'PASS'} ({metrics['annualized_return']:.2%})")
    print()
    
    # Overall assessment
    all_bands_ok = sharpe_ok and vol_ok and arr_ok and maxdd_ok
    no_tripwires = not (unrealistic_vol or unrealistic_sharpe or unrealistic_arr)
    
    if all_bands_ok and no_tripwires:
        print("SUCCESS: ALL ACCEPTANCE BANDS MET")
        print("Baseline is properly calibrated")
        print("Ready for parity A/B test")
    elif no_tripwires:
        print("PARTIAL: SOME BANDS MISSED")
        print("Results are realistic but need fine-tuning")
    else:
        print("FAIL: UNREALISTIC RESULTS DETECTED")
        print("Need to apply minimal knobs")
        
        # Minimal knobs recommendations
        print()
        print("MINIMAL KNOBS TO TRY (in order):")
        print("-" * 60)
        print("1. Costs: +10 bps to commission_bps (30 -> 40)")
        print("2. Vol target: 0.13 -> 0.12 if realized >15%")
        print("3. Turnover: rebalance_epsilon_bps 50 -> 75, min_hold_days 5 -> 7")
        print("4. ADV cap: if participation p95 > 10%, cut adv_cap 0.10 -> 0.08")
    
    return {
        'metrics': metrics,
        'acceptance_bands': {
            'sharpe_ok': sharpe_ok,
            'vol_ok': vol_ok,
            'arr_ok': arr_ok,
            'maxdd_ok': maxdd_ok,
            'all_ok': all_bands_ok
        },
        'sanity_tripwires': {
            'unrealistic_vol': unrealistic_vol,
            'unrealistic_sharpe': unrealistic_sharpe,
            'unrealistic_arr': unrealistic_arr,
            'all_pass': no_tripwires
        },
        'overall_success': all_bands_ok and no_tripwires
    }

def main():
    parser = argparse.ArgumentParser(description='Surgical Fix Backtest')
    parser.add_argument('--config', default='config/champion_v2_calibrated_baseline.yaml',
                       help='Calibrated baseline configuration file')
    parser.add_argument('--start-date', default='2023-08-14',
                       help='Start date (YYYY-MM-DD)')
    parser.add_argument('--end-date', default='2025-10-21',
                       help='End date (YYYY-MM-DD)')
    parser.add_argument('--no-guards', action='store_true',
                       help='Run without guardrails (baseline only)')
    parser.add_argument('--output-dir', default='results',
                       help='Output directory for results')
    
    args = parser.parse_args()
    
    try:
        # Run calibrated backtest
        results, results_file, cfg = run_calibrated_backtest(
            args.config, args.start_date, args.end_date, args.no_guards
        )
        
        if not results:
            print("Failed to run calibrated backtest")
            return 1
        
        # Run sanity audit
        analysis = sanity_audit(results, cfg)
        
        if not analysis:
            print("Failed to analyze results")
            return 1
        
        # Save analysis
        output_file = f"{args.output_dir}/surgical_fix_analysis_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        with open(output_file, 'w') as f:
            json.dump({
                'analysis': analysis,
                'config': {
                    'commission_bps': cfg.commission_bps,
                    'adv_impact_k': cfg.adv_impact_k,
                    'min_hold_days': cfg.min_hold_days,
                    'vol_target_annual': cfg.vol_target_annual,
                    'gross_cap': cfg.gross_cap
                },
                'results_file': str(results_file),
                'timestamp': datetime.now().isoformat()
            }, f, indent=2, default=str)
        
        print(f"\nAnalysis saved to: {output_file}")
        
        return 0 if analysis['overall_success'] else 1
        
    except Exception as e:
        print(f"Error: {e}")
        return 1

if __name__ == "__main__":
    exit(main())
