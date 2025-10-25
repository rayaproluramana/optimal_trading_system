#!/usr/bin/env python3
"""
Check for October 23rd data and generate fresh trading candidates
"""

import pandas as pd
from datetime import datetime

def check_data_status():
    """Check current data status and look for October 23rd data."""
    df = pd.read_parquet('data/eod_prices.parquet')
    
    print("Updated data range:")
    print("From:", df['date'].min())
    print("To:", df['date'].max())
    
    print("\nChecking for October 23rd data:")
    oct23_data = df[df['date'].dt.date == pd.to_datetime('2025-10-23').date()]
    print("October 23rd records:", len(oct23_data))
    
    if len(oct23_data) > 0:
        print("October 23rd symbols:", oct23_data['symbol'].nunique())
        print("\nSample October 23rd data:")
        print(oct23_data[['symbol', 'close']].head())
        
        # Check our trading candidates
        dcb_oct23 = oct23_data[oct23_data['symbol'] == 'DCBBANK.NS']
        cipla_oct23 = oct23_data[oct23_data['symbol'] == 'CIPLA.NS']
        
        print("\nTrading candidates on October 23rd:")
        if len(dcb_oct23) > 0:
            print(f"DCB Bank: ₹{dcb_oct23['close'].iloc[0]:.2f}")
        else:
            print("DCB Bank: No data")
            
        if len(cipla_oct23) > 0:
            print(f"Cipla: ₹{cipla_oct23['close'].iloc[0]:.2f}")
        else:
            print("Cipla: No data")
            
        # Generate fresh trading candidates
        print("\nGenerating fresh trading candidates...")
        try:
            import subprocess
            result = subprocess.run([
                'python', 'scripts/run_execution_fixed_patch_kit.py',
                '--config', 'config/champion_v2_execution_fixed_patch_kit.yaml',
                '--start-date', '2025-10-23',
                '--end-date', '2025-10-23'
            ], capture_output=True, text=True)
            
            if result.returncode == 0:
                print("✅ Successfully generated fresh signals for October 23rd")
                
                # Generate recommendations
                rec_result = subprocess.run([
                    'python', 'scripts/reco_from_signals.py',
                    '--signals_csv', 'results/signals_2025-10-24.csv',
                    '--output', 'results/oct23_trading_candidates.md'
                ], capture_output=True, text=True)
                
                if rec_result.returncode == 0:
                    print("✅ Generated fresh trading recommendations")
                else:
                    print("❌ Failed to generate recommendations")
                    
            else:
                print("❌ Failed to generate fresh signals")
                print("Error:", result.stderr)
                
        except Exception as e:
            print(f"Error trying to generate fresh data: {e}")
    else:
        print("No October 23rd data found")
        
        # Check if we can extend the data range
        print("\nTrying to extend data range...")
        try:
            # Try to run backtest with extended range
            import subprocess
            result = subprocess.run([
                'python', 'scripts/run_execution_fixed_patch_kit.py',
                '--config', 'config/champion_v2_execution_fixed_patch_kit.yaml',
                '--start-date', '2025-10-23',
                '--end-date', '2025-10-23'
            ], capture_output=True, text=True)
            
            if result.returncode == 0:
                print("✅ Successfully generated October 23rd data")
                # Re-run the check
                check_data_status()
            else:
                print("❌ Failed to generate October 23rd data")
                print("Error:", result.stderr)
                
        except Exception as e:
            print(f"Error trying to generate data: {e}")

if __name__ == "__main__":
    check_data_status()
