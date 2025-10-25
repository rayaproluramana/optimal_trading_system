#!/usr/bin/env python3
"""
Test Q3 2023 returns calculation to debug the attribution mismatch.
"""

import pandas as pd
import numpy as np

def test_q3_returns():
    """Test Q3 2023 returns calculation."""
    print("=== Q3 2023 RETURNS CALCULATION TEST ===")
    
    # Load raw data
    eod_data = pd.read_parquet('data/eod_prices.parquet')
    eod_data['date'] = pd.to_datetime(eod_data['date'])
    eod_data['date'] = eod_data['date'].dt.tz_localize(None)
    
    # Filter to Q3 2023 + buffer
    start_dt = pd.to_datetime('2023-09-05')
    end_dt = pd.to_datetime('2023-09-29') + pd.Timedelta(days=5)
    q3_data = eod_data[(eod_data['date'] >= start_dt) & (eod_data['date'] <= end_dt)]
    
    print(f"Q3 2023 data range: {q3_data['date'].min()} to {q3_data['date'].max()}")
    print(f"Q3 2023 symbols: {q3_data['symbol'].nunique()}")
    print(f"Q3 2023 unique dates: {len(q3_data['date'].unique())}")
    
    # Test returns calculation for a few symbols
    test_symbols = ['ABBOTINDIA.NS', 'RELIANCE.NS', 'TCS.NS']
    
    for symbol in test_symbols:
        symbol_data = q3_data[q3_data['symbol'] == symbol].copy()
        if len(symbol_data) > 0:
            symbol_data = symbol_data.sort_values('date')
            symbol_data['ret'] = symbol_data['close'].pct_change().shift(-1)
            
            print(f"\n{symbol}:")
            print(f"  Rows: {len(symbol_data)}")
            print(f"  Date range: {symbol_data['date'].min()} to {symbol_data['date'].max()}")
            print(f"  Non-zero returns: {(symbol_data['ret'] != 0).sum()}")
            print(f"  Non-NaN returns: {symbol_data['ret'].notna().sum()}")
            print(f"  Return range: {symbol_data['ret'].min():.6f} to {symbol_data['ret'].max():.6f}")
            
            # Show first few returns
            print(f"  First 5 returns: {symbol_data['ret'].head().tolist()}")
            
            # Check if there's next-day data
            q3_end = pd.to_datetime('2023-09-29')
            next_day_data = q3_data[(q3_data['symbol'] == symbol) & (q3_data['date'] > q3_end)]
            print(f"  Next-day data available: {len(next_day_data)} rows")
        else:
            print(f"\n{symbol}: No data found")

if __name__ == "__main__":
    test_q3_returns()