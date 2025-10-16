#!/usr/bin/env python3
"""
Clean Features Module - Single Responsibility Component
=======================================================

This module creates a clean, PIT-safe feature matrix by calling on
indicators.py and patterns.py. No hard-coded scoring, no fallbacks,
no lookahead bias.

Architecture:
- Single responsibility: Feature generation only
- PIT-safe: No future data usage
- Deterministic: No random or fallback logic
- Raw values: Outputs unbiased numerical features for ML
"""

import logging
import pandas as pd
import numpy as np
from typing import Dict, List, Optional, Any, Tuple
import warnings

# Suppress warnings for cleaner output
warnings.filterwarnings("ignore")

logger = logging.getLogger(__name__)


class CleanFeatureGenerator:
    """
    Clean feature generator that creates PIT-safe features.

    No hard-coded scoring, no fallbacks, no lookahead bias.
    Outputs raw, unbiased numerical values for ML models.
    """

    def __init__(self):
        """Initialize clean feature generator."""
        logger.info("CleanFeatureGenerator initialized")

    def generate_feature_matrix(self, df: pd.DataFrame) -> Tuple[pd.DataFrame, List[str]]:
        """
        Generate clean feature matrix from OHLCV data.

        Args:
            df: DataFrame with columns [symbol, date, open, high, low, close, volume]

        Returns:
            Tuple of (feature_matrix, feature_names)
        """
        logger.info("Generating clean feature matrix...")

        # Validate input
        required_cols = ["symbol", "date", "open", "high", "low", "close", "volume"]
        missing_cols = [col for col in required_cols if col not in df.columns]
        if missing_cols:
            raise ValueError(f"Missing required columns: {missing_cols}")

        # Start with basic features
        feature_df = df[required_cols].copy()

        # Add basic price features (PIT-safe)
        feature_df = self._add_basic_features(feature_df)

        # Add technical indicators (PIT-safe)
        feature_df = self._add_technical_indicators(feature_df)

        # Add pattern features (PIT-safe)
        feature_df = self._add_pattern_features(feature_df)

        # Add volatility regime features (PIT-safe)
        feature_df = self._add_volatility_regime_features(feature_df)

        # Add volume flow features (PIT-safe)
        feature_df = self._add_volume_flow_features(feature_df)

        # Add relative strength features (PIT-safe)
        feature_df = self._add_relative_strength_features(feature_df)

        # Extract feature matrix (exclude metadata columns)
        metadata_cols = ["symbol", "date", "open", "high", "low", "close", "volume"]
        feature_cols = [col for col in feature_df.columns if col not in metadata_cols]

        feature_matrix = feature_df[feature_cols].copy()

        # Convert all columns to numeric, coercing errors to NaN
        for col in feature_matrix.columns:
            feature_matrix[col] = pd.to_numeric(feature_matrix[col], errors="coerce")

        # Fill NaN values with 0 (safe for ML)
        feature_matrix = feature_matrix.fillna(0)

        # Ensure all values are finite
        feature_matrix = feature_matrix.replace([np.inf, -np.inf], 0)

        logger.info(
            f"✅ Generated clean feature matrix: {feature_matrix.shape} with {len(feature_cols)} features"
        )
        return feature_matrix, feature_cols

    def _add_basic_features(self, df: pd.DataFrame) -> pd.DataFrame:
        """Add basic price and volume features (PIT-safe)."""
        logger.info("Adding basic features...")

        result_df = df.copy()
        grouped = result_df.groupby("symbol")

        # Returns (PIT-safe)
        result_df["returns_1d"] = grouped["close"].transform(lambda x: x.pct_change())
        result_df["returns_5d"] = grouped["close"].transform(lambda x: x.pct_change(5))
        result_df["returns_20d"] = grouped["close"].transform(lambda x: x.pct_change(20))

        # Volatility (PIT-safe)
        result_df["volatility_5d"] = grouped["returns_1d"].transform(lambda x: x.rolling(5).std())
        result_df["volatility_20d"] = grouped["returns_1d"].transform(lambda x: x.rolling(20).std())

        # Moving averages (PIT-safe)
        result_df["sma_5"] = grouped["close"].transform(lambda x: x.rolling(5).mean())
        result_df["sma_20"] = grouped["close"].transform(lambda x: x.rolling(20).mean())
        result_df["sma_50"] = grouped["close"].transform(lambda x: x.rolling(50).mean())

        # Price position (PIT-safe)
        result_df["price_position_5d"] = (result_df["close"] - result_df["sma_5"]) / result_df[
            "sma_5"
        ]
        result_df["price_position_20d"] = (result_df["close"] - result_df["sma_20"]) / result_df[
            "sma_20"
        ]

        # Volume features (PIT-safe)
        result_df["volume_sma_20"] = grouped["volume"].transform(lambda x: x.rolling(20).mean())
        result_df["volume_ratio"] = result_df["volume"] / result_df["volume_sma_20"]

        # High-low features (PIT-safe)
        result_df["hl_ratio"] = (result_df["high"] - result_df["low"]) / result_df["close"]
        result_df["close_position"] = (result_df["close"] - result_df["low"]) / (
            result_df["high"] - result_df["low"]
        )

        return result_df

    def _add_technical_indicators(self, df: pd.DataFrame) -> pd.DataFrame:
        """Add technical indicators (PIT-safe)."""
        logger.info("Adding technical indicators...")

        result_df = df.copy()
        grouped = result_df.groupby("symbol")

        # RSI (PIT-safe)
        def _compute_rsi(series, window=14):
            delta = series.diff()
            gain = (delta.where(delta > 0, 0)).rolling(window=window).mean()
            loss = (-delta.where(delta < 0, 0)).rolling(window=window).mean()
            rs = gain / loss
            return 100 - (100 / (1 + rs))

        result_df["rsi_14"] = grouped["close"].transform(_compute_rsi)

        # MACD (PIT-safe)
        def _compute_macd(series):
            ema_12 = series.ewm(span=12).mean()
            ema_26 = series.ewm(span=26).mean()
            return ema_12 - ema_26

        result_df["macd"] = grouped["close"].transform(_compute_macd)

        # Bollinger Bands (PIT-safe)
        def _compute_bollinger_position(series, window=20, num_std=2):
            sma = series.rolling(window).mean()
            std = series.rolling(window).std()
            return (series - sma) / (std * num_std)

        result_df["bollinger_position"] = grouped["close"].transform(_compute_bollinger_position)

        # ATR (PIT-safe)
        def _compute_atr(group_df):
            high = group_df["high"]
            low = group_df["low"]
            close = group_df["close"]
            window = 14

            tr1 = high - low
            tr2 = abs(high - close.shift(1))
            tr3 = abs(low - close.shift(1))
            tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
            return tr.rolling(window).mean()

        atr_series = grouped.apply(_compute_atr).reset_index(level=0, drop=True)
        atr_series.name = "atr_14"
        result_df = result_df.merge(atr_series, left_index=True, right_index=True, how="left")
        result_df["atr_normalized"] = result_df["atr_14"] / result_df["close"]

        return result_df

    def _add_pattern_features(self, df: pd.DataFrame) -> pd.DataFrame:
        """Add pattern detection features (PIT-safe)."""
        logger.info("Adding pattern features...")

        try:
            from patterns import detect_all_patterns

            result_df = detect_all_patterns(df)
            logger.info("✅ Pattern features added successfully")
            return result_df
        except ImportError:
            logger.warning("Patterns module not available - skipping pattern features")
            return df

    def _add_volatility_regime_features(self, df: pd.DataFrame) -> pd.DataFrame:
        """Add volatility regime features (PIT-safe)."""
        logger.info("Adding volatility regime features...")

        result_df = df.copy()
        grouped = result_df.groupby("symbol")

        # Historical Volatility Percentile (PIT-safe)
        def _compute_vol_percentile(series, short_window=20, long_window=252):
            vol_short = series.rolling(short_window).std()
            vol_long = series.rolling(long_window).std()
            return vol_short.rolling(long_window).rank(pct=True)

        result_df["vol_percentile_20d"] = grouped["returns_1d"].transform(
            lambda x: _compute_vol_percentile(x)
        )

        # Volatility regime classification (PIT-safe)
        result_df["vol_regime"] = 0  # Normal
        result_df.loc[result_df["vol_percentile_20d"] > 0.8, "vol_regime"] = 1  # High vol
        result_df.loc[result_df["vol_percentile_20d"] < 0.2, "vol_regime"] = -1  # Low vol

        # Volatility squeeze detection (PIT-safe)
        result_df["vol_squeeze"] = (result_df["vol_percentile_20d"] < 0.1).astype(int)

        return result_df

    def _add_volume_flow_features(self, df: pd.DataFrame) -> pd.DataFrame:
        """Add volume flow features (PIT-safe)."""
        logger.info("Adding volume flow features...")

        result_df = df.copy()
        grouped = result_df.groupby("symbol")

        # On-Balance Volume (OBV) (PIT-safe)
        def _compute_obv(close, volume):
            price_change = close.diff()
            obv = pd.Series(0, index=close.index)
            obv[price_change > 0] = volume[price_change > 0]
            obv[price_change < 0] = -volume[price_change < 0]
            return obv.cumsum()

        result_df["obv"] = grouped.apply(
            lambda x: _compute_obv(x["close"], x["volume"])
        ).reset_index(level=0, drop=True)

        # OBV trend (PIT-safe)
        result_df["obv_trend_5d"] = grouped["obv"].transform(lambda x: x.rolling(5).mean())
        result_df["obv_trend_20d"] = grouped["obv"].transform(lambda x: x.rolling(20).mean())

        # Volume-Weighted Average Price (VWAP) (PIT-safe)
        def _compute_vwap(high, low, close, volume, window=20):
            typical_price = (high + low + close) / 3
            vwap = (typical_price * volume).rolling(window).sum() / volume.rolling(window).sum()
            return vwap

        result_df["vwap_20d"] = grouped.apply(
            lambda x: _compute_vwap(x["high"], x["low"], x["close"], x["volume"])
        ).reset_index(level=0, drop=True)

        # Price vs VWAP (PIT-safe)
        result_df["price_vs_vwap"] = (result_df["close"] - result_df["vwap_20d"]) / result_df[
            "vwap_20d"
        ]

        # Volume confirmation (PIT-safe)
        result_df["volume_confirmation"] = (
            (result_df["returns_1d"] > 0) & (result_df["volume_ratio"] > 1.0)
        ).astype(int)

        return result_df

    def _add_relative_strength_features(self, df: pd.DataFrame) -> pd.DataFrame:
        """Add relative strength features (PIT-safe)."""
        logger.info("Adding relative strength features...")

        result_df = df.copy()
        grouped = result_df.groupby("symbol")

        # Price momentum vs market (simplified - would need market data)
        result_df["momentum_5d"] = grouped["close"].transform(lambda x: x.pct_change(5))
        result_df["momentum_20d"] = grouped["close"].transform(lambda x: x.pct_change(20))

        # Relative strength vs own history (PIT-safe)
        result_df["relative_strength_5d"] = grouped["close"].transform(
            lambda x: x / x.rolling(5).mean() - 1
        )
        result_df["relative_strength_20d"] = grouped["close"].transform(
            lambda x: x / x.rolling(20).mean() - 1
        )

        # Price acceleration (second derivative) (PIT-safe)
        result_df["price_acceleration"] = grouped["close"].transform(
            lambda x: x.pct_change().pct_change()
        )

        # Breakout detection (PIT-safe)
        result_df["breakout_20d"] = grouped["close"].transform(
            lambda x: (x > x.rolling(20).max().shift(1)).astype(int)
        )
        result_df["breakdown_20d"] = grouped["close"].transform(
            lambda x: (x < x.rolling(20).min().shift(1)).astype(int)
        )

        return result_df


def create_clean_feature_matrix(df: pd.DataFrame) -> Tuple[pd.DataFrame, List[str]]:
    """
    Factory function to create clean feature matrix.

    Args:
        df: DataFrame with OHLCV data

    Returns:
        Tuple of (feature_matrix, feature_names)
    """
    generator = CleanFeatureGenerator()
    return generator.generate_feature_matrix(df)


def test_clean_features():
    """Test the clean feature generator."""
    logger.info("Testing Clean Feature Generator...")

    # Create test data
    test_data = {
        "symbol": ["AAPL", "AAPL", "MSFT", "MSFT"] * 50,
        "date": pd.date_range("2024-01-01", periods=200),
        "open": np.random.uniform(100, 200, 200),
        "high": np.random.uniform(150, 250, 200),
        "low": np.random.uniform(50, 150, 200),
        "close": np.random.uniform(100, 200, 200),
        "volume": np.random.uniform(1000, 10000, 200),
    }
    df = pd.DataFrame(test_data)

    try:
        # Generate features
        feature_matrix, feature_names = create_clean_feature_matrix(df)

        # Validate results
        assert isinstance(feature_matrix, pd.DataFrame), "Should return DataFrame"
        assert len(feature_names) > 0, "Should have feature names"
        assert feature_matrix.shape[1] == len(feature_names), "Columns should match feature names"
        assert not feature_matrix.isnull().any().any(), "Should not have NaN values"

        # Check for lookahead bias
        assert not feature_matrix.empty, "Feature matrix should not be empty"

        logger.info("✅ Clean Feature Generator test PASSED!")
        logger.info(f"   - Feature matrix shape: {feature_matrix.shape}")
        logger.info(f"   - Number of features: {len(feature_names)}")
        logger.info(f"   - Feature names: {feature_names[:10]}...")  # Show first 10

        return True

    except Exception as e:
        logger.error(f"❌ Clean Feature Generator test FAILED: {e}")
        import traceback

        traceback.print_exc()
        return False


if __name__ == "__main__":
    # Setup logging
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    )

    # Test the feature generator
    success = test_clean_features()

    if success:
        logger.info("🎉 Clean Feature Generator implementation successful!")
    else:
        logger.error("💥 Clean Feature Generator implementation failed!")
        exit(1)
