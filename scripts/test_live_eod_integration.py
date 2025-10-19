#!/usr/bin/env python3
"""
Live EOD Feed Integration Test
Comprehensive test of the live EOD feed pipeline
"""

import subprocess
import sys
import time
from pathlib import Path
from datetime import datetime

def run_command(cmd, description):
    """Run a command and return success status."""
    print(f"\n{'='*60}")
    print(f"TESTING: {description}")
    print(f"COMMAND: {cmd}")
    print('='*60)
    
    try:
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=60)
        
        if result.returncode == 0:
            print(f"SUCCESS: {description}")
            if result.stdout:
                print("STDOUT:")
                print(result.stdout)
        else:
            print(f"FAILED: {description}")
            if result.stderr:
                print("STDERR:")
                print(result.stderr)
            return False
            
    except subprocess.TimeoutExpired:
        print(f"TIMEOUT: {description}")
        return False
    except Exception as e:
        print(f"ERROR: {description} - {e}")
        return False
    
    return True

def main():
    """Run comprehensive test of live EOD feed integration."""
    print("LIVE EOD FEED INTEGRATION TEST")
    print("="*60)
    
    test_date = "2023-12-01"
    config_file = "config/production_config.yaml"
    
    # Test results
    tests = []
    
    # Test 1: Smoke Test
    cmd1 = f"python scripts/live_feed_smoke.py --config {config_file} --date {test_date}"
    success1 = run_command(cmd1, "Live Feed Smoke Test")
    tests.append(("Smoke Test", success1))
    
    # Test 2: EOD Ingest
    cmd2 = f"python scripts/ingest_eod_live.py --config {config_file} --date {test_date}"
    success2 = run_command(cmd2, "EOD Data Ingestion")
    tests.append(("EOD Ingest", success2))
    
    # Test 3: Daily Operations
    cmd3 = f"python scripts/live_daily_operations.py --config {config_file} --date {test_date}"
    success3 = run_command(cmd3, "Daily Operations")
    tests.append(("Daily Operations", success3))
    
    # Test 4: EOD Checklist
    cmd4 = f"python scripts/live_eod_checklist.py --config {config_file} --date {test_date}"
    success4 = run_command(cmd4, "EOD Checklist")
    tests.append(("EOD Checklist", success4))
    
    # Test 5: Verify Artifacts
    print(f"\n{'='*60}")
    print("VERIFYING ARTIFACTS")
    print('='*60)
    
    artifacts = [
        f"data/live_eod/bars_eod/{test_date}/bars_{test_date}.parquet",
        f"data/live_eod/bars_eod/{test_date}/data_fingerprint.json",
        "results/next_day_candidates.csv",
        "results/daily_snapshot_*.json",
        "results/eod_checklist_*.json"
    ]
    
    artifact_tests = []
    for artifact in artifacts:
        if "*" in artifact:
            # Check if any files match the pattern
            pattern_path = Path(artifact)
            parent_dir = pattern_path.parent
            pattern = pattern_path.name
            matches = list(parent_dir.glob(pattern))
            exists = len(matches) > 0
            artifact_name = artifact
        else:
            exists = Path(artifact).exists()
            artifact_name = artifact
        
        if exists:
            print(f"PASS {artifact_name} - EXISTS")
        else:
            print(f"FAIL {artifact_name} - MISSING")
        
        artifact_tests.append((artifact_name, exists))
    
    # Summary
    print(f"\n{'='*60}")
    print("TEST SUMMARY")
    print('='*60)
    
    all_tests = tests + artifact_tests
    passed = sum(1 for _, success in all_tests if success)
    total = len(all_tests)
    
    print(f"Tests Passed: {passed}/{total}")
    print(f"Success Rate: {passed/total*100:.1f}%")
    
    print("\nDetailed Results:")
    for test_name, success in all_tests:
        status = "PASS" if success else "FAIL"
        print(f"  {test_name}: {status}")
    
    if passed == total:
        print(f"\nALL TESTS PASSED! Live EOD feed integration is ready.")
        return 0
    else:
        print(f"\n{total-passed} TESTS FAILED. Review the issues above.")
        return 1

if __name__ == "__main__":
    sys.exit(main())
