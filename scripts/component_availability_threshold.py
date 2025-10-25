#!/usr/bin/env python3
"""
Component Availability Threshold with Bootstrapping
Temporarily sets min_components_present: 1 for first 60 days, then reverts to 2
"""
import pandas as pd
import numpy as np
from typing import Dict, List, Tuple, Optional

def adaptive_min_components(df: pd.DataFrame, boot_days: int = 60, 
                           min_components_boot: int = 1, min_components_normal: int = 2) -> pd.Series:
    """
    Calculate adaptive minimum components based on bootstrapping period.
    
    Args:
        df: DataFrame with regime components
        boot_days: Number of bootstrapping days
        min_components_boot: Minimum components during bootstrapping
        min_components_normal: Minimum components after bootstrapping
    
    Returns:
        Series with adaptive minimum components
    """
    adaptive_min = pd.Series(index=df.index, dtype=int)
    
    for i in range(len(df)):
        if i < boot_days:
            adaptive_min.iloc[i] = min_components_boot
        else:
            adaptive_min.iloc[i] = min_components_normal
    
    return adaptive_min

def calculate_coverage_with_bootstrapping(df: pd.DataFrame, regime_components: List[str],
                                        boot_days: int = 60) -> pd.Series:
    """
    Calculate regime coverage with bootstrapping logic.
    
    Args:
        df: DataFrame with regime components
        regime_components: List of regime component column names
        boot_days: Number of bootstrapping days
    
    Returns:
        Series with regime coverage
    """
    coverage = pd.Series(index=df.index, dtype=float)
    
    for i in range(len(df)):
        # Count available components
        available_components = 0
        for comp in regime_components:
            if comp in df.columns and not pd.isna(df[comp].iloc[i]):
                available_components += 1
        
        # Calculate coverage based on bootstrapping period
        if i < boot_days:
            # Bootstrapping period: count as covered if scalar is defined OR neutral
            coverage.iloc[i] = min(1.0, available_components / 1)  # At least 1 component
        else:
            # Normal period: require at least 2 components
            coverage.iloc[i] = min(1.0, available_components / 2)  # At least 2 components
    
    return coverage

def calculate_scalar_defined_coverage(df: pd.DataFrame, regime_scalar_col: str = 'regime_position_scalar',
                                     bypass_col: str = 'extreme_breakout_bypass') -> pd.Series:
    """
    Calculate coverage as scalar defined OR neutral (non-NaN scalar).
    
    Args:
        df: DataFrame with regime scalars
        regime_scalar_col: Column name for regime position scalar
        bypass_col: Column name for extreme breakout bypass
    
    Returns:
        Series with scalar-defined coverage
    """
    coverage = pd.Series(index=df.index, dtype=float)
    
    for i in range(len(df)):
        # Check if scalar is defined (not NaN)
        scalar_defined = not pd.isna(df[regime_scalar_col].iloc[i]) if regime_scalar_col in df.columns else False
        
        # Check if bypass is active
        bypass_active = df[bypass_col].iloc[i] if bypass_col in df.columns else False
        
        # Count as covered if scalar is defined OR bypass is active
        coverage.iloc[i] = 1.0 if (scalar_defined or bypass_active) else 0.0
    
    return coverage

def apply_bootstrapping_regime_filter(df: pd.DataFrame, regime_components: Dict[str, str],
                                    regime_weights: Dict[str, float], config: Dict) -> pd.Series:
    """
    Apply regime filter with bootstrapping logic.
    
    Args:
        df: DataFrame with regime components
        regime_components: Dict mapping component names to column names
        regime_weights: Dict mapping component names to weights
        config: Configuration dict
    
    Returns:
        Series with position scalars
    """
    boot_days = config.get('boot_days', 60)
    min_components_boot = config.get('min_components_present', 1)
    min_components_normal = config.get('min_components_present_after_boot', 2)
    
    # Calculate adaptive minimum components
    adaptive_min = adaptive_min_components(df, boot_days, min_components_boot, min_components_normal)
    
    # Extract regime components
    components = {}
    for name, col in regime_components.items():
        if col in df.columns:
            components[name] = df[col]
    
    # Apply regime combination with adaptive minimum components
    position_scalars = []
    
    for i in range(len(df)):
        # Count available components
        available_components = 0
        component_values = []
        component_weights = []
        
        for name, series in components.items():
            if not pd.isna(series.iloc[i]):
                available_components += 1
                component_values.append(series.iloc[i])
                component_weights.append(regime_weights.get(name, 1.0))
        
        # Check if we have enough components
        min_required = adaptive_min.iloc[i]
        
        if available_components >= min_required:
            # Calculate regime strength
            if component_values:
                regime_strength = np.average(component_values, weights=component_weights)
                
                # Convert to position scalar (simplified)
                position_scalar = 0.5 + 0.5 * np.tanh(regime_strength)  # Map to [0, 1]
                position_scalars.append(position_scalar)
            else:
                position_scalars.append(0.5)  # Neutral
        else:
            # Insufficient components - use neutral scalar
            position_scalars.append(config.get('neutral_on_unknown', 0.5))
    
    return pd.Series(position_scalars, index=df.index)

def validate_bootstrapping_coverage(df: pd.DataFrame, boot_days: int = 60) -> Dict:
    """
    Validate bootstrapping coverage calculation.
    
    Args:
        df: DataFrame with coverage data
        boot_days: Number of bootstrapping days
    
    Returns:
        Dict with validation results
    """
    validation_results = {}
    
    # Check coverage during bootstrapping period
    boot_period = df.iloc[:boot_days]
    normal_period = df.iloc[boot_days:]
    
    if 'regime_coverage' in df.columns:
        boot_coverage = boot_period['regime_coverage'].mean()
        normal_coverage = normal_period['regime_coverage'].mean()
        
        validation_results['boot_period_coverage'] = boot_coverage
        validation_results['normal_period_coverage'] = normal_coverage
        validation_results['bootstrapping_working'] = boot_coverage > normal_coverage
    
    # Check for coverage streaks
    if 'regime_coverage' in df.columns:
        coverage_series = df['regime_coverage']
        
        # Find streaks below 60%
        low_coverage_streaks = []
        current_streak = 0
        
        for coverage in coverage_series:
            if coverage < 0.6:
                current_streak += 1
            else:
                if current_streak > 0:
                    low_coverage_streaks.append(current_streak)
                current_streak = 0
        
        if current_streak > 0:
            low_coverage_streaks.append(current_streak)
        
        validation_results['low_coverage_streaks'] = low_coverage_streaks
        validation_results['max_low_coverage_streak'] = max(low_coverage_streaks) if low_coverage_streaks else 0
        validation_results['no_3_day_streak'] = max(low_coverage_streaks) < 3 if low_coverage_streaks else True
    
    return validation_results

def add_tripwire_monitoring(df: pd.DataFrame, coverage_threshold: float = 0.6,
                          consecutive_days: int = 3) -> pd.DataFrame:
    """
    Add tripwire monitoring for low coverage.
    
    Args:
        df: DataFrame with coverage data
        coverage_threshold: Coverage threshold for tripwire
        consecutive_days: Number of consecutive days to trigger tripwire
    
    Returns:
        DataFrame with tripwire monitoring
    """
    df_monitored = df.copy()
    
    # Add tripwire columns
    df_monitored['coverage_tripwire'] = False
    df_monitored['missing_components'] = ''
    
    # Check for consecutive low coverage
    consecutive_low = 0
    
    for i in range(len(df)):
        if 'regime_coverage' in df.columns:
            coverage = df['regime_coverage'].iloc[i]
            
            if coverage < coverage_threshold:
                consecutive_low += 1
                
                if consecutive_low >= consecutive_days:
                    df_monitored['coverage_tripwire'].iloc[i] = True
                    
                    # Log missing components (simplified)
                    missing_components = []
                    regime_components = ['trend_sma', 'volatility', 'volume', 'breadth']
                    
                    for comp in regime_components:
                        if comp in df.columns and pd.isna(df[comp].iloc[i]):
                            missing_components.append(comp)
                    
                    df_monitored['missing_components'].iloc[i] = ', '.join(missing_components[:3])
            else:
                consecutive_low = 0
    
    return df_monitored

if __name__ == "__main__":
    print("Component Availability Threshold with Bootstrapping")
    print("This improves regime coverage by:")
    print("1. Setting min_components_present: 1 for first 60 days")
    print("2. Reverting to min_components_present: 2 after bootstrapping")
    print("3. Counting coverage as scalar defined OR neutral")
    print("4. Adding tripwire monitoring for low coverage")
    print("5. Logging missing components when tripwire triggers")

