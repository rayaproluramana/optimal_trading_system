#!/usr/bin/env python3
"""
Debug script to test breakout detection logic
"""
import pandas as pd
import numpy as np
import sys
import os

# Add the project root to the path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from scripts.run_real_data_screener import detect_breakout_within, load_real_data
import pytz

def test_breakout_detection():
    """Test the breakout detection with real data"""
    
    # Load data for ASIANPAINT (which had a big move)
    symbol = "ASIANPAINT"
    asof_ts = pd.Timestamp("2025-10-16 23:59:59", tz=pytz.timezone("Asia/Kolkata"))
    
    print(f"Testing breakout detection for {symbol} as of {asof_ts}")
    
    # Load data
    data = load_real_data([symbol], end_ts=asof_ts)
    df = data[symbol]
    
    if df is None or df.empty:
        print(f"No data for {symbol}")
        return
    
    print(f"Loaded {len(df)} rows of data")
    print(f"Columns: {df.columns.tolist()}")
    print(f"Index type: {type(df.index)}")
    
    # Ensure proper date column handling
    if isinstance(df.index, pd.DatetimeIndex):
        df = df.reset_index().rename(columns={'index': 'date'})
        print(f"Reset index, new columns: {df.columns.tolist()}")
    
    print(f"Date range: {df['date'].min()} to {df['date'].max()}")
    
    # Find the asof_idx (last row as of asof_ts)
    df["date"] = pd.to_datetime(df["date"], utc=True).dt.tz_convert("Asia/Kolkata")
    asof_mask = df["date"] <= asof_ts
    if not asof_mask.any():
        print("No data as of the specified date")
        return
        
    asof_idx = df[asof_mask].index[-1]
    print(f"As-of index: {asof_idx}")
    print(f"As-of date: {df.loc[asof_idx, 'date']}")
    print(f"As-of close: {df.loc[asof_idx, 'close']}")
    
    # Show recent prices
    print("\nRecent prices:")
    recent = df.tail(5)
    for idx, row in recent.iterrows():
        print(f"  {row['date'].strftime('%Y-%m-%d')}: {row['close']:.2f}")
    
    # Test breakout detection with different parameters
    test_params = [
        {"lookback": 20, "eps_bps": 10.0, "vol_mult": 1.5},
        {"lookback": 20, "eps_bps": 50.0, "vol_mult": 1.0},
        {"lookback": 10, "eps_bps": 100.0, "vol_mult": 0.0},
    ]
    
    for params in test_params:
        print(f"\nTesting with params: {params}")
        
        for ahead in [1, 2, 3, 5]:
            hit, days, rule = detect_breakout_within(
                df, asof_idx, ahead=ahead, **params
            )
            print(f"  Ahead {ahead}d: {hit}, days={days}, rule='{rule}'")
            
            if hit:
                print(f"    BREAKOUT DETECTED! Triggered after {days} days")
                break

if __name__ == "__main__":
    test_breakout_detection()
