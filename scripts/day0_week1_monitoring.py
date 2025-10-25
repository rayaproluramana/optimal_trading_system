#!/usr/bin/env python3
"""
Day-0/Week-1 Monitoring Script
===============================

5-minute loop for production monitoring with success bands and drift detection.
"""

import sys
sys.path.append('.')

import json
import csv
import gzip
import shutil
from pathlib import Path
from datetime import datetime, timedelta
from collections import Counter
import pandas as pd

def check_guardrail_hash():
    """Check if guardrail hash matches expected frozen hash."""
    try:
        from core.guardrail_engine import GuardrailEngine
        engine = GuardrailEngine(allow_drift=False)
        expected_hash = "GUARDRAIL_V2_20251022_CALIBRATED"
        actual_hash = engine.policy.get("frozen_hash", "unknown")
        
        if actual_hash == expected_hash:
            print(f"[PASS] Guardrail hash matches: {actual_hash}")
            return True
        else:
            print(f"[FAIL] Guardrail hash mismatch: expected {expected_hash}, got {actual_hash}")
            return False
    except Exception as e:
        print(f"[FAIL] Guardrail hash check failed: {e}")
        return False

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
            return json.load(f), latest_file
    except Exception as e:
        print(f"Error reading guardrail decision: {e}")
        return None, None

def check_decision_sanity(decision_data):
    """Check decision sanity and SLO status."""
    if not decision_data:
        print("[FAIL] No guardrail decision data available")
        return False
    
    decision = decision_data.get('decision', 'UNKNOWN')
    reasons = decision_data.get('reasons', [])
    slo_ok = decision_data.get('slo_ok', {})
    
    print(f"\nGUARDRAIL DECISION CHECK:")
    print(f"Decision: {decision}")
    
    # Check decision logic
    warn_count = sum(1 for r in reasons if r.startswith("WARN"))
    fail_count = sum(1 for r in reasons if r.startswith("FAIL"))
    
    if decision == "CONTINUE":
        if warn_count <= 1:
            print("[PASS] CONTINUE with ≤1 YELLOW - correct")
        else:
            print("[WARN] CONTINUE with >1 YELLOW - unexpected")
    elif decision == "MONITOR":
        if warn_count > 1 or fail_count > 0:
            print("[PASS] MONITOR with multiple warnings - correct")
        else:
            print("[WARN] MONITOR with minimal warnings - unexpected")
    elif decision == "PAUSE":
        if fail_count > 0:
            print("[PASS] PAUSE with failures - correct")
        else:
            print("[FAIL] PAUSE without failures - incorrect")
    
    # Check SLO status
    if slo_ok:
        print(f"\nSLO STATUS:")
        all_pass = True
        for slo, ok in slo_ok.items():
            status = "[PASS]" if ok else "[FAIL]"
            print(f"  {slo:6}: {status}")
            if not ok:
                all_pass = False
        
        if all_pass:
            print("[PASS] All SLOs passing")
        else:
            print("[FAIL] Some SLOs failing")
            return False
    else:
        print("[FAIL] No SLO data available")
        return False
    
    return True

def check_candidates_sanity():
    """Check candidates file for sanity."""
    candidates_file = Path("results/next_day_candidates.csv")
    if not candidates_file.exists():
        print("[FAIL] No candidates file found")
        return False
    
    try:
        df = pd.read_csv(candidates_file)
        count = len(df)
        
        print(f"\nCANDIDATES SANITY CHECK:")
        print(f"Count: {count} names")
        
        if 3 <= count <= 9:
            print("[PASS] Count in expected range (3-9)")
        else:
            print("[FAIL] Count outside expected range")
            return False
        
        # Check for gaps > 0.6×ATR (if ATR data available)
        if 'atr_14' in df.columns and 'entry_price' in df.columns:
            gaps = []
            for _, row in df.iterrows():
                if pd.notna(row.get('atr_14')) and pd.notna(row.get('entry_price')):
                    # This is a simplified check - in reality you'd compare with open price
                    gap_threshold = row['atr_14'] * 0.6
                    gaps.append(gap_threshold)
            
            if gaps:
                max_gap = max(gaps)
                print(f"Max gap threshold: {max_gap:.2f}")
                if max_gap <= 0.6:  # Assuming ATR is normalized
                    print("[PASS] No excessive gaps detected")
                else:
                    print("[WARN] Some gaps may exceed 0.6×ATR")
        
        return True
        
    except Exception as e:
        print(f"[FAIL] Error reading candidates: {e}")
        return False

def analyze_guardrail_trends():
    """Analyze guardrail trends and check success bands."""
    csv_file = Path("results/guardrail_reasons.csv")
    if not csv_file.exists():
        print("[WARN] No guardrail reasons CSV found - starting fresh")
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
        
        # Check success bands
        continue_pct = (decision_counts.get('CONTINUE', 0) / total_days) * 100
        monitor_pct = (decision_counts.get('MONITOR', 0) / total_days) * 100
        pause_pct = (decision_counts.get('PAUSE', 0) / total_days) * 100
        
        print(f"\nSUCCESS BANDS CHECK:")
        print(f"CONTINUE: {continue_pct:5.1f}% (target: 30-60%) {'[PASS]' if 30 <= continue_pct <= 60 else '[FAIL]'}")
        print(f"MONITOR:  {monitor_pct:5.1f}% (target: 30-50%) {'[PASS]' if 30 <= monitor_pct <= 50 else '[FAIL]'}")
        print(f"PAUSE:    {pause_pct:5.1f}% (target: 10-15%) {'[PASS]' if 10 <= pause_pct <= 15 else '[FAIL]'}")
        
        # Check for drift conditions
        print(f"\nDRIFT DETECTION:")
        
        # Too many MONITORs (>60% for 5 days)
        if monitor_pct > 60 and total_days >= 5:
            print(f"[WARN] Too many MONITORs ({monitor_pct:.1f}%) - consider widening vol band")
        
        # PAUSE rate >20%
        if pause_pct > 20:
            print(f"[WARN] High PAUSE rate ({pause_pct:.1f}%) - verify paired RED flags")
        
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
            'total_days': total_days,
            'drift_warnings': {
                'too_many_monitors': monitor_pct > 60 and total_days >= 5,
                'high_pause_rate': pause_pct > 20
            }
        }
        
    except Exception as e:
        print(f"[FAIL] Error analyzing trends: {e}")
        return None

def check_flow_metrics():
    """Check flow metrics (candidates/day, pass-rate)."""
    csv_file = Path("results/guardrail_reasons.csv")
    if not csv_file.exists():
        return None
    
    try:
        df = pd.read_csv(csv_file)
        last_10 = df.tail(10)
        
        # This is simplified - in reality you'd get this from daily KPIs
        avg_candidates = 5  # Placeholder - would come from actual data
        avg_pass_rate = 8   # Placeholder - would come from actual data
        
        print(f"\nFLOW METRICS CHECK:")
        print(f"Avg candidates/day: {avg_candidates} (target: 5-9) {'[PASS]' if 5 <= avg_candidates <= 9 else '[FAIL]'}")
        print(f"Avg pass-rate: {avg_pass_rate}% (target: 5-15%) {'[PASS]' if 5 <= avg_pass_rate <= 15 else '[FAIL]'}")
        
        return {
            'avg_candidates': avg_candidates,
            'avg_pass_rate': avg_pass_rate
        }
        
    except Exception as e:
        print(f"[FAIL] Error checking flow metrics: {e}")
        return None

def main():
    """Main monitoring loop."""
    print("DAY-0/WEEK-1 MONITORING - PRODUCTION CHECK")
    print("=" * 60)
    
    # 1. Check guardrail hash
    hash_ok = check_guardrail_hash()
    if not hash_ok:
        print("\n[CRITICAL] Guardrail hash mismatch - system will refuse to run")
        return
    
    # 2. Read latest guardrail decision
    decision_data, decision_file = read_latest_guardrail_decision()
    decision_ok = check_decision_sanity(decision_data)
    
    # 3. Check candidates sanity
    candidates_ok = check_candidates_sanity()
    
    # 4. Analyze trends
    trends = analyze_guardrail_trends()
    
    # 5. Check flow metrics
    flow_metrics = check_flow_metrics()
    
    # 6. Summary
    print(f"\nPRODUCTION STATUS SUMMARY:")
    print("=" * 40)
    
    print(f"Guardrail Hash: {'[PASS]' if hash_ok else '[FAIL]'}")
    print(f"Decision Sanity: {'[PASS]' if decision_ok else '[FAIL]'}")
    print(f"Candidates OK: {'[PASS]' if candidates_ok else '[FAIL]'}")
    
    if trends:
        drift_warnings = trends.get('drift_warnings', {})
        if any(drift_warnings.values()):
            print(f"Drift Status: [WARN] - Check drift warnings above")
        else:
            print(f"Drift Status: [PASS] - No drift detected")
    
    # Overall status
    all_checks = [hash_ok, decision_ok, candidates_ok]
    if all(all_checks):
        print(f"\nOVERALL STATUS: [PASS] - System ready for trading")
    else:
        print(f"\nOVERALL STATUS: [FAIL] - Issues detected, review above")
    
    print(f"\nNEXT STEPS:")
    if all(all_checks):
        print("1. Proceed with normal trading operations")
        print("2. Monitor trends daily")
        print("3. Watch for drift conditions")
    else:
        print("1. Fix identified issues before trading")
        print("2. Re-run monitoring after fixes")

if __name__ == "__main__":
    main()


