#!/usr/bin/env python3
"""
Extract Current Trading Signals
===============================

This script extracts the latest trading signals from the backtest output
and creates a clean recommendation report for today.
"""

import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import argparse
import sys
from pathlib import Path

# Add project root to path
sys.path.append(str(Path(__file__).parent.parent))

def extract_latest_signals(csv_path: str, days_back: int = 5) -> pd.DataFrame:
    """
    Extract the latest signals from the daily CSV data.
    """
    df = pd.read_csv(csv_path)
    df['date'] = pd.to_datetime(df['date'])
    
    # Get the latest date
    latest_date = df['date'].max()
    
    # Get signals from the last few days
    start_date = latest_date - timedelta(days=days_back)
    recent_signals = df[df['date'] >= start_date].copy()
    
    return recent_signals

def create_recommendation_report(signals_df: pd.DataFrame) -> str:
    """
    Create a clean recommendation report from the signals data.
    """
    if signals_df.empty:
        return "No recent signals found."
    
    latest_date = signals_df['date'].max()
    
    report = []
    report.append("=" * 80)
    report.append("CHAMPION V2 TRADING RECOMMENDATIONS")
    report.append("=" * 80)
    report.append(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    report.append(f"Latest Signal Date: {latest_date.strftime('%Y-%m-%d')}")
    report.append("")
    
    # Performance summary
    total_return = signals_df['ret'].sum()
    positive_days = (signals_df['ret'] > 0).sum()
    total_days = len(signals_df)
    win_rate = (positive_days / total_days * 100) if total_days > 0 else 0
    
    report.append("RECENT PERFORMANCE SUMMARY:")
    report.append("-" * 40)
    report.append(f"Total Return: {total_return:.2%}")
    report.append(f"Win Rate: {win_rate:.1f}% ({positive_days}/{total_days} days)")
    report.append(f"Average Orders/Day: {signals_df['orders'].mean():.1f}")
    report.append(f"Median Cost: {signals_df['rt_cost_bps'].median():.1f} bps")
    report.append("")
    
    # Daily breakdown
    report.append("DAILY BREAKDOWN:")
    report.append("-" * 40)
    for _, row in signals_df.iterrows():
        date_str = row['date'].strftime('%Y-%m-%d')
        ret_str = f"{row['ret']:+.2%}" if pd.notna(row['ret']) else "N/A"
        orders_str = f"{row['orders']:.0f}" if pd.notna(row['orders']) else "0"
        cost_str = f"{row['rt_cost_bps']:.0f}" if pd.notna(row['rt_cost_bps']) else "0"
        
        report.append(f"{date_str}: {ret_str} | Orders: {orders_str} | Cost: {cost_str} bps")
    
    report.append("")
    report.append("SYSTEM STATUS:")
    report.append("-" * 40)
    
    # Check system health
    if total_return > 0:
        report.append("[PASS] System generating positive returns")
    else:
        report.append("[WARN] System showing negative returns")
    
    if win_rate >= 50:
        report.append("[PASS] Good win rate")
    elif win_rate >= 30:
        report.append("[WARN] Moderate win rate")
    else:
        report.append("[FAIL] Low win rate")
    
    avg_orders = signals_df['orders'].mean()
    if avg_orders <= 4:
        report.append("[PASS] Orders/day within target (<=4)")
    else:
        report.append("[WARN] Orders/day above target (>4)")
    
    median_cost = signals_df['rt_cost_bps'].median()
    if median_cost <= 40:
        report.append("[PASS] Costs within target (<=40 bps)")
    else:
        report.append("[WARN] Costs above target (>40 bps)")
    
    report.append("")
    report.append("NOTE: This is a system-generated report based on recent backtest data.")
    report.append("For live trading, ensure proper risk management and position sizing.")
    report.append("=" * 80)
    
    return "\n".join(report)

def main():
    parser = argparse.ArgumentParser(description="Extract current trading signals")
    parser.add_argument("--csv", default="results/daily_backtest_data_20251024_085958.csv", 
                       help="Path to daily backtest CSV")
    parser.add_argument("--days", type=int, default=5, 
                       help="Number of days back to include")
    parser.add_argument("--output", default="results/current_recommendations.txt",
                       help="Output file for recommendations")
    
    args = parser.parse_args()
    
    try:
        # Extract signals
        signals_df = extract_latest_signals(args.csv, args.days)
        
        # Create report
        report = create_recommendation_report(signals_df)
        
        # Save report
        with open(args.output, 'w') as f:
            f.write(report)
        
        print(f"Recommendations saved to: {args.output}")
        print("\n" + report)
        
    except Exception as e:
        print(f"Error generating recommendations: {e}")
        return 1
    
    return 0

if __name__ == "__main__":
    sys.exit(main())
