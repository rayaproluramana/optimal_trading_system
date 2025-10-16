#!/usr/bin/env python3
"""
Volatility Regime Features
==========================

High-value features for predicting breakouts by capturing volatility regimes.
Breakouts behave differently in low-volatility and high-volatility environments.

Features Implemented:
1. Historical Volatility Percentile - Identifies volatility compression (squeeze)
2. GARCH Volatility Forecast - Sophisticated volatility prediction
3. Volatility Regime Classification - Categorizes current market state
4. Volatility Breakout Signals - Detects volatility expansion patterns

Usage:
------
from core_functionality.volatility_regime_features import compute_volatility_regime_features
df_with_features = compute_volatility_regime_features(df)
"""

import numpy as np
import pandas as pd
import logging
from typing import Dict, Any, Optional, Tuple
from scipy import stats
import warnings

warnings.filterwarnings("ignore")

logger = logging.getLogger(__name__)


def historical_volatility_percentile(
    df: pd.DataFrame, short_window: int = 20, long_window: int = 252
) -> pd.Series:
    """
    Calculate historical volatility percentile to identify volatility compression.

    A value near 0 indicates extreme compression (a "squeeze"), which often
    precedes an explosive move. A value near 1 indicates high volatility.

    Args:
        df: DataFrame with 'close' column
        short_window: Rolling window for current volatility (default: 20 days)
        long_window: Historical window for percentile calculation (default: 252 days)

    Returns:
        Series with volatility percentile values (0-1)
    """
    try:
        # Calculate returns
        returns = df["close"].pct_change().dropna()

        # Calculate rolling volatility (standard deviation)
        rolling_vol = returns.rolling(window=short_window).std()

        # Calculate percentile rank over longer historical period
        vol_percentile = rolling_vol.rolling(window=long_window).rank(pct=True)

        # Handle edge cases
        vol_percentile = vol_percentile.fillna(0.5)  # Neutral if insufficient data

        logger.debug(
            f"Historical volatility percentile calculated: mean={vol_percentile.mean():.3f}"
        )
        return vol_percentile

    except Exception as e:
        logger.error(f"Failed to calculate historical volatility percentile: {e}")
        return pd.Series(0.5, index=df.index)


def garch_volatility_forecast(
    df: pd.DataFrame, window: int = 60, forecast_horizon: int = 5
) -> pd.Series:
    """
    Calculate GARCH(1,1) volatility forecast for sophisticated volatility prediction.

    A breakout signal that occurs when GARCH is forecasting an expansion of
    volatility is a much higher-quality signal.

    Args:
        df: DataFrame with 'close' column
        window: Rolling window for GARCH estimation (default: 60 days)
        forecast_horizon: Days ahead to forecast (default: 5 days)

    Returns:
        Series with GARCH volatility forecasts
    """
    try:
        # Calculate returns
        returns = df["close"].pct_change().dropna()

        # Simple GARCH(1,1) approximation using rolling variance
        # This is a simplified version - full GARCH would require optimization
        rolling_var = returns.rolling(window=window).var()

        # GARCH(1,1) components
        alpha = 0.1  # ARCH coefficient
        beta = 0.85  # GARCH coefficient
        omega = 0.05  # Constant term

        # Calculate GARCH variance forecast
        garch_var = pd.Series(index=returns.index, dtype=float)

        for i in range(window, len(returns)):
            # Use previous period's variance and squared returns
            prev_var = (
                rolling_var.iloc[i - 1] if not pd.isna(rolling_var.iloc[i - 1]) else returns.var()
            )
            prev_return_sq = returns.iloc[i - 1] ** 2

            # GARCH(1,1) formula: σ²_t = ω + α * ε²_{t-1} + β * σ²_{t-1}
            garch_var.iloc[i] = omega + alpha * prev_return_sq + beta * prev_var

        # Convert to volatility (standard deviation)
        garch_vol = np.sqrt(garch_var)

        # Forward-fill missing values
        garch_vol = garch_vol.fillna(method="ffill").fillna(returns.std())

        logger.debug(f"GARCH volatility forecast calculated: mean={garch_vol.mean():.4f}")
        return garch_vol

    except Exception as e:
        logger.error(f"Failed to calculate GARCH volatility forecast: {e}")
        return pd.Series(df["close"].pct_change().std(), index=df.index)


def volatility_regime_classification(
    df: pd.DataFrame, window: int = 20, low_threshold: float = 0.3, high_threshold: float = 0.7
) -> pd.Series:
    """
    Classify current volatility regime based on historical percentiles.

    Regimes:
    - Low Volatility (0): Compression/squeeze phase
    - Normal Volatility (1): Typical market conditions
    - High Volatility (2): Expansion/stress phase

    Args:
        df: DataFrame with 'close' column
        window: Rolling window for volatility calculation
        low_threshold: Below this percentile = low volatility
        high_threshold: Above this percentile = high volatility

    Returns:
        Series with regime classifications (0, 1, 2)
    """
    try:
        # Get volatility percentile
        vol_percentile = historical_volatility_percentile(df, window)

        # Classify regimes
        regime = pd.Series(index=vol_percentile.index, dtype=int)
        regime[vol_percentile < low_threshold] = 0  # Low volatility
        regime[(vol_percentile >= low_threshold) & (vol_percentile <= high_threshold)] = 1  # Normal
        regime[vol_percentile > high_threshold] = 2  # High volatility

        # Fill missing values with normal regime
        regime = regime.fillna(1)

        logger.debug(f"Volatility regime classification: {regime.value_counts().to_dict()}")
        return regime

    except Exception as e:
        logger.error(f"Failed to classify volatility regime: {e}")
        return pd.Series(1, index=df.index)  # Default to normal regime


def volatility_breakout_signal(
    df: pd.DataFrame, compression_window: int = 20, expansion_threshold: float = 1.5
) -> pd.Series:
    """
    Detect volatility breakout signals when compression ends.

    Identifies periods where volatility expands significantly after a
    period of compression, often preceding price breakouts.

    Args:
        df: DataFrame with 'close' column
        compression_window: Window to measure compression
        expansion_threshold: Multiplier for expansion detection

    Returns:
        Series with breakout signals (0 or 1)
    """
    try:
        # Calculate returns and volatility
        returns = df["close"].pct_change().dropna()
        rolling_vol = returns.rolling(window=compression_window).std()

        # Calculate volatility ratio (current vs recent average)
        vol_ratio = rolling_vol / rolling_vol.rolling(window=compression_window).mean()

        # Detect breakout: volatility expansion above threshold
        breakout_signal = (vol_ratio > expansion_threshold).astype(int)

        # Only signal on transitions (avoid continuous signals)
        breakout_signal = breakout_signal.diff().clip(0, 1)

        logger.debug(f"Volatility breakout signals: {breakout_signal.sum()} detected")
        return breakout_signal.fillna(0)

    except Exception as e:
        logger.error(f"Failed to calculate volatility breakout signal: {e}")
        return pd.Series(0, index=df.index)


def volatility_squeeze_score(
    df: pd.DataFrame,
    bb_window: int = 20,
    bb_std: float = 2.0,
    kc_window: int = 20,
    kc_mult: float = 1.5,
) -> pd.Series:
    """
    Calculate volatility squeeze score using Bollinger Bands and Keltner Channels.

    A squeeze occurs when Bollinger Bands are inside Keltner Channels,
    indicating low volatility that often precedes explosive moves.

    Args:
        df: DataFrame with 'high', 'low', 'close' columns
        bb_window: Bollinger Bands window
        bb_std: Bollinger Bands standard deviation multiplier
        kc_window: Keltner Channels window
        kc_mult: Keltner Channels ATR multiplier

    Returns:
        Series with squeeze scores (0-1, higher = more compressed)
    """
    try:
        # Bollinger Bands
        bb_middle = df["close"].rolling(window=bb_window).mean()
        bb_std_val = df["close"].rolling(window=bb_window).std()
        bb_upper = bb_middle + (bb_std_val * bb_std)
        bb_lower = bb_middle - (bb_std_val * bb_std)
        bb_width = bb_upper - bb_lower

        # Keltner Channels
        tr1 = df["high"] - df["low"]
        tr2 = abs(df["high"] - df["close"].shift(1))
        tr3 = abs(df["low"] - df["close"].shift(1))
        tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
        atr = tr.rolling(window=kc_window).mean()

        kc_middle = df["close"].rolling(window=kc_window).mean()
        kc_upper = kc_middle + (atr * kc_mult)
        kc_lower = kc_middle - (atr * kc_mult)
        kc_width = kc_upper - kc_lower

        # Squeeze score: BB width relative to KC width
        squeeze_score = bb_width / kc_width

        # Normalize to 0-1 range
        squeeze_score = np.clip(squeeze_score, 0, 1)

        logger.debug(f"Volatility squeeze score calculated: mean={squeeze_score.mean():.3f}")
        return squeeze_score.fillna(0.5)

    except Exception as e:
        logger.error(f"Failed to calculate volatility squeeze score: {e}")
        return pd.Series(0.5, index=df.index)


def compute_volatility_regime_features(df: pd.DataFrame) -> pd.DataFrame:
    """
    Compute comprehensive volatility regime features.

    Args:
        df: DataFrame with OHLCV data

    Returns:
        DataFrame with added volatility regime features
    """
    try:
        result_df = df.copy()

        # Ensure required columns exist
        required_cols = ["close"]
        missing_cols = [col for col in required_cols if col not in df.columns]
        if missing_cols:
            logger.error(f"Missing required columns: {missing_cols}")
            return result_df

        # Add high, low columns if missing (for squeeze calculation)
        if "high" not in result_df.columns:
            result_df["high"] = result_df["close"]
        if "low" not in result_df.columns:
            result_df["low"] = result_df["close"]

        logger.info("Computing volatility regime features...")

        # 1. Historical Volatility Percentile
        result_df["vol_percentile_20d"] = historical_volatility_percentile(
            result_df, short_window=20, long_window=252
        )

        # 2. GARCH Volatility Forecast
        result_df["garch_vol_forecast"] = garch_volatility_forecast(
            result_df, window=60, forecast_horizon=5
        )

        # 3. Volatility Regime Classification
        result_df["vol_regime"] = volatility_regime_classification(
            result_df, window=20, low_threshold=0.3, high_threshold=0.7
        )

        # 4. Volatility Breakout Signal
        result_df["vol_breakout_signal"] = volatility_breakout_signal(
            result_df, compression_window=20, expansion_threshold=1.5
        )

        # 5. Volatility Squeeze Score
        result_df["vol_squeeze_score"] = volatility_squeeze_score(
            result_df, bb_window=20, bb_std=2.0, kc_window=20, kc_mult=1.5
        )

        # 6. Additional volatility features
        returns = result_df["close"].pct_change()

        # Rolling volatility (multiple windows)
        result_df["vol_5d"] = returns.rolling(5).std()
        result_df["vol_10d"] = returns.rolling(10).std()
        result_df["vol_20d"] = returns.rolling(20).std()
        result_df["vol_60d"] = returns.rolling(60).std()

        # Volatility ratio (current vs historical)
        result_df["vol_ratio_5_20"] = result_df["vol_5d"] / result_df["vol_20d"]
        result_df["vol_ratio_10_60"] = result_df["vol_10d"] / result_df["vol_60d"]

        # Volatility momentum
        result_df["vol_momentum_5d"] = result_df["vol_20d"].pct_change(5)
        result_df["vol_momentum_10d"] = result_df["vol_20d"].pct_change(10)

        logger.info(
            f"✅ Volatility regime features computed: {len([col for col in result_df.columns if col.startswith('vol_')])} features"
        )

        return result_df

    except Exception as e:
        logger.error(f"Failed to compute volatility regime features: {e}")
        return df


def main():
    """Test the volatility regime features."""
    # Create sample data
    dates = pd.date_range("2020-01-01", periods=500, freq="D")
    np.random.seed(42)

    # Generate sample price data with varying volatility
    returns = np.random.normal(0.001, 0.02, 500)  # 2% daily volatility
    prices = 100 * np.exp(np.cumsum(returns))

    df = pd.DataFrame(
        {
            "date": dates,
            "close": prices,
            "high": prices * (1 + np.abs(np.random.normal(0, 0.01, 500))),
            "low": prices * (1 - np.abs(np.random.normal(0, 0.01, 500))),
            "volume": np.random.randint(1000000, 10000000, 500),
        }
    )

    # Compute features
    df_with_features = compute_volatility_regime_features(df)

    # Display results
    vol_features = [col for col in df_with_features.columns if col.startswith("vol_")]
    print(f"Volatility features computed: {len(vol_features)}")
    print(f"Features: {vol_features}")

    # Show sample statistics
    print("\nSample statistics:")
    print(df_with_features[vol_features].describe())


if __name__ == "__main__":
    main()

