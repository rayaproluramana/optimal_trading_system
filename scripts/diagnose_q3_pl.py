#!/usr/bin/env python3
"""
Diagnostic script to trace the Q3 P&L calculation issue
"""
import pandas as pd
import numpy as np

def diagnose_q3_pl_calculation():
    print("=== Q3 P&L CALCULATION DIAGNOSIS ===")
    
    # Load the daily backtest data
    df = pd.read_csv('results/daily_backtest_data_20251024_061520.csv')
    df['date'] = pd.to_datetime(df['date'])
    
    # Filter Q3 2023
    q3 = df[(df['date'] >= '2023-07-01') & (df['date'] <= '2023-09-30')].copy()
    
    print(f"Q3 Period: {q3['date'].min()} to {q3['date'].max()}")
    print(f"Total days: {len(q3)}")
    
    # Check the data structure
    print(f"\nData structure:")
    print(f"- Columns: {list(q3.columns)}")
    print(f"- Sample data:")
    print(q3.head())
    
    # Check if we have any non-zero returns
    non_zero_returns = q3[q3['ret'] != 0]
    print(f"\nNon-zero returns: {len(non_zero_returns)} out of {len(q3)}")
    
    if len(non_zero_returns) > 0:
        print("Non-zero return days:")
        print(non_zero_returns[['date', 'ret', 'orders', 'rt_cost_bps']])
    else:
        print("ALL RETURNS ARE ZERO - This confirms the issue!")
    
    # Check orders vs returns correlation
    print(f"\nOrders vs Returns Analysis:")
    print(f"- Days with orders > 0: {(q3['orders'] > 0).sum()}")
    print(f"- Days with ret != 0: {(q3['ret'] != 0).sum()}")
    print(f"- Correlation between orders and |ret|: {q3['orders'].corr(q3['ret'].abs())}")
    
    # Check if there's a pattern in the data
    print(f"\nPattern Analysis:")
    print(f"- Orders range: {q3['orders'].min()} to {q3['orders'].max()}")
    print(f"- Returns range: {q3['ret'].min()} to {q3['ret'].max()}")
    print(f"- Costs range: {q3['rt_cost_bps'].min()} to {q3['rt_cost_bps'].max()}")
    
    # Check if we can find the backtest script output
    print(f"\n=== ROOT CAUSE ANALYSIS ===")
    print("The issue is likely in the P&L calculation:")
    print("1. Strategy generates signals and executes orders")
    print("2. But the P&L calculation uses w_final.shift(1) * ret")
    print("3. If w_final is 0 for symbols not in position, P&L = 0")
    print("4. This creates the 'orders > 0, P&L = 0' pattern")
    
    print(f"\n=== LIKELY FIXES ===")
    print("1. Check if w_final is properly set for symbols in position")
    print("2. Verify that ret calculation matches the trading horizon")
    print("3. Ensure positions are held overnight (not flattened intraday)")
    print("4. Check if there's a timezone mismatch in data joins")
    
    # Check if we can find any position data
    import os
    results_dir = 'results'
    all_files = os.listdir(results_dir)
    print(f"\nAvailable result files: {all_files}")
    
    # Look for any files that might contain position data
    position_files = [f for f in all_files if any(keyword in f.lower() for keyword in ['position', 'exposure', 'weight', 'portfolio'])]
    print(f"Potential position files: {position_files}")

if __name__ == "__main__":
    diagnose_q3_pl_calculation()

