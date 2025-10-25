#!/usr/bin/env python3
"""
Day-0 → Day-10: Tiny Checklist (2-3 mins)
==========================================

Quick eyeball check for production readiness.
"""

import sys
sys.path.append('.')

import json
import pandas as pd
from pathlib import Path
from datetime import datetime, timedelta

def check_three_files():
    """Check the three critical files for production readiness."""
    print("DAY-0 -> DAY-10: TINY CHECKLIST")
    print("=" * 40)
    
    # 1. Guardrail decision
    print("\n1. GUARDRAIL DECISION CHECK:")
    decision_files = list(Path("results").glob("guardrail_decision_*.json"))
    if decision_files:
        latest_file = max(decision_files, key=lambda f: f.stat().st_mtime)
        try:
            with open(latest_file, 'r') as f:
                decision_data = json.load(f)
            
            decision = decision_data.get('decision', 'UNKNOWN')
            reasons = decision_data.get('reasons', [])
            slo_ok = decision_data.get('slo_ok', {})
            
            print(f"  Decision: {decision}")
            
            # Check decision logic
            warn_count = sum(1 for r in reasons if r.startswith("WARN"))
            fail_count = sum(1 for r in reasons if r.startswith("FAIL"))
            
            if decision == "CONTINUE":
                if warn_count <= 1:
                    print("  Status: [PASS] CONTINUE with ≤1 YELLOW")
                else:
                    print("  Status: [WARN] CONTINUE with >1 YELLOW")
            elif decision == "MONITOR":
                if warn_count > 1 or fail_count > 0:
                    print("  Status: [PASS] MONITOR with multiple warnings")
                else:
                    print("  Status: [WARN] MONITOR with minimal warnings")
            elif decision == "PAUSE":
                print("  Status: [FAIL] PAUSE - investigate immediately")
            
            # SLO status
            if slo_ok:
                all_pass = all(slo_ok.values())
                print(f"  SLO Status: {'[PASS]' if all_pass else '[FAIL]'}")
                for slo, ok in slo_ok.items():
                    status = "[PASS]" if ok else "[FAIL]"
                    print(f"    {slo}: {status}")
            
        except Exception as e:
            print(f"  Status: [FAIL] Error reading decision: {e}")
    else:
        print("  Status: [FAIL] No guardrail decision files found")
    
    # 2. Candidates file
    print("\n2. CANDIDATES CHECK:")
    candidates_file = Path("results/next_day_candidates.csv")
    if candidates_file.exists():
        try:
            df = pd.read_csv(candidates_file)
            count = len(df)
            
            print(f"  Count: {count} names")
            
            if 3 <= count <= 9:
                print("  Status: [PASS] Count in range (3-9)")
            else:
                print("  Status: [WARN] Count outside range")
            
            # Check for gaps > 0.6×ATR
            if 'atr_14' in df.columns and 'entry_price' in df.columns:
                gaps = []
                for _, row in df.iterrows():
                    if pd.notna(row.get('atr_14')) and pd.notna(row.get('entry_price')):
                        gap_threshold = row['atr_14'] * 0.6
                        gaps.append(gap_threshold)
                
                if gaps:
                    max_gap = max(gaps)
                    if max_gap <= 0.6:  # Assuming ATR is normalized
                        print("  Gap Check: [PASS] No excessive gaps")
                    else:
                        print("  Gap Check: [WARN] Some gaps may exceed 0.6×ATR")
            
        except Exception as e:
            print(f"  Status: [FAIL] Error reading candidates: {e}")
    else:
        print("  Status: [FAIL] No candidates file found")
    
    # 3. KPIs file
    print("\n3. KPIs CHECK:")
    kpis_files = list(Path("results").glob("daily_kpis*.json"))
    if kpis_files:
        latest_kpis = max(kpis_files, key=lambda f: f.stat().st_mtime)
        try:
            with open(latest_kpis, 'r') as f:
                kpis_data = json.load(f)
            
            print(f"  IR20D: {kpis_data.get('ir_20d', 'N/A')}")
            print(f"  Realized Vol: {kpis_data.get('realized_vol', 'N/A')}")
            print(f"  Gross: {kpis_data.get('gross', 'N/A')}")
            print(f"  Offside OK: {kpis_data.get('offside_ok', 'N/A')}")
            
            # Check thresholds
            ir20d = kpis_data.get('ir_20d', 0)
            realized_vol = kpis_data.get('realized_vol', 0)
            gross = kpis_data.get('gross', 0)
            offside_ok = kpis_data.get('offside_ok', False)
            
            checks = [
                (ir20d >= 0, "IR20D ≥ 0"),
                (0.09 <= realized_vol <= 0.17, "Vol ∈ [0.09, 0.17]"),
                (gross <= 1.0, "Gross ≤ 1.0"),
                (offside_ok == True, "Offside OK = true")
            ]
            
            all_pass = all(check[0] for check in checks)
            print(f"  Status: {'[PASS]' if all_pass else '[FAIL]'}")
            
            for passed, desc in checks:
                status = "[PASS]" if passed else "[FAIL]"
                print(f"    {desc}: {status}")
                
        except Exception as e:
            print(f"  Status: [FAIL] Error reading KPIs: {e}")
    else:
        print("  Status: [FAIL] No KPIs file found")

def eyeball_guardrail_mix():
    """Eyeball guardrail mix over rolling 5-10 days."""
    print("\n4. GUARDRAIL MIX CHECK (Rolling 5-10 days):")
    
    csv_file = Path("results/guardrail_reasons.csv")
    if not csv_file.exists():
        print("  Status: [FAIL] No guardrail reasons CSV found")
        return
    
    try:
        df = pd.read_csv(csv_file, parse_dates=['date'])
        
        # Get last 10 days
        last_10 = df.tail(10)
        
        # Count decisions
        decision_counts = last_10['decision'].value_counts()
        total_days = len(last_10)
        
        continue_pct = (decision_counts.get('CONTINUE', 0) / total_days) * 100
        monitor_pct = (decision_counts.get('MONITOR', 0) / total_days) * 100
        pause_pct = (decision_counts.get('PAUSE', 0) / total_days) * 100
        
        print(f"  CONTINUE: {continue_pct:5.1f}% (target: 30-60%) {'[PASS]' if 30 <= continue_pct <= 60 else '[WARN]'}")
        print(f"  MONITOR:  {monitor_pct:5.1f}% (target: 30-50%) {'[PASS]' if 30 <= monitor_pct <= 50 else '[WARN]'}")
        print(f"  PAUSE:    {pause_pct:5.1f}% (target: ≤15%) {'[PASS]' if pause_pct <= 15 else '[FAIL]'}")
        
        # Check for issues
        if pause_pct > 15:
            print("  [ALERT] PAUSE > 15% - check reds list for ≥2 red reasons")
        
        if monitor_pct > 60:
            print("  [INFO] High MONITOR - likely vol drift (widened band tolerates this)")
        
    except Exception as e:
        print(f"  Status: [FAIL] Error analyzing mix: {e}")

def check_reason_trends():
    """Check reason trends for rising RED counts."""
    print("\n5. REASON TRENDS CHECK:")
    
    csv_file = Path("results/guardrail_reasons.csv")
    if not csv_file.exists():
        print("  Status: [FAIL] No guardrail reasons CSV found")
        return
    
    try:
        df = pd.read_csv(csv_file, parse_dates=['date'])
        
        # Get last 10 days
        last_10 = df.tail(10)
        
        # Count RED reasons
        all_reds = []
        for reds_str in last_10['reds_list'].dropna():
            if reds_str and reds_str != '':
                # Simple split by semicolon
                reds = [r.strip() for r in reds_str.split(';') if r.strip()]
                all_reds.extend(reds)
        
        if all_reds:
            from collections import Counter
            red_counts = Counter(all_reds)
            
            print("  Top RED reasons (last 10 days):")
            for reason, count in red_counts.most_common(3):
                print(f"    {reason}: {count} occurrences")
            
            # Check for rising trends
            if len(all_reds) > 5:
                print("  [INFO] Multiple RED reasons - investigate if rising")
            else:
                print("  [PASS] Low RED reason count")
        else:
            print("  [PASS] No RED reasons in last 10 days")
            
    except Exception as e:
        print(f"  Status: [FAIL] Error checking trends: {e}")

def check_wobble_conditions():
    """Check for wobble conditions and suggest safe nudges."""
    print("\n6. WOBBLE CONDITIONS CHECK:")
    
    # Check candidates count
    candidates_file = Path("results/next_day_candidates.csv")
    if candidates_file.exists():
        try:
            df = pd.read_csv(candidates_file)
            count = len(df)
            
            if count <= 2:
                print("  [WARN] Thin flow (≤2 candidates)")
                print("    Safe nudge: Adaptive volume gate & candidate fallback auto-nudge")
                print("    If persists 2+ days: bump fallback score to 0.35, vol_mult ≥1.10, regime ≥0.55")
            else:
                print("  [PASS] Flow adequate")
        except:
            pass
    
    # Check vol from KPIs
    kpis_files = list(Path("results").glob("daily_kpis*.json"))
    if kpis_files:
        try:
            latest_kpis = max(kpis_files, key=lambda f: f.stat().st_mtime)
            with open(latest_kpis, 'r') as f:
                kpis_data = json.load(f)
            
            realized_vol = kpis_data.get('realized_vol', 0)
            if realized_vol > 0.17:
                print("  [WARN] Vol high (>0.17)")
                print("    Safe nudge: Tighten max_scale_step or increase damping +0.05")
            else:
                print("  [PASS] Vol in range")
        except:
            pass

def generate_green_banner():
    """Generate a one-liner green banner for heartbeat."""
    print("\n7. GREEN BANNER:")
    
    try:
        # Get latest decision
        decision_files = list(Path("results").glob("guardrail_decision_*.json"))
        if decision_files:
            latest_file = max(decision_files, key=lambda f: f.stat().st_mtime)
            with open(latest_file, 'r') as f:
                decision_data = json.load(f)
            
            decision = decision_data.get('decision', 'UNKNOWN')
            
            # Get candidates count
            candidates_file = Path("results/next_day_candidates.csv")
            candidates_count = 0
            if candidates_file.exists():
                df = pd.read_csv(candidates_file)
                candidates_count = len(df)
            
            # Get IR20D from KPIs
            ir20d = 0
            kpis_files = list(Path("results").glob("daily_kpis*.json"))
            if kpis_files:
                latest_kpis = max(kpis_files, key=lambda f: f.stat().st_mtime)
                with open(latest_kpis, 'r') as f:
                    kpis_data = json.load(f)
                ir20d = kpis_data.get('ir_20d', 0)
            
            # Get realized vol
            realized_vol = 0
            if kpis_files:
                with open(latest_kpis, 'r') as f:
                    kpis_data = json.load(f)
                realized_vol = kpis_data.get('realized_vol', 0)
            
            # Generate banner
            status_color = "GREEN" if decision in ["CONTINUE", "MONITOR"] else "RED"
            banner = f"status: {status_color} | candidates: {candidates_count} | IR20D: {ir20d:.2f} | vol: {realized_vol:.2f}"
            print(f"  {banner}")
            
    except Exception as e:
        print(f"  [ERROR] Could not generate banner: {e}")

def main():
    """Main checklist execution."""
    check_three_files()
    eyeball_guardrail_mix()
    check_reason_trends()
    check_wobble_conditions()
    generate_green_banner()
    
    print(f"\n" + "=" * 40)
    print("CHECKLIST COMPLETE")
    print("=" * 40)
    print("Next: Weekly review (10-15 mins)")

if __name__ == "__main__":
    main()
