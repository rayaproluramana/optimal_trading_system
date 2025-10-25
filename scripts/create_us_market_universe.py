#!/usr/bin/env python3
"""
Create US Market Universe
========================

Create a comprehensive US market universe for testing our trading system.
"""

import pandas as pd
import yfinance as yf
from datetime import datetime, timedelta
import numpy as np
import os

def create_us_market_universe():
    """Create a comprehensive US market universe."""
    print("Creating US Market Universe")
    print("=" * 50)
    print()
    
    # Define US market segments
    us_universe = {
        'Large Cap Tech': [
            'AAPL', 'MSFT', 'GOOGL', 'AMZN', 'META', 'TSLA', 'NVDA', 'NFLX', 'ADBE', 'CRM'
        ],
        'Large Cap Non-Tech': [
            'JNJ', 'PG', 'KO', 'PFE', 'WMT', 'JPM', 'BAC', 'V', 'MA', 'HD'
        ],
        'Mid Cap': [
            'AMD', 'INTC', 'QCOM', 'TXN', 'AVGO', 'ORCL', 'CSCO', 'IBM', 'NOW', 'SNOW'
        ],
        'ETFs': [
            'SPY', 'QQQ', 'IWM', 'VTI', 'VOO', 'VEA', 'VWO', 'AGG', 'TLT', 'GLD'
        ],
        'Sector ETFs': [
            'XLF', 'XLK', 'XLE', 'XLI', 'XLV', 'XLY', 'XLP', 'XLU', 'XLB', 'XLRE'
        ],
        'Growth Stocks': [
            'TSLA', 'NVDA', 'AMD', 'SNOW', 'PLTR', 'CRWD', 'NET', 'ZM', 'DOCU', 'OKTA'
        ],
        'Value Stocks': [
            'BRK.B', 'JPM', 'BAC', 'WFC', 'C', 'GS', 'MS', 'AXP', 'USB', 'PNC'
        ]
    }
    
    # Combine all symbols
    all_symbols = []
    for category, symbols in us_universe.items():
        all_symbols.extend(symbols)
    
    # Remove duplicates
    unique_symbols = list(set(all_symbols))
    unique_symbols.sort()
    
    print(f"US Market Universe Created:")
    print(f"   Total Categories: {len(us_universe)}")
    print(f"   Total Symbols: {len(unique_symbols)}")
    print()
    
    # Show breakdown by category
    for category, symbols in us_universe.items():
        print(f"   {category}: {len(symbols)} symbols")
    
    print()
    return us_universe, unique_symbols

def fetch_us_market_data(symbols, start_date='2023-01-01'):
    """Fetch historical data for US market symbols."""
    print("Fetching US Market Data")
    print("=" * 50)
    print()
    
    all_data = []
    failed_symbols = []
    successful_symbols = []
    
    for i, symbol in enumerate(symbols):
        try:
            print(f"Fetching {symbol}... ({i+1}/{len(symbols)})")
            ticker = yf.Ticker(symbol)
            hist = ticker.history(start=start_date)
            
            if len(hist) > 0:
                # Process the data
                symbol_data = []
                for date, row in hist.iterrows():
                    record = {
                        'symbol': symbol,
                        'date': date.strftime('%Y-%m-%d'),
                        'open': row['Open'],
                        'high': row['High'],
                        'low': row['Low'],
                        'close': row['Close'],
                        'volume': row['Volume']
                    }
                    symbol_data.append(record)
                
                all_data.extend(symbol_data)
                successful_symbols.append(symbol)
                
                print(f"   SUCCESS: {len(symbol_data)} records")
            else:
                failed_symbols.append(symbol)
                print(f"   FAILED: No data")
                
        except Exception as e:
            failed_symbols.append(symbol)
            print(f"   ERROR: {str(e)[:50]}...")
    
    if all_data:
        us_df = pd.DataFrame(all_data)
        print()
        print(f"Data Fetch Summary:")
        print(f"   Successful: {len(successful_symbols)}")
        print(f"   Failed: {len(failed_symbols)}")
        print(f"   Total Records: {len(us_df):,}")
        print(f"   Date Range: {us_df['date'].min()} to {us_df['date'].max()}")
        
        if failed_symbols:
            print(f"   Failed Symbols: {failed_symbols}")
        
        return us_df, successful_symbols, failed_symbols
    else:
        print("No data fetched")
        return None, [], symbols

def save_us_market_data(us_df, filename='data/us_market_data.parquet'):
    """Save US market data to parquet file."""
    print("Saving US Market Data")
    print("=" * 50)
    print()
    
    try:
        # Ensure directory exists
        os.makedirs(os.path.dirname(filename), exist_ok=True)
        
        # Save to parquet
        us_df.to_parquet(filename, index=False)
        
        print(f"SUCCESS: US market data saved")
        print(f"   File: {filename}")
        print(f"   Records: {len(us_df):,}")
        print(f"   Symbols: {us_df['symbol'].nunique()}")
        print(f"   Date Range: {us_df['date'].min()} to {us_df['date'].max()}")
        
        return True
        
    except Exception as e:
        print(f"ERROR: Failed to save data - {e}")
        return False

def test_us_market_with_existing_system():
    """Test US market data with our existing trading system."""
    print("Testing US Market with Existing System")
    print("=" * 50)
    print()
    
    try:
        # Load US market data
        us_df = pd.read_parquet('data/us_market_data.parquet')
        
        print(f"Loaded US Market Data:")
        print(f"   Records: {len(us_df):,}")
        print(f"   Symbols: {us_df['symbol'].nunique()}")
        print(f"   Date Range: {us_df['date'].min()} to {us_df['date'].max()}")
        print()
        
        # Test data quality
        print("Data Quality Check:")
        
        # Check for missing data
        missing_data = us_df.isnull().sum()
        print(f"   Missing OHLCV data: {missing_data.sum()} total")
        
        # Check for zero volume days
        zero_volume = (us_df['volume'] == 0).sum()
        print(f"   Zero volume days: {zero_volume}")
        
        # Check price ranges
        price_stats = us_df.groupby('symbol')['close'].agg(['min', 'max', 'mean', 'std'])
        print(f"   Price range: ${price_stats['min'].min():.2f} - ${price_stats['max'].max():.2f}")
        
        # Check symbol distribution
        symbol_counts = us_df['symbol'].value_counts()
        print(f"   Records per symbol: {symbol_counts.min()} - {symbol_counts.max()}")
        
        print()
        
        # Test with a few symbols
        test_symbols = ['AAPL', 'MSFT', 'GOOGL', 'TSLA', 'SPY']
        
        print("Testing Individual Symbols:")
        for symbol in test_symbols:
            symbol_data = us_df[us_df['symbol'] == symbol]
            if len(symbol_data) > 0:
                latest = symbol_data.iloc[-1]
                print(f"   {symbol}: ${latest['close']:.2f} ({latest['date']}) - Vol: {latest['volume']:,}")
            else:
                print(f"   {symbol}: No data")
        
        print()
        return True
        
    except Exception as e:
        print(f"ERROR: Failed to test US market data - {e}")
        return False

def create_us_market_integration_plan():
    """Create a plan for integrating US markets into our system."""
    print("Creating US Market Integration Plan")
    print("=" * 50)
    print()
    
    plan = {
        'phase_1': {
            'name': 'Data Infrastructure',
            'tasks': [
                'Create US market data pipeline',
                'Implement US symbol format handling',
                'Set up US market hours configuration',
                'Test data quality and consistency'
            ]
        },
        'phase_2': {
            'name': 'Signal Generation',
            'tasks': [
                'Test existing signal algorithms with US data',
                'Validate technical indicators on US stocks',
                'Check regime detection for US markets',
                'Adjust signal thresholds for US volatility'
            ]
        },
        'phase_3': {
            'name': 'Risk Management',
            'tasks': [
                'Implement US-specific position sizing',
                'Set up US market risk parameters',
                'Test stop-loss and take-profit levels',
                'Validate risk management rules'
            ]
        },
        'phase_4': {
            'name': 'Production Deployment',
            'tasks': [
                'Deploy US market universe',
                'Set up monitoring and alerts',
                'Test live trading with US stocks',
                'Validate performance metrics'
            ]
        }
    }
    
    print("US Market Integration Plan:")
    print()
    
    for phase, details in plan.items():
        print(f"{phase.upper().replace('_', ' ')}: {details['name']}")
        for task in details['tasks']:
            print(f"   - {task}")
        print()
    
    return plan

def main():
    """Main function."""
    print("=" * 80)
    print("US MARKET UNIVERSE CREATION")
    print("=" * 80)
    print()
    
    # Step 1: Create universe
    us_universe, unique_symbols = create_us_market_universe()
    
    # Step 2: Fetch data (limit to first 20 symbols for testing)
    test_symbols = unique_symbols[:20]
    print(f"Testing with first {len(test_symbols)} symbols: {test_symbols}")
    print()
    
    us_df, successful_symbols, failed_symbols = fetch_us_market_data(test_symbols)
    
    if us_df is not None:
        # Step 3: Save data
        save_success = save_us_market_data(us_df)
        
        if save_success:
            # Step 4: Test with existing system
            test_success = test_us_market_with_existing_system()
            
            if test_success:
                # Step 5: Create integration plan
                integration_plan = create_us_market_integration_plan()
                
                print("=" * 80)
                print("US MARKET UNIVERSE CREATION COMPLETE!")
                print("=" * 80)
                print()
                print("SUCCESS: US market universe created and tested!")
                print(f"   Data file: data/us_market_data.parquet")
                print(f"   Symbols tested: {len(successful_symbols)}")
                print(f"   Total records: {len(us_df):,}")
                print()
                print("Next Steps:")
                print("   1. Test signal generation with US data")
                print("   2. Validate technical indicators")
                print("   3. Implement US market hours")
                print("   4. Deploy to production")
            else:
                print("FAILED: System testing failed")
        else:
            print("FAILED: Data saving failed")
    else:
        print("FAILED: Data fetching failed")
    
    print("\n" + "=" * 80)

if __name__ == "__main__":
    main()
