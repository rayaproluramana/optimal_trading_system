#!/usr/bin/env python3
"""
Update Data Source with October 23rd, 2025 Data
==============================================

Fetch fresh data from Yahoo Finance and update our local data source.
"""

import yfinance as yf
import pandas as pd
from datetime import datetime, timedelta
import os

def fetch_yahoo_data(symbols, start_date, end_date):
    """Fetch data from Yahoo Finance."""
    print(f"📊 Fetching data from Yahoo Finance for {len(symbols)} symbols...")
    print(f"📅 Date range: {start_date} to {end_date}")
    print()
    
    all_data = []
    
    for i, symbol in enumerate(symbols, 1):
        print(f"[{i}/{len(symbols)}] Fetching {symbol}...")
        try:
            ticker = yf.Ticker(symbol)
            hist = ticker.history(start=start_date, end=end_date)
            
            if len(hist) > 0:
                # Convert to our format
                hist['symbol'] = symbol
                hist['date'] = hist.index
                hist = hist.reset_index(drop=True)
                
                # Rename columns to match our format
                hist = hist.rename(columns={
                    'Open': 'open',
                    'High': 'high', 
                    'Low': 'low',
                    'Close': 'close',
                    'Volume': 'volume'
                })
                
                # Add adj_close (same as close for now)
                hist['adj_close'] = hist['close']
                
                all_data.append(hist)
                print(f"   ✅ {len(hist)} records fetched")
            else:
                print(f"   ❌ No data available")
                
        except Exception as e:
            print(f"   ❌ Error: {e}")
    
    if all_data:
        combined_data = pd.concat(all_data, ignore_index=True)
        print(f"\n📊 Total records fetched: {len(combined_data)}")
        return combined_data
    else:
        print("\n❌ No data fetched")
        return None

def update_local_data(new_data):
    """Update local parquet file with new data."""
    print("\n🔄 Updating local data source...")
    
    try:
        # Load existing data
        existing_file = 'data/eod_prices.parquet'
        if os.path.exists(existing_file):
            existing_data = pd.read_parquet(existing_file)
            print(f"📊 Existing data: {len(existing_data)} records")
            
            # Combine with new data
            combined_data = pd.concat([existing_data, new_data], ignore_index=True)
            
            # Remove duplicates (keep latest)
            combined_data = combined_data.drop_duplicates(subset=['symbol', 'date'], keep='last')
            print(f"📊 Combined data: {len(combined_data)} records")
            
            # Save updated data
            combined_data.to_parquet(existing_file, index=False)
            print(f"✅ Updated {existing_file}")
            
            return combined_data
        else:
            print(f"❌ {existing_file} not found")
            return None
            
    except Exception as e:
        print(f"❌ Error updating data: {e}")
        return None

def generate_oct23_recommendations():
    """Generate recommendations for October 23rd."""
    print("\n🎯 Generating October 23rd recommendations...")
    
    try:
        # Run backtest for October 23rd
        import subprocess
        result = subprocess.run([
            'python', 'scripts/run_execution_fixed_patch_kit.py',
            '--config', 'config/champion_v2_execution_fixed_patch_kit.yaml',
            '--start-date', '2025-10-23',
            '--end-date', '2025-10-23'
        ], capture_output=True, text=True)
        
        if result.returncode == 0:
            print("✅ Backtest completed successfully")
            
            # Generate recommendations
            rec_result = subprocess.run([
                'python', 'scripts/reco_from_signals.py',
                '--signals_csv', 'results/signals_2025-10-24.csv',
                '--output', 'results/oct23_fresh_recommendations.md'
            ], capture_output=True, text=True)
            
            if rec_result.returncode == 0:
                print("✅ Fresh recommendations generated")
            else:
                print("❌ Failed to generate recommendations")
        else:
            print("❌ Backtest failed")
            print("Error:", result.stderr)
            
    except Exception as e:
        print(f"❌ Error generating recommendations: {e}")

def main():
    """Main function."""
    print("=" * 70)
    print("🔄 UPDATING DATA SOURCE WITH OCTOBER 23RD, 2025 DATA")
    print("=" * 70)
    print()
    
    # Key symbols to update
    symbols = [
        'DCBBANK.NS', 'CIPLA.NS', 'RELIANCE.NS', 'TCS.NS', 'HDFCBANK.NS',
        'INFY.NS', 'HINDUNILVR.NS', 'ITC.NS', 'SBIN.NS', 'BHARTIARTL.NS'
    ]
    
    # Fetch data for October 23rd and 24th
    start_date = '2025-10-23'
    end_date = '2025-10-25'  # Include 24th as well
    
    # Fetch data
    new_data = fetch_yahoo_data(symbols, start_date, end_date)
    
    if new_data is not None:
        # Update local data
        updated_data = update_local_data(new_data)
        
        if updated_data is not None:
            print(f"\n📊 Data update summary:")
            print(f"   Latest date: {updated_data['date'].max()}")
            print(f"   Total symbols: {updated_data['symbol'].nunique()}")
            print(f"   Total records: {len(updated_data)}")
            
            # Generate fresh recommendations
            generate_oct23_recommendations()
        else:
            print("\n❌ Failed to update local data")
    else:
        print("\n❌ Failed to fetch new data")
    
    print("\n" + "=" * 70)
    print("✅ DATA UPDATE COMPLETE")
    print("=" * 70)

if __name__ == "__main__":
    main()

