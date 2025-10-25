#!/usr/bin/env python3
"""
Signal Quality Analysis Script
Analyzes the quality of passed signals based on breakout scores and other metrics.
"""

import pandas as pd
import numpy as np
from pathlib import Path
import logging

# Setup logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

def analyze_signal_quality():
    """Analyze the quality of passed signals."""
    
    # Load signal data
    df = pd.read_csv('results/comprehensive_signal_trace.csv')
    df['date'] = pd.to_datetime(df['date'])
    
    # Filter for passed signals
    passed = df[df['passed_gates'] == True].copy()
    
    print("="*60)
    print("BREAKOUT SUCCESS ANALYSIS (Signal Quality)")
    print("="*60)
    print(f"Total passed signals: {len(passed)}")
    print(f"Unique symbols: {passed['symbol'].nunique()}")
    print(f"Symbols: {passed['symbol'].unique()}")
    print()
    
    # Breakout Score Analysis
    print("Breakout Score Analysis:")
    print(f"Mean breakout score: {passed['breakout_up_score'].mean():.4f}")
    print(f"Median breakout score: {passed['breakout_up_score'].median():.4f}")
    print(f"Min breakout score: {passed['breakout_up_score'].min():.4f}")
    print(f"Max breakout score: {passed['breakout_up_score'].max():.4f}")
    print(f"Std breakout score: {passed['breakout_up_score'].std():.4f}")
    print()
    
    # Breakout Score Distribution
    print("Breakout Score Distribution:")
    print(passed['breakout_up_score'].describe())
    print()
    
    # Top signals
    print("Top 10 Highest Breakout Scores:")
    top_signals = passed.nlargest(10, 'breakout_up_score')[['date', 'symbol', 'close', 'breakout_up_score']]
    print(top_signals.to_string(index=False))
    print()
    
    # Score ranges analysis
    print("Breakout Score Ranges:")
    score_ranges = [
        (0.0, 0.2, "Low"),
        (0.2, 0.4, "Medium"),
        (0.4, 0.6, "High"),
        (0.6, 1.0, "Very High")
    ]
    
    for min_score, max_score, label in score_ranges:
        count = len(passed[(passed['breakout_up_score'] >= min_score) & 
                          (passed['breakout_up_score'] < max_score)])
        pct = count / len(passed) * 100 if len(passed) > 0 else 0
        print(f"  {label} ({min_score}-{max_score}): {count} signals ({pct:.1f}%)")
    
    print()
    
    # Volume analysis
    print("Volume Analysis:")
    print(f"Mean volume multiple: {passed['volume_multiple'].mean():.2f}")
    print(f"Median volume multiple: {passed['volume_multiple'].median():.2f}")
    print(f"Min volume multiple: {passed['volume_multiple'].min():.2f}")
    print(f"Max volume multiple: {passed['volume_multiple'].max():.2f}")
    print()
    
    # Regime analysis
    print("Regime Analysis:")
    print(f"Mean regime strength: {passed['regime_strength'].mean():.3f}")
    print(f"Uptrend signals (regime > 0.6): {len(passed[passed['regime_strength'] > 0.6])}")
    print(f"Chop signals (regime <= 0.6): {len(passed[passed['regime_strength'] <= 0.6])}")
    print()
    
    # Daily analysis
    daily_passers = passed.groupby('date').size()
    print("Daily Passers Analysis:")
    print(f"Mean daily passers: {daily_passers.mean():.1f}")
    print(f"Max daily passers: {daily_passers.max()}")
    print(f"Days with signals: {len(daily_passers)}")
    print()
    
    # Symbol analysis
    print("Symbol Analysis:")
    symbol_counts = passed['symbol'].value_counts()
    print(symbol_counts)
    print()
    
    # Correlation analysis
    print("Correlation Analysis:")
    correlations = passed[['breakout_up_score', 'volume_multiple', 'regime_strength']].corr()
    print(correlations)
    print()
    
    # Signal quality assessment
    print("Signal Quality Assessment:")
    
    # High-quality signals (high breakout score + high volume)
    high_quality = passed[(passed['breakout_up_score'] >= 0.4) & 
                         (passed['volume_multiple'] >= 1.5)]
    print(f"High-quality signals (score >= 0.4, volume >= 1.5x): {len(high_quality)}")
    
    # Medium-quality signals
    medium_quality = passed[(passed['breakout_up_score'] >= 0.25) & 
                          (passed['breakout_up_score'] < 0.4) &
                          (passed['volume_multiple'] >= 1.2)]
    print(f"Medium-quality signals (score 0.25-0.4, volume >= 1.2x): {len(medium_quality)}")
    
    # Low-quality signals
    low_quality = passed[(passed['breakout_up_score'] < 0.25) | 
                        (passed['volume_multiple'] < 1.2)]
    print(f"Low-quality signals (score < 0.25 or volume < 1.2x): {len(low_quality)}")
    
    print()
    print("="*60)
    
    return {
        "total_signals": len(passed),
        "mean_breakout_score": passed['breakout_up_score'].mean(),
        "high_quality_signals": len(high_quality),
        "medium_quality_signals": len(medium_quality),
        "low_quality_signals": len(low_quality)
    }

if __name__ == "__main__":
    results = analyze_signal_quality()
