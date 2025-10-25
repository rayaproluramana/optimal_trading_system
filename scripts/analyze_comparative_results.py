#!/usr/bin/env python3
"""
Comparative Analysis Script for NIFTY 50 vs NIFTY 200 Backtests
"""

import pandas as pd
import numpy as np
from pathlib import Path
import json

def analyze_comparative_results():
    """Analyze the backtest results and create comparison."""
    
    results_dir = Path("results/comparative_backtests")
    
    # Find the latest result files
    nifty50_files = list(results_dir.glob("nifty50_backtest_summary_*.csv"))
    nifty200_files = list(results_dir.glob("nifty200_backtest_summary_*.csv"))
    
    if not nifty50_files or not nifty200_files:
        print("No backtest results found!")
        return
    
    # Load the latest results
    nifty50_df = pd.read_csv(nifty50_files[-1])
    nifty200_df = pd.read_csv(nifty200_files[-1])
    
    print("="*80)
    print("NIFTY 50 vs NIFTY 200 COMPARATIVE ANALYSIS")
    print("="*80)
    
    # Create comparison
    comparison_data = []
    
    for _, nifty50_row in nifty50_df.iterrows():
        period = nifty50_row['Period']
        nifty200_row = nifty200_df[nifty200_df['Period'] == period]
        
        if len(nifty200_row) > 0:
            nifty200_row = nifty200_row.iloc[0]
            
            comparison_data.append({
                'Period': period,
                'NIFTY50_Return': nifty50_row['Mean_Return_5D'],
                'NIFTY200_Return': nifty200_row['Mean_Return_5D'],
                'Return_Diff': nifty200_row['Mean_Return_5D'] - nifty50_row['Mean_Return_5D'],
                'NIFTY50_Sharpe': nifty50_row['Sharpe_Ratio_5D'],
                'NIFTY200_Sharpe': nifty200_row['Sharpe_Ratio_5D'],
                'Sharpe_Diff': nifty200_row['Sharpe_Ratio_5D'] - nifty50_row['Sharpe_Ratio_5D'],
                'NIFTY50_HitRate': nifty50_row['Hit_Rate_5D'],
                'NIFTY200_HitRate': nifty200_row['Hit_Rate_5D'],
                'HitRate_Diff': nifty200_row['Hit_Rate_5D'] - nifty50_row['Hit_Rate_5D'],
                'NIFTY50_Signals': nifty50_row['Total_Signals'],
                'NIFTY200_Signals': nifty200_row['Total_Signals']
            })
    
    comparison_df = pd.DataFrame(comparison_data)
    
    print("\nDETAILED COMPARISON:")
    print("-" * 80)
    print(comparison_df.to_string(index=False, float_format='%.4f'))
    
    # Summary statistics
    print("\nSUMMARY STATISTICS:")
    print("-" * 80)
    
    # Calculate summary stats
    summary_stats = {
        'avg_return_diff': float(comparison_df['Return_Diff'].mean()),
        'avg_sharpe_diff': float(comparison_df['Sharpe_Diff'].mean()),
        'avg_hitrate_diff': float(comparison_df['HitRate_Diff'].mean()),
        'nifty50_wins': int((comparison_df['Sharpe_Diff'] < 0).sum()),
        'nifty200_wins': int((comparison_df['Sharpe_Diff'] > 0).sum()),
        'total_periods': int(len(comparison_df))
    }
    
    for key, value in summary_stats.items():
        print(f"{key}: {value}")
    
    # Key insights
    print("\nKEY INSIGHTS:")
    print("-" * 80)
    
    # Bull market performance
    bull_period = comparison_df[comparison_df['Period'] == '2020-2021_Bull']
    if len(bull_period) > 0:
        bull = bull_period.iloc[0]
        print(f"BULL MARKET (2020-2021):")
        print(f"  NIFTY 50: {bull['NIFTY50_Return']:.1%} return, {bull['NIFTY50_HitRate']:.1%} hit rate")
        print(f"  NIFTY 200: {bull['NIFTY200_Return']:.1%} return, {bull['NIFTY200_HitRate']:.1%} hit rate")
        print(f"  Winner: {'NIFTY 50' if bull['Sharpe_Diff'] < 0 else 'NIFTY 200'}")
    
    # Full period performance
    full_period = comparison_df[comparison_df['Period'] == '2020-2024_Full']
    if len(full_period) > 0:
        full = full_period.iloc[0]
        print(f"\nFULL PERIOD (2020-2024):")
        print(f"  NIFTY 50: {full['NIFTY50_Return']:.1%} return, {full['NIFTY50_HitRate']:.1%} hit rate")
        print(f"  NIFTY 200: {full['NIFTY200_Return']:.1%} return, {full['NIFTY200_HitRate']:.1%} hit rate")
        print(f"  Winner: {'NIFTY 50' if full['Sharpe_Diff'] < 0 else 'NIFTY 200'}")
    
    # Signal generation comparison
    print(f"\nSIGNAL GENERATION:")
    print(f"  NIFTY 50: {nifty50_df['Total_Signals'].sum():,} total signals")
    print(f"  NIFTY 200: {nifty200_df['Total_Signals'].sum():,} total signals")
    print(f"  NIFTY 200 generates {nifty200_df['Total_Signals'].sum() / nifty50_df['Total_Signals'].sum():.1f}x more signals")
    
    # Risk-return analysis
    print(f"\nRISK-RETURN ANALYSIS:")
    nifty50_vol = nifty50_df['Mean_Return_5D'].std()
    nifty200_vol = nifty200_df['Mean_Return_5D'].std()
    print(f"  NIFTY 50 volatility: {nifty50_vol:.4f}")
    print(f"  NIFTY 200 volatility: {nifty200_vol:.4f}")
    
    # Save comparison
    timestamp = pd.Timestamp.now().strftime("%Y%m%d_%H%M%S")
    comparison_file = results_dir / f"nifty50_vs_nifty200_comparison_{timestamp}.csv"
    comparison_df.to_csv(comparison_file, index=False)
    
    summary_file = results_dir / f"comparative_summary_{timestamp}.json"
    with open(summary_file, 'w') as f:
        json.dump(summary_stats, f, indent=2)
    
    print(f"\nResults saved:")
    print(f"  Comparison: {comparison_file}")
    print(f"  Summary: {summary_file}")
    
    return comparison_df, summary_stats

if __name__ == "__main__":
    analyze_comparative_results()
