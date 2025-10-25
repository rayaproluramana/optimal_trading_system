#!/usr/bin/env python3
"""
Test Q3 2023 returns calculation for actual symbols loaded in backtest.
"""

import pandas as pd
import numpy as np

def test_q3_loaded_symbols():
    """Test Q3 2023 returns calculation for actual symbols loaded in backtest."""
    print("=== Q3 2023 LOADED SYMBOLS RETURNS TEST ===")
    
    # Load signals to get actual symbols loaded in Q3 2023
    signals = pd.read_csv('results/signals_2025-10-24.csv')
    signals['date'] = pd.to_datetime(signals['date'])
    q3_signals = signals[(signals['date'] >= '2023-09-05') & (signals['date'] <= '2023-09-29')]
    q3_symbols = q3_signals['symbol'].unique()
    
    print(f"Q3 2023 loaded symbols: {len(q3_symbols)}")
    print(f"Q3 2023 symbols: {sorted(q3_symbols)[:10]}")
    
    # Load raw data
    eod_data = pd.read_parquet('data/eod_prices.parquet')
    eod_data['date'] = pd.to_datetime(eod_data['date'])
    eod_data['date'] = eod_data['date'].dt.tz_localize(None)
    
    # Test returns calculation for first 5 symbols
    test_symbols = q3_symbols[:5]
    
    for symbol in test_symbols:
        symbol_data = eod_data[(eod_data['symbol'] == symbol) & 
                              (eod_data['date'] >= '2023-09-05') & 
                              (eod_data['date'] <= '2023-10-04')]
        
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
            next_day_data = eod_data[(eod_data['symbol'] == symbol) & (eod_data['date'] > q3_end)]
            print(f"  Next-day data available: {len(next_day_data)} rows")
        else:
            print(f"\n{symbol}: No data found")

if __name__ == "__main__":
    test_q3_loaded_symbols()

