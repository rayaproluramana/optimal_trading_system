"""
Technical Indicators - Single Responsibility Component
PIT-safe, deterministic, no lookahead bias.
"""

import pandas as pd
import numpy as np
import logging
from typing import Dict, Any, Optional

logger = logging.getLogger(__name__)


class TechnicalIndicators:
    """
    Single responsibility: Compute technical indicators.
    No hard-coded scoring, no discretionary logic, just pure calculations.
    """

    @staticmethod
    def rsi(series: pd.Series, window: int = 14) -> pd.Series:
        """
        Compute RSI (Relative Strength Index).
        PIT-safe, deterministic.
        """
        delta = series.diff()
        gain = (delta.where(delta > 0, 0)).rolling(window=window).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(window=window).mean()
        rs = gain / loss
        return 100 - (100 / (1 + rs))

    @staticmethod
    def macd(
        series: pd.Series, fast: int = 12, slow: int = 26, signal: int = 9
    ) -> Dict[str, pd.Series]:
        """
        Compute MACD (Moving Average Convergence Divergence).
        PIT-safe, deterministic.
        """
        ema_fast = series.ewm(span=fast).mean()
        ema_slow = series.ewm(span=slow).mean()
        macd_line = ema_fast - ema_slow
        signal_line = macd_line.ewm(span=signal).mean()
        histogram = macd_line - signal_line

        return {"macd": macd_line, "signal": signal_line, "histogram": histogram}

    @staticmethod
    def bollinger_bands(
        series: pd.Series, window: int = 20, num_std: float = 2
    ) -> Dict[str, pd.Series]:
        """
        Compute Bollinger Bands.
        PIT-safe, deterministic.
        """
        sma = series.rolling(window).mean()
        std = series.rolling(window).std()
        upper = sma + (std * num_std)
        lower = sma - (std * num_std)

        return {
            "upper": upper,
            "middle": sma,
            "lower": lower,
            "position": (series - sma) / (std * num_std),  # Normalized position
        }

    @staticmethod
    def atr(high: pd.Series, low: pd.Series, close: pd.Series, window: int = 14) -> pd.Series:
        """
        Compute ATR (Average True Range).
        PIT-safe, deterministic.
        """
        tr1 = high - low
        tr2 = abs(high - close.shift(1))
        tr3 = abs(low - close.shift(1))
        tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
        return tr.rolling(window).mean()

    @staticmethod
    def stochastic(
        high: pd.Series, low: pd.Series, close: pd.Series, k_window: int = 14, d_window: int = 3
    ) -> Dict[str, pd.Series]:
        """
        Compute Stochastic Oscillator.
        PIT-safe, deterministic.
        """
        lowest_low = low.rolling(k_window).min()
        highest_high = high.rolling(k_window).max()
        k_percent = 100 * ((close - lowest_low) / (highest_high - lowest_low))
        d_percent = k_percent.rolling(d_window).mean()

        return {"k_percent": k_percent, "d_percent": d_percent}

    @staticmethod
    def williams_r(
        high: pd.Series, low: pd.Series, close: pd.Series, window: int = 14
    ) -> pd.Series:
        """
        Compute Williams %R.
        PIT-safe, deterministic.
        """
        highest_high = high.rolling(window).max()
        lowest_low = low.rolling(window).min()
        return -100 * ((highest_high - close) / (highest_high - lowest_low))

    @staticmethod
    def cci(high: pd.Series, low: pd.Series, close: pd.Series, window: int = 20) -> pd.Series:
        """
        Compute CCI (Commodity Channel Index).
        PIT-safe, deterministic.
        """
        typical_price = (high + low + close) / 3
        sma = typical_price.rolling(window).mean()
        mad = typical_price.rolling(window).apply(lambda x: np.mean(np.abs(x - x.mean())))
        return (typical_price - sma) / (0.015 * mad)

    @staticmethod
    def roc(series: pd.Series, window: int = 12) -> pd.Series:
        """
        Compute ROC (Rate of Change).
        PIT-safe, deterministic.
        """
        return series.pct_change(window) * 100

    @staticmethod
    def momentum(series: pd.Series, window: int = 10) -> pd.Series:
        """
        Compute Momentum.
        PIT-safe, deterministic.
        """
        return series / series.shift(window) - 1

    @staticmethod
    def adx(high: pd.Series, low: pd.Series, close: pd.Series, window: int = 14) -> pd.Series:
        """
        Compute ADX (Average Directional Index).
        PIT-safe, deterministic.
        """
        # Calculate True Range
        tr1 = high - low
        tr2 = abs(high - close.shift(1))
        tr3 = abs(low - close.shift(1))
        tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)

        # Calculate Directional Movement
        dm_plus = np.where((high.diff() > low.diff().abs()) & (high.diff() > 0), high.diff(), 0)
        dm_minus = np.where(
            (low.diff().abs() > high.diff()) & (low.diff() < 0), low.diff().abs(), 0
        )

        dm_plus = pd.Series(dm_plus, index=high.index)
        dm_minus = pd.Series(dm_minus, index=low.index)

        # Smooth the values
        tr_smooth = tr.rolling(window).mean()
        dm_plus_smooth = dm_plus.rolling(window).mean()
        dm_minus_smooth = dm_minus.rolling(window).mean()

        # Calculate DI+ and DI-
        di_plus = 100 * (dm_plus_smooth / tr_smooth)
        di_minus = 100 * (dm_minus_smooth / tr_smooth)

        # Calculate DX
        dx = 100 * abs(di_plus - di_minus) / (di_plus + di_minus)

        # Calculate ADX
        adx = dx.rolling(window).mean()

        return adx


def compute_all_indicators(df: pd.DataFrame) -> pd.DataFrame:
    """
    Compute all technical indicators for a DataFrame.
    PIT-safe, deterministic, no lookahead bias.
    """
    logger.info("Computing all technical indicators...")

    result_df = df.copy()
    indicators = TechnicalIndicators()

    # Group by symbol for time-series operations
    grouped = result_df.groupby("symbol")

    # RSI
    result_df["rsi_14"] = grouped["close"].transform(indicators.rsi)

    # MACD
    macd_results = grouped["close"].transform(indicators.macd)
    if isinstance(macd_results, dict):
        result_df["macd"] = macd_results["macd"]
        result_df["macd_signal"] = macd_results["signal"]
        result_df["macd_histogram"] = macd_results["histogram"]
    else:
        result_df["macd"] = macd_results

    # Bollinger Bands
    bb_results = grouped["close"].transform(indicators.bollinger_bands)
    if isinstance(bb_results, dict):
        result_df["bb_position"] = bb_results["position"]
    else:
        result_df["bb_position"] = bb_results

    # ATR
    result_df["atr_14"] = grouped.apply(
        lambda x: indicators.atr(x["high"], x["low"], x["close"])
    ).reset_index(level=0, drop=True)
    result_df["atr_normalized"] = result_df["atr_14"] / result_df["close"]

    # Stochastic
    stoch_results = grouped.apply(
        lambda x: indicators.stochastic(x["high"], x["low"], x["close"])
    ).reset_index(level=0, drop=True)
    if isinstance(stoch_results, dict):
        result_df["stoch_k"] = stoch_results["k_percent"]
        result_df["stoch_d"] = stoch_results["d_percent"]
    else:
        result_df["stoch_k"] = stoch_results

    # Williams %R
    result_df["williams_r"] = grouped.apply(
        lambda x: indicators.williams_r(x["high"], x["low"], x["close"])
    ).reset_index(level=0, drop=True)

    # CCI
    result_df["cci"] = grouped.apply(
        lambda x: indicators.cci(x["high"], x["low"], x["close"])
    ).reset_index(level=0, drop=True)

    # ROC
    result_df["roc_12"] = grouped["close"].transform(lambda x: indicators.roc(x, 12))

    # Momentum
    result_df["momentum_10"] = grouped["close"].transform(lambda x: indicators.momentum(x, 10))

    # ADX
    result_df["adx"] = grouped.apply(
        lambda x: indicators.adx(x["high"], x["low"], x["close"])
    ).reset_index(level=0, drop=True)

    logger.info(
        f"Computed {len([col for col in result_df.columns if col not in df.columns])} technical indicators"
    )
    return result_df
