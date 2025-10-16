"""
Distance to 20-Day High/Low Signal

(Price - 20D High)/ATR and (20D Low - Price)/ATR
Pullback favorer signal
"""

from __future__ import annotations
import pandas as pd
import numpy as np
from typing import Optional, Dict, Any


def compute_signal(
    ohlcv: pd.DataFrame,
    lookback: int = 20,
    atr_period: int = 14,
    **kwargs
) -> pd.DataFrame:
    """
    Compute distance to 20-day high/low signal.
    
    Args:
        ohlcv: OHLCV data with columns ['open', 'high', 'low', 'close', 'volume']
        lookback: Lookback period for high/low calculation
        atr_period: Period for ATR calculation
        
    Returns:
        Signal scores DataFrame [date x symbol]
    """
    if ohlcv.empty:
        return pd.DataFrame()
    
    # Ensure required columns exist
    required_cols = ['open', 'high', 'low', 'close']
    if not all(col in ohlcv.columns for col in required_cols):
        raise ValueError(f"OHLCV data must contain columns: {required_cols}")
    
    signals = pd.DataFrame(index=ohlcv.index, columns=ohlcv.columns, dtype=float)
    
    for symbol in ohlcv.columns:
        if symbol not in ['open', 'high', 'low', 'close', 'volume']:
            continue
        
        symbol_data = ohlcv[symbol]
        
        # Calculate True Range for ATR
        true_range = calculate_true_range(symbol_data)
        
        # Calculate ATR
        atr = true_range.rolling(window=atr_period, min_periods=atr_period).mean()
        
        # Calculate rolling high and low
        rolling_high = symbol_data['high'].rolling(window=lookback, min_periods=lookback).max()
        rolling_low = symbol_data['low'].rolling(window=lookback, min_periods=lookback).min()
        
        # Calculate distances
        dist_to_high = (symbol_data['close'] - rolling_high) / (atr + 1e-8)
        dist_to_low = (rolling_low - symbol_data['close']) / (atr + 1e-8)
        
        # Combine distances (positive for pullback to low, negative for pullback to high)
        signal_values = dist_to_low - dist_to_high
        
        # Normalize signal
        signal_std = pd.Series(signal_values, index=symbol_data.index).rolling(window=20, min_periods=5).std()
        signal_mean = pd.Series(signal_values, index=symbol_data.index).rolling(window=20, min_periods=5).mean()
        
        # Z-score normalization
        normalized_signal = (signal_values - signal_mean) / (signal_std + 1e-8)
        
        # Cap extreme values
        normalized_signal = np.clip(normalized_signal, -3, 3)
        
        signals[symbol] = normalized_signal
    
    # Remove non-symbol columns
    symbol_cols = [col for col in signals.columns if col not in ['open', 'high', 'low', 'close', 'volume']]
    if symbol_cols:
        signals = signals[symbol_cols]
    else:
        signals = pd.DataFrame(index=ohlcv.index)
    
    return signals


def calculate_true_range(
    ohlcv_data: pd.DataFrame
) -> pd.Series:
    """
    Calculate True Range for OHLC data.
    
    Args:
        ohlcv_data: OHLC data with columns ['open', 'high', 'low', 'close']
        
    Returns:
        True Range series
    """
    # True Range = max(high-low, abs(high-prev_close), abs(low-prev_close))
    high_low = ohlcv_data['high'] - ohlcv_data['low']
    high_prev_close = np.abs(ohlcv_data['high'] - ohlcv_data['close'].shift(1))
    low_prev_close = np.abs(ohlcv_data['low'] - ohlcv_data['close'].shift(1))
    
    true_range = np.maximum(high_low, np.maximum(high_prev_close, low_prev_close))
    
    return true_range


def calculate_pullback_strength(
    ohlcv: pd.DataFrame,
    lookback: int = 20,
    atr_period: int = 14,
    **kwargs
) -> pd.DataFrame:
    """
    Calculate pullback strength metric.
    
    Args:
        ohlcv: OHLCV data
        lookback: Lookback period for high/low calculation
        atr_period: Period for ATR calculation
        
    Returns:
        Pullback strength DataFrame
    """
    if ohlcv.empty:
        return pd.DataFrame()
    
    strength = pd.DataFrame(index=ohlcv.index, columns=ohlcv.columns, dtype=float)
    
    for symbol in ohlcv.columns:
        if symbol not in ['open', 'high', 'low', 'close', 'volume']:
            continue
        
        symbol_data = ohlcv[symbol]
        
        # Calculate True Range for ATR
        true_range = calculate_true_range(symbol_data)
        atr = true_range.rolling(window=atr_period, min_periods=atr_period).mean()
        
        # Calculate rolling high and low
        rolling_high = symbol_data['high'].rolling(window=lookback, min_periods=lookback).max()
        rolling_low = symbol_data['low'].rolling(window=lookback, min_periods=lookback).min()
        
        # Calculate pullback strength
        # Strength = (distance to extreme) / ATR
        dist_to_high = (rolling_high - symbol_data['close']) / (atr + 1e-8)
        dist_to_low = (symbol_data['close'] - rolling_low) / (atr + 1e-8)
        
        # Use minimum distance (closer to extreme)
        pullback_strength = np.minimum(dist_to_high, dist_to_low)
        
        strength[symbol] = pullback_strength
    
    # Remove non-symbol columns
    symbol_cols = [col for col in strength.columns if col not in ['open', 'high', 'low', 'close', 'volume']]
    if symbol_cols:
        strength = strength[symbol_cols]
    else:
        strength = pd.DataFrame(index=ohlcv.index)
    
    return strength


def calculate_support_resistance_levels(
    ohlcv: pd.DataFrame,
    lookback: int = 20,
    **kwargs
) -> Dict[str, pd.DataFrame]:
    """
    Calculate support and resistance levels.
    
    Args:
        ohlcv: OHLCV data
        lookback: Lookback period for level calculation
        
    Returns:
        Dictionary with support and resistance DataFrames
    """
    if ohlcv.empty:
        return {}
    
    support = pd.DataFrame(index=ohlcv.index, columns=ohlcv.columns, dtype=float)
    resistance = pd.DataFrame(index=ohlcv.index, columns=ohlcv.columns, dtype=float)
    
    for symbol in ohlcv.columns:
        if symbol not in ['open', 'high', 'low', 'close', 'volume']:
            continue
        
        symbol_data = ohlcv[symbol]
        
        # Calculate rolling high and low
        rolling_high = symbol_data['high'].rolling(window=lookback, min_periods=lookback).max()
        rolling_low = symbol_data['low'].rolling(window=lookback, min_periods=lookback).min()
        
        # Support and resistance levels
        support[symbol] = rolling_low
        resistance[symbol] = rolling_high
    
    # Remove non-symbol columns
    symbol_cols = [col for col in support.columns if col not in ['open', 'high', 'low', 'close', 'volume']]
    if symbol_cols:
        support = support[symbol_cols]
        resistance = resistance[symbol_cols]
    else:
        support = pd.DataFrame(index=ohlcv.index)
        resistance = pd.DataFrame(index=ohlcv.index)
    
    return {
        "support": support,
        "resistance": resistance
    }


def calculate_bounce_probability(
    ohlcv: pd.DataFrame,
    lookback: int = 20,
    atr_period: int = 14,
    **kwargs
) -> pd.DataFrame:
    """
    Calculate bounce probability from support/resistance levels.
    
    Args:
        ohlcv: OHLCV data
        lookback: Lookback period for level calculation
        atr_period: Period for ATR calculation
        
    Returns:
        Bounce probability DataFrame
    """
    if ohlcv.empty:
        return pd.DataFrame()
    
    bounce_prob = pd.DataFrame(index=ohlcv.index, columns=ohlcv.columns, dtype=float)
    
    for symbol in ohlcv.columns:
        if symbol not in ['open', 'high', 'low', 'close', 'volume']:
            continue
        
        symbol_data = ohlcv[symbol]
        
        # Calculate True Range for ATR
        true_range = calculate_true_range(symbol_data)
        atr = true_range.rolling(window=atr_period, min_periods=atr_period).mean()
        
        # Calculate rolling high and low
        rolling_high = symbol_data['high'].rolling(window=lookback, min_periods=lookback).max()
        rolling_low = symbol_data['low'].rolling(window=lookback, min_periods=lookback).min()
        
        # Calculate distance to levels
        dist_to_high = (rolling_high - symbol_data['close']) / (atr + 1e-8)
        dist_to_low = (symbol_data['close'] - rolling_low) / (atr + 1e-8)
        
        # Bounce probability based on distance to levels
        # Closer to level = higher bounce probability
        bounce_prob[symbol] = 1.0 / (1.0 + np.minimum(dist_to_high, dist_to_low))
    
    # Remove non-symbol columns
    symbol_cols = [col for col in bounce_prob.columns if col not in ['open', 'high', 'low', 'close', 'volume']]
    if symbol_cols:
        bounce_prob = bounce_prob[symbol_cols]
    else:
        bounce_prob = pd.DataFrame(index=ohlcv.index)
    
    return bounce_prob


def get_signal_metadata() -> Dict[str, Any]:
    """
    Get signal metadata for documentation and analysis.
    
    Returns:
        Signal metadata dictionary
    """
    return {
        "name": "Distance to 20D High/Low",
        "description": "Pullback favorer based on distance to recent extremes",
        "type": "mean_reversion",
        "lookback": 20,
        "parameters": {
            "lookback": "Lookback period for high/low calculation",
            "atr_period": "Period for ATR calculation",
        },
        "output": "Z-score of pullback signal [-3, 3]",
        "filters": [
            "ATR normalization",
            "Rolling window validation",
            "Z-score normalization"
        ],
        "strengths": [
            "Captures pullback opportunities",
            "ATR-normalized distances",
            "Mean reversion bias"
        ],
        "weaknesses": [
            "May miss trend continuations",
            "Sensitive to ATR calculation",
            "Requires sufficient volatility"
        ]
    }




