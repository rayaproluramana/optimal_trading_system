#!/usr/bin/env python3
"""
Generate Monday Trading Recommendations (Simplified)
==================================================

Generate specific trading recommendations for Monday, October 27th, 2025
based on our latest signals and current market data.
"""

import pandas as pd
import yfinance as yf
from datetime import datetime, timedelta

def get_latest_signals():
    """Get the latest signals from our dataset."""
    print("📊 Loading Latest Signals")
    print("=" * 40)
    print()
    
    try:
        signals_df = pd.read_csv('results/signals_2025-10-24.csv')
        latest_date = signals_df['date'].max()
        latest_signals = signals_df[signals_df['date'] == latest_date]
        
        print(f"📅 Latest signals from: {latest_date}")
        print(f"📊 Signals count: {len(latest_signals)}")
        
        # Show the signals
        for _, row in latest_signals.iterrows():
            print(f"   {row['symbol']}: {row['rec_type']} (Score: {row['score']:.4f}, Price: ₹{row['close']:.2f})")
        
        print()
        return latest_signals, latest_date
        
    except Exception as e:
        print(f"❌ Error loading signals: {e}")
        return None, None

def get_current_prices(symbols):
    """Get current prices for the symbols."""
    print("📈 Getting Current Prices")
    print("=" * 40)
    print()
    
    current_prices = {}
    
    for symbol in symbols:
        try:
            ticker = yf.Ticker(symbol)
            hist = ticker.history(period='5d')  # Get last 5 days
            
            if len(hist) > 0:
                current_price = hist['Close'].iloc[-1]
                current_prices[symbol] = current_price
                print(f"   {symbol}: ₹{current_price:.2f}")
            else:
                print(f"   {symbol}: No data available")
                
        except Exception as e:
            print(f"   {symbol}: Error - {str(e)[:30]}...")
    
    print()
    return current_prices

def calculate_targets(signal_row, current_price):
    """Calculate target prices for a position."""
    entry_price = current_price
    atr = signal_row['atr']
    
    stop_loss = entry_price - (1.0 * atr)
    take_profit = entry_price + (1.8 * atr)
    trail_stop = entry_price + (1.0 * atr)
    
    stop_loss_pct = (stop_loss - entry_price) / entry_price * 100
    take_profit_pct = (take_profit - entry_price) / entry_price * 100
    
    return {
        'entry_price': entry_price,
        'stop_loss': stop_loss,
        'take_profit': take_profit,
        'trail_stop': trail_stop,
        'stop_loss_pct': stop_loss_pct,
        'take_profit_pct': take_profit_pct
    }

def generate_monday_report(latest_signals, current_prices, latest_date):
    """Generate Monday trading report."""
    print("📄 Generating Monday Report")
    print("=" * 40)
    print()
    
    recommendations = []
    
    # Header
    recommendations.append("# 🚀 Monday Trading Recommendations")
    recommendations.append("")
    recommendations.append(f"**Generated:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S IST')}")
    recommendations.append("**Trading Date:** Monday, October 27th, 2025")
    recommendations.append(f"**Based on:** Latest signals from {latest_date}")
    recommendations.append("**Data Source:** Complete Historical Dataset + Current Prices")
    recommendations.append("")
    recommendations.append("---")
    recommendations.append("")
    
    # Process each signal
    buy_positions = []
    sell_positions = []
    
    for _, row in latest_signals.iterrows():
        symbol = row['symbol']
        current_price = current_prices.get(symbol, row['close'])
        
        if row['rec_type'] == 'BUY':
            targets = calculate_targets(row, current_price)
            
            position = {
                'symbol': symbol,
                'score': row['score'],
                'current_price': current_price,
                'original_price': row['close'],
                'price_change': (current_price - row['close']) / row['close'] * 100,
                **targets
            }
            buy_positions.append(position)
            
        elif row['rec_type'] == 'SELL':
            position = {
                'symbol': symbol,
                'score': row['score'],
                'current_price': current_price,
                'original_price': row['close'],
                'price_change': (current_price - row['close']) / row['close'] * 100
            }
            sell_positions.append(position)
    
    # BUY Signals
    if buy_positions:
        recommendations.append("## 🎯 BUY Signals for Monday")
        recommendations.append("")
        recommendations.append("| Symbol | Score | Current Price | Original Price | Change | Entry Price | Stop Loss | Take Profit | Trail Stop | Stop% | Target% |")
        recommendations.append("|--------|-------|---------------|----------------|--------|-------------|-----------|-------------|------------|-------|---------|")
        
        for pos in buy_positions:
            symbol = pos['symbol']
            score = f"{pos['score']:.4f}"
            current_price = f"₹{pos['current_price']:.2f}"
            original_price = f"₹{pos['original_price']:.2f}"
            change = f"{pos['price_change']:+.1f}%"
            entry_price = f"₹{pos['entry_price']:.2f}"
            stop_loss = f"₹{pos['stop_loss']:.2f}"
            take_profit = f"₹{pos['take_profit']:.2f}"
            trail_stop = f"₹{pos['trail_stop']:.2f}"
            stop_pct = f"{pos['stop_loss_pct']:.1f}%"
            target_pct = f"{pos['take_profit_pct']:.1f}%"
            
            recommendations.append(f"| {symbol} | {score} | {current_price} | {original_price} | {change} | {entry_price} | {stop_loss} | {take_profit} | {trail_stop} | {stop_pct} | {target_pct} |")
        
        recommendations.append("")
        recommendations.append("### 📈 BUY Position Summary")
        recommendations.append(f"- **Total BUY Positions:** {len(buy_positions)}")
        recommendations.append(f"- **Average Score:** {sum(p['score'] for p in buy_positions) / len(buy_positions):.4f}")
        recommendations.append(f"- **Average Risk:** {sum(p['stop_loss_pct'] for p in buy_positions) / len(buy_positions):.1f}%")
        recommendations.append(f"- **Average Reward:** {sum(p['take_profit_pct'] for p in buy_positions) / len(buy_positions):.1f}%")
        recommendations.append("")
    
    # SELL Signals
    if sell_positions:
        recommendations.append("## 🔴 SELL Signals for Monday")
        recommendations.append("")
        recommendations.append("| Symbol | Score | Current Price | Original Price | Change | Action |")
        recommendations.append("|--------|-------|---------------|----------------|--------|--------|")
        
        for pos in sell_positions:
            symbol = pos['symbol']
            score = f"{pos['score']:.4f}"
            current_price = f"₹{pos['current_price']:.2f}"
            original_price = f"₹{pos['original_price']:.2f}"
            change = f"{pos['price_change']:+.1f}%"
            action = "Exit Position" if pos['price_change'] < 0 else "Consider Short"
            
            recommendations.append(f"| {symbol} | {score} | {current_price} | {original_price} | {change} | {action} |")
        
        recommendations.append("")
        recommendations.append("### 📉 SELL Position Summary")
        recommendations.append(f"- **Total SELL Signals:** {len(sell_positions)}")
        recommendations.append("")
    
    # Top Recommendations
    if buy_positions:
        recommendations.append("## ⭐ Top Monday Recommendations")
        recommendations.append("")
        
        # Sort by score
        sorted_positions = sorted(buy_positions, key=lambda x: x['score'], reverse=True)
        
        for i, pos in enumerate(sorted_positions[:3], 1):
            recommendations.append(f"**{i}. {pos['symbol']}**")
            recommendations.append(f"   - Current Price: ₹{pos['current_price']:.2f}")
            recommendations.append(f"   - Entry Price: ₹{pos['entry_price']:.2f}")
            recommendations.append(f"   - Target: ₹{pos['take_profit']:.2f} (+{pos['take_profit_pct']:.1f}%)")
            recommendations.append(f"   - Stop: ₹{pos['stop_loss']:.2f} ({pos['stop_loss_pct']:.1f}%)")
            recommendations.append(f"   - Score: {pos['score']:.4f}")
            recommendations.append(f"   - Price Change: {pos['price_change']:+.1f}%")
            recommendations.append("")
    
    # Market Summary
    recommendations.append("## 📊 Monday Market Summary")
    recommendations.append("")
    recommendations.append(f"- **Analysis Date:** Monday, October 27th, 2025")
    recommendations.append(f"- **Based on Signals from:** {latest_date}")
    recommendations.append(f"- **Total Signals:** {len(latest_signals)}")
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
        "- **Monitoring:** Watch for volume confirmation at open",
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
        "- **Dataset:** Complete historical data (76,040 records)",
        "- **Universe:** 141 symbols",
        "- **Analysis:** Latest signals + current price action",
        "",
        "*Monday recommendations based on latest market analysis*"
    ]
    
    recommendations.extend(footer)
    
    # Write to file
    with open('results/monday_trading_recommendations.md', 'w', encoding='utf-8') as f:
        f.write('\n'.join(recommendations))
    
    print("✅ Monday trading report generated!")
    print("📄 Saved to: results/monday_trading_recommendations.md")
    
    return True

def main():
    """Main function."""
    print("=" * 80)
    print("🚀 MONDAY TRADING RECOMMENDATIONS")
    print("=" * 80)
    print()
    
    # Step 1: Get latest signals
    latest_signals, latest_date = get_latest_signals()
    
    if latest_signals is not None:
        # Step 2: Get current prices
        symbols = latest_signals['symbol'].tolist()
        current_prices = get_current_prices(symbols)
        
        # Step 3: Generate Monday report
        report_success = generate_monday_report(latest_signals, current_prices, latest_date)
        
        if report_success:
            print("\n" + "=" * 80)
            print("✅ MONDAY RECOMMENDATIONS READY!")
            print("=" * 80)
            print()
            print("🎯 Monday trading recommendations generated!")
            print("📄 Check: results/monday_trading_recommendations.md")
            print()
            print("📊 Summary:")
            print(f"   Based on signals from: {latest_date}")
            print(f"   Total positions: {len(latest_signals)}")
            print(f"   BUY signals: {len(latest_signals[latest_signals['rec_type'] == 'BUY'])}")
            print(f"   SELL signals: {len(latest_signals[latest_signals['rec_type'] == 'SELL'])}")
        else:
            print("\n❌ Failed to generate Monday report")
    else:
        print("\n❌ Failed to load signals data")
    
    print("\n" + "=" * 80)

if __name__ == "__main__":
    main()

