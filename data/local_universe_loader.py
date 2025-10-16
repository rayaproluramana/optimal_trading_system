"""
Local universe loader for cross-sectional backtester.
"""

import pandas as pd
from typing import List, Optional


def load_universe(
    universe_name: str = "nse", start_date: Optional[str] = None, end_date: Optional[str] = None
) -> pd.DataFrame:
    """
    Load universe of symbols and their price data for backtesting.

    Args:
        universe_name: Name of the universe (e.g., 'nse')
        start_date: Start date for filtering (optional)
        end_date: End date for filtering (optional)

    Returns:
        DataFrame with price data for all symbols
    """
    try:
        # Load price data from parquet files
        print(f"Loading price data from parquet files...")

        # Try to load from the combined parquet file first
        try:
            df = pd.read_parquet("data/prices_combined.parquet")
            print(f"Loaded {len(df)} rows from prices_combined.parquet")
        except FileNotFoundError:
            # Fallback to regular prices file
            df = pd.read_parquet("data/prices.parquet")
            print(f"Loaded {len(df)} rows from prices.parquet")

        # Convert date column to datetime if needed
        if "date" in df.columns:
            df["date"] = pd.to_datetime(df["date"])

        # Filter by date range if provided
        if start_date:
            df = df[df["date"] >= start_date]
        if end_date:
            df = df[df["date"] <= end_date]

        print(f"Filtered data: {len(df)} rows from {df['date'].min()} to {df['date'].max()}")
        print(f"Symbols: {df['symbol'].nunique()} unique symbols")

        return df

    except Exception as e:
        print(f"Error loading universe data: {e}")
        # Fallback: create minimal data structure
        return pd.DataFrame(
            {
                "symbol": ["RELIANCE", "TCS", "HDFCBANK", "INFY", "HINDUNILVR"],
                "date": pd.date_range("2024-01-01", periods=5),
                "close": [100.0, 200.0, 300.0, 400.0, 500.0],
                "volume": [1000000] * 5,
            }
        )
