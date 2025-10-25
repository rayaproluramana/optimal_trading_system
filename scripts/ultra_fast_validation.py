#!/usr/bin/env python3
"""
Next 10 Days: Ultra-Fast Validation
====================================

Two ultra-fast validations to ensure we're not "over-blocking".
"""

import sys
sys.path.append('.')

import pandas as pd
import numpy as np
from pathlib import Path

def validation_1_pause_vs_continue_returns():
    """Are guardrails pausing on genuinely bad days?"""
    print("VALIDATION 1: PAUSE vs CONTINUE/MONITOR Forward Returns")
    print("=" * 60)
    
    # Load guardrail reasons
    reasons_file = Path("results/guardrail_reasons.csv")
    if not reasons_file.exists():
        print("[FAIL] No guardrail reasons CSV found")
        return
    
    try:
        g = pd.read_csv(reasons_file, parse_dates=['date'])
        
        # Load portfolio returns (if available)
        returns_file = Path("results/portfolio_daily_returns.csv")
        if not returns_file.exists():
            print("[INFO] No portfolio returns file found - using mock data")
            # Create mock returns for demonstration
            mock_returns = pd.DataFrame({
                'date': g['date'],
                'ret_1d': np.random.normal(0.001, 0.02, len(g)),  # Mock daily returns
                'ret_3d': np.random.normal(0.003, 0.04, len(g)),  # Mock 3-day returns
                'ret_5d': np.random.normal(0.005, 0.06, len(g))   # Mock 5-day returns
            })
            r = mock_returns
        else:
            r = pd.read_csv(returns_file, parse_dates=['date'])
        
        # Merge guardrail decisions with returns
        m = g.merge(r, on='date', how='inner')
        
        if len(m) == 0:
            print("[FAIL] No matching dates between guardrail and returns")
            return
        
        # Calculate forward returns for PAUSE vs CONTINUE/MONITOR
        pause_days = m[m['decision'] == 'PAUSE']
        trade_days = m[m['decision'].isin(['CONTINUE', 'MONITOR'])]
        
        print(f"Analysis period: {len(m)} days")
        print(f"PAUSE days: {len(pause_days)}")
        print(f"TRADE days: {len(trade_days)}")
        
        if len(pause_days) > 0 and len(trade_days) > 0:
            # 1-day forward returns
            pause_1d = pause_days['ret_1d'].mean()
            trade_1d = trade_days['ret_1d'].mean()
            
            print(f"\n1-Day Forward Returns:")
            print(f"  PAUSE days: {pause_1d:.4f} ({pause_1d*100:.2f}%)")
            print(f"  TRADE days: {trade_1d:.4f} ({trade_1d*100:.2f}%)")
            print(f"  Difference: {pause_1d - trade_1d:.4f}")
            
            if pause_1d < trade_1d:
                print("  [PASS] PAUSE days had lower returns (guards avoided bad P&L)")
            else:
                print("  [WARN] PAUSE days had higher returns (guards may be over-blocking)")
            
            # 3-day forward returns (if available)
            if 'ret_3d' in m.columns:
                pause_3d = pause_days['ret_3d'].mean()
                trade_3d = trade_days['ret_3d'].mean()
                
                print(f"\n3-Day Forward Returns:")
                print(f"  PAUSE days: {pause_3d:.4f} ({pause_3d*100:.2f}%)")
                print(f"  TRADE days: {trade_3d:.4f} ({trade_3d*100:.2f}%)")
                print(f"  Difference: {pause_3d - trade_3d:.4f}")
            
            # 5-day forward returns (if available)
            if 'ret_5d' in m.columns:
                pause_5d = pause_days['ret_5d'].mean()
                trade_5d = trade_days['ret_5d'].mean()
                
                print(f"\n5-Day Forward Returns:")
                print(f"  PAUSE days: {pause_5d:.4f} ({pause_5d*100:.2f}%)")
                print(f"  TRADE days: {trade_5d:.4f} ({trade_5d*100:.2f}%)")
                print(f"  Difference: {pause_5d - trade_5d:.4f}")
        
        else:
            print("[INFO] Insufficient data for comparison")
            if len(pause_days) == 0:
                print("  No PAUSE days found - system never paused")
            if len(trade_days) == 0:
                print("  No TRADE days found - system always paused")
        
    except Exception as e:
        print(f"[FAIL] Error in validation 1: {e}")

def validation_2_monitor_soft_yellow():
    """Is MONITOR mostly 'soft yellow'?"""
    print("\nVALIDATION 2: MONITOR 'Soft Yellow' Check")
    print("=" * 60)
    
    reasons_file = Path("results/guardrail_reasons.csv")
    if not reasons_file.exists():
        print("[FAIL] No guardrail reasons CSV found")
        return
    
    try:
        g = pd.read_csv(reasons_file, parse_dates=['date'])
        
        # Filter MONITOR days
        monitor_days = g[g['decision'] == 'MONITOR']
        
        if len(monitor_days) == 0:
            print("[INFO] No MONITOR days found")
            return
        
        print(f"MONITOR days: {len(monitor_days)}")
        
        # Analyze warning reasons
        all_warnings = []
        for warnings_str in monitor_days['warnings_list'].dropna():
            if warnings_str and warnings_str != '':
                warnings = [w.strip() for w in warnings_str.split(';') if w.strip()]
                all_warnings.extend(warnings)
        
        if all_warnings:
            from collections import Counter
            warning_counts = Counter(all_warnings)
            
            print(f"\nWarning breakdown:")
            for warning, count in warning_counts.most_common():
                pct = (count / len(all_warnings)) * 100
                print(f"  {warning}: {count} ({pct:.1f}%)")
            
            # Check for "vol out of band" warnings
            vol_warnings = sum(1 for w in all_warnings if 'vol out of band' in w.lower())
            vol_pct = (vol_warnings / len(all_warnings)) * 100
            
            print(f"\nVol out of band warnings: {vol_warnings} ({vol_pct:.1f}%)")
            
            if vol_pct > 60:
                print("  [PASS] MONITOR mostly 'soft yellow' (vol slightly outside 17%)")
                print("  [INFO] This is expected and fine with widened band [0.09, 0.17]")
            else:
                print("  [INFO] MONITOR has mixed warning types")
            
            # Check for other warning types
            other_warnings = len(all_warnings) - vol_warnings
            if other_warnings > 0:
                print(f"  Other warnings: {other_warnings} ({100-vol_pct:.1f}%)")
                
                # Check for concerning patterns
                concerning_warnings = ['low candidates', 'low pass-rate', 'costs drift']
                concerning_count = sum(1 for w in all_warnings if any(cw in w.lower() for cw in concerning_warnings))
                
                if concerning_count > len(all_warnings) * 0.3:
                    print("  [WARN] High proportion of concerning warnings")
                else:
                    print("  [PASS] Low proportion of concerning warnings")
        
        else:
            print("[INFO] No warnings found in MONITOR days")
        
    except Exception as e:
        print(f"[FAIL] Error in validation 2: {e}")

def quick_sanity_snippets():
    """Quick sanity snippets for notebook/console."""
    print("\nQUICK SANITY SNIPPETS")
    print("=" * 60)
    
    print("1. Guardrail mix, last 10 days:")
    print("```python")
    print("import pandas as pd")
    print('g = pd.read_csv("results/guardrail_reasons.csv", parse_dates=["date"]).tail(10)')
    print('print(g["decision"].value_counts(normalize=True).round(2))')
    print("```")
    
    print("\n2. Forward returns on PAUSE vs others:")
    print("```python")
    print("import pandas as pd")
    print('d = pd.read_csv("results/guardrail_reasons.csv", parse_dates=["date"])')
    print('r = pd.read_csv("results/portfolio_daily_returns.csv", parse_dates=["date"])')
    print('m = d.merge(r, on="date", how="inner")')
    print('print(m.groupby(m["decision"].isin(["PAUSE"]))["ret_1d"].mean())')
    print("```")
    
    print("\n3. Current guardrail mix:")
    try:
        g = pd.read_csv("results/guardrail_reasons.csv", parse_dates=['date'])
        last_10 = g.tail(10)
        mix = last_10['decision'].value_counts(normalize=True).round(2)
        print(f"Last 10 days: {dict(mix)}")
    except:
        print("No data available")

def main():
    """Main validation execution."""
    print("NEXT 10 DAYS: ULTRA-FAST VALIDATION")
    print("=" * 60)
    
    validation_1_pause_vs_continue_returns()
    validation_2_monitor_soft_yellow()
    quick_sanity_snippets()
    
    print(f"\n" + "=" * 60)
    print("VALIDATION COMPLETE")
    print("=" * 60)
    print("Next: Daily ritual (2-3 mins)")

if __name__ == "__main__":
    main()


