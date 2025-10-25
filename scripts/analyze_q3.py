#!/usr/bin/env python3
import pandas as pd

# Load the data
df = pd.read_csv('results/daily_backtest_data_20251024_061520.csv')
df['date'] = pd.to_datetime(df['date'])

# Filter Q3 2023
q3 = df[(df['date'] >= '2023-07-01') & (df['date'] <= '2023-09-30')]

print('Q3 2023 Analysis:')
print(f'Total days in Q3: {len(q3)}')
print(f'Date range: {q3["date"].min()} to {q3["date"].max()}')
print(f'Non-zero returns: {(q3["ret"] != 0).sum()}')
print(f'Zero returns: {(q3["ret"] == 0).sum()}')
print(f'Returns stats:')
print(q3["ret"].describe())
print(f'Orders stats:')
print(q3["orders"].describe())
print(f'Cost stats:')
print(q3["rt_cost_bps"].describe())

# Check if there are any actual trading days
trading_days = q3[q3["orders"] > 0]
print(f'\nTrading days (orders > 0): {len(trading_days)}')
if len(trading_days) > 0:
    print(f'Trading days returns: {trading_days["ret"].describe()}')
    print(f'Trading days orders: {trading_days["orders"].describe()}')

