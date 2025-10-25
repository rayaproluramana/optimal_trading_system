#!/usr/bin/env python3
"""
Daily Data Generator for Live Feed
Generates realistic EOD data for paper trading
"""

import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from pathlib import Path
import argparse
import sys

# NIFTY 50 symbols
NIFTY_50_SYMBOLS = [
    "TCS.NS", "RELIANCE.NS", "INFY.NS", "HDFCBANK.NS", "ICICIBANK.NS",
    "LT.NS", "HCLTECH.NS", "ASIANPAINT.NS", "BAJFINANCE.NS", "KOTAKBANK.NS",
    "WIPRO.NS", "BHARTIARTL.NS", "ITC.NS", "MARUTI.NS", "NESTLEIND.NS",
    "ONGC.NS", "POWERGRID.NS", "SUNPHARMA.NS", "TATAMOTORS.NS", "TECHM.NS",
    "TITAN.NS", "ULTRACEMCO.NS", "ADANIPORTS.NS", "APOLLOHOSP.NS", "AXISBANK.NS",
    "BAJAJFINSV.NS", "BAJAJHLDNG.NS", "BPCL.NS", "BRITANNIA.NS", "CIPLA.NS",
    "COALINDIA.NS", "DRREDDY.NS", "EICHERMOT.NS", "GRASIM.NS", "HDFCLIFE.NS",
    "HEROMOTOCO.NS", "HINDALCO.NS", "HINDUNILVR.NS", "INDUSINDBK.NS", "JSWSTEEL.NS",
    "M&M.NS", "NTPC.NS", "SBILIFE.NS", "SBIN.NS", "TATACONSUM.NS",
    "TATASTEEL.NS", "UPL.NS", "DIVISLAB.NS"
]

# Base prices for each symbol (approximate current levels)
BASE_PRICES = {
    "TCS.NS": 3500, "RELIANCE.NS": 2400, "INFY.NS": 1400, "HDFCBANK.NS": 1600,
    "ICICIBANK.NS": 950, "LT.NS": 2800, "HCLTECH.NS": 1300, "ASIANPAINT.NS": 3200,
    "BAJFINANCE.NS": 7000, "KOTAKBANK.NS": 1800, "WIPRO.NS": 450, "BHARTIARTL.NS": 1100,
    "ITC.NS": 480, "MARUTI.NS": 9500, "NESTLEIND.NS": 18000, "ONGC.NS": 180,
    "POWERGRID.NS": 220, "SUNPHARMA.NS": 1200, "TATAMOTORS.NS": 650, "TECHM.NS": 1200,
    "TITAN.NS": 3200, "ULTRACEMCO.NS": 8500, "ADANIPORTS.NS": 1200, "APOLLOHOSP.NS": 5500,
    "AXISBANK.NS": 1100, "BAJAJFINSV.NS": 15000, "BAJAJHLDNG.NS": 6500, "BPCL.NS": 450,
    "BRITANNIA.NS": 4800, "CIPLA.NS": 1200, "COALINDIA.NS": 350, "DRREDDY.NS": 5500,
    "EICHERMOT.NS": 3500, "GRASIM.NS": 1800, "HDFCLIFE.NS": 650, "HEROMOTOCO.NS": 4500,
    "HINDALCO.NS": 450, "HINDUNILVR.NS": 2500, "INDUSINDBK.NS": 1200, "JSWSTEEL.NS": 800,
    "M&M.NS": 1800, "NTPC.NS": 200, "SBILIFE.NS": 1200, "SBIN.NS": 550,
    "TATACONSUM.NS": 1000, "TATASTEEL.NS": 1200, "UPL.NS": 600, "DIVISLAB.NS": 3500
}

def generate_realistic_price(base_price, volatility=0.02):
    """Generate realistic OHLC prices based on base price."""
    # Generate daily return with some volatility
    daily_return = np.random.normal(0, volatility)
    
    # Calculate open price (slight gap from previous close)
    open_price = base_price * (1 + np.random.normal(0, 0.005))
    
    # Calculate close price based on daily return
    close_price = open_price * (1 + daily_return)
    
    # Generate high and low with realistic ranges
    high_low_range = abs(daily_return) + np.random.uniform(0.005, 0.02)
    high_price = max(open_price, close_price) * (1 + high_low_range * np.random.uniform(0.3, 0.7))
    low_price = min(open_price, close_price) * (1 - high_low_range * np.random.uniform(0.3, 0.7))
    
    # Ensure OHLC relationships are valid
    high_price = max(high_price, open_price, close_price)
    low_price = min(low_price, open_price, close_price)
    
    return {
        'open': round(open_price, 2),
        'high': round(high_price, 2),
        'low': round(low_price, 2),
        'close': round(close_price, 2),
        'adj_close': round(close_price, 2)  # Same as close for simplicity
    }

def generate_volume(base_price):
    """Generate realistic volume based on price."""
    # Higher priced stocks typically have lower volume
    base_volume = max(100000, 10000000 / (base_price / 1000))
    
    # Add some randomness
    volume_multiplier = np.random.uniform(0.5, 2.0)
    volume = int(base_volume * volume_multiplier)
    
    return volume

def generate_daily_data(date_str):
    """Generate EOD data for a specific date."""
    data = []
    
    for symbol in NIFTY_50_SYMBOLS:
        base_price = BASE_PRICES.get(symbol, 1000)
        prices = generate_realistic_price(base_price)
        volume = generate_volume(base_price)
        
        data.append({
            'symbol': symbol,
            'date': date_str,
            'open': prices['open'],
            'high': prices['high'],
            'low': prices['low'],
            'close': prices['close'],
            'adj_close': prices['adj_close'],
            'volume': volume
        })
    
    return pd.DataFrame(data)

def main():
    parser = argparse.ArgumentParser(description="Generate daily EOD data for paper trading")
    parser.add_argument("--date", help="Date in YYYY-MM-DD format (default: today)")
    parser.add_argument("--output-dir", default="incoming/eod", help="Output directory")
    parser.add_argument("--symbols", type=int, default=50, help="Number of symbols to generate")
    
    args = parser.parse_args()
    
    # Determine date
    if args.date:
        date_str = args.date
    else:
        date_str = datetime.now().strftime("%Y-%m-%d")
    
    # Create output directory
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    
    # Generate data
    print(f"Generating EOD data for {date_str}...")
    df = generate_daily_data(date_str)
    
    # Limit symbols if requested
    if args.symbols < len(NIFTY_50_SYMBOLS):
        df = df.head(args.symbols)
    
    # Save to CSV
    output_file = output_dir / f"{date_str}.csv"
    df.to_csv(output_file, index=False)
    
    print(f"Generated {len(df)} records for {len(df['symbol'].unique())} symbols")
    print(f"Saved to: {output_file}")
    
    # Show sample
    print("\nSample data:")
    print(df.head())
    
    # Show statistics
    print(f"\nStatistics:")
    print(f"Price range: {df['close'].min():.2f} - {df['close'].max():.2f}")
    print(f"Volume range: {df['volume'].min():,} - {df['volume'].max():,}")
    print(f"Average volume: {df['volume'].mean():,.0f}")

if __name__ == "__main__":
    main()
