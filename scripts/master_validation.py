#!/usr/bin/env python3
"""
Master Validation Script - Runs all validation tests in sequence
Proves the regime fixes work everywhere, not just Q4
"""
import pandas as pd
import numpy as np
import argparse
import os
import json
import subprocess
import sys
from datetime import datetime

def run_validation_test(test_name: str, script_path: str, args: list) -> dict:
    """Run a single validation test."""
    print(f"\n{'='*60}")
    print(f"🧪 RUNNING {test_name.upper()}")
    print(f"{'='*60}")
    
    try:
        # Run the test script
        cmd = [sys.executable, script_path] + args
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
        
        if result.returncode == 0:
            print(f"✅ {test_name} completed successfully")
            print(result.stdout)
            return {'status': 'success', 'output': result.stdout, 'error': None}
        else:
            print(f"❌ {test_name} failed")
            print(f"Error: {result.stderr}")
            return {'status': 'failed', 'output': result.stdout, 'error': result.stderr}
    
    except subprocess.TimeoutExpired:
        print(f"⏰ {test_name} timed out")
        return {'status': 'timeout', 'output': None, 'error': 'Timeout'}
    except Exception as e:
        print(f"💥 {test_name} crashed: {str(e)}")
        return {'status': 'crashed', 'output': None, 'error': str(e)}

def run_comprehensive_validation(csv_path: str, results_dir: str = "results") -> dict:
    """Run comprehensive validation suite."""
    print("🚀 STARTING COMPREHENSIVE VALIDATION SUITE")
    print(f"CSV: {csv_path}")
    print(f"Results directory: {results_dir}")
    
    # Ensure results directory exists
    os.makedirs(results_dir, exist_ok=True)
    
    validation_results = {}
    
    # Test 1: Q3 Recheck (BLOCKER)
    print("\n🔴 TEST 1: Q3 RECHECK (BLOCKER)")
    q3_result = run_validation_test(
        "Q3 Recheck",
        "scripts/q3_recheck_validation.py",
        ["--csv", csv_path, "--output", os.path.join(results_dir, "q3_validation_results.json")]
    )
    validation_results['q3'] = q3_result
    
    if q3_result['status'] != 'success':
        print("\n❌ Q3 VALIDATION FAILED - STOPPING VALIDATION SUITE")
        return validation_results
    
    # Test 2: All-Quarters Sweep
    print("\n🟡 TEST 2: ALL-QUARTERS SWEEP")
    all_quarters_result = run_validation_test(
        "All-Quarters Sweep",
        "scripts/all_quarters_sweep_validation.py",
        ["--csv", csv_path, "--output", os.path.join(results_dir, "all_quarters_validation_results.json")]
    )
    validation_results['all_quarters'] = all_quarters_result
    
    if all_quarters_result['status'] != 'success':
        print("\n❌ ALL-QUARTERS VALIDATION FAILED - STOPPING VALIDATION SUITE")
        return validation_results
    
    # Test 3: Regime Quality Checks
    print("\n🟢 TEST 3: REGIME QUALITY CHECKS")
    regime_quality_result = run_validation_test(
        "Regime Quality Checks",
        "scripts/regime_quality_validation.py",
        ["--csv", csv_path, "--output", os.path.join(results_dir, "regime_quality_validation_results.json")]
    )
    validation_results['regime_quality'] = regime_quality_result
    
    if regime_quality_result['status'] != 'success':
        print("\n❌ REGIME QUALITY VALIDATION FAILED - STOPPING VALIDATION SUITE")
        return validation_results
    
    # Test 4: Stress Policy Proof (placeholder)
    print("\n🔵 TEST 4: STRESS POLICY PROOF")
    stress_policy_result = run_validation_test(
        "Stress Policy Proof",
        "scripts/stress_policy_validation.py",
        ["--csv", csv_path, "--output", os.path.join(results_dir, "stress_policy_validation_results.json")]
    )
    validation_results['stress_policy'] = stress_policy_result
    
    # Test 5: Overfitting Controls (placeholder)
    print("\n🟣 TEST 5: OVERFITTING CONTROLS")
    overfitting_result = run_validation_test(
        "Overfitting Controls",
        "scripts/overfitting_validation.py",
        ["--csv", csv_path, "--output", os.path.join(results_dir, "overfitting_validation_results.json")]
    )
    validation_results['overfitting'] = overfitting_result
    
    # Test 6: Go/No-Go Rubric
    print("\n🎯 TEST 6: GO/NO-GO RUBRIC")
    go_nogo_result = run_validation_test(
        "Go/No-Go Rubric",
        "scripts/go_nogo_rubric.py",
        ["--results-dir", results_dir, "--output", os.path.join(results_dir, "go_nogo_decision.json")]
    )
    validation_results['go_nogo'] = go_nogo_result
    
    return validation_results

def generate_validation_summary(validation_results: dict) -> dict:
    """Generate validation summary."""
    print(f"\n{'='*60}")
    print("📊 VALIDATION SUMMARY")
    print(f"{'='*60}")
    
    summary = {
        'timestamp': datetime.now().isoformat(),
        'total_tests': len(validation_results),
        'passed_tests': 0,
        'failed_tests': 0,
        'test_results': {}
    }
    
    for test_name, result in validation_results.items():
        status = result['status']
        summary['test_results'][test_name] = status
        
        if status == 'success':
            summary['passed_tests'] += 1
            print(f"✅ {test_name}: PASSED")
        else:
            summary['failed_tests'] += 1
            print(f"❌ {test_name}: FAILED ({status})")
    
    print(f"\n📈 OVERALL RESULTS:")
    print(f"Passed: {summary['passed_tests']}/{summary['total_tests']}")
    print(f"Failed: {summary['failed_tests']}/{summary['total_tests']}")
    
    # Overall decision
    if summary['failed_tests'] == 0:
        print("\n🎉 ALL VALIDATIONS PASSED!")
        print("Ready for micro-canary deployment.")
        summary['overall_decision'] = 'GO'
    else:
        print("\n❌ VALIDATIONS FAILED!")
        print("Must fix failed tests before deployment.")
        summary['overall_decision'] = 'NO-GO'
    
    return summary

def main():
    parser = argparse.ArgumentParser(description="Master Validation Script - Runs all validation tests in sequence")
    parser.add_argument("--csv", default="results/daily_backtest_data_20251024_061520.csv", help="Path to daily backtest CSV")
    parser.add_argument("--results-dir", default="results", help="Results directory")
    parser.add_argument("--output", default="results/validation_summary.json", help="Output file for summary")
    args = parser.parse_args()
    
    print("🎯 MASTER VALIDATION SCRIPT")
    print(f"CSV: {args.csv}")
    print(f"Results directory: {args.results_dir}")
    print(f"Output: {args.output}")
    
    # Check if CSV exists
    if not os.path.exists(args.csv):
        print(f"❌ CSV file not found: {args.csv}")
        print("Please run the backtest first to generate the daily CSV.")
        return
    
    # Run comprehensive validation
    validation_results = run_comprehensive_validation(args.csv, args.results_dir)
    
    # Generate summary
    summary = generate_validation_summary(validation_results)
    
    # Save summary
    with open(args.output, 'w') as f:
        json.dump(summary, f, indent=2, default=str)
    
    print(f"\nSummary saved to: {args.output}")
    
    # Final verdict
    if summary['overall_decision'] == 'GO':
        print("\n🚀 DEPLOYMENT APPROVED!")
        print("All validation gates passed. Proceed with micro-canary deployment.")
    else:
        print("\n🛑 DEPLOYMENT BLOCKED!")
        print("Fix failed validations before proceeding.")

if __name__ == "__main__":
    main()

