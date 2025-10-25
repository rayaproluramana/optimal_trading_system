#!/usr/bin/env python3
"""
Check breakout detection and signal generation criteria for Q3
"""
import pandas as pd
import numpy as np

def check_q3_breakout_criteria():
    print("=== Q3 BREAKOUT DETECTION ANALYSIS ===")
    
    # Load the price data
    df = pd.read_parquet('data/eod_prices.parquet')
    df['date'] = pd.to_datetime(df['date'])
    q3 = df[(df['date'] >= '2023-07-01') & (df['date'] <= '2023-09-30')].copy()
    
    print(f"Q3 data: {len(q3)} rows, {q3['symbol'].nunique()} symbols, {q3['date'].nunique()} dates")
    
    # Check breakout indicators
    breakout_cols = ['breakout_up', 'breakout_down', 'volume_breakout', 'regime_strength']
    available_cols = [col for col in breakout_cols if col in q3.columns]
    
    print(f"\nBreakout columns available: {available_cols}")
    
    for col in available_cols:
        if col in q3.columns:
            non_null = q3[col].notna().sum()
            true_values = (q3[col] == True).sum() if q3[col].dtype == bool else (q3[col] > 0).sum()
            print(f"{col}: {non_null} non-null, {true_values} positive values")
    
    # Check volume conditions
    if 'volume_ratio' in q3.columns:
        vol_ratio = q3['volume_ratio'].dropna()
        print(f"\nVolume ratio stats: {vol_ratio.describe()}")
        print(f"Volume ratio > 1.5: {(vol_ratio > 1.5).sum()}")
        print(f"Volume ratio > 2.0: {(vol_ratio > 2.0).sum()}")
    
    # Check regime strength
    if 'regime_strength' in q3.columns:
        regime = q3['regime_strength'].dropna()
        print(f"\nRegime strength stats: {regime.describe()}")
        print(f"Regime strength > 0.02: {(regime > 0.02).sum()}")
    
    # Check price vs moving averages
    ma_cols = ['price_vs_sma20', 'price_vs_sma50', 'price_vs_sma200']
    for col in ma_cols:
        if col in q3.columns:
            ma_data = q3[col].dropna()
            print(f"\n{col} stats: {ma_data.describe()}")
    
    # Check ATR and volatility
    if 'atr' in q3.columns:
        atr_data = q3['atr'].dropna()
        print(f"\nATR stats: {atr_data.describe()}")
    
    if 'volatility_20' in q3.columns:
        vol_data = q3['volatility_20'].dropna()
        print(f"\n20-day volatility stats: {vol_data.describe()}")
    
    print(f"\n=== SIGNAL GENERATION FAILURE ANALYSIS ===")
    print("Likely reasons for no signals in Q3:")
    print("1. BREAKOUT DETECTION FAILING:")
    print("   - No breakout_up signals generated")
    print("   - Volume confirmation not met")
    print("   - Regime strength below threshold")
    
    print("\n2. TECHNICAL INDICATOR ISSUES:")
    print("   - Many NaN values in technical indicators")
    print("   - Insufficient lookback data")
    print("   - Indicators not calculated properly")
    
    print("\n3. MARKET CONDITIONS:")
    print("   - Q3 2023 might have been a low-volatility period")
    print("   - No significant breakouts occurred")
    print("   - Volume patterns didn't meet criteria")
    
    print(f"\n=== CRITICAL IMPLICATIONS ===")
    print("This confirms the strategy is NOT robust:")
    print("1. FAILS COMPLETELY in Q3 (no signals)")
    print("2. WORKS EXTRAORDINARILY in Q4 (5.96 Sharpe)")
    print("3. This is classic OVER-OPTIMIZATION")
    print("4. The strategy is REGIME-DEPENDENT")
    
    print(f"\n=== DEPLOYMENT RECOMMENDATION ===")
    print("DO NOT DEPLOY until this is fixed:")
    print("1. Strategy must work across ALL quarters")
    print("2. Signal generation must be robust")
    print("3. Cannot have 'silent failure' periods")
    print("4. Need to understand why Q3 failed")

if __name__ == "__main__":
    check_q3_breakout_criteria()

