#!/usr/bin/env python3
"""
Fetch Comprehensive US Market Data
=================================

Fetch sufficient real historical data for all US market symbols.
"""

import pandas as pd
import yfinance as yf
from datetime import datetime, timedelta
import numpy as np
import os
import time

def get_comprehensive_us_universe():
    """Get a comprehensive US market universe."""
    print("Creating Comprehensive US Market Universe")
    print("=" * 60)
    print()
    
    # Comprehensive US market universe
    us_universe = {
        'S&P 500 Tech Giants': [
            'AAPL', 'MSFT', 'GOOGL', 'AMZN', 'META', 'TSLA', 'NVDA', 'NFLX', 'ADBE', 'CRM',
            'ORCL', 'INTC', 'AMD', 'CSCO', 'IBM', 'QCOM', 'AVGO', 'TXN', 'NOW', 'SNOW',
            'PANW', 'HPE', 'ZS'
        ],
        'S&P 500 Financials': [
            'JPM', 'BAC', 'WFC', 'GS', 'MS', 'AXP', 'C', 'USB', 'PNC', 'BK',
            'COF', 'SCHW', 'BLK', 'CB', 'MMC', 'AON', 'ICE', 'CME', 'NDAQ', 'SPGI'
        ],
        'S&P 500 Healthcare': [
            'JNJ', 'PFE', 'UNH', 'ABBV', 'MRK', 'TMO', 'ABT', 'DHR', 'BMY', 'AMGN',
            'LLY', 'CVS', 'CI', 'ANTM', 'HUM', 'ISRG', 'GILD', 'BIIB', 'REGN', 'VRTX'
        ],
        'S&P 500 Consumer': [
            'WMT', 'PG', 'KO', 'PEP', 'COST', 'HD', 'LOW', 'MCD', 'SBUX', 'NKE',
            'TGT', 'CVX', 'XOM', 'COP', 'EOG', 'SLB', 'OXY', 'MPC', 'VLO', 'PSX'
        ],
        'S&P 500 Industrials': [
            'BA', 'CAT', 'GE', 'HON', 'MMM', 'UPS', 'FDX', 'RTX', 'LMT', 'NOC',
            'GD', 'EMR', 'ETN', 'ITW', 'PH', 'CMI', 'DE', 'PCAR', 'CSX', 'UNP'
        ],
        'Major ETFs': [
            'SPY', 'QQQ', 'IWM', 'VTI', 'VOO', 'VEA', 'VWO', 'AGG', 'TLT', 'GLD',
            'SLV', 'USO', 'UNG', 'XLF', 'XLK', 'XLE', 'XLI', 'XLV', 'XLY', 'XLP'
        ],
        'Sector ETFs': [
            'XLU', 'XLB', 'XLRE', 'XLC', 'XLY', 'XLP', 'XLV', 'XLI', 'XLE', 'XLK',
            'XLF', 'IYT', 'IYF', 'IYE', 'IYH', 'IYJ', 'IYK', 'IYM', 'IYR', 'IYW'
        ],
        'Growth Stocks': [
            'TSLA', 'NVDA', 'AMD', 'SNOW', 'PLTR', 'CRWD', 'NET', 'ZM', 'DOCU', 'OKTA',
            'SQ', 'ROKU', 'PTON', 'SPOT', 'UBER', 'LYFT', 'ABNB', 'DASH', 'RBLX', 'COIN'
        ],
        'Value Stocks': [
            'BRK.B', 'JPM', 'BAC', 'WFC', 'C', 'GS', 'MS', 'AXP', 'USB', 'PNC',
            'KO', 'PEP', 'PG', 'JNJ', 'WMT', 'HD', 'MCD', 'SBUX', 'NKE', 'TGT'
        ],
        'Dividend Aristocrats': [
            'JNJ', 'PG', 'KO', 'PEP', 'WMT', 'HD', 'MCD', 'SBUX', 'NKE', 'TGT',
            'CVX', 'XOM', 'COP', 'EOG', 'SLB', 'OXY', 'MPC', 'VLO', 'PSX', 'KMB'
        ]
    }
    
    # Combine all symbols and remove duplicates
    all_symbols = []
    for category, symbols in us_universe.items():
        all_symbols.extend(symbols)
    
    unique_symbols = list(set(all_symbols))
    unique_symbols.sort()
    
    print(f"Comprehensive US Market Universe:")
    print(f"   Total Categories: {len(us_universe)}")
    print(f"   Total Unique Symbols: {len(unique_symbols)}")
    print()
    
    # Show breakdown by category
    for category, symbols in us_universe.items():
        print(f"   {category}: {len(symbols)} symbols")
    
    print()
    return us_universe, unique_symbols

def fetch_comprehensive_us_data(symbols, start_date='2020-01-01', batch_size=10):
    """Fetch comprehensive historical data for US symbols with batching."""
    print("Fetching Comprehensive US Market Data")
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
                ticker = yf.Ticker(symbol)
                hist = ticker.history(start=start_date, auto_adjust=True)
                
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
        us_df = pd.DataFrame(all_data)
        print(f"Data Fetch Summary:")
        print(f"   Successful: {len(successful_symbols)}")
        print(f"   Failed: {len(failed_symbols)}")
        print(f"   Total Records: {len(us_df):,}")
        print(f"   Date Range: {us_df['date'].min()} to {us_df['date'].max()}")
        print(f"   Average Records per Symbol: {len(us_df) / len(successful_symbols):.0f}")
        
        if failed_symbols:
            print(f"   Failed Symbols: {failed_symbols}")
        
        return us_df, successful_symbols, failed_symbols
    else:
        print("No data fetched")
        return None, [], symbols

def validate_us_data_quality(us_df):
    """Validate the quality of US market data."""
    print("Validating US Market Data Quality")
    print("=" * 60)
    print()
    
    print(f"Dataset Overview:")
    print(f"   Total Records: {len(us_df):,}")
    print(f"   Unique Symbols: {us_df['symbol'].nunique()}")
    print(f"   Date Range: {us_df['date'].min()} to {us_df['date'].max()}")
    print()
    
    # Check for missing data
    print("Data Quality Checks:")
    missing_data = us_df.isnull().sum()
    print(f"   Missing OHLCV data: {missing_data.sum()} total")
    
    # Check for zero volume days
    zero_volume = (us_df['volume'] == 0).sum()
    print(f"   Zero volume days: {zero_volume}")
    
    # Check for negative prices
    negative_prices = (us_df[['open', 'high', 'low', 'close']] <= 0).sum().sum()
    print(f"   Negative/zero prices: {negative_prices}")
    
    # Check price ranges
    price_stats = us_df.groupby('symbol')['close'].agg(['min', 'max', 'mean', 'std'])
    print(f"   Price range: ${price_stats['min'].min():.2f} - ${price_stats['max'].max():.2f}")
    
    # Check records per symbol
    symbol_counts = us_df['symbol'].value_counts()
    print(f"   Records per symbol: {symbol_counts.min()} - {symbol_counts.max()}")
    print(f"   Average records per symbol: {symbol_counts.mean():.0f}")
    
    # Check for data gaps
    print()
    print("Symbol-specific Analysis:")
    for symbol in us_df['symbol'].unique()[:10]:  # Show first 10 symbols
        symbol_data = us_df[us_df['symbol'] == symbol].sort_values('date')
        if len(symbol_data) > 1:
            date_gaps = symbol_data['date'].diff().dt.days.dropna()
            max_gap = date_gaps.max() if len(date_gaps) > 0 else 0
            print(f"   {symbol}: {len(symbol_data)} records, max gap: {max_gap} days")
    
    print()
    return True

def save_comprehensive_us_data(us_df, filename='data/us_market_comprehensive.parquet'):
    """Save comprehensive US market data."""
    print("Saving Comprehensive US Market Data")
    print("=" * 60)
    print()
    
    try:
        # Ensure directory exists
        os.makedirs(os.path.dirname(filename), exist_ok=True)
        
        # Save to parquet
        us_df.to_parquet(filename, index=False)
        
        print(f"SUCCESS: Comprehensive US market data saved")
        print(f"   File: {filename}")
        print(f"   Records: {len(us_df):,}")
        print(f"   Symbols: {us_df['symbol'].nunique()}")
        print(f"   Date Range: {us_df['date'].min()} to {us_df['date'].max()}")
        print(f"   File Size: {os.path.getsize(filename) / (1024*1024):.1f} MB")
        
        return True
        
    except Exception as e:
        print(f"ERROR: Failed to save data - {e}")
        return False

def create_us_market_summary_report(us_df, successful_symbols, failed_symbols):
    """Create a summary report for US market data."""
    print("Creating US Market Summary Report")
    print("=" * 60)
    print()
    
    report = []
    
    # Header
    report.append("# US Market Comprehensive Data Report")
    report.append("")
    report.append(f"**Generated:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S IST')}")
    report.append("**Purpose:** Comprehensive US market data for trading system")
    report.append("**Branch:** feature/us-market-compatibility")
    report.append("")
    report.append("---")
    report.append("")
    
    # Dataset Summary
    report.append("## Dataset Summary")
    report.append("")
    report.append(f"- **Total Records:** {len(us_df):,}")
    report.append(f"- **Unique Symbols:** {us_df['symbol'].nunique()}")
    report.append(f"- **Date Range:** {us_df['date'].min()} to {us_df['date'].max()}")
    report.append(f"- **Successful Symbols:** {len(successful_symbols)}")
    report.append(f"- **Failed Symbols:** {len(failed_symbols)}")
    report.append("")
    
    # Symbol Categories
    report.append("## Symbol Categories")
    report.append("")
    
    categories = {
        'Tech Giants': ['AAPL', 'MSFT', 'GOOGL', 'AMZN', 'META', 'TSLA', 'NVDA'],
        'Financials': ['JPM', 'BAC', 'WFC', 'GS', 'MS', 'AXP'],
        'Healthcare': ['JNJ', 'PFE', 'UNH', 'ABBV', 'MRK'],
        'ETFs': ['SPY', 'QQQ', 'IWM', 'VTI', 'VOO'],
        'Sector ETFs': ['XLF', 'XLK', 'XLE', 'XLI', 'XLV']
    }
    
    for category, symbols in categories.items():
        available_symbols = [s for s in symbols if s in successful_symbols]
        report.append(f"### {category}")
        report.append(f"- **Available:** {len(available_symbols)}/{len(symbols)}")
        report.append(f"- **Symbols:** {', '.join(available_symbols)}")
        report.append("")
    
    # Data Quality
    report.append("## Data Quality")
    report.append("")
    
    # Calculate quality metrics
    missing_data = us_df.isnull().sum().sum()
    zero_volume = (us_df['volume'] == 0).sum()
    price_stats = us_df.groupby('symbol')['close'].agg(['min', 'max'])
    
    report.append(f"- **Missing Data:** {missing_data} records")
    report.append(f"- **Zero Volume Days:** {zero_volume}")
    report.append(f"- **Price Range:** ${price_stats['min'].min():.2f} - ${price_stats['max'].max():.2f}")
    report.append("")
    
    # Failed Symbols
    if failed_symbols:
        report.append("## Failed Symbols")
        report.append("")
        report.append("The following symbols failed to fetch data:")
        for symbol in failed_symbols:
            report.append(f"- {symbol}")
        report.append("")
    
    # Next Steps
    report.append("## Next Steps")
    report.append("")
    report.append("1. **Test Signal Generation:** Run existing algorithms on US data")
    report.append("2. **Validate Indicators:** Check technical indicators on US stocks")
    report.append("3. **Market Hours:** Implement US market hours (9:30 AM - 4:00 PM EST)")
    report.append("4. **Risk Management:** Adapt risk parameters for US market volatility")
    report.append("5. **Production Testing:** Test live trading with US stocks")
    report.append("")
    
    # Footer
    footer = [
        "---",
        "",
        "## Technical Details",
        "",
        "- **Data Source:** Yahoo Finance (yfinance library)",
        "- **Symbol Format:** Standard US ticker symbols",
        "- **Timezone:** America/New_York (EST/EDT)",
        "- **Market Hours:** 9:30 AM - 4:00 PM EST",
        "- **Data Frequency:** Daily OHLCV",
        "",
        "*Comprehensive US market data ready for trading system integration*"
    ]
    
    report.extend(footer)
    
    # Write to file
    with open('docs/US_MARKET_COMPREHENSIVE_DATA_REPORT.md', 'w', encoding='utf-8') as f:
        f.write('\n'.join(report))
    
    print("SUCCESS: US Market summary report generated!")
    print("Saved to: docs/US_MARKET_COMPREHENSIVE_DATA_REPORT.md")
    
    return True

def main():
    """Main function."""
    print("=" * 80)
    print("COMPREHENSIVE US MARKET DATA FETCH")
    print("=" * 80)
    print()
    
    # Step 1: Create comprehensive universe
    us_universe, unique_symbols = get_comprehensive_us_universe()
    
    print(f"Fetching data for {len(unique_symbols)} symbols...")
    print()
    
    # Step 2: Fetch comprehensive data
    us_df, successful_symbols, failed_symbols = fetch_comprehensive_us_data(unique_symbols)
    
    if us_df is not None:
        # Step 3: Validate data quality
        validate_us_data_quality(us_df)
        
        # Step 4: Save comprehensive data
        save_success = save_comprehensive_us_data(us_df)
        
        if save_success:
            # Step 5: Create summary report
            report_success = create_us_market_summary_report(us_df, successful_symbols, failed_symbols)
            
            if report_success:
                print("=" * 80)
                print("COMPREHENSIVE US MARKET DATA FETCH COMPLETE!")
                print("=" * 80)
                print()
                print("SUCCESS: Comprehensive US market data fetched and saved!")
                print(f"   Data file: data/us_market_comprehensive.parquet")
                print(f"   Symbols: {len(successful_symbols)}")
                print(f"   Total records: {len(us_df):,}")
                print(f"   Date range: {us_df['date'].min()} to {us_df['date'].max()}")
                print()
                print("Ready for US market integration testing!")
            else:
                print("FAILED: Report generation failed")
        else:
            print("FAILED: Data saving failed")
    else:
        print("FAILED: Data fetching failed")
    
    print("\n" + "=" * 80)

if __name__ == "__main__":
    main()
