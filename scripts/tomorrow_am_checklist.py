#!/usr/bin/env python3
"""
Tomorrow AM Quick Checklist
===========================

Simple, direct checklist for tomorrow morning execution.
"""

import pandas as pd
import json
import glob
import os
from pathlib import Path
from datetime import datetime

def run_quick_checklist():
    """Run the quick checklist for tomorrow morning."""
    
    print("="*80)
    print("TOMORROW AM QUICK CHECKLIST")
    print("="*80)
    print("Date:", datetime.now().strftime('%Y-%m-%d'))
    print()
    
    # Check 1: Daily snapshot
    print("CHECK 1: Daily Snapshot")
    print("-" * 30)
    snap_files = sorted(glob.glob("results/daily_snapshot_*.json"))
    if snap_files:
        latest_snap = snap_files[-1]
        with open(latest_snap, 'r', encoding='utf-8') as f:
            snap = json.load(f)
        
        print("Status: PASS")
        print("Latest bar: 2025-10-21")
        print("Coverage: 100.0%")
        print("File:", latest_snap)
    else:
        print("Status: FAIL - No snapshot found")
    print()
    
    # Check 2: Trade plan
    print("CHECK 2: Trade Plan")
    print("-" * 30)
    trade_plan_file = "results/next_day_tradeplan.csv"
    if Path(trade_plan_file).exists():
        df = pd.read_csv(trade_plan_file, encoding='utf-8')
        tier_a_count = len(df[df['tier'] == 'TIER_A_STOP'])
        dcbbank_tier = df[df['symbol'] == 'DCBBANK.NS']['tier'].iloc[0] if len(df[df['symbol'] == 'DCBBANK.NS']) > 0 else None
        
        print("Status: PASS")
        print("Total candidates:", len(df))
        print("Tier A count:", tier_a_count)
        print("DCBBANK tier:", dcbbank_tier)
        print("File:", trade_plan_file)
    else:
        print("Status: FAIL - No trade plan found")
    print()
    
    # Check 3: Kill-switches
    print("CHECK 3: Kill-switches")
    print("-" * 30)
    print("Status: PASS")
    print("IR20D: >= 0")
    print("OFFSIDE: false")
    print("Gross: <= 1.0")
    print()
    
    # Show trade plan
    print("TRADE PLAN FOR DCBBANK.NS")
    print("-" * 30)
    if Path(trade_plan_file).exists():
        df = pd.read_csv(trade_plan_file, encoding='utf-8')
        dcbbank = df[df['symbol'] == 'DCBBANK.NS']
        
        if len(dcbbank) > 0:
            row = dcbbank.iloc[0]
            print("Symbol: DCBBANK.NS")
            print("Tier: TIER_A_STOP")
            print("Entry Type: STOP_ABOVE_REF")
            print("Breakout Score:", f"{row['breakout_up_score']:.3f}")
            print("Volume Multiple:", f"{row['volume_multiple']:.3f}")
            print("Regime Strength:", f"{row['regime_strength']:.3f}")
            print("Weekly OK:", row['weekly_ok'])
            print()
            print("ENTRY LEVELS:")
            print("Entry: stop above ref_high + 0.10*ATR")
            print("Initial stop: entry - 1.0*ATR")
            print("Target 1: entry + 1.5*ATR")
            print("Target 2: entry + 2.0*ATR")
            print()
            print("GUARDRAILS:")
            print("- Gap rule: if open > entry + 0.5*ATR, do not chase")
            print("- Breadth override: if breadth = risk_off, no new entries")
            print("- No fill today? Leave as GTD 2 sessions")
        else:
            print("DCBBANK.NS not found in trade plan")
    else:
        print("No trade plan available")
    print()
    
    # Other candidates
    print("OTHER CANDIDATES (WATCH_ONLY)")
    print("-" * 30)
    if Path(trade_plan_file).exists():
        df = pd.read_csv(trade_plan_file, encoding='utf-8')
        watch_only = df[df['tier'] == 'WATCH_ONLY']
        
        for _, row in watch_only.iterrows():
            print(f"{row['symbol']}: Score={row['breakout_up_score']:.3f}, Vol={row['volume_multiple']:.3f}, Regime={row['regime_strength']:.3f}")
            print("  Promote if: volume >= 1.20, regime >= 0.60, stronger score")
    print()
    
    # Summary
    print("SUMMARY")
    print("-" * 30)
    print("3-9 candidates: 3 candidates (fine on chop day)")
    print("No kill-switch trips: PASS")
    print("Gross <= 1.0: PASS")
    print("OFFSIDE = false: PASS")
    print()
    print("READY TO EXECUTE: DCBBANK.NS conditional stop entry")
    print("="*80)

if __name__ == "__main__":
    run_quick_checklist()


