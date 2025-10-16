"""
Hurst Proxy Signal

R/S or rolling DFA-lite analysis
Map to {trend, mean-revert} gate score in [-1,1]
"""

from __future__ import annotations
import pandas as pd
import numpy as np
from typing import Optional, Dict, Any
from scipy import stats


def compute_signal(
    ohlcv: pd.DataFrame,
    lookback: int = 20,
    min_periods: int = 10,
    **kwargs
) -> pd.DataFrame:
    """
    Compute Hurst proxy signal using R/S analysis.
    
    Args:
        ohlcv: OHLCV data with columns ['open', 'high', 'low', 'close', 'volume']
        lookback: Lookback period for R/S analysis
        min_periods: Minimum periods required for valid calculation
        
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
        
        # Calculate Hurst exponent using R/S analysis
        hurst_values = calculate_hurst_rs(close_prices, lookback, min_periods)
        
        # Map Hurst exponent to signal score
        # H > 0.5: trending (positive signal)
        # H < 0.5: mean-reverting (negative signal)
        # H = 0.5: random walk (zero signal)
        signal_values = 2 * (hurst_values - 0.5)  # Map [0,1] to [-1,1]
        
        # Cap values
        signal_values = np.clip(signal_values, -1, 1)
        
        signals[symbol] = signal_values
    
    # Remove non-symbol columns
    symbol_cols = [col for col in signals.columns if col not in ['open', 'high', 'low', 'close', 'volume']]
    if symbol_cols:
        signals = signals[symbol_cols]
    else:
        signals = pd.DataFrame(index=ohlcv.index)
    
    return signals


def calculate_hurst_rs(
    prices: pd.Series,
    lookback: int = 20,
    min_periods: int = 10
) -> np.ndarray:
    """
    Calculate Hurst exponent using R/S analysis.
    
    Args:
        prices: Price series
        lookback: Lookback period
        min_periods: Minimum periods required
        
    Returns:
        Hurst exponent array
    """
    if len(prices) < min_periods:
        return np.full(len(prices), np.nan)
    
    hurst_values = []
    
    for i in range(len(prices)):
        if i < lookback - 1:
            hurst_values.append(np.nan)
            continue
        
        # Get lookback window
        window = prices.iloc[i-lookback+1:i+1]
        
        # Remove NaN values
        window_clean = window.dropna()
        
        if len(window_clean) < min_periods:
            hurst_values.append(np.nan)
            continue
        
        # Calculate R/S statistic
        rs_stat = calculate_rs_statistic(window_clean)
        
        if rs_stat is None or rs_stat <= 0:
            hurst_values.append(np.nan)
            continue
        
        # Calculate Hurst exponent
        # R/S = (n^H) * constant
        # log(R/S) = H * log(n) + log(constant)
        # H = log(R/S) / log(n)
        n = len(window_clean)
        hurst = np.log(rs_stat) / np.log(n)
        
        # Cap Hurst exponent to reasonable range
        hurst = np.clip(hurst, 0, 1)
        
        hurst_values.append(hurst)
    
    return np.array(hurst_values)


def calculate_rs_statistic(
    series: pd.Series
) -> Optional[float]:
    """
    Calculate R/S statistic for a series.
    
    Args:
        series: Time series data
        
    Returns:
        R/S statistic or None if calculation fails
    """
    if len(series) < 2:
        return None
    
    # Calculate mean
    mean_val = series.mean()
    
    # Calculate deviations from mean
    deviations = series - mean_val
    
    # Calculate cumulative deviations
    cum_deviations = deviations.cumsum()
    
    # Calculate range
    range_val = cum_deviations.max() - cum_deviations.min()
    
    # Calculate standard deviation
    std_val = series.std()
    
    if std_val == 0:
        return None
    
    # R/S statistic
    rs_stat = range_val / std_val
    
    return rs_stat


def calculate_dfa_lite(
    prices: pd.Series,
    lookback: int = 20,
    min_periods: int = 10,
    **kwargs
) -> np.ndarray:
    """
    Calculate simplified Detrended Fluctuation Analysis (DFA-lite).
    
    Args:
        prices: Price series
        lookback: Lookback period
        min_periods: Minimum periods required
        
    Returns:
        DFA scaling exponent array
    """
    if len(prices) < min_periods:
        return np.full(len(prices), np.nan)
    
    dfa_values = []
    
    for i in range(len(prices)):
        if i < lookback - 1:
            dfa_values.append(np.nan)
            continue
        
        # Get lookback window
        window = prices.iloc[i-lookback+1:i+1]
        
        # Remove NaN values
        window_clean = window.dropna()
        
        if len(window_clean) < min_periods:
            dfa_values.append(np.nan)
            continue
        
        # Calculate DFA scaling exponent
        dfa_exp = calculate_dfa_scaling(window_clean)
        
        if dfa_exp is None:
            dfa_values.append(np.nan)
            continue
        
        # Map DFA exponent to Hurst-like measure
        # DFA > 0.5: trending
        # DFA < 0.5: mean-reverting
        dfa_values.append(dfa_exp)
    
    return np.array(dfa_values)


def calculate_dfa_scaling(
    series: pd.Series
) -> Optional[float]:
    """
    Calculate DFA scaling exponent for a series.
    
    Args:
        series: Time series data
        
    Returns:
        DFA scaling exponent or None if calculation fails
    """
    if len(series) < 4:
        return None
    
    # Calculate cumulative sum
    cumsum = series.cumsum()
    
    # Detrend by subtracting linear trend
    x = np.arange(len(cumsum))
    slope, intercept, _, _, _ = stats.linregress(x, cumsum)
    trend = slope * x + intercept
    detrended = cumsum - trend
    
    # Calculate fluctuation
    fluctuation = np.sqrt(np.mean(detrended ** 2))
    
    # Calculate scaling exponent
    # F(n) ~ n^alpha
    # alpha = log(F(n)) / log(n)
    n = len(series)
    if n <= 1 or fluctuation <= 0:
        return None
    
    alpha = np.log(fluctuation) / np.log(n)
    
    return alpha


def calculate_market_regime(
    ohlcv: pd.DataFrame,
    lookback: int = 20,
    **kwargs
) -> pd.DataFrame:
    """
    Calculate market regime based on Hurst proxy.
    
    Args:
        ohlcv: OHLCV data
        lookback: Lookback period
        
    Returns:
        Market regime DataFrame
    """
    if ohlcv.empty:
        return pd.DataFrame()
    
    # Get Hurst proxy signal
    hurst_signal = compute_signal(ohlcv, lookback)
    
    # Map to regime
    regime = pd.DataFrame(index=ohlcv.index, columns=ohlcv.columns, dtype=str)
    
    for symbol in hurst_signal.columns:
        if symbol in hurst_signal.columns:
            signal_vals = hurst_signal[symbol]
            
            # Map signal to regime
            regime_vals = np.where(
                signal_vals > 0.1, "trending",
                np.where(signal_vals < -0.1, "mean_reverting", "random_walk")
            )
            
            regime[symbol] = regime_vals
    
    return regime


def get_signal_metadata() -> Dict[str, Any]:
    """
    Get signal metadata for documentation and analysis.
    
    Returns:
        Signal metadata dictionary
    """
    return {
        "name": "Hurst Proxy",
        "description": "R/S analysis based market regime signal",
        "type": "regime",
        "lookback": 20,
        "parameters": {
            "lookback": "Lookback period for R/S analysis",
            "min_periods": "Minimum periods required for calculation",
        },
        "output": "Market regime score [-1, 1] (trending to mean-reverting)",
        "filters": [
            "Minimum data requirements",
            "R/S statistic validation",
            "Hurst exponent bounds"
        ],
        "strengths": [
            "Captures market regime",
            "Robust statistical foundation",
            "Adapts to market conditions"
        ],
        "weaknesses": [
            "Requires sufficient data",
            "May lag regime changes",
            "Sensitive to window size"
        ]
    }




