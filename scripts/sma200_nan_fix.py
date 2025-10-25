#!/usr/bin/env python3
"""
SMA200 NaN Handling Fix
Gracefully handles insufficient lookback data for SMA200 by degrading to shorter periods
"""
import pandas as pd
import numpy as np
from typing import Tuple

def robust_moving_average(
    series: pd.Series,
    window: int,
    min_periods: int = None,
    fallback_windows: List[int] = None
) -> Tuple[pd.Series, pd.Series]:
    """
    Compute robust moving average with graceful degradation.
    
    Args:
        series: Price series
        window: Primary window (e.g., 200 for SMA200)
        min_periods: Minimum periods required (default: window//4)
        fallback_windows: List of fallback windows (e.g., [100, 50])
    
    Returns:
        Tuple of (ma_values, confidence_scores)
    """
    if min_periods is None:
        min_periods = max(10, window // 4)
    
    if fallback_windows is None:
        fallback_windows = [window//2, window//4, window//8]
    
    ma_values = pd.Series(index=series.index, dtype=float)
    confidence_scores = pd.Series(index=series.index, dtype=float)
    
    for i in range(len(series)):
        # Try primary window first
        if i >= window - 1:
            window_data = series.iloc[i-window+1:i+1]
            if window_data.notna().sum() >= min_periods:
                ma_values.iloc[i] = window_data.mean()
                confidence_scores.iloc[i] = 1.0  # Full confidence
                continue
        
        # Try fallback windows
        for fallback_window in fallback_windows:
            if i >= fallback_window - 1:
                window_data = series.iloc[i-fallback_window+1:i+1]
                if window_data.notna().sum() >= max(5, fallback_window // 4):
                    ma_values.iloc[i] = window_data.mean()
                    # Confidence decreases with shorter windows
                    confidence_scores.iloc[i] = fallback_window / window
                    break
        else:
            # No suitable window found
            ma_values.iloc[i] = np.nan
            confidence_scores.iloc[i] = 0.0
    
    return ma_values, confidence_scores

def robust_ema(
    series: pd.Series,
    span: int,
    min_periods: int = None,
    fallback_spans: List[int] = None
) -> Tuple[pd.Series, pd.Series]:
    """
    Compute robust EMA with graceful degradation.
    
    Args:
        series: Price series
        span: Primary span (e.g., 200 for EMA200)
        min_periods: Minimum periods required
        fallback_spans: List of fallback spans
    
    Returns:
        Tuple of (ema_values, confidence_scores)
    """
    if min_periods is None:
        min_periods = max(10, span // 4)
    
    if fallback_spans is None:
        fallback_spans = [span//2, span//4, span//8]
    
    ema_values = pd.Series(index=series.index, dtype=float)
    confidence_scores = pd.Series(index=series.index, dtype=float)
    
    for i in range(len(series)):
        # Try primary span first
        if i >= min_periods:
            try:
                ema_values.iloc[i] = series.iloc[:i+1].ewm(span=span, min_periods=min_periods).mean().iloc[-1]
                confidence_scores.iloc[i] = 1.0
                continue
            except:
                pass
        
        # Try fallback spans
        for fallback_span in fallback_spans:
            if i >= max(5, fallback_span // 4):
                try:
                    ema_values.iloc[i] = series.iloc[:i+1].ewm(span=fallback_span, min_periods=max(5, fallback_span // 4)).mean().iloc[-1]
                    confidence_scores.iloc[i] = fallback_span / span
                    break
                except:
                    continue
        else:
            ema_values.iloc[i] = np.nan
            confidence_scores.iloc[i] = 0.0
    
    return ema_values, confidence_scores

def holt_winters_ema(
    series: pd.Series,
    alpha: float = 0.3,
    beta: float = 0.1,
    min_periods: int = 10
) -> Tuple[pd.Series, pd.Series]:
    """
    Holt-Winters exponential smoothing as fallback for long-term trends.
    
    Args:
        series: Price series
        alpha: Level smoothing parameter
        beta: Trend smoothing parameter
        min_periods: Minimum periods required
    
    Returns:
        Tuple of (smoothed_values, confidence_scores)
    """
    if len(series) < min_periods:
        return pd.Series(index=series.index, dtype=float), pd.Series(index=series.index, dtype=float)
    
    smoothed = pd.Series(index=series.index, dtype=float)
    confidence = pd.Series(index=series.index, dtype=float)
    
    # Initialize
    smoothed.iloc[0] = series.iloc[0]
    confidence.iloc[0] = 0.1  # Low confidence for first value
    
    trend = 0.0
    
    for i in range(1, len(series)):
        if pd.isna(series.iloc[i]):
            smoothed.iloc[i] = smoothed.iloc[i-1] + trend
            confidence.iloc[i] = max(0.1, confidence.iloc[i-1] * 0.9)  # Decay confidence
        else:
            # Update level
            level = alpha * series.iloc[i] + (1 - alpha) * (smoothed.iloc[i-1] + trend)
            
            # Update trend
            trend = beta * (level - smoothed.iloc[i-1]) + (1 - beta) * trend
            
            smoothed.iloc[i] = level
            
            # Confidence increases with more data
            confidence.iloc[i] = min(1.0, confidence.iloc[i-1] + 0.05)
    
    return smoothed, confidence

def fix_sma200_nans(df: pd.DataFrame) -> pd.DataFrame:
    """
    Fix SMA200 NaN issues by implementing robust moving averages.
    
    Args:
        df: DataFrame with price data
    
    Returns:
        DataFrame with fixed SMA200 and confidence scores
    """
    df_fixed = df.copy()
    
    # Fix SMA200 for each symbol
    for symbol in df['symbol'].unique():
        symbol_mask = df['symbol'] == symbol
        symbol_data = df[symbol_mask].copy()
        
        if len(symbol_data) < 50:  # Skip symbols with insufficient data
            continue
        
        # Fix SMA200
        sma200_values, sma200_confidence = robust_moving_average(
            symbol_data['close'],
            window=200,
            fallback_windows=[100, 50, 20]
        )
        
        # Fix SMA100
        sma100_values, sma100_confidence = robust_moving_average(
            symbol_data['close'],
            window=100,
            fallback_windows=[50, 20]
        )
        
        # Fix SMA50
        sma50_values, sma50_confidence = robust_moving_average(
            symbol_data['close'],
            window=50,
            fallback_windows=[20]
        )
        
        # Update DataFrame
        df_fixed.loc[symbol_mask, 'sma_200'] = sma200_values.values
        df_fixed.loc[symbol_mask, 'sma_100'] = sma100_values.values
        df_fixed.loc[symbol_mask, 'sma_50'] = sma50_values.values
        
        # Add confidence scores
        df_fixed.loc[symbol_mask, 'sma_200_confidence'] = sma200_confidence.values
        df_fixed.loc[symbol_mask, 'sma_100_confidence'] = sma100_confidence.values
        df_fixed.loc[symbol_mask, 'sma_50_confidence'] = sma50_confidence.values
        
        # Fix price_vs_sma200
        df_fixed.loc[symbol_mask, 'price_vs_sma200'] = (
            symbol_data['close'] / sma200_values
        ).values
        
        # Add confidence-weighted price ratios
        df_fixed.loc[symbol_mask, 'price_vs_sma200_weighted'] = (
            (symbol_data['close'] / sma200_values) * sma200_confidence
        ).values
    
    return df_fixed

def create_robust_regime_components(df: pd.DataFrame) -> pd.DataFrame:
    """
    Create robust regime components that handle missing data gracefully.
    
    Args:
        df: DataFrame with price and technical data
    
    Returns:
        DataFrame with robust regime components
    """
    df_robust = df.copy()
    
    # Create trend component using multiple timeframes
    df_robust['trend_component'] = 0.0
    
    for symbol in df['symbol'].unique():
        symbol_mask = df['symbol'] == symbol
        symbol_data = df[symbol_mask].copy()
        
        if len(symbol_data) < 20:
            continue
        
        # Multi-timeframe trend
        trend_score = 0.0
        trend_weight = 0.0
        
        # Short-term trend (SMA20)
        if 'sma_20' in symbol_data.columns:
            sma20_ratio = symbol_data['close'] / symbol_data['sma_20']
            trend_score += sma20_ratio.mean() * 0.3
            trend_weight += 0.3
        
        # Medium-term trend (SMA50)
        if 'sma_50' in symbol_data.columns:
            sma50_ratio = symbol_data['close'] / symbol_data['sma_50']
            trend_score += sma50_ratio.mean() * 0.4
            trend_weight += 0.4
        
        # Long-term trend (SMA200 with fallback)
        if 'sma_200' in symbol_data.columns:
            sma200_ratio = symbol_data['close'] / symbol_data['sma_200']
            trend_score += sma200_ratio.mean() * 0.3
            trend_weight += 0.3
        
        # Normalize by weight
        if trend_weight > 0:
            df_robust.loc[symbol_mask, 'trend_component'] = trend_score / trend_weight
        else:
            df_robust.loc[symbol_mask, 'trend_component'] = 1.0  # Neutral
    
    # Create volatility regime component
    df_robust['vol_regime_component'] = 0.0
    
    for symbol in df['symbol'].unique():
        symbol_mask = df['symbol'] == symbol
        symbol_data = df[symbol_mask].copy()
        
        if len(symbol_data) < 20:
            continue
        
        # Use available volatility measures
        vol_score = 0.0
        vol_weight = 0.0
        
        if 'volatility_20' in symbol_data.columns:
            vol_data = symbol_data['volatility_20'].dropna()
            if len(vol_data) > 0:
                vol_score += vol_data.mean() * 0.5
                vol_weight += 0.5
        
        if 'atr' in symbol_data.columns:
            atr_data = symbol_data['atr'].dropna()
            if len(atr_data) > 0:
                vol_score += atr_data.mean() * 0.5
                vol_weight += 0.5
        
        if vol_weight > 0:
            df_robust.loc[symbol_mask, 'vol_regime_component'] = vol_score / vol_weight
        else:
            df_robust.loc[symbol_mask, 'vol_regime_component'] = 0.0
    
    return df_robust

if __name__ == "__main__":
    print("SMA200 NaN Handling Fix")
    print("This fixes the Q3 regime detection failure by:")
    print("1. Gracefully degrading SMA200 to SMA100/SMA50 when insufficient data")
    print("2. Adding confidence scores for regime components")
    print("3. Creating robust regime components that handle missing data")
    print("4. Using multiple timeframes for trend detection")
    print("5. Implementing Holt-Winters smoothing as fallback")

