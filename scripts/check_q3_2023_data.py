import pandas as pd

def main():
    # Load raw data
    df = pd.read_parquet('data/eod_prices.parquet')
    df['date'] = pd.to_datetime(df['date'])
    
    # Check Q3 2023 data (first week)
    q3_2023 = df[(df['date'] >= '2023-09-05') & (df['date'] <= '2023-09-10')]
    
    print(f'Q3 2023 data (2023-09-05 to 2023-09-10):')
    print(f'Total rows: {len(q3_2023)}')
    print(f'Unique dates: {q3_2023["date"].nunique()}')
    print(f'Unique symbols: {q3_2023["symbol"].nunique()}')
    print(f'Dates: {sorted(q3_2023["date"].unique())}')
    
    # Check if we have data for 2023-09-05 and 2023-09-06
    sep5 = df[df['date'] == '2023-09-05']
    sep6 = df[df['date'] == '2023-09-06']
    
    print(f'\n2023-09-05: {len(sep5)} rows, {sep5["symbol"].nunique()} symbols')
    print(f'2023-09-06: {len(sep6)} rows, {sep6["symbol"].nunique()} symbols')
    
    # Check a specific symbol
    if len(sep5) > 0:
        sample_symbol = sep5['symbol'].iloc[0]
        symbol_data = df[(df['symbol'] == sample_symbol) & (df['date'] >= '2023-09-05') & (df['date'] <= '2023-09-10')]
        print(f'\nSample symbol: {sample_symbol}')
        print(symbol_data[['date', 'close']])

if __name__ == "__main__":
    main()


