"""
KAMA Efficiency Signal

Efficiency Ratio (ER) = |Price_t - Price_{t-n}| / sum |ΔPrice|
KAMA or use ER threshold to gate trend scores.
"""

from __future__ import annotations
import pandas as pd
import numpy as np
from typing import Optional, Dict, Any


def compute_signal(
    ohlcv: pd.DataFrame,
    lookback: int = 10,
    er_threshold: float = 0.3,
    **kwargs
) -> pd.DataFrame:
    """
    Compute KAMA efficiency signal.
    
    Args:
        ohlcv: OHLCV data with columns ['open', 'high', 'low', 'close', 'volume']
        lookback: Lookback period for efficiency ratio calculation
        er_threshold: Efficiency ratio threshold for trend gating
        
    Returns:
        Signal scores DataFrame [date x symbol]
    """
    if ohlcv.empty:
        return pd.DataFrame()
    
    # Ensure required columns exist
    required_cols = ['close']
    if not all(col in ohlcv.columns for col in required_cols):
        raise ValueError(f"OHLCV data must contain columns: {required_cols}")
    
    signals = pd.DataFrame(index=ohlcv.index, columns=ohlcv.columns, dtype=float)
    
    for symbol in ohlcv.columns:
        if symbol not in ['open', 'high', 'low', 'close', 'volume']:
            continue
        
        symbol_data = ohlcv[symbol]
        close_prices = symbol_data['close']
        
        # Calculate efficiency ratio
        er = calculate_efficiency_ratio(close_prices, lookback)
        
        # Calculate trend score (simple momentum)
        trend_score = calculate_trend_score(close_prices, lookback)
        
        # Gate trend score by efficiency ratio
        gated_signal = np.where(er >= er_threshold, trend_score, 0)
        
        # Normalize signal
        signal_std = pd.Series(gated_signal, index=close_prices.index).rolling(window=20, min_periods=5).std()
        signal_mean = pd.Series(gated_signal, index=close_prices.index).rolling(window=20, min_periods=5).mean()
        
        # Z-score normalization
        normalized_signal = (gated_signal - signal_mean) / (signal_std + 1e-8)
        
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


def calculate_efficiency_ratio(
    prices: pd.Series,
    lookback: int = 10
) -> np.ndarray:
    """
    Calculate efficiency ratio for price series.
    
    Args:
        prices: Price series
        lookback: Lookback period
        
    Returns:
        Efficiency ratio array
    """
    if len(prices) < lookback + 1:
        return np.full(len(prices), np.nan)
    
    # Calculate price change over lookback period
    price_change = np.abs(prices - prices.shift(lookback))
    
    # Calculate sum of absolute price changes
    abs_changes = np.abs(prices.diff())
    sum_abs_changes = abs_changes.rolling(window=lookback, min_periods=lookback).sum()
    
    # Efficiency ratio
    er = price_change / (sum_abs_changes + 1e-8)
    
    return er.values


def calculate_trend_score(
    prices: pd.Series,
    lookback: int = 10
) -> np.ndarray:
    """
    Calculate trend score based on price momentum.
    
    Args:
        prices: Price series
        lookback: Lookback period
        
    Returns:
        Trend score array
    """
    if len(prices) < lookback + 1:
        return np.full(len(prices), np.nan)
    
    # Simple momentum score
    momentum = (prices - prices.shift(lookback)) / prices.shift(lookback)
    
    # Alternative: linear regression slope
    # This could be enhanced with actual linear regression
    
    return momentum.values


def calculate_kama(
    prices: pd.Series,
    er_period: int = 10,
    fast_sc: float = 2.0,
    slow_sc: float = 30.0,
    **kwargs
) -> pd.Series:
    """
    Calculate Kaufman's Adaptive Moving Average (KAMA).
    
    Args:
        prices: Price series
        er_period: Period for efficiency ratio calculation
        fast_sc: Fast smoothing constant
        slow_sc: Slow smoothing constant
        
    Returns:
        KAMA series
    """
    if len(prices) < er_period + 1:
        return pd.Series(index=prices.index, dtype=float)
    
    # Calculate efficiency ratio
    er = calculate_efficiency_ratio(prices, er_period)
    er_series = pd.Series(er, index=prices.index)
    
    # Calculate smoothing constant
    # SC = [ER * (2/(fast_sc+1) - 2/(slow_sc+1)) + 2/(slow_sc+1)]^2
    fast_alpha = 2.0 / (fast_sc + 1)
    slow_alpha = 2.0 / (slow_sc + 1)
    
    sc = (er_series * (fast_alpha - slow_alpha) + slow_alpha) ** 2
    
    # Calculate KAMA
    kama = pd.Series(index=prices.index, dtype=float)
    kama.iloc[0] = prices.iloc[0]
    
    for i in range(1, len(prices)):
        if pd.isna(sc.iloc[i]) or pd.isna(kama.iloc[i-1]):
            kama.iloc[i] = kama.iloc[i-1]
        else:
            kama.iloc[i] = kama.iloc[i-1] + sc.iloc[i] * (prices.iloc[i] - kama.iloc[i-1])
    
    return kama


def calculate_adaptive_volatility(
    prices: pd.Series,
    er_period: int = 10,
    vol_period: int = 20,
    **kwargs
) -> pd.Series:
    """
    Calculate adaptive volatility based on efficiency ratio.
    
    Args:
        prices: Price series
        er_period: Period for efficiency ratio calculation
        vol_period: Period for volatility calculation
        
    Returns:
        Adaptive volatility series
    """
    if len(prices) < max(er_period, vol_period) + 1:
        return pd.Series(index=prices.index, dtype=float)
    
    # Calculate efficiency ratio
    er = calculate_efficiency_ratio(prices, er_period)
    er_series = pd.Series(er, index=prices.index)
    
    # Calculate rolling volatility
    returns = prices.pct_change()
    rolling_vol = returns.rolling(window=vol_period, min_periods=vol_period).std()
    
    # Adaptive volatility = base_vol * (1 + er)
    adaptive_vol = rolling_vol * (1 + er_series)
    
    return adaptive_vol


def get_signal_metadata() -> Dict[str, Any]:
    """
    Get signal metadata for documentation and analysis.
    
    Returns:
        Signal metadata dictionary
    """
    return {
        "name": "KAMA Efficiency",
        "description": "Efficiency ratio gated trend signal",
        "type": "trend",
        "lookback": 10,
        "parameters": {
            "lookback": "Lookback period for efficiency ratio",
            "er_threshold": "Efficiency ratio threshold for trend gating",
        },
        "output": "Z-score of gated trend signal [-3, 3]",
        "filters": [
            "Efficiency ratio threshold",
            "Rolling window validation",
            "Z-score normalization"
        ],
        "strengths": [
            "Adapts to market efficiency",
            "Filters noise in choppy markets",
            "Robust trend detection"
        ],
        "weaknesses": [
            "May lag in fast markets",
            "Sensitive to threshold choice",
            "Requires sufficient data"
        ]
    }




