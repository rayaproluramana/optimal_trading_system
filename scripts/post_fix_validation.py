#!/usr/bin/env python3
"""
Post-Fix Validation Analysis
============================

Analyzes the results after implementing volume_multiple and regime_strength fixes.
"""

import pandas as pd
import numpy as np
from pathlib import Path

def analyze_post_fix_results():
    """Analyze the latest signal trace results."""
    
    trace_file = Path("results/comprehensive_signal_trace.csv")
    if not trace_file.exists():
        print("No signal trace file found. Run a backtest first.")
        return
    
    df = pd.read_csv(trace_file)
    
    print("="*60)
    print("POST-FIX VALIDATION ANALYSIS")
    print("="*60)
    print(f"Total signals: {len(df)}")
    print(f"Passed signals: {df['passed_gates'].sum()}")
    print(f"Pass rate: {df['passed_gates'].mean():.1%}")
    print()
    
    # Volume Multiple Analysis
    print("Volume Multiple Stats:")
    print(f"Mean: {df['volume_multiple'].mean():.3f}")
    print(f"95th percentile: {df['volume_multiple'].quantile(0.95):.3f}")
    print(f"Above 1.2: {(df['volume_multiple'] >= 1.2).sum()} ({(df['volume_multiple'] >= 1.2).mean():.1%})")
    print(f"Above 1.5: {(df['volume_multiple'] >= 1.5).sum()} ({(df['volume_multiple'] >= 1.5).mean():.1%})")
    print()
    
    # Regime Strength Analysis
    print("Regime Strength Stats:")
    print(f"Mean: {df['regime_strength'].mean():.3f}")
    print(f"Std: {df['regime_strength'].std():.3f}")
    print(f"Above 0.6: {(df['regime_strength'] > 0.6).sum()} ({(df['regime_strength'] > 0.6).mean():.1%})")
    print()
    
    # Breakout Score Analysis
    print("Breakout Score Stats:")
    print(f"Mean: {df['breakout_up_score'].mean():.3f}")
    print(f"Above 0.4: {(df['breakout_up_score'] >= 0.4).sum()} ({(df['breakout_up_score'] >= 0.4).mean():.1%})")
    print(f"Above 0.6: {(df['breakout_up_score'] >= 0.6).sum()} ({(df['breakout_up_score'] >= 0.6).mean():.1%})")
    print()
    
    # Daily Analysis
    daily_stats = df.groupby('date').agg({
        'passed_gates': 'sum',
        'volume_multiple': 'mean',
        'regime_strength': 'mean',
        'breakout_up_score': 'mean'
    })
    
    print("Daily Stats:")
    print(f"Mean daily passers: {daily_stats['passed_gates'].mean():.1f}")
    print(f"Max daily passers: {daily_stats['passed_gates'].max()}")
    print(f"Days with signals: {len(daily_stats)}")
    print()
    
    # Quality Assessment
    print("Quality Assessment:")
    high_quality = df[(df['breakout_up_score'] >= 0.4) & (df['volume_multiple'] >= 1.5)]
    medium_quality = df[(df['breakout_up_score'] >= 0.25) & (df['breakout_up_score'] < 0.4) & (df['volume_multiple'] >= 1.2)]
    
    print(f"High-quality signals (score >= 0.4, volume >= 1.5x): {len(high_quality)}")
    print(f"Medium-quality signals (score 0.25-0.4, volume >= 1.2x): {len(medium_quality)}")
    print()
    
    # Validation Checks
    print("Validation Checks:")
    vol_multiple_ok = df['volume_multiple'].mean() > 1.0 and df['volume_multiple'].quantile(0.95) > 1.5
    regime_variation_ok = df['regime_strength'].std() > 0.1
    pass_rate_reasonable = 0.01 <= df['passed_gates'].mean() <= 0.20
    
    print(f"Volume multiple realistic (mean > 1.0, 95th > 1.5): {'PASS' if vol_multiple_ok else 'FAIL'}")
    print(f"Regime strength varies (std > 0.1): {'PASS' if regime_variation_ok else 'FAIL'}")
    print(f"Pass rate reasonable (1-20%): {'PASS' if pass_rate_reasonable else 'FAIL'}")
    print()
    
    overall_status = "PASS" if all([vol_multiple_ok, regime_variation_ok, pass_rate_reasonable]) else "FAIL"
    print(f"Overall Status: {overall_status}")
    print("="*60)

if __name__ == "__main__":
    analyze_post_fix_results()
