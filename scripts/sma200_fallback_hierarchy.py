#!/usr/bin/env python3
"""
SMA200 Fallback Hierarchy - Prevents NaN collapse in regime detection
Implements graceful degradation: SMA200 → EMA200 → SMA100 → SMA50 → SMA20
"""
import pandas as pd
import numpy as np
from typing import Tuple, Dict

def robust_sma(series: pd.Series, window: int, min_periods: int = None) -> Tuple[pd.Series, pd.Series]:
    """
    Compute robust SMA with confidence score.
    
    Args:
        series: Price series
        window: SMA window
        min_periods: Minimum periods required
    
    Returns:
        Tuple of (sma_values, confidence_scores)
    """
    if min_periods is None:
        min_periods = max(10, window // 4)
    
    sma_values = series.rolling(window=window, min_periods=min_periods).mean()
    
    # Confidence score based on data availability
    confidence = series.rolling(window=window, min_periods=min_periods).count() / window
    confidence = confidence.clip(0, 1)
    
    return sma_values, confidence

def robust_ema(series: pd.Series, span: int, min_periods: int = None) -> Tuple[pd.Series, pd.Series]:
    """
    Compute robust EMA with confidence score.
    
    Args:
        series: Price series
        span: EMA span
        min_periods: Minimum periods required
    
    Returns:
        Tuple of (ema_values, confidence_scores)
    """
    if min_periods is None:
        min_periods = max(10, span // 4)
    
    ema_values = series.ewm(span=span, min_periods=min_periods).mean()
    
    # Confidence score based on data availability
    confidence = series.rolling(window=span, min_periods=min_periods).count() / span
    confidence = confidence.clip(0, 1)
    
    return ema_values, confidence

def sma200_fallback_hierarchy(series: pd.Series) -> Dict[str, pd.Series]:
    """
    Implement SMA200 fallback hierarchy with confidence scores.
    
    Hierarchy: SMA200 → EMA200 → SMA100 → SMA50 → SMA20
    
    Args:
        series: Price series
    
    Returns:
        Dict with 'sma_values', 'confidence', 'method_used'
    """
    result = {
        'sma_values': pd.Series(index=series.index, dtype=float),
        'confidence': pd.Series(index=series.index, dtype=float),
        'method_used': pd.Series(index=series.index, dtype=str)
    }
    
    # Try each method in order of preference
    methods = [
        ('SMA200', lambda s: robust_sma(s, 200)),
        ('EMA200', lambda s: robust_ema(s, 200)),
        ('SMA100', lambda s: robust_sma(s, 100)),
        ('SMA50', lambda s: robust_sma(s, 50)),
        ('SMA20', lambda s: robust_sma(s, 20))
    ]
    
    for i in range(len(series)):
        # Try each method until we find one with sufficient data
        for method_name, method_func in methods:
            try:
                sma_vals, conf_vals = method_func(series.iloc[:i+1])
                
                if i < len(sma_vals) and not pd.isna(sma_vals.iloc[i]):
                    result['sma_values'].iloc[i] = sma_vals.iloc[i]
                    result['confidence'].iloc[i] = conf_vals.iloc[i]
                    result['method_used'].iloc[i] = method_name
                    break
            except:
                continue
        
        # If no method worked, use the last available value
        if pd.isna(result['sma_values'].iloc[i]):
            if i > 0:
                result['sma_values'].iloc[i] = result['sma_values'].iloc[i-1]
                result['confidence'].iloc[i] = result['confidence'].iloc[i-1] * 0.95  # Decay confidence
                result['method_used'].iloc[i] = result['method_used'].iloc[i-1]
            else:
                result['sma_values'].iloc[i] = series.iloc[i]  # Use current price as fallback
                result['confidence'].iloc[i] = 0.1  # Very low confidence
                result['method_used'].iloc[i] = 'FALLBACK'
    
    return result

def apply_sma200_fallback_to_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    """
    Apply SMA200 fallback hierarchy to entire dataframe.
    
    Args:
        df: DataFrame with price data
    
    Returns:
        DataFrame with added SMA columns and confidence scores
    """
    df_fixed = df.copy()
    
    # Apply fallback hierarchy for each symbol
    for symbol in df['symbol'].unique():
        symbol_mask = df['symbol'] == symbol
        symbol_data = df[symbol_mask].copy()
        
        if len(symbol_data) < 20:  # Skip symbols with insufficient data
            continue
        
        # Apply fallback hierarchy
        fallback_result = sma200_fallback_hierarchy(symbol_data['close'])
        
        # Update DataFrame
        df_fixed.loc[symbol_mask, 'sma_200_robust'] = fallback_result['sma_values'].values
        df_fixed.loc[symbol_mask, 'sma_200_confidence'] = fallback_result['confidence'].values
        df_fixed.loc[symbol_mask, 'sma_200_method'] = fallback_result['method_used'].values
        
        # Calculate price ratios with confidence weighting
        df_fixed.loc[symbol_mask, 'price_vs_sma200_robust'] = (
            symbol_data['close'] / fallback_result['sma_values']
        ).values
        
        # Confidence-weighted price ratio
        df_fixed.loc[symbol_mask, 'price_vs_sma200_weighted'] = (
            (symbol_data['close'] / fallback_result['sma_values']) * fallback_result['confidence']
        ).values
    
    return df_fixed

def create_robust_regime_components(df: pd.DataFrame) -> pd.DataFrame:
    """
    Create robust regime components using fallback hierarchy.
    
    Args:
        df: DataFrame with price and technical data
    
    Returns:
        DataFrame with robust regime components
    """
    df_robust = df.copy()
    
    # Apply SMA200 fallback hierarchy
    df_robust = apply_sma200_fallback_to_dataframe(df_robust)
    
    # Create trend component using robust SMA200
    df_robust['trend_component_robust'] = 0.0
    
    for symbol in df['symbol'].unique():
        symbol_mask = df['symbol'] == symbol
        symbol_data = df[symbol_mask].copy()
        
        if len(symbol_data) < 20:
            continue
        
        # Use robust SMA200 for trend component
        if 'price_vs_sma200_robust' in symbol_data.columns:
            trend_ratio = symbol_data['price_vs_sma200_robust']
            confidence = symbol_data['sma_200_confidence']
            
            # Weight by confidence
            df_robust.loc[symbol_mask, 'trend_component_robust'] = (
                trend_ratio * confidence
            ).values
        else:
            df_robust.loc[symbol_mask, 'trend_component_robust'] = 1.0  # Neutral
    
    # Create volatility regime component (robust)
    df_robust['vol_regime_component_robust'] = 0.0
    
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
            df_robust.loc[symbol_mask, 'vol_regime_component_robust'] = vol_score / vol_weight
        else:
            df_robust.loc[symbol_mask, 'vol_regime_component_robust'] = 0.0
    
    return df_robust

def validate_sma200_fallback(df: pd.DataFrame) -> Dict:
    """
    Validate that SMA200 fallback is working correctly.
    
    Args:
        df: DataFrame with SMA200 fallback applied
    
    Returns:
        Dict with validation results
    """
    validation_results = {}
    
    # Check for NaN values in robust SMA200
    if 'sma_200_robust' in df.columns:
        nan_count = df['sma_200_robust'].isna().sum()
        total_count = len(df)
        nan_ratio = nan_count / total_count if total_count > 0 else 0
        
        validation_results['nan_count'] = nan_count
        validation_results['nan_ratio'] = nan_ratio
        validation_results['fallback_working'] = nan_ratio < 0.1  # Less than 10% NaN
    
    # Check confidence scores
    if 'sma_200_confidence' in df.columns:
        confidence_stats = df['sma_200_confidence'].describe()
        validation_results['confidence_stats'] = confidence_stats
        validation_results['avg_confidence'] = confidence_stats['mean']
    
    # Check method distribution
    if 'sma_200_method' in df.columns:
        method_counts = df['sma_200_method'].value_counts()
        validation_results['method_distribution'] = method_counts
    
    return validation_results

if __name__ == "__main__":
    print("SMA200 Fallback Hierarchy Implementation")
    print("This prevents NaN collapse in regime detection by:")
    print("1. Implementing graceful degradation: SMA200 → EMA200 → SMA100 → SMA50 → SMA20")
    print("2. Adding confidence scores for regime components")
    print("3. Using confidence-weighted regime combination")
    print("4. Preventing missing data from zeroing the entire regime composite")
    print("5. Ensuring regime detection works even with insufficient lookback data")

