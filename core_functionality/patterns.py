"""
Pattern Detection - Single Responsibility Component
PIT-safe, deterministic, no lookahead bias.
"""

import pandas as pd
import numpy as np
import logging
from typing import Dict, Any, Optional, List

logger = logging.getLogger(__name__)


class PatternDetector:
    """
    Single responsibility: Detect price patterns.
    No hard-coded scoring, no discretionary logic, just pure pattern detection.
    """

    @staticmethod
    def detect_doji(
        open_price: pd.Series,
        high: pd.Series,
        low: pd.Series,
        close: pd.Series,
        threshold: float = 0.1,
    ) -> pd.Series:
        """
        Detect Doji patterns.
        PIT-safe, deterministic.
        """
        body_size = abs(close - open_price)
        total_range = high - low
        doji_ratio = body_size / (total_range + 1e-8)  # Avoid division by zero
        return (doji_ratio < threshold) & (total_range > 0)

    @staticmethod
    def detect_hammer(
        open_price: pd.Series,
        high: pd.Series,
        low: pd.Series,
        close: pd.Series,
        threshold: float = 0.3,
    ) -> pd.Series:
        """
        Detect Hammer patterns.
        PIT-safe, deterministic.
        """
        body_size = abs(close - open_price)
        lower_shadow = np.minimum(open_price, close) - low
        upper_shadow = high - np.maximum(open_price, close)

        # Hammer: small body, long lower shadow, little/no upper shadow
        is_hammer = (
            (body_size < threshold * (high - low))  # Small body
            & (lower_shadow > 2 * body_size)  # Long lower shadow
            & (upper_shadow < 0.5 * body_size)  # Little upper shadow
        )

        return is_hammer

    @staticmethod
    def detect_shooting_star(
        open_price: pd.Series,
        high: pd.Series,
        low: pd.Series,
        close: pd.Series,
        threshold: float = 0.3,
    ) -> pd.Series:
        """
        Detect Shooting Star patterns.
        PIT-safe, deterministic.
        """
        body_size = abs(close - open_price)
        lower_shadow = np.minimum(open_price, close) - low
        upper_shadow = high - np.maximum(open_price, close)

        # Shooting Star: small body, long upper shadow, little/no lower shadow
        is_shooting_star = (
            (body_size < threshold * (high - low))  # Small body
            & (upper_shadow > 2 * body_size)  # Long upper shadow
            & (lower_shadow < 0.5 * body_size)  # Little lower shadow
        )

        return is_shooting_star

    @staticmethod
    def detect_engulfing(
        open_price: pd.Series, high: pd.Series, low: pd.Series, close: pd.Series, window: int = 2
    ) -> pd.Series:
        """
        Detect Engulfing patterns.
        PIT-safe, deterministic.
        """
        # Bullish Engulfing: current green candle engulfs previous red candle
        prev_open = open_price.shift(1)
        prev_close = close.shift(1)
        prev_red = prev_close < prev_open
        curr_green = close > open_price

        bullish_engulfing = (
            prev_red
            & curr_green
            & (open_price < prev_close)  # Current open below previous close
            & (close > prev_open)  # Current close above previous open
        )

        # Bearish Engulfing: current red candle engulfs previous green candle
        prev_green = prev_close > prev_open
        curr_red = close < open_price

        bearish_engulfing = (
            prev_green
            & curr_red
            & (open_price > prev_close)  # Current open above previous close
            & (close < prev_open)  # Current close below previous open
        )

        return pd.Series(
            {"bullish_engulfing": bullish_engulfing, "bearish_engulfing": bearish_engulfing}
        )

    @staticmethod
    def detect_marubozu(
        open_price: pd.Series,
        high: pd.Series,
        low: pd.Series,
        close: pd.Series,
        threshold: float = 0.05,
    ) -> pd.Series:
        """
        Detect Marubozu patterns (no shadows).
        PIT-safe, deterministic.
        """
        body_size = abs(close - open_price)
        total_range = high - low
        shadow_ratio = (total_range - body_size) / (total_range + 1e-8)

        return shadow_ratio < threshold

    @staticmethod
    def detect_gaps(
        open_price: pd.Series,
        high: pd.Series,
        low: pd.Series,
        close: pd.Series,
        threshold: float = 0.02,
    ) -> pd.Series:
        """
        Detect price gaps.
        PIT-safe, deterministic.
        """
        prev_high = high.shift(1)
        prev_low = low.shift(1)

        # Gap up: current low > previous high
        gap_up = (low > prev_high) & ((low - prev_high) / prev_high > threshold)

        # Gap down: current high < previous low
        gap_down = (high < prev_low) & ((prev_low - high) / prev_low > threshold)

        return pd.Series({"gap_up": gap_up, "gap_down": gap_down})

    @staticmethod
    def detect_breakouts(
        high: pd.Series, low: pd.Series, close: pd.Series, window: int = 20, threshold: float = 0.02
    ) -> pd.Series:
        """
        Detect breakouts from recent highs/lows.
        PIT-safe, deterministic.
        """
        # Resistance breakout: close above recent high
        recent_high = high.rolling(window).max().shift(1)  # Exclude current bar
        resistance_breakout = (close > recent_high) & (
            (close - recent_high) / recent_high > threshold
        )

        # Support breakdown: close below recent low
        recent_low = low.rolling(window).min().shift(1)  # Exclude current bar
        support_breakdown = (close < recent_low) & ((recent_low - close) / recent_low > threshold)

        return pd.Series(
            {"resistance_breakout": resistance_breakout, "support_breakdown": support_breakdown}
        )

    @staticmethod
    def detect_trend_changes(close: pd.Series, window: int = 10) -> pd.Series:
        """
        Detect trend changes using moving averages.
        PIT-safe, deterministic.
        """
        sma_short = close.rolling(window).mean()
        sma_long = close.rolling(window * 2).mean()

        # Trend change: short MA crosses long MA
        prev_short = sma_short.shift(1)
        prev_long = sma_long.shift(1)

        bullish_cross = (sma_short > sma_long) & (prev_short <= prev_long)
        bearish_cross = (sma_short < sma_long) & (prev_short >= prev_long)

        return pd.Series({"bullish_cross": bullish_cross, "bearish_cross": bearish_cross})

    @staticmethod
    def detect_volume_patterns(volume: pd.Series, close: pd.Series, window: int = 20) -> pd.Series:
        """
        Detect volume patterns.
        PIT-safe, deterministic.
        """
        volume_sma = volume.rolling(window).mean()
        volume_ratio = volume / volume_sma

        # High volume
        high_volume = volume_ratio > 2.0

        # Volume spike
        volume_std = volume.rolling(window).std()
        volume_spike = volume > (volume_sma + 2 * volume_std)

        # Volume confirmation (price and volume move in same direction)
        price_change = close.pct_change()
        volume_change = volume.pct_change()
        volume_confirmation = (price_change * volume_change) > 0

        return pd.Series(
            {
                "high_volume": high_volume,
                "volume_spike": volume_spike,
                "volume_confirmation": volume_confirmation,
            }
        )


def detect_all_patterns(df: pd.DataFrame) -> pd.DataFrame:
    """
    Detect all price patterns for a DataFrame.
    PIT-safe, deterministic, no lookahead bias.
    """
    logger.info("Detecting all price patterns...")

    result_df = df.copy()
    detector = PatternDetector()

    # Group by symbol for time-series operations
    # Handle both MultiIndex and regular DataFrame cases
    if isinstance(result_df.index, pd.MultiIndex) and "symbol" in result_df.index.names:
        # For MultiIndex DataFrames, group by the symbol level
        grouped = result_df.groupby(level="symbol")
    else:
        # For regular DataFrames, group by the symbol column
        grouped = result_df.groupby("symbol")

    # Doji
    doji_results = grouped.apply(
        lambda x: detector.detect_doji(x["open"], x["high"], x["low"], x["close"])
    ).reset_index(level=0, drop=True)
    if isinstance(doji_results, pd.Series):
        result_df["pattern_doji"] = doji_results
    else:
        # Handle case where apply returns DataFrame - take first column or flatten
        result_df["pattern_doji"] = doji_results.iloc[:, 0] if len(doji_results.columns) > 0 else False

    # Hammer
    hammer_results = grouped.apply(
        lambda x: detector.detect_hammer(x["open"], x["high"], x["low"], x["close"])
    ).reset_index(level=0, drop=True)
    if isinstance(hammer_results, pd.Series):
        result_df["pattern_hammer"] = hammer_results
    else:
        # Handle case where apply returns DataFrame - take first column or flatten
        result_df["pattern_hammer"] = hammer_results.iloc[:, 0] if len(hammer_results.columns) > 0 else False

    # Shooting Star
    shooting_star_results = grouped.apply(
        lambda x: detector.detect_shooting_star(x["open"], x["high"], x["low"], x["close"])
    ).reset_index(level=0, drop=True)
    if isinstance(shooting_star_results, pd.Series):
        result_df["pattern_shooting_star"] = shooting_star_results
    else:
        # Handle case where apply returns DataFrame - take first column or flatten
        result_df["pattern_shooting_star"] = shooting_star_results.iloc[:, 0] if len(shooting_star_results.columns) > 0 else False

    # Engulfing
    engulfing_results = grouped.apply(
        lambda x: detector.detect_engulfing(x["open"], x["high"], x["low"], x["close"])
    ).reset_index(level=0, drop=True)
    if isinstance(engulfing_results, pd.Series):
        result_df["pattern_bullish_engulfing"] = engulfing_results
        result_df["pattern_bearish_engulfing"] = engulfing_results
    else:
        result_df["pattern_bullish_engulfing"] = engulfing_results["bullish_engulfing"]
        result_df["pattern_bearish_engulfing"] = engulfing_results["bearish_engulfing"]

    # Marubozu
    marubozu_results = grouped.apply(
        lambda x: detector.detect_marubozu(x["open"], x["high"], x["low"], x["close"])
    ).reset_index(level=0, drop=True)
    if isinstance(marubozu_results, pd.Series):
        result_df["pattern_marubozu"] = marubozu_results
    else:
        # Handle case where apply returns DataFrame - take first column or flatten
        result_df["pattern_marubozu"] = marubozu_results.iloc[:, 0] if len(marubozu_results.columns) > 0 else False

    # Gaps
    gap_results = grouped.apply(
        lambda x: detector.detect_gaps(x["open"], x["high"], x["low"], x["close"])
    ).reset_index(level=0, drop=True)
    if isinstance(gap_results, pd.Series):
        result_df["pattern_gap_up"] = gap_results
        result_df["pattern_gap_down"] = gap_results
    else:
        result_df["pattern_gap_up"] = gap_results["gap_up"]
        result_df["pattern_gap_down"] = gap_results["gap_down"]

    # Breakouts
    breakout_results = grouped.apply(
        lambda x: detector.detect_breakouts(x["high"], x["low"], x["close"])
    ).reset_index(level=0, drop=True)
    if isinstance(breakout_results, pd.Series):
        result_df["pattern_resistance_breakout"] = breakout_results
        result_df["pattern_support_breakdown"] = breakout_results
    else:
        result_df["pattern_resistance_breakout"] = breakout_results["resistance_breakout"]
        result_df["pattern_support_breakdown"] = breakout_results["support_breakdown"]

    # Trend Changes
    trend_results = grouped.apply(lambda x: detector.detect_trend_changes(x["close"])).reset_index(
        level=0, drop=True
    )
    if isinstance(trend_results, pd.Series):
        result_df["pattern_bullish_cross"] = trend_results
        result_df["pattern_bearish_cross"] = trend_results
    else:
        result_df["pattern_bullish_cross"] = trend_results["bullish_cross"]
        result_df["pattern_bearish_cross"] = trend_results["bearish_cross"]

    # Volume Patterns
    volume_results = grouped.apply(
        lambda x: detector.detect_volume_patterns(x["volume"], x["close"])
    ).reset_index(level=0, drop=True)
    if isinstance(volume_results, pd.Series):
        result_df["pattern_high_volume"] = volume_results
        result_df["pattern_volume_spike"] = volume_results
        result_df["pattern_volume_confirmation"] = volume_results
    else:
        result_df["pattern_high_volume"] = volume_results["high_volume"]
        result_df["pattern_volume_spike"] = volume_results["volume_spike"]
        result_df["pattern_volume_confirmation"] = volume_results["volume_confirmation"]

    logger.info(
        f"Detected {len([col for col in result_df.columns if col.startswith('pattern_')])} price patterns"
    )
    return result_df
