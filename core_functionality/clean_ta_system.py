#!/usr/bin/env python3
"""
Clean TA System
===============

Pure technical analysis system without hard-coded scoring logic.
Implements only raw numerical indicators and boolean patterns.

Architecture:
- Raw numerical indicators (RSI, MACD, Bollinger Bands, ATR)
- Boolean pattern detection (Doji, Hammer, etc.)
- No hard-coded scoring or discretionary logic
- PIT-safe feature generation
- Single responsibility components
"""

import logging
import pandas as pd
import numpy as np
from typing import Dict, List, Optional, Any, Tuple
from datetime import datetime, timedelta
import warnings

warnings.filterwarnings("ignore")

logger = logging.getLogger(__name__)


class CleanTASystem:
    """
    Clean technical analysis system.

    Focuses on pure TA signal generation without hard-coded scoring.
    All indicators output raw numerical values for ML consumption.
    """

    def __init__(self, symbols: List[str], start_date: datetime, end_date: datetime):
        """
        Initialize clean TA system.

        Args:
            symbols: List of symbols to analyze
            start_date: Start date for analysis
            end_date: End date for analysis
        """
        self.symbols = symbols
        self.start_date = start_date
        self.end_date = end_date

        logger.info(f"CleanTASystem initialized for {len(symbols)} symbols")

    def compute_raw_indicators(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Compute raw technical indicators.

        Returns raw numerical values without any scoring logic.
        """
        logger.info("Computing raw technical indicators...")

        result_df = df.copy()
        grouped = result_df.groupby("symbol")

        # RSI (Raw numerical value 0-100)
        def _rsi(series, window=14):
            delta = series.diff()
            gain = (delta.where(delta > 0, 0)).rolling(window=window).mean()
            loss = (-delta.where(delta < 0, 0)).rolling(window=window).mean()
            rs = gain / loss
            return 100 - (100 / (1 + rs))

        result_df["rsi_14"] = grouped["close"].transform(_rsi)

        # MACD (Raw numerical value)
        def _macd(series):
            ema_12 = series.ewm(span=12).mean()
            ema_26 = series.ewm(span=26).mean()
            return ema_12 - ema_26

        result_df["macd"] = grouped["close"].transform(_macd)

        # Bollinger Bands Position (Raw numerical value)
        def _bb_position(series, window=20, num_std=2):
            sma = series.rolling(window).mean()
            std = series.rolling(window).std()
            return (series - sma) / (std * num_std)

        result_df["bb_position"] = grouped["close"].transform(_bb_position)

        # ATR (Raw numerical value)
        def _atr(high, low, close, window=14):
            tr1 = high - low
            tr2 = abs(high - close.shift(1))
            tr3 = abs(low - close.shift(1))
            tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
            return tr.rolling(window).mean()

        result_df["atr"] = grouped.apply(
            lambda x: _atr(x["high"], x["low"], x["close"])
        ).reset_index(level=0, drop=True)

        # Normalized ATR
        result_df["atr_norm"] = result_df["atr"] / result_df["close"]

        # Moving Averages (Raw numerical values)
        result_df["sma_5"] = grouped["close"].transform(lambda x: x.rolling(5).mean())
        result_df["sma_20"] = grouped["close"].transform(lambda x: x.rolling(20).mean())
        result_df["sma_50"] = grouped["close"].transform(lambda x: x.rolling(50).mean())

        # EMA Crossovers (Raw numerical values)
        result_df["ema_5"] = grouped["close"].transform(lambda x: x.ewm(span=5).mean())
        result_df["ema_13"] = grouped["close"].transform(lambda x: x.ewm(span=13).mean())
        result_df["ema_21"] = grouped["close"].transform(lambda x: x.ewm(span=21).mean())

        # EMA Crossover Signals (Raw numerical values)
        result_df["ema_5_13_cross"] = result_df["ema_5"] - result_df["ema_13"]
        result_df["ema_13_21_cross"] = result_df["ema_13"] - result_df["ema_21"]

        # Volatility-adjusted Momentum (Raw numerical values)
        result_df["momentum_5d"] = grouped["close"].transform(lambda x: x.pct_change(5))
        result_df["momentum_20d"] = grouped["close"].transform(lambda x: x.pct_change(20))
        result_df["volatility_5d"] = grouped["close"].transform(
            lambda x: x.pct_change().rolling(5).std()
        )
        result_df["volatility_20d"] = grouped["close"].transform(
            lambda x: x.pct_change().rolling(20).std()
        )

        # Volatility-adjusted momentum
        result_df["vol_adj_mom_5d"] = result_df["momentum_5d"] / (result_df["volatility_5d"] + 1e-8)
        result_df["vol_adj_mom_20d"] = result_df["momentum_20d"] / (
            result_df["volatility_20d"] + 1e-8
        )

        # MA Spreads (Raw numerical values)
        result_df["ma_spread_5_20"] = (result_df["sma_5"] - result_df["sma_20"]) / result_df[
            "sma_20"
        ]
        result_df["ma_spread_20_50"] = (result_df["sma_20"] - result_df["sma_50"]) / result_df[
            "sma_50"
        ]

        # Volume Features (Raw numerical values)
        result_df["volume_sma_20"] = grouped["volume"].transform(lambda x: x.rolling(20).mean())
        result_df["volume_ratio"] = result_df["volume"] / result_df["volume_sma_20"]

        # Price Position Features (Raw numerical values)
        result_df["price_position_5d"] = (result_df["close"] - result_df["sma_5"]) / result_df[
            "sma_5"
        ]
        result_df["price_position_20d"] = (result_df["close"] - result_df["sma_20"]) / result_df[
            "sma_20"
        ]

        # High-Low Features (Raw numerical values)
        result_df["hl_ratio"] = (result_df["high"] - result_df["low"]) / result_df["close"]
        result_df["close_position"] = (result_df["close"] - result_df["low"]) / (
            result_df["high"] - result_df["low"]
        )

        logger.info("Raw technical indicators computed")
        return result_df

    def detect_patterns(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Detect price patterns.

        Returns boolean flags (1/0) for pattern detection.
        """
        logger.info("Detecting price patterns...")

        result_df = df.copy()
        grouped = result_df.groupby("symbol")

        # Doji Pattern (Boolean flag)
        def _doji(open_price, high, low, close, threshold=0.1):
            body_size = abs(close - open_price)
            total_range = high - low
            doji_ratio = body_size / (total_range + 1e-8)
            return (doji_ratio < threshold) & (total_range > 0)

        result_df["pattern_doji"] = (
            grouped.apply(lambda x: _doji(x["open"], x["high"], x["low"], x["close"]))
            .reset_index(level=0, drop=True)
            .astype(int)
        )

        # Hammer Pattern (Boolean flag)
        def _hammer(open_price, high, low, close, threshold=0.3):
            body_size = abs(close - open_price)
            lower_shadow = np.minimum(open_price, close) - low
            upper_shadow = high - np.maximum(open_price, close)
            return (
                (body_size < threshold * (high - low))
                & (lower_shadow > 2 * body_size)
                & (upper_shadow < 0.5 * body_size)
            )

        result_df["pattern_hammer"] = (
            grouped.apply(lambda x: _hammer(x["open"], x["high"], x["low"], x["close"]))
            .reset_index(level=0, drop=True)
            .astype(int)
        )

        # Shooting Star Pattern (Boolean flag)
        def _shooting_star(open_price, high, low, close, threshold=0.3):
            body_size = abs(close - open_price)
            lower_shadow = np.minimum(open_price, close) - low
            upper_shadow = high - np.maximum(open_price, close)
            return (
                (body_size < threshold * (high - low))
                & (upper_shadow > 2 * body_size)
                & (lower_shadow < 0.5 * body_size)
            )

        result_df["pattern_shooting_star"] = (
            grouped.apply(lambda x: _shooting_star(x["open"], x["high"], x["low"], x["close"]))
            .reset_index(level=0, drop=True)
            .astype(int)
        )

        # Engulfing Pattern (Boolean flag)
        def _engulfing(open_price, high, low, close):
            prev_open = open_price.shift(1)
            prev_close = close.shift(1)

            bullish_engulfing = (
                (prev_close < prev_open)  # Previous candle bearish
                & (close > open_price)  # Current candle bullish
                & (open_price < prev_close)  # Current open below previous close
                & (close > prev_open)  # Current close above previous open
            )

            bearish_engulfing = (
                (prev_close > prev_open)  # Previous candle bullish
                & (close < open_price)  # Current candle bearish
                & (open_price > prev_close)  # Current open above previous close
                & (close < prev_open)  # Current close below previous open
            )

            return bullish_engulfing | bearish_engulfing

        result_df["pattern_engulfing"] = (
            grouped.apply(lambda x: _engulfing(x["open"], x["high"], x["low"], x["close"]))
            .reset_index(level=0, drop=True)
            .astype(int)
        )

        logger.info("Price patterns detected")
        return result_df

    def compute_volatility_regime_features(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Compute volatility regime features.

        Returns raw numerical values for volatility regime analysis.
        """
        logger.info("Computing volatility regime features...")

        result_df = df.copy()
        grouped = result_df.groupby("symbol")

        # Historical Volatility Percentile
        vol_20d = grouped["close"].transform(lambda x: x.pct_change().rolling(20).std())
        result_df["vol_percentile_20d"] = vol_20d.rolling(252).rank(pct=True)

        # Volatility Compression
        result_df["vol_compression"] = vol_20d / vol_20d.rolling(252).mean()

        # Volatility Squeeze Score
        def _volatility_squeeze(high, low, close, window=20):
            hl_range = high - low
            hl_range_sma = hl_range.rolling(window).mean()
            hl_range_std = hl_range.rolling(window).std()

            bb_upper = hl_range_sma + (hl_range_std * 2)
            bb_lower = hl_range_sma - (hl_range_std * 2)

            squeeze = (hl_range < bb_lower).astype(int)
            return squeeze

        result_df["vol_squeeze"] = grouped.apply(
            lambda x: _volatility_squeeze(x["high"], x["low"], x["close"])
        ).reset_index(level=0, drop=True)

        logger.info("Volatility regime features computed")
        return result_df

    def compute_volume_flow_features(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Compute volume flow features.

        Returns raw numerical values for volume analysis.
        """
        logger.info("Computing volume flow features...")

        result_df = df.copy()
        grouped = result_df.groupby("symbol")

        # On-Balance Volume (OBV)
        def _obv(close, volume):
            obv = np.where(
                close > close.shift(1), volume, np.where(close < close.shift(1), -volume, 0)
            )
            return pd.Series(obv, index=close.index).cumsum()

        result_df["obv"] = grouped.apply(lambda x: _obv(x["close"], x["volume"])).reset_index(
            level=0, drop=True
        )

        # OBV Trend
        result_df["obv_trend_5d"] = grouped["obv"].transform(
            lambda x: x.rolling(5).apply(
                lambda y: np.polyfit(range(len(y)), y, 1)[0] if len(y) >= 2 else 0
            )
        )

        # Volume Weighted Average Price (VWAP)
        def _vwap(high, low, close, volume):
            typical_price = (high + low + close) / 3
            return (typical_price * volume).cumsum() / volume.cumsum()

        result_df["vwap"] = grouped.apply(
            lambda x: _vwap(x["high"], x["low"], x["close"], x["volume"])
        ).reset_index(level=0, drop=True)

        # Price relative to VWAP
        result_df["price_vwap_ratio"] = result_df["close"] / result_df["vwap"]

        # Volume Confirmation
        result_df["volume_confirmation"] = (
            (result_df["volume"] > result_df["volume_sma_20"])
            & (result_df["close"] > result_df["close"].shift(1))
        ).astype(int)

        logger.info("Volume flow features computed")
        return result_df

    def compute_relative_strength_features(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Compute relative strength features.

        Returns raw numerical values for relative strength analysis.
        """
        logger.info("Computing relative strength features...")

        result_df = df.copy()
        grouped = result_df.groupby("symbol")

        # Price Acceleration
        result_df["price_acceleration"] = grouped["close"].transform(
            lambda x: x.pct_change().diff()
        )

        # Breakout Detection
        result_df["breakout_20d"] = grouped["close"].transform(
            lambda x: (x > x.rolling(20).max().shift(1)).astype(int)
        )

        # Distance to High/Low
        result_df["distance_to_high_5d"] = grouped["close"].transform(
            lambda x: (x.rolling(5).max() - x) / x
        )

        result_df["distance_to_low_5d"] = grouped["close"].transform(
            lambda x: (x - x.rolling(5).min()) / x
        )

        logger.info("Relative strength features computed")
        return result_df

    def generate_feature_matrix(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Generate complete feature matrix.

        Returns all features without any hard-coded scoring.
        """
        logger.info("Generating complete feature matrix...")

        # Compute all feature categories
        df = self.compute_raw_indicators(df)
        df = self.detect_patterns(df)
        df = self.compute_volatility_regime_features(df)
        df = self.compute_volume_flow_features(df)
        df = self.compute_relative_strength_features(df)

        # Select feature columns (exclude metadata)
        feature_cols = [
            col
            for col in df.columns
            if col not in ["symbol", "date", "open", "high", "low", "close", "volume"]
        ]

        # Create feature matrix
        feature_matrix = df[["symbol", "date"] + feature_cols].copy()

        # Convert all feature columns to numeric
        for col in feature_cols:
            feature_matrix[col] = pd.to_numeric(feature_matrix[col], errors="coerce")

        # Fill NaN values with 0
        feature_matrix[feature_cols] = feature_matrix[feature_cols].fillna(0)

        # Replace inf values with 0
        feature_matrix[feature_cols] = feature_matrix[feature_cols].replace([np.inf, -np.inf], 0)

        logger.info(f"Feature matrix generated with {len(feature_cols)} features")
        return feature_matrix

    def run_complete_analysis(self, df: pd.DataFrame) -> Dict[str, Any]:
        """
        Run complete TA analysis.

        Returns feature matrix and analysis results.
        """
        logger.info("Running complete TA analysis...")

        # Generate feature matrix
        feature_matrix = self.generate_feature_matrix(df)

        # Calculate feature statistics
        feature_cols = [col for col in feature_matrix.columns if col not in ["symbol", "date"]]

        feature_stats = {}
        for col in feature_cols:
            feature_stats[col] = {
                "mean": feature_matrix[col].mean(),
                "std": feature_matrix[col].std(),
                "min": feature_matrix[col].min(),
                "max": feature_matrix[col].max(),
                "non_zero_pct": (feature_matrix[col] != 0).mean(),
            }

        results = {
            "feature_matrix": feature_matrix,
            "feature_stats": feature_stats,
            "n_features": len(feature_cols),
            "n_observations": len(feature_matrix),
        }

        logger.info("Complete TA analysis finished")
        return results


def create_clean_ta_system(
    symbols: List[str], start_date: datetime, end_date: datetime
) -> CleanTASystem:
    """
    Factory function to create clean TA system.

    Args:
        symbols: List of symbols to analyze
        start_date: Start date for analysis
        end_date: End date for analysis

    Returns:
        CleanTASystem instance
    """
    return CleanTASystem(symbols, start_date, end_date)


def main():
    """Test the clean TA system."""
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    )

    # Test configuration
    symbols = ["AAPL", "MSFT", "GOOGL", "AMZN", "TSLA"]
    start_date = datetime.now() - timedelta(days=252)
    end_date = datetime.now()

    try:
        # Create clean TA system
        ta_system = create_clean_ta_system(symbols, start_date, end_date)

        # Mock data for testing
        n_days = 100
        n_symbols = len(symbols)

        df = pd.DataFrame(
            {
                "date": pd.date_range(start_date, periods=n_days).repeat(n_symbols),
                "symbol": symbols * n_days,
                "open": np.random.uniform(100, 200, n_days * n_symbols),
                "high": np.random.uniform(100, 200, n_days * n_symbols),
                "low": np.random.uniform(100, 200, n_days * n_symbols),
                "close": np.random.uniform(100, 200, n_days * n_symbols),
                "volume": np.random.uniform(1000000, 10000000, n_days * n_symbols),
            }
        )

        # Run analysis
        results = ta_system.run_complete_analysis(df)

        # Print results
        print("=" * 80)
        print("CLEAN TA SYSTEM RESULTS")
        print("=" * 80)
        print(f"Features: {results['n_features']}")
        print(f"Observations: {results['n_observations']}")
        print(f"Feature Matrix Shape: {results['feature_matrix'].shape}")
        print("=" * 80)

        # Show feature statistics
        print("\nFeature Statistics:")
        for feature, stats in list(results["feature_stats"].items())[:5]:
            print(f"{feature}: mean={stats['mean']:.4f}, std={stats['std']:.4f}")

    except Exception as e:
        logger.error(f"Clean TA system test failed: {e}")
        raise


if __name__ == "__main__":
    main()
