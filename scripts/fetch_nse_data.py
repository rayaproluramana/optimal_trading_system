#!/usr/bin/env python3
"""
Fetch Real NSE Data from Yahoo Finance
=====================================
Downloads historical data for major NSE stocks and creates a proper dataset.
"""

import pandas as pd
import yfinance as yf
import numpy as np
from datetime import datetime, timedelta
import time
from pathlib import Path


def fetch_nse_data():
    """Fetch real NSE data for major stocks."""
    
    # Major NSE stocks (NIFTY 50 components)
    symbols = [
        "RELIANCE.NS", "TCS.NS", "HDFCBANK.NS", "INFY.NS", "HINDUNILVR.NS",
        "ITC.NS", "SBIN.NS", "BHARTIARTL.NS", "KOTAKBANK.NS", "LT.NS",
        "HDFCBANK.NS", "ASIANPAINT.NS", "MARUTI.NS", "AXISBANK.NS", "NESTLEIND.NS",
        "WIPRO.NS", "ULTRACEMCO.NS", "SUNPHARMA.NS", "TITAN.NS", "POWERGRID.NS",
        "NTPC.NS", "ONGC.NS", "COALINDIA.NS", "TECHM.NS", "TATAMOTORS.NS",
        "BAJFINANCE.NS", "BAJAJFINSV.NS", "DRREDDY.NS", "CIPLA.NS", "GRASIM.NS",
        "JSWSTEEL.NS", "TATASTEEL.NS", "BRITANNIA.NS", "HEROMOTOCO.NS", "EICHERMOT.NS",
        "DIVISLAB.NS", "APOLLOHOSP.NS", "HCLTECH.NS", "ADANIPORTS.NS", "INDUSINDBK.NS",
        "BAJAJ-AUTO.NS", "TATACONSUM.NS", "BPCL.NS", "IOC.NS", "SHREECEM.NS",
        "UPL.NS", "HINDALCO.NS", "VEDL.NS", "JINDALSTEL.NS", "TATAPOWER.NS"
    ]
    
    print(f"Fetching data for {len(symbols)} NSE stocks...")
    
    # Date range: 3 years of data
    end_date = datetime.now()
    start_date = end_date - timedelta(days=3*365)
    
    all_data = []
    
    for i, symbol in enumerate(symbols):
        try:
            print(f"Fetching {symbol} ({i+1}/{len(symbols)})...")
            
            # Download data
            ticker = yf.Ticker(symbol)
            data = ticker.history(start=start_date, end=end_date)
            
            if data.empty:
                print(f"  No data for {symbol}")
                continue
            
            # Clean symbol name (remove .NS suffix)
            clean_symbol = symbol.replace(".NS", "")
            
            # Reset index to get date as column
            data = data.reset_index()
            data['symbol'] = clean_symbol
            
            # Rename columns to match our expected format
            data = data.rename(columns={
                'Date': 'date',
                'Open': 'open',
                'High': 'high', 
                'Low': 'low',
                'Close': 'close',
                'Volume': 'volume'
            })
            
            # Calculate additional fields
            data['adv_20d'] = data['volume'].rolling(20).mean()
            data['spread_bps'] = ((data['high'] - data['low']) / data['close'] * 10000).fillna(10)
            
            # Add sector mapping (simplified)
            sector_map = {
                'RELIANCE': 'Energy', 'ONGC': 'Energy', 'COALINDIA': 'Energy', 'BPCL': 'Energy', 'IOC': 'Energy',
                'TCS': 'Technology', 'INFY': 'Technology', 'WIPRO': 'Technology', 'TECHM': 'Technology', 'HCLTECH': 'Technology',
                'HDFCBANK': 'Financials', 'SBIN': 'Financials', 'KOTAKBANK': 'Financials', 'AXISBANK': 'Financials', 'INDUSINDBK': 'Financials',
                'HINDUNILVR': 'Consumer', 'ITC': 'Consumer', 'NESTLEIND': 'Consumer', 'BRITANNIA': 'Consumer', 'TATACONSUM': 'Consumer',
                'MARUTI': 'Automotive', 'TATAMOTORS': 'Automotive', 'HEROMOTOCO': 'Automotive', 'EICHERMOT': 'Automotive', 'BAJAJ-AUTO': 'Automotive',
                'BHARTIARTL': 'Telecom', 'POWERGRID': 'Utilities', 'NTPC': 'Utilities', 'TATAPOWER': 'Utilities',
                'ASIANPAINT': 'Materials', 'ULTRACEMCO': 'Materials', 'GRASIM': 'Materials', 'JSWSTEEL': 'Materials', 'TATASTEEL': 'Materials', 'HINDALCO': 'Materials', 'VEDL': 'Materials', 'JINDALSTEL': 'Materials', 'SHREECEM': 'Materials',
                'SUNPHARMA': 'Healthcare', 'DRREDDY': 'Healthcare', 'CIPLA': 'Healthcare', 'DIVISLAB': 'Healthcare', 'APOLLOHOSP': 'Healthcare',
                'TITAN': 'Consumer', 'BAJFINANCE': 'Financials', 'BAJAJFINSV': 'Financials', 'UPL': 'Materials', 'ADANIPORTS': 'Infrastructure', 'LT': 'Infrastructure'
            }
            
            data['sector'] = sector_map.get(clean_symbol, 'Other')
            
            # Calculate forward returns (what we're trying to predict)
            data['forward_return'] = data['close'].pct_change(5).shift(-5)  # 5-day forward return
            
            # Add asof column for PIT checks
            data['asof'] = data['date']
            
            # Keep only required columns
            required_cols = ['symbol', 'date', 'open', 'high', 'low', 'close', 'volume', 'adv_20d', 'spread_bps', 'sector', 'forward_return', 'asof']
            data = data[required_cols]
            
            # Remove rows with missing data
            data = data.dropna()
            
            all_data.append(data)
            
            # Rate limiting to avoid API limits
            time.sleep(0.1)
            
        except Exception as e:
            print(f"  Error fetching {symbol}: {e}")
            continue
    
    if not all_data:
        raise ValueError("No data fetched successfully")
    
    # Combine all data
    df = pd.concat(all_data, ignore_index=True)
    
    # Sort by symbol and date
    df = df.sort_values(['symbol', 'date']).reset_index(drop=True)
    
    # Remove any remaining NaN values
    df = df.dropna()
    
    print(f"\nSuccessfully fetched {len(df)} rows of data")
    print(f"Date range: {df['date'].min()} to {df['date'].max()}")
    print(f"Symbols: {df['symbol'].nunique()}")
    print(f"Sectors: {df['sector'].value_counts().to_dict()}")
    
    return df


def main():
    """Main function to fetch and save NSE data."""
    try:
        # Fetch data
        df = fetch_nse_data()
        
        # Save to parquet
        output_path = Path("data/prices.parquet")
        output_path.parent.mkdir(parents=True, exist_ok=True)
        
        df.to_parquet(output_path, index=False)
        print(f"\nData saved to: {output_path}")
        
        # Show sample
        print("\nSample data:")
        print(df.head(10))
        
        # Show data quality
        print(f"\nData quality:")
        print(f"  Total rows: {len(df)}")
        print(f"  Date range: {df['date'].min()} to {df['date'].max()}")
        print(f"  Symbols: {df['symbol'].nunique()}")
        print(f"  Missing values: {df.isnull().sum().sum()}")
        print(f"  Forward returns range: {df['forward_return'].min():.4f} to {df['forward_return'].max():.4f}")
        
    except Exception as e:
        print(f"Error: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()