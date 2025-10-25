#!/usr/bin/env python3
"""
Verify New Symbols Integration
=============================

Quick verification that COCHINSHIP.NS and MAZDOCK.NS are properly integrated.
"""

import pandas as pd

def verify_integration():
    """Verify the new symbols are properly integrated."""
    print("🔍 Verifying New Symbols Integration")
    print("=" * 50)
    print()
    
    try:
        # Load the updated dataset
        data = pd.read_parquet('data/eod_prices.parquet')
        
        print(f"📊 Universe size: {data['symbol'].nunique()} symbols")
        print(f"📊 Total records: {len(data):,}")
        print(f"📅 Date range: {data['date'].min()} to {data['date'].max()}")
        print()
        
        # Check new symbols
        new_symbols = ['COCHINSHIP.NS', 'MAZDOCK.NS']
        
        for symbol in new_symbols:
            symbol_data = data[data['symbol'] == symbol]
            
            if len(symbol_data) > 0:
                latest_price = symbol_data['close'].iloc[-1]
                latest_date = symbol_data['date'].iloc[-1]
                records = len(symbol_data)
                
                print(f"✅ {symbol}:")
                print(f"   Records: {records:,}")
                print(f"   Latest Price: ₹{latest_price:.2f}")
                print(f"   Latest Date: {latest_date}")
                print(f"   Price Range: ₹{symbol_data['close'].min():.2f} - ₹{symbol_data['close'].max():.2f}")
                print(f"   Avg Volume: {symbol_data['volume'].mean():,.0f}")
                print()
            else:
                print(f"❌ {symbol}: No data found")
                print()
        
        # Check if symbols appear in recent data
        recent_data = data[data['date'] >= '2025-10-20']
        recent_symbols = recent_data['symbol'].unique()
        
        print("📈 Recent Activity Check (Oct 20-24, 2025):")
        for symbol in new_symbols:
            if symbol in recent_symbols:
                recent_records = recent_data[recent_data['symbol'] == symbol]
                print(f"   ✅ {symbol}: {len(recent_records)} recent records")
            else:
                print(f"   ⚠️ {symbol}: No recent records")
        
        print()
        return True
        
    except Exception as e:
        print(f"❌ Error: {e}")
        return False

if __name__ == "__main__":
    verify_integration()

