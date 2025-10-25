import pandas as pd

df = pd.read_parquet('data/eod_prices.parquet')
print(f'Full dataset date range: {df["date"].min()} to {df["date"].max()}')
print(f'Total rows: {len(df)}')
print(f'Unique symbols: {df["symbol"].nunique()}')

# Check a specific symbol
abbot = df[df['symbol'] == 'ABBOTINDIA.NS']
print(f'ABBOTINDIA.NS rows: {len(abbot)}')
print(f'ABBOTINDIA.NS date range: {abbot["date"].min()} to {abbot["date"].max()}')

# Check 2022-2023 filtered data
df['date'] = pd.to_datetime(df['date'])
start_dt = pd.to_datetime('2022-01-01')
end_dt = pd.to_datetime('2023-12-31')
filtered = df[(df['date'] >= start_dt) & (df['date'] <= end_dt)]
print(f'Filtered 2022-2023 rows: {len(filtered)}')

abbot_filtered = filtered[filtered['symbol'] == 'ABBOTINDIA.NS']
print(f'ABBOTINDIA.NS in 2022-2023: {len(abbot_filtered)} rows')


