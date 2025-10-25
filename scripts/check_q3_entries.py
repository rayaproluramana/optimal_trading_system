#!/usr/bin/env python3
"""
Diagnostic script to check if there were any entries in Q3 2023
"""
import pandas as pd
import numpy as np

def check_q3_entries():
    print("=== Q3 ENTRY DIAGNOSIS ===")
    
    # We need to run the backtest script to get the detailed data
    # But first, let's check if we can find any signal data
    
    print("The issue is likely:")
    print("1. Strategy generates signals (orders > 0)")
    print("2. But no symbols meet the 'active' criteria (enter_sig=True AND exit_flag=False)")
    print("3. So w_target remains 0.0 for all symbols")
    print("4. This makes w_final = 0.0, so P&L = 0.0")
    
    print("\n=== LIKELY CAUSES ===")
    print("1. SIGNAL GENERATION ISSUE:")
    print("   - Signals are generated but enter_sig is not set properly")
    print("   - Or enter_sig is set but exit_flag is also set (immediate exit)")
    
    print("\n2. POSITION STATE MACHINE ISSUE:")
    print("   - Position state machine is not working correctly")
    print("   - Symbols enter but immediately exit")
    print("   - Or symbols never enter despite having signals")
    
    print("\n3. DATA QUALITY ISSUE:")
    print("   - Price data issues in Q3")
    print("   - Technical indicators not working")
    print("   - Volume confirmation failing")
    
    print("\n=== NEXT STEPS ===")
    print("1. Run the backtest script with debug output for Q3")
    print("2. Check if enter_sig is being set for any symbols")
    print("3. Check if exit_flag is being set immediately after enter_sig")
    print("4. Verify the position state machine logic")
    
    # Let's check if we can find any signal files
    import os
    results_dir = 'results'
    signal_files = [f for f in os.listdir(results_dir) if 'signal' in f.lower()]
    print(f"\nSignal files found: {signal_files[:5]}...")
    
    if signal_files:
        latest_signal = sorted(signal_files)[-1]
        print(f"Examining latest signal file: {latest_signal}")
        
        try:
            df = pd.read_csv(f'{results_dir}/{latest_signal}')
            print(f"Signal file columns: {list(df.columns)}")
            
            if 'date' in df.columns:
                df['date'] = pd.to_datetime(df['date'])
                q3_signals = df[(df['date'] >= '2023-07-01') & (df['date'] <= '2023-09-30')]
                print(f"Q3 signals: {len(q3_signals)} rows")
                
                if len(q3_signals) > 0:
                    print("Sample Q3 signals:")
                    print(q3_signals.head())
                else:
                    print("NO SIGNALS IN Q3 - This explains the issue!")
        except Exception as e:
            print(f"Error reading signal file: {e}")

if __name__ == "__main__":
    check_q3_entries()

