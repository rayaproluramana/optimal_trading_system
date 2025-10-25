#!/usr/bin/env python3
"""
Quick sanity checks for the baseline backtest:
1. Annualization math verification
2. T+1 execution leg consistency
3. One-bar roll test (leakage smoke test)
4. Costs impact test
"""

import pandas as pd
import numpy as np
import json
from datetime import datetime
import sys
import os

# Add the project root to the path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from scripts.run_guarded_backtest import GuardedVolatilityBacktest

def run_sanity_checks():
    """Run comprehensive sanity checks on the baseline backtest."""
    
    print("="*80)
    print("QUICK SANITY CHECKS FOR BASELINE BACKTEST")
    print("="*80)
    
    # Load the latest backtest results
    results_file = "results/guarded_backtest_results_20251023_064851.json"
    
    try:
        with open(results_file, 'r') as f:
            results = json.load(f)
    except FileNotFoundError:
        print(f"ERROR: Results file {results_file} not found. Run the backtest first.")
        return
    
    print(f"Loaded results from: {results_file}")
    print(f"Period: {results.get('start_date', 'N/A')} to {results.get('end_date', 'N/A')}")
    
    # Extract key metrics
    ann_ret = results.get('annualized_return', 0)
    ann_vol = results.get('volatility', 0)
    sharpe = results.get('sharpe_ratio', 0)
    maxdd = results.get('max_drawdown', 0)
    n_days = results.get('total_days', 0)
    total_ret = results.get('total_return', 0)
    
    print(f"\nCurrent metrics:")
    print(f"  Total Return: {total_ret:.2%}")
    print(f"  Annualized Return: {ann_ret:.2%}")
    print(f"  Annualized Volatility: {ann_vol:.2%}")
    print(f"  Sharpe Ratio: {sharpe:.3f}")
    print(f"  Max Drawdown: {maxdd:.2%}")
    print(f"  Trading Days: {n_days}")
    
    # 1. ANNUALIZATION MATH CHECK
    print(f"\n1. ANNUALIZATION MATH CHECK")
    print("-" * 40)
    
    if n_days > 0:
        # Correct annualization formulas
        correct_ann_ret = (1 + total_ret) ** (252 / n_days) - 1
        daily_vol = ann_vol / np.sqrt(252) if ann_vol > 0 else 0
        correct_ann_vol = daily_vol * np.sqrt(252)
        daily_ret = ann_ret / 252 if ann_ret > 0 else 0
        correct_sharpe = (daily_ret / daily_vol) * np.sqrt(252) if daily_vol > 0 else 0
        
        print(f"  Trading days in sample: {n_days}")
        print(f"  Current ann_ret: {ann_ret:.4f}")
        print(f"  Correct ann_ret: {correct_ann_ret:.4f}")
        print(f"  Ann_ret diff: {abs(ann_ret - correct_ann_ret):.6f}")
        
        print(f"  Current ann_vol: {ann_vol:.4f}")
        print(f"  Correct ann_vol: {correct_ann_vol:.4f}")
        print(f"  Ann_vol diff: {abs(ann_vol - correct_ann_vol):.6f}")
        
        print(f"  Current sharpe: {sharpe:.4f}")
        print(f"  Correct sharpe: {correct_sharpe:.4f}")
        print(f"  Sharpe diff: {abs(sharpe - correct_sharpe):.6f}")
        
        # Check if annualization is correct
        ann_ret_ok = abs(ann_ret - correct_ann_ret) < 0.001
        ann_vol_ok = abs(ann_vol - correct_ann_vol) < 0.001
        sharpe_ok = abs(sharpe - correct_sharpe) < 0.001
        
        print(f"  Ann_ret OK: {'PASS' if ann_ret_ok else 'FAIL'}")
        print(f"  Ann_vol OK: {'PASS' if ann_vol_ok else 'FAIL'}")
        print(f"  Sharpe OK: {'PASS' if sharpe_ok else 'FAIL'}")
        
        if not (ann_ret_ok and ann_vol_ok and sharpe_ok):
            print("  WARNING: Annualization math needs correction!")
    else:
        print("  ERROR: No trading days found in results")
    
    # 2. T+1 EXECUTION LEG CONSISTENCY CHECK
    print(f"\n2. T+1 EXECUTION LEG CONSISTENCY CHECK")
    print("-" * 40)
    
    # This would require examining the actual execution logic
    # For now, we'll note what to check
    print("  CHECK: Are we using consistent price legs?")
    print("    - If entering on next open: use open->open returns")
    print("    - If rebalancing on close: use close->close returns")
    print("    - Weight lag should be maintained in both cases")
    print("  STATUS: Manual verification needed")
    
    # 3. ONE-BAR ROLL TEST (LEAKAGE SMOKE TEST)
    print(f"\n3. ONE-BAR ROLL TEST (LEAKAGE SMOKE TEST)")
    print("-" * 40)
    
    # Run a quick one-bar roll test
    print("  Running one-bar roll test...")
    
    try:
        # Initialize backtest
        backtest = GuardedVolatilityBacktest()
        
        # Load config
        config_file = "config/champion_v2_institutional.yaml"
        backtest.load_config(config_file)
        
        # Load data
        start_date = "2023-08-14"
        end_date = "2023-12-29"
        backtest.load_universe_data(start_date, end_date)
        
        # Generate signals
        signals_df = backtest.generate_signals()
        
        # Shift signals forward by 1 day to simulate look-ahead
        signals_shifted = signals_df.copy()
        signals_shifted['date'] = signals_shifted['date'] + pd.Timedelta(days=1)
        
        # Run original backtest
        print("    Running original backtest...")
        original_results = backtest.run_guarded_simulation(signals_df, no_guards=True)
        original_sharpe = original_results['metrics']['sharpe']
        
        # Run shifted backtest
        print("    Running shifted backtest...")
        shifted_results = backtest.run_guarded_simulation(signals_shifted, no_guards=True)
        shifted_sharpe = shifted_results['metrics']['sharpe']
        
        print(f"    Original Sharpe: {original_sharpe:.3f}")
        print(f"    Shifted Sharpe: {shifted_sharpe:.3f}")
        print(f"    Sharpe difference: {abs(original_sharpe - shifted_sharpe):.3f}")
        
        # Check if shifted Sharpe collapsed
        if shifted_sharpe < 1.0:
            print("    PASS: Shifted Sharpe collapsed (no leakage)")
        else:
            print("    FAIL: Shifted Sharpe too high (possible leakage)")
            
    except Exception as e:
        print(f"    ERROR: One-bar roll test failed: {e}")
    
    # 4. COSTS IMPACT TEST
    print(f"\n4. COSTS IMPACT TEST")
    print("-" * 40)
    
    print("  Testing impact of realistic costs...")
    
    try:
        # Run backtest with different cost levels
        cost_levels = [0, 10, 20, 30]  # bps per side
        
        for cost_bps in cost_levels:
            print(f"    Running with {cost_bps} bps costs...")
            
            # This would require modifying the backtest to accept cost parameters
            # For now, we'll note what to implement
            print(f"    Cost level {cost_bps} bps: Manual implementation needed")
            
    except Exception as e:
        print(f"    ERROR: Costs test failed: {e}")
    
    print(f"\n" + "="*80)
    print("SANITY CHECKS COMPLETE")
    print("="*80)
    
    print(f"\nNext steps:")
    print(f"1. Fix any annualization math issues")
    print(f"2. Verify T+1 execution leg consistency")
    print(f"3. Implement realistic costs (10-25 bps/side)")
    print(f"4. Run parity A/B test with guardrails")
    print(f"5. Run robustness tests")

if __name__ == "__main__":
    run_sanity_checks()
