#!/usr/bin/env python3
"""
Relative Strength Features
==========================

Implementation of relative strength features synchronized with backtesting script.
Includes relative performance metrics and strength indicators.

Usage:
------
from core_functionality.relative_strength_features import compute_relative_strength_features
df_with_rs = compute_relative_strength_features(df)
"""

import numpy as np
import pandas as pd
import logging
from typing import Dict, Any, Optional, Tuple
import warnings

warnings.filterwarnings("ignore")

logger = logging.getLogger(__name__)


def compute_relative_strength_features(df: pd.DataFrame) -> pd.DataFrame:
    """
    Compute relative strength features synchronized with backtest.

    Args:
        df: DataFrame with OHLCV data

    Returns:
        DataFrame with added relative strength features
    """
    try:
        result_df = df.copy()

        # Ensure required columns exist
        required_cols = ["close"]
        missing_cols = [col for col in required_cols if col not in df.columns]
        if missing_cols:
            logger.error(f"Missing required columns: {missing_cols}")
            return result_df

        logger.info("Computing relative strength features...")

        # Group by symbol for time-series operations
        grouped = result_df.groupby("symbol")

        # 1. Relative Strength Index (RSI) - Different periods
        def _compute_rsi(series, window=14):
            delta = series.diff()
            gain = (delta.where(delta > 0, 0)).rolling(window=window).mean()
            loss = (-delta.where(delta < 0, 0)).rolling(window=window).mean()
            rs = gain / loss
            return 100 - (100 / (1 + rs))

        result_df["rel_strength_index"] = grouped["close"].transform(_compute_rsi)

        # 2. Price Relative to Moving Averages
        result_df["price_relative"] = grouped["close"].transform(lambda x: x / x.rolling(20).mean())

        # 3. Relative Performance (Multiple Timeframes)
        result_df["rel_perf_5d"] = grouped["close"].transform(lambda x: x / x.shift(5))
        result_df["rel_perf_10d"] = grouped["close"].transform(lambda x: x / x.shift(10))
        result_df["rel_perf_20d"] = grouped["close"].transform(lambda x: x / x.shift(20))
        result_df["rel_perf_60d"] = grouped["close"].transform(lambda x: x / x.shift(60))

        # 4. Price vs Benchmark Ratio (using market average as proxy)
        # For simplicity, we'll use a rolling average of all symbols as benchmark
        if "symbol" in result_df.columns:
            benchmark = result_df.groupby("date")["close"].mean()
            benchmark_df = benchmark.reset_index()
            benchmark_df.columns = ["date", "benchmark_close"]
            result_df = result_df.merge(benchmark_df, on="date", how="left")
            result_df["price_benchmark_ratio"] = result_df["close"] / result_df["benchmark_close"]
            result_df = result_df.drop(columns=["benchmark_close"])
        else:
            result_df["price_benchmark_ratio"] = 1.0

        # 5. Relative Momentum (Multiple Timeframes)
        result_df["rel_momentum_5d"] = grouped["close"].transform(lambda x: x.pct_change(5))
        result_df["rel_momentum_10d"] = grouped["close"].transform(lambda x: x.pct_change(10))
        result_df["rel_momentum_20d"] = grouped["close"].transform(lambda x: x.pct_change(20))

        # 6. Relative Volatility
        returns = grouped["close"].transform(lambda x: x.pct_change())
        result_df["rel_volatility"] = grouped[returns.name].transform(lambda x: x.rolling(20).std())

        # 7. Relative Sharpe Ratio (simplified)
        result_df["rel_sharpe"] = grouped[returns.name].transform(
            lambda x: x.rolling(20).mean() / (x.rolling(20).std() + 1e-8)
        )

        logger.info(
            f"✅ Relative strength features computed: {len([col for col in result_df.columns if any(x in col for x in ['rel_', 'price_relative', 'price_benchmark'])])} features"
        )

        return result_df

    except Exception as e:
        logger.error(f"Failed to compute relative strength features: {e}")
        return df


def main():
    """Test the relative strength features."""
    import pandas as pd
    import numpy as np

    # Create sample data
    np.random.seed(42)
    dates = pd.date_range("2020-01-01", "2023-12-31", freq="D")
    symbols = ["TEST1", "TEST2", "TEST3"]

    data = []
    for symbol in symbols:
        for date in dates:
            data.append(
                {
                    "date": date,
                    "symbol": symbol,
                    "close": 100
                    + np.cumsum(np.random.randn(len(dates)) * 0.01)[dates.get_loc(date)],
                }
            )

    df = pd.DataFrame(data)

    # Compute relative strength features
    result_df = compute_relative_strength_features(df)

    # Print results
    rs_cols = [
        col
        for col in result_df.columns
        if any(x in col for x in ["rel_", "price_relative", "price_benchmark"])
    ]
    print(f"Generated {len(rs_cols)} relative strength features:")
    for col in rs_cols:
        print(f"  {col}: mean={result_df[col].mean():.4f}, std={result_df[col].std():.4f}")


if __name__ == "__main__":
    main()
