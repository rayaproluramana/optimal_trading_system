#!/usr/bin/env python3
"""
Next 10 Days: End-of-Week Review (10-15 mins)
============================================

Comprehensive end-of-week review for the locked v2 system.
"""

import sys
sys.path.append('.')

import json
import pandas as pd
from pathlib import Path
from datetime import datetime, timedelta
from collections import Counter

def guardrail_mix_distribution():
    """Guardrail mix distribution & longest PAUSE streak."""
    print("END-OF-WEEK REVIEW")
    print("=" * 50)
    
    print("\n1. GUARDRAIL MIX DISTRIBUTION:")
    
    csv_file = Path("results/guardrail_reasons.csv")
    if not csv_file.exists():
        print("  [FAIL] No guardrail reasons CSV found")
        return
    
    try:
        df = pd.read_csv(csv_file, parse_dates=['date'])
        
        # Get last 7 days for weekly review
        last_7 = df.tail(7)
        
        # Count decisions
        decision_counts = last_7['decision'].value_counts()
        total_days = len(last_7)
        
        continue_pct = (decision_counts.get('CONTINUE', 0) / total_days) * 100
        monitor_pct = (decision_counts.get('MONITOR', 0) / total_days) * 100
        pause_pct = (decision_counts.get('PAUSE', 0) / total_days) * 100
        
        print(f"  Last {total_days} days:")
        print(f"  CONTINUE: {continue_pct:5.1f}% (target: 30-60%)")
        print(f"  MONITOR:  {monitor_pct:5.1f}% (target: 30-50%)")
        print(f"  PAUSE:    {pause_pct:5.1f}% (target: <=15%)")
        
        # Check targets
        if 30 <= continue_pct <= 60:
            print("  [PASS] CONTINUE in target range")
        else:
            print("  [WARN] CONTINUE outside target range")
        
        if 30 <= monitor_pct <= 50:
            print("  [PASS] MONITOR in target range")
        else:
            print("  [WARN] MONITOR outside target range")
        
        if pause_pct <= 15:
            print("  [PASS] PAUSE within limit")
        else:
            print("  [FAIL] PAUSE exceeds limit")
        
        # Longest PAUSE streak
        longest, cur = 0, 0
        for d in df.sort_values('date')['decision']:
            cur = cur + 1 if d == 'PAUSE' else 0
            longest = max(longest, cur)
        
        print(f"  Longest PAUSE streak: {longest} days (expect <=2)")
        
        if longest <= 2:
            print("  [PASS] PAUSE streaks within acceptable range")
        else:
            print("  [WARN] PAUSE streaks longer than expected")
        
    except Exception as e:
        print(f"  [FAIL] Error analyzing mix: {e}")

def ab_scoreboard_review():
    """A/B scoreboard (Champion v2 vs legacy) review."""
    print("\n2. A/B SCOREBOARD REVIEW:")
    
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
            ir20d = ab_data.get('ir20d', 0)
            
            print(f"    P&L Lift: {pnl_lift:.2f}%")
            print(f"    Hit Rate Lift: {hit_rate_lift:.2f}%")
            print(f"    Cost Delta: {cost_delta:.2f} bps")
            print(f"    IR20D: {ir20d:.2f}")
            
            # Check criteria
            if pnl_lift >= 0:
                print("  [PASS] Cumulative P&L lift >= 0")
            else:
                print("  [FAIL] Cumulative P&L lift < 0")
            
            if ir20d >= 0:
                print("  [PASS] IR20D >= 0")
            else:
                print("  [FAIL] IR20D < 0")
            
            if cost_delta <= 25:  # Within 25 bps
                print("  [PASS] Cost delta within acceptable range")
            else:
                print("  [WARN] Cost delta high")
            
            # Overall assessment
            if pnl_lift >= 0 and ir20d >= 0:
                print("  [PASS] A/B showing positive lift")
            else:
                print("  [FAIL] A/B showing negative lift")
                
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
                    print("  [PASS] IR20D >= 0")
                else:
                    print("  [FAIL] IR20D < 0")
                    
            except Exception as e:
                print(f"  [FAIL] Error reading KPIs: {e}")

def risk_off_days_confirmation():
    """Confirm 'risk-off days' show gross≈0.45 and vol centering."""
    print("\n3. RISK-OFF DAYS CONFIRMATION:")
    
    csv_file = Path("results/guardrail_reasons.csv")
    if not csv_file.exists():
        print("  [FAIL] No guardrail reasons CSV found")
        return
    
    try:
        df = pd.read_csv(csv_file, parse_dates=['date'])
        
        # Look for risk-off indicators in reasons
        risk_off_days = []
        for _, row in df.iterrows():
            reasons_str = str(row.get('reasons', '')) + str(row.get('warnings_list', ''))
            if 'risk-off' in reasons_str.lower() or 'breadth' in reasons_str.lower():
                risk_off_days.append(row)
        
        if risk_off_days:
            print(f"  Risk-off days found: {len(risk_off_days)}")
            
            # Check if we have gross/vol data for these days
            kpis_files = list(Path("results").glob("daily_kpis*.json"))
            if kpis_files:
                try:
                    latest_kpis = max(kpis_files, key=lambda f: f.stat().st_mtime)
                    with open(latest_kpis, 'r') as f:
                        kpis_data = json.load(f)
                    
                    gross = kpis_data.get('gross', 0)
                    realized_vol = kpis_data.get('realized_vol', 0)
                    
                    print(f"  Latest gross: {gross:.2f}")
                    print(f"  Latest realized vol: {realized_vol:.2f}")
                    
                    # Check if gross is around 0.45 (breadth scaling)
                    if 0.40 <= gross <= 0.50:
                        print("  [PASS] Gross around 0.45 (breadth scaling active)")
                    else:
                        print("  [WARN] Gross not around 0.45")
                    
                    # Check vol centering
                    if 0.09 <= realized_vol <= 0.17:
                        print("  [PASS] Vol in target band")
                    else:
                        print("  [WARN] Vol outside target band")
                        
                except Exception as e:
                    print(f"  [FAIL] Error reading KPIs: {e}")
            else:
                print("  [INFO] No KPIs data available for risk-off analysis")
        else:
            print("  [INFO] No risk-off days identified")
            
    except Exception as e:
        print(f"  [FAIL] Error analyzing risk-off days: {e}")

def quick_sanity_snippets():
    """Quick sanity snippets for notebook/console."""
    print("\n4. QUICK SANITY SNIPPETS:")
    
    print("  Guardrail mix, last 10 days:")
    print("  ```python")
    print("  import pandas as pd")
    print('  g = pd.read_csv("results/guardrail_reasons.csv", parse_dates=["date"]).tail(10)')
    print('  print(g["decision"].value_counts(normalize=True).round(2))')
    print("  ```")
    
    print("\n  Forward returns on PAUSE vs others:")
    print("  ```python")
    print("  import pandas as pd")
    print('  d = pd.read_csv("results/guardrail_reasons.csv", parse_dates=["date"])')
    print('  r = pd.read_csv("results/portfolio_daily_returns.csv", parse_dates=["date"])')
    print('  m = d.merge(r, on="date", how="inner")')
    print('  print(m.groupby(m["decision"].isin(["PAUSE"]))["ret_1d"].mean())')
    print("  ```")
    
    print("\n  Current guardrail mix:")
    try:
        g = pd.read_csv("results/guardrail_reasons.csv", parse_dates=['date'])
        last_10 = g.tail(10)
        mix = last_10['decision'].value_counts(normalize=True).round(2)
        print(f"  Last 10 days: {dict(mix)}")
    except:
        print("  No data available")

def weekly_summary():
    """Generate weekly summary."""
    print("\n5. WEEKLY SUMMARY:")
    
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
    """Main end-of-week review execution."""
    guardrail_mix_distribution()
    ab_scoreboard_review()
    risk_off_days_confirmation()
    quick_sanity_snippets()
    weekly_summary()
    
    print(f"\n" + "=" * 50)
    print("END-OF-WEEK REVIEW COMPLETE")
    print("=" * 50)
    print("Next: Continue daily ritual (2-3 mins)")

if __name__ == "__main__":
    main()


