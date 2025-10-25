#!/usr/bin/env python3
"""
Tomorrow AM Runbook
===================

Complete runbook for tomorrow morning's daily operations.
Includes preflight checks, daily ops, and monitoring.
"""

import argparse
import pandas as pd
import numpy as np
import logging
import sys
import json
import subprocess
import glob
from pathlib import Path
from datetime import datetime, date

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def run_preflight_checks() -> bool:
    """
    Run preflight checks with hard stops.
    
    Returns:
        True if all checks pass, False otherwise
    """
    logger.info("Running preflight checks...")
    
    try:
        result = subprocess.run([
            "python", "scripts/preflight_checks.py",
            "--data-path", "data/eod_prices.parquet"
        ], capture_output=True, text=True, timeout=60)
        
        if result.returncode == 0:
            logger.info("Preflight checks PASSED")
            return True
        else:
            logger.error(f"Preflight checks FAILED: {result.stderr}")
            return False
            
    except subprocess.TimeoutExpired:
        logger.error("Preflight checks timed out")
        return False
    except Exception as e:
        logger.error(f"Preflight checks error: {e}")
        return False


def run_daily_operations(config_path: str) -> bool:
    """
    Run daily operations.
    
    Args:
        config_path: Path to configuration file
        
    Returns:
        True if operations succeed, False otherwise
    """
    logger.info("Running daily operations...")
    
    try:
        result = subprocess.run([
            "python", "scripts/run_operations.py",
            "--config", config_path
        ], capture_output=True, text=True, timeout=300)
        
        if result.returncode == 0:
            logger.info("Daily operations completed successfully")
            return True
        else:
            logger.error(f"Daily operations failed: {result.stderr}")
            return False
            
    except subprocess.TimeoutExpired:
        logger.error("Daily operations timed out")
        return False
    except Exception as e:
        logger.error(f"Daily operations error: {e}")
        return False


def run_daily_monitoring(config_path: str) -> bool:
    """
    Run daily monitoring.
    
    Args:
        config_path: Path to configuration file
        
    Returns:
        True if monitoring succeeds, False otherwise
    """
    logger.info("Running daily monitoring...")
    
    try:
        result = subprocess.run([
            "python", "scripts/daily_monitoring.py",
            "--config", config_path
        ], capture_output=True, text=True, timeout=180)
        
        if result.returncode == 0:
            logger.info("Daily monitoring completed successfully")
            return True
        else:
            logger.error(f"Daily monitoring failed: {result.stderr}")
            return False
            
    except subprocess.TimeoutExpired:
        logger.error("Daily monitoring timed out")
        return False
    except Exception as e:
        logger.error(f"Daily monitoring error: {e}")
        return False


def check_tomorrow_results() -> dict:
    """
    Check tomorrow's results against expected outcomes.
    
    Returns:
        Dictionary with results check
    """
    results_dir = Path('results')
    
    # Check for latest candidate file
    candidate_files = sorted(glob.glob(str(results_dir / "next_day_candidates_*.csv")), reverse=True)
    
    if not candidate_files:
        return {
            'status': 'NO_CANDIDATES',
            'candidates_count': 0,
            'message': 'No candidate files found'
        }
    
    try:
        candidates_df = pd.read_csv(candidate_files[0])
        candidates_count = len(candidates_df)
        
        # Check against expected range
        if 5 <= candidates_count <= 9:
            status = 'GOOD'
            message = f'Candidates in target range: {candidates_count}'
        elif candidates_count < 5:
            status = 'LOW'
            message = f'Candidates below target: {candidates_count} (min: 5)'
        else:
            status = 'HIGH'
            message = f'Candidates above target: {candidates_count} (max: 9)'
        
        return {
            'status': status,
            'candidates_count': candidates_count,
            'message': message,
            'candidate_file': candidate_files[0]
        }
        
    except Exception as e:
        return {
            'status': 'ERROR',
            'candidates_count': 0,
            'message': f'Error reading candidates: {e}'
        }


def generate_heartbeat(config_path: str) -> dict:
    """
    Generate one-line heartbeat status.
    
    Args:
        config_path: Path to configuration file
        
    Returns:
        Dictionary with heartbeat status
    """
    # Check preflight status
    preflight_ok = True  # Would check actual preflight results
    
    # Check candidates
    candidates_check = check_tomorrow_results()
    
    # Determine overall status
    if preflight_ok and candidates_check['status'] == 'GOOD':
        overall_status = 'GREEN'
    elif preflight_ok and candidates_check['status'] in ['LOW', 'HIGH']:
        overall_status = 'YELLOW'
    else:
        overall_status = 'RED'
    
    # Get latest date (simulated)
    latest_date = date.today()
    
    heartbeat = {
        'timestamp': datetime.now().isoformat(),
        'status': overall_status,
        'latest_date': latest_date.strftime('%Y-%m-%d'),
        'candidates': candidates_check['candidates_count'],
        'preflight_ok': preflight_ok,
        'message': candidates_check['message']
    }
    
    # Print heartbeat
    print(f"\nHEARTBEAT: {overall_status} | {latest_date} | Candidates: {candidates_check['candidates_count']}")
    
    return heartbeat


def run_tomorrow_runbook(config_path: str, skip_preflight: bool = False) -> dict:
    """
    Run complete tomorrow AM runbook.
    
    Args:
        config_path: Path to configuration file
        skip_preflight: Whether to skip preflight checks
        
    Returns:
        Dictionary with runbook results
    """
    logger.info("Starting tomorrow AM runbook")
    logger.info(f"Config: {config_path}")
    logger.info(f"Skip Preflight: {skip_preflight}")
    
    runbook_results = {
        'timestamp': datetime.now().isoformat(),
        'config_path': config_path,
        'steps_completed': [],
        'steps_failed': [],
        'overall_success': False
    }
    
    # Step 1: Preflight Checks (unless skipped)
    if not skip_preflight:
        logger.info("Step 1: Running preflight checks...")
        if run_preflight_checks():
            runbook_results['steps_completed'].append('preflight_checks')
            logger.info("Step 1: PASSED - Preflight checks")
        else:
            runbook_results['steps_failed'].append('preflight_checks')
            logger.error("Step 1: FAILED - Preflight checks")
            print("\nHARD STOP: Preflight checks failed")
            print("DO NOT PROCEED - Fix data freshness issues")
            return runbook_results
    else:
        logger.info("Step 1: SKIPPED - Preflight checks")
        runbook_results['steps_completed'].append('preflight_checks_skipped')
    
    # Step 2: Daily Operations
    logger.info("Step 2: Running daily operations...")
    if run_daily_operations(config_path):
        runbook_results['steps_completed'].append('daily_operations')
        logger.info("Step 2: PASSED - Daily operations")
    else:
        runbook_results['steps_failed'].append('daily_operations')
        logger.error("Step 2: FAILED - Daily operations")
        print("\nERROR: Daily operations failed")
        return runbook_results
    
    # Step 3: Daily Monitoring
    logger.info("Step 3: Running daily monitoring...")
    if run_daily_monitoring(config_path):
        runbook_results['steps_completed'].append('daily_monitoring')
        logger.info("Step 3: PASSED - Daily monitoring")
    else:
        runbook_results['steps_failed'].append('daily_monitoring')
        logger.error("Step 3: FAILED - Daily monitoring")
        print("\nWARNING: Daily monitoring failed")
    
    # Step 4: Check Results
    logger.info("Step 4: Checking tomorrow's results...")
    candidates_check = check_tomorrow_results()
    
    if candidates_check['status'] == 'GOOD':
        runbook_results['steps_completed'].append('results_check')
        logger.info("Step 4: PASSED - Results check")
    else:
        runbook_results['steps_failed'].append('results_check')
        logger.warning(f"Step 4: WARNING - Results check: {candidates_check['message']}")
    
    # Step 5: Generate Heartbeat
    logger.info("Step 5: Generating heartbeat...")
    heartbeat = generate_heartbeat(config_path)
    runbook_results['heartbeat'] = heartbeat
    runbook_results['steps_completed'].append('heartbeat')
    
    # Determine overall success
    runbook_results['overall_success'] = len(runbook_results['steps_failed']) == 0
    
    # Save runbook results
    results_dir = Path('results')
    results_dir.mkdir(exist_ok=True)
    
    runbook_file = results_dir / f"tomorrow_runbook_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    
    with open(runbook_file, 'w', encoding='utf-8') as f:
        json.dump(runbook_results, f, indent=2, ensure_ascii=True)
    
    logger.info(f"Runbook results saved: {runbook_file}")
    
    # Print runbook summary
    print("\n" + "="*80)
    print("TOMORROW AM RUNBOOK SUMMARY")
    print("="*80)
    print(f"Date: {datetime.now().strftime('%Y-%m-%d')}")
    print(f"Config: {config_path}")
    print(f"Overall Success: {runbook_results['overall_success']}")
    print()
    
    print("STEPS COMPLETED:")
    for step in runbook_results['steps_completed']:
        print(f"  ✓ {step}")
    
    if runbook_results['steps_failed']:
        print()
        print("STEPS FAILED:")
        for step in runbook_results['steps_failed']:
            print(f"  ✗ {step}")
    
    print()
    print("EXPECTED OUTCOME:")
    print("  Candidates: 5-9")
    print("  Pass-rate: 5-15% (>=10% on trend days)")
    print("  Scale util.: 0.90-1.15")
    print("  IR20D: >= 0")
    print("  Realized vol: 10-15%")
    print("  OFFSIDE/Gross: clean / <=1.0")
    
    print()
    if runbook_results['overall_success']:
        print("RUNBOOK: SUCCESS")
        print("All steps completed successfully")
    else:
        print("RUNBOOK: PARTIAL SUCCESS")
        print("Some steps failed - review and retry")
    
    print("="*80)
    
    return runbook_results


def main():
    """Main function for tomorrow runbook."""
    parser = argparse.ArgumentParser(description="Tomorrow AM runbook for daily operations")
    
    parser.add_argument("--config", required=True, help="Path to configuration file")
    parser.add_argument("--skip-preflight", action="store_true", 
                       help="Skip preflight checks (use with caution)")
    
    args = parser.parse_args()
    
    try:
        # Run tomorrow runbook
        result = run_tomorrow_runbook(
            config_path=args.config,
            skip_preflight=args.skip_preflight
        )
        
        if result['overall_success']:
            print(f"\nTomorrow runbook completed successfully!")
            print("All steps passed - ready for trading")
        else:
            print(f"\nTomorrow runbook completed with issues!")
            print(f"Failed steps: {len(result['steps_failed'])}")
            print("Review failed steps and retry")
            sys.exit(1)
        
    except Exception as e:
        logger.error(f"Tomorrow runbook failed: {e}")
        print(f"\nTomorrow runbook failed: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
