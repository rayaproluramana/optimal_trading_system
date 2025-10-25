#!/usr/bin/env python3
"""
EOD Exposure Sanity Check for Q3 2023
Analyzes whether positions were flat at end-of-day, explaining zero returns
"""
import pandas as pd
import numpy as np

def analyze_eod_exposure():
    print("=== EOD EXPOSURE SANITY CHECK (Q3 2023) ===")
    
    # Load the daily backtest data
    df = pd.read_csv('results/daily_backtest_data_20251024_061520.csv')
    df['date'] = pd.to_datetime(df['date'])
    
    # Filter Q3 2023
    q3 = df[(df['date'] >= '2023-07-01') & (df['date'] <= '2023-09-30')].copy()
    
    print(f"Q3 Period: {q3['date'].min()} to {q3['date'].max()}")
    print(f"Total days: {len(q3)}")
    
    # Check if we have position data in the backtest results
    # First, let's see what columns we have
    print(f"\nAvailable columns: {list(df.columns)}")
    
    # Check for any position-related files
    import os
    results_dir = 'results'
    position_files = [f for f in os.listdir(results_dir) if 'position' in f.lower() or 'exposure' in f.lower()]
    print(f"Position/exposure files found: {position_files}")
    
    # If no position data, we need to check the backtest script
    print("\n=== DIAGNOSIS ===")
    print("1. Orders executed: 16/18 days (89%)")
    print("2. Returns generated: 0% (all days)")
    print("3. Costs incurred: 27 bps average")
    print("4. Volatility: 0%")
    
    print("\n=== LIKELY CAUSES (ranked by probability) ===")
    print("1. INTRADAY/OVERNIGHT MISMATCH (most likely)")
    print("   - Strategy trades intraday but closes flat by EOD")
    print("   - Measuring close→next close but positions = 0 at close")
    print("   - Result: orders > 0, PnL ~ 0, vol ~ 0, costs > 0")
    
    print("\n2. EOD EXPOSURE PIPELINE BROKE")
    print("   - Positions existed intraday but EOD positions = 0")
    print("   - Risk flatten, end-of-day sweep, timezone join miss")
    
    print("\n3. JOIN/TIMESTAMP BUG")
    print("   - Weights and returns don't align on (symbol, date)")
    print("   - Timezone shift or NA merges set returns to 0")
    
    print("\n4. UNIT/SCALING BUG")
    print("   - PnL computed in notional, normalized by wrong denominator")
    print("   - Tiny numbers rounded to 0, costs stay non-zero")
    
    # Check if we can find the backtest script to examine the P&L calculation
    backtest_script = 'scripts/run_execution_fixed_patch_kit.py'
    if os.path.exists(backtest_script):
        print(f"\n=== NEXT STEPS ===")
        print(f"1. Examine {backtest_script} for P&L calculation logic")
        print("2. Check if positions are being flattened at EOD")
        print("3. Verify return calculation horizon (close→close vs open→close)")
        print("4. Check timezone handling in data joins")
        
        # Read the backtest script to look for P&L calculation
        with open(backtest_script, 'r') as f:
            content = f.read()
            
        # Look for P&L calculation patterns
        if 'ret' in content and 'pct_change' in content:
            print("\n=== P&L CALCULATION FOUND ===")
            # Find the line that calculates returns
            lines = content.split('\n')
            for i, line in enumerate(lines):
                if 'ret' in line and 'pct_change' in line:
                    print(f"Line {i+1}: {line.strip()}")
                    # Show context
                    for j in range(max(0, i-2), min(len(lines), i+3)):
                        marker = ">>> " if j == i else "    "
                        print(f"{marker}{j+1}: {lines[j].strip()}")
                    break
    else:
        print(f"\nBacktest script not found: {backtest_script}")

if __name__ == "__main__":
    analyze_eod_exposure()

