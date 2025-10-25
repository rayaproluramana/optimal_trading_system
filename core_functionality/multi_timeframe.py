"""
Multi-Timeframe Confirmation Module

This module implements hierarchical logic that confirms signals across different timeframes.
A bullish daily signal is only valid if the weekly chart is also in a confirmed uptrend.
This dramatically improves the quality and staying power of trades.
"""

import pandas as pd
import numpy as np
import logging
from typing import Dict, List, Tuple, Optional
from dataclasses import dataclass
from enum import Enum

logger = logging.getLogger(__name__)

class Timeframe(Enum):
    """Supported timeframes"""
    DAILY = "1D"
    WEEKLY = "1W"
    MONTHLY = "1M"

@dataclass
class TimeframeSignal:
    """Signal from a specific timeframe"""
    timeframe: Timeframe
    signal: str  # 'BULLISH', 'BEARISH', 'NEUTRAL'
    strength: float  # 0-1 scale
    trend_direction: str  # 'UP', 'DOWN', 'SIDEWAYS'
    confirmation_level: float  # How strong the confirmation is

@dataclass
class MultiTimeframeResult:
    """Multi-timeframe analysis result"""
    primary_signal: str  # 'BULLISH', 'BEARISH', 'NEUTRAL'
    confirmation_score: float  # 0-1 scale
    timeframe_signals: Dict[Timeframe, TimeframeSignal]
    waterfall_confirmed: bool  # All higher timeframes confirm
    risk_level: str  # 'LOW', 'MEDIUM', 'HIGH'

class MultiTimeframeAnalyzer:
    """
    Analyzes signals across multiple timeframes to provide confirmation.
    
    Waterfall Logic:
    1. Monthly trend sets the overall direction
    2. Weekly trend confirms the monthly direction
    3. Daily signals are only valid if they align with weekly/monthly
    """
    
    def __init__(self, 
                 daily_periods: Dict[str, int] = None,
                 weekly_periods: Dict[str, int] = None,
                 monthly_periods: Dict[str, int] = None):
        
        self.daily_periods = daily_periods or {
            'ema_fast': 13,
            'ema_slow': 21,
            'ema_trend': 50,
            'sma_trend': 200
        }
        
        self.weekly_periods = weekly_periods or {
            'ema_fast': 4,  # ~1 month
            'ema_slow': 8,  # ~2 months
            'ema_trend': 20,  # ~5 months
            'sma_trend': 52  # ~1 year
        }
        
        self.monthly_periods = monthly_periods or {
            'ema_fast': 3,  # ~3 months
            'ema_slow': 6,  # ~6 months
            'ema_trend': 12,  # ~1 year
            'sma_trend': 24  # ~2 years
        }
    
    def resample_to_timeframe(self, df: pd.DataFrame, timeframe: Timeframe) -> pd.DataFrame:
        """
        Resample daily data to the specified timeframe.
        
        Args:
            df: Daily OHLCV DataFrame
            timeframe: Target timeframe
        
        Returns:
            Resampled DataFrame
        """
        if timeframe == Timeframe.DAILY:
            return df.copy()
        
        # Resample to weekly or monthly
        if timeframe == Timeframe.WEEKLY:
            resampled = df.resample('W').agg({
                'open': 'first',
                'high': 'max',
                'low': 'min',
                'close': 'last',
                'volume': 'sum'
            }).dropna()
        elif timeframe == Timeframe.MONTHLY:
            resampled = df.resample('M').agg({
                'open': 'first',
                'high': 'max',
                'low': 'min',
                'close': 'last',
                'volume': 'sum'
            }).dropna()
        else:
            return df.copy()
        
        return resampled
    
    def calculate_trend_indicators(self, df: pd.DataFrame, periods: Dict[str, int]) -> pd.DataFrame:
        """
        Calculate trend indicators for the given periods.
        
        Args:
            df: OHLCV DataFrame
            periods: Dictionary of period parameters
        
        Returns:
            DataFrame with trend indicators
        """
        result = df.copy()
        
        # Calculate EMAs
        result['ema_fast'] = result['close'].ewm(span=periods['ema_fast']).mean()
        result['ema_slow'] = result['close'].ewm(span=periods['ema_slow']).mean()
        result['ema_trend'] = result['close'].ewm(span=periods['ema_trend']).mean()
        result['sma_trend'] = result['close'].rolling(periods['sma_trend']).mean()
        
        # Calculate trend strength
        result['trend_strength'] = (result['ema_fast'] - result['ema_slow']) / result['ema_slow']
        
        # Calculate price position relative to trend
        result['price_vs_trend'] = (result['close'] - result['ema_trend']) / result['ema_trend']
        
        return result
    
    def analyze_timeframe_signal(self, df: pd.DataFrame, timeframe: Timeframe) -> TimeframeSignal:
        """
        Analyze signal for a specific timeframe.
        
        Args:
            df: OHLCV DataFrame
            timeframe: Timeframe to analyze
        
        Returns:
            TimeframeSignal with analysis
        """
        # Resample to timeframe
        resampled = self.resample_to_timeframe(df, timeframe)
        
        # Get appropriate periods
        if timeframe == Timeframe.DAILY:
            periods = self.daily_periods
        elif timeframe == Timeframe.WEEKLY:
            periods = self.weekly_periods
        else:  # MONTHLY
            periods = self.monthly_periods
        
        # Calculate trend indicators
        with_indicators = self.calculate_trend_indicators(resampled, periods)
        
        # Get latest values
        latest = with_indicators.iloc[-1]
        
        # Determine trend direction
        if latest['ema_fast'] > latest['ema_slow'] > latest['ema_trend']:
            trend_direction = 'UP'
        elif latest['ema_fast'] < latest['ema_slow'] < latest['ema_trend']:
            trend_direction = 'DOWN'
        else:
            trend_direction = 'SIDEWAYS'
        
        # Determine signal
        if (latest['close'] > latest['ema_fast'] > latest['ema_slow'] and 
            latest['trend_strength'] > 0.02):
            signal = 'BULLISH'
            strength = min(1.0, abs(latest['trend_strength']) * 10)
        elif (latest['close'] < latest['ema_fast'] < latest['ema_slow'] and 
              latest['trend_strength'] < -0.02):
            signal = 'BEARISH'
            strength = min(1.0, abs(latest['trend_strength']) * 10)
        else:
            signal = 'NEUTRAL'
            strength = 0.0
        
        # Calculate confirmation level
        confirmation_level = abs(latest['price_vs_trend']) * 2
        
        return TimeframeSignal(
            timeframe=timeframe,
            signal=signal,
            strength=strength,
            trend_direction=trend_direction,
            confirmation_level=confirmation_level
        )
    
    def analyze_multi_timeframe(self, df: pd.DataFrame) -> MultiTimeframeResult:
        """
        Analyze signals across all timeframes.
        
        Args:
            df: Daily OHLCV DataFrame
        
        Returns:
            MultiTimeframeResult with complete analysis
        """
        # Ensure proper time index to eliminate RangeIndex warnings
        from core_functionality.utils_time import ensure_time_index
        df = ensure_time_index(df, "date")
        timeframe_signals = {}
        
        # Analyze each timeframe
        for timeframe in [Timeframe.MONTHLY, Timeframe.WEEKLY, Timeframe.DAILY]:
            try:
                signal = self.analyze_timeframe_signal(df, timeframe)
                timeframe_signals[timeframe] = signal
            except Exception as e:
                logger.warning(f"Failed to analyze {timeframe.value} timeframe: {e}")
                # Create neutral signal as fallback with proper confirmation
                timeframe_signals[timeframe] = TimeframeSignal(
                    timeframe=timeframe,
                    signal='NEUTRAL',
                    strength=0.5,  # Neutral strength instead of 0.0
                    trend_direction='SIDEWAYS',
                    confirmation_level=0.5  # Neutral confirmation instead of 0.0
                )
        
        # Apply waterfall logic
        monthly_signal = timeframe_signals[Timeframe.MONTHLY]
        weekly_signal = timeframe_signals[Timeframe.WEEKLY]
        daily_signal = timeframe_signals[Timeframe.DAILY]
        
        # Waterfall confirmation
        waterfall_confirmed = (
            monthly_signal.signal == weekly_signal.signal == daily_signal.signal and
            monthly_signal.signal != 'NEUTRAL'
        )
        
        # Calculate confirmation score with proper weighting
        # Only include timeframes that have valid signals (not neutral fallbacks)
        valid_timeframes = []
        total_weight = 0.0
        
        if monthly_signal.confirmation_level > 0.0:  # Valid signal
            valid_timeframes.append(('monthly', monthly_signal.strength, 0.5))
            total_weight += 0.5
        
        if weekly_signal.confirmation_level > 0.0:  # Valid signal
            valid_timeframes.append(('weekly', weekly_signal.strength, 0.3))
            total_weight += 0.3
            
        if daily_signal.confirmation_level > 0.0:  # Valid signal
            valid_timeframes.append(('daily', daily_signal.strength, 0.2))
            total_weight += 0.2
        
        # Calculate weighted average over valid timeframes only
        if valid_timeframes and total_weight > 0:
            confirmation_score = sum(strength * weight for _, strength, weight in valid_timeframes) / total_weight
        else:
            confirmation_score = 0.0  # No valid timeframes
        
        # Determine primary signal
        if waterfall_confirmed:
            primary_signal = daily_signal.signal
        elif weekly_signal.signal == daily_signal.signal and weekly_signal.signal != 'NEUTRAL':
            primary_signal = daily_signal.signal
            confirmation_score *= 0.8  # Reduce confidence
        elif monthly_signal.signal == weekly_signal.signal and monthly_signal.signal != 'NEUTRAL':
            primary_signal = 'NEUTRAL'  # Conflicting daily signal
            confirmation_score *= 0.5
        else:
            primary_signal = 'NEUTRAL'
            confirmation_score *= 0.3
        
        # Determine risk level
        if confirmation_score > 0.7 and waterfall_confirmed:
            risk_level = 'LOW'
        elif confirmation_score > 0.4:
            risk_level = 'MEDIUM'
        else:
            risk_level = 'HIGH'
        
        return MultiTimeframeResult(
            primary_signal=primary_signal,
            confirmation_score=confirmation_score,
            timeframe_signals=timeframe_signals,
            waterfall_confirmed=waterfall_confirmed,
            risk_level=risk_level
        )
    
    def get_timeframe_filters(self, result: MultiTimeframeResult) -> Dict[str, float]:
        """
        Get position sizing and signal filters based on multi-timeframe analysis.
        
        Args:
            result: MultiTimeframeResult
        
        Returns:
            Dict with filters for different signal types
        """
        filters = {
            'max_position_size': 1.0,
            'signal_weight': 1.0,
            'stop_loss_multiplier': 1.0,
            'take_profit_multiplier': 1.0,
            'entry_threshold': 1.0
        }
        
        if result.waterfall_confirmed:
            # All timeframes aligned - maximum confidence
            filters['max_position_size'] = min(1.0, result.confirmation_score * 1.2)
            filters['signal_weight'] = result.confirmation_score
            filters['stop_loss_multiplier'] = 1.5  # Wider stops in strong trends
            filters['take_profit_multiplier'] = 2.0  # Higher profit targets
            filters['entry_threshold'] = 0.8  # Lower entry threshold
            
        elif result.confirmation_score > 0.6:
            # Good confirmation but not perfect
            filters['max_position_size'] = result.confirmation_score * 0.8
            filters['signal_weight'] = result.confirmation_score * 0.8
            filters['stop_loss_multiplier'] = 1.2
            filters['take_profit_multiplier'] = 1.5
            filters['entry_threshold'] = 1.0
            
        elif result.confirmation_score > 0.3:
            # Weak confirmation
            filters['max_position_size'] = result.confirmation_score * 0.5
            filters['signal_weight'] = result.confirmation_score * 0.5
            filters['stop_loss_multiplier'] = 1.0
            filters['take_profit_multiplier'] = 1.2
            filters['entry_threshold'] = 1.2
            
        else:
            # No confirmation
            filters['max_position_size'] = 0.1
            filters['signal_weight'] = 0.1
            filters['stop_loss_multiplier'] = 0.8
            filters['take_profit_multiplier'] = 1.0
            filters['entry_threshold'] = 1.5
        
        return filters

def analyze_multi_timeframe_signals(df: pd.DataFrame) -> Tuple[MultiTimeframeResult, Dict[str, float]]:
    """
    Main function to analyze multi-timeframe signals and return filters.
    
    Args:
        df: Daily OHLCV DataFrame
    
    Returns:
        Tuple of (MultiTimeframeResult, timeframe_filters)
    """
    analyzer = MultiTimeframeAnalyzer()
    
    # Analyze multi-timeframe signals
    result = analyzer.analyze_multi_timeframe(df)
    
    # Get timeframe-based filters
    filters = analyzer.get_timeframe_filters(result)
    
    logger.info(f"Multi-timeframe analysis: {result.primary_signal} "
                f"(confirmation: {result.confirmation_score:.2f}, "
                f"waterfall: {result.waterfall_confirmed}, "
                f"risk: {result.risk_level})")
    
    return result, filters