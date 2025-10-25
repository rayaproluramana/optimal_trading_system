#!/usr/bin/env python3
"""
Analyze Complete Historical Dataset
===================================

Analyze our complete historical dataset and run proper backtest
with all available historical data.
"""

import pandas as pd
from datetime import datetime, timedelta
import subprocess
import os

def analyze_complete_dataset():
    """Analyze our complete historical dataset."""
    print("📊 Analyzing Complete Historical Dataset")
    print("=" * 50)
    print()
    
    try:
        df = pd.read_parquet('data/eod_prices.parquet')
        
        print(f"📈 Dataset Summary:")
        print(f"   Total records: {len(df):,}")
        print(f"   Date range: {df['date'].min()} to {df['date'].max()}")
        print(f"   Total symbols: {df['symbol'].nunique()}")
        print()
        
        # Check recent dates
        print("📅 Recent trading dates:")
        recent_dates = sorted(df['date'].dt.date.unique()[-10:])
        for date in recent_dates:
            count = len(df[df['date'].dt.date == date])
            print(f"   {date}: {count} records")
        print()
        
        # Check October 23rd and 24th specifically
        oct23_count = len(df[df['date'].dt.date == pd.to_datetime('2025-10-23').date()])
        oct24_count = len(df[df['date'].dt.date == pd.to_datetime('2025-10-24').date()])
        
        print("🔍 October 2025 Data:")
        print(f"   October 23rd: {oct23_count} records")
        print(f"   October 24th: {oct24_count} records")
        print()
        
        # Check data completeness
        print("📊 Data Completeness Check:")
        symbol_counts = df['symbol'].value_counts()
        print(f"   Symbols with most data: {symbol_counts.max()} records")
        print(f"   Symbols with least data: {symbol_counts.min()} records")
        print(f"   Average records per symbol: {symbol_counts.mean():.1f}")
        print()
        
        # Sample symbols
        print("📈 Sample symbols with recent data:")
        sample_symbols = ['DCBBANK.NS', 'CIPLA.NS', 'RELIANCE.NS', 'TCS.NS', 'HDFCBANK.NS']
        for symbol in sample_symbols:
            symbol_data = df[df['symbol'] == symbol]
            if len(symbol_data) > 0:
                latest_date = symbol_data['date'].max()
                latest_price = symbol_data[symbol_data['date'] == latest_date]['close'].iloc[0]
                print(f"   {symbol}: Latest {latest_date.strftime('%Y-%m-%d')} - ₹{latest_price:.2f}")
        print()
        
        return df
        
    except Exception as e:
        print(f"❌ Error analyzing dataset: {e}")
        return None

def run_comprehensive_backtest():
    """Run comprehensive backtest with all historical data."""
    print("🎯 Running Comprehensive Backtest")
    print("=" * 50)
    print()
    
    try:
        # Run backtest for October 23rd with full historical context
        print("📊 Running backtest for October 23rd...")
        result = subprocess.run([
            'python', 'scripts/run_execution_fixed_patch_kit.py',
            '--config', 'config/champion_v2_execution_fixed_patch_kit.yaml',
            '--start-date', '2025-10-23',
            '--end-date', '2025-10-23'
        ], capture_output=True, text=True, timeout=300)
        
        if result.returncode == 0:
            print("✅ Backtest completed successfully")
            
            # Check signals file
            signals_file = 'results/signals_2025-10-24.csv'
            if os.path.exists(signals_file):
                signals_df = pd.read_csv(signals_file)
                oct23_signals = signals_df[signals_df['date'] == '2025-10-23']
                
                print(f"📊 Generated {len(oct23_signals)} signals for October 23rd")
                
                if len(oct23_signals) > 0:
                    buy_signals = oct23_signals[oct23_signals['rec_type'] == 'BUY']
                    sell_signals = oct23_signals[oct23_signals['rec_type'] == 'SELL']
                    
                    print(f"   BUY signals: {len(buy_signals)}")
                    print(f"   SELL signals: {len(sell_signals)}")
                    
                    # Show top BUY signals
                    if len(buy_signals) > 0:
                        print("\n🎯 Top BUY Signals:")
                        top_buy = buy_signals.nlargest(5, 'score')
                        for _, row in top_buy.iterrows():
                            print(f"   {row['symbol']}: Score {row['score']:.4f}, Price ₹{row['close']:.2f}")
                    
                    return True
                else:
                    print("❌ No signals generated - checking configuration...")
                    return False
            else:
                print("❌ Signals file not found")
                return False
        else:
            print("❌ Backtest failed")
            print("Error:", result.stderr[:500])
            return False
            
    except Exception as e:
        print(f"❌ Error running backtest: {e}")
        return False

def run_extended_backtest():
    """Run extended backtest to ensure we have enough historical context."""
    print("\n🔄 Running Extended Backtest")
    print("=" * 50)
    print()
    
    try:
        # Run backtest for a longer period to ensure signals are generated
        print("📊 Running extended backtest (October 20-24)...")
        result = subprocess.run([
            'python', 'scripts/run_execution_fixed_patch_kit.py',
            '--config', 'config/champion_v2_execution_fixed_patch_kit.yaml',
            '--start-date', '2025-10-20',
            '--end-date', '2025-10-24'
        ], capture_output=True, text=True, timeout=600)
        
        if result.returncode == 0:
            print("✅ Extended backtest completed successfully")
            
            # Check signals file
            signals_file = 'results/signals_2025-10-24.csv'
            if os.path.exists(signals_file):
                signals_df = pd.read_csv(signals_file)
                
                print(f"📊 Generated {len(signals_df)} total signals")
                
                # Check for October 23rd and 24th signals
                oct23_signals = signals_df[signals_df['date'] == '2025-10-23']
                oct24_signals = signals_df[signals_df['date'] == '2025-10-24']
                
                print(f"   October 23rd signals: {len(oct23_signals)}")
                print(f"   October 24th signals: {len(oct24_signals)}")
                
                if len(oct23_signals) > 0 or len(oct24_signals) > 0:
                    return signals_df
                else:
                    print("❌ Still no signals for target dates")
                    return None
            else:
                print("❌ Signals file not found")
                return None
        else:
            print("❌ Extended backtest failed")
            print("Error:", result.stderr[:500])
            return None
            
    except Exception as e:
        print(f"❌ Error running extended backtest: {e}")
        return None

def generate_final_recommendations(signals_df):
    """Generate final recommendations."""
    print("\n📄 Generating Final Recommendations")
    print("=" * 50)
    print()
    
    try:
        # Generate recommendations for October 23rd
        if len(signals_df[signals_df['date'] == '2025-10-23']) > 0:
            result = subprocess.run([
                'python', 'scripts/reco_from_signals.py',
                '--signals_csv', 'results/signals_2025-10-24.csv',
                '--output', 'results/final_oct23_recommendations.md'
            ], capture_output=True, text=True)
            
            if result.returncode == 0:
                print("✅ October 23rd recommendations generated")
            else:
                print("❌ Failed to generate October 23rd recommendations")
        
        # Generate recommendations for October 24th
        if len(signals_df[signals_df['date'] == '2025-10-24']) > 0:
            result = subprocess.run([
                'python', 'scripts/reco_from_signals.py',
                '--signals_csv', 'results/signals_2025-10-24.csv',
                '--output', 'results/final_oct24_recommendations.md'
            ], capture_output=True, text=True)
            
            if result.returncode == 0:
                print("✅ October 24th recommendations generated")
            else:
                print("❌ Failed to generate October 24th recommendations")
        
        return True
        
    except Exception as e:
        print(f"❌ Error generating recommendations: {e}")
        return False

def main():
    """Main function."""
    print("=" * 80)
    print("📊 COMPLETE HISTORICAL DATASET ANALYSIS & BACKTEST")
    print("=" * 80)
    print()
    
    # Step 1: Analyze complete dataset
    df = analyze_complete_dataset()
    
    if df is not None:
        # Step 2: Run comprehensive backtest
        backtest_success = run_comprehensive_backtest()
        
        if not backtest_success:
            # Step 3: Run extended backtest if needed
            signals_df = run_extended_backtest()
            
            if signals_df is not None:
                # Step 4: Generate final recommendations
                rec_success = generate_final_recommendations(signals_df)
                
                if rec_success:
                    print("\n" + "=" * 80)
                    print("✅ COMPLETE SUCCESS!")
                    print("=" * 80)
                    print()
                    print("🎯 Recommendations generated using complete historical dataset!")
                    print("📄 Check:")
                    print("   - results/final_oct23_recommendations.md")
                    print("   - results/final_oct24_recommendations.md")
                else:
                    print("\n❌ Failed to generate final recommendations")
            else:
                print("\n❌ Extended backtest failed")
        else:
            print("\n✅ Backtest successful with signals generated")
    else:
        print("\n❌ Failed to analyze dataset")
    
    print("\n" + "=" * 80)

if __name__ == "__main__":
    main()

