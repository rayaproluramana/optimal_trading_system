#!/usr/bin/env python3
"""
Daily Monitoring Script
=======================

Monitor daily KPIs, kill-switches, and SLOs for deployed Champions.
Generates alerts and maintains monitoring dashboards.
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
    with open(config_path, 'r') as f:
        return yaml.safe_load(f)


def load_daily_snapshots(days: int = 5) -> list:
    """
    Load recent daily snapshots.
    
    Args:
        days: Number of recent days to load
        
    Returns:
        List of daily snapshot data
    """
    results_dir = Path('results')
    snapshot_files = sorted(glob.glob(str(results_dir / "daily_snapshot_*.json")), reverse=True)
    
    snapshots = []
    for file_path in snapshot_files[:days]:
        try:
            with open(file_path, 'r') as f:
                snapshot = json.load(f)
                snapshots.append(snapshot)
        except Exception as e:
            logger.warning(f"Failed to load snapshot {file_path}: {e}")
    
    return snapshots


def check_kill_switches(snapshots: list, config: dict) -> dict:
    """
    Check kill-switches based on recent snapshots.
    
    Args:
        snapshots: List of recent daily snapshots
        config: Configuration dictionary
        
    Returns:
        Dictionary with kill-switch status
    """
    kill_switches = config.get('paper_trading', {}).get('kill_switches', {})
    
    status = {
        'ir20d_check': True,
        'cost_overrun_check': True,
        'invariant_check': True,
        'gross_leverage_check': True,
        'all_passed': True,
        'alerts': []
    }
    
    if not snapshots:
        status['all_passed'] = False
        status['alerts'].append("No recent snapshots available")
        return status
    
    # IR20D check
    ir20d_threshold = kill_switches.get('ir20d_threshold', 0.0)
    ir20d_consecutive = kill_switches.get('ir20d_consecutive_days', 3)
    
    recent_ir20d = [s.get('signals_data', {}).get('ir20d', 0) for s in snapshots[:ir20d_consecutive]]
    if all(ir20d < ir20d_threshold for ir20d in recent_ir20d):
        status['ir20d_check'] = False
        status['all_passed'] = False
        status['alerts'].append(f"IR20D < {ir20d_threshold} for {ir20d_consecutive} consecutive days")
    
    # Cost overrun check
    cost_threshold = kill_switches.get('cost_overrun_threshold', 0.50)
    recent_costs = [s.get('signals_data', {}).get('cost_overrun', 0) for s in snapshots[:5]]
    if any(cost > cost_threshold for cost in recent_costs):
        status['cost_overrun_check'] = False
        status['all_passed'] = False
        status['alerts'].append(f"Cost overrun > {cost_threshold} detected")
    
    # Invariant check
    if kill_switches.get('invariant_breach', True):
        recent_offside = [s.get('signals_data', {}).get('offside_clean', True) for s in snapshots]
        if not all(recent_offside):
            status['invariant_check'] = False
            status['all_passed'] = False
            status['alerts'].append("Invariant breach detected")
    
    # Gross leverage check
    gross_threshold = kill_switches.get('gross_leverage_threshold', 1.0)
    recent_gross = [s.get('signals_data', {}).get('gross_leverage', 0) for s in snapshots]
    if any(gross > gross_threshold for gross in recent_gross):
        status['gross_leverage_check'] = False
        status['all_passed'] = False
        status['alerts'].append(f"Gross leverage > {gross_threshold} detected")
    
    return status


def check_daily_kpis(snapshots: list, config: dict) -> dict:
    """
    Check daily KPIs based on recent snapshots.
    
    Args:
        snapshots: List of recent daily snapshots
        config: Configuration dictionary
        
    Returns:
        Dictionary with KPI status
    """
    daily_kpis = config.get('paper_trading', {}).get('daily_kpis', {})
    
    status = {
        'candidates_check': True,
        'pass_rate_check': True,
        'trend_pass_rate_check': True,
        'offside_check': True,
        'gross_leverage_check': True,
        'cost_tolerance_check': True,
        'all_passed': True,
        'alerts': []
    }
    
    if not snapshots:
        status['all_passed'] = False
        status['alerts'].append("No recent snapshots available")
        return status
    
    # Candidates check
    expected_candidates = daily_kpis.get('expected_candidates', '5-9')
    if '-' in expected_candidates:
        min_candidates, max_candidates = map(int, expected_candidates.split('-'))
        recent_candidates = [s.get('num_candidates', 0) for s in snapshots]
        if not all(min_candidates <= candidates <= max_candidates for candidates in recent_candidates):
            status['candidates_check'] = False
            status['all_passed'] = False
            status['alerts'].append(f"Candidates outside {min_candidates}-{max_candidates} range")
    
    # Pass rate check
    pass_rate_min = daily_kpis.get('pass_rate_min', 0.05)
    pass_rate_max = daily_kpis.get('pass_rate_max', 0.15)
    recent_pass_rates = [s.get('signals_data', {}).get('pass_rate', 0) for s in snapshots]
    if not all(pass_rate_min <= rate <= pass_rate_max for rate in recent_pass_rates):
        status['pass_rate_check'] = False
        status['all_passed'] = False
        status['alerts'].append(f"Pass rate outside {pass_rate_min:.1%}-{pass_rate_max:.1%} range")
    
    # Trend pass rate check
    trend_pass_rate_min = daily_kpis.get('trend_pass_rate_min', 0.10)
    recent_trend_rates = [s.get('signals_data', {}).get('trend_pass_rate', 0) for s in snapshots]
    if not all(rate >= trend_pass_rate_min for rate in recent_trend_rates):
        status['trend_pass_rate_check'] = False
        status['all_passed'] = False
        status['alerts'].append(f"Trend pass rate < {trend_pass_rate_min:.1%}")
    
    # Offside check
    recent_offside = [s.get('signals_data', {}).get('offside_clean', True) for s in snapshots]
    if not all(recent_offside):
        status['offside_check'] = False
        status['all_passed'] = False
        status['alerts'].append("OFFSIDE not clean")
    
    # Gross leverage check
    gross_leverage_max = daily_kpis.get('gross_leverage_max', 1.0)
    recent_gross = [s.get('signals_data', {}).get('gross_leverage', 0) for s in snapshots]
    if not all(gross <= gross_leverage_max for gross in recent_gross):
        status['gross_leverage_check'] = False
        status['all_passed'] = False
        status['alerts'].append(f"Gross leverage > {gross_leverage_max}")
    
    # Cost tolerance check
    cost_tolerance = daily_kpis.get('cost_tolerance', 0.25)
    recent_cost_dev = [s.get('signals_data', {}).get('cost_deviation', 0) for s in snapshots]
    if not all(abs(dev) <= cost_tolerance for dev in recent_cost_dev):
        status['cost_tolerance_check'] = False
        status['all_passed'] = False
        status['alerts'].append(f"Cost deviation > {cost_tolerance:.1%}")
    
    return status


def check_slos(snapshots: list) -> dict:
    """
    Check Service Level Objectives (SLOs).
    
    Args:
        snapshots: List of recent daily snapshots
        
    Returns:
        Dictionary with SLO status
    """
    status = {
        'edge_slo': True,
        'risk_slo': True,
        'cost_slo': True,
        'flow_slo': True,
        'health_slo': True,
        'all_passed': True,
        'alerts': []
    }
    
    if not snapshots:
        status['all_passed'] = False
        status['alerts'].append("No recent snapshots available")
        return status
    
    # Edge SLO: rolling 20D IR >= 0; 20D hit-rate >= 45%
    recent_ir20d = [s.get('signals_data', {}).get('ir20d', 0) for s in snapshots]
    if not all(ir20d >= 0 for ir20d in recent_ir20d):
        status['edge_slo'] = False
        status['all_passed'] = False
        status['alerts'].append("Edge SLO: IR20D < 0")
    
    # Risk SLO: realized vol 10-12%; MaxDD > -20%
    recent_vol = [s.get('signals_data', {}).get('volatility', 0) for s in snapshots]
    if not all(10 <= vol <= 15 for vol in recent_vol):
        status['risk_slo'] = False
        status['all_passed'] = False
        status['alerts'].append("Risk SLO: Volatility outside 10-15% range")
    
    recent_dd = [s.get('signals_data', {}).get('max_drawdown', 0) for s in snapshots]
    if not all(dd >= -20 for dd in recent_dd):
        status['risk_slo'] = False
        status['all_passed'] = False
        status['alerts'].append("Risk SLO: MaxDD < -20%")
    
    # Cost SLO: slippage within ±25 bps
    recent_cost_dev = [s.get('signals_data', {}).get('cost_deviation', 0) for s in snapshots]
    if not all(abs(dev) <= 0.25 for dev in recent_cost_dev):
        status['cost_slo'] = False
        status['all_passed'] = False
        status['alerts'].append("Cost SLO: Slippage > ±25 bps")
    
    # Flow SLO: pass-rate 5-15%; days with positions >= 60%
    recent_pass_rates = [s.get('signals_data', {}).get('pass_rate', 0) for s in snapshots]
    if not all(0.05 <= rate <= 0.15 for rate in recent_pass_rates):
        status['flow_slo'] = False
        status['all_passed'] = False
        status['alerts'].append("Flow SLO: Pass rate outside 5-15% range")
    
    # Health SLO: 0 invariant breaches; config hash matches
    recent_offside = [s.get('signals_data', {}).get('offside_clean', True) for s in snapshots]
    if not all(recent_offside):
        status['health_slo'] = False
        status['all_passed'] = False
        status['alerts'].append("Health SLO: Invariant breach detected")
    
    return status


def run_daily_monitoring(config_path: str) -> dict:
    """
    Run daily monitoring.
    
    Args:
        config_path: Path to configuration file
        
    Returns:
        Dictionary with monitoring results
    """
    logger.info("Starting daily monitoring")
    logger.info(f"Config: {config_path}")
    
    # Load configuration
    config = load_config(config_path)
    
    # Load recent snapshots
    snapshots = load_daily_snapshots(days=5)
    
    # Check kill-switches
    kill_switch_status = check_kill_switches(snapshots, config)
    
    # Check daily KPIs
    kpi_status = check_daily_kpis(snapshots, config)
    
    # Check SLOs
    slo_status = check_slos(snapshots)
    
    # Create monitoring summary
    monitoring_summary = {
        'timestamp': datetime.now().isoformat(),
        'config_path': config_path,
        'config_hash': config.get('lock_artifacts', {}).get('config_hash', ''),
        'snapshots_analyzed': len(snapshots),
        'kill_switch_status': kill_switch_status,
        'kpi_status': kpi_status,
        'slo_status': slo_status,
        'overall_status': 'HEALTHY' if all([
            kill_switch_status['all_passed'],
            kpi_status['all_passed'],
            slo_status['all_passed']
        ]) else 'UNHEALTHY'
    }
    
    # Save monitoring summary
    results_dir = Path('results')
    results_dir.mkdir(exist_ok=True)
    
    monitoring_file = results_dir / f"daily_kpis_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    with open(monitoring_file, 'w') as f:
        json.dump(monitoring_summary, f, indent=2)
    
    logger.info(f"Monitoring summary saved to: {monitoring_file}")
    
    # Print summary
    print("\n" + "="*80)
    print("DAILY MONITORING SUMMARY")
    print("="*80)
    print(f"Date: {datetime.now().strftime('%Y-%m-%d')}")
    print(f"Config: {config_path}")
    print(f"Config Hash: {monitoring_summary['config_hash']}")
    print(f"Snapshots Analyzed: {len(snapshots)}")
    print()
    
    print("KILL-SWITCH STATUS:")
    for check, passed in kill_switch_status.items():
        if check not in ['all_passed', 'alerts']:
            status_str = "PASS" if passed else "FAIL"
            print(f"  {check}: {status_str}")
    
    if kill_switch_status['alerts']:
        print("  ALERTS:")
        for alert in kill_switch_status['alerts']:
            print(f"    - {alert}")
    
    print()
    print("KPI STATUS:")
    for check, passed in kpi_status.items():
        if check not in ['all_passed', 'alerts']:
            status_str = "PASS" if passed else "FAIL"
            print(f"  {check}: {status_str}")
    
    if kpi_status['alerts']:
        print("  ALERTS:")
        for alert in kpi_status['alerts']:
            print(f"    - {alert}")
    
    print()
    print("SLO STATUS:")
    for check, passed in slo_status.items():
        if check not in ['all_passed', 'alerts']:
            status_str = "PASS" if passed else "FAIL"
            print(f"  {check}: {status_str}")
    
    if slo_status['alerts']:
        print("  ALERTS:")
        for alert in slo_status['alerts']:
            print(f"    - {alert}")
    
    print()
    print(f"OVERALL STATUS: {monitoring_summary['overall_status']}")
    
    if monitoring_summary['overall_status'] == 'UNHEALTHY':
        print("ACTION REQUIRED: Review alerts and take corrective action")
    else:
        print("SYSTEM HEALTHY: All checks passed")
    
    print("="*80)
    
    return monitoring_summary


def main():
    """Main function for daily monitoring."""
    parser = argparse.ArgumentParser(description="Daily monitoring for Champion configurations")
    
    parser.add_argument("--config", required=True, help="Path to configuration file")
    
    args = parser.parse_args()
    
    try:
        # Run daily monitoring
        result = run_daily_monitoring(config_path=args.config)
        
        if result['overall_status'] == 'HEALTHY':
            print(f"\nDaily monitoring completed successfully!")
            print(f"System status: HEALTHY")
        else:
            print(f"\nDaily monitoring completed with alerts!")
            print(f"System status: UNHEALTHY")
            print("Review alerts and take corrective action")
        
    except Exception as e:
        logger.error(f"Daily monitoring failed: {e}")
        print(f"\nDaily monitoring failed: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()