#!/usr/bin/env python3
"""
Tomorrow AM Verification Script
===============================

5-minute loop for daily guardrail verification and trend analysis.
"""

import sys
sys.path.append('.')

import json
import csv
from pathlib import Path
from datetime import datetime, timedelta
from collections import Counter
import pandas as pd

def read_latest_guardrail_decision():
    """Read the latest guardrail decision JSON."""
    results_dir = Path("results")
    if not results_dir.exists():
        return None
    
    # Find latest guardrail decision file
    decision_files = list(results_dir.glob("guardrail_decision_*.json"))
    if not decision_files:
        return None
    
    latest_file = max(decision_files, key=lambda f: f.stat().st_mtime)
    
    try:
        with open(latest_file, 'r') as f:
            return json.load(f)
    except Exception as e:
        print(f"Error reading guardrail decision: {e}")
        return None

def analyze_guardrail_trends():
    """Analyze guardrail trends over last 10 trading days."""
    csv_file = Path("results/guardrail_reasons.csv")
    if not csv_file.exists():
        print("No guardrail reasons CSV found - starting fresh")
        return None
    
    try:
        df = pd.read_csv(csv_file)
        
        # Get last 10 trading days
        last_10 = df.tail(10)
        
        # Count decisions
        decision_counts = last_10['decision'].value_counts()
        total_days = len(last_10)
        
        print(f"\nGUARDRAIL TREND ANALYSIS (Last {total_days} days)")
        print("=" * 50)
        
        for decision in ['CONTINUE', 'MONITOR', 'PAUSE']:
            count = decision_counts.get(decision, 0)
            pct = (count / total_days) * 100
            print(f"{decision:8}: {count:2} days ({pct:5.1f}%)")
        
        # Check if we're hitting target mix
        continue_pct = (decision_counts.get('CONTINUE', 0) / total_days) * 100
        monitor_pct = (decision_counts.get('MONITOR', 0) / total_days) * 100
        pause_pct = (decision_counts.get('PAUSE', 0) / total_days) * 100
        
        print(f"\nTARGET MIX CHECK:")
        print(f"CONTINUE: {continue_pct:5.1f}% (target: 30-60%) {'[PASS]' if 30 <= continue_pct <= 60 else '[FAIL]'}")
        print(f"MONITOR:  {monitor_pct:5.1f}% (target: 30-50%) {'[PASS]' if 30 <= monitor_pct <= 50 else '[FAIL]'}")
        print(f"PAUSE:    {pause_pct:5.1f}% (target: 10-15%) {'[PASS]' if 10 <= pause_pct <= 15 else '[FAIL]'}")
        
        # Top warning reasons
        all_warnings = []
        for warnings_str in last_10['warnings_list'].dropna():
            if warnings_str:
                all_warnings.extend(warnings_str.split('; '))
        
        if all_warnings:
            warning_counts = Counter(all_warnings)
            print(f"\nTOP 3 WARNING REASONS:")
            for i, (reason, count) in enumerate(warning_counts.most_common(3), 1):
                print(f"  {i}. {reason}: {count} occurrences")
        
        return {
            'continue_pct': continue_pct,
            'monitor_pct': monitor_pct,
            'pause_pct': pause_pct,
            'total_days': total_days
        }
        
    except Exception as e:
        print(f"Error analyzing trends: {e}")
        return None

def check_candidates_sanity():
    """Check candidates file for sanity."""
    candidates_file = Path("results/next_day_candidates.csv")
    if not candidates_file.exists():
        print("No candidates file found")
        return False
    
    try:
        df = pd.read_csv(candidates_file)
        count = len(df)
        
        print(f"\nCANDIDATES SANITY CHECK:")
        print(f"Count: {count} names")
        
        if 3 <= count <= 9:
            print("[PASS] Count in expected range (3-9)")
            return True
        else:
            print("[FAIL] Count outside expected range")
            return False
            
    except Exception as e:
        print(f"Error reading candidates: {e}")
        return False

def interpret_decision(decision_data):
    """Interpret today's guardrail decision."""
    if not decision_data:
        print("No guardrail decision data available")
        return
    
    decision = decision_data.get('decision', 'UNKNOWN')
    reasons = decision_data.get('reasons', [])
    slo_ok = decision_data.get('slo_ok', {})
    
    print(f"\nTODAY'S GUARDRAIL DECISION: {decision}")
    print("=" * 40)
    
    if reasons:
        print("Reasons:")
        for reason in reasons:
            print(f"  - {reason}")
    else:
        print("No issues detected")
    
    if slo_ok:
        print(f"\nSLO STATUS:")
        for slo, ok in slo_ok.items():
            status = "[PASS]" if ok else "[FAIL]"
            print(f"  {slo:6}: {status}")
    
    # Interpretation guidance
    print(f"\nINTERPRETATION:")
    if decision == "CONTINUE":
        warn_count = sum(1 for r in reasons if r.startswith("WARN"))
        if warn_count <= 1:
            print("[PASS] Trade as usual - minimal warnings")
        else:
            print("[WARN] Unexpected CONTINUE with multiple warnings")
    elif decision == "MONITOR":
        vol_warn = any("vol out of band" in r for r in reasons)
        if vol_warn and len(reasons) == 1:
            print("[PASS] Accept - only vol slightly outside band")
        else:
            print("[WARN] Multiple issues - review warnings")
    elif decision == "PAUSE":
        fail_count = sum(1 for r in reasons if r.startswith("FAIL"))
        ir20d_fail = any("IR20D" in r for r in reasons if r.startswith("FAIL"))
        other_fails = fail_count - (1 if ir20d_fail else 0)
        
        if ir20d_fail and other_fails > 0:
            print("[PASS] Legitimate PAUSE - IR20D + other failure")
        elif ir20d_fail and other_fails == 0:
            print("[WARN] IR20D-only failure - should be MONITOR (debounced)")
        else:
            print("[PASS] Legitimate PAUSE - other failures")

def main():
    """Main verification loop."""
    print("GUARDRAIL VERIFICATION - TOMORROW AM")
    print("=" * 50)
    
    # 1. Read latest guardrail decision
    decision_data = read_latest_guardrail_decision()
    interpret_decision(decision_data)
    
    # 2. Check candidates sanity
    candidates_ok = check_candidates_sanity()
    
    # 3. Analyze trends
    trends = analyze_guardrail_trends()
    
    # 4. Summary
    print(f"\nSUMMARY:")
    print("=" * 20)
    
    if decision_data:
        decision = decision_data.get('decision', 'UNKNOWN')
        print(f"Today's Decision: {decision}")
    
    print(f"Candidates OK: {'[PASS]' if candidates_ok else '[FAIL]'}")
    
    if trends:
        continue_pct = trends['continue_pct']
        if 30 <= continue_pct <= 60:
            print("Trend Status: [PASS] Within target mix")
        else:
            print("Trend Status: [WARN] Outside target mix")
    
    print(f"\nNext Steps:")
    if decision_data and decision_data.get('decision') == 'PAUSE':
        print("1. Verify second RED flag (not just IR20D)")
        print("2. Run diagnostics bundle if legitimate")
    else:
        print("1. Proceed with normal trading")
        print("2. Monitor for any drift")

if __name__ == "__main__":
    main()
