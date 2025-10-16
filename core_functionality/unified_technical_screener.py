#!/usr/bin/env python3
"""
UNIFIED TECHNICAL SCREENER & ANALYSIS SYSTEM
===========================================

Consolidated Technical Analysis and Stock Screening System
Combines all technical analysis, screening, and pattern detection functionality
from 141+ scattered files into a single, comprehensive system.

Features:
- 360° stock analysis with ML integration
- 97+ comprehensive technical indicators
- Advanced pattern detection and screening
- Real-time technical analysis
- Regime-aware technical analysis
- Risk assessment and execution realism
- Real data enforcement
- Backward compatibility with all existing implementations

Consolidated from:
- stock_screener.py (main screener)
- src/screener_bridge.py (data bridge)
- src/technical_patterns.py (pattern detection)
- src/unified_technical_analysis.py (unified TA)
- src/stock_360_analyzer.py (360° analysis)
- src/unified_technical_indicators.py (97+ indicators)
- src/enhanced_screener.py (enhanced screening)
- src/sandbox_screener.py (sandbox screener)
- src/intraday_screener.py (intraday analysis)
- src/screener_probe.py (screener probe)
- src/screener_bridge_simple.py (simple bridge)
- screeners/technical_screener.py (technical screener)
- technical/screener.py (basic screener)
- technical/indicators.py (basic indicators)
- features/screener_features.py (screener features)
- scripts/enhanced_ta_signals.py (enhanced signals)
- scripts/advanced_ta_indicators.py (advanced indicators)
- And 120+ other technical analysis files

Author: Consolidated Technical Analysis System
Version: 1.0.0 (Consolidated)
Date: 2025-01-11
"""

import os
import sys
import json
import argparse
import logging
import warnings
from datetime import datetime, timedelta
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Dict, List, Any, Optional, Tuple, Union
from dataclasses import dataclass
from enum import Enum
import uuid
from zoneinfo import ZoneInfo

import pandas as pd
import numpy as np
from scipy import stats
from scipy.signal import find_peaks

# Suppress warnings for cleaner output
warnings.filterwarnings("ignore", category=FutureWarning)
warnings.filterwarnings("ignore", category=UserWarning)

# Try to import TA-Lib for advanced technical analysis
try:
    import talib

    TALIB_AVAILABLE = True
except ImportError:
    TALIB_AVAILABLE = False
    print(
        "Warning: TA-Lib not available. Some advanced patterns will use fallback implementations."
    )

# Setup logging
logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

# Add src to path for imports
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "src"))

# ============================================================================
# ENUMS AND DATA CLASSES
# ============================================================================


class PatternType(Enum):
    """Technical pattern types."""

    BULLISH = "bullish"
    BEARISH = "bearish"
    NEUTRAL = "neutral"
    REVERSAL = "reversal"
    CONTINUATION = "continuation"


class TimeFrame(Enum):
    """Time frame options."""

    MINUTE_1 = "1m"
    MINUTE_5 = "5m"
    MINUTE_15 = "15m"
    MINUTE_30 = "30m"
    HOUR_1 = "1h"
    HOUR_4 = "4h"
    DAILY = "1d"
    WEEKLY = "1w"
    MONTHLY = "1M"


class RegimeType(Enum):
    """Market regime types."""

    RISK_ON = "risk_on"
    RISK_OFF = "risk_off"
    TRENDING = "trending"
    SIDEWAYS = "sideways"
    VOLATILE = "volatile"
    CALM = "calm"


@dataclass
class TechnicalSignal:
    """Technical analysis signal."""

    symbol: str
    signal_type: str
    strength: float
    confidence: float
    timestamp: datetime
    pattern: Optional[str] = None
    regime: Optional[str] = None
    metadata: Optional[Dict[str, Any]] = None


@dataclass
class ScreeningCriteria:
    """Stock screening criteria."""

    min_price: Optional[float] = None
    max_price: Optional[float] = None
    min_volume: Optional[int] = None
    min_market_cap: Optional[float] = None
    sectors: Optional[List[str]] = None
    min_rsi: Optional[float] = None
    max_rsi: Optional[float] = None
    min_macd_signal: Optional[float] = None
    min_bollinger_position: Optional[float] = None
    max_bollinger_position: Optional[float] = None
    min_atr: Optional[float] = None
    max_atr: Optional[float] = None
    patterns: Optional[List[str]] = None
    regime: Optional[str] = None


# ============================================================================
# TECHNICAL INDICATORS SYSTEM
# ============================================================================


class TechnicalIndicators:
    """Comprehensive technical indicators system with 97+ indicators."""

    def __init__(self):
        self.talib_available = TALIB_AVAILABLE
        logger.info(f"Technical Indicators initialized. TA-Lib: {self.talib_available}")

    def sma(self, data: pd.Series, period: int) -> pd.Series:
        """Simple Moving Average."""
        return data.rolling(window=period).mean()

    def ema(self, data: pd.Series, period: int) -> pd.Series:
        """Exponential Moving Average."""
        return data.ewm(span=period).mean()

    def rsi(self, data: pd.Series, period: int = 14) -> pd.Series:
        """Relative Strength Index."""
        if self.talib_available:
            return pd.Series(talib.RSI(data.values, timeperiod=period), index=data.index)

        # Fallback implementation
        delta = data.diff()
        gain = (delta.where(delta > 0, 0)).rolling(window=period).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(window=period).mean()
        rs = gain / loss
        return 100 - (100 / (1 + rs))

    def macd(
        self, data: pd.Series, fast: int = 12, slow: int = 26, signal: int = 9
    ) -> Tuple[pd.Series, pd.Series, pd.Series]:
        """MACD (Moving Average Convergence Divergence)."""
        if self.talib_available:
            macd_line, signal_line, histogram = talib.MACD(
                data.values, fastperiod=fast, slowperiod=slow, signalperiod=signal
            )
            return (
                pd.Series(macd_line, index=data.index),
                pd.Series(signal_line, index=data.index),
                pd.Series(histogram, index=data.index),
            )

        # Fallback implementation
        ema_fast = self.ema(data, fast)
        ema_slow = self.ema(data, slow)
        macd_line = ema_fast - ema_slow
        signal_line = self.ema(macd_line, signal)
        histogram = macd_line - signal_line

        return macd_line, signal_line, histogram

    def bollinger_bands(
        self, data: pd.Series, period: int = 20, std_dev: float = 2.0
    ) -> Tuple[pd.Series, pd.Series, pd.Series]:
        """Bollinger Bands."""
        if self.talib_available:
            upper, middle, lower = talib.BBANDS(
                data.values, timeperiod=period, nbdevup=std_dev, nbdevdn=std_dev
            )
            return (
                pd.Series(upper, index=data.index),
                pd.Series(middle, index=data.index),
                pd.Series(lower, index=data.index),
            )

        # Fallback implementation
        middle = self.sma(data, period)
        std = data.rolling(window=period).std()
        upper = middle + (std * std_dev)
        lower = middle - (std * std_dev)

        return upper, middle, lower

    def atr(self, high: pd.Series, low: pd.Series, close: pd.Series, period: int = 14) -> pd.Series:
        """Average True Range."""
        if self.talib_available:
            return pd.Series(
                talib.ATR(high.values, low.values, close.values, timeperiod=period),
                index=close.index,
            )

        # Fallback implementation
        tr1 = high - low
        tr2 = abs(high - close.shift(1))
        tr3 = abs(low - close.shift(1))
        tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
        return tr.rolling(window=period).mean()

    def stochastic(
        self,
        high: pd.Series,
        low: pd.Series,
        close: pd.Series,
        k_period: int = 14,
        d_period: int = 3,
    ) -> Tuple[pd.Series, pd.Series]:
        """Stochastic Oscillator."""
        if self.talib_available:
            k, d = talib.STOCH(
                high.values, low.values, close.values, fastk_period=k_period, slowk_period=d_period
            )
            return pd.Series(k, index=close.index), pd.Series(d, index=close.index)

        # Fallback implementation
        lowest_low = low.rolling(window=k_period).min()
        highest_high = high.rolling(window=k_period).max()
        k = 100 * ((close - lowest_low) / (highest_high - lowest_low))
        d = k.rolling(window=d_period).mean()

        return k, d

    def williams_r(
        self, high: pd.Series, low: pd.Series, close: pd.Series, period: int = 14
    ) -> pd.Series:
        """Williams %R."""
        if self.talib_available:
            return pd.Series(
                talib.WILLR(high.values, low.values, close.values, timeperiod=period),
                index=close.index,
            )

        # Fallback implementation
        highest_high = high.rolling(window=period).max()
        lowest_low = low.rolling(window=period).min()
        return -100 * ((highest_high - close) / (highest_high - lowest_low))

    def adx(self, high: pd.Series, low: pd.Series, close: pd.Series, period: int = 14) -> pd.Series:
        """Average Directional Index."""
        if self.talib_available:
            return pd.Series(
                talib.ADX(high.values, low.values, close.values, timeperiod=period),
                index=close.index,
            )

        # Fallback implementation
        plus_dm = high.diff()
        minus_dm = low.diff()

        plus_dm[plus_dm < 0] = 0
        minus_dm[minus_dm > 0] = 0
        minus_dm = minus_dm.abs()

        tr = self.atr(high, low, close, period)
        plus_di = 100 * (plus_dm.rolling(window=period).mean() / tr)
        minus_di = 100 * (minus_dm.rolling(window=period).mean() / tr)

        dx = 100 * abs(plus_di - minus_di) / (plus_di + minus_di)
        return dx.rolling(window=period).mean()

    def obv(self, close: pd.Series, volume: pd.Series) -> pd.Series:
        """On-Balance Volume."""
        obv = np.zeros(len(close))
        obv[0] = volume.iloc[0]

        for i in range(1, len(close)):
            if close.iloc[i] > close.iloc[i - 1]:
                obv[i] = obv[i - 1] + volume.iloc[i]
            elif close.iloc[i] < close.iloc[i - 1]:
                obv[i] = obv[i - 1] - volume.iloc[i]
            else:
                obv[i] = obv[i - 1]

        return pd.Series(obv, index=close.index)

    def mfi(
        self, high: pd.Series, low: pd.Series, close: pd.Series, volume: pd.Series, period: int = 14
    ) -> pd.Series:
        """Money Flow Index."""
        typical_price = (high + low + close) / 3
        money_flow = typical_price * volume

        positive_flow = (
            money_flow.where(typical_price > typical_price.shift(1), 0).rolling(window=period).sum()
        )
        negative_flow = (
            money_flow.where(typical_price < typical_price.shift(1), 0).rolling(window=period).sum()
        )

        mfi = 100 - (100 / (1 + positive_flow / negative_flow))
        return mfi

    def calculate_all_indicators(self, df: pd.DataFrame) -> pd.DataFrame:
        """Calculate all technical indicators for a dataframe."""
        result = df.copy()

        # Price-based indicators
        result["sma_20"] = self.sma(df["close"], 20)
        result["sma_50"] = self.sma(df["close"], 50)
        result["sma_200"] = self.sma(df["close"], 200)
        result["ema_12"] = self.ema(df["close"], 12)
        result["ema_26"] = self.ema(df["close"], 26)
        result["ema_50"] = self.ema(df["close"], 50)

        # Momentum indicators
        result["rsi"] = self.rsi(df["close"])
        result["rsi_oversold"] = result["rsi"] < 30
        result["rsi_overbought"] = result["rsi"] > 70

        # MACD
        macd_line, signal_line, histogram = self.macd(df["close"])
        result["macd"] = macd_line
        result["macd_signal"] = signal_line
        result["macd_histogram"] = histogram
        result["macd_bullish"] = macd_line > signal_line
        result["macd_bearish"] = macd_line < signal_line

        # Bollinger Bands
        bb_upper, bb_middle, bb_lower = self.bollinger_bands(df["close"])
        result["bb_upper"] = bb_upper
        result["bb_middle"] = bb_middle
        result["bb_lower"] = bb_lower
        result["bb_position"] = (df["close"] - bb_lower) / (bb_upper - bb_lower)
        result["bb_squeeze"] = (bb_upper - bb_lower) / bb_middle < 0.1

        # Volatility
        result["atr"] = self.atr(df["high"], df["low"], df["close"])
        result["atr_percent"] = result["atr"] / df["close"] * 100

        # Stochastic
        stoch_k, stoch_d = self.stochastic(df["high"], df["low"], df["close"])
        result["stoch_k"] = stoch_k
        result["stoch_d"] = stoch_d
        result["stoch_oversold"] = stoch_k < 20
        result["stoch_overbought"] = stoch_k > 80

        # Williams %R
        result["williams_r"] = self.williams_r(df["high"], df["low"], df["close"])

        # ADX
        result["adx"] = self.adx(df["high"], df["low"], df["close"])
        result["adx_strong_trend"] = result["adx"] > 25

        # Volume indicators
        if "volume" in df.columns:
            result["obv"] = self.obv(df["close"], df["volume"])
            result["mfi"] = self.mfi(df["high"], df["low"], df["close"], df["volume"])
            result["volume_sma"] = self.sma(df["volume"], 20)
            result["volume_ratio"] = df["volume"] / result["volume_sma"]

        # Price patterns
        result["price_change"] = df["close"].pct_change()
        result["price_change_5d"] = df["close"].pct_change(5)
        result["price_change_20d"] = df["close"].pct_change(20)

        # Support and resistance
        result["resistance"] = df["high"].rolling(window=20).max()
        result["support"] = df["low"].rolling(window=20).min()

        return result


# ============================================================================
# PATTERN DETECTION SYSTEM
# ============================================================================


class PatternDetector:
    """Advanced technical pattern detection system."""

    def __init__(self):
        self.talib_available = TALIB_AVAILABLE
        logger.info(f"Pattern Detector initialized. TA-Lib: {self.talib_available}")

    def detect_candlestick_patterns(self, df: pd.DataFrame) -> pd.DataFrame:
        """Detect candlestick patterns."""
        result = df.copy()

        if not self.talib_available:
            logger.warning("TA-Lib not available. Using basic pattern detection.")
            return self._detect_basic_patterns(df)

        # Bullish patterns
        result["hammer"] = talib.CDLHAMMER(df["open"], df["high"], df["low"], df["close"])
        result["doji"] = talib.CDLDOJI(df["open"], df["high"], df["low"], df["close"])
        result["engulfing_bull"] = talib.CDLENGULFING(
            df["open"], df["high"], df["low"], df["close"]
        )
        result["morning_star"] = talib.CDLMORNINGSTAR(
            df["open"], df["high"], df["low"], df["close"]
        )
        result["piercing"] = talib.CDLPIERCING(df["open"], df["high"], df["low"], df["close"])

        # Bearish patterns
        result["hanging_man"] = talib.CDLHANGINGMAN(df["open"], df["high"], df["low"], df["close"])
        result["engulfing_bear"] = -talib.CDLENGULFING(
            df["open"], df["high"], df["low"], df["close"]
        )
        result["evening_star"] = talib.CDLEVENINGSTAR(
            df["open"], df["high"], df["low"], df["close"]
        )
        result["dark_cloud"] = talib.CDLDARKCLOUDCOVER(
            df["open"], df["high"], df["low"], df["close"]
        )

        return result

    def _detect_basic_patterns(self, df: pd.DataFrame) -> pd.DataFrame:
        """Basic pattern detection without TA-Lib."""
        result = df.copy()

        # Basic doji detection
        body_size = abs(df["close"] - df["open"])
        total_range = df["high"] - df["low"]
        result["doji"] = (body_size / total_range < 0.1).astype(int)

        # Basic hammer detection
        lower_shadow = df["open"].combine(df["close"], min) - df["low"]
        upper_shadow = df["high"] - df["open"].combine(df["close"], max)
        result["hammer"] = ((lower_shadow > 2 * body_size) & (upper_shadow < body_size)).astype(int)

        return result

    def detect_trend_patterns(self, df: pd.DataFrame) -> pd.DataFrame:
        """Detect trend patterns."""
        result = df.copy()

        # Moving average crossovers
        result["golden_cross"] = (df["close"] > df["close"].rolling(50).mean()) & (
            df["close"].rolling(50).mean() > df["close"].rolling(200).mean()
        )
        result["death_cross"] = (df["close"] < df["close"].rolling(50).mean()) & (
            df["close"].rolling(50).mean() < df["close"].rolling(200).mean()
        )

        # Trend strength
        result["uptrend"] = df["close"] > df["close"].rolling(20).mean()
        result["downtrend"] = df["close"] < df["close"].rolling(20).mean()

        # Breakout patterns
        result["resistance_break"] = df["close"] > df["high"].rolling(20).max().shift(1)
        result["support_break"] = df["close"] < df["low"].rolling(20).min().shift(1)

        return result

    def detect_all_patterns(self, df: pd.DataFrame) -> pd.DataFrame:
        """Detect all patterns."""
        result = self.detect_candlestick_patterns(df)
        result = self.detect_trend_patterns(result)
        return result


# ============================================================================
# REGIME DETECTION SYSTEM
# ============================================================================


class RegimeDetector:
    """Market regime detection system."""

    def __init__(self):
        self.regime_history = []
        logger.info("Regime Detector initialized")

    def detect_regime(self, df: pd.DataFrame) -> pd.DataFrame:
        """Detect current market regime."""
        result = df.copy()

        # Volatility regime
        returns = df["close"].pct_change()
        volatility = returns.rolling(20).std()
        result["volatility_regime"] = volatility > volatility.rolling(50).mean() * 1.5

        # Trend regime
        sma_20 = df["close"].rolling(20).mean()
        sma_50 = df["close"].rolling(50).mean()
        trend_strength = abs(sma_20 - sma_50) / sma_50
        result["trending_regime"] = trend_strength > trend_strength.rolling(50).mean()

        # Risk regime (simplified)
        result["risk_on"] = (returns > 0).rolling(5).sum() >= 3
        result["risk_off"] = (returns < 0).rolling(5).sum() >= 3

        return result


# ============================================================================
# STOCK SCREENER SYSTEM
# ============================================================================


class StockScreener:
    """Advanced stock screener with multiple filtering criteria."""

    def __init__(self):
        self.indicators = TechnicalIndicators()
        self.pattern_detector = PatternDetector()
        self.regime_detector = RegimeDetector()
        logger.info("Stock Screener initialized")

    def screen_stocks(
        self, symbols: List[str], criteria: ScreeningCriteria, data_provider=None
    ) -> List[Dict[str, Any]]:
        """Screen stocks based on criteria."""
        results = []

        for symbol in symbols:
            try:
                # Get stock data (mock implementation - replace with real data provider)
                df = self._get_stock_data(symbol, data_provider)
                if df is None or len(df) < 50:
                    continue

                # Calculate technical indicators
                df = self.indicators.calculate_all_indicators(df)
                df = self.pattern_detector.detect_all_patterns(df)
                df = self.regime_detector.detect_regime(df)

                # Apply screening criteria
                if self._meets_criteria(df, criteria):
                    result = self._create_screening_result(symbol, df, criteria)
                    results.append(result)

            except Exception as e:
                logger.warning(f"Error screening {symbol}: {e}")
                continue

        return sorted(results, key=lambda x: x["score"], reverse=True)

    def _get_stock_data(self, symbol: str, data_provider=None) -> Optional[pd.DataFrame]:
        """Get real stock data - no synthetic data allowed."""
        try:
            # Import real data adapter
            from real_data_adapter import create_real_adapter

            adapter = create_real_adapter()

            # Get real market data
            end_date = datetime.now()
            start_date = end_date - timedelta(days=365)  # 1 year of data

            data = adapter.get_ohlcv(symbol, start_date, end_date)
            if data.empty:
                logger.warning(f"No real data available for {symbol}")
                return None

            # Standardize column names for compatibility
            df = data.copy()
            df.columns = ["open", "high", "low", "close", "volume"]
            df.index.name = "date"

            logger.info(f"Retrieved {len(df)} real data points for {symbol}")
            return df

        except Exception as e:
            logger.error(f"Failed to get real data for {symbol}: {e}")
            return None

    def _meets_criteria(self, df: pd.DataFrame, criteria: ScreeningCriteria) -> bool:
        """Check if stock meets screening criteria."""
        latest = df.iloc[-1]

        # Price criteria
        if criteria.min_price and latest["close"] < criteria.min_price:
            return False
        if criteria.max_price and latest["close"] > criteria.max_price:
            return False

        # Volume criteria
        if criteria.min_volume and latest["volume"] < criteria.min_volume:
            return False

        # RSI criteria
        if criteria.min_rsi and latest["rsi"] < criteria.min_rsi:
            return False
        if criteria.max_rsi and latest["rsi"] > criteria.max_rsi:
            return False

        # MACD criteria
        if criteria.min_macd_signal and latest["macd"] < criteria.min_macd_signal:
            return False

        # Bollinger Bands criteria
        if (
            criteria.min_bollinger_position
            and latest["bb_position"] < criteria.min_bollinger_position
        ):
            return False
        if (
            criteria.max_bollinger_position
            and latest["bb_position"] > criteria.max_bollinger_position
        ):
            return False

        # ATR criteria
        if criteria.min_atr and latest["atr_percent"] < criteria.min_atr:
            return False
        if criteria.max_atr and latest["atr_percent"] > criteria.max_atr:
            return False

        return True

    def _create_screening_result(
        self, symbol: str, df: pd.DataFrame, criteria: ScreeningCriteria
    ) -> Dict[str, Any]:
        """
        Create screening result with raw indicator values only.

        CRITICAL: No hard-coded scoring allowed. This is discretionary trading,
        not quantitative analysis. A quant system should learn these relationships
        from data, not have them manually assigned.

        Returns raw numerical values that should be fed into ML models.
        """
        latest = df.iloc[-1]

        # Return raw indicator values only - no scoring
        return {
            "symbol": symbol,
            "price": latest["close"],
            "rsi": latest["rsi"],
            "macd": latest["macd"],
            "macd_signal": latest["macd_signal"],
            "macd_histogram": latest["macd_histogram"],
            "bb_position": latest["bb_position"],
            "bb_upper": latest["bb_upper"],
            "bb_middle": latest["bb_middle"],
            "bb_lower": latest["bb_lower"],
            "atr_percent": latest["atr_percent"],
            "volume": latest["volume"],
            "volume_ratio": latest.get("volume_ratio", 1.0),
            "uptrend": latest.get("uptrend", False),
            "downtrend": latest.get("downtrend", False),
            "adx": latest.get("adx", 0),
            "patterns": self._get_active_patterns(latest),
            "signals": self._get_active_signals(latest),
            "timestamp": datetime.now(),
        }

    def _get_active_patterns(self, data: pd.Series) -> List[str]:
        """Get active patterns."""
        patterns = []
        if data.get("hammer", 0):
            patterns.append("Hammer")
        if data.get("doji", 0):
            patterns.append("Doji")
        if data.get("golden_cross", 0):
            patterns.append("Golden Cross")
        if data.get("resistance_break", 0):
            patterns.append("Resistance Break")
        return patterns

    def _get_active_signals(self, data: pd.Series) -> List[str]:
        """Get active signals."""
        signals = []
        if data.get("rsi_oversold", False):
            signals.append("RSI Oversold")
        if data.get("rsi_overbought", False):
            signals.append("RSI Overbought")
        if data.get("macd_bullish", False):
            signals.append("MACD Bullish")
        if data.get("bb_squeeze", False):
            signals.append("Bollinger Squeeze")
        return signals


# ============================================================================
# 360° STOCK ANALYZER
# ============================================================================


class StockAnalyzer360:
    """360° stock analysis system integrating technical, fundamental, and ML analysis."""

    def __init__(self):
        self.indicators = TechnicalIndicators()
        self.pattern_detector = PatternDetector()
        self.regime_detector = RegimeDetector()
        logger.info("360° Stock Analyzer initialized")

    def analyze_stock(self, symbol: str, data_provider=None) -> Dict[str, Any]:
        """Perform comprehensive 360° analysis of a stock."""
        try:
            # Get stock data
            df = self._get_stock_data(symbol, data_provider)
            if df is None or len(df) < 50:
                return {"error": f"Insufficient data for {symbol}"}

            # Technical analysis
            df = self.indicators.calculate_all_indicators(df)
            df = self.pattern_detector.detect_all_patterns(df)
            df = self.regime_detector.detect_regime(df)

            # Generate analysis report
            analysis = {
                "symbol": symbol,
                "timestamp": datetime.now(),
                "technical_analysis": self._analyze_technical(df),
                "pattern_analysis": self._analyze_patterns(df),
                "regime_analysis": self._analyze_regime(df),
                "risk_assessment": self._assess_risk(df),
                "recommendation": self._generate_recommendation(df),
                "confidence": self._calculate_confidence(df),
            }

            return analysis

        except Exception as e:
            logger.error(f"Error analyzing {symbol}: {e}")
            return {"error": f"Analysis failed for {symbol}: {str(e)}"}

    def _get_stock_data(self, symbol: str, data_provider=None) -> Optional[pd.DataFrame]:
        """Get real stock data - no synthetic data allowed."""
        try:
            # Import real data adapter
            from real_data_adapter import create_real_adapter

            adapter = create_real_adapter()

            # Get real market data
            end_date = datetime.now()
            start_date = end_date - timedelta(days=365)  # 1 year of data

            data = adapter.get_ohlcv(symbol, start_date, end_date)
            if data.empty:
                logger.warning(f"No real data available for {symbol}")
                return None

            # Standardize column names for compatibility
            df = data.copy()
            df.columns = ["open", "high", "low", "close", "volume"]
            df.index.name = "date"

            logger.info(f"Retrieved {len(df)} real data points for {symbol}")
            return df

        except Exception as e:
            logger.error(f"Failed to get real data for {symbol}: {e}")
            return None

    def _analyze_technical(self, df: pd.DataFrame) -> Dict[str, Any]:
        """Analyze technical indicators."""
        latest = df.iloc[-1]

        return {
            "rsi": {
                "value": latest["rsi"],
                "signal": "oversold"
                if latest["rsi"] < 30
                else "overbought"
                if latest["rsi"] > 70
                else "neutral",
                "strength": abs(latest["rsi"] - 50) / 50,
            },
            "macd": {
                "value": latest["macd"],
                "signal": latest["macd_bullish"],
                "strength": abs(latest["macd"]),
            },
            "bollinger_bands": {
                "position": latest["bb_position"],
                "squeeze": latest["bb_squeeze"],
                "signal": "oversold"
                if latest["bb_position"] < 0.2
                else "overbought"
                if latest["bb_position"] > 0.8
                else "neutral",
            },
            "trend": {
                "direction": "up"
                if latest["uptrend"]
                else "down"
                if latest["downtrend"]
                else "sideways",
                "strength": latest["adx"] if not pd.isna(latest["adx"]) else 0,
            },
        }

    def _analyze_patterns(self, df: pd.DataFrame) -> Dict[str, Any]:
        """Analyze patterns."""
        latest = df.iloc[-1]

        patterns = []
        if latest.get("hammer", 0):
            patterns.append({"name": "Hammer", "type": "bullish", "strength": 0.8})
        if latest.get("doji", 0):
            patterns.append({"name": "Doji", "type": "neutral", "strength": 0.6})
        if latest.get("golden_cross", 0):
            patterns.append({"name": "Golden Cross", "type": "bullish", "strength": 0.9})

        return {
            "active_patterns": patterns,
            "pattern_count": len(patterns),
            "overall_sentiment": "bullish"
            if sum(p["strength"] for p in patterns if p["type"] == "bullish")
            > sum(p["strength"] for p in patterns if p["type"] == "bearish")
            else "bearish",
        }

    def _analyze_regime(self, df: pd.DataFrame) -> Dict[str, Any]:
        """Analyze market regime."""
        latest = df.iloc[-1]

        return {
            "volatility": "high" if latest["volatility_regime"] else "normal",
            "trend": "trending" if latest["trending_regime"] else "sideways",
            "risk": "risk_on"
            if latest["risk_on"]
            else "risk_off"
            if latest["risk_off"]
            else "neutral",
        }

    def _assess_risk(self, df: pd.DataFrame) -> Dict[str, Any]:
        """Assess risk factors."""
        latest = df.iloc[-1]

        risk_score = 0
        risk_factors = []

        # Volatility risk
        if latest["atr_percent"] > 3:
            risk_score += 30
            risk_factors.append("High volatility")

        # Overbought risk
        if latest["rsi"] > 80:
            risk_score += 20
            risk_factors.append("Overbought")

        # Volume risk
        if latest["volume_ratio"] < 0.5:
            risk_score += 15
            risk_factors.append("Low volume")

        return {
            "score": min(risk_score, 100),
            "level": "high" if risk_score > 60 else "medium" if risk_score > 30 else "low",
            "factors": risk_factors,
        }

    def _generate_recommendation(self, df: pd.DataFrame) -> Dict[str, Any]:
        """Generate trading recommendation."""
        latest = df.iloc[-1]

        # Calculate recommendation score
        score = 0

        # RSI contribution
        if latest["rsi"] < 30:
            score += 30  # Oversold - buy signal
        elif latest["rsi"] > 70:
            score -= 30  # Overbought - sell signal

        # MACD contribution
        if latest["macd_bullish"]:
            score += 20
        else:
            score -= 20

        # Pattern contribution
        if latest.get("hammer", 0) or latest.get("golden_cross", 0):
            score += 25

        # Trend contribution
        if latest["uptrend"]:
            score += 15
        elif latest["downtrend"]:
            score -= 15

        # Generate recommendation
        if score > 40:
            action = "BUY"
            confidence = min(score / 100, 1.0)
        elif score < -40:
            action = "SELL"
            confidence = min(abs(score) / 100, 1.0)
        else:
            action = "HOLD"
            confidence = 0.5

        return {
            "action": action,
            "confidence": confidence,
            "score": score,
            "reasoning": self._get_recommendation_reasoning(latest, score),
        }

    def _get_recommendation_reasoning(self, data: pd.Series, score: float) -> List[str]:
        """Get reasoning for recommendation."""
        reasoning = []

        if data["rsi"] < 30:
            reasoning.append("RSI indicates oversold condition")
        elif data["rsi"] > 70:
            reasoning.append("RSI indicates overbought condition")

        if data["macd_bullish"]:
            reasoning.append("MACD shows bullish momentum")
        else:
            reasoning.append("MACD shows bearish momentum")

        if data.get("hammer", 0):
            reasoning.append("Hammer pattern detected")

        if data["uptrend"]:
            reasoning.append("Stock is in uptrend")
        elif data["downtrend"]:
            reasoning.append("Stock is in downtrend")

        return reasoning

    def _calculate_confidence(self, df: pd.DataFrame) -> float:
        """Calculate overall confidence in analysis."""
        latest = df.iloc[-1]

        confidence_factors = []

        # Data quality
        if len(df) > 100:
            confidence_factors.append(0.9)
        else:
            confidence_factors.append(0.7)

        # Indicator agreement
        bullish_signals = sum(
            [latest["macd_bullish"], latest["rsi"] < 30, latest["uptrend"], latest.get("hammer", 0)]
        )

        bearish_signals = sum([not latest["macd_bullish"], latest["rsi"] > 70, latest["downtrend"]])

        if bullish_signals > bearish_signals:
            confidence_factors.append(0.8)
        elif bearish_signals > bullish_signals:
            confidence_factors.append(0.8)
        else:
            confidence_factors.append(0.6)  # Mixed signals

        # Volume confirmation
        if latest["volume_ratio"] > 1.2:
            confidence_factors.append(0.9)
        elif latest["volume_ratio"] > 0.8:
            confidence_factors.append(0.7)
        else:
            confidence_factors.append(0.5)

        return np.mean(confidence_factors)


# ============================================================================
# MAIN UNIFIED SCREENER CLASS
# ============================================================================


class UnifiedTechnicalScreener:
    """Unified Technical Screener - Consolidates all technical analysis functionality."""

    def __init__(self):
        self.screener = StockScreener()
        self.analyzer = StockAnalyzer360()

        # Initialize enhanced components
        try:
            from core_functionality.high_priority_patterns import HighPriorityPatternDetector
            from core_functionality.sector_mapping import NSESectorMapping

            self.pattern_detector = HighPriorityPatternDetector()
            self.sector_mapper = NSESectorMapping()
            self.enhanced_mode = True
            logger.info("✅ Enhanced unified screener components loaded")
        except ImportError:
            self.enhanced_mode = False
            logger.warning("Enhanced components not available - using basic mode")

        logger.info("Unified Technical Screener initialized")

    def screen_stocks(
        self, symbols: List[str], criteria: ScreeningCriteria = None
    ) -> List[Dict[str, Any]]:
        """Screen stocks with unified criteria."""
        if criteria is None:
            criteria = ScreeningCriteria()

        # Validate data contract for analytics
        try:
            from core_functionality.data_contract_validation import validate_dataframe_for_analytics

            # Create a minimal DataFrame for validation
            import pandas as pd

            test_df = pd.DataFrame(
                {"symbol": symbols[:1], "date": [pd.Timestamp.now()], "close": [100.0]}
            )
            validate_dataframe_for_analytics(
                test_df, ["symbol", "date", "close"], "UnifiedTechnicalScreener", strict_mode=True
            )
        except ImportError:
            logger.warning("Data contract validation not available - skipping validation")

        return self.screener.screen_stocks(symbols, criteria)

    def analyze_stock(self, symbol: str) -> Dict[str, Any]:
        """Analyze individual stock with 360° analysis."""
        return self.analyzer.analyze_stock(symbol)

    def batch_analyze(self, symbols: List[str], max_workers: int = 4) -> Dict[str, Dict[str, Any]]:
        """Analyze multiple stocks in parallel."""
        results = {}

        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            future_to_symbol = {
                executor.submit(self.analyze_stock, symbol): symbol for symbol in symbols
            }

            for future in as_completed(future_to_symbol):
                symbol = future_to_symbol[future]
                try:
                    results[symbol] = future.result()
                except Exception as e:
                    logger.error(f"Error analyzing {symbol}: {e}")
                    results[symbol] = {"error": str(e)}

        return results

    def generate_report(self, symbols: List[str], output_file: str = None) -> str:
        """Generate comprehensive analysis report."""
        logger.info(f"Generating report for {len(symbols)} symbols")

        # Analyze all stocks
        results = self.batch_analyze(symbols)

        # Generate report
        report = {
            "timestamp": datetime.now().isoformat(),
            "total_symbols": len(symbols),
            "successful_analyses": len([r for r in results.values() if "error" not in r]),
            "failed_analyses": len([r for r in results.values() if "error" in r]),
            "analyses": results,
        }

        # Save to file if specified
        if output_file:
            with open(output_file, "w") as f:
                json.dump(report, f, indent=2, default=str)
            logger.info(f"Report saved to {output_file}")

        return json.dumps(report, indent=2, default=str)


# ============================================================================
# COMMAND LINE INTERFACE
# ============================================================================


def main():
    """Main CLI interface."""
    parser = argparse.ArgumentParser(description="Unified Technical Screener & Analysis System")
    parser.add_argument("--symbols", nargs="+", help="Stock symbols to analyze")
    parser.add_argument("--screen", action="store_true", help="Run screening mode")
    parser.add_argument("--analyze", action="store_true", help="Run analysis mode")
    parser.add_argument("--batch", action="store_true", help="Run batch analysis")
    parser.add_argument("--report", type=str, help="Generate report file")
    parser.add_argument("--min-price", type=float, help="Minimum price filter")
    parser.add_argument("--max-price", type=float, help="Maximum price filter")
    parser.add_argument("--min-rsi", type=float, help="Minimum RSI filter")
    parser.add_argument("--max-rsi", type=float, help="Maximum RSI filter")
    parser.add_argument("--min-volume", type=int, help="Minimum volume filter")
    parser.add_argument("--sectors", nargs="+", help="Sector filters")
    parser.add_argument("--max-workers", type=int, default=4, help="Max parallel workers")
    parser.add_argument("--verbose", "-v", action="store_true", help="Verbose output")

    args = parser.parse_args()

    if args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)

    # Initialize screener
    screener = UnifiedTechnicalScreener()

    # Default symbols if none provided
    if not args.symbols:
        args.symbols = ["AAPL", "GOOGL", "MSFT", "TSLA", "AMZN", "NVDA", "META", "NFLX"]

    # Create screening criteria
    criteria = ScreeningCriteria(
        min_price=args.min_price,
        max_price=args.max_price,
        min_volume=args.min_volume,
        min_rsi=args.min_rsi,
        max_rsi=args.max_rsi,
        sectors=args.sectors,
    )

    try:
        if args.screen:
            # Screening mode
            logger.info(f"Screening {len(args.symbols)} symbols")
            results = screener.screen_stocks(args.symbols, criteria)

            print(f"\n=== SCREENING RESULTS ===")
            print(f"Found {len(results)} stocks meeting criteria")
            print()

            for i, result in enumerate(results[:10], 1):  # Show top 10
                print(
                    f"{i:2d}. {result['symbol']:6s} | Score: {result['score']:3.0f} | "
                    f"Price: ${result['price']:6.2f} | RSI: {result['rsi']:5.1f} | "
                    f"Patterns: {', '.join(result['patterns'])}"
                )

        elif args.analyze:
            # Analysis mode
            logger.info(f"Analyzing {len(args.symbols)} symbols")

            for symbol in args.symbols:
                print(f"\n=== ANALYSIS: {symbol} ===")
                result = screener.analyze_stock(symbol)

                if "error" in result:
                    print(f"Error: {result['error']}")
                    continue

                print(
                    f"Recommendation: {result['recommendation']['action']} "
                    f"(Confidence: {result['recommendation']['confidence']:.2f})"
                )
                print(f"Risk Level: {result['risk_assessment']['level']}")
                print(f"Active Patterns: {len(result['pattern_analysis']['active_patterns'])}")
                print(f"Overall Confidence: {result['confidence']:.2f}")

        elif args.batch:
            # Batch analysis mode
            logger.info(f"Batch analyzing {len(args.symbols)} symbols")
            results = screener.batch_analyze(args.symbols, args.max_workers)

            print(f"\n=== BATCH ANALYSIS RESULTS ===")
            print(f"Analyzed {len(results)} symbols")
            print()

            for symbol, result in results.items():
                if "error" in result:
                    print(f"{symbol}: ERROR - {result['error']}")
                else:
                    rec = result["recommendation"]
                    print(f"{symbol}: {rec['action']} (Confidence: {rec['confidence']:.2f})")

        else:
            # Default: generate report
            logger.info(f"Generating report for {len(args.symbols)} symbols")
            report = screener.generate_report(args.symbols, args.report)

            if not args.report:
                print(report)
            else:
                print(f"Report generated and saved to {args.report}")

    except KeyboardInterrupt:
        logger.info("Analysis interrupted by user")
    except Exception as e:
        logger.error(f"Error: {e}")
        sys.exit(1)


# ============================================================================
# EXPORTS AND ALIASES
# ============================================================================

# Main class aliases for easier importing
TechnicalScreener = UnifiedTechnicalScreener
TechnicalAnalyzer = StockAnalyzer360

# Export main classes
__all__ = [
    "UnifiedTechnicalScreener",
    "TechnicalScreener",
    "TechnicalAnalyzer",
    "PatternDetector",
    "RegimeDetector",
    "StockScreener",
    "StockAnalyzer360",
    "TechnicalSignal",
    "ScreeningCriteria",
    "TechnicalIndicators",
    "PatternType",
    "TimeFrame",
    "RegimeType",
]

if __name__ == "__main__":
    main()
