#!/usr/bin/env python3
"""
Check Data Availability for October 23rd, 2025
=============================================

Check both NSE and Yahoo Finance for October 23rd, 2025 data availability.
"""

import yfinance as yf
import pandas as pd
from datetime import datetime, timedelta
import requests
import json

def check_yahoo_finance_data():
    """Check Yahoo Finance for October 23rd, 2025 data."""
    print("🔍 Checking Yahoo Finance for October 23rd, 2025 data...")
    print()
    
    symbols = ['DCBBANK.NS', 'CIPLA.NS', 'RELIANCE.NS', 'TCS.NS']
    
    for symbol in symbols:
        print(f"📊 {symbol}:")
        try:
            ticker = yf.Ticker(symbol)
            
            # Get data for the last week
            hist = ticker.history(start='2025-10-20', end='2025-10-25')
            
            if len(hist) > 0:
                print("Available dates:")
                for date in hist.index:
                    print(f"  {date.strftime('%Y-%m-%d %A')}: ₹{hist.loc[date, 'Close']:.2f}")
                
                # Check specifically for October 23rd
                oct23_data = hist[hist.index.date == pd.to_datetime('2025-10-23').date()]
                if len(oct23_data) > 0:
                    print(f"✅ October 23rd data available: ₹{oct23_data['Close'].iloc[0]:.2f}")
                else:
                    print("❌ No October 23rd data")
            else:
                print("❌ No data available")
                
        except Exception as e:
            print(f"❌ Error: {e}")
        
        print()

def check_nse_data():
    """Check NSE website for October 23rd, 2025 data."""
    print("🔍 Checking NSE website for October 23rd, 2025 data...")
    print()
    
    # NSE API endpoints
    nse_urls = {
        'market_status': 'https://www.nseindia.com/api/marketStatus',
        'holiday_calendar': 'https://www.nseindia.com/api/holiday-master?type=trading',
        'equity_list': 'https://www.nseindia.com/api/equity-stockIndices?index=SECURITIES%20IN%20F%26O'
    }
    
    try:
        # Check market status
        print("📅 Checking NSE market status...")
        response = requests.get(nse_urls['market_status'], timeout=10)
        if response.status_code == 200:
            data = response.json()
            print(f"Market Status: {data}")
        else:
            print(f"❌ Could not fetch market status: {response.status_code}")
            
    except Exception as e:
        print(f"❌ Error checking NSE: {e}")
    
    print()

def check_local_data_source():
    """Check our local data source."""
    print("🔍 Checking local data source...")
    print()
    
    try:
        df = pd.read_parquet('data/eod_prices.parquet')
        
        print(f"📊 Local data summary:")
        print(f"   Total records: {len(df)}")
        print(f"   Date range: {df['date'].min()} to {df['date'].max()}")
        print(f"   Unique symbols: {df['symbol'].nunique()}")
        print()
        
        # Check recent dates
        recent_dates = df['date'].dt.date.unique()[-10:]
        print("📅 Recent dates in local data:")
        for date in recent_dates:
            count = len(df[df['date'].dt.date == date])
            print(f"   {date}: {count} records")
        
        print()
        
        # Check specific symbols
        symbols_to_check = ['DCBBANK.NS', 'CIPLA.NS']
        for symbol in symbols_to_check:
            symbol_data = df[df['symbol'] == symbol]
            if len(symbol_data) > 0:
                latest_date = symbol_data['date'].max()
                latest_price = symbol_data[symbol_data['date'] == latest_date]['close'].iloc[0]
                print(f"📈 {symbol}: Latest {latest_date.strftime('%Y-%m-%d')} - ₹{latest_price:.2f}")
            else:
                print(f"❌ {symbol}: No data found")
        
    except Exception as e:
        print(f"❌ Error reading local data: {e}")
    
    print()

def check_market_calendar():
    """Check if October 23rd, 2025 was a trading day."""
    print("📅 Checking if October 23rd, 2025 was a trading day...")
    print()
    
    oct23 = datetime(2025, 10, 23)
    oct22 = datetime(2025, 10, 22)
    oct21 = datetime(2025, 10, 21)
    
    print(f"October 21st, 2025: {oct21.strftime('%A')} - Trading day (data available)")
    print(f"October 22nd, 2025: {oct22.strftime('%A')} - Unknown (no data)")
    print(f"October 23rd, 2025: {oct23.strftime('%A')} - Should be trading day")
    print()
    
    # Check if it's a holiday
    print("🔍 Possible reasons for missing October 23rd data:")
    print("   1. Market holiday (unlikely for Thursday)")
    print("   2. Data source not updated")
    print("   3. Data pipeline issue")
    print("   4. API rate limiting")
    print("   5. Data provider issue")
    print()

def suggest_data_update():
    """Suggest how to update data."""
    print("🚀 Suggestions to get October 23rd data:")
    print()
    print("1. 📊 Yahoo Finance Update:")
    print("   ```python")
    print("   import yfinance as yf")
    print("   ticker = yf.Ticker('DCBBANK.NS')")
    print("   data = ticker.history(start='2025-10-23', end='2025-10-24')")
    print("   ```")
    print()
    print("2. 🔄 Refresh Data Pipeline:")
    print("   - Check data source configuration")
    print("   - Run data update script")
    print("   - Verify API connections")
    print()
    print("3. 📈 Manual Data Entry:")
    print("   - Get current prices from NSE website")
    print("   - Update eod_prices.parquet manually")
    print("   - Re-run backtest")
    print()

def main():
    """Main function."""
    print("=" * 70)
    print("🔍 DATA AVAILABILITY CHECK FOR OCTOBER 23RD, 2025")
    print("=" * 70)
    print()
    
    # Check different data sources
    check_yahoo_finance_data()
    check_nse_data()
    check_local_data_source()
    check_market_calendar()
    suggest_data_update()
    
    print("=" * 70)
    print("📋 SUMMARY")
    print("=" * 70)
    print()
    print("✅ Yahoo Finance: Check for real-time data availability")
    print("✅ NSE Website: Verify market status and trading days")
    print("✅ Local Data: Currently only has data up to October 21st")
    print("✅ Market Calendar: October 23rd should be a trading day")
    print()
    print("🎯 Next Steps:")
    print("   1. Verify Yahoo Finance has October 23rd data")
    print("   2. Update local data source if available")
    print("   3. Generate fresh recommendations")
    print()

if __name__ == "__main__":
    main()