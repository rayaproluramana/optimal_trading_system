#!/usr/bin/env python3
"""
HAR-RV Volatility Forecast - Heterogeneous Autoregressive Realized Volatility
Drive ATR barriers and notional sizing with volatility forecasts.
"""

import numpy as np
import pandas as pd
from typing import Dict, Any, Optional, Tuple
import warnings
warnings.filterwarnings('ignore')

def realized_var(high: pd.Series, low: pd.Series, close: pd.Series) -> pd.Series:
    """
    Calculate realized variance from OHLC data
    
    Args:
        high: High prices
        low: Low prices  
        close: Close prices
        
    Returns:
        Realized variance series
    """
    # Log returns
    r = np.log(close).diff().fillna(0.0)
    
    # Simple realized variance (can be enhanced with intraday data)
    rv = (r**2).rolling(1).sum()
    
    return rv

def har_rv(rv: pd.Series, 
           wD: int = 1, 
           wW: int = 5, 
           wM: int = 22, 
           a0: float = 0.0, 
           aD: float = 0.4, 
           aW: float = 0.4, 
           aM: float = 0.2) -> pd.Series:
    """
    Heterogeneous Autoregressive Realized Volatility model
    
    Args:
        rv: Realized variance series
        wD: Daily window
        wW: Weekly window  
        wM: Monthly window
        a0: Intercept
        aD: Daily coefficient
        aW: Weekly coefficient
        aM: Monthly coefficient
        
    Returns:
        HAR-RV forecast series
    """
    
    # Calculate components
    rvD = rv.rolling(wD).mean()
    rvW = rv.rolling(wW).mean()
    rvM = rv.rolling(wM).mean()
    
    # HAR-RV forecast
    rv_hat = a0 + aD*rvD + aW*rvW + aM*rvM
    
    # Clip to avoid negative values
    rv_hat = rv_hat.clip(lower=1e-10)
    
    return rv_hat

def volatility_scaling(rv_forecast: pd.Series, 
                      base_vol: float = 0.15,
                      vol_target: float = 0.20) -> pd.Series:
    """
    Calculate volatility scaling factors for position sizing
    
    Args:
        rv_forecast: HAR-RV forecast series
        base_vol: Base volatility level
        vol_target: Target volatility level
        
    Returns:
        Scaling factors for position sizing
    """
    
    # Convert RV to volatility (annualized)
    vol_forecast = np.sqrt(rv_forecast * 252)
    
    # Calculate scaling factor
    scale_factor = vol_target / vol_forecast
    
    # Clip scaling factor to reasonable bounds
    scale_factor = scale_factor.clip(lower=0.1, upper=3.0)
    
    return scale_factor

def atr_barriers(close: pd.Series, 
                rv_forecast: pd.Series,
                up_multiplier: float = 2.0,
                down_multiplier: float = 1.5) -> Tuple[pd.Series, pd.Series]:
    """
    Calculate ATR-adaptive barriers using HAR-RV forecast
    
    Args:
        close: Close prices
        rv_forecast: HAR-RV forecast series
        up_multiplier: Upper barrier multiplier
        down_multiplier: Lower barrier multiplier
        
    Returns:
        Tuple of (upper_barriers, lower_barriers)
    """
    
    # Convert RV forecast to ATR-like measure
    atr_forecast = np.sqrt(rv_forecast)
    
    # Calculate barriers
    upper_barriers = close + up_multiplier * atr_forecast
    lower_barriers = close - down_multiplier * atr_forecast
    
    return upper_barriers, lower_barriers

def har_rv_analysis(price_data: pd.DataFrame,
                   high_col: str = "high",
                   low_col: str = "low", 
                   close_col: str = "close",
                   wD: int = 1,
                   wW: int = 5,
                   wM: int = 22) -> Dict[str, Any]:
    """
    Comprehensive HAR-RV analysis
    
    Args:
        price_data: DataFrame with OHLC data
        high_col: High price column name
        low_col: Low price column name
        close_col: Close price column name
        wD: Daily window
        wW: Weekly window
        wM: Monthly window
        
    Returns:
        HAR-RV analysis results
    """
    
    if len(price_data) == 0:
        return {"error": "Empty price data"}
    
    # Calculate realized variance
    rv = realized_var(price_data[high_col], price_data[low_col], price_data[close_col])
    
    # HAR-RV forecast
    rv_forecast = har_rv(rv, wD, wW, wM)
    
    # Volatility scaling
    vol_scaling = volatility_scaling(rv_forecast)
    
    # ATR barriers
    upper_barriers, lower_barriers = atr_barriers(price_data[close_col], rv_forecast)
    
    # Current metrics
    current_rv = rv.iloc[-1] if len(rv) > 0 else np.nan
    current_forecast = rv_forecast.iloc[-1] if len(rv_forecast) > 0 else np.nan
    current_scaling = vol_scaling.iloc[-1] if len(vol_scaling) > 0 else np.nan
    
    # Volatility statistics
    vol_forecast_annualized = np.sqrt(rv_forecast * 252)
    
    return {
        "realized_variance": rv,
        "rv_forecast": rv_forecast,
        "vol_scaling": vol_scaling,
        "upper_barriers": upper_barriers,
        "lower_barriers": lower_barriers,
        "current_rv": float(current_rv) if not np.isnan(current_rv) else None,
        "current_forecast": float(current_forecast) if not np.isnan(current_forecast) else None,
        "current_scaling": float(current_scaling) if not np.isnan(current_scaling) else None,
        "vol_forecast_annualized": vol_forecast_annualized,
        "mean_vol_forecast": float(vol_forecast_annualized.mean()),
        "vol_forecast_std": float(vol_forecast_annualized.std()),
        "parameters": {"wD": wD, "wW": wW, "wM": wM}
    }

def execution_timing_analysis(rv_forecast: pd.Series,
                            vol_threshold: float = 0.25) -> Dict[str, Any]:
    """
    Analyze execution timing based on volatility forecasts
    
    Args:
        rv_forecast: HAR-RV forecast series
        vol_threshold: High volatility threshold
        
    Returns:
        Execution timing analysis
    """
    
    # Convert to annualized volatility
    vol_forecast = np.sqrt(rv_forecast * 252)
    
    # Identify high volatility periods
    high_vol_periods = vol_forecast > vol_threshold
    
    # Calculate statistics
    high_vol_fraction = high_vol_periods.mean()
    avg_vol_normal = vol_forecast[~high_vol_periods].mean()
    avg_vol_high = vol_forecast[high_vol_periods].mean()
    
    # Recommendations
    reduce_size_days = high_vol_periods.sum()
    total_days = len(vol_forecast)
    
    return {
        "high_vol_fraction": float(high_vol_fraction),
        "avg_vol_normal": float(avg_vol_normal),
        "avg_vol_high": float(avg_vol_high),
        "reduce_size_days": int(reduce_size_days),
        "total_days": int(total_days),
        "size_reduction_recommended": bool(high_vol_fraction > 0.2),
        "vol_threshold": vol_threshold
    }

def generate_har_rv_report(analysis: Dict[str, Any]) -> str:
    """
    Generate human-readable HAR-RV report
    
    Args:
        analysis: Results from har_rv_analysis
        
    Returns:
        Formatted report string
    """
    
    if "error" in analysis:
        return f"Error: {analysis['error']}"
    
    report = f"""
# HAR-RV Volatility Forecast Report

## Current Forecast
- Current RV Forecast: {analysis['current_forecast']:.6f}
- Current Vol Scaling: {analysis['current_scaling']:.3f}
- Mean Vol Forecast: {analysis['mean_vol_forecast']:.1%}

## Volatility Statistics
- Vol Forecast Std: {analysis['vol_forecast_std']:.1%}
- Vol Forecast Range: {analysis['vol_forecast_annualized'].min():.1%} - {analysis['vol_forecast_annualized'].max():.1%}

## Model Parameters
- Daily Window (wD): {analysis['parameters']['wD']}
- Weekly Window (wW): {analysis['parameters']['wW']}
- Monthly Window (wM): {analysis['parameters']['wM']}

## Applications
- ATR Barriers: Upper and lower barriers calculated
- Position Sizing: Vol scaling factors available
- Execution Timing: High vol periods identified
"""
    
    return report

def demo_har_rv():
    """Demonstrate HAR-RV functionality"""
    print("=== HAR-RV Volatility Forecast Demo ===")
    
    # Generate sample OHLC data
    np.random.seed(42)
    n_days = 252
    
    # Generate price data with volatility clustering
    returns = np.random.normal(0, 0.02, n_days)
    
    # Add volatility clustering
    for i in range(1, n_days):
        if abs(returns[i-1]) > 0.03:  # High vol day
            returns[i] = np.random.normal(0, 0.03, 1)[0]  # Continue high vol
        else:
            returns[i] = np.random.normal(0, 0.015, 1)[0]  # Normal vol
    
    # Generate OHLC from returns
    prices = 100 * np.cumprod(1 + returns)
    
    price_data = pd.DataFrame({
        'date': pd.date_range('2023-01-01', periods=n_days),
        'open': prices,
        'high': prices * (1 + np.abs(returns) * 0.5),
        'low': prices * (1 - np.abs(returns) * 0.5),
        'close': prices
    })
    
    print(f"Generated {len(price_data)} days of OHLC data")
    print(f"Price range: {price_data['close'].min():.2f} - {price_data['close'].max():.2f}")
    
    # Run HAR-RV analysis
    analysis = har_rv_analysis(price_data)
    
    if "error" in analysis:
        print(f"Error: {analysis['error']}")
        return
    
    print(f"\nHAR-RV Analysis Results:")
    print(f"  Current RV Forecast: {analysis['current_forecast']:.6f}")
    print(f"  Current Vol Scaling: {analysis['current_scaling']:.3f}")
    print(f"  Mean Vol Forecast: {analysis['mean_vol_forecast']:.1%}")
    print(f"  Vol Forecast Std: {analysis['vol_forecast_std']:.1%}")
    
    # Execution timing analysis
    timing = execution_timing_analysis(analysis['rv_forecast'])
    print(f"\nExecution Timing:")
    print(f"  High Vol Fraction: {timing['high_vol_fraction']:.1%}")
    print(f"  Reduce Size Days: {timing['reduce_size_days']}/{timing['total_days']}")
    print(f"  Size Reduction Recommended: {timing['size_reduction_recommended']}")
    
    # Generate report
    report = generate_har_rv_report(analysis)
    print(f"\nReport Generated:")
    print(report)
    
    print("HAR-RV volatility forecasting ready! ✓")

if __name__ == "__main__":
    demo_har_rv()




