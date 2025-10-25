#!/usr/bin/env python3
"""
Q3 P&L Diagnostic Checks
========================

Runs the 5 sterile checks to diagnose Q3 zero P&L issue.
"""

import pandas as pd
import numpy as np
import argparse
import sys
from pathlib import Path

def check_q3_eod_exposure(csv_path: str, start_date: str = "2023-07-01", end_date: str = "2023-09-30"):
    """Check EOD exposure - compute daily gross EOD notional and % days flat."""
    print("=== Q3 EOD EXPOSURE CHECK ===")
    
    df = pd.read_csv(csv_path)
    df['date'] = pd.to_datetime(df['date'])
    
    q3_df = df[(df['date'] >= start_date) & (df['date'] <= end_date)].copy()
    
    print(f"Q3 Period: {q3_df['date'].min()} to {q3_df['date'].max()}")
    print(f"Total days: {len(q3_df)}")
    
    # Check for orders vs returns
    days_with_orders = len(q3_df[q3_df['orders'] > 0])
    days_with_returns = len(q3_df[q3_df['ret'] != 0])
    days_flat = len(q3_df[q3_df['ret'] == 0])
    
    print(f"Days with orders: {days_with_orders}/{len(q3_df)} ({days_with_orders/len(q3_df)*100:.1f}%)")
    print(f"Days with returns: {days_with_returns}/{len(q3_df)} ({days_with_returns/len(q3_df)*100:.1f}%)")
    print(f"Days flat (ret=0): {days_flat}/{len(q3_df)} ({days_flat/len(q3_df)*100:.1f}%)")
    
    if days_flat > 0.7 * len(q3_df) and days_with_orders > 0:
        print("🚨 DIAGNOSIS: >70% flat while orders>0 ⇒ intraday positions, close→next close returns")
        print("   Fix: Align horizon (hold overnight or measure open→close with open weights)")
    else:
        print("✅ EOD exposure looks normal")
    
    print()

def check_weight_return_alignment(csv_path: str, start_date: str = "2023-07-01", end_date: str = "2023-09-30"):
    """Check weight/return alignment - ensure returns are forward and weights are as of t."""
    print("=== Q3 WEIGHT/RETURN ALIGNMENT CHECK ===")
    
    df = pd.read_csv(csv_path)
    df['date'] = pd.to_datetime(df['date'])
    
    q3_df = df[(df['date'] >= start_date) & (df['date'] <= end_date)].copy()
    
    # Check return patterns
    non_zero_returns = q3_df[q3_df['ret'] != 0]['ret']
    if len(non_zero_returns) > 0:
        print(f"Non-zero returns: {len(non_zero_returns)}")
        print(f"Return stats: min={non_zero_returns.min():.4f}, max={non_zero_returns.max():.4f}, mean={non_zero_returns.mean():.4f}")
        print(f"Return std: {non_zero_returns.std():.4f}")
    else:
        print("🚨 DIAGNOSIS: All returns are zero")
        print("   Fix: Check if returns are forward (ret[t] = close[t+1]/close[t] - 1)")
        print("   Fix: Verify (symbol, date) join coverage >95%")
    
    print()

def check_corporate_actions():
    """Check corporate actions & calendars."""
    print("=== Q3 CORPORATE ACTIONS CHECK ===")
    print("Manual checks needed:")
    print("1. Confirm price series used for returns equals fill/position price series (split/adj)")
    print("2. Check exchange calendars/timezones on joins")
    print("3. Verify corporate action adjustments are consistent")
    print()

def check_netting_to_zero():
    """Check for netting to zero by design."""
    print("=== Q3 NETTING TO ZERO CHECK ===")
    print("Manual checks needed:")
    print("1. Verify no 'end-of-day sweep to flat' is being triggered by risk logic in Q3")
    print("2. Check if positions are being flattened intraday")
    print("3. Review risk management logic for Q3 period")
    print()

def check_unit_normalization():
    """Check unit normalization."""
    print("=== Q3 UNIT NORMALIZATION CHECK ===")
    print("Manual checks needed:")
    print("1. Ensure P&L normalization denominator matches how weights are expressed (gross vs net)")
    print("2. Check if tiny numbers are being rounded to 0")
    print("3. Verify weight scaling and P&L calculation units")
    print()

def generate_q3_summary_table(csv_path: str, start_date: str = "2023-07-01", end_date: str = "2023-09-30"):
    """Generate Q3 summary table for debugging."""
    print("=== Q3 SUMMARY TABLE ===")
    
    df = pd.read_csv(csv_path)
    df['date'] = pd.to_datetime(df['date'])
    
    q3_df = df[(df['date'] >= start_date) & (df['date'] <= end_date)].copy()
    
    print("date,orders,gross_eod_notional,weights_sum,returns,join_coverage_%")
    for _, row in q3_df.iterrows():
        date_str = row['date'].strftime('%Y-%m-%d')
        orders = row['orders']
        gross_eod_notional = "N/A"  # Would need position data
        weights_sum = "N/A"  # Would need position data
        returns = row['ret']
        join_coverage = "N/A"  # Would need to check joins
        
        print(f"{date_str},{orders},{gross_eod_notional},{weights_sum},{returns},{join_coverage}")
    
    print()

def main():
    parser = argparse.ArgumentParser(description="Q3 P&L Diagnostic Checks")
    parser.add_argument("--csv", default="results/daily_backtest_data_20251024_085520.csv", 
                       help="Path to daily backtest CSV")
    parser.add_argument("--start-date", default="2023-07-01", help="Q3 Start date")
    parser.add_argument("--end-date", default="2023-09-30", help="Q3 End date")
    
    args = parser.parse_args()
    
    print("Q3 P&L DIAGNOSTIC CHECKS")
    print("=" * 50)
    
    # Run all checks
    check_q3_eod_exposure(args.csv, args.start_date, args.end_date)
    check_weight_return_alignment(args.csv, args.start_date, args.end_date)
    check_corporate_actions()
    check_netting_to_zero()
    check_unit_normalization()
    generate_q3_summary_table(args.csv, args.start_date, args.end_date)
    
    print("=== NEXT STEPS ===")
    print("1. Share the per-day table above for detailed analysis")
    print("2. Check backtest script for P&L calculation logic")
    print("3. Verify position tracking vs return calculation alignment")
    print("4. Review corporate action handling")

if __name__ == "__main__":
    main()

