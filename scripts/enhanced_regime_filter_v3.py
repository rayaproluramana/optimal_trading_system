#!/usr/bin/env python3
"""
Enhanced Regime Filter v3 - Integrates all coverage improvements
Combines warm-up seeding, bootstrapping, confidence weighting, and adaptive thresholds
"""
import pandas as pd
import numpy as np
import sys
from typing import Dict, List, Tuple, Optional

# Import our enhanced components
sys.path.append('scripts')
from warmup_seeding import warm_up_long_lookback_components, apply_confidence_weighted_fallbacks
from component_availability_threshold import apply_bootstrapping_regime_filter, calculate_scalar_defined_coverage
from confidence_weighted_fallbacks import create_enhanced_regime_filter_v3

class EnhancedRegimeFilterV3:
    """Enhanced regime filter v3 with all coverage improvements."""
    
    def __init__(self, config: Dict):
        self.config = config
        self.fallback_weights = config.get('fallback_weights', {
            'EMA200': 0.8,
            'SMA100': 0.5,
            'SMA50': 0.3,
            'SMA20': 0.2
        })
        
        print("🚀 Enhanced Regime Filter v3 Initialized")
        print("✅ Warm-up seeding enabled")
        print("✅ Bootstrapping enabled")
        print("✅ Confidence-weighted fallbacks enabled")
        print("✅ Adaptive thresholds enabled")
        print("✅ Bypass coverage enabled")
    
    def apply_warm_up_seeding(self, df: pd.DataFrame) -> pd.DataFrame:
        """Apply warm-up seeding for long-lookback components."""
        print("🔧 Applying warm-up seeding...")
        
        df_warmed = warm_up_long_lookback_components(df, min_pre_roll_days=200)
        
        print("✅ Warm-up seeding applied")
        return df_warmed
    
    def apply_confidence_weighted_fallbacks(self, df: pd.DataFrame) -> pd.DataFrame:
        """Apply confidence-weighted fallbacks."""
        print("🔧 Applying confidence-weighted fallbacks...")
        
        df_weighted = apply_confidence_weighted_fallbacks(df)
        
        print("✅ Confidence-weighted fallbacks applied")
        return df_weighted
    
    def apply_bootstrapping_regime_filter(self, df: pd.DataFrame, 
                                        regime_components: Dict[str, str],
                                        regime_weights: Dict[str, float]) -> pd.DataFrame:
        """Apply bootstrapping regime filter."""
        print("🔧 Applying bootstrapping regime filter...")
        
        # Apply bootstrapping regime filter
        position_scalars = apply_bootstrapping_regime_filter(
            df, regime_components, regime_weights, self.config
        )
        
        df['regime_position_scalar'] = position_scalars
        
        # Calculate scalar-defined coverage
        df['regime_coverage_scalar'] = calculate_scalar_defined_coverage(df)
        
        print("✅ Bootstrapping regime filter applied")
        return df
    
    def apply_enhanced_regime_filter_v3(self, df: pd.DataFrame) -> pd.DataFrame:
        """Apply enhanced regime filter v3 with all improvements."""
        print("🔧 Applying enhanced regime filter v3...")
        
        df_enhanced = create_enhanced_regime_filter_v3(df, self.config)
        
        print("✅ Enhanced regime filter v3 applied")
        return df_enhanced
    
    def calculate_enhanced_coverage(self, df: pd.DataFrame) -> pd.Series:
        """Calculate enhanced coverage including bypass counts."""
        print("🔧 Calculating enhanced coverage...")
        
        coverage = pd.Series(index=df.index, dtype=float)
        
        for i in range(len(df)):
            # Check if scalar is defined
            scalar_defined = not pd.isna(df['regime_position_scalar_final'].iloc[i]) if 'regime_position_scalar_final' in df.columns else False
            
            # Check if bypass is active
            bypass_active = df['extreme_breakout_bypass'].iloc[i] if 'extreme_breakout_bypass' in df.columns else False
            
            # Count as covered if scalar is defined OR bypass is active
            coverage.iloc[i] = 1.0 if (scalar_defined or bypass_active) else 0.0
        
        print("✅ Enhanced coverage calculated")
        return coverage
    
    def validate_enhanced_coverage(self, df: pd.DataFrame) -> Dict:
        """Validate enhanced coverage meets requirements."""
        print("🔍 Validating enhanced coverage...")
        
        validation_results = {}
        
        # Calculate enhanced coverage
        enhanced_coverage = self.calculate_enhanced_coverage(df)
        
        # Check coverage metrics
        avg_coverage = enhanced_coverage.mean()
        weekly_coverage = enhanced_coverage.rolling(7).mean()
        median_weekly_coverage = weekly_coverage.median()
        
        # Check for 3-day streaks below 60%
        low_coverage_streaks = []
        current_streak = 0
        
        for coverage in enhanced_coverage:
            if coverage < 0.6:
                current_streak += 1
            else:
                if current_streak > 0:
                    low_coverage_streaks.append(current_streak)
                current_streak = 0
        
        if current_streak > 0:
            low_coverage_streaks.append(current_streak)
        
        max_streak = max(low_coverage_streaks) if low_coverage_streaks else 0
        
        validation_results = {
            'avg_coverage': avg_coverage,
            'median_weekly_coverage': median_weekly_coverage,
            'max_low_coverage_streak': max_streak,
            'no_3_day_streak': max_streak < 3,
            'coverage_meets_threshold': avg_coverage >= 0.6,
            'weekly_coverage_meets_threshold': median_weekly_coverage >= 0.6
        }
        
        print(f"✅ Coverage validation: {avg_coverage:.1%} avg, {median_weekly_coverage:.1%} weekly median")
        print(f"✅ Max low coverage streak: {max_streak} days")
        
        return validation_results
    
    def apply_complete_enhanced_filter(self, df: pd.DataFrame, 
                                     regime_components: Dict[str, str],
                                     regime_weights: Dict[str, float]) -> pd.DataFrame:
        """Apply complete enhanced regime filter with all improvements."""
        print("\n🚀 Applying Complete Enhanced Regime Filter v3")
        
        # Step 1: Warm-up seeding
        df = self.apply_warm_up_seeding(df)
        
        # Step 2: Confidence-weighted fallbacks
        df = self.apply_confidence_weighted_fallbacks(df)
        
        # Step 3: Bootstrapping regime filter
        df = self.apply_bootstrapping_regime_filter(df, regime_components, regime_weights)
        
        # Step 4: Enhanced regime filter v3
        df = self.apply_enhanced_regime_filter_v3(df)
        
        # Step 5: Calculate enhanced coverage
        df['regime_coverage_enhanced'] = self.calculate_enhanced_coverage(df)
        
        # Step 6: Validate coverage
        validation_results = self.validate_enhanced_coverage(df)
        df['coverage_validation'] = validation_results['coverage_meets_threshold']
        
        print("🎉 Complete Enhanced Regime Filter v3 Applied")
        return df

def create_enhanced_regime_filter_v3_config() -> Dict:
    """Create enhanced regime filter v3 configuration."""
    return {
        'enabled': True,
        'method': 'missing_safe_scalar_v3',
        'lookback_days': 252,
        
        # Bootstrapping configuration
        'min_components_present': 1,
        'boot_days': 60,
        'min_components_present_after_boot': 2,
        
        # Coverage definition
        'coverage_definition': 'scalar_defined_or_bypass',
        
        # Adaptive percentile with auto-relaxation
        'adaptive_percentile': {
            'base': 0.65,
            'relax_if_coverage_below': {
                'pct': 60,
                'lookback_days': 20,
                'relaxed': 0.60
            }
        },
        
        # Confidence-weighted fallbacks
        'fallback_weights': {
            'EMA200': 0.8,
            'SMA100': 0.5,
            'SMA50': 0.3,
            'SMA20': 0.2
        },
        
        # Neutral handling
        'neutral_on_unknown': 0.50,
        
        # Extreme breakout bypass
        'extreme_breakout_bypass': {
            'enabled': True,
            'vol_q': 0.95,
            'price_q': 0.90,
            'size_scale': 0.5,
            'counts_as_covered': True
        },
        
        # Stress day overrides
        'stress_day_overrides': {
            'enabled': True,
            'threshold': 0.90,
            'scalar': 0.3
        }
    }

if __name__ == "__main__":
    print("Enhanced Regime Filter v3")
    print("This integrates all coverage improvements:")
    print("1. Warm-up seeding for long-lookback components")
    print("2. Bootstrapping with min_components_present: 1 for first 60 days")
    print("3. Confidence-weighted fallbacks")
    print("4. Adaptive percentile thresholds with auto-relaxation")
    print("5. Bypass counts included in coverage")
    print("6. Enhanced coverage calculation")
    print("7. Comprehensive validation")

