#!/usr/bin/env python3
"""Check if signals CSV has ret column with non-zero values."""

import pandas as pd

signals = pd.read_csv('results/signals_2025-10-24.csv')
signals['date'] = pd.to_datetime(signals['date'])

print('Signals CSV columns:', signals.columns.tolist())
print('Signals CSV shape:', signals.shape)

q3 = signals[(signals['date'] >= '2023-09-05') & (signals['date'] <= '2023-09-29')]
print('Q3 2023 signals:', len(q3))

if 'ret' in signals.columns:
    print('Q3 2023 non-zero ret:', (q3['ret'] != 0).sum(), '/', len(q3))
    print('Q3 2023 ret sample:', q3['ret'].head(10).tolist())
    print('Q3 2023 ret stats:', q3['ret'].describe())
else:
    print('No ret column in signals CSV')


