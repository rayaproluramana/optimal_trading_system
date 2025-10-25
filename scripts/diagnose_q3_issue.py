import pandas as pd
import numpy as np

def main():
    print("=== DIAGNOSTIC: Q3 2023 Issue ===")
    
    # Load the latest daily CSV
    df = pd.read_csv('results/daily_backtest_data_20251024_101141.csv')
    df['date'] = pd.to_datetime(df['date'])
    
    # Focus on 2023-09-05 (first day with orders)
    sep5 = df[df['date'] == '2023-09-05']
    print(f"\n2023-09-05:")
    print(f"  Orders: {sep5['orders'].iloc[0] if len(sep5) > 0 else 'N/A'}")
    print(f"  Return: {sep5['ret'].iloc[0] if len(sep5) > 0 else 'N/A'}")
    print(f"  Cost: {sep5['rt_cost_bps'].iloc[0] if len(sep5) > 0 else 'N/A'}")
    
    # Load raw signals to see what happened
    signals_df = pd.read_csv('results/signals_2025-10-24.csv')
    signals_df['date'] = pd.to_datetime(signals_df['date'])
    
    sep5_signals = signals_df[signals_df['date'] == '2023-09-05']
    print(f"\n2023-09-05 signals:")
    print(f"  Total signals: {len(sep5_signals)}")
    print(f"  BUY signals: {len(sep5_signals[sep5_signals['rec_type'] == 'BUY'])}")
    print(f"  SELL signals: {len(sep5_signals[sep5_signals['rec_type'] == 'SELL'])}")
    
    if len(sep5_signals) > 0:
        print(f"  Sample signals:")
        print(sep5_signals[['symbol', 'rec_type', 'score', 'passed_gates']].head(5))
    
    # Check if the issue is with the return calculation
    print(f"\n=== RETURN CALCULATION CHECK ===")
    
    # Load raw data
    raw_df = pd.read_parquet('data/eod_prices.parquet')
    raw_df['date'] = pd.to_datetime(raw_df['date'])
    raw_df['date'] = raw_df['date'].dt.tz_localize(None)  # Remove timezone
    
    # Check a specific symbol
    sample_symbol = 'ABBOTINDIA.NS'
    symbol_data = raw_df[(raw_df['symbol'] == sample_symbol) & 
                        (raw_df['date'] >= '2023-09-05') & 
                        (raw_df['date'] <= '2023-09-10')].copy()
    
    if len(symbol_data) >= 2:
        symbol_data['ret'] = symbol_data['close'].pct_change().shift(-1)
        print(f"\n{sample_symbol} return calculation:")
        print(symbol_data[['date', 'close', 'ret']])
        
        # Check if ret is NaN for 2023-09-05
        sep5_ret = symbol_data[symbol_data['date'] == '2023-09-05']['ret'].iloc[0]
        print(f"  2023-09-05 ret: {sep5_ret}")
        print(f"  Is NaN: {pd.isna(sep5_ret)}")
    
    print(f"\n=== CONCLUSION ===")
    print("The issue is likely one of:")
    print("1. Position tracking logic not setting w_target correctly")
    print("2. Vol targeting scaling w_final to zero")
    print("3. Return calculation producing NaN/zero for Q3 2023")
    print("4. Data alignment issue between signals and returns")

if __name__ == "__main__":
    main()

