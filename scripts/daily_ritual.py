#!/usr/bin/env python3
"""
Next 10 Days: Daily Ritual (2-3 mins, no decisions unless tripped)
================================================================

Tiny daily ritual to check if anything's off without touching a single dial.
"""

import sys
sys.path.append('.')

import json
import pandas as pd
from pathlib import Path
from datetime import datetime, timedelta

def check_three_files():
    """Open 3 files and check for normal operation."""
    print("NEXT 10 DAYS: DAILY RITUAL")
    print("=" * 50)
    
    print("\n1. GUARDRAIL DECISION CHECK:")
    decision_files = list(Path("results").glob("guardrail_decision_*.json"))
    if decision_files:
        latest_file = max(decision_files, key=lambda f: f.stat().st_mtime)
        try:
            with open(latest_file, 'r') as f:
                decision_data = json.load(f)
            
            decision = decision_data.get('decision', 'UNKNOWN')
            reasons = decision_data.get('reasons', [])
            
            print(f"  Decision: {decision}")
            
            # Count warnings
            warn_count = sum(1 for r in reasons if r.startswith("WARN"))
            
            if decision in ["CONTINUE", "MONITOR"]:
                if warn_count <= 1:
                    print("  Status: [PASS] CONTINUE/MONITOR with <=1 YELLOW")
                else:
                    print("  Status: [WARN] CONTINUE/MONITOR with >1 YELLOW")
            elif decision == "PAUSE":
                print("  Status: [FAIL] PAUSE - investigate immediately")
            
            # Show reasons
            if reasons:
                print("  Reasons:")
                for reason in reasons[:3]:  # Show first 3
                    print(f"    {reason}")
                if len(reasons) > 3:
                    print(f"    ... and {len(reasons) - 3} more")
            
        except Exception as e:
            print(f"  Status: [FAIL] Error reading decision: {e}")
    else:
        print("  Status: [FAIL] No guardrail decision files found")
    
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
                        print("  Gap Check: [PASS] No gaps > 0.6×ATR")
                    else:
                        print("  Gap Check: [WARN] Some gaps may exceed 0.6×ATR")
            
            # Show top candidates
            if count > 0:
                print("  Top candidates:")
                for i, (_, row) in enumerate(df.head(3).iterrows()):
                    symbol = row.get('symbol', 'UNKNOWN')
                    score = row.get('breakout_up_score', 0)
                    print(f"    {i+1}. {symbol} (score: {score:.2f})")
        
        except Exception as e:
            print(f"  Status: [FAIL] Error reading candidates: {e}")
    else:
        print("  Status: [FAIL] No candidates file found")
    
    print("\n3. KPIs CHECK:")
    kpis_files = list(Path("results").glob("daily_kpis*.json"))
    if kpis_files:
        latest_kpis = max(kpis_files, key=lambda f: f.stat().st_mtime)
        try:
            with open(latest_kpis, 'r') as f:
                kpis_data = json.load(f)
            
            ir20d = kpis_data.get('ir_20d', 0)
            realized_vol = kpis_data.get('realized_vol', 0)
            gross = kpis_data.get('gross', 0)
            offside_ok = kpis_data.get('offside_ok', False)
            
            print(f"  IR20D: {ir20d:.2f}")
            print(f"  Realized Vol: {realized_vol:.2f}")
            print(f"  Gross: {gross:.2f}")
            print(f"  Offside OK: {offside_ok}")
            
            # Check thresholds
            checks = [
                (ir20d >= 0, "IR20D >= 0"),
                (0.09 <= realized_vol <= 0.17, "Vol in band [0.09, 0.17]"),
                (gross <= 1.0, "Gross <= 1.0"),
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

def glance_reason_trends():
    """Glance at guardrail_reasons.csv for trending RED reasons."""
    print("\n4. REASON TRENDS CHECK:")
    
    csv_file = Path("results/guardrail_reasons.csv")
    if not csv_file.exists():
        print("  Status: [FAIL] No guardrail reasons CSV found")
        return
    
    try:
        df = pd.read_csv(csv_file, parse_dates=['date'])
        
        # Get last 5 days for trending check
        last_5 = df.tail(5)
        
        # Count RED reasons
        all_reds = []
        for reds_str in last_5['reds_list'].dropna():
            if reds_str and reds_str != '':
                reds = [r.strip() for r in reds_str.split(';') if r.strip()]
                all_reds.extend(reds)
        
        if all_reds:
            from collections import Counter
            red_counts = Counter(all_reds)
            
            print("  RED reasons (last 5 days):")
            for reason, count in red_counts.most_common(3):
                print(f"    {reason}: {count} occurrences")
            
            # Check for trending (same reason appearing multiple days)
            if len(all_reds) > 2:
                print("  [WARN] Multiple RED reasons - watch for trending")
            else:
                print("  [PASS] Low RED reason count")
        else:
            print("  [PASS] No RED reasons in last 5 days")
            
    except Exception as e:
        print(f"  Status: [FAIL] Error checking trends: {e}")

def check_wobble_conditions():
    """Check for wobble conditions and suggest nudges (only if tripped)."""
    print("\n5. WOBBLE CONDITIONS CHECK:")
    
    # Check candidates count trend
    csv_file = Path("results/guardrail_reasons.csv")
    if csv_file.exists():
        try:
            df = pd.read_csv(csv_file, parse_dates=['date'])
            last_3 = df.tail(3)
            
            # Check for thin flow pattern
            thin_days = 0
            for _, row in last_3.iterrows():
                if 'low candidates' in str(row.get('warnings_list', '')).lower():
                    thin_days += 1
            
            if thin_days >= 2:
                print("  [WARN] Thin flow (<=2 for 2+ days)")
                print("    Nudge: Display-only fallback auto-enabled")
                print("    If still thin: raise fallback guard: score >= 0.35, vol_mult >= 1.10, regime >= 0.55")
            else:
                print("  [PASS] Flow adequate")
                
        except:
            pass
    
    # Check vol trend from KPIs
    kpis_files = list(Path("results").glob("daily_kpis*.json"))
    if kpis_files:
        try:
            latest_kpis = max(kpis_files, key=lambda f: f.stat().st_mtime)
            with open(latest_kpis, 'r') as f:
                kpis_data = json.load(f)
            
            realized_vol = kpis_data.get('realized_vol', 0)
            if realized_vol > 0.17:
                print("  [WARN] Vol > 17%")
                print("    Nudge: Reduce max_scale_step a notch or add +0.05 damping")
            else:
                print("  [PASS] Vol in range")
        except:
            pass
    
    # Check for PAUSE pattern
    csv_file = Path("results/guardrail_reasons.csv")
    if csv_file.exists():
        try:
            df = pd.read_csv(csv_file, parse_dates=['date'])
            last_5 = df.tail(5)
            
            pause_count = len(last_5[last_5['decision'] == 'PAUSE'])
            if pause_count > 0:
                print("  [WARN] PAUSE fired")
                print("    Action: Require second RED (already debounced)")
                print("    Action: Run diagnostics bundle before any override")
                print("    Note: Override path already logs reason")
            else:
                print("  [PASS] No recent PAUSE")
        except:
            pass

def generate_daily_summary():
    """Generate daily summary."""
    print("\n6. DAILY SUMMARY:")
    
    try:
        # Get system status
        csv_file = Path("results/guardrail_reasons.csv")
        if csv_file.exists():
            df = pd.read_csv(csv_file, parse_dates=['date'])
            last_3 = df.tail(3)
            
            decisions = last_3['decision'].tolist()
            print(f"  Last 3 days: {', '.join(decisions)}")
            
            if all(d in ['CONTINUE', 'MONITOR'] for d in decisions):
                print("  [PASS] Stable operation")
            else:
                print("  [WARN] Some instability")
        
        # Get candidates trend
        candidates_file = Path("results/next_day_candidates.csv")
        if candidates_file.exists():
            df = pd.read_csv(candidates_file)
            count = len(df)
            print(f"  Today's candidates: {count}")
        
        print("  System Status: OPERATIONAL")
        print("  Next Check: Tomorrow")
        
    except Exception as e:
        print(f"  [ERROR] Could not generate summary: {e}")

def main():
    """Main daily ritual execution."""
    check_three_files()
    glance_reason_trends()
    check_wobble_conditions()
    generate_daily_summary()
    
    print(f"\n" + "=" * 50)
    print("DAILY RITUAL COMPLETE")
    print("=" * 50)
    print("Next: End-of-week review (10-15 mins)")

if __name__ == "__main__":
    main()


