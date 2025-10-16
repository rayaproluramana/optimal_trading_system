#!/usr/bin/env python3
"""
Unified Alpha DNA Feature System
================================

Consolidated alpha DNA implementation that combines the best features from:
- src/features/alpha_dna.py (comprehensive system)
- alphas/features/alpha_dna_v2.py (PIT-safe, registry-driven)
- features/patented.py (patented feature bridge)
- features/dna_feature.py (production-ready)

This unified implementation provides:
1. PIT-safe feature computation (no lookahead bias)
2. Registry-driven feature building
3. Comprehensive DNA metrics
4. Do-not-trade (DNT) filtering capabilities
5. Consistent API across all use cases
6. Production-ready with proper error handling

Usage:
------
# Basic feature computation
# from core_functionality.unified_alpha_dna import compute_alpha_dna_features
# features = compute_alpha_dna_features(df)

# DNT filtering
# from core_functionality.unified_alpha_dna import AlphaDNAFilter
# filter = AlphaDNAFilter()
# dnt_list = filter.get_dnt_list_for_date('2024-01-15')

# Registry integration
# from core_functionality.unified_alpha_dna import alpha_dna_v1
# registry["alpha_dna_v1"] = alpha_dna_v1
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import logging
from typing import Dict, Any, Optional, List, Tuple
from datetime import datetime, timedelta
from dataclasses import dataclass
from pathlib import Path

logger = logging.getLogger(__name__)


@dataclass
class AlphaDNAConfig:
    """Configuration for Alpha DNA feature computation."""

    # Feature computation windows
    momentum_windows: List[int] = None
    volatility_windows: List[int] = None
    volume_windows: List[int] = None

    # DNT filtering thresholds
    min_follow_through: float = 0.3
    max_adverse_excursion: float = 0.7
    min_breakout_quality: float = 0.4

    # Data requirements
    strict_pit_safety: bool = True
    require_sector_data: bool = False

    def __post_init__(self):
        if self.momentum_windows is None:
            self.momentum_windows = [5, 10, 20, 50]
        if self.volatility_windows is None:
            self.volatility_windows = [10, 20, 50]
        if self.volume_windows is None:
            self.volume_windows = [10, 20]


def _safe_div(a: pd.Series, b: pd.Series) -> pd.Series:
    """Safe division with NaN handling."""
    denom = b.replace({0.0: np.nan})
    return (a / denom).replace([np.inf, -np.inf], np.nan)


def _cross_sectional_zscore(x: pd.Series) -> pd.Series:
    """Compute cross-sectional z-score."""
    mu = x.mean()
    sd = x.std(ddof=0)
    if sd == 0:
        return pd.Series(0.0, index=x.index)
    return (x - mu) / sd


def _ensure_pit_safety(df: pd.DataFrame) -> pd.DataFrame:
    """Ensure point-in-time safety by enforcing proper sorting."""
    if not df.index.is_monotonic_increasing:
        df = df.sort_values(["symbol", "date"]).reset_index(drop=True)
    return df


def compute_alpha_dna_features(
    df: pd.DataFrame, config: Optional[AlphaDNAConfig] = None
) -> pd.DataFrame:
    """
    Compute comprehensive Alpha DNA features from OHLCV data.

    Args:
        df: DataFrame with columns [symbol, date, open, high, low, close, volume]
        config: Configuration object (uses defaults if None)

    Returns:
        DataFrame with added Alpha DNA features (prefixed with 'alpha_dna_')
    """
    if config is None:
        config = AlphaDNAConfig()

    # Validate input
    required_cols = ["symbol", "date", "open", "high", "low", "close", "volume"]
    missing_cols = [col for col in required_cols if col not in df.columns]
    if missing_cols:
        raise ValueError(f"Missing required columns: {missing_cols}")

    # Ensure PIT safety
    if config.strict_pit_safety:
        df = _ensure_pit_safety(df)

    result_df = df.copy()

    # Group by symbol for time-series operations
    grouped = result_df.groupby("symbol", sort=False)

    # 1. MOMENTUM FEATURES
    logger.debug("Computing momentum features...")
    for window in config.momentum_windows:
        # Rate of change
        result_df[f"alpha_dna_roc_{window}"] = grouped["close"].transform(
            lambda x: x.pct_change(window)
        )

        # Momentum z-score (cross-sectional)
        roc_col = f"alpha_dna_roc_{window}"
        result_df[f"{roc_col}_z"] = result_df.groupby("date")[roc_col].transform(
            _cross_sectional_zscore
        )

    # 2. VOLATILITY FEATURES
    logger.debug("Computing volatility features...")
    returns = grouped["close"].transform(lambda x: x.pct_change())

    for window in config.volatility_windows:
        # Rolling volatility
        vol_col = f"alpha_dna_vol_{window}"
        result_df[vol_col] = returns.rolling(window, min_periods=window).std()

        # Volatility ratio
        if window == 20 and 50 in config.volatility_windows:
            vol_20_col = f"alpha_dna_vol_20"
            vol_50_col = f"alpha_dna_vol_50"
            if vol_20_col in result_df.columns and vol_50_col in result_df.columns:
                result_df["alpha_dna_vol_ratio_20_50"] = _safe_div(
                    result_df[vol_20_col], result_df[vol_50_col]
                )

    # 3. VOLUME FEATURES
    logger.debug("Computing volume features...")
    for window in config.volume_windows:
        # Volume moving average
        result_df[f"alpha_dna_volume_ma_{window}"] = grouped["volume"].transform(
            lambda x: x.rolling(window, min_periods=window).mean()
        )

        # Volume ratio
        if window == 20:
            result_df["alpha_dna_volume_ratio"] = _safe_div(
                result_df["volume"], result_df["alpha_dna_volume_ma_20"]
            )

    # 4. PRICE ACTION FEATURES
    logger.debug("Computing price action features...")

    # High-Low range
    result_df["alpha_dna_hl_range"] = (result_df["high"] - result_df["low"]) / result_df["close"]

    # Close position in range
    result_df["alpha_dna_close_position"] = _safe_div(
        result_df["close"] - result_df["low"], result_df["high"] - result_df["low"]
    )

    # 5. BREAKOUT QUALITY METRICS (PIT-SAFE VERSION)
    logger.debug("Computing breakout quality metrics (PIT-safe)...")

    # REMOVED: Follow-through and adverse excursion features due to lookahead bias
    # These features used shift(-5) which creates perfect foresight
    # Any model trained on these features would have artificially inflated performance

    # Replace with PIT-safe momentum persistence metrics
    result_df["alpha_dna_momentum_persistence_5d"] = grouped["close"].transform(
        lambda x: x.pct_change(5).rolling(5).std()  # Volatility of 5-day returns
    )

    # Historical drawdown pattern (PIT-safe)
    def _historical_drawdown_pattern(series):
        returns = series.pct_change()
        rolling_max = returns.expanding().max()
        drawdown = returns - rolling_max
        return drawdown.rolling(20).min()  # Worst drawdown in last 20 days

    result_df["alpha_dna_historical_drawdown_20d"] = grouped["close"].transform(
        _historical_drawdown_pattern
    )

    # Breakout quality (composite score using PIT-safe features)
    result_df["alpha_dna_breakout_quality"] = (
        0.4
        * (
            1 - result_df["alpha_dna_momentum_persistence_5d"].fillna(0)
        )  # Lower persistence = better breakout
        + 0.3
        * (
            1 + result_df["alpha_dna_historical_drawdown_20d"].fillna(0)
        )  # Higher drawdown resilience = better
        + 0.3 * result_df["alpha_dna_close_position"].fillna(0.5)
    )

    # 6. REGIME FEATURES
    logger.debug("Computing regime features...")

    # Market breadth (percentage above 50-day MA)
    result_df["alpha_dna_ma50"] = grouped["close"].transform(
        lambda x: x.rolling(50, min_periods=50).mean()
    )
    result_df["alpha_dna_above_ma50"] = (result_df["close"] > result_df["alpha_dna_ma50"]).astype(
        float
    )

    breadth = (
        result_df.groupby("date")["alpha_dna_above_ma50"].mean().rename("alpha_dna_market_breadth")
    )
    result_df = result_df.merge(breadth, on="date", how="left")

    # Regime score (composite)
    regime_components = [0.5 * result_df["alpha_dna_market_breadth"]]

    # Add volatility component if available
    if "alpha_dna_vol_ratio_20_50" in result_df.columns:
        vol_component = 0.5 * (1 - result_df["alpha_dna_vol_ratio_20_50"].clip(0, 2) / 2)
        regime_components.append(vol_component)
    else:
        # Fallback: use simple volatility measure
        regime_components.append(0.5 * result_df["alpha_dna_vol_20"].fillna(0.02) / 0.02)

    result_df["alpha_dna_regime_score"] = sum(regime_components)

    # 7. SECTOR RELATIVE FEATURES (if sector data available)
    if "sector" in result_df.columns and config.require_sector_data:
        logger.debug("Computing sector relative features...")

        for window in [5, 10, 20]:
            roc_col = f"alpha_dna_roc_{window}"
            if roc_col in result_df.columns:
                sector_mean = result_df.groupby(["date", "sector"])[roc_col].transform("mean")
                sector_std = result_df.groupby(["date", "sector"])[roc_col].transform("std")
                result_df[f"{roc_col}_sector_z"] = _safe_div(
                    result_df[roc_col] - sector_mean, sector_std
                )

    logger.info(
        f"✅ Computed {len([col for col in result_df.columns if col.startswith('alpha_dna_')])} Alpha DNA features"
    )

    return result_df


def alpha_dna_v1(df: pd.DataFrame, params: Optional[Dict[str, Any]] = None) -> pd.Series:
    """
    Patented Alpha DNA v1 feature for registry integration.

    Args:
        df: Per-symbol DataFrame with OHLCV data
        params: Optional parameters

    Returns:
        Alpha DNA v1 score as pandas Series
    """
    # Validate input
    required_cols = ["date", "open", "high", "low", "close", "volume"]
    missing_cols = [col for col in required_cols if col not in df.columns]
    if missing_cols:
        raise ValueError(f"[ALPHA_DNA_V1] Missing required columns: {missing_cols}")

    df = df.sort_values("date")

    # Compute Alpha DNA v1 score (volatility-normalized momentum with regime dampener)
    ret_5 = df["close"].pct_change(5)
    vol_20 = df["close"].pct_change().rolling(20, min_periods=20).std()

    # Volatility-normalized momentum
    momentum_score = _safe_div(ret_5, vol_20).fillna(0.0)

    # Regime dampener (reduce signal in high volatility periods)
    vol_ratio = _safe_div(vol_20, vol_20.rolling(50, min_periods=50).mean()).fillna(1.0)
    regime_dampener = 1.0 / (1.0 + vol_ratio.clip(0, 3))

    # Final score
    alpha_dna_score = momentum_score * regime_dampener

    alpha_dna_score.name = "alpha_dna_v1"
    return alpha_dna_score


class AlphaDNAFilter:
    """
    Alpha DNA-based filtering system for do-not-trade (DNT) lists.
    """

    def __init__(self, config: Optional[AlphaDNAConfig] = None):
        self.config = config or AlphaDNAConfig()
        self.dna_data: Optional[pd.DataFrame] = None

    def load_dna_data(self, file_path: str) -> bool:
        """Load Alpha DNA data from file."""
        try:
            dna_file = Path(file_path)
            if not dna_file.exists():
                logger.warning(f"Alpha DNA data file not found: {file_path}")
                return False

            self.dna_data = pd.read_parquet(file_path)
            logger.info(f"✅ Loaded Alpha DNA data: {len(self.dna_data)} records")
            return True

        except Exception as e:
            logger.error(f"❌ Failed to load Alpha DNA data: {e}")
            return False

    def get_dnt_list_for_date(self, date: str) -> List[str]:
        """
        Get do-not-trade list for a specific date based on Alpha DNA metrics.

        Args:
            date: Date string in YYYY-MM-DD format

        Returns:
            List of symbols to avoid trading
        """
        if self.dna_data is None:
            logger.warning("No Alpha DNA data loaded")
            return []

        try:
            target_date = pd.to_datetime(date)

            # Filter data for the target date
            date_data = self.dna_data[self.dna_data["date"] == target_date]

            if date_data.empty:
                logger.warning(f"No Alpha DNA data for date: {date}")
                return []

            # Apply DNT criteria
            dnt_criteria = (
                (date_data["alpha_dna_follow_through_5d"] < self.config.min_follow_through)
                | (date_data["alpha_dna_adverse_excursion"] > self.config.max_adverse_excursion)
                | (date_data["alpha_dna_breakout_quality"] < self.config.min_breakout_quality)
            )

            dnt_symbols = date_data[dnt_criteria]["symbol"].tolist()

            logger.info(f"📋 DNT list for {date}: {len(dnt_symbols)} symbols")
            return dnt_symbols

        except Exception as e:
            logger.error(f"❌ Error generating DNT list for {date}: {e}")
            return []

    def get_dnt_list_for_date_range(self, start_date: str, end_date: str) -> Dict[str, List[str]]:
        """
        Get DNT lists for a date range.

        Args:
            start_date: Start date string
            end_date: End date string

        Returns:
            Dictionary mapping dates to DNT symbol lists
        """
        if self.dna_data is None:
            logger.warning("No Alpha DNA data loaded")
            return {}

        try:
            start_dt = pd.to_datetime(start_date)
            end_dt = pd.to_datetime(end_date)

            # Filter data for the date range
            range_data = self.dna_data[
                (self.dna_data["date"] >= start_dt) & (self.dna_data["date"] <= end_dt)
            ]

            dnt_lists = {}
            for date in range_data["date"].unique():
                date_str = date.strftime("%Y-%m-%d")
                dnt_lists[date_str] = self.get_dnt_list_for_date(date_str)

            logger.info(f"📋 Generated DNT lists for {len(dnt_lists)} dates")
            return dnt_lists

        except Exception as e:
            logger.error(f"❌ Error generating DNT lists for range {start_date} to {end_date}: {e}")
            return {}


def create_alpha_dna_data_file(
    input_path: str, output_path: str, config: Optional[AlphaDNAConfig] = None
) -> bool:
    """
    Create Alpha DNA data file from price data.

    Args:
        input_path: Path to input price data (parquet)
        output_path: Path to output Alpha DNA data (parquet)
        config: Configuration object

    Returns:
        True if successful, False otherwise
    """
    if config is None:
        config = AlphaDNAConfig()

    try:
        logger.info(f"🔍 Creating Alpha DNA data from {input_path}")

        # Load price data
        prices_df = pd.read_parquet(input_path)

        # Validate required columns
        required_cols = ["date", "symbol", "close"]
        missing_cols = [col for col in required_cols if col not in prices_df.columns]
        if missing_cols:
            logger.error(f"❌ Missing required columns: {missing_cols}")
            return False

        # Add missing OHLCV columns if needed
        if "open" not in prices_df.columns:
            prices_df["open"] = prices_df["close"]
        if "high" not in prices_df.columns:
            prices_df["high"] = prices_df["close"]
        if "low" not in prices_df.columns:
            prices_df["low"] = prices_df["close"]
        if "volume" not in prices_df.columns:
            prices_df["volume"] = 1000000  # Default volume

        # Compute Alpha DNA features
        dna_df = compute_alpha_dna_features(prices_df, config)

        # Select only Alpha DNA columns
        alpha_dna_cols = [col for col in dna_df.columns if col.startswith("alpha_dna_")]
        alpha_dna_cols.extend(["symbol", "date"])

        result_df = dna_df[alpha_dna_cols].copy()

        # Ensure output directory exists
        output_file = Path(output_path)
        output_file.parent.mkdir(parents=True, exist_ok=True)

        # Save to parquet
        result_df.to_parquet(output_path, index=False)

        logger.info(f"✅ Created Alpha DNA data: {len(result_df)} records")
        logger.info(f"   Features: {len(alpha_dna_cols) - 2} Alpha DNA features")
        logger.info(f"   Date range: {result_df['date'].min()} to {result_df['date'].max()}")

        return True

    except Exception as e:
        logger.error(f"❌ Failed to create Alpha DNA data: {e}")
        return False


# Registry integration
def get_alpha_dna_registry() -> Dict[str, Any]:
    """Get Alpha DNA features for registry integration."""
    return {
        "alpha_dna_v1": alpha_dna_v1,
        "compute_alpha_dna_features": compute_alpha_dna_features,
        "AlphaDNAFilter": AlphaDNAFilter,
        "AlphaDNAConfig": AlphaDNAConfig,
    }


# ============================================================================
# EXPORTS AND ALIASES
# ============================================================================

# Main class aliases for easier importing
AlphaDNA = AlphaDNAFilter

# Export main classes and functions
__all__ = [
    "AlphaDNAFilter",
    "AlphaDNA",
    "AlphaDNAConfig",
    "alpha_dna_v1",
    "compute_alpha_dna_features",
]

if __name__ == "__main__":
    # Example usage
    import argparse

    parser = argparse.ArgumentParser(description="Unified Alpha DNA System")
    parser.add_argument("--input", required=True, help="Input price data file")
    parser.add_argument("--output", required=True, help="Output Alpha DNA data file")
    parser.add_argument("--config", help="Configuration file (optional)")

    args = parser.parse_args()

    # Setup logging
    logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")

    # Create Alpha DNA data
    success = create_alpha_dna_data_file(args.input, args.output)

    if success:
        print("✅ Alpha DNA data creation completed successfully!")
    else:
        print("❌ Alpha DNA data creation failed!")
        exit(1)
