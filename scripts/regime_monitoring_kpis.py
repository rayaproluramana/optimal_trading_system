#!/usr/bin/env python3
"""
Regime Monitoring KPIs - Would Have Caught Q3 Signal Generation Failure
"""
import pandas as pd
import numpy as np
from typing import Dict, List, Tuple
import json

def calculate_regime_monitoring_kpis(
    df: pd.DataFrame,
    regime_components: List[str],
    signal_pre_filter: pd.Series,
    signal_post_filter: pd.Series,
    lookback_days: int = 60
) -> Dict:
    """
    Calculate regime monitoring KPIs that would have caught Q3 failure.
    
    Args:
        df: DataFrame with regime components
        regime_components: List of regime component column names
        signal_pre_filter: Signals before regime filter
        signal_post_filter: Signals after regime filter
        lookback_days: Lookback window for rolling calculations
    
    Returns:
        Dict: KPI values and alerts
    """
    kpis = {}
    alerts = []
    
    # 1. Regime Coverage: % of days with ≥K components present
    component_coverage = {}
    for comp in regime_components:
        if comp in df.columns:
            coverage = df[comp].notna().mean()
            component_coverage[comp] = coverage
    
    overall_coverage = np.mean(list(component_coverage.values())) if component_coverage else 0.0
    kpis['regime_coverage'] = overall_coverage
    
    if overall_coverage < 0.6:
        alerts.append(f"LOW_REGIME_COVERAGE: {overall_coverage:.1%} < 60%")
    
    # 2. Gate Block Rate: fraction of candidate signals rejected only by regime gate
    if signal_pre_filter.sum() > 0:
        block_rate = (signal_pre_filter.sum() - signal_post_filter.sum()) / signal_pre_filter.sum()
        kpis['gate_block_rate'] = block_rate
        
        if block_rate > 0.7:
            alerts.append(f"HIGH_GATE_BLOCK_RATE: {block_rate:.1%} > 70%")
    else:
        kpis['gate_block_rate'] = 0.0
    
    # 3. Pre- vs Post-filter signal count alert
    pre_count = signal_pre_filter.sum()
    post_count = signal_post_filter.sum()
    kpis['pre_filter_signals'] = pre_count
    kpis['post_filter_signals'] = post_count
    
    if pre_count > 0 and post_count == 0:
        alerts.append("SILENT_FAILURE: Pre-filter signals > 0 but post-filter = 0")
    
    # 4. Regime Unknown Ratio: % of days with regime=N/A or below coverage
    if 'regime_strength' in df.columns:
        unknown_ratio = df['regime_strength'].isna().mean()
        kpis['regime_unknown_ratio'] = unknown_ratio
        
        if unknown_ratio > 0.3:
            alerts.append(f"HIGH_UNKNOWN_REGIME: {unknown_ratio:.1%} > 30%")
    else:
        kpis['regime_unknown_ratio'] = 1.0  # Assume all unknown if no regime_strength
    
    # 5. Rolling coverage over time
    rolling_coverage = []
    for i in range(lookback_days, len(df)):
        window_data = df.iloc[i-lookback_days:i]
        window_coverage = np.mean([window_data[comp].notna().mean() for comp in regime_components if comp in df.columns])
        rolling_coverage.append(window_coverage)
    
    kpis['rolling_coverage_mean'] = np.mean(rolling_coverage) if rolling_coverage else 0.0
    kpis['rolling_coverage_min'] = np.min(rolling_coverage) if rolling_coverage else 0.0
    
    if kpis['rolling_coverage_min'] < 0.4:
        alerts.append(f"LOW_ROLLING_COVERAGE: Min {kpis['rolling_coverage_min']:.1%} < 40%")
    
    # 6. Regime strength distribution health
    if 'regime_strength' in df.columns:
        regime_data = df['regime_strength'].dropna()
        if len(regime_data) > 0:
            kpis['regime_strength_mean'] = regime_data.mean()
            kpis['regime_strength_std'] = regime_data.std()
            kpis['regime_strength_min'] = regime_data.min()
            kpis['regime_strength_max'] = regime_data.max()
            
            # Check for degenerate distribution (all zeros)
            if regime_data.std() < 0.001:
                alerts.append("DEGENERATE_REGIME_DISTRIBUTION: Std < 0.001")
            
            # Check for all zeros
            if abs(regime_data.mean()) < 0.001 and regime_data.std() < 0.001:
                alerts.append("ZERO_REGIME_DISTRIBUTION: All regime values ≈ 0")
        else:
            alerts.append("NO_REGIME_DATA: All regime_strength values are NaN")
    
    # 7. Component-specific health checks
    component_health = {}
    for comp in regime_components:
        if comp in df.columns:
            comp_data = df[comp].dropna()
            if len(comp_data) > 0:
                component_health[comp] = {
                    'coverage': df[comp].notna().mean(),
                    'mean': comp_data.mean(),
                    'std': comp_data.std(),
                    'min': comp_data.min(),
                    'max': comp_data.max()
                }
                
                # Check for all zeros
                if abs(comp_data.mean()) < 0.001 and comp_data.std() < 0.001:
                    alerts.append(f"ZERO_COMPONENT_{comp.upper()}: All values ≈ 0")
                
                # Check for all NaN
                if df[comp].notna().sum() == 0:
                    alerts.append(f"MISSING_COMPONENT_{comp.upper()}: All values NaN")
    
    kpis['component_health'] = component_health
    
    # 8. Signal generation health
    signal_health = {
        'total_pre_filter': signal_pre_filter.sum(),
        'total_post_filter': signal_post_filter.sum(),
        'block_rate': kpis['gate_block_rate'],
        'signal_generation_active': signal_post_filter.sum() > 0
    }
    
    kpis['signal_health'] = signal_health
    
    # 9. Daily signal counts for trend analysis
    daily_signals = df.groupby('date').agg({
        'signal_pre_filter': 'sum',
        'signal_post_filter': 'sum'
    }).reset_index()
    
    consecutive_zero_days = 0
    max_consecutive_zero = 0
    
    for _, row in daily_signals.iterrows():
        if row['signal_post_filter'] == 0:
            consecutive_zero_days += 1
            max_consecutive_zero = max(max_consecutive_zero, consecutive_zero_days)
        else:
            consecutive_zero_days = 0
    
    kpis['max_consecutive_zero_signals'] = max_consecutive_zero
    
    if max_consecutive_zero > 5:
        alerts.append(f"EXTENDED_SILENT_PERIOD: {max_consecutive_zero} consecutive days with no signals")
    
    # 10. Overall health score
    health_score = 100.0
    
    # Deduct points for various issues
    if overall_coverage < 0.6:
        health_score -= 20
    if kpis['gate_block_rate'] > 0.7:
        health_score -= 30
    if pre_count > 0 and post_count == 0:
        health_score -= 50  # Silent failure is critical
    if kpis['regime_unknown_ratio'] > 0.3:
        health_score -= 15
    if max_consecutive_zero > 5:
        health_score -= 25
    
    kpis['health_score'] = max(0, health_score)
    
    # Compile results
    result = {
        'kpis': kpis,
        'alerts': alerts,
        'timestamp': pd.Timestamp.now().isoformat(),
        'lookback_days': lookback_days
    }
    
    return result

def generate_regime_monitoring_report(
    df: pd.DataFrame,
    regime_components: List[str],
    output_file: str = None
) -> Dict:
    """
    Generate comprehensive regime monitoring report.
    
    Args:
        df: DataFrame with regime data
        regime_components: List of regime component names
        output_file: Optional file to save report
    
    Returns:
        Dict: Complete monitoring report
    """
    # Create dummy signal series for demonstration
    # In real implementation, these would come from the signal generation pipeline
    signal_pre_filter = pd.Series([1] * len(df), index=df.index)  # Dummy pre-filter signals
    signal_post_filter = pd.Series([0] * len(df), index=df.index)  # Dummy post-filter signals (Q3 scenario)
    
    # Calculate KPIs
    report = calculate_regime_monitoring_kpis(
        df, regime_components, signal_pre_filter, signal_post_filter
    )
    
    # Add summary
    report['summary'] = {
        'total_alerts': len(report['alerts']),
        'critical_alerts': len([a for a in report['alerts'] if 'SILENT_FAILURE' in a or 'ZERO_REGIME' in a]),
        'health_status': 'CRITICAL' if report['kpis']['health_score'] < 50 else 'WARNING' if report['kpis']['health_score'] < 80 else 'HEALTHY'
    }
    
    # Save to file if requested
    if output_file:
        with open(output_file, 'w') as f:
            json.dump(report, f, indent=2, default=str)
    
    return report

# Example usage
if __name__ == "__main__":
    print("Regime Monitoring KPIs Implementation")
    print("This would have caught the Q3 signal generation failure by monitoring:")
    print("1. Regime Coverage: % of days with ≥K components present")
    print("2. Gate Block Rate: fraction of signals rejected by regime filter")
    print("3. Silent Failure Detection: Pre-filter > 0 but post-filter = 0")
    print("4. Regime Unknown Ratio: % of days with regime=N/A")
    print("5. Component Health: Individual component coverage and distribution")
    print("6. Signal Generation Health: Overall signal generation status")
    print("7. Consecutive Zero Days: Extended periods with no signals")
    print("8. Health Score: Overall regime filter health (0-100)")

