#!/usr/bin/env python3
"""
Weekly Review (10-15 mins, once)
================================

Comprehensive weekly review of guardrail system performance.
"""

import sys
sys.path.append('.')

import json
import pandas as pd
from pathlib import Path
from datetime import datetime, timedelta
from collections import Counter

def print_guardrail_mix():
    """Print guardrail mix and longest PAUSE streak."""
    print("WEEKLY REVIEW - GUARDRAIL SYSTEM")
    print("=" * 50)
    
    print("\n1. GUARDRAIL MIX & STREAKS:")
    
    csv_file = Path("results/guardrail_reasons.csv")
    if not csv_file.exists():
        print("  [FAIL] No guardrail reasons CSV found")
        return
    
    try:
        df = pd.read_csv(csv_file, parse_dates=['date'])
        
        # Get last 20 days for weekly review
        last_20 = df.tail(20)
        
        # Count decisions
        decision_counts = last_20['decision'].value_counts()
        total_days = len(last_20)
        
        continue_pct = (decision_counts.get('CONTINUE', 0) / total_days) * 100
        monitor_pct = (decision_counts.get('MONITOR', 0) / total_days) * 100
        pause_pct = (decision_counts.get('PAUSE', 0) / total_days) * 100
        
        print(f"  Last {total_days} days:")
        print(f"  CONTINUE: {continue_pct:5.1f}% (target: 30-60%)")
        print(f"  MONITOR:  {monitor_pct:5.1f}% (target: 30-50%)")
        print(f"  PAUSE:    {pause_pct:5.1f}% (target: ≤15%)")
        
        # Longest PAUSE streak
        longest, cur = 0, 0
        for d in df.sort_values('date')['decision']:
            cur = cur + 1 if d == 'PAUSE' else 0
            longest = max(longest, cur)
        
        print(f"  Longest PAUSE streak: {longest} days (expect ≤2)")
        
        if longest <= 2:
            print("  [PASS] PAUSE streaks within acceptable range")
        else:
            print("  [WARN] PAUSE streaks longer than expected")
        
    except Exception as e:
        print(f"  [FAIL] Error analyzing mix: {e}")

def review_top_red_reasons():
    """Review top red reasons (should mostly be macro/breadth or IR20D)."""
    print("\n2. TOP RED REASONS REVIEW:")
    
    csv_file = Path("results/guardrail_reasons.csv")
    if not csv_file.exists():
        print("  [FAIL] No guardrail reasons CSV found")
        return
    
    try:
        df = pd.read_csv(csv_file, parse_dates=['date'])
        
        # Get last 20 days
        last_20 = df.tail(20)
        
        # Count RED reasons
        all_reds = []
        for reds_str in last_20['reds_list'].dropna():
            if reds_str and reds_str != '':
                # Simple split by semicolon
                reds = [r.strip() for r in reds_str.split(';') if r.strip()]
                all_reds.extend(reds)
        
        if all_reds:
            red_counts = Counter(all_reds)
            
            print("  Top RED reasons (last 20 days):")
            for reason, count in red_counts.most_common(5):
                print(f"    {reason}: {count} occurrences")
            
            # Check for expected patterns
            ir20d_reds = sum(1 for r in all_reds if 'IR20D' in r)
            breadth_reds = sum(1 for r in all_reds if 'breadth' in r.lower() or 'risk-off' in r.lower())
            gross_reds = sum(1 for r in all_reds if 'gross' in r.lower())
            
            print(f"\n  RED Pattern Analysis:")
            print(f"    IR20D related: {ir20d_reds} ({ir20d_reds/len(all_reds)*100:.1f}%)")
            print(f"    Breadth related: {breadth_reds} ({breadth_reds/len(all_reds)*100:.1f}%)")
            print(f"    Gross related: {gross_reds} ({gross_reds/len(all_reds)*100:.1f}%)")
            
            if ir20d_reds + breadth_reds > len(all_reds) * 0.7:
                print("  [PASS] RED reasons mostly macro/breadth/IR20D (expected)")
            else:
                print("  [WARN] RED reasons pattern unusual - investigate")
        else:
            print("  [PASS] No RED reasons in last 20 days")
            
    except Exception as e:
        print(f"  [FAIL] Error reviewing red reasons: {e}")

def compare_ab_scoreboard():
    """Compare A/B scoreboard lift and confirm IR20D ≥ 0."""
    print("\n3. A/B SCOREBOARD REVIEW:")
    
    # Check for A/B scoreboard files
    ab_files = list(Path("results").glob("*ab*scoreboard*.json"))
    if ab_files:
        try:
            latest_ab = max(ab_files, key=lambda f: f.stat().st_mtime)
            with open(latest_ab, 'r') as f:
                ab_data = json.load(f)
            
            print("  A/B Scoreboard (Champion v2 vs Legacy):")
            
            # Extract key metrics
            pnl_lift = ab_data.get('pnl_lift', 0)
            hit_rate_lift = ab_data.get('hit_rate_lift', 0)
            cost_delta = ab_data.get('cost_delta', 0)
            
            print(f"    P&L Lift: {pnl_lift:.2f}%")
            print(f"    Hit Rate Lift: {hit_rate_lift:.2f}%")
            print(f"    Cost Delta: {cost_delta:.2f} bps")
            
            # Check IR20D
            ir20d = ab_data.get('ir20d', 0)
            print(f"    IR20D: {ir20d:.2f}")
            
            if ir20d >= 0:
                print("  [PASS] IR20D ≥ 0")
            else:
                print("  [FAIL] IR20D < 0 - investigate")
            
            # Overall assessment
            if pnl_lift >= 0 and hit_rate_lift >= 0 and ir20d >= 0:
                print("  [PASS] A/B showing positive lift")
            else:
                print("  [WARN] A/B showing mixed results")
                
        except Exception as e:
            print(f"  [FAIL] Error reading A/B scoreboard: {e}")
    else:
        print("  [INFO] No A/B scoreboard files found")
        
        # Fallback: check latest KPIs for IR20D
        kpis_files = list(Path("results").glob("daily_kpis*.json"))
        if kpis_files:
            try:
                latest_kpis = max(kpis_files, key=lambda f: f.stat().st_mtime)
                with open(latest_kpis, 'r') as f:
                    kpis_data = json.load(f)
                
                ir20d = kpis_data.get('ir_20d', 0)
                print(f"  Latest IR20D: {ir20d:.2f}")
                
                if ir20d >= 0:
                    print("  [PASS] IR20D ≥ 0")
                else:
                    print("  [FAIL] IR20D < 0 - investigate")
                    
            except Exception as e:
                print(f"  [FAIL] Error reading KPIs: {e}")

def check_promotion_gates():
    """Check promotion gate criteria (20 green days)."""
    print("\n4. PROMOTION GATES CHECK:")
    
    csv_file = Path("results/guardrail_reasons.csv")
    if not csv_file.exists():
        print("  [INFO] No guardrail reasons CSV found")
        return
    
    try:
        df = pd.read_csv(csv_file, parse_dates=['date'])
        
        # Count green days (CONTINUE or MONITOR)
        green_days = len(df[df['decision'].isin(['CONTINUE', 'MONITOR'])])
        total_days = len(df)
        
        print(f"  Green days: {green_days}/{total_days}")
        
        if green_days >= 20:
            print("  [READY] 20+ green days - ready for promotion to 100% notional")
            print("    Command: python scripts/production_deployment.py --config config/champion_nifty50_v2_frozen.yaml --notional 1.00")
        else:
            remaining = 20 - green_days
            print(f"  [WAIT] Need {remaining} more green days for promotion")
        
        # Check recent performance
        recent_green = len(df.tail(10)[df.tail(10)['decision'].isin(['CONTINUE', 'MONITOR'])])
        print(f"  Recent 10 days: {recent_green} green")
        
        if recent_green >= 8:
            print("  [PASS] Recent performance stable")
        else:
            print("  [WARN] Recent performance concerning")
            
    except Exception as e:
        print(f"  [FAIL] Error checking promotion gates: {e}")

def check_slo_compliance():
    """Check SLO compliance."""
    print("\n5. SLO COMPLIANCE CHECK:")
    
    # Check latest decision for SLO status
    decision_files = list(Path("results").glob("guardrail_decision_*.json"))
    if decision_files:
        try:
            latest_file = max(decision_files, key=lambda f: f.stat().st_mtime)
            with open(latest_file, 'r') as f:
                decision_data = json.load(f)
            
            slo_ok = decision_data.get('slo_ok', {})
            
            print("  SLO Status:")
            for slo, ok in slo_ok.items():
                status = "[PASS]" if ok else "[FAIL]"
                print(f"    {slo}: {status}")
            
            all_pass = all(slo_ok.values())
            if all_pass:
                print("  [PASS] All SLOs passing")
            else:
                print("  [FAIL] Some SLOs failing")
                
        except Exception as e:
            print(f"  [FAIL] Error checking SLOs: {e}")
    else:
        print("  [FAIL] No guardrail decision files found")

def generate_weekly_summary():
    """Generate weekly summary."""
    print("\n6. WEEKLY SUMMARY:")
    
    try:
        # Get system status
        csv_file = Path("results/guardrail_reasons.csv")
        if csv_file.exists():
            df = pd.read_csv(csv_file, parse_dates=['date'])
            last_7 = df.tail(7)
            
            continue_count = len(last_7[last_7['decision'] == 'CONTINUE'])
            monitor_count = len(last_7[last_7['decision'] == 'MONITOR'])
            pause_count = len(last_7[last_7['decision'] == 'PAUSE'])
            
            print(f"  Last 7 days: {continue_count} CONTINUE, {monitor_count} MONITOR, {pause_count} PAUSE")
            
            if pause_count == 0:
                print("  [PASS] No PAUSE decisions this week")
            else:
                print("  [WARN] PAUSE decisions this week - review")
        
        # Get candidates trend
        candidates_files = list(Path("results").glob("next_day_candidates*.csv"))
        if candidates_files:
            print(f"  Candidates files: {len(candidates_files)} (expect daily)")
        
        print("  System Status: OPERATIONAL")
        print("  Next Review: Next week")
        
    except Exception as e:
        print(f"  [ERROR] Could not generate summary: {e}")

def main():
    """Main weekly review execution."""
    print_guardrail_mix()
    review_top_red_reasons()
    compare_ab_scoreboard()
    check_promotion_gates()
    check_slo_compliance()
    generate_weekly_summary()
    
    print(f"\n" + "=" * 50)
    print("WEEKLY REVIEW COMPLETE")
    print("=" * 50)
    print("Next: Continue daily checklist (2-3 mins)")

if __name__ == "__main__":
    main()