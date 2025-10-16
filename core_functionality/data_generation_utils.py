#!/usr/bin/env python3
"""
Data Generation Utilities
=========================

Consolidated data generation functions for testing and development.
Merged from various scripts in the scripts/ folder.
"""

import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional
import logging

logger = logging.getLogger(__name__)


class DataGenerator:
    """Consolidated data generation utilities."""

    def __init__(self, seed: int = 42):
        """Initialize with random seed for reproducibility."""
        self.seed = seed
        np.random.seed(seed)

    def create_nse_like_data(
        self,
        symbols: Optional[List[str]] = None,
        start_date: str = "2020-01-01",
        end_date: str = "2023-12-31",
        base_prices: Optional[Dict[str, float]] = None,
    ) -> pd.DataFrame:
        """
        Create synthetic NSE-like dataset for testing.

        Args:
            symbols: List of symbols to generate data for
            start_date: Start date for data generation
            end_date: End date for data generation
            base_prices: Optional base prices for symbols

        Returns:
            DataFrame with OHLCV data
        """
        if symbols is None:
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

        dates = pd.date_range(start_date, end_date, freq="D")
        dates = [d for d in dates if d.weekday() < 5]  # Only weekdays

        data = []
        for symbol in symbols:
            if base_prices and symbol in base_prices:
                base_price = base_prices[symbol]
            else:
                base_price = np.random.uniform(100, 2000)

            for date in dates:
                # Generate realistic price movement
                price_change = np.random.normal(0, 0.02)  # 2% daily volatility
                base_price *= 1 + price_change

                high = base_price * (1 + abs(np.random.normal(0, 0.01)))
                low = base_price * (1 - abs(np.random.normal(0, 0.01)))
                volume = np.random.randint(100000, 5000000)

                data.append(
                    {
                        "symbol": symbol,
                        "date": date,
                        "open": base_price * 0.99,
                        "high": high,
                        "low": low,
                        "close": base_price,
                        "volume": volume,
                    }
                )

        return pd.DataFrame(data)

    def create_sample_episodes_data(self, n_episodes: int = 1723) -> pd.DataFrame:
        """
        Create sample episodes data with required columns.

        Args:
            n_episodes: Number of episodes to generate

        Returns:
            DataFrame with episode data
        """
        episodes = pd.DataFrame(
            {
                "episode_id": [f"EP_{i}" for i in range(n_episodes)],
                "ret_ep_bps": np.random.normal(0, 0.02, n_episodes) * 10000,  # Convert to bps
                "atr_z": np.random.normal(0, 1, n_episodes),
                "hold_days": np.random.randint(1, 100, n_episodes),
            }
        )

        return episodes

    def create_sample_scores_data(self, n_episodes: int = 1723) -> pd.DataFrame:
        """
        Create sample scores data with required columns.

        Args:
            n_episodes: Number of episodes to generate

        Returns:
            DataFrame with scores data
        """
        scores = pd.DataFrame(
            {
                "episode_id": [f"EP_{i}" for i in range(n_episodes)],
                "prob_win": np.random.uniform(0.3, 0.8, n_episodes),
                "blended_z": np.random.normal(0, 1, n_episodes),
                "confidence": np.random.uniform(0.1, 0.9, n_episodes),
            }
        )

        return scores

    def create_sample_returns_data(
        self,
        symbols: Optional[List[str]] = None,
        start_date: str = "2020-01-01",
        end_date: str = "2023-12-31",
    ) -> pd.DataFrame:
        """
        Create sample returns data for testing.

        Args:
            symbols: List of symbols
            start_date: Start date
            end_date: End date

        Returns:
            DataFrame with returns data
        """
        if symbols is None:
            symbols = ["AAPL", "MSFT", "GOOGL", "AMZN", "TSLA"]

        dates = pd.date_range(start_date, end_date, freq="D")
        dates = [d for d in dates if d.weekday() < 5]  # Only weekdays

        data = []
        for symbol in symbols:
            for date in dates:
                # Generate realistic returns
                daily_return = np.random.normal(0.0005, 0.02)  # 0.05% daily return, 2% volatility

                data.append(
                    {
                        "symbol": symbol,
                        "date": date,
                        "returns": daily_return,
                        "volume": np.random.randint(1000000, 10000000),
                    }
                )

        return pd.DataFrame(data)

    def create_equity_curve_data(
        self,
        start_date: str = "2020-01-01",
        end_date: str = "2023-12-31",
        initial_value: float = 1000000,
    ) -> pd.DataFrame:
        """
        Create sample equity curve data.

        Args:
            start_date: Start date
            end_date: End date
            initial_value: Initial portfolio value

        Returns:
            DataFrame with equity curve data
        """
        dates = pd.date_range(start_date, end_date, freq="D")
        dates = [d for d in dates if d.weekday() < 5]  # Only weekdays

        # Generate cumulative returns
        daily_returns = np.random.normal(0.0005, 0.02, len(dates))
        cumulative_returns = np.cumprod(1 + daily_returns)
        equity_values = initial_value * cumulative_returns

        return pd.DataFrame({"date": dates, "equity": equity_values, "returns": daily_returns})

    def create_benchmark_curve_data(
        self,
        start_date: str = "2020-01-01",
        end_date: str = "2023-12-31",
        initial_value: float = 1000000,
    ) -> pd.DataFrame:
        """
        Create sample benchmark curve data.

        Args:
            start_date: Start date
            end_date: End date
            initial_value: Initial benchmark value

        Returns:
            DataFrame with benchmark curve data
        """
        dates = pd.date_range(start_date, end_date, freq="D")
        dates = [d for d in dates if d.weekday() < 5]  # Only weekdays

        # Generate benchmark returns (slightly lower volatility)
        daily_returns = np.random.normal(0.0003, 0.015, len(dates))
        cumulative_returns = np.cumprod(1 + daily_returns)
        benchmark_values = initial_value * cumulative_returns

        return pd.DataFrame(
            {"date": dates, "benchmark": benchmark_values, "returns": daily_returns}
        )


def create_sample_data_for_testing():
    """Convenience function to create all sample data for testing."""
    generator = DataGenerator()

    # Create various sample datasets
    nse_data = generator.create_nse_like_data()
    episodes_data = generator.create_sample_episodes_data()
    scores_data = generator.create_sample_scores_data()
    returns_data = generator.create_sample_returns_data()
    equity_curve = generator.create_equity_curve_data()
    benchmark_curve = generator.create_benchmark_curve_data()

    return {
        "nse_data": nse_data,
        "episodes_data": episodes_data,
        "scores_data": scores_data,
        "returns_data": returns_data,
        "equity_curve": equity_curve,
        "benchmark_curve": benchmark_curve,
    }


if __name__ == "__main__":
    # Test the data generator
    generator = DataGenerator()

    print("Creating sample NSE data...")
    nse_data = generator.create_nse_like_data()
    print(f"NSE data shape: {nse_data.shape}")
    print(f"NSE data columns: {nse_data.columns.tolist()}")

    print("\nCreating sample episodes data...")
    episodes_data = generator.create_sample_episodes_data()
    print(f"Episodes data shape: {episodes_data.shape}")

    print("\nCreating sample scores data...")
    scores_data = generator.create_sample_scores_data()
    print(f"Scores data shape: {scores_data.shape}")

    print("\nData generation test completed successfully!")
