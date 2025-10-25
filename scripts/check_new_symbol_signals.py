#!/usr/bin/env python3
"""
Check Signals for New Symbols
=============================

Check if COCHINSHIP.NS and MAZDOCK.NS have generated any trading signals.
"""

import pandas as pd
import os
from datetime import datetime

def check_new_symbol_signals():
    """Check for signals generated for new symbols."""
    print("🔍 Checking Signals for New Symbols")
    print("=" * 50)
    print()
    
    # Find latest signals file
    signals_files = [f for f in os.listdir('results') if f.startswith('signals_') and f.endswith('.csv')]
    
    if not signals_files:
        print("❌ No signals files found")
        return
    
    latest_file = max(signals_files)
    print(f"📄 Latest signals file: {latest_file}")
    print()
    
    # Load signals data
    try:
        signals_df = pd.read_csv(f'results/{latest_file}')
        print(f"📊 Total signals: {len(signals_df)}")
        print(f"📅 Signal date range: {signals_df['date'].min()} to {signals_df['date'].max()}")
        print(f"📈 Symbols with signals: {signals_df['symbol'].nunique()}")
        print()
        
        # Check new symbols
        new_symbols = ['COCHINSHIP.NS', 'MAZDOCK.NS']
        
        print("🆕 New Symbols Signal Check:")
        print("=" * 30)
        
        for symbol in new_symbols:
            symbol_signals = signals_df[signals_df['symbol'] == symbol]
            
            if len(symbol_signals) > 0:
                print(f"✅ {symbol}: {len(symbol_signals)} signals found")
                
                # Show latest signal
                latest_signal = symbol_signals.iloc[-1]
                print(f"   📅 Latest Signal Date: {latest_signal['date']}")
                print(f"   🎯 Signal Type: {latest_signal['rec_type']}")
                print(f"   📊 Score: {latest_signal['score']:.4f}")
                print(f"   💰 Price: ₹{latest_signal['close']:.2f}")
                
                # Show all signals for this symbol
                if len(symbol_signals) > 1:
                    print(f"   📈 All Signals:")
                    for _, signal in symbol_signals.iterrows():
                        print(f"      {signal['date']}: {signal['rec_type']} (Score: {signal['score']:.4f})")
                
                print()
            else:
                print(f"❌ {symbol}: No signals generated yet")
                print()
        
        # Check if new symbols are in the universe but not generating signals
        print("🔍 Universe vs Signals Analysis:")
        print("=" * 35)
        
        # Load universe data
        try:
            universe_data = pd.read_parquet('data/eod_prices.parquet')
            universe_symbols = set(universe_data['symbol'].unique())
            signal_symbols = set(signals_df['symbol'].unique())
            
            print(f"📊 Universe symbols: {len(universe_symbols)}")
            print(f"📈 Symbols with signals: {len(signal_symbols)}")
            
            # Check new symbols specifically
            for symbol in new_symbols:
                in_universe = symbol in universe_symbols
                has_signals = symbol in signal_symbols
                
                print(f"   {symbol}:")
                print(f"      In Universe: {'✅' if in_universe else '❌'}")
                print(f"      Has Signals: {'✅' if has_signals else '❌'}")
                
                if in_universe and not has_signals:
                    # Check data availability
                    symbol_data = universe_data[universe_data['symbol'] == symbol]
                    if len(symbol_data) > 0:
                        latest_date = symbol_data['date'].max()
                        print(f"      Latest Data: {latest_date}")
                        print(f"      Data Records: {len(symbol_data)}")
                        print(f"      ⚠️ Possible reasons for no signals:")
                        print(f"         - Insufficient historical data for signal calculation")
                        print(f"         - Signal criteria not met")
                        print(f"         - Need more recent data points")
                    else:
                        print(f"      ❌ No data in universe")
                print()
                
        except Exception as e:
            print(f"❌ Error loading universe data: {e}")
        
        return signals_df
        
    except Exception as e:
        print(f"❌ Error loading signals: {e}")
        return None

def analyze_signal_generation_requirements():
    """Analyze why new symbols might not be generating signals."""
    print("🔬 Analyzing Signal Generation Requirements")
    print("=" * 50)
    print()
    
    try:
        # Load universe data
        universe_data = pd.read_parquet('data/eod_prices.parquet')
        new_symbols = ['COCHINSHIP.NS', 'MAZDOCK.NS']
        
        for symbol in new_symbols:
            symbol_data = universe_data[universe_data['symbol'] == symbol]
            
            if len(symbol_data) > 0:
                print(f"📊 {symbol} Analysis:")
                print(f"   Total Records: {len(symbol_data)}")
                print(f"   Date Range: {symbol_data['date'].min()} to {symbol_data['date'].max()}")
                
                # Check recent data availability
                recent_data = symbol_data[symbol_data['date'] >= '2025-10-20']
                print(f"   Recent Records (Oct 20-24): {len(recent_data)}")
                
                # Check data quality
                missing_prices = symbol_data['close'].isnull().sum()
                zero_volume = (symbol_data['volume'] == 0).sum()
                
                print(f"   Missing Prices: {missing_prices}")
                print(f"   Zero Volume Days: {zero_volume}")
                
                # Check price movement
                price_changes = symbol_data['close'].pct_change().dropna()
                volatility = price_changes.std() * 100
                
                print(f"   Average Daily Volatility: {volatility:.2f}%")
                print(f"   Price Range: ₹{symbol_data['close'].min():.2f} - ₹{symbol_data['close'].max():.2f}")
                
                # Potential reasons for no signals
                print(f"   🤔 Potential reasons for no signals:")
                if len(symbol_data) < 100:
                    print(f"      - Insufficient historical data ({len(symbol_data)} records)")
                if volatility < 1.0:
                    print(f"      - Low volatility ({volatility:.2f}%)")
                if zero_volume > len(symbol_data) * 0.1:
                    print(f"      - High number of zero volume days ({zero_volume})")
                
                print()
            else:
                print(f"❌ {symbol}: No data found")
                print()
                
    except Exception as e:
        print(f"❌ Error in analysis: {e}")

def main():
    """Main function."""
    print("=" * 80)
    print("🔍 NEW SYMBOLS SIGNAL CHECK")
    print("=" * 80)
    print()
    
    # Check for signals
    signals_df = check_new_symbol_signals()
    
    # Analyze requirements
    analyze_signal_generation_requirements()
    
    print("=" * 80)
    print("✅ ANALYSIS COMPLETE")
    print("=" * 80)

if __name__ == "__main__":
    main()

