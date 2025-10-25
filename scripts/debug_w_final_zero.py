#!/usr/bin/env python3
"""
Debug script to investigate why w_final is zero when orders are generated
for specific days: 2023-09-18, 2023-09-22, 2023-09-26
"""

import pandas as pd
import numpy as np
import argparse
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def debug_w_final_zero():
    """Debug why w_final is zero when orders are generated"""
    
    # Load the latest daily CSV to see the pattern
    try:
        df = pd.read_csv("results/daily_backtest_data_20251024_093004.csv")
        df['date'] = pd.to_datetime(df['date'])
        logger.info(f"Loaded daily CSV with {len(df)} rows")
    except FileNotFoundError:
        logger.error("Daily CSV not found. Run backtest first.")
        return
    
    # Focus on the problematic days
    problem_dates = ['2023-09-18', '2023-09-22', '2023-09-26']
    problem_df = df[df['date'].isin(problem_dates)].copy()
    
    print("=== DEBUGGING w_final = 0 WHEN orders > 0 ===")
    print(f"Problem dates: {problem_dates}")
    print(f"Found {len(problem_df)} matching rows")
    
    if len(problem_df) > 0:
        print("\nProblem days data:")
        for _, row in problem_df.iterrows():
            print(f"Date: {row['date'].strftime('%Y-%m-%d')}")
            print(f"  Orders: {row['orders']}")
            print(f"  Return: {row['ret']:.6f}")
            print(f"  RT Cost: {row['rt_cost_bps']:.1f} bps")
            print()
    
    # Check the broader Q3 pattern
    q3_df = df[(df['date'] >= '2023-07-01') & (df['date'] <= '2023-09-30')].copy()
    print(f"\n=== Q3 2023 PATTERN ===")
    print(f"Total Q3 days: {len(q3_df)}")
    print(f"Days with orders > 0: {len(q3_df[q3_df['orders'] > 0])}")
    print(f"Days with ret != 0: {len(q3_df[q3_df['ret'] != 0])}")
    print(f"Days with both orders > 0 AND ret = 0: {len(q3_df[(q3_df['orders'] > 0) & (q3_df['ret'] == 0)])}")
    
    # Show the pattern
    print(f"\nQ3 days with orders but zero returns:")
    problem_q3 = q3_df[(q3_df['orders'] > 0) & (q3_df['ret'] == 0)]
    for _, row in problem_q3.iterrows():
        print(f"  {row['date'].strftime('%Y-%m-%d')}: orders={row['orders']}, ret={row['ret']:.6f}")
    
    print(f"\n=== ROOT CAUSE ANALYSIS ===")
    print("The issue is:")
    print("1. Signals are generated (orders > 0)")
    print("2. But w_final (final weights) = 0")
    print("3. So P&L = w_final * ret = 0 * ret = 0")
    print("\nThis suggests:")
    print("- Position state machine is not setting w_final properly")
    print("- Or w_target is 0 despite signals")
    print("- Or w_post_caps is 0 due to caps")
    print("- Or scale_capped is 0 due to vol targeting")
    
    print(f"\n=== NEXT STEPS ===")
    print("1. Check the position state machine logic in apply_drop_in_patches")
    print("2. Verify w_target is being set when signals exist")
    print("3. Check if caps are zeroing out positions")
    print("4. Verify vol targeting isn't scaling everything to 0")

if __name__ == "__main__":
    debug_w_final_zero()

