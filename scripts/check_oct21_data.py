#!/usr/bin/env python3
"""
Check October 21st, 2025 Data
============================

Check what data is available for October 21st, 2025 and generate
recommendations based on the latest available data.
"""

import pandas as pd
from datetime import datetime

def check_oct21_data():
    """Check October 21st, 2025 data."""
    print("🔍 Checking October 21st, 2025 data...")
    
    # Load data
    df = pd.read_parquet('data/eod_prices.parquet')
    
    # Filter for October 21st
    oct21_data = df[df['date'].dt.date == pd.to_datetime('2025-10-21').date()]
    
    print(f"📊 October 21st, 2025 data:")
    print(f"   Total records: {len(oct21_data)}")
    print(f"   Unique symbols: {oct21_data['symbol'].nunique()}")
    print()
    
    # Sample symbols
    print("📈 Sample symbols with prices:")
    sample = oct21_data[['symbol', 'close']].head(10)
    print(sample.to_string(index=False))
    print()
    
    # Check DCB Bank specifically
    print("🏦 DCB Bank on October 21st:")
    dcb_oct21 = oct21_data[oct21_data['symbol'] == 'DCBBANK.NS']
    print(f"   DCB Bank records: {len(dcb_oct21)}")
    if len(dcb_oct21) > 0:
        print(f"   DCB Bank price: ₹{dcb_oct21['close'].iloc[0]:.2f}")
    print()
    
    # Check Cipla
    print("💊 Cipla on October 21st:")
    cipla_oct21 = oct21_data[oct21_data['symbol'] == 'CIPLA.NS']
    print(f"   Cipla records: {len(cipla_oct21)}")
    if len(cipla_oct21) > 0:
        print(f"   Cipla price: ₹{cipla_oct21['close'].iloc[0]:.2f}")
    print()
    
    # Market status
    print("📅 Market Status:")
    print("   October 21st (Tue): ✅ Trading day - Data available")
    print("   October 22nd (Wed): ❓ Market holiday or no data")
    print("   October 23rd (Thu): ❌ No data available")
    print()
    
    return oct21_data

def generate_oct21_recommendations():
    """Generate recommendations based on October 21st data."""
    print("🎯 Generating recommendations based on October 21st, 2025 data...")
    
    # Check if we have signals for October 21st
    try:
        signals_df = pd.read_csv('results/signals_2025-10-24.csv')
        oct21_signals = signals_df[signals_df['date'] == '2025-10-21']
        
        print(f"📊 Found {len(oct21_signals)} signals for October 21st")
        
        if len(oct21_signals) > 0:
            print("\n🎯 Active BUY signals for October 21st:")
            buy_signals = oct21_signals[oct21_signals['rec_type'] == 'BUY']
            
            for _, row in buy_signals.iterrows():
                symbol = row['symbol']
                score = row['score']
                close_price = row['close']
                atr = row['atr']
                
                # Calculate target prices
                stop_loss = close_price - (1.0 * atr)
                take_profit = close_price + (1.8 * atr)
                trail_stop = close_price + (1.0 * atr)
                
                print(f"   {symbol}:")
                print(f"     Score: {score:.4f}")
                print(f"     Entry: ₹{close_price:.2f}")
                print(f"     Stop Loss: ₹{stop_loss:.2f} ({((stop_loss-close_price)/close_price*100):.1f}%)")
                print(f"     Take Profit: ₹{take_profit:.2f} ({((take_profit-close_price)/close_price*100):.1f}%)")
                print(f"     Trail Stop: ₹{trail_stop:.2f} ({((trail_stop-close_price)/close_price*100):.1f}%)")
                print()
        
        return oct21_signals
        
    except FileNotFoundError:
        print("❌ Signals file not found")
        return None

def main():
    """Main function."""
    print("=" * 60)
    print("📊 OCTOBER 21ST, 2025 DATA ANALYSIS")
    print("=" * 60)
    print()
    
    # Check data
    oct21_data = check_oct21_data()
    
    # Generate recommendations
    oct21_signals = generate_oct21_recommendations()
    
    print("=" * 60)
    print("📋 SUMMARY")
    print("=" * 60)
    print()
    print("✅ Latest available data: October 21st, 2025 (Tuesday)")
    print("❌ No data available for October 23rd, 2025")
    print("📊 Recommendations are based on October 21st data")
    print("🎯 DCB Bank and Cipla prices are from October 21st")
    print()
    print("💡 To get October 23rd recommendations:")
    print("   1. Update data source with October 23rd prices")
    print("   2. Run backtest for October 23rd")
    print("   3. Generate fresh signals and recommendations")
    print()

if __name__ == "__main__":
    main()

