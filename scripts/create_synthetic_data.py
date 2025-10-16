#!/usr/bin/env python3
"""
Create synthetic NSE-like dataset for testing sweep functionality
"""

import pandas as pd
import numpy as np
from datetime import datetime, timedelta

# Create synthetic NSE-like data
np.random.seed(42)
symbols = [
    "RELIANCE",
    "TCS",
    "HDFCBANK",
    "INFY",
    "HINDUNILVR",
    "ITC",
    "SBIN",
    "BHARTIARTL",
    "KOTAKBANK",
    "LT",
]
dates = pd.date_range("2020-01-01", "2023-12-31", freq="D")
dates = [d for d in dates if d.weekday() < 5]  # Only weekdays

data = []
for symbol in symbols:
    base_price = np.random.uniform(100, 2000)
    for date in dates:
        # Simple random walk with some trend
        price_change = np.random.normal(0, 0.02)
        base_price *= 1 + price_change

        # OHLC from base price
        high = base_price * (1 + abs(np.random.normal(0, 0.01)))
        low = base_price * (1 - abs(np.random.normal(0, 0.01)))
        open_price = base_price * (1 + np.random.normal(0, 0.005))
        close_price = base_price

        volume = np.random.uniform(100000, 1000000)
        adv_20d = volume * np.random.uniform(0.8, 1.2)
        spread_bps = np.random.uniform(5, 25)
        sector = np.random.choice(["Technology", "Financials", "Energy", "Consumer"])

        # Forward returns (what we're trying to predict)
        forward_return = np.random.normal(0, 0.02)

        # Score (our predictions)
        score = np.random.normal(0, 1)

        data.append(
            {
                "symbol": symbol,
                "date": date,
                "open": open_price,
                "high": high,
                "low": low,
                "close": close_price,
                "volume": volume,
                "adv_20d": adv_20d,
                "spread_bps": spread_bps,
                "sector": sector,
                "forward_return": forward_return,
                "score": score,
                "asof": date,  # For PIT checks
            }
        )

df = pd.DataFrame(data)
df.to_parquet("data/prices.parquet", index=False)
print(f"Created synthetic dataset with {len(df)} rows")
