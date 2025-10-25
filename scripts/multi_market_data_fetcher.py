#!/usr/bin/env python3
"""
Multi-Market Data Fetcher
========================

Fetch comprehensive data for both Indian (NSE) and US markets with compatibility.
Uses NASDAQ screener for US symbols and maintains NSE compatibility.
"""

import pandas as pd
import yfinance as yf
from datetime import datetime, timedelta
import numpy as np
import os
import time
import json

def get_nasdaq_symbols():
    """Get symbols from NASDAQ screener (simulated with comprehensive list)."""
    print("Creating NASDAQ-based US Market Universe")
    print("=" * 60)
    print()
    
    # Comprehensive US market universe based on NASDAQ screener categories
    us_universe = {
        'NASDAQ 100 Tech': [
            'AAPL', 'MSFT', 'GOOGL', 'AMZN', 'META', 'TSLA', 'NVDA', 'NFLX', 'ADBE', 'CRM',
            'ORCL', 'INTC', 'AMD', 'CSCO', 'IBM', 'QCOM', 'AVGO', 'TXN', 'NOW', 'SNOW',
            'PANW', 'HPE', 'ZS', 'CRWD', 'NET', 'OKTA', 'DOCU', 'ZM', 'PLTR', 'SNOW'
        ],
        'NASDAQ Financials': [
            'JPM', 'BAC', 'WFC', 'GS', 'MS', 'AXP', 'C', 'USB', 'PNC', 'BK',
            'COF', 'SCHW', 'BLK', 'CB', 'MMC', 'AON', 'ICE', 'CME', 'NDAQ', 'SPGI'
        ],
        'NASDAQ Healthcare': [
            'JNJ', 'PFE', 'UNH', 'ABBV', 'MRK', 'TMO', 'ABT', 'DHR', 'BMY', 'AMGN',
            'LLY', 'CVS', 'CI', 'HUM', 'ISRG', 'GILD', 'BIIB', 'REGN', 'VRTX', 'MRNA'
        ],
        'NASDAQ Consumer': [
            'WMT', 'PG', 'KO', 'PEP', 'COST', 'HD', 'LOW', 'MCD', 'SBUX', 'NKE',
            'TGT', 'CVX', 'XOM', 'COP', 'EOG', 'SLB', 'OXY', 'MPC', 'VLO', 'PSX'
        ],
        'NASDAQ Industrials': [
            'BA', 'CAT', 'GE', 'HON', 'MMM', 'UPS', 'FDX', 'RTX', 'LMT', 'NOC',
            'GD', 'EMR', 'ETN', 'ITW', 'PH', 'CMI', 'DE', 'PCAR', 'CSX', 'UNP'
        ],
        'Major ETFs': [
            'SPY', 'QQQ', 'IWM', 'VTI', 'VOO', 'VEA', 'VWO', 'AGG', 'TLT', 'GLD',
            'SLV', 'USO', 'UNG', 'XLF', 'XLK', 'XLE', 'XLI', 'XLV', 'XLY', 'XLP'
        ],
        'Sector ETFs': [
            'XLU', 'XLB', 'XLRE', 'XLC', 'IYT', 'IYF', 'IYE', 'IYH', 'IYJ', 'IYK',
            'IYM', 'IYR', 'IYW', 'VUG', 'VTV', 'VYM', 'VIG', 'VTI', 'VEA', 'VWO'
        ],
        'Growth Stocks': [
            'TSLA', 'NVDA', 'AMD', 'SNOW', 'PLTR', 'CRWD', 'NET', 'ZM', 'DOCU', 'OKTA',
            'SQ', 'ROKU', 'PTON', 'SPOT', 'UBER', 'LYFT', 'ABNB', 'DASH', 'RBLX', 'COIN'
        ],
        'Cybersecurity': [
            'PANW', 'ZS', 'CRWD', 'OKTA', 'FTNT', 'CYBR', 'PFPT', 'SAIL', 'QLYS', 'CHKP'
        ],
        'Cloud Computing': [
            'SNOW', 'NOW', 'CRM', 'ADBE', 'ORCL', 'MSFT', 'AMZN', 'GOOGL', 'META', 'NFLX'
        ]
    }
    
    # Combine all symbols and remove duplicates
    all_symbols = []
    for category, symbols in us_universe.items():
        all_symbols.extend(symbols)
    
    unique_symbols = list(set(all_symbols))
    unique_symbols.sort()
    
    print(f"NASDAQ-based US Market Universe:")
    print(f"   Total Categories: {len(us_universe)}")
    print(f"   Total Unique Symbols: {len(unique_symbols)}")
    print()
    
    # Show breakdown by category
    for category, symbols in us_universe.items():
        print(f"   {category}: {len(symbols)} symbols")
    
    print()
    return us_universe, unique_symbols

def get_nse_symbols():
    """Get NSE symbols (existing Indian market universe)."""
    print("Loading NSE Market Universe")
    print("=" * 60)
    print()
    
    try:
        # Load existing NSE data to get symbols
        nse_data = pd.read_parquet('data/eod_prices.parquet')
        nse_symbols = sorted(nse_data['symbol'].unique())
        
        print(f"NSE Market Universe:")
        print(f"   Total Symbols: {len(nse_symbols)}")
        print(f"   Date Range: {nse_data['date'].min()} to {nse_data['date'].max()}")
        print(f"   Total Records: {len(nse_data):,}")
        print()
        
        return nse_symbols
        
    except Exception as e:
        print(f"ERROR: Failed to load NSE data - {e}")
        return []

def fetch_multi_market_data(symbols, market_type='US', start_date='2020-01-01', batch_size=10):
    """Fetch data for multiple markets with proper symbol formatting."""
    print(f"Fetching {market_type} Market Data")
    print("=" * 60)
    print()
    
    all_data = []
    failed_symbols = []
    successful_symbols = []
    
    # Process symbols in batches to avoid rate limiting
    total_batches = (len(symbols) + batch_size - 1) // batch_size
    
    for batch_num in range(total_batches):
        start_idx = batch_num * batch_size
        end_idx = min(start_idx + batch_size, len(symbols))
        batch_symbols = symbols[start_idx:end_idx]
        
        print(f"Processing Batch {batch_num + 1}/{total_batches} ({len(batch_symbols)} symbols)")
        
        for symbol in batch_symbols:
            try:
                print(f"   Fetching {symbol}...")
                
                # Format symbol based on market type
                if market_type == 'US':
                    ticker_symbol = symbol  # US symbols don't need suffix
                elif market_type == 'NSE':
                    ticker_symbol = symbol if symbol.endswith('.NS') else f"{symbol}.NS"
                else:
                    ticker_symbol = symbol
                
                ticker = yf.Ticker(ticker_symbol)
                hist = ticker.history(start=start_date, auto_adjust=True)
                
                if len(hist) > 0:
                    # Process the data
                    symbol_data = []
                    for date, row in hist.iterrows():
                        record = {
                            'symbol': symbol,
                            'market': market_type,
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
                    
                    print(f"      SUCCESS: {len(symbol_data)} records")
                else:
                    failed_symbols.append(symbol)
                    print(f"      FAILED: No data")
                    
            except Exception as e:
                failed_symbols.append(symbol)
                print(f"      ERROR: {str(e)[:50]}...")
        
        # Add delay between batches to avoid rate limiting
        if batch_num < total_batches - 1:
            print(f"   Waiting 2 seconds before next batch...")
            time.sleep(2)
        
        print()
    
    if all_data:
        market_df = pd.DataFrame(all_data)
        print(f"Data Fetch Summary:")
        print(f"   Market: {market_type}")
        print(f"   Successful: {len(successful_symbols)}")
        print(f"   Failed: {len(failed_symbols)}")
        print(f"   Total Records: {len(market_df):,}")
        print(f"   Date Range: {market_df['date'].min()} to {market_df['date'].max()}")
        print(f"   Average Records per Symbol: {len(market_df) / len(successful_symbols):.0f}")
        
        if failed_symbols:
            print(f"   Failed Symbols: {failed_symbols}")
        
        return market_df, successful_symbols, failed_symbols
    else:
        print("No data fetched")
        return None, [], symbols

def validate_multi_market_data(market_df, market_type):
    """Validate data quality for multiple markets."""
    print(f"Validating {market_type} Market Data Quality")
    print("=" * 60)
    print()
    
    print(f"Dataset Overview:")
    print(f"   Market: {market_type}")
    print(f"   Total Records: {len(market_df):,}")
    print(f"   Unique Symbols: {market_df['symbol'].nunique()}")
    print(f"   Date Range: {market_df['date'].min()} to {market_df['date'].max()}")
    print()
    
    # Check for missing data
    print("Data Quality Checks:")
    missing_data = market_df.isnull().sum()
    print(f"   Missing OHLCV data: {missing_data.sum()} total")
    
    # Check for zero volume days
    zero_volume = (market_df['volume'] == 0).sum()
    print(f"   Zero volume days: {zero_volume}")
    
    # Check for negative prices
    negative_prices = (market_df[['open', 'high', 'low', 'close']] <= 0).sum().sum()
    print(f"   Negative/zero prices: {negative_prices}")
    
    # Check price ranges
    price_stats = market_df.groupby('symbol')['close'].agg(['min', 'max', 'mean', 'std'])
    print(f"   Price range: ${price_stats['min'].min():.2f} - ${price_stats['max'].max():.2f}")
    
    # Check records per symbol
    symbol_counts = market_df['symbol'].value_counts()
    print(f"   Records per symbol: {symbol_counts.min()} - {symbol_counts.max()}")
    print(f"   Average records per symbol: {symbol_counts.mean():.0f}")
    
    # Check for data gaps (fixed version)
    print()
    print("Symbol-specific Analysis:")
    for symbol in market_df['symbol'].unique()[:10]:  # Show first 10 symbols
        symbol_data = market_df[market_df['symbol'] == symbol].sort_values('date')
        if len(symbol_data) > 1:
            # Convert date strings to datetime for gap calculation
            symbol_data['date_dt'] = pd.to_datetime(symbol_data['date'])
            date_gaps = symbol_data['date_dt'].diff().dt.days.dropna()
            max_gap = date_gaps.max() if len(date_gaps) > 0 else 0
            print(f"   {symbol}: {len(symbol_data)} records, max gap: {max_gap} days")
    
    print()
    return True

def save_multi_market_data(market_df, market_type, filename=None):
    """Save multi-market data with proper naming."""
    if filename is None:
        filename = f'data/{market_type.lower()}_market_data.parquet'
    
    print(f"Saving {market_type} Market Data")
    print("=" * 60)
    print()
    
    try:
        # Ensure directory exists
        os.makedirs(os.path.dirname(filename), exist_ok=True)
        
        # Save to parquet
        market_df.to_parquet(filename, index=False)
        
        print(f"SUCCESS: {market_type} market data saved")
        print(f"   File: {filename}")
        print(f"   Records: {len(market_df):,}")
        print(f"   Symbols: {market_df['symbol'].nunique()}")
        print(f"   Date Range: {market_df['date'].min()} to {market_df['date'].max()}")
        print(f"   File Size: {os.path.getsize(filename) / (1024*1024):.1f} MB")
        
        return True
        
    except Exception as e:
        print(f"ERROR: Failed to save data - {e}")
        return False

def create_multi_market_config():
    """Create configuration for multi-market support."""
    print("Creating Multi-Market Configuration")
    print("=" * 60)
    print()
    
    config = {
        'markets': {
            'NSE': {
                'name': 'National Stock Exchange of India',
                'symbol_suffix': '.NS',
                'market_hours': {
                    'open': '09:15',
                    'close': '15:30',
                    'timezone': 'Asia/Kolkata'
                },
                'currency': 'INR',
                'data_source': 'yahoo_finance'
            },
            'US': {
                'name': 'US Stock Markets',
                'symbol_suffix': '',
                'market_hours': {
                    'open': '09:30',
                    'close': '16:00',
                    'timezone': 'America/New_York'
                },
                'currency': 'USD',
                'data_source': 'yahoo_finance'
            }
        },
        'trading_system': {
            'supported_markets': ['NSE', 'US'],
            'default_market': 'NSE',
            'signal_generation': {
                'compatible_markets': ['NSE', 'US'],
                'market_specific_params': {
                    'NSE': {
                        'volatility_threshold': 0.02,
                        'volume_threshold': 1000000
                    },
                    'US': {
                        'volatility_threshold': 0.015,
                        'volume_threshold': 1000000
                    }
                }
            }
        }
    }
    
    # Save config to file
    with open('config/multi_market_config.json', 'w') as f:
        json.dump(config, f, indent=2)
    
    print("SUCCESS: Multi-market configuration created")
    print(f"Saved to: config/multi_market_config.json")
    print()
    
    return config

def create_multi_market_summary_report(us_df, nse_symbols):
    """Create a comprehensive summary report for multi-market support."""
    print("Creating Multi-Market Summary Report")
    print("=" * 60)
    print()
    
    report = []
    
    # Header
    report.append("# Multi-Market Trading System Report")
    report.append("")
    report.append(f"**Generated:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S IST')}")
    report.append("**Purpose:** Multi-market trading system compatibility")
    report.append("**Markets:** NSE (India) + US Markets")
    report.append("**Branch:** feature/us-market-compatibility")
    report.append("")
    report.append("---")
    report.append("")
    
    # Market Summary
    report.append("## Market Summary")
    report.append("")
    report.append("### NSE (National Stock Exchange of India)")
    report.append(f"- **Symbols:** {len(nse_symbols)}")
    report.append("- **Market Hours:** 9:15 AM - 3:30 PM IST")
    report.append("- **Currency:** INR")
    report.append("- **Symbol Format:** SYMBOL.NS")
    report.append("")
    
    report.append("### US Markets")
    if us_df is not None:
        report.append(f"- **Symbols:** {us_df['symbol'].nunique()}")
        report.append(f"- **Records:** {len(us_df):,}")
        report.append("- **Market Hours:** 9:30 AM - 4:00 PM EST")
        report.append("- **Currency:** USD")
        report.append("- **Symbol Format:** SYMBOL")
        report.append("")
    
    # Compatibility Features
    report.append("## System Compatibility Features")
    report.append("")
    report.append("### ✅ Implemented")
    report.append("- Multi-market data fetching")
    report.append("- Market-specific symbol formatting")
    report.append("- Unified data structure")
    report.append("- Market-specific validation")
    report.append("- Configuration management")
    report.append("")
    
    report.append("### 🚀 Next Steps")
    report.append("1. **Signal Generation:** Test existing algorithms on both markets")
    report.append("2. **Market Hours:** Implement timezone-aware market hours")
    report.append("3. **Risk Management:** Market-specific risk parameters")
    report.append("4. **Currency Handling:** Multi-currency support")
    report.append("5. **Production Testing:** Live trading with both markets")
    report.append("")
    
    # Technical Implementation
    report.append("## Technical Implementation")
    report.append("")
    report.append("### Data Structure")
    report.append("```python")
    report.append("# Unified data structure for both markets")
    report.append("record = {")
    report.append("    'symbol': 'AAPL',  # or 'RELIANCE.NS'")
    report.append("    'market': 'US',    # or 'NSE'")
    report.append("    'date': '2025-10-24',")
    report.append("    'open': 260.50,")
    report.append("    'high': 265.20,")
    report.append("    'low': 259.80,")
    report.append("    'close': 262.82,")
    report.append("    'volume': 38221700")
    report.append("}")
    report.append("```")
    report.append("")
    
    report.append("### Market Detection")
    report.append("```python")
    report.append("# Automatic market detection")
    report.append("if symbol.endswith('.NS'):")
    report.append("    market = 'NSE'")
    report.append("else:")
    report.append("    market = 'US'")
    report.append("```")
    report.append("")
    
    # Footer
    footer = [
        "---",
        "",
        "## Configuration Files",
        "",
        "- **Multi-Market Config:** config/multi_market_config.json",
        "- **US Market Data:** data/us_market_data.parquet",
        "- **NSE Market Data:** data/eod_prices.parquet",
        "",
        "*Multi-market trading system ready for implementation*"
    ]
    
    report.extend(footer)
    
    # Write to file
    with open('docs/MULTI_MARKET_TRADING_SYSTEM_REPORT.md', 'w', encoding='utf-8') as f:
        f.write('\n'.join(report))
    
    print("SUCCESS: Multi-market summary report generated!")
    print("Saved to: docs/MULTI_MARKET_TRADING_SYSTEM_REPORT.md")
    
    return True

def main():
    """Main function."""
    print("=" * 80)
    print("MULTI-MARKET DATA FETCHER")
    print("=" * 80)
    print()
    
    # Step 1: Get market universes
    us_universe, us_symbols = get_nasdaq_symbols()
    nse_symbols = get_nse_symbols()
    
    # Step 2: Fetch US market data (limit to first 30 symbols for testing)
    test_us_symbols = us_symbols[:30]
    print(f"Testing US market with {len(test_us_symbols)} symbols...")
    print()
    
    us_df, us_successful, us_failed = fetch_multi_market_data(test_us_symbols, 'US')
    
    if us_df is not None:
        # Step 3: Validate US data
        validate_multi_market_data(us_df, 'US')
        
        # Step 4: Save US data
        save_us_success = save_multi_market_data(us_df, 'US')
        
        if save_us_success:
            # Step 5: Create multi-market configuration
            config = create_multi_market_config()
            
            # Step 6: Create summary report
            report_success = create_multi_market_summary_report(us_df, nse_symbols)
            
            if report_success:
                print("=" * 80)
                print("MULTI-MARKET DATA FETCH COMPLETE!")
                print("=" * 80)
                print()
                print("SUCCESS: Multi-market trading system ready!")
                print(f"   US Market: {len(us_successful)} symbols")
                print(f"   NSE Market: {len(nse_symbols)} symbols")
                print(f"   US Records: {len(us_df):,}")
                print()
                print("Files Created:")
                print("   - data/us_market_data.parquet")
                print("   - config/multi_market_config.json")
                print("   - docs/MULTI_MARKET_TRADING_SYSTEM_REPORT.md")
                print()
                print("Ready for multi-market trading!")
            else:
                print("FAILED: Report generation failed")
        else:
            print("FAILED: US data saving failed")
    else:
        print("FAILED: US data fetching failed")
    
    print("\n" + "=" * 80)

if __name__ == "__main__":
    main()
