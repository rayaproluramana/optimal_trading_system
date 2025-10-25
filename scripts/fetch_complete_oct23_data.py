#!/usr/bin/env python3
"""
Fetch Complete October 23rd, 2025 Data for All 142 Symbols
===========================================================

Fetch data from Yahoo Finance for all symbols in our universe for October 23rd, 2025.
"""

import yfinance as yf
import pandas as pd
from datetime import datetime, timedelta
import time
import os

def get_all_symbols():
    """Get all symbols from our universe."""
    df = pd.read_parquet('data/eod_prices.parquet')
    return sorted(df['symbol'].unique().tolist())

def fetch_complete_oct23_data():
    """Fetch October 23rd data for all symbols."""
    print("🔄 Fetching October 23rd, 2025 data for all symbols...")
    print()
    
    # Get all symbols
    all_symbols = get_all_symbols()
    print(f"📊 Total symbols to fetch: {len(all_symbols)}")
    print()
    
    all_data = []
    successful = 0
    failed = 0
    
    for i, symbol in enumerate(all_symbols, 1):
        print(f"[{i:3d}/{len(all_symbols)}] Fetching {symbol}...", end=" ")
        
        try:
            ticker = yf.Ticker(symbol)
            
            # Fetch data for October 23rd specifically
            hist = ticker.history(start='2025-10-23', end='2025-10-24')
            
            if len(hist) > 0:
                # Get October 23rd data
                oct23_data = hist[hist.index.date == pd.to_datetime('2025-10-23').date()]
                
                if len(oct23_data) > 0:
                    # Convert to our format
                    row = oct23_data.iloc[0]
                    
                    data_row = {
                        'symbol': symbol,
                        'date': pd.to_datetime('2025-10-23'),
                        'open': row['Open'],
                        'high': row['High'],
                        'low': row['Low'],
                        'close': row['Close'],
                        'volume': row['Volume'],
                        'adj_close': row['Close']  # Same as close for now
                    }
                    
                    all_data.append(data_row)
                    successful += 1
                    print(f"✅ ₹{row['Close']:.2f}")
                else:
                    failed += 1
                    print("❌ No Oct 23 data")
            else:
                failed += 1
                print("❌ No data")
                
        except Exception as e:
            failed += 1
            print(f"❌ Error: {str(e)[:30]}...")
        
        # Rate limiting - small delay to avoid overwhelming Yahoo Finance
        if i % 10 == 0:
            time.sleep(1)
    
    print(f"\n📊 Fetch Summary:")
    print(f"   Successful: {successful}")
    print(f"   Failed: {failed}")
    print(f"   Total: {len(all_symbols)}")
    
    if all_data:
        df_new = pd.DataFrame(all_data)
        print(f"\n📈 Data Summary:")
        print(f"   Records: {len(df_new)}")
        print(f"   Date: {df_new['date'].iloc[0].strftime('%Y-%m-%d')}")
        print(f"   Price range: ₹{df_new['close'].min():.2f} - ₹{df_new['close'].max():.2f}")
        
        return df_new
    else:
        print("\n❌ No data fetched")
        return None

def update_complete_dataset(new_data):
    """Update the complete dataset with October 23rd data."""
    print("\n🔄 Updating complete dataset...")
    
    try:
        # Load existing data
        existing_file = 'data/eod_prices.parquet'
        existing_data = pd.read_parquet(existing_file)
        print(f"📊 Existing data: {len(existing_data)} records")
        
        # Remove any existing October 23rd data
        existing_data = existing_data[existing_data['date'].dt.date != pd.to_datetime('2025-10-23').date()]
        print(f"📊 After removing old Oct 23 data: {len(existing_data)} records")
        
        # Add new October 23rd data
        combined_data = pd.concat([existing_data, new_data], ignore_index=True)
        print(f"📊 Combined data: {len(combined_data)} records")
        
        # Save updated data
        combined_data.to_parquet(existing_file, index=False)
        print(f"✅ Updated {existing_file}")
        
        # Verify the update
        verify_data = pd.read_parquet(existing_file)
        oct23_count = len(verify_data[verify_data['date'].dt.date == pd.to_datetime('2025-10-23').date()])
        print(f"📊 Verification: {oct23_count} records for October 23rd")
        
        return combined_data
        
    except Exception as e:
        print(f"❌ Error updating dataset: {e}")
        return None

def run_oct23_backtest():
    """Run backtest for October 23rd with complete data."""
    print("\n🎯 Running backtest for October 23rd...")
    
    try:
        import subprocess
        
        # Run the backtest
        result = subprocess.run([
            'python', 'scripts/run_execution_fixed_patch_kit.py',
            '--config', 'config/champion_v2_execution_fixed_patch_kit.yaml',
            '--start-date', '2025-10-23',
            '--end-date', '2025-10-23'
        ], capture_output=True, text=True, timeout=300)
        
        if result.returncode == 0:
            print("✅ Backtest completed successfully")
            
            # Check if signals were generated
            signals_file = 'results/signals_2025-10-24.csv'
            if os.path.exists(signals_file):
                signals_df = pd.read_csv(signals_file)
                oct23_signals = signals_df[signals_df['date'] == '2025-10-23']
                print(f"📊 Generated {len(oct23_signals)} signals for October 23rd")
                
                if len(oct23_signals) > 0:
                    buy_signals = oct23_signals[oct23_signals['rec_type'] == 'BUY']
                    sell_signals = oct23_signals[oct23_signals['rec_type'] == 'SELL']
                    print(f"   BUY signals: {len(buy_signals)}")
                    print(f"   SELL signals: {len(sell_signals)}")
                    
                    return True
                else:
                    print("❌ No signals generated")
                    return False
            else:
                print("❌ Signals file not found")
                return False
        else:
            print("❌ Backtest failed")
            print("Error:", result.stderr[:500])
            return False
            
    except Exception as e:
        print(f"❌ Error running backtest: {e}")
        return False

def generate_final_recommendations():
    """Generate final recommendations for October 23rd."""
    print("\n📄 Generating final recommendations...")
    
    try:
        import subprocess
        
        result = subprocess.run([
            'python', 'scripts/reco_from_signals.py',
            '--signals_csv', 'results/signals_2025-10-24.csv',
            '--output', 'results/oct23_final_recommendations.md'
        ], capture_output=True, text=True)
        
        if result.returncode == 0:
            print("✅ Final recommendations generated")
            print("📄 Saved to: results/oct23_final_recommendations.md")
            return True
        else:
            print("❌ Failed to generate recommendations")
            print("Error:", result.stderr)
            return False
            
    except Exception as e:
        print(f"❌ Error generating recommendations: {e}")
        return False

def main():
    """Main function."""
    print("=" * 80)
    print("🔄 COMPLETE OCTOBER 23RD, 2025 DATA FETCH")
    print("=" * 80)
    print()
    
    # Step 1: Fetch complete data
    new_data = fetch_complete_oct23_data()
    
    if new_data is not None:
        # Step 2: Update dataset
        updated_data = update_complete_dataset(new_data)
        
        if updated_data is not None:
            # Step 3: Run backtest
            backtest_success = run_oct23_backtest()
            
            if backtest_success:
                # Step 4: Generate recommendations
                rec_success = generate_final_recommendations()
                
                if rec_success:
                    print("\n" + "=" * 80)
                    print("✅ COMPLETE SUCCESS!")
                    print("=" * 80)
                    print()
                    print("🎯 October 23rd, 2025 recommendations are ready!")
                    print("📄 Check: results/oct23_final_recommendations.md")
                    print()
                    print("📊 Data Summary:")
                    print(f"   Symbols with Oct 23 data: {len(new_data)}")
                    print(f"   Total dataset records: {len(updated_data)}")
                    print(f"   Latest date: {updated_data['date'].max()}")
                else:
                    print("\n❌ Failed to generate final recommendations")
            else:
                print("\n❌ Backtest failed")
        else:
            print("\n❌ Failed to update dataset")
    else:
        print("\n❌ Failed to fetch data")
    
    print("\n" + "=" * 80)

if __name__ == "__main__":
    main()

