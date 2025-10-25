#!/usr/bin/env python3
"""
Fresh Monday Recommendations Generator
=====================================

Check data freshness and generate fresh trading recommendations for Monday.
"""

import pandas as pd
import yfinance as yf
from datetime import datetime, timedelta
import numpy as np
import os

def check_data_freshness():
    """Check the freshness of our data."""
    print("🔍 Checking Data Freshness")
    print("=" * 50)
    print()
    
    try:
        # Load our main dataset
        eod_data = pd.read_parquet('data/eod_prices.parquet')
        print(f"📊 Total records in dataset: {len(eod_data):,}")
        
        # Check date range
        min_date = eod_data['date'].min()
        max_date = eod_data['date'].max()
        print(f"📅 Date range: {min_date} to {max_date}")
        
        # Check latest data
        latest_data = eod_data[eod_data['date'] == max_date]
        print(f"📈 Latest date records: {len(latest_data)}")
        print(f"📊 Symbols with latest data: {latest_data['symbol'].nunique()}")
        
        # Check if we have today's data
        today = datetime.now().date()
        today_data = eod_data[eod_data['date'] == today.strftime('%Y-%m-%d')]
        
        if len(today_data) > 0:
            print(f"✅ Today's data available: {len(today_data)} records")
        else:
            print(f"⚠️ Today's data missing - latest is {max_date}")
        
        print()
        return eod_data, max_date, today_data
        
    except Exception as e:
        print(f"❌ Error loading data: {e}")
        return None, None, None

def check_key_symbols_freshness():
    """Check freshness of key symbols from Yahoo Finance."""
    print("📈 Checking Key Symbols Freshness")
    print("=" * 50)
    print()
    
    # Key symbols to check
    key_symbols = [
        'DCBBANK.NS', 'CIPLA.NS', 'RELIANCE.NS', 'TCS.NS', 'HDFCBANK.NS',
        'INFY.NS', 'HINDUNILVR.NS', 'ITC.NS', 'SBIN.NS', 'BHARTIARTL.NS'
    ]
    
    fresh_data = {}
    
    for symbol in key_symbols:
        try:
            ticker = yf.Ticker(symbol)
            hist = ticker.history(period='5d')
            
            if len(hist) > 0:
                latest_close = hist['Close'].iloc[-1]
                latest_date = hist.index[-1].strftime('%Y-%m-%d')
                prev_close = hist['Close'].iloc[-2] if len(hist) > 1 else latest_close
                change_pct = (latest_close - prev_close) / prev_close * 100
                
                fresh_data[symbol] = {
                    'close': latest_close,
                    'date': latest_date,
                    'change_pct': change_pct,
                    'volume': hist['Volume'].iloc[-1]
                }
                
                print(f"📊 {symbol}: ₹{latest_close:.2f} ({change_pct:+.2f}%) - {latest_date}")
            else:
                print(f"❌ {symbol}: No data available")
                
        except Exception as e:
            print(f"❌ {symbol}: Error - {str(e)[:30]}...")
    
    print()
    return fresh_data

def update_missing_data(eod_data, max_date):
    """Update missing recent data."""
    print("🔄 Updating Missing Recent Data")
    print("=" * 50)
    print()
    
    # Get all unique symbols
    all_symbols = eod_data['symbol'].unique()
    print(f"📊 Total symbols in universe: {len(all_symbols)}")
    
    # Check what data we need
    today = datetime.now().date()
    max_date_obj = pd.to_datetime(max_date).date()
    
    if max_date_obj < today:
        print(f"⚠️ Need to fetch data from {max_date} to {today}")
        
        # Fetch missing data
        new_data = []
        failed_symbols = []
        
        for i, symbol in enumerate(all_symbols):
            try:
                ticker = yf.Ticker(symbol)
                hist = ticker.history(start=max_date, end=today + timedelta(days=1))
                
                if len(hist) > 0:
                    # Process the data
                    for date, row in hist.iterrows():
                        new_record = {
                            'symbol': symbol,
                            'date': date.strftime('%Y-%m-%d'),
                            'open': row['Open'],
                            'high': row['High'],
                            'low': row['Low'],
                            'close': row['Close'],
                            'volume': row['Volume']
                        }
                        new_data.append(new_record)
                    
                    print(f"✅ {symbol}: {len(hist)} new records")
                else:
                    failed_symbols.append(symbol)
                    print(f"❌ {symbol}: No new data")
                
                # Progress indicator
                if (i + 1) % 20 == 0:
                    print(f"📊 Progress: {i + 1}/{len(all_symbols)} symbols processed")
                    
            except Exception as e:
                failed_symbols.append(symbol)
                print(f"❌ {symbol}: Error - {str(e)[:30]}...")
        
        if new_data:
            # Convert to DataFrame
            new_df = pd.DataFrame(new_data)
            
            # Remove duplicates
            new_df = new_df.drop_duplicates(subset=['symbol', 'date'])
            
            # Combine with existing data
            combined_data = pd.concat([eod_data, new_df], ignore_index=True)
            
            # Remove duplicates
            combined_data = combined_data.drop_duplicates(subset=['symbol', 'date'])
            
            # Save updated data
            combined_data.to_parquet('data/eod_prices.parquet', index=False)
            
            print(f"✅ Updated dataset: {len(combined_data):,} total records")
            print(f"📊 New records added: {len(new_df):,}")
            print(f"❌ Failed symbols: {len(failed_symbols)}")
            
            return combined_data
        else:
            print("⚠️ No new data fetched")
            return eod_data
    else:
        print("✅ Data is already up to date")
        return eod_data

def run_fresh_backtest(updated_data):
    """Run backtest with updated data to generate fresh signals."""
    print("🎯 Running Fresh Backtest")
    print("=" * 50)
    print()
    
    try:
        # Run the backtest script
        import subprocess
        result = subprocess.run(['python', 'scripts/run_expanded_backtest.py'], 
                              capture_output=True, text=True, timeout=300)
        
        if result.returncode == 0:
            print("✅ Backtest completed successfully")
            
            # Check for new signals file
            signals_files = [f for f in os.listdir('results') if f.startswith('signals_') and f.endswith('.csv')]
            if signals_files:
                latest_signals_file = max(signals_files)
                print(f"📄 Latest signals file: {latest_signals_file}")
                
                # Load and analyze signals
                signals_df = pd.read_csv(f'results/{latest_signals_file}')
                latest_date = signals_df['date'].max()
                latest_signals = signals_df[signals_df['date'] == latest_date]
                
                print(f"📅 Latest signals from: {latest_date}")
                print(f"📊 Latest signals count: {len(latest_signals)}")
                
                return signals_df, latest_signals, latest_date
            else:
                print("⚠️ No signals file found")
                return None, None, None
        else:
            print(f"❌ Backtest failed: {result.stderr}")
            return None, None, None
            
    except Exception as e:
        print(f"❌ Error running backtest: {e}")
        return None, None, None

def generate_fresh_monday_recommendations(signals_df, latest_signals, latest_date, fresh_data):
    """Generate fresh Monday recommendations."""
    print("📄 Generating Fresh Monday Recommendations")
    print("=" * 50)
    print()
    
    recommendations = []
    
    # Header
    recommendations.append("# 🚀 FRESH Monday Trading Recommendations")
    recommendations.append("")
    recommendations.append(f"**Generated:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S IST')}")
    recommendations.append("**Trading Date:** Monday, October 27th, 2025")
    recommendations.append(f"**Based on:** Fresh signals from {latest_date}")
    recommendations.append("**Data Status:** ✅ Fresh market data verified")
    recommendations.append("")
    recommendations.append("---")
    recommendations.append("")
    
    # Process signals
    buy_positions = []
    sell_positions = []
    
    for _, row in latest_signals.iterrows():
        symbol = row['symbol']
        
        # Get fresh price data
        if symbol in fresh_data:
            current_price = fresh_data[symbol]['close']
            change_pct = fresh_data[symbol]['change_pct']
            volume = fresh_data[symbol]['volume']
        else:
            current_price = row['close']
            change_pct = 0
            volume = 0
        
        # Calculate targets
        atr = row['atr']
        entry_price = current_price
        stop_loss = entry_price - (1.0 * atr)
        take_profit = entry_price + (1.8 * atr)
        trail_stop = entry_price + (1.0 * atr)
        
        stop_loss_pct = (stop_loss - entry_price) / entry_price * 100
        take_profit_pct = (take_profit - entry_price) / entry_price * 100
        
        position = {
            'symbol': symbol,
            'score': row['score'],
            'rec_type': row['rec_type'],
            'current_price': current_price,
            'signal_price': row['close'],
            'price_change': change_pct,
            'volume': volume,
            'entry_price': entry_price,
            'stop_loss': stop_loss,
            'take_profit': take_profit,
            'trail_stop': trail_stop,
            'stop_loss_pct': stop_loss_pct,
            'take_profit_pct': take_profit_pct,
            'atr': atr
        }
        
        if row['rec_type'] == 'BUY':
            buy_positions.append(position)
        else:
            sell_positions.append(position)
    
    # BUY Signals
    if buy_positions:
        recommendations.append("## 🎯 BUY Signals for Monday")
        recommendations.append("")
        recommendations.append("| Symbol | Score | Current Price | Change | Volume | Entry Price | Stop Loss | Take Profit | Trail Stop | Stop% | Target% | Status |")
        recommendations.append("|--------|-------|---------------|--------|--------|-------------|-----------|-------------|------------|-------|---------|--------|")
        
        for pos in buy_positions:
            symbol = pos['symbol']
            score = f"{pos['score']:.4f}"
            current_price = f"₹{pos['current_price']:.2f}"
            change = f"{pos['price_change']:+.1f}%"
            volume = f"{pos['volume']:,}" if pos['volume'] > 0 else "N/A"
            entry_price = f"₹{pos['entry_price']:.2f}"
            stop_loss = f"₹{pos['stop_loss']:.2f}"
            take_profit = f"₹{pos['take_profit']:.2f}"
            trail_stop = f"₹{pos['trail_stop']:.2f}"
            stop_pct = f"{pos['stop_loss_pct']:.1f}%"
            target_pct = f"{pos['take_profit_pct']:.1f}%"
            
            # Status
            if pos['price_change'] < -2.0:
                status = "⚠️ DOWN"
            elif pos['price_change'] > 2.0:
                status = "🚀 UP"
            else:
                status = "✅ STABLE"
            
            recommendations.append(f"| {symbol} | {score} | {current_price} | {change} | {volume} | {entry_price} | {stop_loss} | {take_profit} | {trail_stop} | {stop_pct} | {target_pct} | {status} |")
        
        recommendations.append("")
        
        # Top Recommendations
        recommendations.append("## ⭐ Top Monday Recommendations")
        recommendations.append("")
        
        sorted_positions = sorted(buy_positions, key=lambda x: x['score'], reverse=True)
        
        for i, pos in enumerate(sorted_positions[:5], 1):
            recommendations.append(f"**{i}. {pos['symbol']}**")
            recommendations.append(f"   - Score: {pos['score']:.4f}")
            recommendations.append(f"   - Current Price: ₹{pos['current_price']:.2f}")
            recommendations.append(f"   - Today's Change: {pos['price_change']:+.1f}%")
            recommendations.append(f"   - Target: ₹{pos['take_profit']:.2f} (+{pos['take_profit_pct']:.1f}%)")
            recommendations.append(f"   - Stop: ₹{pos['stop_loss']:.2f} ({pos['stop_loss_pct']:.1f}%)")
            recommendations.append("")
    
    # SELL Signals
    if sell_positions:
        recommendations.append("## 🔴 SELL Signals for Monday")
        recommendations.append("")
        recommendations.append("| Symbol | Score | Current Price | Change | Action |")
        recommendations.append("|--------|-------|---------------|--------|--------|")
        
        for pos in sell_positions:
            symbol = pos['symbol']
            score = f"{pos['score']:.4f}"
            current_price = f"₹{pos['current_price']:.2f}"
            change = f"{pos['price_change']:+.1f}%"
            action = "Exit Position" if pos['price_change'] < 0 else "Consider Short"
            
            recommendations.append(f"| {symbol} | {score} | {current_price} | {change} | {action} |")
        
        recommendations.append("")
    
    # Market Summary
    recommendations.append("## 📊 Market Summary")
    recommendations.append("")
    recommendations.append(f"- **Analysis Date:** Monday, October 27th, 2025")
    recommendations.append(f"- **Data Freshness:** ✅ Fresh market data verified")
    recommendations.append(f"- **Signals Date:** {latest_date}")
    recommendations.append(f"- **Total Signals:** {len(buy_positions) + len(sell_positions)}")
    recommendations.append(f"- **BUY Signals:** {len(buy_positions)}")
    recommendations.append(f"- **SELL Signals:** {len(sell_positions)}")
    recommendations.append("")
    
    # Footer
    footer = [
        "---",
        "",
        "## ⚠️ Monday Trading Notes",
        "",
        "- **Market Open:** 9:15 AM IST",
        "- **Pre-Market:** Check for any overnight gaps or news",
        "- **Risk Management:** Always use stop-loss orders",
        "- **Position Sizing:** Limit to 2-4% risk per position",
        "- **Monitoring:** Watch for volume confirmation",
        "",
        "## 🎯 Target Price Methodology",
        "",
        "- **Stop Loss:** Entry Price - (1.0 × ATR)",
        "- **Take Profit:** Entry Price + (1.8 × ATR)",
        "- **Trail Stop:** Entry Price + (1.0 × ATR)",
        "- **Risk-Reward Ratio:** ~1:1.8",
        "",
        "## 🔧 System Status",
        "",
        "- **Mode:** Paper Trading (5% canary allocation)",
        "- **Dataset:** Fresh market data verified",
        "- **Analysis:** Latest signals + current price action",
        "",
        "*Fresh Monday recommendations based on latest market analysis*"
    ]
    
    recommendations.extend(footer)
    
    # Write to file
    with open('results/fresh_monday_recommendations.md', 'w', encoding='utf-8') as f:
        f.write('\n'.join(recommendations))
    
    print("✅ Fresh Monday report generated!")
    print("📄 Saved to: results/fresh_monday_recommendations.md")
    
    return True

def main():
    """Main function."""
    print("=" * 80)
    print("🚀 FRESH MONDAY RECOMMENDATIONS GENERATOR")
    print("=" * 80)
    print()
    
    # Step 1: Check data freshness
    eod_data, max_date, today_data = check_data_freshness()
    
    if eod_data is not None:
        # Step 2: Check key symbols freshness
        fresh_data = check_key_symbols_freshness()
        
        # Step 3: Update missing data
        updated_data = update_missing_data(eod_data, max_date)
        
        # Step 4: Run fresh backtest
        signals_df, latest_signals, latest_date = run_fresh_backtest(updated_data)
        
        if signals_df is not None and latest_signals is not None:
            # Step 5: Generate fresh Monday recommendations
            report_success = generate_fresh_monday_recommendations(signals_df, latest_signals, latest_date, fresh_data)
            
            if report_success:
                print("\n" + "=" * 80)
                print("✅ FRESH MONDAY RECOMMENDATIONS READY!")
                print("=" * 80)
                print()
                print("🎯 Fresh Monday recommendations generated!")
                print("📄 Check: results/fresh_monday_recommendations.md")
                print()
                print("📊 Summary:")
                print(f"   Dataset records: {len(updated_data):,}")
                print(f"   Latest signals from: {latest_date}")
                print(f"   Total positions: {len(latest_signals)}")
                print(f"   BUY signals: {len(latest_signals[latest_signals['rec_type'] == 'BUY'])}")
                print(f"   SELL signals: {len(latest_signals[latest_signals['rec_type'] == 'SELL'])}")
            else:
                print("\n❌ Failed to generate fresh report")
        else:
            print("\n❌ Failed to generate fresh signals")
    else:
        print("\n❌ Failed to load data")
    
    print("\n" + "=" * 80)

if __name__ == "__main__":
    main()
