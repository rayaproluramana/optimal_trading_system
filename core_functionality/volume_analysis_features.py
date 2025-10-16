#!/usr/bin/env python3
"""
Advanced Volume & Flow Analysis Features
========================================

High-value features for predicting breakouts by analyzing volume patterns.
Volume confirms price - breakouts on high volume are more likely to succeed.

Features Implemented:
1. On-Balance Volume (OBV) - Trend confirmation tool
2. Volume-Weighted Average Price (VWAP) - Institutional benchmark
3. Volume Breakout Signals - Unusual volume activity detection
4. Volume-Price Trend (VPT) - Advanced volume-price relationship
5. Accumulation/Distribution Line - Money flow analysis
6. Volume Rate of Change - Volume momentum analysis

Usage:
------
from core_functionality.volume_analysis_features import compute_volume_analysis_features
df_with_features = compute_volume_analysis_features(df)
"""

import numpy as np
import pandas as pd
import logging
from typing import Dict, Any, Optional, Tuple
import warnings

warnings.filterwarnings("ignore")

logger = logging.getLogger(__name__)


def on_balance_volume(df: pd.DataFrame, window: int = 14) -> pd.Series:
    """
    Calculate On-Balance Volume (OBV) for trend confirmation.

    OBV is a powerful confirmation tool. A price breakout on a rising OBV
    trend is far more reliable. Look for divergences where price makes a
    new high but OBV does not.

    Args:
        df: DataFrame with 'close' and 'volume' columns
        window: Smoothing window for OBV trend

    Returns:
        Series with OBV values
    """
    try:
        close = df["close"]
        volume = df["volume"]

        # Calculate price change direction
        price_change = close.diff()

        # OBV calculation
        obv = pd.Series(index=close.index, dtype=float)
        obv.iloc[0] = volume.iloc[0]  # Initialize with first volume

        for i in range(1, len(close)):
            if price_change.iloc[i] > 0:
                obv.iloc[i] = obv.iloc[i - 1] + volume.iloc[i]
            elif price_change.iloc[i] < 0:
                obv.iloc[i] = obv.iloc[i - 1] - volume.iloc[i]
            else:
                obv.iloc[i] = obv.iloc[i - 1]

        # Smooth OBV with moving average
        obv_smooth = obv.rolling(window=window).mean()

        logger.debug(f"OBV calculated: mean={obv_smooth.mean():.0f}")
        return obv_smooth.fillna(method="bfill")

    except Exception as e:
        logger.error(f"Failed to calculate OBV: {e}")
        return pd.Series(0, index=df.index)


def volume_weighted_average_price(
    df: pd.DataFrame, window: int = 20, vwap_type: str = "daily"
) -> pd.Series:
    """
    Calculate Volume-Weighted Average Price (VWAP) as institutional benchmark.

    A stock's price relative to its daily, weekly, or monthly VWAP is a key
    institutional benchmark. A breakout above a long-term VWAP is a very
    strong signal of institutional accumulation.

    Args:
        df: DataFrame with 'high', 'low', 'close', 'volume' columns
        window: Rolling window for VWAP calculation
        vwap_type: Type of VWAP ('daily', 'weekly', 'monthly')

    Returns:
        Series with VWAP values
    """
    try:
        high = df["high"]
        low = df["low"]
        close = df["close"]
        volume = df["volume"]

        # Calculate typical price (HLC/3)
        typical_price = (high + low + close) / 3

        # Calculate VWAP
        if vwap_type == "daily":
            # Daily VWAP (resets each day)
            df_temp = df.copy()
            # Use UTC index date for grouping - handle both DatetimeIndex and RangeIndex
            if hasattr(df_temp.index, "date"):
                df_temp["date_group"] = df_temp.index.date
            else:
                # If no DatetimeIndex, create date groups from row numbers (fallback)
                df_temp["date_group"] = df_temp.index // 100  # Simple grouping fallback
            df_temp["typical_price"] = typical_price

            vwap = df_temp.groupby("date_group").apply(
                lambda x: (x["typical_price"] * x["volume"]).sum() / x["volume"].sum()
            )

            # Map back to original index
            vwap_series = pd.Series(index=df.index, dtype=float)

            for i, date_group in enumerate(df_temp["date_group"]):
                if date_group in vwap.index:
                    vwap_series.iloc[i] = vwap[date_group]

            vwap_series = vwap_series.fillna(method="ffill")

        else:
            # Rolling VWAP
            vwap_series = (typical_price * volume).rolling(window=window).sum() / volume.rolling(
                window=window
            ).sum()

        logger.debug(f"VWAP calculated: mean={vwap_series.mean():.2f}")
        return vwap_series.fillna(close)

    except Exception as e:
        logger.error(f"Failed to calculate VWAP: {e}")
        return df["close"]


def volume_price_trend(df: pd.DataFrame, window: int = 14) -> pd.Series:
    """
    Calculate Volume-Price Trend (VPT) for advanced volume-price relationship.

    VPT combines price and volume to show the relationship between the two.
    It's similar to OBV but uses percentage price changes instead of direction.

    Args:
        df: DataFrame with 'close' and 'volume' columns
        window: Smoothing window for VPT

    Returns:
        Series with VPT values
    """
    try:
        close = df["close"]
        volume = df["volume"]

        # Calculate percentage price change
        price_change_pct = close.pct_change()

        # VPT calculation
        vpt = pd.Series(index=close.index, dtype=float)
        vpt.iloc[0] = 0  # Initialize with 0

        for i in range(1, len(close)):
            vpt.iloc[i] = vpt.iloc[i - 1] + (price_change_pct.iloc[i] * volume.iloc[i])

        # Smooth VPT
        vpt_smooth = vpt.rolling(window=window).mean()

        logger.debug(f"VPT calculated: mean={vpt_smooth.mean():.0f}")
        return vpt_smooth.fillna(0)

    except Exception as e:
        logger.error(f"Failed to calculate VPT: {e}")
        return pd.Series(0, index=df.index)


def accumulation_distribution_line(df: pd.DataFrame, window: int = 14) -> pd.Series:
    """
    Calculate Accumulation/Distribution Line for money flow analysis.

    The A/D Line measures money flow by comparing the close price to the
    high-low range and multiplying by volume. It helps identify accumulation
    (buying) vs distribution (selling) phases.

    Args:
        df: DataFrame with 'high', 'low', 'close', 'volume' columns
        window: Smoothing window for A/D Line

    Returns:
        Series with A/D Line values
    """
    try:
        high = df["high"]
        low = df["low"]
        close = df["close"]
        volume = df["volume"]

        # Calculate Money Flow Multiplier
        mfm = ((close - low) - (high - close)) / (high - low)
        mfm = mfm.fillna(0)  # Handle division by zero

        # Calculate Money Flow Volume
        mfv = mfm * volume

        # Calculate A/D Line (cumulative sum)
        ad_line = mfv.cumsum()

        # Smooth A/D Line
        ad_smooth = ad_line.rolling(window=window).mean()

        logger.debug(f"A/D Line calculated: mean={ad_smooth.mean():.0f}")
        return ad_smooth.fillna(0)

    except Exception as e:
        logger.error(f"Failed to calculate A/D Line: {e}")
        return pd.Series(0, index=df.index)


def volume_rate_of_change(df: pd.DataFrame, window: int = 10) -> pd.Series:
    """
    Calculate Volume Rate of Change for volume momentum analysis.

    Measures the percentage change in volume over a specified period.
    High volume ROC often precedes significant price movements.

    Args:
        df: DataFrame with 'volume' column
        window: Period for rate of change calculation

    Returns:
        Series with volume ROC values
    """
    try:
        volume = df["volume"]

        # Calculate volume rate of change with infinite value protection
        vol_roc = volume.pct_change(periods=window) * 100

        # Replace infinite values with NaN, then fill with 0
        vol_roc = vol_roc.replace([np.inf, -np.inf], np.nan).fillna(0)

        # Clip extreme values to prevent outliers
        vol_roc = vol_roc.clip(-1000, 1000)

        logger.debug(f"Volume ROC calculated: mean={vol_roc.mean():.2f}%")
        return vol_roc

    except Exception as e:
        logger.error(f"Failed to calculate Volume ROC: {e}")
        return pd.Series(0, index=df.index)


def volume_breakout_signal(
    df: pd.DataFrame,
    volume_window: int = 20,
    price_window: int = 20,
    volume_threshold: float = 2.0,
    price_threshold: float = 0.02,
) -> pd.Series:
    """
    Detect volume breakout signals when volume and price break out together.

    Identifies periods where both volume and price show significant
    breakout patterns, indicating strong institutional interest.

    Args:
        df: DataFrame with 'close' and 'volume' columns
        volume_window: Window for volume analysis
        price_window: Window for price analysis
        volume_threshold: Volume breakout threshold (multiple of average)
        price_threshold: Price breakout threshold (percentage)

    Returns:
        Series with breakout signals (0 or 1)
    """
    try:
        close = df["close"]
        volume = df["volume"]

        # Calculate volume ratio (current vs average)
        avg_volume = volume.rolling(window=volume_window).mean()
        volume_ratio = volume / avg_volume

        # Calculate price momentum
        price_momentum = close.pct_change(periods=price_window)

        # Detect breakouts
        volume_breakout = volume_ratio > volume_threshold
        price_breakout = abs(price_momentum) > price_threshold

        # Combined breakout signal
        breakout_signal = (volume_breakout & price_breakout).astype(int)

        # Only signal on transitions
        breakout_signal = breakout_signal.diff().clip(0, 1)

        logger.debug(f"Volume breakout signals: {breakout_signal.sum()} detected")
        return breakout_signal.fillna(0)

    except Exception as e:
        logger.error(f"Failed to calculate volume breakout signal: {e}")
        return pd.Series(0, index=df.index)


def volume_divergence_signal(df: pd.DataFrame, window: int = 20) -> pd.Series:
    """
    Detect volume-price divergence signals.

    Identifies periods where price and volume trends diverge, which can
    signal potential reversals or continuation patterns.

    Args:
        df: DataFrame with 'close' and 'volume' columns
        window: Window for trend analysis

    Returns:
        Series with divergence signals (-1, 0, 1)
    """
    try:
        close = df["close"]
        volume = df["volume"]

        # Calculate price and volume trends
        price_trend = close.rolling(window=window).apply(
            lambda x: np.polyfit(range(len(x)), x, 1)[0]
        )
        volume_trend = volume.rolling(window=window).apply(
            lambda x: np.polyfit(range(len(x)), x, 1)[0]
        )

        # Detect divergences
        divergence = pd.Series(index=close.index, dtype=int)
        divergence[(price_trend > 0) & (volume_trend < 0)] = -1  # Bearish divergence
        divergence[(price_trend < 0) & (volume_trend > 0)] = 1  # Bullish divergence
        divergence[(price_trend * volume_trend) >= 0] = 0  # No divergence

        logger.debug(f"Volume divergence signals: {divergence.value_counts().to_dict()}")
        return divergence.fillna(0)

    except Exception as e:
        logger.error(f"Failed to calculate volume divergence signal: {e}")
        return pd.Series(0, index=df.index)


def compute_volume_analysis_features(df: pd.DataFrame) -> pd.DataFrame:
    """
    Compute comprehensive volume analysis features.

    Args:
        df: DataFrame with OHLCV data

    Returns:
        DataFrame with added volume analysis features
    """
    try:
        result_df = df.copy()

        # Ensure required columns exist
        required_cols = ["close", "volume"]
        missing_cols = [col for col in required_cols if col not in df.columns]
        if missing_cols:
            logger.error(f"Missing required columns: {missing_cols}")
            return result_df

        # Add high, low columns if missing
        if "high" not in result_df.columns:
            result_df["high"] = result_df["close"]
        if "low" not in result_df.columns:
            result_df["low"] = result_df["close"]

        logger.info("Computing volume analysis features...")

        # 1. On-Balance Volume
        result_df["obv"] = on_balance_volume(result_df, window=14)
        result_df["obv_trend"] = result_df["obv"].pct_change(5)  # 5-day OBV trend

        # 2. Volume-Weighted Average Price
        result_df["vwap_daily"] = volume_weighted_average_price(result_df, vwap_type="daily")
        result_df["vwap_20d"] = volume_weighted_average_price(
            result_df, window=20, vwap_type="rolling"
        )
        result_df["price_vs_vwap"] = result_df["close"] / result_df["vwap_20d"] - 1

        # 3. Volume-Price Trend
        result_df["vpt"] = volume_price_trend(result_df, window=14)
        result_df["vpt_trend"] = result_df["vpt"].pct_change(5)  # 5-day VPT trend

        # 4. Accumulation/Distribution Line
        result_df["ad_line"] = accumulation_distribution_line(result_df, window=14)
        result_df["ad_trend"] = result_df["ad_line"].pct_change(5)  # 5-day A/D trend

        # 5. Volume Rate of Change
        result_df["vol_roc_5d"] = volume_rate_of_change(result_df, window=5)
        result_df["vol_roc_10d"] = volume_rate_of_change(result_df, window=10)
        result_df["vol_roc_20d"] = volume_rate_of_change(result_df, window=20)

        # 6. Volume Breakout Signals
        result_df["vol_breakout_signal"] = volume_breakout_signal(
            result_df, volume_window=20, price_window=20, volume_threshold=2.0, price_threshold=0.02
        )

        # 7. Volume Divergence Signals
        result_df["vol_divergence"] = volume_divergence_signal(result_df, window=20)

        # 8. Additional volume features
        result_df["volume_ma_5"] = result_df["volume"].rolling(5).mean()
        result_df["volume_ma_20"] = result_df["volume"].rolling(20).mean()
        result_df["volume_ratio_5_20"] = result_df["volume_ma_5"] / result_df["volume_ma_20"]

        # Volume volatility
        result_df["vol_volatility"] = result_df["volume"].rolling(20).std()
        result_df["vol_volatility_ratio"] = result_df["vol_volatility"] / result_df["volume_ma_20"]

        # Price-volume correlation
        result_df["price_vol_corr"] = result_df["close"].rolling(20).corr(result_df["volume"])

        logger.info(
            f"✅ Volume analysis features computed: {len([col for col in result_df.columns if 'vol' in col or 'obv' in col or 'vwap' in col or 'vpt' in col or 'ad_' in col])} features"
        )

        return result_df

    except Exception as e:
        logger.error(f"Failed to compute volume analysis features: {e}")
        return df


def main():
    """Test the volume analysis features."""
    # Create sample data
    dates = pd.date_range("2020-01-01", periods=500, freq="D")
    np.random.seed(42)

    # Generate sample OHLCV data
    returns = np.random.normal(0.001, 0.02, 500)
    prices = 100 * np.exp(np.cumsum(returns))

    df = pd.DataFrame(
        {
            "date": dates,
            "open": prices,
            "high": prices * (1 + np.abs(np.random.normal(0, 0.01, 500))),
            "low": prices * (1 - np.abs(np.random.normal(0, 0.01, 500))),
            "close": prices,
            "volume": np.random.randint(1000000, 10000000, 500),
        }
    )

    # Compute features
    df_with_features = compute_volume_analysis_features(df)

    # Display results
    volume_features = [
        col
        for col in df_with_features.columns
        if "vol" in col or "obv" in col or "vwap" in col or "vpt" in col or "ad_" in col
    ]
    print(f"Volume features computed: {len(volume_features)}")
    print(f"Features: {volume_features}")

    # Show sample statistics
    print("\nSample statistics:")
    print(df_with_features[volume_features].describe())


if __name__ == "__main__":
    main()
