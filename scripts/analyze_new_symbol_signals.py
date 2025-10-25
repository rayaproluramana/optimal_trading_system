#!/usr/bin/env python3
"""
Generate Signals for New Symbols
===============================

Run a focused analysis to generate signals for COCHINSHIP.NS and MAZDOCK.NS.
"""

import pandas as pd
import yfinance as yf
from datetime import datetime, timedelta
import numpy as np

def run_focused_backtest_for_new_symbols():
    """Run a focused backtest for the new symbols."""
    print("🎯 Running Focused Backtest for New Symbols")
    print("=" * 50)
    print()
    
    try:
        # Run the expanded backtest
        import subprocess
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
                
                print(f"📄 Latest signals file: {latest_signals_file}")
                print(f"📊 Total signals: {len(signals_df)}")
                print(f"📈 Symbols with signals: {signals_df['symbol'].nunique()}")
                print()
                
                # Check new symbols specifically
                new_symbols = ['COCHINSHIP.NS', 'MAZDOCK.NS']
                
                for symbol in new_symbols:
                    symbol_signals = signals_df[signals_df['symbol'] == symbol]
                    
                    if len(symbol_signals) > 0:
                        print(f"✅ {symbol}: {len(symbol_signals)} signals generated!")
                        latest_signal = symbol_signals.iloc[-1]
                        print(f"   📅 Date: {latest_signal['date']}")
                        print(f"   🎯 Signal: {latest_signal['rec_type']}")
                        print(f"   📊 Score: {latest_signal['score']:.4f}")
                        print(f"   💰 Price: ₹{latest_signal['close']:.2f}")
                        print(f"   📈 ATR: {latest_signal.get('atr', 'N/A')}")
                        print()
                    else:
                        print(f"❌ {symbol}: Still no signals generated")
                        print()
                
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

def analyze_why_no_signals():
    """Analyze why new symbols aren't generating signals."""
    print("🔬 Deep Analysis: Why No Signals?")
    print("=" * 50)
    print()
    
    try:
        # Load universe data
        universe_data = pd.read_parquet('data/eod_prices.parquet')
        new_symbols = ['COCHINSHIP.NS', 'MAZDOCK.NS']
        
        for symbol in new_symbols:
            symbol_data = universe_data[universe_data['symbol'] == symbol]
            
            if len(symbol_data) > 0:
                print(f"📊 {symbol} Detailed Analysis:")
                
                # Basic stats
                print(f"   Records: {len(symbol_data)}")
                print(f"   Date Range: {symbol_data['date'].min()} to {symbol_data['date'].max()}")
                
                # Check for sufficient data
                symbol_data_sorted = symbol_data.sort_values('date')
                
                # Calculate basic technical indicators that might be needed
                symbol_data_sorted['sma_20'] = symbol_data_sorted['close'].rolling(window=20).mean()
                symbol_data_sorted['sma_50'] = symbol_data_sorted['close'].rolling(window=50).mean()
                symbol_data_sorted['volume_sma'] = symbol_data_sorted['volume'].rolling(window=20).mean()
                symbol_data_sorted['price_change'] = symbol_data_sorted['close'].pct_change()
                
                # Check recent data
                recent_data = symbol_data_sorted[symbol_data_sorted['date'] >= '2025-10-20']
                
                print(f"   Recent Records (Oct 20-24): {len(recent_data)}")
                
                if len(recent_data) > 0:
                    latest = recent_data.iloc[-1]
                    print(f"   Latest Price: ₹{latest['close']:.2f}")
                    print(f"   Latest Volume: {latest['volume']:,}")
                    
                    # Check if we have enough data for indicators
                    sma_20_available = not pd.isna(latest.get('sma_20', np.nan))
                    sma_50_available = not pd.isna(latest.get('sma_50', np.nan))
                    
                    print(f"   SMA 20 Available: {'✅' if sma_20_available else '❌'}")
                    print(f"   SMA 50 Available: {'✅' if sma_50_available else '❌'}")
                    
                    # Check volume
                    avg_volume = recent_data['volume'].mean()
                    latest_volume = latest['volume']
                    volume_ratio = latest_volume / avg_volume if avg_volume > 0 else 0
                    
                    print(f"   Volume Ratio: {volume_ratio:.2f}x")
                    
                    # Check price momentum
                    if len(recent_data) >= 2:
                        price_change = (latest['close'] - recent_data.iloc[-2]['close']) / recent_data.iloc[-2]['close'] * 100
                        print(f"   Latest Price Change: {price_change:+.2f}%")
                
                # Check data quality
                missing_data = symbol_data_sorted.isnull().sum()
                print(f"   Missing Data Check:")
                for col in ['open', 'high', 'low', 'close', 'volume']:
                    missing_count = missing_data.get(col, 0)
                    print(f"      {col}: {missing_count} missing")
                
                print()
                
    except Exception as e:
        print(f"❌ Error in analysis: {e}")

def check_signal_criteria():
    """Check what criteria might be preventing signal generation."""
    print("🎯 Signal Generation Criteria Analysis")
    print("=" * 50)
    print()
    
    print("Common reasons why new symbols don't generate signals:")
    print()
    print("1. **Insufficient Historical Data**:")
    print("   - Signal algorithms often require 50-200+ days of data")
    print("   - Technical indicators need lookback periods")
    print("   - Our symbols have 694 records (should be sufficient)")
    print()
    
    print("2. **Signal Criteria Not Met**:")
    print("   - Price momentum thresholds")
    print("   - Volume requirements")
    print("   - Technical indicator conditions")
    print("   - Market regime filters")
    print()
    
    print("3. **Data Quality Issues**:")
    print("   - Missing price data")
    print("   - Zero volume days")
    print("   - Data gaps")
    print()
    
    print("4. **Market Conditions**:")
    print("   - Current market regime may not favor these sectors")
    print("   - Shipbuilding sector may be in different cycle")
    print()
    
    print("5. **Algorithm Configuration**:")
    print("   - Signal thresholds may be too strict")
    print("   - Sector-specific filters")
    print("   - Risk management constraints")
    print()

def suggest_next_steps():
    """Suggest next steps to get signals for new symbols."""
    print("🚀 Next Steps to Generate Signals")
    print("=" * 50)
    print()
    
    print("1. **Wait for More Data**:")
    print("   - Signals may appear after a few more trading days")
    print("   - System needs to process the new data")
    print()
    
    print("2. **Check Signal Configuration**:")
    print("   - Review signal generation parameters")
    print("   - Check if sector-specific filters exist")
    print("   - Verify threshold settings")
    print()
    
    print("3. **Manual Signal Check**:")
    print("   - Run individual symbol analysis")
    print("   - Check technical indicators manually")
    print("   - Verify data quality")
    print()
    
    print("4. **Monitor Daily Updates**:")
    print("   - Check signals after each trading day")
    print("   - New data may trigger signal generation")
    print()
    
    print("5. **Contact System Administrator**:")
    print("   - If signals don't appear after 1-2 weeks")
    print("   - May need algorithm adjustment")
    print()

def main():
    """Main function."""
    print("=" * 80)
    print("🔍 NEW SYMBOLS SIGNAL ANALYSIS")
    print("=" * 80)
    print()
    
    # Run focused backtest
    signals_df = run_focused_backtest_for_new_symbols()
    
    # Analyze why no signals
    analyze_why_no_signals()
    
    # Check signal criteria
    check_signal_criteria()
    
    # Suggest next steps
    suggest_next_steps()
    
    print("=" * 80)
    print("✅ ANALYSIS COMPLETE")
    print("=" * 80)

if __name__ == "__main__":
    main()

