#!/usr/bin/env python3
"""
EMA Crossover Features
======================

Implementation of EMA crossover features synchronized with backtesting script.
Includes multiple timeframes and crossover signals.

Usage:
------
from core_functionality.ema_crossover_features import compute_ema_crossover_features
df_with_ema = compute_ema_crossover_features(df)
"""

import numpy as np
import pandas as pd
import logging
from typing import Dict, Any, Optional, Tuple
import warnings

warnings.filterwarnings("ignore")

logger = logging.getLogger(__name__)


def compute_ema_crossover_features(df: pd.DataFrame) -> pd.DataFrame:
    """
    Compute EMA crossover features synchronized with backtest.

    Args:
        df: DataFrame with OHLCV data

    Returns:
        DataFrame with added EMA crossover features
    """
    try:
        result_df = df.copy()

        # Ensure required columns exist
        required_cols = ["close"]
        missing_cols = [col for col in required_cols if col not in df.columns]
        if missing_cols:
            logger.error(f"Missing required columns: {missing_cols}")
            return result_df

        logger.info("Computing EMA crossover features...")

        # Group by symbol for time-series operations
        grouped = result_df.groupby("symbol")

        # 1. EMA Calculations (PIT-safe)
        result_df["ema_5"] = grouped["close"].ewm(span=5).mean().reset_index(level=0, drop=True)
        result_df["ema_13"] = grouped["close"].ewm(span=13).mean().reset_index(level=0, drop=True)
        result_df["ema_21"] = grouped["close"].ewm(span=21).mean().reset_index(level=0, drop=True)
        result_df["ema_50"] = grouped["close"].ewm(span=50).mean().reset_index(level=0, drop=True)
        result_df["ema_200"] = grouped["close"].ewm(span=200).mean().reset_index(level=0, drop=True)

        # 2. EMA Crossovers (PIT-safe)
        result_df["ema_5_13_cross"] = np.where(result_df["ema_5"] > result_df["ema_13"], 1, -1)
        result_df["ema_13_21_cross"] = np.where(result_df["ema_13"] > result_df["ema_21"], 1, -1)
        result_df["ema_21_50_cross"] = np.where(result_df["ema_21"] > result_df["ema_50"], 1, -1)
        result_df["ema_50_200_cross"] = np.where(result_df["ema_50"] > result_df["ema_200"], 1, -1)

        # 3. EMA Spreads (PIT-safe)
        result_df["ema_5_13_spread"] = (result_df["ema_5"] - result_df["ema_13"]) / result_df[
            "ema_13"
        ]
        result_df["ema_13_21_spread"] = (result_df["ema_13"] - result_df["ema_21"]) / result_df[
            "ema_21"
        ]
        result_df["ema_21_50_spread"] = (result_df["ema_21"] - result_df["ema_50"]) / result_df[
            "ema_50"
        ]
        result_df["ema_50_200_spread"] = (result_df["ema_50"] - result_df["ema_200"]) / result_df[
            "ema_200"
        ]

        # 4. Longer-term EMAs (PIT-safe)
        result_df["ema_1m"] = (
            grouped["close"].ewm(span=21).mean().reset_index(level=0, drop=True)
        )  # 1 month
        result_df["ema_3m"] = (
            grouped["close"].ewm(span=63).mean().reset_index(level=0, drop=True)
        )  # 3 months
        result_df["ema_6m"] = (
            grouped["close"].ewm(span=126).mean().reset_index(level=0, drop=True)
        )  # 6 months

        # 5. Longer-term Crossovers (PIT-safe)
        result_df["ema_1m_3m_cross"] = np.where(result_df["ema_1m"] > result_df["ema_3m"], 1, -1)
        result_df["ema_3m_6m_cross"] = np.where(result_df["ema_3m"] > result_df["ema_6m"], 1, -1)

        # 6. Longer-term Spreads (PIT-safe)
        result_df["ema_1m_3m_spread"] = (result_df["ema_1m"] - result_df["ema_3m"]) / result_df[
            "ema_3m"
        ]
        result_df["ema_3m_6m_spread"] = (result_df["ema_3m"] - result_df["ema_6m"]) / result_df[
            "ema_6m"
        ]

        # 7. Weekly EMAs (PIT-safe)
        result_df["ema_1w"] = (
            grouped["close"].ewm(span=5).mean().reset_index(level=0, drop=True)
        )  # 1 week
        result_df["ema_4w"] = (
            grouped["close"].ewm(span=20).mean().reset_index(level=0, drop=True)
        )  # 4 weeks
        result_df["ema_12w"] = (
            grouped["close"].ewm(span=60).mean().reset_index(level=0, drop=True)
        )  # 12 weeks

        # 8. Weekly Crossovers (PIT-safe)
        result_df["ema_1w_4w_cross"] = np.where(result_df["ema_1w"] > result_df["ema_4w"], 1, -1)
        result_df["ema_4w_12w_cross"] = np.where(result_df["ema_4w"] > result_df["ema_12w"], 1, -1)

        # 9. Weekly Spreads (PIT-safe)
        result_df["ema_1w_4w_spread"] = (result_df["ema_1w"] - result_df["ema_4w"]) / result_df[
            "ema_4w"
        ]
        result_df["ema_4w_12w_spread"] = (result_df["ema_4w"] - result_df["ema_12w"]) / result_df[
            "ema_12w"
        ]

        logger.info(
            f"✅ EMA crossover features computed: {len([col for col in result_df.columns if 'ema_' in col])} features"
        )

        return result_df

    except Exception as e:
        logger.error(f"Failed to compute EMA crossover features: {e}")
        return df


def main():
    """Test the EMA crossover features."""
    import pandas as pd
    import numpy as np

    # Create sample data
    np.random.seed(42)
    dates = pd.date_range("2020-01-01", "2023-12-31", freq="D")

    df = pd.DataFrame(
        {
            "date": dates,
            "symbol": "TEST",
            "close": 100 + np.cumsum(np.random.randn(len(dates)) * 0.01),
        }
    )

    # Compute EMA features
    result_df = compute_ema_crossover_features(df)

    # Print results
    ema_cols = [col for col in result_df.columns if "ema_" in col]
    print(f"Generated {len(ema_cols)} EMA features:")
    for col in ema_cols:
        print(f"  {col}: mean={result_df[col].mean():.4f}, std={result_df[col].std():.4f}")


if __name__ == "__main__":
    main()
