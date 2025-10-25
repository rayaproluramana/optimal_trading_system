#!/usr/bin/env python3
"""
Confidence-Weighted Fallbacks
Weights by effective lookback ratio to keep scalars informative even with shorter history
"""
import pandas as pd
import numpy as np
from typing import Dict, List, Tuple, Optional

def calculate_effective_lookback_weight(series: pd.Series, target_lookback: int, 
                                      fallback_weight: float) -> pd.Series:
    """
    Calculate effective lookback weight for confidence weighting.
    
    Args:
        series: Data series
        target_lookback: Target lookback period
        fallback_weight: Base fallback weight
    
    Returns:
        Series with effective lookback weights
    """
    effective_weights = []
    
    for i in range(len(series)):
        # Count non-NaN values up to current point
        available_data = series.iloc[:i+1].notna().sum()
        
        # Calculate effective lookback ratio
        effective_ratio = min(1.0, available_data / target_lookback)
        
        # Weight by both fallback weight and effective ratio
        effective_weight = fallback_weight * effective_ratio
        
        effective_weights.append(effective_weight)
    
    return pd.Series(effective_weights, index=series.index)

def apply_confidence_weighted_regime_combination(df: pd.DataFrame, 
                                               fallback_weights: Dict[str, float]) -> pd.Series:
    """
    Apply confidence-weighted regime combination with fallback weights.
    
    Args:
        df: DataFrame with regime components
        fallback_weights: Dict mapping component names to fallback weights
    
    Returns:
        Series with confidence-weighted regime scalars
    """
    regime_scalars = []
    
    for i in range(len(df)):
        component_values = []
        component_weights = []
        
        # Process each component with confidence weighting
        for comp_name, fallback_weight in fallback_weights.items():
            if comp_name in df.columns:
                series = df[comp_name]
                
                if not pd.isna(series.iloc[i]):
                    # Calculate effective lookback weight
                    target_lookback = 200 if '200' in comp_name else 100 if '100' in comp_name else 50 if '50' in comp_name else 20
                    effective_weight = calculate_effective_lookback_weight(
                        series.iloc[:i+1], target_lookback, fallback_weight
                    ).iloc[i]
                    
                    component_values.append(series.iloc[i])
                    component_weights.append(effective_weight)
        
        # Calculate weighted regime scalar
        if component_values and component_weights:
            # Normalize weights
            total_weight = sum(component_weights)
            if total_weight > 0:
                normalized_weights = [w / total_weight for w in component_weights]
                
                # Calculate weighted average
                weighted_value = np.average(component_values, weights=normalized_weights)
                
                # Convert to position scalar (simplified sigmoid)
                position_scalar = 0.5 + 0.5 * np.tanh(weighted_value)
                regime_scalars.append(position_scalar)
            else:
                regime_scalars.append(0.5)  # Neutral
        else:
            regime_scalars.append(0.5)  # Neutral
    
    return pd.Series(regime_scalars, index=df.index)

def adaptive_percentile_threshold(df: pd.DataFrame, base_percentile: float = 0.65,
                                relax_config: Dict = None) -> pd.Series:
    """
    Calculate adaptive percentile threshold with auto-relaxation.
    
    Args:
        df: DataFrame with regime data
        base_percentile: Base percentile for threshold
        relax_config: Configuration for auto-relaxation
    
    Returns:
        Series with adaptive percentile thresholds
    """
    if relax_config is None:
        relax_config = {
            'pct': 60,
            'lookback_days': 20,
            'relaxed': 0.60
        }
    
    adaptive_percentiles = []
    
    for i in range(len(df)):
        current_percentile = base_percentile
        
        # Check if we should relax the threshold
        if i >= relax_config['lookback_days']:
            # Calculate coverage over prior lookback_days
            lookback_start = max(0, i - relax_config['lookback_days'])
            lookback_data = df.iloc[lookback_start:i+1]
            
            if 'regime_coverage' in df.columns:
                avg_coverage = lookback_data['regime_coverage'].mean()
                
                # Auto-relax if coverage below threshold
                if avg_coverage < (relax_config['pct'] / 100):
                    current_percentile = relax_config['relaxed']
        
        adaptive_percentiles.append(current_percentile)
    
    return pd.Series(adaptive_percentiles, index=df.index)

def include_bypass_in_coverage(df: pd.DataFrame, regime_scalar_col: str = 'regime_position_scalar',
                             bypass_col: str = 'extreme_breakout_bypass',
                             bypass_size_scale: float = 0.5) -> pd.Series:
    """
    Include bypass counts in coverage calculation.
    
    Args:
        df: DataFrame with regime scalars and bypass flags
        regime_scalar_col: Column name for regime position scalar
        bypass_col: Column name for extreme breakout bypass
        bypass_size_scale: Size scale for bypassed signals
    
    Returns:
        Series with bypass-inclusive coverage
    """
    coverage = pd.Series(index=df.index, dtype=float)
    
    for i in range(len(df)):
        # Check if scalar is defined
        scalar_defined = not pd.isna(df[regime_scalar_col].iloc[i]) if regime_scalar_col in df.columns else False
        
        # Check if bypass is active
        bypass_active = df[bypass_col].iloc[i] if bypass_col in df.columns else False
        
        # Count as covered if scalar is defined OR bypass is active
        if scalar_defined or bypass_active:
            coverage.iloc[i] = 1.0
        else:
            coverage.iloc[i] = 0.0
    
    return coverage

def apply_bypass_size_scaling(df: pd.DataFrame, regime_scalar_col: str = 'regime_position_scalar',
                            bypass_col: str = 'extreme_breakout_bypass',
                            bypass_size_scale: float = 0.5) -> pd.Series:
    """
    Apply bypass size scaling to regime scalars.
    
    Args:
        df: DataFrame with regime scalars and bypass flags
        regime_scalar_col: Column name for regime position scalar
        bypass_col: Column name for extreme breakout bypass
        bypass_size_scale: Size scale for bypassed signals
    
    Returns:
        Series with bypass-scaled position scalars
    """
    scaled_scalars = df[regime_scalar_col].copy()
    
    # Apply bypass scaling
    bypass_mask = df[bypass_col] if bypass_col in df.columns else pd.Series([False] * len(df), index=df.index)
    scaled_scalars[bypass_mask] = bypass_size_scale
    
    return scaled_scalars

def validate_confidence_weighted_fallbacks(df: pd.DataFrame) -> Dict:
    """
    Validate confidence-weighted fallbacks are working correctly.
    
    Args:
        df: DataFrame with confidence-weighted components
    
    Returns:
        Dict with validation results
    """
    validation_results = {}
    
    # Check fallback weight distribution
    fallback_components = ['EMA200', 'SMA100', 'SMA50', 'SMA20']
    
    for comp in fallback_components:
        comp_col = comp.lower().replace('ema', 'ema_').replace('sma', 'sma_')
        
        if comp_col in df.columns:
            coverage = df[comp_col].notna().mean()
            validation_results[f'{comp}_coverage'] = coverage
    
    # Check confidence-weighted regime scalar
    if 'regime_position_scalar' in df.columns:
        scalar_coverage = df['regime_position_scalar'].notna().mean()
        scalar_mean = df['regime_position_scalar'].mean()
        scalar_std = df['regime_position_scalar'].std()
        
        validation_results['scalar_coverage'] = scalar_coverage
        validation_results['scalar_mean'] = scalar_mean
        validation_results['scalar_std'] = scalar_std
        validation_results['scalar_informative'] = scalar_std > 0.1  # Not all neutral
    
    # Check bypass inclusion
    if 'extreme_breakout_bypass' in df.columns:
        bypass_count = df['extreme_breakout_bypass'].sum()
        bypass_rate = bypass_count / len(df)
        
        validation_results['bypass_count'] = bypass_count
        validation_results['bypass_rate'] = bypass_rate
        validation_results['bypasses_rare_but_present'] = 0.01 <= bypass_rate <= 0.1
    
    return validation_results

def create_enhanced_regime_filter_v3(df: pd.DataFrame, config: Dict) -> pd.DataFrame:
    """
    Create enhanced regime filter v3 with all confidence-weighted improvements.
    
    Args:
        df: DataFrame with regime components
        config: Configuration dict
    
    Returns:
        DataFrame with enhanced regime filtering
    """
    df_enhanced = df.copy()
    
    # Apply confidence-weighted fallbacks
    fallback_weights = config.get('fallback_weights', {
        'EMA200': 0.8,
        'SMA100': 0.5,
        'SMA50': 0.3,
        'SMA20': 0.2
    })
    
    df_enhanced['regime_position_scalar'] = apply_confidence_weighted_regime_combination(
        df_enhanced, fallback_weights
    )
    
    # Apply adaptive percentile threshold
    df_enhanced['adaptive_percentile'] = adaptive_percentile_threshold(
        df_enhanced, 
        base_percentile=config.get('adaptive_percentile', {}).get('base', 0.65),
        relax_config=config.get('adaptive_percentile', {}).get('relax_if_coverage_below', {
            'pct': 60,
            'lookback_days': 20,
            'relaxed': 0.60
        })
    )
    
    # Include bypass in coverage
    df_enhanced['regime_coverage_with_bypass'] = include_bypass_in_coverage(
        df_enhanced,
        bypass_size_scale=config.get('extreme_breakout_bypass_counts_as_covered', True)
    )
    
    # Apply bypass size scaling
    df_enhanced['regime_position_scalar_final'] = apply_bypass_size_scaling(
        df_enhanced,
        bypass_size_scale=config.get('extreme_breakout_bypass', {}).get('size_scale', 0.5)
    )
    
    return df_enhanced

if __name__ == "__main__":
    print("Confidence-Weighted Fallbacks Implementation")
    print("This improves regime coverage by:")
    print("1. Weighting by effective lookback ratio")
    print("2. Keeping scalars informative with shorter history")
    print("3. Using adaptive percentile thresholds")
    print("4. Including bypass counts in coverage")
    print("5. Applying bypass size scaling")
    print("6. Ensuring EMA200 fallback gets 0.8, SMA100 gets 0.5, etc.")

