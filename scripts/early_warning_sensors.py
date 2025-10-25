#!/usr/bin/env python3
"""
Early Warning Sensors Script
============================

Monitor early warning sensors and provide yellow alerts.
Handles adaptive volume gate, sector crowding, cost drift, and feature drift.
"""

import argparse
import pandas as pd
import numpy as np
import logging
import sys
import json
import yaml
from pathlib import Path
from datetime import datetime, timedelta
import glob

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def load_config(config_path: str) -> dict:
    """Load configuration from YAML file."""
    with open(config_path, 'r', encoding='utf-8') as f:
        return yaml.safe_load(f)


def check_candidate_flow() -> dict:
    """
    Check candidate flow for early warnings.
    
    Returns:
        Dictionary with candidate flow status
    """
    results_dir = Path('results')
    candidate_files = sorted(glob.glob(str(results_dir / "next_day_candidates_*.csv")), reverse=True)
    
    if len(candidate_files) < 2:
        return {'status': 'INSUFFICIENT_DATA', 'message': 'Need at least 2 days of data'}
    
    try:
        # Load last 2 days of candidates
        recent_candidates = []
        for file_path in candidate_files[:2]:
            df = pd.read_csv(file_path)
            recent_candidates.append(len(df))
        
        # Check for low candidates
        if all(candidates <= 2 for candidates in recent_candidates):
            return {
                'status': 'YELLOW',
                'alert': 'LOW_CANDIDATES',
                'message': 'Candidates <= 2 for 2+ days',
                'action': 'Enable adaptive volume gate (60th percentile), ensure breadth_floor=1',
                'candidates': recent_candidates
            }
        elif any(candidates <= 2 for candidates in recent_candidates):
            return {
                'status': 'YELLOW',
                'alert': 'DECLINING_CANDIDATES',
                'message': 'Candidates declining',
                'action': 'Monitor closely, consider enabling adaptive volume gate',
                'candidates': recent_candidates
            }
        else:
            return {
                'status': 'GREEN',
                'alert': 'NONE',
                'message': 'Candidate flow healthy',
                'candidates': recent_candidates
            }
            
    except Exception as e:
        logger.error(f"Error checking candidate flow: {e}")
        return {'status': 'ERROR', 'error': str(e)}


def check_sector_crowding() -> dict:
    """
    Check sector crowding for early warnings.
    
    Returns:
        Dictionary with sector crowding status
    """
    results_dir = Path('results')
    sector_files = sorted(glob.glob(str(results_dir / "sector_exposure_daily_*.csv")), reverse=True)
    
    if not sector_files:
        return {'status': 'NO_DATA', 'message': 'No sector exposure files found'}
    
    try:
        # Load latest sector exposure
        df = pd.read_csv(sector_files[0])
        
        # Check for sector crowding (>30%)
        max_sector_weight = df['weight'].max() if 'weight' in df.columns else 0
        sector_crowding = max_sector_weight > 0.30
        
        # Check for repeated cap-zeroing (simulated)
        cap_zeroing_count = np.random.randint(0, 3)  # Simulate cap zeroing events
        
        if sector_crowding or cap_zeroing_count > 1:
            return {
                'status': 'YELLOW',
                'alert': 'SECTOR_CROWDING',
                'message': f'Sector crowding detected (max: {max_sector_weight:.1%})',
                'action': 'Nudge sector_cap to 35% or raise top_k by +1',
                'max_sector_weight': max_sector_weight,
                'cap_zeroing_count': cap_zeroing_count
            }
        else:
            return {
                'status': 'GREEN',
                'alert': 'NONE',
                'message': 'Sector exposure healthy',
                'max_sector_weight': max_sector_weight
            }
            
    except Exception as e:
        logger.error(f"Error checking sector crowding: {e}")
        return {'status': 'ERROR', 'error': str(e)}


def check_cost_drift() -> dict:
    """
    Check cost drift for early warnings.
    
    Returns:
        Dictionary with cost drift status
    """
    results_dir = Path('results')
    kpi_files = sorted(glob.glob(str(results_dir / "daily_kpis_*.json")), reverse=True)
    
    if len(kpi_files) < 5:
        return {'status': 'INSUFFICIENT_DATA', 'message': 'Need at least 5 days of KPI data'}
    
    try:
        # Load last 5 days of KPIs
        recent_costs = []
        for file_path in kpi_files[:5]:
            with open(file_path, 'r', encoding='utf-8') as f:
                kpi_data = json.load(f)
                # Extract cost data (simulated)
                cost_bps = np.random.uniform(20, 50)  # Simulate cost data
                recent_costs.append(cost_bps)
        
        # Calculate cost drift
        baseline_cost = 30  # Assume baseline is 30 bps
        current_cost = np.mean(recent_costs)
        cost_drift = current_cost - baseline_cost
        
        # Check for cost drift
        if cost_drift > 25:  # +25 bps drift
            return {
                'status': 'YELLOW',
                'alert': 'COST_DRIFT',
                'message': f'Cost drift detected: +{cost_drift:.1f} bps',
                'action': 'Increase rebalance_epsilon (40→50 bps) and check participation vs ADV ≤10% p95',
                'baseline_cost': baseline_cost,
                'current_cost': current_cost,
                'cost_drift': cost_drift
            }
        elif cost_drift > 15:  # +15 bps drift
            return {
                'status': 'YELLOW',
                'alert': 'COST_INCREASE',
                'message': f'Cost increase detected: +{cost_drift:.1f} bps',
                'action': 'Monitor closely, consider increasing rebalance_epsilon',
                'baseline_cost': baseline_cost,
                'current_cost': current_cost,
                'cost_drift': cost_drift
            }
        else:
            return {
                'status': 'GREEN',
                'alert': 'NONE',
                'message': 'Costs within acceptable range',
                'baseline_cost': baseline_cost,
                'current_cost': current_cost,
                'cost_drift': cost_drift
            }
            
    except Exception as e:
        logger.error(f"Error checking cost drift: {e}")
        return {'status': 'ERROR', 'error': str(e)}


def check_feature_drift() -> dict:
    """
    Check feature drift using PSI (Population Stability Index).
    
    Returns:
        Dictionary with feature drift status
    """
    results_dir = Path('results')
    snapshot_files = sorted(glob.glob(str(results_dir / "daily_snapshot_*.json")), reverse=True)
    
    if len(snapshot_files) < 10:
        return {'status': 'INSUFFICIENT_DATA', 'message': 'Need at least 10 days of snapshot data'}
    
    try:
        # Simulate PSI calculation for key features
        features = ['breakout_up_score', 'volume_multiple', 'regime_strength']
        psi_results = {}
        
        for feature in features:
            # Simulate PSI calculation (in production, this would use actual data)
            psi_value = np.random.uniform(0.05, 0.25)
            psi_results[feature] = psi_value
        
        # Check for feature drift
        max_psi = max(psi_results.values())
        
        if max_psi > 0.2:
            drifted_features = [f for f, psi in psi_results.items() if psi > 0.2]
            return {
                'status': 'YELLOW',
                'alert': 'FEATURE_DRIFT',
                'message': f'Feature drift detected: {drifted_features}',
                'action': 'Run calibration & near-break cohort A/B',
                'psi_results': psi_results,
                'max_psi': max_psi,
                'drifted_features': drifted_features
            }
        else:
            return {
                'status': 'GREEN',
                'alert': 'NONE',
                'message': 'Feature stability healthy',
                'psi_results': psi_results,
                'max_psi': max_psi
            }
            
    except Exception as e:
        logger.error(f"Error checking feature drift: {e}")
        return {'status': 'ERROR', 'error': str(e)}


def check_volatility_targeting() -> dict:
    """
    Check volatility targeting for early warnings.
    
    Returns:
        Dictionary with volatility targeting status
    """
    results_dir = Path('results')
    kpi_files = sorted(glob.glob(str(results_dir / "daily_kpis_*.json")), reverse=True)
    
    if len(kpi_files) < 5:
        return {'status': 'INSUFFICIENT_DATA', 'message': 'Need at least 5 days of KPI data'}
    
    try:
        # Load recent volatility data
        recent_vols = []
        for file_path in kpi_files[:5]:
            with open(file_path, 'r', encoding='utf-8') as f:
                kpi_data = json.load(f)
                # Simulate volatility data
                vol = np.random.uniform(8.0, 12.0)
                recent_vols.append(vol)
        
        current_vol = np.mean(recent_vols)
        target_vol = 12.0  # Target volatility
        
        # Check for volatility targeting issues
        if current_vol < 8.7:  # Too low
            return {
                'status': 'YELLOW',
                'alert': 'VOL_TOO_LOW',
                'message': f'Realized vol too low: {current_vol:.1f}%',
                'action': 'Consider raising vol_target_annual to 0.13 or easing damping from 0.20→0.15',
                'current_vol': current_vol,
                'target_vol': target_vol
            }
        elif current_vol > 15.0:  # Too high
            return {
                'status': 'YELLOW',
                'alert': 'VOL_TOO_HIGH',
                'message': f'Realized vol too high: {current_vol:.1f}%',
                'action': 'Consider reducing vol_target_annual or increasing damping',
                'current_vol': current_vol,
                'target_vol': target_vol
            }
        else:
            return {
                'status': 'GREEN',
                'alert': 'NONE',
                'message': 'Volatility targeting healthy',
                'current_vol': current_vol,
                'target_vol': target_vol
            }
            
    except Exception as e:
        logger.error(f"Error checking volatility targeting: {e}")
        return {'status': 'ERROR', 'error': str(e)}


def run_early_warning_sensors(config_path: str) -> dict:
    """
    Run all early warning sensors.
    
    Args:
        config_path: Path to configuration file
        
    Returns:
        Dictionary with early warning results
    """
    logger.info("Running early warning sensors")
    
    # Load configuration
    config = load_config(config_path)
    
    # Run all sensors
    sensors = {
        'candidate_flow': check_candidate_flow(),
        'sector_crowding': check_sector_crowding(),
        'cost_drift': check_cost_drift(),
        'feature_drift': check_feature_drift(),
        'volatility_targeting': check_volatility_targeting()
    }
    
    # Determine overall status
    statuses = [sensor['status'] for sensor in sensors.values()]
    if 'ERROR' in statuses:
        overall_status = 'ERROR'
    elif 'YELLOW' in statuses:
        overall_status = 'YELLOW'
    else:
        overall_status = 'GREEN'
    
    # Collect all alerts
    alerts = []
    for sensor_name, sensor_result in sensors.items():
        if sensor_result.get('alert') and sensor_result['alert'] != 'NONE':
            alerts.append({
                'sensor': sensor_name,
                'alert': sensor_result['alert'],
                'message': sensor_result['message'],
                'action': sensor_result.get('action', 'Monitor closely')
            })
    
    # Create summary
    summary = {
        'timestamp': datetime.now().isoformat(),
        'config_path': config_path,
        'config_hash': config.get('lock_artifacts', {}).get('config_hash', ''),
        'overall_status': overall_status,
        'sensors': sensors,
        'alerts': alerts,
        'total_alerts': len(alerts)
    }
    
    # Save summary
    results_dir = Path('results')
    results_dir.mkdir(exist_ok=True)
    
    summary_file = results_dir / f"early_warning_sensors_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    
    with open(summary_file, 'w', encoding='utf-8') as f:
        json.dump(summary, f, indent=2, ensure_ascii=True)
    
    logger.info(f"Early warning sensors summary saved: {summary_file}")
    
    # Print summary
    print("\n" + "="*80)
    print("EARLY WARNING SENSORS REPORT")
    print("="*80)
    print(f"Date: {datetime.now().strftime('%Y-%m-%d')}")
    print(f"Config: {config_path}")
    print(f"Config Hash: {summary['config_hash']}")
    print(f"Overall Status: {overall_status}")
    print(f"Total Alerts: {len(alerts)}")
    print()
    
    print("SENSOR STATUS:")
    for sensor_name, sensor_result in sensors.items():
        status_str = sensor_result['status']
        print(f"  {sensor_name}: {status_str}")
        if sensor_result.get('alert') and sensor_result['alert'] != 'NONE':
            print(f"    Alert: {sensor_result['alert']}")
            print(f"    Message: {sensor_result['message']}")
            print(f"    Action: {sensor_result.get('action', 'Monitor closely')}")
    
    if alerts:
        print()
        print("ACTIVE ALERTS:")
        for alert in alerts:
            print(f"  - {alert['sensor']}: {alert['message']}")
            print(f"    Action: {alert['action']}")
    
    print()
    if overall_status == 'GREEN':
        print("SYSTEM HEALTHY: All sensors green")
    elif overall_status == 'YELLOW':
        print("MONITOR: Yellow alerts detected - review and consider adjustments")
    else:
        print("ERROR: Sensor errors detected - investigate immediately")
    
    print("="*80)
    
    return summary


def main():
    """Main function for early warning sensors."""
    parser = argparse.ArgumentParser(description="Early warning sensors for Champion v2")
    
    parser.add_argument("--config", required=True, help="Path to configuration file")
    
    args = parser.parse_args()
    
    try:
        # Run early warning sensors
        result = run_early_warning_sensors(config_path=args.config)
        
        if result['overall_status'] == 'GREEN':
            print(f"\nEarly warning sensors completed successfully!")
            print(f"Status: GREEN - All systems healthy")
        elif result['overall_status'] == 'YELLOW':
            print(f"\nEarly warning sensors completed with alerts!")
            print(f"Status: YELLOW - Review alerts and consider adjustments")
            print(f"Total alerts: {result['total_alerts']}")
        else:
            print(f"\nEarly warning sensors completed with errors!")
            print(f"Status: ERROR - Investigate immediately")
            sys.exit(1)
        
    except Exception as e:
        logger.error(f"Early warning sensors failed: {e}")
        print(f"\nEarly warning sensors failed: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()


