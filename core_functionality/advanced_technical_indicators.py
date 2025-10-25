# core_functionality/advanced_technical_indicators.py
import pandas as pd
import numpy as np
import logging
from typing import Dict, Any, List, Tuple, Optional
from datetime import datetime

logger = logging.getLogger(__name__)

# Global set to track logged warnings and prevent spam
_logged_bb_short = set()

def _warn_once(key: tuple[str, int]) -> bool:
    """Log warning only once per key to prevent spam."""
    if key not in _logged_bb_short:
        _logged_bb_short.add(key)
        return True
    return False

class AdvancedTechnicalIndicators:
    """Advanced technical indicators for institutional-grade breakout scanning."""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.indicator_params = config.get("advanced_indicators", {}).get("parameters", {
            "adx_period": 14,
            "cci_period": 20,
            "mfi_period": 14,
            "obv_smoothing": 10,
            "vpt_smoothing": 5,
            "bb_width_period": 20,
            "keltner_period": 20,
            "keltner_multiplier": 2.0,
            "swing_lookback": 20,
            "volume_breakout_multiplier": 1.5,
            "volatility_squeeze_period": 20
        })
    
    def calculate_adx_dmi(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Calculate ADX (Average Directional Index) and DMI (Directional Movement Index).
        
        Args:
            df: DataFrame with OHLCV data
            
        Returns:
            DataFrame with ADX, +DI, -DI columns
        """
        if df.empty or len(df) < self.indicator_params["adx_period"] + 1:
            return df
        
        result = df.copy()
        
        # Calculate True Range
        result['tr'] = np.maximum(
            result['high'] - result['low'],
            np.maximum(
                abs(result['high'] - result['close'].shift(1)),
                abs(result['low'] - result['close'].shift(1))
            )
        )
        
        # Calculate Directional Movement
        result['dm_plus'] = np.where(
            (result['high'] - result['high'].shift(1)) > (result['low'].shift(1) - result['low']),
            np.maximum(result['high'] - result['high'].shift(1), 0),
            0
        )
        
        result['dm_minus'] = np.where(
            (result['low'].shift(1) - result['low']) > (result['high'] - result['high'].shift(1)),
            np.maximum(result['low'].shift(1) - result['low'], 0),
            0
        )
        
        # Calculate smoothed values
        period = self.indicator_params["adx_period"]
        result['tr_smooth'] = result['tr'].rolling(period, min_periods=max(1, period//2)).mean()
        result['dm_plus_smooth'] = result['dm_plus'].rolling(period, min_periods=max(1, period//2)).mean()
        result['dm_minus_smooth'] = result['dm_minus'].rolling(period, min_periods=max(1, period//2)).mean()
        
        # Calculate DI values
        result['di_plus'] = 100 * (result['dm_plus_smooth'] / result['tr_smooth'])
        result['di_minus'] = 100 * (result['dm_minus_smooth'] / result['tr_smooth'])
        
        # Calculate DX
        result['dx'] = 100 * abs(result['di_plus'] - result['di_minus']) / (result['di_plus'] + result['di_minus'])
        
        # Calculate ADX
        result['adx'] = result['dx'].rolling(period, min_periods=max(1, period//2)).mean()
        
        # Clean up intermediate columns
        result = result.drop(columns=['tr', 'dm_plus', 'dm_minus', 'tr_smooth', 
                                    'dm_plus_smooth', 'dm_minus_smooth', 'dx'])
        
        return result
    
    def calculate_cci(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Calculate CCI (Commodity Channel Index).
        
        Args:
            df: DataFrame with OHLCV data
            
        Returns:
            DataFrame with CCI column
        """
        if df.empty or len(df) < self.indicator_params["cci_period"]:
            return df
        
        result = df.copy()
        
        # Calculate Typical Price
        result['typical_price'] = (result['high'] + result['low'] + result['close']) / 3
        
        # Calculate Simple Moving Average of Typical Price
        period = self.indicator_params["cci_period"]
        result['sma_tp'] = result['typical_price'].rolling(period, min_periods=max(1, period//2)).mean()
        
        # Calculate Mean Deviation
        result['mean_deviation'] = result['typical_price'].rolling(period, min_periods=max(1, period//2)).apply(
            lambda x: np.mean(np.abs(x - x.mean()))
        )
        
        # Calculate CCI
        result['cci'] = (result['typical_price'] - result['sma_tp']) / (0.015 * result['mean_deviation'])
        
        # Clean up intermediate columns
        result = result.drop(columns=['typical_price', 'sma_tp', 'mean_deviation'])
        
        return result
    
    def calculate_mfi(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Calculate MFI (Money Flow Index) - volume-weighted RSI.
        
        Args:
            df: DataFrame with OHLCV data
            
        Returns:
            DataFrame with MFI column
        """
        if df.empty or len(df) < self.indicator_params["mfi_period"] + 1:
            return df
        
        result = df.copy()
        
        # Calculate Typical Price
        result['typical_price'] = (result['high'] + result['low'] + result['close']) / 3
        
        # Calculate Raw Money Flow
        result['raw_money_flow'] = result['typical_price'] * result['volume']
        
        # Calculate Positive and Negative Money Flow
        result['price_change'] = result['typical_price'].diff()
        
        result['positive_money_flow'] = np.where(
            result['price_change'] > 0,
            result['raw_money_flow'],
            0
        )
        
        result['negative_money_flow'] = np.where(
            result['price_change'] < 0,
            result['raw_money_flow'],
            0
        )
        
        # Calculate smoothed money flows
        period = self.indicator_params["mfi_period"]
        result['positive_mf_smooth'] = result['positive_money_flow'].rolling(period).sum()
        result['negative_mf_smooth'] = result['negative_money_flow'].rolling(period).sum()
        
        # Calculate Money Flow Ratio
        result['money_flow_ratio'] = result['positive_mf_smooth'] / result['negative_mf_smooth']
        
        # Calculate MFI
        result['mfi'] = 100 - (100 / (1 + result['money_flow_ratio']))
        
        # Clean up intermediate columns
        result = result.drop(columns=['typical_price', 'raw_money_flow', 'price_change',
                                    'positive_money_flow', 'negative_money_flow',
                                    'positive_mf_smooth', 'negative_mf_smooth', 'money_flow_ratio'])
        
        return result
    
    def calculate_obv(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Calculate OBV (On-Balance Volume).
        
        Args:
            df: DataFrame with OHLCV data
            
        Returns:
            DataFrame with OBV column
        """
        if df.empty or 'volume' not in df.columns:
            return df
        
        result = df.copy()
        
        # Calculate price change
        result['price_change'] = result['close'].diff()
        
        # Calculate OBV
        result['obv'] = np.where(
            result['price_change'] > 0,
            result['volume'],
            np.where(
                result['price_change'] < 0,
                -result['volume'],
                0
            )
        ).cumsum()
        
        # Smooth OBV
        smoothing_period = self.indicator_params["obv_smoothing"]
        if smoothing_period > 0:
            result['obv_smooth'] = result['obv'].rolling(smoothing_period).mean()
        
        # Clean up intermediate columns
        result = result.drop(columns=['price_change'])
        
        return result
    
    def calculate_vpt(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Calculate VPT (Volume Price Trend).
        
        Args:
            df: DataFrame with OHLCV data
            
        Returns:
            DataFrame with VPT column
        """
        if df.empty or 'volume' not in df.columns:
            return df
        
        result = df.copy()
        
        # Calculate price change percentage
        result['price_change_pct'] = result['close'].pct_change()
        
        # Calculate VPT
        result['vpt'] = (result['price_change_pct'] * result['volume']).cumsum()
        
        # Smooth VPT
        smoothing_period = self.indicator_params["vpt_smoothing"]
        if smoothing_period > 0:
            result['vpt_smooth'] = result['vpt'].rolling(smoothing_period).mean()
        
        # Clean up intermediate columns
        result = result.drop(columns=['price_change_pct'])
        
        return result
    
    def calculate_bollinger_width(self, df: pd.DataFrame, min_periods: int | None = None) -> pd.DataFrame:
        """
        Calculate Bollinger Band width for volatility contraction detection.
        
        Args:
            df: DataFrame with OHLCV data
            min_periods: Minimum periods for rolling calculations (allows partial windows)
            
        Returns:
            DataFrame with BB width column
        """
        result = df.copy()
        
        period = self.indicator_params["bb_width_period"]
        
        # Allow partial windows; we'll still return a column, earlier rows will be NaN
        if min_periods is None:
            # generous default so small samples don't explode
            min_periods = min(period, max(5, len(df)))
        
        # Calculate Bollinger Bands with min_periods
        result['bb_middle'] = result['close'].rolling(window=period, min_periods=min_periods).mean()
        result['bb_std'] = result['close'].rolling(window=period, min_periods=min_periods).std(ddof=0)
        result['bb_upper'] = result['bb_middle'] + (2 * result['bb_std'])
        result['bb_lower'] = result['bb_middle'] - (2 * result['bb_std'])
        
        # Calculate BB width
        width = (result['bb_upper'] - result['bb_lower']) / result['bb_middle']
        # Always create the column so downstream never KeyErrors
        result['bb_width'] = width.astype(float)
        
        # Calculate BB width percentile for squeeze detection (also min_periods safe)
        result['bb_width_percentile'] = result['bb_width'].rolling(50, min_periods=min(50, len(df))).rank(pct=True)
        
        # Clean up intermediate columns
        result = result.drop(columns=['bb_middle', 'bb_std', 'bb_upper', 'bb_lower'])
        
        return result
    
    def calculate_keltner_channels(self, df: pd.DataFrame, min_periods: int | None = None) -> pd.DataFrame:
        """
        Calculate Keltner Channels for volatility analysis.
        
        Args:
            df: DataFrame with OHLCV data
            min_periods: Minimum periods for rolling calculations
            
        Returns:
            DataFrame with Keltner Channel columns
        """
        if df.empty:
            return df
        
        result = df.copy()
        
        period = self.indicator_params["keltner_period"]
        multiplier = self.indicator_params["keltner_multiplier"]
        
        # Allow partial windows
        if min_periods is None:
            min_periods = min(period, max(5, len(df)))
        
        # Calculate EMA
        result['keltner_middle'] = result['close'].ewm(span=period, min_periods=min_periods).mean()
        
        # Calculate ATR
        result['tr'] = np.maximum(
            result['high'] - result['low'],
            np.maximum(
                abs(result['high'] - result['close'].shift(1)),
                abs(result['low'] - result['close'].shift(1))
            )
        )
        result['atr'] = result['tr'].rolling(window=period, min_periods=min_periods).mean()
        
        # Calculate Keltner Channels
        result['keltner_upper'] = result['keltner_middle'] + (multiplier * result['atr'])
        result['keltner_lower'] = result['keltner_middle'] - (multiplier * result['atr'])
        
        # Calculate Keltner width
        result['keltner_width'] = (result['keltner_upper'] - result['keltner_lower']) / result['keltner_middle']
        
        # Clean up intermediate columns
        result = result.drop(columns=['tr', 'atr'])
        
        return result
    
    def detect_swing_highs_lows(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Detect swing highs and lows for trend analysis.
        
        Args:
            df: DataFrame with OHLCV data
            
        Returns:
            DataFrame with swing high/low columns
        """
        if df.empty:
            return df
        
        result = df.copy()
        
        lookback = self.indicator_params["swing_lookback"]
        
        # Detect swing highs
        result['swing_high'] = (
            (result['high'].rolling(lookback, center=True).max() == result['high']) &
            (result['high'].shift(-lookback//2) < result['high']) &
            (result['high'].shift(lookback//2) < result['high'])
        )
        
        # Detect swing lows
        result['swing_low'] = (
            (result['low'].rolling(lookback, center=True).min() == result['low']) &
            (result['low'].shift(-lookback//2) > result['low']) &
            (result['low'].shift(lookback//2) > result['low'])
        )
        
        # Calculate swing high/low values
        result['swing_high_value'] = np.where(result['swing_high'], result['high'], np.nan)
        result['swing_low_value'] = np.where(result['swing_low'], result['low'], np.nan)
        
        # Forward fill swing values
        result['swing_high_value'] = result['swing_high_value'].fillna(method='ffill')
        result['swing_low_value'] = result['swing_low_value'].fillna(method='ffill')
        
        return result
    
    def detect_golden_death_cross(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Detect Golden Cross (EMA50 > EMA200) and Death Cross (EMA50 < EMA200).
        
        Args:
            df: DataFrame with OHLCV data
            
        Returns:
            DataFrame with cross signals
        """
        if df.empty or len(df) < 200:
            return df
        
        result = df.copy()
        
        # Calculate EMAs
        result['ema_50'] = result['close'].ewm(span=50).mean()
        result['ema_200'] = result['close'].ewm(span=200).mean()
        
        # Detect crosses
        result['golden_cross'] = (
            (result['ema_50'] > result['ema_200']) &
            (result['ema_50'].shift(1) <= result['ema_200'].shift(1))
        )
        
        result['death_cross'] = (
            (result['ema_50'] < result['ema_200']) &
            (result['ema_50'].shift(1) >= result['ema_200'].shift(1))
        )
        
        # Cross strength
        result['cross_strength'] = (result['ema_50'] - result['ema_200']) / result['ema_200']
        
        return result
    
    def detect_volume_breakout(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Detect volume-based breakouts.
        
        Args:
            df: DataFrame with OHLCV data
            
        Returns:
            DataFrame with volume breakout signals
        """
        if df.empty or 'volume' not in df.columns:
            return df
        
        result = df.copy()
        
        multiplier = self.indicator_params["volume_breakout_multiplier"]
        
        # Calculate volume metrics
        result['volume_sma_20'] = result['volume'].rolling(20, min_periods=10).mean()
        result['volume_sma_50'] = result['volume'].rolling(50, min_periods=25).mean()
        
        # Volume breakout conditions
        result['volume_spike'] = result['volume'] > (multiplier * result['volume_sma_20'])
        result['volume_trend_up'] = result['volume_sma_20'] > result['volume_sma_50']
        
        # Price breakout with volume confirmation
        result['price_breakout_high'] = result['close'] > result['high'].rolling(20, min_periods=10).max().shift(1)
        result['price_breakout_low'] = result['close'] < result['low'].rolling(20, min_periods=10).min().shift(1)
        
        # Combined breakout signal
        result['volume_price_breakout'] = (
            (result['price_breakout_high'] & result['volume_spike'] & result['volume_trend_up']) |
            (result['price_breakout_low'] & result['volume_spike'])
        )
        
        # Clean up intermediate columns
        result = result.drop(columns=['volume_sma_20', 'volume_sma_50'])
        
        return result
    
    def detect_volatility_squeeze(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Detect volatility squeeze (BB width < Keltner width).
        
        Args:
            df: DataFrame with OHLCV data
            
        Returns:
            DataFrame with volatility squeeze signals
        """
        if df.empty:
            return df
        
        result = df.copy()
        
        # Calculate BB width and Keltner width
        result = self.calculate_bollinger_width(result)
        result = self.calculate_keltner_channels(result)
        
        # Detect squeeze - defensive column access
        bb_width = result.get("bb_width")
        keltner_width = result.get("keltner_width")
        if bb_width is not None and keltner_width is not None:
            result['volatility_squeeze'] = bb_width.notna() & keltner_width.notna() & (bb_width < keltner_width)
            
            # Squeeze strength
            result['squeeze_strength'] = np.where(
                keltner_width.notna() & (keltner_width != 0),
                (keltner_width - bb_width) / keltner_width,
                np.nan
            )
        else:
            result['volatility_squeeze'] = False
            result['squeeze_strength'] = np.nan
        
        # Squeeze breakout
        result['squeeze_breakout'] = (
            result['volatility_squeeze'].shift(1) &
            ~result['volatility_squeeze'] &
            (result['close'] > result['close'].shift(1))
        )
        
        return result
    
    def calculate_all_advanced_indicators(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Calculate all advanced technical indicators.
        
        Args:
            df: DataFrame with OHLCV data
            
        Returns:
            DataFrame with all advanced indicators
        """
        if df.empty:
            return df
        
        result = df.copy()
        
        # Comprehensive set of all expected indicator columns
        expected_cols = [
            # ADX/DMI columns
            "tr", "dm_plus", "dm_minus", "tr_smooth", "dm_plus_smooth", "dm_minus_smooth",
            "di_plus", "di_minus", "dx", "adx",
            # CCI columns
            "typical_price", "sma_tp", "mean_deviation", "cci",
            # MFI columns
            "raw_money_flow", "price_change", "positive_money_flow", "negative_money_flow",
            "positive_mf_smooth", "negative_mf_smooth", "money_flow_ratio", "mfi",
            # OBV columns
            "obv", "obv_smooth",
            # VPT columns
            "price_change_pct", "vpt", "vpt_smooth",
            # Bollinger Bands columns
            "bb_middle", "bb_std", "bb_upper", "bb_lower", "bb_width", "bb_width_percentile",
            # Keltner Channels columns
            "keltner_middle", "atr", "keltner_upper", "keltner_lower", "keltner_width",
            # Swing High/Low columns
            "swing_high", "swing_low", "swing_high_value", "swing_low_value",
            # Golden/Death Cross columns
            "ema_50", "ema_200", "golden_cross", "death_cross", "cross_strength",
            # Volume Breakout columns
            "volume_sma_20", "volume_sma_50", "volume_spike", "volume_trend_up",
            "price_breakout_high", "price_breakout_low", "volume_price_breakout",
            # Volatility Squeeze columns
            "volatility_squeeze", "squeeze_strength", "squeeze_breakout"
        ]
        
        try:
            # Calculate all indicators
            result = self.calculate_adx_dmi(result)
            result = self.calculate_cci(result)
            result = self.calculate_mfi(result)
            result = self.calculate_obv(result)
            result = self.calculate_vpt(result)
            result = self.calculate_bollinger_width(result)
            result = self.calculate_keltner_channels(result)
            result = self.detect_swing_highs_lows(result)
            result = self.detect_golden_death_cross(result)
            result = self.detect_volume_breakout(result)
            result = self.detect_volatility_squeeze(result)
            
            # Ensure all expected columns exist (fill missing with NaN)
            for col in expected_cols:
                if col not in result.columns:
                    result[col] = np.nan
                # Enforce consistent data types
                result[col] = result[col].astype("float64")
            
            logger.info(f"Calculated advanced technical indicators: {len(result.columns)} columns")
            
        except Exception as e:
            # Never blow up the pipeline; log once, then degrade
            logger.warning("Advanced indicators degraded (%s). Returning placeholder columns.", e)
            # Ensure all expected columns exist (fill missing with NaN)
            for col in expected_cols:
                if col not in result.columns:
                    result[col] = np.nan
        finally:
            # Schema guarantee: ensure columns exist even if above failed or history is too short
            for col in expected_cols:
                if col not in result:
                    result[col] = np.nan
        
        return result



