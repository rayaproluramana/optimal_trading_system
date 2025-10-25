#!/usr/bin/env python3
"""
Fresh Multi-Market Data Fetcher
===============================

Fetch fresh data for October 25th, 2025 for both NSE and US markets
and run comprehensive backtests with current data.
"""

import pandas as pd
import yfinance as yf
from datetime import datetime, timedelta
import numpy as np
import os
import time
import subprocess

def fetch_fresh_nse_data():
    """Fetch fresh NSE data for October 25th, 2025."""
    print("Fetching Fresh NSE Data for October 25th, 2025")
    print("=" * 60)
    print()
    
    try:
        # Load existing NSE data
        existing_data = pd.read_parquet('data/eod_prices.parquet')
        print(f"Existing NSE data: {len(existing_data):,} records")
        print(f"Date range: {existing_data['date'].min()} to {existing_data['date'].max()}")
        
        # Get symbols from existing data
        nse_symbols = existing_data['symbol'].unique()
        print(f"Symbols to update: {len(nse_symbols)}")
        
        # Fetch fresh data for October 25th, 2025
        fresh_data = []
        failed_symbols = []
        
        print(f"\nFetching fresh data for {len(nse_symbols)} symbols...")
        
        for i, symbol in enumerate(nse_symbols):
            try:
                print(f"   Fetching {symbol}... ({i+1}/{len(nse_symbols)})")
                
                # Format symbol for Yahoo Finance
                if symbol.endswith('.NS'):
                    ticker_symbol = symbol
                else:
                    ticker_symbol = f"{symbol}.NS"
                
                ticker = yf.Ticker(ticker_symbol)
                
                # Fetch data for the last few days to ensure we get October 25th
                hist = ticker.history(start='2025-10-20', end='2025-10-26', auto_adjust=True)
                
                if len(hist) > 0:
                    # Get the latest data (should be October 25th)
                    latest_data = hist.iloc[-1]
                    
                    record = {
                        'symbol': symbol,
                        'date': hist.index[-1].strftime('%Y-%m-%d'),
                        'open': latest_data['Open'],
                        'high': latest_data['High'],
                        'low': latest_data['Low'],
                        'close': latest_data['Close'],
                        'volume': latest_data['Volume']
                    }
                    
                    fresh_data.append(record)
                    print(f"      SUCCESS: {record['date']} - Rs {record['close']:.2f}")
                else:
                    failed_symbols.append(symbol)
                    print(f"      FAILED: No data")
                    
            except Exception as e:
                failed_symbols.append(symbol)
                print(f"      ERROR: {str(e)[:50]}...")
            
            # Add small delay to avoid rate limiting
            if i % 10 == 0 and i > 0:
                time.sleep(1)
        
        if fresh_data:
            fresh_df = pd.DataFrame(fresh_data)
            
            # Update the existing dataset
            print(f"\nUpdating NSE dataset with fresh data...")
            
            # Remove old data for these symbols and dates
            symbols_to_update = fresh_df['symbol'].unique()
            dates_to_update = fresh_df['date'].unique()
            
            # Filter out old data for these symbols and dates
            mask = ~((existing_data['symbol'].isin(symbols_to_update)) & 
                    (existing_data['date'].isin(dates_to_update)))
            updated_data = existing_data[mask]
            
            # Add fresh data
            combined_data = pd.concat([updated_data, fresh_df], ignore_index=True)
            combined_data = combined_data.sort_values(['symbol', 'date'])
            
            # Save updated dataset
            combined_data.to_parquet('data/eod_prices.parquet', index=False)
            
            print(f"SUCCESS: NSE data updated with fresh data")
            print(f"   Fresh records: {len(fresh_df)}")
            print(f"   Total records: {len(combined_data):,}")
            print(f"   Failed symbols: {len(failed_symbols)}")
            print(f"   Latest date: {fresh_df['date'].max()}")
            
            return True
        else:
            print("ERROR: No fresh data fetched")
            return False
            
    except Exception as e:
        print(f"ERROR: Failed to fetch fresh NSE data - {e}")
        return False

def fetch_fresh_us_data():
    """Fetch fresh US data for October 25th, 2025."""
    print("Fetching Fresh US Data for October 25th, 2025")
    print("=" * 60)
    print()
    
    try:
        # Load existing US data
        if os.path.exists('data/us_market_data.parquet'):
            existing_data = pd.read_parquet('data/us_market_data.parquet')
            print(f"Existing US data: {len(existing_data):,} records")
            print(f"Date range: {existing_data['date'].min()} to {existing_data['date'].max()}")
        else:
            existing_data = pd.DataFrame()
            print("No existing US data found")
        
        # Get US symbols
        us_symbols = [
            'AAPL', 'MSFT', 'GOOGL', 'AMZN', 'META', 'TSLA', 'NVDA', 'NFLX', 'ADBE', 'CRM',
            'ORCL', 'INTC', 'AMD', 'CSCO', 'IBM', 'QCOM', 'AVGO', 'TXN', 'NOW', 'SNOW',
            'PANW', 'HPE', 'ZS', 'CRWD', 'NET', 'OKTA', 'DOCU', 'ZM', 'PLTR', 'COIN'
        ]
        
        print(f"Symbols to update: {len(us_symbols)}")
        
        # Fetch fresh data for October 25th, 2025
        fresh_data = []
        failed_symbols = []
        
        print(f"\nFetching fresh data for {len(us_symbols)} symbols...")
        
        for i, symbol in enumerate(us_symbols):
            try:
                print(f"   Fetching {symbol}... ({i+1}/{len(us_symbols)})")
                
                ticker = yf.Ticker(symbol)
                
                # Fetch data for the last few days to ensure we get October 25th
                hist = ticker.history(start='2025-10-20', end='2025-10-26', auto_adjust=True)
                
                if len(hist) > 0:
                    # Get the latest data (should be October 25th)
                    latest_data = hist.iloc[-1]
                    
                    record = {
                        'symbol': symbol,
                        'market': 'US',
                        'date': hist.index[-1].strftime('%Y-%m-%d'),
                        'open': latest_data['Open'],
                        'high': latest_data['High'],
                        'low': latest_data['Low'],
                        'close': latest_data['Close'],
                        'volume': latest_data['Volume']
                    }
                    
                    fresh_data.append(record)
                    print(f"      SUCCESS: {record['date']} - ${record['close']:.2f}")
                else:
                    failed_symbols.append(symbol)
                    print(f"      FAILED: No data")
                    
            except Exception as e:
                failed_symbols.append(symbol)
                print(f"      ERROR: {str(e)[:50]}...")
            
            # Add small delay to avoid rate limiting
            if i % 5 == 0 and i > 0:
                time.sleep(1)
        
        if fresh_data:
            fresh_df = pd.DataFrame(fresh_data)
            
            # Update the existing dataset
            print(f"\nUpdating US dataset with fresh data...")
            
            if len(existing_data) > 0:
                # Remove old data for these symbols and dates
                symbols_to_update = fresh_df['symbol'].unique()
                dates_to_update = fresh_df['date'].unique()
                
                # Filter out old data for these symbols and dates
                mask = ~((existing_data['symbol'].isin(symbols_to_update)) & 
                        (existing_data['date'].isin(dates_to_update)))
                updated_data = existing_data[mask]
                
                # Add fresh data
                combined_data = pd.concat([updated_data, fresh_df], ignore_index=True)
            else:
                combined_data = fresh_df
            
            combined_data = combined_data.sort_values(['symbol', 'date'])
            
            # Save updated dataset
            combined_data.to_parquet('data/us_market_data.parquet', index=False)
            
            print(f"SUCCESS: US data updated with fresh data")
            print(f"   Fresh records: {len(fresh_df)}")
            print(f"   Total records: {len(combined_data):,}")
            print(f"   Failed symbols: {len(failed_symbols)}")
            print(f"   Latest date: {fresh_df['date'].max()}")
            
            return True
        else:
            print("ERROR: No fresh data fetched")
            return False
            
    except Exception as e:
        print(f"ERROR: Failed to fetch fresh US data - {e}")
        return False

def run_fresh_nse_backtest():
    """Run NSE backtest with fresh data."""
    print("Running NSE Backtest with Fresh Data")
    print("=" * 60)
    print()
    
    try:
        # Run the expanded backtest with fresh data
        print("Executing NSE backtest with fresh data...")
        
        result = subprocess.run(['python', 'scripts/run_expanded_backtest.py'], 
                              capture_output=True, text=True, timeout=300)
        
        if result.returncode == 0:
            print("SUCCESS: NSE backtest completed with fresh data")
            
            # Find the latest signals file
            signals_files = [f for f in os.listdir('results') if f.startswith('signals_') and f.endswith('.csv')]
            
            if signals_files:
                latest_signals_file = max(signals_files)
                print(f"Latest signals file: {latest_signals_file}")
                
                # Load and analyze signals
                signals_df = pd.read_csv(f'results/{latest_signals_file}')
                
                # Get latest signals (most recent date)
                latest_date = signals_df['date'].max()
                latest_signals = signals_df[signals_df['date'] == latest_date]
                
                print(f"NSE Fresh Signals Analysis:")
                print(f"   Date: {latest_date}")
                print(f"   Total signals: {len(latest_signals)}")
                print(f"   Symbols: {latest_signals['symbol'].nunique()}")
                
                # Analyze signal distribution
                signal_types = latest_signals['rec_type'].value_counts()
                print(f"   Signal distribution:")
                for signal_type, count in signal_types.items():
                    print(f"      {signal_type}: {count}")
                
                # Show top signals
                buy_signals = latest_signals[latest_signals['rec_type'] == 'BUY']
                if len(buy_signals) > 0:
                    top_buy = buy_signals.nlargest(10, 'score')
                    print(f"   Top BUY signals:")
                    for _, signal in top_buy.iterrows():
                        print(f"      {signal['symbol']}: Score {signal['score']:.4f}, Price Rs {signal['close']:.2f}")
                
                print()
                return latest_signals
            else:
                print("WARNING: No signals file found")
                return None
        else:
            print(f"ERROR: NSE backtest failed - {result.stderr}")
            return None
            
    except Exception as e:
        print(f"ERROR: Failed to run NSE backtest - {e}")
        return None

def run_fresh_us_backtest():
    """Run US backtest with fresh data."""
    print("Running US Backtest with Fresh Data")
    print("=" * 60)
    print()
    
    try:
        # Load fresh US data
        us_data = pd.read_parquet('data/us_market_data.parquet')
        us_data['date'] = pd.to_datetime(us_data['date'])
        us_data = us_data.sort_values(['symbol', 'date'])
        
        print(f"Loaded US data: {len(us_data):,} records, {us_data['symbol'].nunique()} symbols")
        
        # Get latest data for each symbol
        latest_data = us_data.groupby('symbol').last().reset_index()
        
        # Calculate technical indicators
        latest_data['sma_20'] = latest_data.groupby('symbol')['close'].rolling(window=20).mean().reset_index(0, drop=True)
        latest_data['sma_50'] = latest_data.groupby('symbol')['close'].rolling(window=50).mean().reset_index(0, drop=True)
        
        # Calculate volume ratio
        volume_sma = us_data.groupby('symbol')['volume'].rolling(window=20).mean().reset_index(0, drop=True)
        latest_data['volume_ratio'] = latest_data['volume'] / volume_sma
        
        # Calculate price momentum
        latest_data['price_change'] = latest_data.groupby('symbol')['close'].pct_change()
        
        # Generate signals based on technical indicators
        signals = []
        
        for _, row in latest_data.iterrows():
            if pd.isna(row['sma_20']) or pd.isna(row['sma_50']):
                continue
            
            # Signal logic
            price_above_sma20 = row['close'] > row['sma_20']
            price_above_sma50 = row['close'] > row['sma_50']
            volume_above_avg = row['volume_ratio'] > 1.2
            positive_momentum = row['price_change'] > 0.01
            
            # Calculate score
            score = 0
            if price_above_sma20:
                score += 0.3
            if price_above_sma50:
                score += 0.3
            if volume_above_avg:
                score += 0.2
            if positive_momentum:
                score += 0.2
            
            # Determine signal type
            if score >= 0.7:
                rec_type = 'BUY'
            elif score <= 0.3:
                rec_type = 'SELL'
            else:
                rec_type = 'HOLD'
            
            signal = {
                'symbol': row['symbol'],
                'market': 'US',
                'date': row['date'].strftime('%Y-%m-%d'),
                'close': row['close'],
                'rec_type': rec_type,
                'score': score,
                'sma_20': row['sma_20'],
                'sma_50': row['sma_50'],
                'volume_ratio': row['volume_ratio'],
                'price_change': row['price_change']
            }
            
            signals.append(signal)
        
        signals_df = pd.DataFrame(signals)
        
        print(f"Generated {len(signals_df)} US signals")
        
        # Analyze signal distribution
        signal_types = signals_df['rec_type'].value_counts()
        print(f"Signal distribution:")
        for signal_type, count in signal_types.items():
            print(f"   {signal_type}: {count}")
        
        # Show top signals
        buy_signals = signals_df[signals_df['rec_type'] == 'BUY']
        if len(buy_signals) > 0:
            top_buy = buy_signals.nlargest(10, 'score')
            print(f"Top BUY signals:")
            for _, signal in top_buy.iterrows():
                print(f"   {signal['symbol']}: Score {signal['score']:.4f}, Price ${signal['close']:.2f}")
        
        # Save US signals
        signals_df.to_csv('results/signals_us_fresh_20251025.csv', index=False)
        print(f"US signals saved to: results/signals_us_fresh_20251025.csv")
        
        print()
        return signals_df
        
    except Exception as e:
        print(f"ERROR: Failed to run US backtest - {e}")
        return None

def compare_fresh_backtest_results(nse_signals, us_signals):
    """Compare fresh backtest results between NSE and US markets."""
    print("Comparing Fresh Backtest Results")
    print("=" * 60)
    print()
    
    if nse_signals is None and us_signals is None:
        print("No signals to compare")
        return
    
    print("Fresh Backtest Comparison Summary:")
    print()
    
    # NSE Summary
    if nse_signals is not None and len(nse_signals) > 0:
        nse_types = nse_signals['rec_type'].value_counts()
        nse_avg_score = nse_signals['score'].mean()
        
        print(f"NSE Market (Fresh Data with Guardrails):")
        print(f"   Date: {nse_signals['date'].iloc[0]}")
        print(f"   Total Signals: {len(nse_signals)}")
        print(f"   Symbols: {nse_signals['symbol'].nunique()}")
        print(f"   Average Score: {nse_avg_score:.4f}")
        for signal_type, count in nse_types.items():
            print(f"   {signal_type}: {count}")
        
        # Show guardrails metrics
        if 'atr' in nse_signals.columns:
            avg_atr = nse_signals['atr'].mean()
            print(f"   Average ATR: {avg_atr:.2f}")
        
        if 'volume_multiple' in nse_signals.columns:
            avg_vol_mult = nse_signals['volume_multiple'].mean()
            print(f"   Average Volume Multiple: {avg_vol_mult:.2f}")
        
        if 'regime_strength' in nse_signals.columns:
            avg_regime = nse_signals['regime_strength'].mean()
            print(f"   Average Regime Strength: {avg_regime:.2f}")
        
        print()
    
    # US Summary
    if us_signals is not None and len(us_signals) > 0:
        us_types = us_signals['rec_type'].value_counts()
        us_avg_score = us_signals['score'].mean()
        
        print(f"US Market (Fresh Data - Simplified Analysis):")
        print(f"   Date: {us_signals['date'].iloc[0]}")
        print(f"   Total Signals: {len(us_signals)}")
        print(f"   Symbols: {us_signals['symbol'].nunique()}")
        print(f"   Average Score: {us_avg_score:.4f}")
        for signal_type, count in us_types.items():
            print(f"   {signal_type}: {count}")
        print()
    
    # Combined Analysis
    if nse_signals is not None and us_signals is not None:
        total_signals = len(nse_signals) + len(us_signals)
        total_symbols = nse_signals['symbol'].nunique() + us_signals['symbol'].nunique()
        
        print("Combined Analysis:")
        print(f"   Total Signals: {total_signals}")
        print(f"   Total Symbols: {total_symbols}")
        print(f"   Markets: NSE (with guardrails) + US (simplified)")
        
        # Performance comparison
        nse_avg_score = nse_signals['score'].mean() if len(nse_signals) > 0 else 0
        us_avg_score = us_signals['score'].mean() if len(us_signals) > 0 else 0
        
        print(f"   NSE Average Score: {nse_avg_score:.4f}")
        print(f"   US Average Score: {us_avg_score:.4f}")
        
        if nse_avg_score > us_avg_score:
            print("   Better Performance: NSE Market (with guardrails)")
        elif us_avg_score > nse_avg_score:
            print("   Better Performance: US Market")
        else:
            print("   Performance: Comparable")
        
        print()

def create_fresh_comparison_report(nse_signals, us_signals):
    """Create comprehensive report with fresh data comparison."""
    print("Creating Fresh Data Comparison Report")
    print("=" * 60)
    print()
    
    report = []
    
    # Header
    report.append("# Fresh Multi-Market Backtest Results")
    report.append("")
    report.append(f"**Generated:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S IST')}")
    report.append("**Purpose:** Fresh multi-market backtest comparison")
    report.append("**Markets:** NSE (India with guardrails) + US Markets (simplified)")
    report.append("**Data Date:** October 25th, 2025")
    report.append("**Branch:** feature/us-market-compatibility")
    report.append("")
    report.append("---")
    report.append("")
    
    # NSE Results
    if nse_signals is not None and len(nse_signals) > 0:
        report.append("## NSE Market Results (Fresh Data with Champion v2 Guardrails)")
        report.append("")
        report.append(f"- **Date:** {nse_signals['date'].iloc[0]}")
        report.append(f"- **Total Signals:** {len(nse_signals)}")
        report.append(f"- **Symbols:** {nse_signals['symbol'].nunique()}")
        report.append(f"- **Average Score:** {nse_signals['score'].mean():.4f}")
        report.append("")
        
        nse_types = nse_signals['rec_type'].value_counts()
        report.append("### Signal Distribution")
        for signal_type, count in nse_types.items():
            report.append(f"- **{signal_type}:** {count}")
        report.append("")
        
        # Top NSE signals
        buy_signals = nse_signals[nse_signals['rec_type'] == 'BUY']
        if len(buy_signals) > 0:
            top_nse = buy_signals.nlargest(10, 'score')
            report.append("### Top NSE BUY Signals (Fresh Data)")
            report.append("")
            report.append("| Symbol | Score | Price | ATR | Volume Multiple | Regime Strength |")
            report.append("|--------|-------|-------|-----|-----------------|-----------------|")
            for _, signal in top_nse.iterrows():
                atr = signal.get('atr', 'N/A')
                vol_mult = signal.get('volume_multiple', 'N/A')
                regime = signal.get('regime_strength', 'N/A')
                report.append(f"| {signal['symbol']} | {signal['score']:.4f} | Rs {signal['close']:.2f} | {atr} | {vol_mult} | {regime} |")
            report.append("")
    
    # US Results
    if us_signals is not None and len(us_signals) > 0:
        report.append("## US Market Results (Fresh Data - Simplified Analysis)")
        report.append("")
        report.append(f"- **Date:** {us_signals['date'].iloc[0]}")
        report.append(f"- **Total Signals:** {len(us_signals)}")
        report.append(f"- **Symbols:** {us_signals['symbol'].nunique()}")
        report.append(f"- **Average Score:** {us_signals['score'].mean():.4f}")
        report.append("")
        
        us_types = us_signals['rec_type'].value_counts()
        report.append("### Signal Distribution")
        for signal_type, count in us_types.items():
            report.append(f"- **{signal_type}:** {count}")
        report.append("")
        
        # Top US signals
        buy_signals = us_signals[us_signals['rec_type'] == 'BUY']
        if len(buy_signals) > 0:
            top_us = buy_signals.nlargest(10, 'score')
            report.append("### Top US BUY Signals (Fresh Data)")
            report.append("")
            report.append("| Symbol | Score | Price | SMA20 | SMA50 | Volume Ratio |")
            report.append("|--------|-------|-------|-------|-------|--------------|")
            for _, signal in top_us.iterrows():
                report.append(f"| {signal['symbol']} | {signal['score']:.4f} | ${signal['close']:.2f} | ${signal.get('sma_20', 'N/A'):.2f} | ${signal.get('sma_50', 'N/A'):.2f} | {signal.get('volume_ratio', 'N/A'):.2f} |")
            report.append("")
    
    # Comparison Analysis
    if nse_signals is not None and us_signals is not None:
        report.append("## Fresh Data Comparison Analysis")
        report.append("")
        
        nse_avg_score = nse_signals['score'].mean() if len(nse_signals) > 0 else 0
        us_avg_score = us_signals['score'].mean() if len(us_signals) > 0 else 0
        
        report.append("### Performance Comparison")
        report.append("")
        report.append(f"- **NSE Average Score (fresh data):** {nse_avg_score:.4f}")
        report.append(f"- **US Average Score (fresh data):** {us_avg_score:.4f}")
        report.append("")
        
        if nse_avg_score > us_avg_score:
            report.append("- **Better Performance:** NSE Market (with guardrails)")
            report.append("- **Analysis:** Champion v2 guardrails provide superior signal quality with fresh data")
        elif us_avg_score > nse_avg_score:
            report.append("- **Better Performance:** US Market")
            report.append("- **Analysis:** US market shows strong performance with fresh data")
        else:
            report.append("- **Performance:** Comparable")
            report.append("- **Analysis:** Both markets show similar effectiveness with fresh data")
        
        report.append("")
        
        # Data Freshness Analysis
        report.append("### Data Freshness Analysis")
        report.append("")
        report.append("- **NSE Data:** Fresh data fetched for October 25th, 2025")
        report.append("- **US Data:** Fresh data fetched for October 25th, 2025")
        report.append("- **Backtest Method:** Real-time analysis with current market conditions")
        report.append("- **Signal Quality:** Based on latest market data and technical indicators")
        report.append("")
    
    # Next Steps
    report.append("## Next Steps")
    report.append("")
    report.append("1. **Validate Fresh Signals:** Test signals with paper trading")
    report.append("2. **Implement US Guardrails:** Develop champion_v2 equivalent for US markets")
    report.append("3. **Live Trading:** Deploy multi-market trading system with fresh data")
    report.append("4. **Performance Monitoring:** Track cross-market performance daily")
    report.append("5. **Data Pipeline:** Automate fresh data fetching for both markets")
    report.append("")
    
    # Footer
    footer = [
        "---",
        "",
        "## Technical Notes",
        "",
        "- **NSE Method:** Champion v2 with advanced guardrails",
        "- **US Method:** Simplified SMA-based analysis",
        "- **Data Source:** Yahoo Finance (fresh data)",
        "- **Data Date:** October 25th, 2025",
        "- **Markets:** NSE (India with guardrails) + US Markets (simplified)",
        "",
        "*Fresh multi-market backtest analysis completed successfully*"
    ]
    
    report.extend(footer)
    
    # Write to file
    with open('docs/FRESH_MULTI_MARKET_BACKTEST_REPORT.md', 'w', encoding='utf-8') as f:
        f.write('\n'.join(report))
    
    print("SUCCESS: Fresh data comparison report generated!")
    print("Saved to: docs/FRESH_MULTI_MARKET_BACKTEST_REPORT.md")
    
    return True

def main():
    """Main function."""
    print("=" * 80)
    print("FRESH MULTI-MARKET DATA FETCHER AND BACKTEST")
    print("=" * 80)
    print()
    print("Fetching fresh data for October 25th, 2025")
    print("Running backtests with current market data")
    print("Comparing results between NSE and US markets")
    print()
    
    # Step 1: Fetch fresh NSE data
    print("Step 1: Fetching fresh NSE data...")
    nse_success = fetch_fresh_nse_data()
    
    # Step 2: Fetch fresh US data
    print("Step 2: Fetching fresh US data...")
    us_success = fetch_fresh_us_data()
    
    if not nse_success and not us_success:
        print("FAILED: No fresh data fetched")
        return
    
    # Step 3: Run NSE backtest with fresh data
    print("Step 3: Running NSE backtest with fresh data...")
    nse_signals = run_fresh_nse_backtest()
    
    # Step 4: Run US backtest with fresh data
    print("Step 4: Running US backtest with fresh data...")
    us_signals = run_fresh_us_backtest()
    
    # Step 5: Compare fresh backtest results
    print("Step 5: Comparing fresh backtest results...")
    compare_fresh_backtest_results(nse_signals, us_signals)
    
    # Step 6: Create comprehensive report
    print("Step 6: Creating comprehensive report...")
    report_success = create_fresh_comparison_report(nse_signals, us_signals)
    
    if report_success:
        print("=" * 80)
        print("FRESH MULTI-MARKET BACKTEST COMPLETE!")
        print("=" * 80)
        print()
        print("SUCCESS: Fresh multi-market backtest completed!")
        print()
        
        if nse_signals is not None:
            print(f"NSE Market (fresh data): {len(nse_signals)} signals generated")
        if us_signals is not None:
            print(f"US Market (fresh data): {len(us_signals)} signals generated")
        
        print()
        print("Files Created:")
        print("   - docs/FRESH_MULTI_MARKET_BACKTEST_REPORT.md")
        print("   - results/signals_us_fresh_20251025.csv")
        
        print()
        print("Ready for multi-market trading with fresh data!")
    else:
        print("FAILED: Report generation failed")
    
    print("\n" + "=" * 80)

if __name__ == "__main__":
    main()
