"""
Range Thrust Signal

CTM = (Close-Open)/TrueRange
Volume z-score gate
Signal = CTM * volume_gate
"""

from __future__ import annotations
import pandas as pd
import numpy as np
from typing import Optional, Dict, Any


def compute_signal(
    ohlcv: pd.DataFrame,
    lookback: int = 20,
    volume_threshold: float = 1.0,
    **kwargs
) -> pd.DataFrame:
    """
    Compute range thrust signal.
    
    Args:
        ohlcv: OHLCV data with columns ['open', 'high', 'low', 'close', 'volume']
        lookback: Lookback period for volume z-score calculation
        volume_threshold: Volume z-score threshold for gating
        
    Returns:
        Signal scores DataFrame [date x symbol]
    """
    if ohlcv.empty:
        return pd.DataFrame()
    
    # Ensure required columns exist
    required_cols = ['open', 'high', 'low', 'close', 'volume']
    if not all(col in ohlcv.columns for col in required_cols):
        raise ValueError(f"OHLCV data must contain columns: {required_cols}")
    
    signals = pd.DataFrame(index=ohlcv.index, columns=ohlcv.columns, dtype=float)
    
    for symbol in ohlcv.columns:
        if symbol not in ['open', 'high', 'low', 'close', 'volume']:
            continue
        
        symbol_data = ohlcv[symbol]
        
        # Calculate True Range
        true_range = calculate_true_range(symbol_data)
        
        # Calculate Close-to-Open Momentum (CTM)
        ctm = (symbol_data['close'] - symbol_data['open']) / (true_range + 1e-8)
        
        # Calculate volume z-score
        volume_zscore = calculate_volume_zscore(symbol_data['volume'], lookback)
        
        # Volume gate
        volume_gate = np.where(volume_zscore >= volume_threshold, 1.0, 0.0)
        
        # Final signal
        signal_values = ctm * volume_gate
        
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


def calculate_volume_zscore(
    volume: pd.Series,
    lookback: int = 20
) -> np.ndarray:
    """
    Calculate volume z-score.
    
    Args:
        volume: Volume series
        lookback: Lookback period for z-score calculation
        
    Returns:
        Volume z-score array
    """
    if len(volume) < lookback:
        return np.full(len(volume), np.nan)
    
    # Calculate rolling mean and std
    volume_mean = volume.rolling(window=lookback, min_periods=lookback).mean()
    volume_std = volume.rolling(window=lookback, min_periods=lookback).std()
    
    # Calculate z-score
    volume_zscore = (volume - volume_mean) / (volume_std + 1e-8)
    
    return volume_zscore.values


def calculate_range_efficiency(
    ohlcv: pd.DataFrame,
    lookback: int = 20,
    **kwargs
) -> pd.DataFrame:
    """
    Calculate range efficiency metric.
    
    Args:
        ohlcv: OHLCV data
        lookback: Lookback period
        
    Returns:
        Range efficiency DataFrame
    """
    if ohlcv.empty:
        return pd.DataFrame()
    
    efficiency = pd.DataFrame(index=ohlcv.index, columns=ohlcv.columns, dtype=float)
    
    for symbol in ohlcv.columns:
        if symbol not in ['open', 'high', 'low', 'close', 'volume']:
            continue
        
        symbol_data = ohlcv[symbol]
        
        # Calculate True Range
        true_range = calculate_true_range(symbol_data)
        
        # Calculate range efficiency
        # Efficiency = (close - open) / true_range
        range_eff = (symbol_data['close'] - symbol_data['open']) / (true_range + 1e-8)
        
        # Rolling efficiency
        rolling_eff = range_eff.rolling(window=lookback, min_periods=lookback).mean()
        
        efficiency[symbol] = rolling_eff
    
    # Remove non-symbol columns
    symbol_cols = [col for col in efficiency.columns if col not in ['open', 'high', 'low', 'close', 'volume']]
    if symbol_cols:
        efficiency = efficiency[symbol_cols]
    else:
        efficiency = pd.DataFrame(index=ohlcv.index)
    
    return efficiency


def calculate_volume_thrust(
    ohlcv: pd.DataFrame,
    lookback: int = 20,
    **kwargs
) -> pd.DataFrame:
    """
    Calculate volume thrust metric.
    
    Args:
        ohlcv: OHLCV data
        lookback: Lookback period
        
    Returns:
        Volume thrust DataFrame
    """
    if ohlcv.empty:
        return pd.DataFrame()
    
    thrust = pd.DataFrame(index=ohlcv.index, columns=ohlcv.columns, dtype=float)
    
    for symbol in ohlcv.columns:
        if symbol not in ['open', 'high', 'low', 'close', 'volume']:
            continue
        
        symbol_data = ohlcv[symbol]
        
        # Calculate volume z-score
        volume_zscore = calculate_volume_zscore(symbol_data['volume'], lookback)
        
        # Calculate price momentum
        price_momentum = (symbol_data['close'] - symbol_data['open']) / symbol_data['open']
        
        # Volume thrust = volume_zscore * price_momentum
        volume_thrust = volume_zscore * price_momentum
        
        thrust[symbol] = volume_thrust
    
    # Remove non-symbol columns
    symbol_cols = [col for col in thrust.columns if col not in ['open', 'high', 'low', 'close', 'volume']]
    if symbol_cols:
        thrust = thrust[symbol_cols]
    else:
        thrust = pd.DataFrame(index=ohlcv.index)
    
    return thrust


def get_signal_metadata() -> Dict[str, Any]:
    """
    Get signal metadata for documentation and analysis.
    
    Returns:
        Signal metadata dictionary
    """
    return {
        "name": "Range Thrust",
        "description": "Close-to-Open momentum gated by volume z-score",
        "type": "momentum",
        "lookback": 20,
        "parameters": {
            "lookback": "Lookback period for volume z-score",
            "volume_threshold": "Volume z-score threshold for gating",
        },
        "output": "Z-score of gated CTM signal [-3, 3]",
        "filters": [
            "Volume z-score threshold",
            "True Range normalization",
            "Rolling window validation"
        ],
        "strengths": [
            "Volume-confirmed signals",
            "Range-normalized momentum",
            "Captures intraday moves"
        ],
        "weaknesses": [
            "Sensitive to volume spikes",
            "May miss gradual moves",
            "Requires sufficient volume data"
        ]
    }




