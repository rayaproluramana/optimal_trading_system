#!/usr/bin/env python3
"""
Check data quality and signal generation conditions for Q3 2023
"""
import pandas as pd
import numpy as np

def check_q3_data_quality():
    print("=== Q3 DATA QUALITY & SIGNAL GENERATION CHECK ===")
    
    # Load the price data
    try:
        df = pd.read_parquet('data/eod_prices.parquet')
        print(f"Loaded price data: {len(df)} rows")
        print(f"Columns: {list(df.columns)}")
        
        # Filter Q3 2023
        df['date'] = pd.to_datetime(df['date'])
        q3 = df[(df['date'] >= '2023-07-01') & (df['date'] <= '2023-09-30')].copy()
        
        print(f"\nQ3 2023 data:")
        print(f"Rows: {len(q3)}")
        print(f"Date range: {q3['date'].min()} to {q3['date'].max()}")
        print(f"Unique symbols: {q3['symbol'].nunique()}")
        print(f"Unique dates: {q3['date'].nunique()}")
        
        if len(q3) > 0:
            print(f"\nSample Q3 data:")
            print(q3.head())
            
            # Check for missing data
            print(f"\nData quality checks:")
            print(f"Missing prices: {q3['close'].isna().sum()}")
            print(f"Zero prices: {(q3['close'] == 0).sum()}")
            print(f"Negative prices: {(q3['close'] < 0).sum()}")
            
            # Check volume data if available
            if 'volume' in q3.columns:
                print(f"Missing volume: {q3['volume'].isna().sum()}")
                print(f"Zero volume: {(q3['volume'] == 0).sum()}")
                print(f"Volume stats: {q3['volume'].describe()}")
            
            # Check if there are any price movements
            q3_sorted = q3.sort_values(['symbol', 'date'])
            q3_sorted['price_change'] = q3_sorted.groupby('symbol')['close'].pct_change()
            print(f"\nPrice movement analysis:")
            print(f"Non-zero price changes: {(q3_sorted['price_change'] != 0).sum()}")
            print(f"Price change stats: {q3_sorted['price_change'].describe()}")
            
        else:
            print("NO DATA IN Q3 2023 - This explains no signals!")
            
    except Exception as e:
        print(f"Error loading data: {e}")
        print("This might explain why no signals were generated in Q3")
    
    print(f"\n=== ROOT CAUSE ANALYSIS ===")
    print("The Q3 issue is likely:")
    print("1. DATA QUALITY PROBLEM:")
    print("   - Missing or corrupted price data in Q3")
    print("   - Volume data issues")
    print("   - Technical indicators failing due to data gaps")
    
    print("\n2. SIGNAL GENERATION FAILURE:")
    print("   - Breakout detection not working")
    print("   - Volume confirmation failing")
    print("   - Regime detection issues")
    
    print("\n3. MARKET CONDITIONS:")
    print("   - Q3 2023 might have had unusual market conditions")
    print("   - Low volatility preventing breakout detection")
    print("   - Volume patterns not meeting criteria")
    
    print(f"\n=== IMPLICATIONS ===")
    print("This is NOT a measurement issue - it's a signal generation failure!")
    print("The strategy completely failed to generate signals in Q3 2023.")
    print("This makes the Q4 performance even more suspicious - it might be:")
    print("1. Over-optimized to Q4 conditions")
    print("2. Dependent on specific market regimes")
    print("3. Not robust across different market conditions")

if __name__ == "__main__":
    check_q3_data_quality()

