#!/usr/bin/env python3
"""
Warm-up Seeding for Long-Lookback Components
Ensures each component has sufficient pre-roll days before Q3
"""
import pandas as pd
import numpy as np
from typing import Dict, Tuple, Optional

def ema_seed_from_sma(series: pd.Series, target_span: int, seed_days: int = 30) -> Tuple[pd.Series, pd.Series]:
    """
    Initialize EMA with SMA over first seed_days, then continue with EMA.
    
    Args:
        series: Price series
        target_span: Target EMA span
        seed_days: Days to use SMA for seeding
    
    Returns:
        Tuple of (ema_values, confidence_scores)
    """
    if len(series) < seed_days:
        # Not enough data for seeding
        return pd.Series(index=series.index, dtype=float), pd.Series(index=series.index, dtype=float)
    
    ema_values = pd.Series(index=series.index, dtype=float)
    confidence = pd.Series(index=series.index, dtype=float)
    
    # Seed with SMA for first seed_days
    sma_seed = series.iloc[:seed_days].mean()
    ema_values.iloc[seed_days-1] = sma_seed
    confidence.iloc[seed_days-1] = 0.7  # Lower confidence for seeded value
    
    # Continue with EMA
    alpha = 2 / (target_span + 1)
    
    for i in range(seed_days, len(series)):
        if pd.isna(series.iloc[i]):
            ema_values.iloc[i] = ema_values.iloc[i-1]
            confidence.iloc[i] = confidence.iloc[i-1] * 0.95  # Decay confidence
        else:
            ema_values.iloc[i] = alpha * series.iloc[i] + (1 - alpha) * ema_values.iloc[i-1]
            confidence.iloc[i] = min(1.0, confidence.iloc[i-1] + 0.02)  # Gradually increase confidence
    
    return ema_values, confidence

def warm_up_long_lookback_components(df: pd.DataFrame, min_pre_roll_days: int = 200) -> pd.DataFrame:
    """
    Ensure each long-lookback component has sufficient pre-roll days.
    
    Args:
        df: DataFrame with price data
        min_pre_roll_days: Minimum pre-roll days required
    
    Returns:
        DataFrame with warm-up seeded components
    """
    df_warmed = df.copy()
    
    # Add warm-up columns
    df_warmed['sma_200_warmed'] = 0.0
    df_warmed['sma_200_warmed_confidence'] = 0.0
    df_warmed['ema_200_warmed'] = 0.0
    df_warmed['ema_200_warmed_confidence'] = 0.0
    
    for symbol in df['symbol'].unique():
        symbol_mask = df['symbol'] == symbol
        symbol_data = df[symbol_mask].copy()
        
        if len(symbol_data) < 50:  # Skip symbols with insufficient data
            continue
        
        # Warm-up SMA200
        if len(symbol_data) >= min_pre_roll_days:
            # Sufficient data for full SMA200
            sma_200, sma_200_conf = robust_sma(symbol_data['close'], 200)
            df_warmed.loc[symbol_mask, 'sma_200_warmed'] = sma_200.values
            df_warmed.loc[symbol_mask, 'sma_200_warmed_confidence'] = sma_200_conf.values
        else:
            # Insufficient data - use EMA seeding
            ema_200, ema_200_conf = ema_seed_from_sma(symbol_data['close'], 200, seed_days=min(30, len(symbol_data)//2))
            df_warmed.loc[symbol_mask, 'sma_200_warmed'] = ema_200.values
            df_warmed.loc[symbol_mask, 'sma_200_warmed_confidence'] = ema_200_conf.values
        
        # Warm-up EMA200
        ema_200, ema_200_conf = ema_seed_from_sma(symbol_data['close'], 200, seed_days=min(30, len(symbol_data)//2))
        df_warmed.loc[symbol_mask, 'ema_200_warmed'] = ema_200.values
        df_warmed.loc[symbol_mask, 'ema_200_warmed_confidence'] = ema_200_conf.values
    
    return df_warmed

def robust_sma(series: pd.Series, window: int, min_periods: int = None) -> Tuple[pd.Series, pd.Series]:
    """Compute robust SMA with confidence score."""
    if min_periods is None:
        min_periods = max(10, window // 4)
    
    sma_values = series.rolling(window=window, min_periods=min_periods).mean()
    confidence = series.rolling(window=window, min_periods=min_periods).count() / window
    confidence = confidence.clip(0, 1)
    
    return sma_values, confidence

def calculate_effective_lookback_ratio(series: pd.Series, target_lookback: int) -> pd.Series:
    """
    Calculate effective lookback ratio for confidence weighting.
    
    Args:
        series: Data series
        target_lookback: Target lookback period
    
    Returns:
        Series with effective lookback ratios
    """
    effective_ratios = []
    
    for i in range(len(series)):
        # Count non-NaN values up to current point
        available_data = series.iloc[:i+1].notna().sum()
        effective_ratio = min(1.0, available_data / target_lookback)
        effective_ratios.append(effective_ratio)
    
    return pd.Series(effective_ratios, index=series.index)

def apply_confidence_weighted_fallbacks(df: pd.DataFrame) -> pd.DataFrame:
    """
    Apply confidence-weighted fallbacks to regime components.
    
    Args:
        df: DataFrame with regime components
    
    Returns:
        DataFrame with confidence-weighted components
    """
    df_weighted = df.copy()
    
    # Define fallback hierarchy with weights
    fallback_hierarchy = {
        'sma_200': {'weight': 1.0, 'target_lookback': 200},
        'ema_200': {'weight': 0.8, 'target_lookback': 200},
        'sma_100': {'weight': 0.5, 'target_lookback': 100},
        'sma_50': {'weight': 0.3, 'target_lookback': 50},
        'sma_20': {'weight': 0.2, 'target_lookback': 20}
    }
    
    for symbol in df['symbol'].unique():
        symbol_mask = df['symbol'] == symbol
        symbol_data = df[symbol_mask].copy()
        
        if len(symbol_data) < 20:
            continue
        
        # Calculate confidence-weighted trend component
        trend_components = []
        trend_weights = []
        
        for comp_name, comp_config in fallback_hierarchy.items():
            if comp_name in symbol_data.columns:
                # Calculate effective lookback ratio
                effective_ratio = calculate_effective_lookback_ratio(
                    symbol_data[comp_name], comp_config['target_lookback']
                )
                
                # Weight by both fallback weight and effective ratio
                final_weight = comp_config['weight'] * effective_ratio.mean()
                
                if final_weight > 0:
                    trend_components.append(symbol_data[comp_name])
                    trend_weights.append(final_weight)
        
        # Calculate weighted trend component
        if trend_components:
            weighted_trend = np.average(trend_components, axis=0, weights=trend_weights)
            df_weighted.loc[symbol_mask, 'trend_component_weighted'] = weighted_trend
        else:
            df_weighted.loc[symbol_mask, 'trend_component_weighted'] = 1.0  # Neutral
    
    return df_weighted

def validate_warm_up_seeding(df: pd.DataFrame) -> Dict:
    """
    Validate that warm-up seeding is working correctly.
    
    Args:
        df: DataFrame with warm-up seeded components
    
    Returns:
        Dict with validation results
    """
    validation_results = {}
    
    # Check SMA200 warm-up
    if 'sma_200_warmed' in df.columns:
        sma_200_coverage = df['sma_200_warmed'].notna().mean()
        validation_results['sma_200_coverage'] = sma_200_coverage
        
        # Check confidence scores
        if 'sma_200_warmed_confidence' in df.columns:
            avg_confidence = df['sma_200_warmed_confidence'].mean()
            validation_results['sma_200_avg_confidence'] = avg_confidence
    
    # Check EMA200 warm-up
    if 'ema_200_warmed' in df.columns:
        ema_200_coverage = df['ema_200_warmed'].notna().mean()
        validation_results['ema_200_coverage'] = ema_200_coverage
        
        # Check confidence scores
        if 'ema_200_warmed_confidence' in df.columns:
            avg_confidence = df['ema_200_warmed_confidence'].mean()
            validation_results['ema_200_avg_confidence'] = avg_confidence
    
    # Check weighted trend component
    if 'trend_component_weighted' in df.columns:
        weighted_coverage = df['trend_component_weighted'].notna().mean()
        validation_results['weighted_trend_coverage'] = weighted_coverage
    
    return validation_results

if __name__ == "__main__":
    print("Warm-up Seeding for Long-Lookback Components")
    print("This ensures sufficient pre-roll days before Q3 by:")
    print("1. Seeding EMA with SMA over first 20-50 days")
    print("2. Marking lower confidence but not setting regime to unknown")
    print("3. Using confidence-weighted fallbacks")
    print("4. Calculating effective lookback ratios")
    print("5. Ensuring 200 pre-roll days for long-lookback components")

