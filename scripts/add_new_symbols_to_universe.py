#!/usr/bin/env python3
"""
Add New Symbols to Trading Universe
===================================

Add COCHINSHIP.NS and MAZDOCK.NS to the trading universe and fetch their data.
"""

import pandas as pd
import yfinance as yf
from datetime import datetime, timedelta
import numpy as np

def check_existing_universe():
    """Check the current trading universe."""
    print("📊 Checking Current Trading Universe")
    print("=" * 50)
    print()
    
    try:
        # Load the main dataset
        eod_data = pd.read_parquet('data/eod_prices.parquet')
        
        # Get unique symbols
        current_symbols = sorted(eod_data['symbol'].unique())
        
        print(f"📈 Current universe size: {len(current_symbols)} symbols")
        print(f"📅 Data range: {eod_data['date'].min()} to {eod_data['date'].max()}")
        print(f"📊 Total records: {len(eod_data):,}")
        print()
        
        # Check if new symbols already exist
        new_symbols = ['COCHINSHIP.NS', 'MAZDOCK.NS']
        existing_new_symbols = [sym for sym in new_symbols if sym in current_symbols]
        missing_symbols = [sym for sym in new_symbols if sym not in current_symbols]
        
        if existing_new_symbols:
            print(f"✅ Already in universe: {existing_new_symbols}")
        if missing_symbols:
            print(f"❌ Missing from universe: {missing_symbols}")
        
        print()
        return eod_data, current_symbols, missing_symbols
        
    except Exception as e:
        print(f"❌ Error loading data: {e}")
        return None, None, None

def verify_symbol_availability(symbols):
    """Verify that symbols are available on Yahoo Finance."""
    print("🔍 Verifying Symbol Availability")
    print("=" * 50)
    print()
    
    available_symbols = []
    unavailable_symbols = []
    
    for symbol in symbols:
        try:
            ticker = yf.Ticker(symbol)
            hist = ticker.history(period='5d')
            
            if len(hist) > 0:
                latest_price = hist['Close'].iloc[-1]
                latest_date = hist.index[-1].strftime('%Y-%m-%d')
                print(f"✅ {symbol}: ₹{latest_price:.2f} (Latest: {latest_date})")
                available_symbols.append(symbol)
            else:
                print(f"❌ {symbol}: No data available")
                unavailable_symbols.append(symbol)
                
        except Exception as e:
            print(f"❌ {symbol}: Error - {str(e)[:50]}...")
            unavailable_symbols.append(symbol)
    
    print()
    return available_symbols, unavailable_symbols

def fetch_historical_data(symbols, start_date='2023-01-01'):
    """Fetch historical data for new symbols."""
    print("📈 Fetching Historical Data")
    print("=" * 50)
    print()
    
    all_new_data = []
    failed_symbols = []
    
    for i, symbol in enumerate(symbols):
        try:
            print(f"📊 Fetching {symbol}...")
            ticker = yf.Ticker(symbol)
            
            # Fetch historical data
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
                
                all_new_data.extend(symbol_data)
                print(f"   ✅ {len(symbol_data)} records fetched")
                print(f"   📅 Date range: {symbol_data[0]['date']} to {symbol_data[-1]['date']}")
                print(f"   💰 Latest price: ₹{symbol_data[-1]['close']:.2f}")
            else:
                print(f"   ❌ No data available")
                failed_symbols.append(symbol)
                
        except Exception as e:
            print(f"   ❌ Error: {str(e)[:50]}...")
            failed_symbols.append(symbol)
        
        print()
    
    if all_new_data:
        new_df = pd.DataFrame(all_new_data)
        print(f"📊 Total new records: {len(new_df):,}")
        print(f"📈 Symbols successfully fetched: {len(symbols) - len(failed_symbols)}")
        if failed_symbols:
            print(f"❌ Failed symbols: {failed_symbols}")
        
        return new_df, failed_symbols
    else:
        print("❌ No data fetched for any symbol")
        return None, failed_symbols

def update_dataset_with_new_symbols(eod_data, new_data):
    """Update the main dataset with new symbol data."""
    print("🔄 Updating Dataset with New Symbols")
    print("=" * 50)
    print()
    
    try:
        # Ensure date columns are in the same format
        eod_data['date'] = pd.to_datetime(eod_data['date']).dt.strftime('%Y-%m-%d')
        new_data['date'] = pd.to_datetime(new_data['date']).dt.strftime('%Y-%m-%d')
        
        # Combine existing and new data
        combined_data = pd.concat([eod_data, new_data], ignore_index=True)
        
        # Remove duplicates (in case of overlap)
        combined_data = combined_data.drop_duplicates(subset=['symbol', 'date'])
        
        # Sort by symbol and date
        combined_data = combined_data.sort_values(['symbol', 'date'])
        
        # Save updated dataset
        combined_data.to_parquet('data/eod_prices.parquet', index=False)
        
        print(f"✅ Dataset updated successfully!")
        print(f"📊 Previous records: {len(eod_data):,}")
        print(f"📊 New records added: {len(new_data):,}")
        print(f"📊 Total records: {len(combined_data):,}")
        print(f"📈 Total symbols: {combined_data['symbol'].nunique()}")
        
        # Verify new symbols
        new_symbols = ['COCHINSHIP.NS', 'MAZDOCK.NS']
        for symbol in new_symbols:
            symbol_data = combined_data[combined_data['symbol'] == symbol]
            if len(symbol_data) > 0:
                print(f"✅ {symbol}: {len(symbol_data)} records")
            else:
                print(f"❌ {symbol}: No records found")
        
        print()
        return combined_data
        
    except Exception as e:
        print(f"❌ Error updating dataset: {e}")
        return None

def verify_data_quality(updated_data):
    """Verify data quality for the new symbols."""
    print("🔍 Verifying Data Quality")
    print("=" * 50)
    print()
    
    new_symbols = ['COCHINSHIP.NS', 'MAZDOCK.NS']
    
    for symbol in new_symbols:
        symbol_data = updated_data[updated_data['symbol'] == symbol]
        
        if len(symbol_data) > 0:
            print(f"📊 {symbol} Analysis:")
            print(f"   Records: {len(symbol_data):,}")
            print(f"   Date range: {symbol_data['date'].min()} to {symbol_data['date'].max()}")
            print(f"   Price range: ₹{symbol_data['close'].min():.2f} - ₹{symbol_data['close'].max():.2f}")
            print(f"   Latest price: ₹{symbol_data['close'].iloc[-1]:.2f}")
            print(f"   Average volume: {symbol_data['volume'].mean():,.0f}")
            
            # Check for missing data
            missing_dates = symbol_data['date'].isnull().sum()
            missing_prices = symbol_data['close'].isnull().sum()
            
            if missing_dates > 0:
                print(f"   ⚠️ Missing dates: {missing_dates}")
            if missing_prices > 0:
                print(f"   ⚠️ Missing prices: {missing_prices}")
            
            if missing_dates == 0 and missing_prices == 0:
                print(f"   ✅ Data quality: Excellent")
            else:
                print(f"   ⚠️ Data quality: Issues detected")
        else:
            print(f"❌ {symbol}: No data found")
        
        print()
    
    return True

def run_updated_backtest(updated_data):
    """Run backtest with updated universe."""
    print("🎯 Running Updated Backtest")
    print("=" * 50)
    print()
    
    try:
        import subprocess
        
        # Run the backtest
        result = subprocess.run(['python', 'scripts/run_expanded_backtest.py'], 
                              capture_output=True, text=True, timeout=300)
        
        if result.returncode == 0:
            print("✅ Backtest completed successfully")
            
            # Check for new signals
            import os
            signals_files = [f for f in os.listdir('results') if f.startswith('signals_') and f.endswith('.csv')]
            
            if signals_files:
                latest_signals_file = max(signals_files)
                signals_df = pd.read_csv(f'results/{latest_signals_file}')
                
                # Check if new symbols appear in signals
                new_symbols = ['COCHINSHIP.NS', 'MAZDOCK.NS']
                new_symbol_signals = signals_df[signals_df['symbol'].isin(new_symbols)]
                
                print(f"📄 Latest signals file: {latest_signals_file}")
                print(f"📊 Total signals: {len(signals_df)}")
                print(f"📈 Symbols in signals: {signals_df['symbol'].nunique()}")
                
                if len(new_symbol_signals) > 0:
                    print(f"✅ New symbols in signals: {len(new_symbol_signals)}")
                    for _, row in new_symbol_signals.iterrows():
                        print(f"   {row['symbol']}: {row['rec_type']} (Score: {row['score']:.4f})")
                else:
                    print("⚠️ New symbols not yet appearing in signals (may need more data)")
                
                return signals_df
            else:
                print("⚠️ No signals file found")
                return None
        else:
            print(f"❌ Backtest failed: {result.stderr}")
            return None
            
    except Exception as e:
        print(f"❌ Error running backtest: {e}")
        return None

def generate_universe_update_report(updated_data, signals_df):
    """Generate a report on the universe update."""
    print("📄 Generating Universe Update Report")
    print("=" * 50)
    print()
    
    report = []
    
    # Header
    report.append("# 🚀 Trading Universe Update Report")
    report.append("")
    report.append(f"**Generated:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S IST')}")
    report.append("**Action:** Added COCHINSHIP.NS and MAZDOCK.NS to trading universe")
    report.append("")
    report.append("---")
    report.append("")
    
    # Universe Summary
    report.append("## 📊 Universe Summary")
    report.append("")
    report.append(f"- **Total Symbols:** {updated_data['symbol'].nunique()}")
    report.append(f"- **Total Records:** {len(updated_data):,}")
    report.append(f"- **Date Range:** {updated_data['date'].min()} to {updated_data['date'].max()}")
    report.append("")
    
    # New Symbols Analysis
    new_symbols = ['COCHINSHIP.NS', 'MAZDOCK.NS']
    report.append("## 🆕 New Symbols Analysis")
    report.append("")
    
    for symbol in new_symbols:
        symbol_data = updated_data[updated_data['symbol'] == symbol]
        
        if len(symbol_data) > 0:
            latest_price = symbol_data['close'].iloc[-1]
            latest_date = symbol_data['date'].iloc[-1]
            
            report.append(f"### {symbol}")
            report.append("")
            report.append(f"- **Records:** {len(symbol_data):,}")
            report.append(f"- **Date Range:** {symbol_data['date'].min()} to {symbol_data['date'].max()}")
            report.append(f"- **Latest Price:** ₹{latest_price:.2f} ({latest_date})")
            report.append(f"- **Price Range:** ₹{symbol_data['close'].min():.2f} - ₹{symbol_data['close'].max():.2f}")
            report.append(f"- **Average Volume:** {symbol_data['volume'].mean():,.0f}")
            report.append("")
            
            # Check for signals
            if signals_df is not None:
                symbol_signals = signals_df[signals_df['symbol'] == symbol]
                if len(symbol_signals) > 0:
                    latest_signal = symbol_signals.iloc[-1]
                    report.append(f"- **Latest Signal:** {latest_signal['rec_type']} (Score: {latest_signal['score']:.4f})")
                else:
                    report.append("- **Latest Signal:** No signals yet (may need more data)")
            else:
                report.append("- **Latest Signal:** Backtest not run")
            
            report.append("")
        else:
            report.append(f"### {symbol}")
            report.append("")
            report.append("- **Status:** ❌ No data available")
            report.append("")
    
    # Signals Summary
    if signals_df is not None:
        report.append("## 📈 Signals Summary")
        report.append("")
        report.append(f"- **Total Signals:** {len(signals_df)}")
        report.append(f"- **Symbols with Signals:** {signals_df['symbol'].nunique()}")
        report.append(f"- **Latest Signal Date:** {signals_df['date'].max()}")
        report.append("")
        
        # Check new symbols in signals
        new_symbol_signals = signals_df[signals_df['symbol'].isin(new_symbols)]
        if len(new_symbol_signals) > 0:
            report.append("### New Symbols in Signals")
            report.append("")
            report.append("| Symbol | Latest Signal | Score | Date |")
            report.append("|--------|---------------|-------|------|")
            
            for symbol in new_symbols:
                symbol_signals = signals_df[signals_df['symbol'] == symbol]
                if len(symbol_signals) > 0:
                    latest_signal = symbol_signals.iloc[-1]
                    report.append(f"| {symbol} | {latest_signal['rec_type']} | {latest_signal['score']:.4f} | {latest_signal['date']} |")
                else:
                    report.append(f"| {symbol} | No signals | - | - |")
            
            report.append("")
    
    # Footer
    footer = [
        "---",
        "",
        "## ✅ Next Steps",
        "",
        "1. **Monitor Performance**: Track how new symbols perform in live trading",
        "2. **Data Quality**: Ensure continuous data feed for new symbols",
        "3. **Signal Generation**: New symbols will appear in signals as more data accumulates",
        "4. **Risk Management**: Apply same risk management rules to new symbols",
        "",
        "*Universe successfully updated with COCHINSHIP.NS and MAZDOCK.NS*"
    ]
    
    report.extend(footer)
    
    # Write to file
    with open('results/universe_update_report.md', 'w', encoding='utf-8') as f:
        f.write('\n'.join(report))
    
    print("✅ Universe update report generated!")
    print("📄 Saved to: results/universe_update_report.md")
    
    return True

def main():
    """Main function."""
    print("=" * 80)
    print("🚀 ADD NEW SYMBOLS TO TRADING UNIVERSE")
    print("=" * 80)
    print()
    
    # Step 1: Check existing universe
    eod_data, current_symbols, missing_symbols = check_existing_universe()
    
    if eod_data is not None and missing_symbols:
        # Step 2: Verify symbol availability
        available_symbols, unavailable_symbols = verify_symbol_availability(missing_symbols)
        
        if available_symbols:
            # Step 3: Fetch historical data
            new_data, failed_symbols = fetch_historical_data(available_symbols)
            
            if new_data is not None:
                # Step 4: Update dataset
                updated_data = update_dataset_with_new_symbols(eod_data, new_data)
                
                if updated_data is not None:
                    # Step 5: Verify data quality
                    verify_data_quality(updated_data)
                    
                    # Step 6: Run updated backtest
                    signals_df = run_updated_backtest(updated_data)
                    
                    # Step 7: Generate report
                    report_success = generate_universe_update_report(updated_data, signals_df)
                    
                    if report_success:
                        print("\n" + "=" * 80)
                        print("✅ UNIVERSE UPDATE COMPLETE!")
                        print("=" * 80)
                        print()
                        print("🎯 Successfully added new symbols to trading universe!")
                        print("📄 Check: results/universe_update_report.md")
                        print()
                        print("📊 Summary:")
                        print(f"   New symbols added: {len(available_symbols)}")
                        print(f"   Total universe size: {updated_data['symbol'].nunique()}")
                        print(f"   Total records: {len(updated_data):,}")
                        if signals_df is not None:
                            print(f"   Signals generated: {len(signals_df)}")
                    else:
                        print("\n❌ Failed to generate report")
                else:
                    print("\n❌ Failed to update dataset")
            else:
                print("\n❌ Failed to fetch data for new symbols")
        else:
            print("\n❌ No symbols available for addition")
    elif not missing_symbols:
        print("\n✅ All requested symbols already in universe")
    else:
        print("\n❌ Failed to load existing data")
    
    print("\n" + "=" * 80)

if __name__ == "__main__":
    main()
