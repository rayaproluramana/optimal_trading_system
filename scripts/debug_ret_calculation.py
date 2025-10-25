import pandas as pd
import numpy as np

def main():
    print("=== Debugging Return Calculation ===")
    
    # Load the raw data to check return calculation
    df = pd.read_parquet('data/eod_prices.parquet')
    df['date'] = pd.to_datetime(df['date'])
    
    # Focus on Q3 2023 with extended buffer
    q3_start = '2023-07-01'
    q3_end = '2023-10-05'  # Extended buffer
    q3_data = df[(df['date'] >= q3_start) & (df['date'] <= q3_end)]
    
    print(f"Q3 2023 extended data points: {len(q3_data)}")
    print(f"Date range: {q3_data['date'].min()} to {q3_data['date'].max()}")
    print(f"Unique symbols: {q3_data['symbol'].nunique()}")
    
    # Test return calculation on a few symbols
    sample_symbols = q3_data['symbol'].unique()[:5]
    for symbol in sample_symbols:
        symbol_data = q3_data[q3_data['symbol'] == symbol].copy()
        symbol_data = symbol_data.sort_values('date')
        
        # Calculate returns using the same method as the backtest
        symbol_data['ret'] = symbol_data.groupby('symbol')['close'].pct_change().shift(-1)
        
        print(f"\n{symbol} return calculation:")
        print(f"  Total days: {len(symbol_data)}")
        print(f"  Valid returns: {symbol_data['ret'].notna().sum()}")
        print(f"  Non-zero returns: {len(symbol_data[symbol_data['ret'] != 0])}")
        if not symbol_data['ret'].empty:
            print(f"  Return range: {symbol_data['ret'].min():.6f} to {symbol_data['ret'].max():.6f}")
        print("  Last 5 days:")
        print(symbol_data.tail(5)[['date', 'close', 'ret']])
        
        # Check if there are any returns in Q3 period specifically
        q3_symbol = symbol_data[(symbol_data['date'] >= '2023-07-01') & (symbol_data['date'] <= '2023-09-30')]
        print(f"  Q3 2023 days: {len(q3_symbol)}")
        print(f"  Q3 2023 valid returns: {q3_symbol['ret'].notna().sum()}")
        print(f"  Q3 2023 non-zero returns: {len(q3_symbol[q3_symbol['ret'] != 0])}")

if __name__ == "__main__":
    main()

