"""
RSRS Signal (Resistance Support Relative Strength)

Rolling OLS regression: High ~ a + b*Low
Z-score of slope b indicates trend strength.
"""

from __future__ import annotations
import pandas as pd
import numpy as np
from typing import Optional, Dict, Any
from scipy import stats


def compute_signal(
    ohlcv: pd.DataFrame,
    lookback: int = 20,
    min_correlation: float = 0.5,
    **kwargs
) -> pd.DataFrame:
    """
    Compute RSRS signal using rolling OLS regression.
    
    Args:
        ohlcv: OHLCV data with columns ['open', 'high', 'low', 'close', 'volume']
        lookback: Lookback period for OLS regression
        min_correlation: Minimum correlation threshold for valid signal
        
    Returns:
        Signal scores DataFrame [date x symbol]
    """
    if ohlcv.empty:
        return pd.DataFrame()
    
    # Ensure required columns exist
    required_cols = ['high', 'low']
    if not all(col in ohlcv.columns for col in required_cols):
        raise ValueError(f"OHLCV data must contain columns: {required_cols}")
    
    signals = pd.DataFrame(index=ohlcv.index, columns=ohlcv.columns, dtype=float)
    
    for symbol in ohlcv.columns:
        if symbol not in ['open', 'high', 'low', 'close', 'volume']:
            continue
        
        symbol_data = ohlcv[symbol]
        high_prices = symbol_data['high']
        low_prices = symbol_data['low']
        
        # Calculate rolling OLS regression
        slopes = []
        correlations = []
        
        for i in range(len(high_prices)):
            if i < lookback - 1:
                slopes.append(np.nan)
                correlations.append(np.nan)
                continue
            
            # Get lookback window
            high_window = high_prices.iloc[i-lookback+1:i+1]
            low_window = low_prices.iloc[i-lookback+1:i+1]
            
            # Remove NaN values
            valid_mask = ~(np.isnan(high_window) | np.isnan(low_window))
            if valid_mask.sum() < 3:  # Need at least 3 points
                slopes.append(np.nan)
                correlations.append(np.nan)
                continue
            
            high_clean = high_window[valid_mask]
            low_clean = low_window[valid_mask]
            
            # Calculate correlation
            if len(high_clean) > 1:
                corr, _ = stats.pearsonr(high_clean, low_clean)
                correlations.append(corr)
            else:
                correlations.append(np.nan)
            
            # Calculate OLS slope
            if len(high_clean) > 1:
                slope, _, _, _, _ = stats.linregress(low_clean, high_clean)
                slopes.append(slope)
            else:
                slopes.append(np.nan)
        
        # Convert to pandas Series
        slope_series = pd.Series(slopes, index=high_prices.index)
        corr_series = pd.Series(correlations, index=high_prices.index)
        
        # Calculate z-score of slopes
        slope_mean = slope_series.rolling(window=60, min_periods=20).mean()
        slope_std = slope_series.rolling(window=60, min_periods=20).std()
        
        # Z-score calculation
        slope_zscore = (slope_series - slope_mean) / (slope_std + 1e-8)
        
        # Apply correlation filter
        valid_signal = (np.abs(corr_series) >= min_correlation) & (slope_std > 0)
        
        # Final signal
        signal_values = np.where(valid_signal, slope_zscore, 0)
        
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


def calculate_rsrs_components(
    ohlcv: pd.DataFrame,
    lookback: int = 20,
    **kwargs
) -> Dict[str, pd.DataFrame]:
    """
    Calculate RSRS components for analysis.
    
    Args:
        ohlcv: OHLCV data
        lookback: Lookback period for OLS regression
        
    Returns:
        Dictionary with RSRS components
    """
    if ohlcv.empty:
        return {}
    
    components = {}
    
    for symbol in ohlcv.columns:
        if symbol not in ['open', 'high', 'low', 'close', 'volume']:
            continue
        
        symbol_data = ohlcv[symbol]
        high_prices = symbol_data['high']
        low_prices = symbol_data['low']
        
        # Calculate rolling statistics
        slopes = []
        intercepts = []
        correlations = []
        r_squared = []
        
        for i in range(len(high_prices)):
            if i < lookback - 1:
                slopes.append(np.nan)
                intercepts.append(np.nan)
                correlations.append(np.nan)
                r_squared.append(np.nan)
                continue
            
            # Get lookback window
            high_window = high_prices.iloc[i-lookback+1:i+1]
            low_window = low_prices.iloc[i-lookback+1:i+1]
            
            # Remove NaN values
            valid_mask = ~(np.isnan(high_window) | np.isnan(low_window))
            if valid_mask.sum() < 3:
                slopes.append(np.nan)
                intercepts.append(np.nan)
                correlations.append(np.nan)
                r_squared.append(np.nan)
                continue
            
            high_clean = high_window[valid_mask]
            low_clean = low_window[valid_mask]
            
            # Calculate OLS regression
            if len(high_clean) > 1:
                slope, intercept, r_value, _, _ = stats.linregress(low_clean, high_clean)
                corr, _ = stats.pearsonr(high_clean, low_clean)
                
                slopes.append(slope)
                intercepts.append(intercept)
                correlations.append(corr)
                r_squared.append(r_value ** 2)
            else:
                slopes.append(np.nan)
                intercepts.append(np.nan)
                correlations.append(np.nan)
                r_squared.append(np.nan)
        
        # Store components
        components[f"{symbol}_slope"] = pd.Series(slopes, index=high_prices.index)
        components[f"{symbol}_intercept"] = pd.Series(intercepts, index=high_prices.index)
        components[f"{symbol}_correlation"] = pd.Series(correlations, index=high_prices.index)
        components[f"{symbol}_r_squared"] = pd.Series(r_squared, index=high_prices.index)
    
    return components


def calculate_trend_strength(
    ohlcv: pd.DataFrame,
    lookback: int = 20,
    **kwargs
) -> pd.DataFrame:
    """
    Calculate trend strength based on RSRS slope stability.
    
    Args:
        ohlcv: OHLCV data
        lookback: Lookback period for OLS regression
        
    Returns:
        Trend strength DataFrame
    """
    if ohlcv.empty:
        return pd.DataFrame()
    
    # Get RSRS components
    components = calculate_rsrs_components(ohlcv, lookback)
    
    # Calculate trend strength based on slope stability
    trend_strength = pd.DataFrame(index=ohlcv.index, columns=ohlcv.columns, dtype=float)
    
    for symbol in ohlcv.columns:
        if symbol not in ['open', 'high', 'low', 'close', 'volume']:
            continue
        
        slope_key = f"{symbol}_slope"
        if slope_key in components:
            slope_series = components[slope_key]
            
            # Calculate slope stability (inverse of volatility)
            slope_volatility = slope_series.rolling(window=20, min_periods=5).std()
            slope_mean = slope_series.rolling(window=20, min_periods=5).mean()
            
            # Trend strength = mean / (volatility + epsilon)
            trend_strength[symbol] = slope_mean / (slope_volatility + 1e-8)
    
    # Remove non-symbol columns
    symbol_cols = [col for col in trend_strength.columns if col not in ['open', 'high', 'low', 'close', 'volume']]
    if symbol_cols:
        trend_strength = trend_strength[symbol_cols]
    else:
        trend_strength = pd.DataFrame(index=ohlcv.index)
    
    return trend_strength


def get_signal_metadata() -> Dict[str, Any]:
    """
    Get signal metadata for documentation and analysis.
    
    Returns:
        Signal metadata dictionary
    """
    return {
        "name": "RSRS (Resistance Support Relative Strength)",
        "description": "Rolling OLS regression of High vs Low prices",
        "type": "trend",
        "lookback": 20,
        "parameters": {
            "lookback": "Lookback period for OLS regression",
            "min_correlation": "Minimum correlation threshold for valid signal",
        },
        "output": "Z-score of regression slope [-3, 3]",
        "filters": [
            "Correlation threshold",
            "Minimum data points",
            "Rolling window validation"
        ],
        "strengths": [
            "Captures trend strength",
            "Robust to outliers",
            "Statistical foundation"
        ],
        "weaknesses": [
            "Requires sufficient data",
            "Sensitive to regime changes",
            "May lag trend changes"
        ]
    }




