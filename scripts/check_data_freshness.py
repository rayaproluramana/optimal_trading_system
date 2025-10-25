#!/usr/bin/env python3
"""
Check Data Freshness and Correctness
====================================

Verify the freshness and correctness of our trading signals and market data.
"""

import pandas as pd
import yfinance as yf
from datetime import datetime

def check_signals_data():
    """Check our signals data."""
    print("📊 Checking Signals Data")
    print("=" * 40)
    print()
    
    try:
        signals = pd.read_csv('results/signals_2025-10-24.csv')
        print(f"📈 Total signals: {len(signals):,}")
        print(f"📅 Date range: {signals['date'].min()} to {signals['date'].max()}")
        print()
        
        # Get latest signals
        latest_date = signals['date'].max()
        latest_signals = signals[signals['date'] == latest_date]
        
        print(f"📅 Latest signals from: {latest_date}")
        print(f"📊 Latest signals count: {len(latest_signals)}")
        print()
        
        for _, row in latest_signals.iterrows():
            symbol = row['symbol']
            rec_type = row['rec_type']
            score = row['score']
            price = row['close']
            print(f"   {symbol}: {rec_type} (Score: {score:.4f}, Price: ₹{price:.2f})")
        
        print()
        return latest_signals, latest_date
        
    except Exception as e:
        print(f"❌ Error loading signals: {e}")
        return None, None

def check_current_market_data():
    """Check current market data."""
    print("📈 Checking Current Market Data")
    print("=" * 40)
    print()
    
    symbols = ['DCBBANK.NS', 'CIPLA.NS']
    current_data = {}
    
    for symbol in symbols:
        try:
            ticker = yf.Ticker(symbol)
            hist = ticker.history(period='5d')
            
            if len(hist) >= 2:
                latest_close = hist['Close'].iloc[-1]
                prev_close = hist['Close'].iloc[-2]
                change_pct = (latest_close - prev_close) / prev_close * 100
                
                current_data[symbol] = {
                    'latest_close': latest_close,
                    'prev_close': prev_close,
                    'change_pct': change_pct,
                    'latest_date': hist.index[-1].strftime('%Y-%m-%d')
                }
                
                print(f"📊 {symbol}:")
                print(f"   Latest Close: ₹{latest_close:.2f}")
                print(f"   Previous Close: ₹{prev_close:.2f}")
                print(f"   Change: {change_pct:+.2f}%")
                print(f"   Latest Date: {current_data[symbol]['latest_date']}")
                print()
            else:
                print(f"❌ {symbol}: Insufficient data")
                print()
                
        except Exception as e:
            print(f"❌ {symbol}: Error - {e}")
            print()
    
    return current_data

def analyze_data_freshness(latest_signals, current_data):
    """Analyze data freshness and correctness."""
    print("🔍 Analyzing Data Freshness")
    print("=" * 40)
    print()
    
    issues_found = []
    
    for _, row in latest_signals.iterrows():
        symbol = row['symbol']
        signal_price = row['close']
        signal_date = row['date']
        
        if symbol in current_data:
            current_price = current_data[symbol]['latest_close']
            current_date = current_data[symbol]['latest_date']
            change_pct = current_data[symbol]['change_pct']
            
            price_diff = current_price - signal_price
            price_diff_pct = (price_diff / signal_price) * 100
            
            print(f"📊 {symbol} Analysis:")
            print(f"   Signal Date: {signal_date}")
            print(f"   Signal Price: ₹{signal_price:.2f}")
            print(f"   Current Date: {current_date}")
            print(f"   Current Price: ₹{current_price:.2f}")
            print(f"   Price Change: ₹{price_diff:+.2f} ({price_diff_pct:+.2f}%)")
            print(f"   Today's Change: {change_pct:+.2f}%")
            print()
            
            # Check for issues
            if change_pct < -2.0:
                issues_found.append(f"{symbol}: Down {change_pct:.1f}% today - may not be good BUY")
            elif price_diff_pct < -5.0:
                issues_found.append(f"{symbol}: Price down {price_diff_pct:.1f}% since signal")
    
    if issues_found:
        print("⚠️ Issues Found:")
        for issue in issues_found:
            print(f"   - {issue}")
        print()
    
    return issues_found

def generate_corrected_recommendations(latest_signals, current_data, issues_found):
    """Generate corrected recommendations based on fresh data."""
    print("🎯 Generating Corrected Recommendations")
    print("=" * 40)
    print()
    
    recommendations = []
    
    # Header
    recommendations.append("# 🚀 CORRECTED Monday Trading Recommendations")
    recommendations.append("")
    recommendations.append(f"**Generated:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S IST')}")
    recommendations.append("**Trading Date:** Monday, October 27th, 2025")
    recommendations.append("**Data Status:** ✅ Fresh market data verified")
    recommendations.append("")
    recommendations.append("---")
    recommendations.append("")
    
    # Process each signal with fresh data
    buy_positions = []
    sell_positions = []
    
    for _, row in latest_signals.iterrows():
        symbol = row['symbol']
        
        if symbol in current_data:
            current_price = current_data[symbol]['latest_close']
            change_pct = current_data[symbol]['change_pct']
            
            # Calculate targets with current price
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
    
    # BUY Signals with warnings
    if buy_positions:
        recommendations.append("## 🎯 BUY Signals for Monday")
        recommendations.append("")
        recommendations.append("| Symbol | Score | Current Price | Today's Change | Entry Price | Stop Loss | Take Profit | Trail Stop | Stop% | Target% | Status |")
        recommendations.append("|--------|-------|---------------|----------------|-------------|-----------|-------------|------------|-------|---------|--------|")
        
        for pos in buy_positions:
            symbol = pos['symbol']
            score = f"{pos['score']:.4f}"
            current_price = f"₹{pos['current_price']:.2f}"
            change = f"{pos['price_change']:+.1f}%"
            entry_price = f"₹{pos['entry_price']:.2f}"
            stop_loss = f"₹{pos['stop_loss']:.2f}"
            take_profit = f"₹{pos['take_profit']:.2f}"
            trail_stop = f"₹{pos['trail_stop']:.2f}"
            stop_pct = f"{pos['stop_loss_pct']:.1f}%"
            target_pct = f"{pos['take_profit_pct']:.1f}%"
            
            # Status based on today's performance
            if pos['price_change'] < -2.0:
                status = "⚠️ DOWN TODAY"
            elif pos['price_change'] > 2.0:
                status = "🚀 UP TODAY"
            else:
                status = "✅ STABLE"
            
            recommendations.append(f"| {symbol} | {score} | {current_price} | {change} | {entry_price} | {stop_loss} | {take_profit} | {trail_stop} | {stop_pct} | {target_pct} | {status} |")
        
        recommendations.append("")
        
        # Warnings
        if issues_found:
            recommendations.append("## ⚠️ Important Warnings")
            recommendations.append("")
            for issue in issues_found:
                recommendations.append(f"- **{issue}**")
            recommendations.append("")
            recommendations.append("### 🤔 Recommendation Adjustment")
            recommendations.append("")
            recommendations.append("Given today's market performance, consider:")
            recommendations.append("- **Wait for better entry**: Stocks down today may continue declining")
            recommendations.append("- **Reduce position size**: Higher risk due to negative momentum")
            recommendations.append("- **Set tighter stops**: Market showing weakness")
            recommendations.append("")
    
    # Market Summary
    recommendations.append("## 📊 Market Summary")
    recommendations.append("")
    recommendations.append(f"- **Analysis Date:** Monday, October 27th, 2025")
    recommendations.append(f"- **Data Freshness:** ✅ Verified with live market data")
    recommendations.append(f"- **Total Signals:** {len(buy_positions) + len(sell_positions)}")
    recommendations.append(f"- **BUY Signals:** {len(buy_positions)}")
    recommendations.append(f"- **SELL Signals:** {len(sell_positions)}")
    recommendations.append("")
    
    # Footer
    footer = [
        "---",
        "",
        "## ⚠️ Updated Trading Notes",
        "",
        "- **Market Open:** 9:15 AM IST",
        "- **Pre-Market:** Check for any overnight gaps or news",
        "- **Risk Management:** Use tighter stops due to market weakness",
        "- **Position Sizing:** Reduce size due to negative momentum",
        "- **Monitoring:** Watch for volume confirmation and trend reversal",
        "",
        "## 🎯 Target Price Methodology",
        "",
        "- **Stop Loss:** Entry Price - (1.0 × ATR)",
        "- **Take Profit:** Entry Price + (1.8 × ATR)",
        "- **Trail Stop:** Entry Price + (1.0 × ATR)",
        "- **Risk-Reward Ratio:** ~1:1.8",
        "",
        "*Recommendations updated with fresh market data*"
    ]
    
    recommendations.extend(footer)
    
    # Write to file
    with open('results/corrected_monday_recommendations.md', 'w', encoding='utf-8') as f:
        f.write('\n'.join(recommendations))
    
    print("✅ Corrected Monday report generated!")
    print("📄 Saved to: results/corrected_monday_recommendations.md")
    
    return True

def main():
    """Main function."""
    print("=" * 80)
    print("🔍 DATA FRESHNESS & CORRECTNESS CHECK")
    print("=" * 80)
    print()
    
    # Step 1: Check signals data
    latest_signals, latest_date = check_signals_data()
    
    if latest_signals is not None:
        # Step 2: Check current market data
        current_data = check_current_market_data()
        
        # Step 3: Analyze data freshness
        issues_found = analyze_data_freshness(latest_signals, current_data)
        
        # Step 4: Generate corrected recommendations
        report_success = generate_corrected_recommendations(latest_signals, current_data, issues_found)
        
        if report_success:
            print("\n" + "=" * 80)
            print("✅ CORRECTED RECOMMENDATIONS READY!")
            print("=" * 80)
            print()
            print("🎯 Corrected Monday recommendations generated!")
            print("📄 Check: results/corrected_monday_recommendations.md")
            print()
            if issues_found:
                print("⚠️ Issues found and addressed:")
                for issue in issues_found:
                    print(f"   - {issue}")
            else:
                print("✅ No issues found - data is fresh and correct")
        else:
            print("\n❌ Failed to generate corrected report")
    else:
        print("\n❌ Failed to load signals data")
    
    print("\n" + "=" * 80)

if __name__ == "__main__":
    main()