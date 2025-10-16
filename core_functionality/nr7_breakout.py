"""
NR7 Breakout Signal

Detect NR7 (Narrow Range 7) or inside-day patterns.
Long if breakout up, short if breakout down.
Score proportional to breakout z-score.
"""

from __future__ import annotations
import pandas as pd
import numpy as np
from typing import Optional, Dict, Any


def compute_signal(
    ohlcv: pd.DataFrame,
    lookback: int = 7,
    min_volume: float = 0.5,
    **kwargs
) -> pd.DataFrame:
    """
    Compute NR7 breakout signal.
    
    Args:
        ohlcv: OHLCV data with columns ['open', 'high', 'low', 'close', 'volume']
        lookback: Lookback period for NR7 detection
        min_volume: Minimum volume threshold (as multiple of average)
        
    Returns:
        Signal scores DataFrame [date x symbol]
    """
    if ohlcv.empty:
        return pd.DataFrame()
    
    # Ensure required columns exist
    required_cols = ['open', 'high', 'low', 'close', 'volume']
    if not all(col in ohlcv.columns for col in required_cols):
        raise ValueError(f"OHLCV data must contain columns: {required_cols}")
    
    # Calculate daily range
    daily_range = ohlcv['high'] - ohlcv['low']
    
    # Calculate rolling minimum range over lookback period
    min_range = daily_range.rolling(window=lookback, min_periods=lookback).min()
    
    # Identify NR7 days (current range is minimum over lookback)
    is_nr7 = (daily_range == min_range) & (daily_range > 0)
    
    # Calculate volume threshold
    avg_volume = ohlcv['volume'].rolling(window=20, min_periods=1).mean()
    volume_threshold = avg_volume * min_volume
    
    # Filter by volume
    is_nr7 = is_nr7 & (ohlcv['volume'] >= volume_threshold)
    
    # Calculate breakout direction and strength
    signals = pd.DataFrame(index=ohlcv.index, columns=ohlcv.columns, dtype=float)
    
    for symbol in ohlcv.columns:
        if symbol not in ['open', 'high', 'low', 'close', 'volume']:
            continue
        
        symbol_data = ohlcv[symbol]
        symbol_nr7 = is_nr7[symbol]
        
        # Calculate breakout levels
        # Upper breakout: high > previous high
        # Lower breakout: low < previous low
        prev_high = symbol_data['high'].shift(1)
        prev_low = symbol_data['low'].shift(1)
        
        # Breakout conditions
        upper_breakout = (symbol_data['high'] > prev_high) & symbol_nr7
        lower_breakout = (symbol_data['low'] < prev_low) & symbol_nr7
        
        # Calculate breakout strength (z-score)
        # Use rolling standard deviation of range
        range_std = daily_range[symbol].rolling(window=20, min_periods=1).std()
        
        # Breakout strength
        upper_strength = np.where(
            upper_breakout & (range_std > 0),
            (symbol_data['high'] - prev_high) / range_std,
            0
        )
        
        lower_strength = np.where(
            lower_breakout & (range_std > 0),
            (prev_low - symbol_data['low']) / range_std,
            0
        )
        
        # Combine signals (positive for upper breakout, negative for lower)
        signal_values = upper_strength - lower_strength
        
        # Apply additional filters
        # Only signal on actual breakouts
        signal_values = np.where(
            upper_breakout | lower_breakout,
            signal_values,
            0
        )
        
        # Cap extreme values
        signal_values = np.clip(signal_values, -3, 3)
        
        signals[symbol] = signal_values
    
    # Remove non-symbol columns
    symbol_cols = [col for col in signals.columns if col not in ['open', 'high', 'low', 'close', 'volume']]
    if symbol_cols:
        signals = signals[symbol_cols]
    else:
        signals = pd.DataFrame(index=ohlcv.index)
    
    return signals


def detect_inside_day(
    ohlcv: pd.DataFrame,
    **kwargs
) -> pd.DataFrame:
    """
    Detect inside-day patterns (current range within previous range).
    
    Args:
        ohlcv: OHLCV data
        
    Returns:
        Boolean DataFrame indicating inside days
    """
    if ohlcv.empty:
        return pd.DataFrame()
    
    # Current range
    current_range = ohlcv['high'] - ohlcv['low']
    
    # Previous range
    prev_range = current_range.shift(1)
    
    # Previous high and low
    prev_high = ohlcv['high'].shift(1)
    prev_low = ohlcv['low'].shift(1)
    
    # Inside day conditions
    inside_high = ohlcv['high'] <= prev_high
    inside_low = ohlcv['low'] >= prev_low
    inside_day = inside_high & inside_low & (current_range > 0) & (prev_range > 0)
    
    return inside_day


def calculate_breakout_probability(
    ohlcv: pd.DataFrame,
    lookback: int = 20,
    **kwargs
) -> pd.DataFrame:
    """
    Calculate historical breakout probability for each symbol.
    
    Args:
        ohlcv: OHLCV data
        lookback: Lookback period for probability calculation
        
    Returns:
        Breakout probability DataFrame
    """
    if ohlcv.empty:
        return pd.DataFrame()
    
    # Calculate daily range
    daily_range = ohlcv['high'] - ohlcv['low']
    
    # Calculate rolling minimum range
    min_range = daily_range.rolling(window=lookback, min_periods=1).min()
    
    # Identify NR7 days
    is_nr7 = (daily_range == min_range) & (daily_range > 0)
    
    # Calculate breakout probability
    breakout_prob = is_nr7.rolling(window=lookback, min_periods=1).mean()
    
    return breakout_prob


def get_signal_metadata() -> Dict[str, Any]:
    """
    Get signal metadata for documentation and analysis.
    
    Returns:
        Signal metadata dictionary
    """
    return {
        "name": "NR7 Breakout",
        "description": "Narrow Range 7 breakout signal with volume filter",
        "type": "breakout",
        "lookback": 7,
        "parameters": {
            "lookback": "Number of days for NR7 detection",
            "min_volume": "Minimum volume threshold (multiple of average)",
        },
        "output": "Signal scores [-3, 3] based on breakout z-score",
        "filters": [
            "Volume threshold",
            "Range > 0",
            "Actual breakout confirmation"
        ],
        "strengths": [
            "Captures consolidation breakouts",
            "Volume-confirmed signals",
            "Z-score normalization"
        ],
        "weaknesses": [
            "May miss gradual breakouts",
            "Sensitive to volatility regime",
            "Requires sufficient volume"
        ]
    }




