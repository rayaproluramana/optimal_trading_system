#!/usr/bin/env python3
"""
Generate Monday Trading Recommendations
======================================

Generate specific trading recommendations for Monday, October 27th, 2025
based on our complete historical dataset and latest market analysis.
"""

import pandas as pd
import yfinance as yf
from datetime import datetime, timedelta
import numpy as np

def get_monday_recommendations():
    """Generate recommendations for Monday trading."""
    print("📊 Generating Monday Trading Recommendations")
    print("=" * 60)
    print()
    
    # Load our complete signals dataset
    try:
        signals_df = pd.read_csv('results/signals_2025-10-24.csv')
        print(f"📈 Loaded {len(signals_df):,} historical signals")
        
        # Get the latest signals (most recent trading day)
        latest_date = signals_df['date'].max()
        latest_signals = signals_df[signals_df['date'] == latest_date]
        
        print(f"📅 Latest signals from: {latest_date}")
        print(f"📊 Latest signals count: {len(latest_signals)}")
        print()
        
        return signals_df, latest_signals, latest_date
        
    except Exception as e:
        print(f"❌ Error loading signals: {e}")
        return None, None, None

def analyze_monday_market_context():
    """Analyze market context for Monday trading."""
    print("🔍 Analyzing Monday Market Context")
    print("=" * 60)
    print()
    
    # Key symbols to check for Monday
    key_symbols = [
        'DCBBANK.NS', 'CIPLA.NS', 'RELIANCE.NS', 'TCS.NS', 'HDFCBANK.NS',
        'INFY.NS', 'HINDUNILVR.NS', 'ITC.NS', 'SBIN.NS', 'BHARTIARTL.NS'
    ]
    
    print("📈 Key Symbols Analysis:")
    
    current_prices = {}
    price_changes = {}
    
    for symbol in key_symbols:
        try:
            ticker = yf.Ticker(symbol)
            hist = ticker.history(start='2025-10-24', end='2025-10-27')
            
            if len(hist) >= 2:  # Need at least 2 days
                oct24_price = hist.iloc[0]['Close']
                oct25_price = hist.iloc[1]['Close'] if len(hist) > 1 else oct24_price
                
                current_prices[symbol] = oct25_price
                price_changes[symbol] = (oct25_price - oct24_price) / oct24_price * 100
                
                change_str = f"{price_changes[symbol]:+.2f}%"
                print(f"   {symbol}: ₹{oct25_price:.2f} ({change_str})")
            else:
                print(f"   {symbol}: No recent data")
                
        except Exception as e:
            print(f"   {symbol}: Error - {str(e)[:30]}...")
    
    print()
    return current_prices, price_changes

def generate_monday_signals(latest_signals, current_prices, price_changes):
    """Generate Monday-specific signals based on latest data."""
    print("🎯 Generating Monday-Specific Signals")
    print("=" * 60)
    print()
    
    monday_signals = []
    
    # Process each symbol from latest signals
    for _, row in latest_signals.iterrows():
        symbol = row['symbol']
        
        # Get current price and change
        current_price = current_prices.get(symbol, row['close'])
        price_change = price_changes.get(symbol, 0)
        
        # Adjust signal based on recent price action
        base_score = row['score']
        
        # Momentum adjustment
        if price_change > 1.0:  # Strong positive momentum
            adjusted_score = min(0.9, base_score + 0.1)
            signal_type = 'BUY'
        elif price_change < -1.0:  # Strong negative momentum
            adjusted_score = max(-0.9, base_score - 0.1)
            signal_type = 'SELL'
        else:
            adjusted_score = base_score
            signal_type = row['rec_type']
        
        # Create Monday signal
        monday_signal = {
            'symbol': symbol,
            'signal_type': signal_type,
            'score': adjusted_score,
            'current_price': current_price,
            'price_change_pct': price_change,
            'original_score': base_score,
            'atr': row['atr'],
            'breakout_score': row.get('breakout_up_score', 0),
            'volume_multiple': row.get('volume_multiple', 1.0),
            'regime_strength': row.get('regime_strength', 0.5)
        }
        
        monday_signals.append(monday_signal)
    
    # Convert to DataFrame
    monday_df = pd.DataFrame(monday_signals)
    
    print(f"📊 Generated {len(monday_df)} Monday signals")
    
    # Show summary
    buy_signals = monday_df[monday_df['signal_type'] == 'BUY']
    sell_signals = monday_df[monday_df['signal_type'] == 'SELL']
    
    print(f"   BUY signals: {len(buy_signals)}")
    print(f"   SELL signals: {len(sell_signals)}")
    print()
    
    return monday_df

def calculate_monday_targets(monday_df):
    """Calculate target prices for Monday positions."""
    print("🎯 Calculating Monday Target Prices")
    print("=" * 60)
    print()
    
    targets = []
    
    for _, row in monday_df.iterrows():
        entry_price = row['current_price']
        atr = row['atr']
        
        # Calculate targets
        stop_loss = entry_price - (1.0 * atr)
        take_profit = entry_price + (1.8 * atr)
        trail_stop = entry_price + (1.0 * atr)
        
        target = {
            'symbol': row['symbol'],
            'signal_type': row['signal_type'],
            'score': row['score'],
            'entry_price': entry_price,
            'stop_loss': stop_loss,
            'take_profit': take_profit,
            'trail_stop': trail_stop,
            'atr': atr,
            'stop_loss_pct': (stop_loss - entry_price) / entry_price * 100,
            'take_profit_pct': (take_profit - entry_price) / entry_price * 100,
            'price_change_pct': row['price_change_pct'],
            'risk_reward_ratio': abs(take_profit_pct / stop_loss_pct) if stop_loss_pct != 0 else 0
        }
        
        targets.append(target)
    
    targets_df = pd.DataFrame(targets)
    
    print(f"📊 Calculated targets for {len(targets_df)} positions")
    print()
    
    return targets_df

def generate_monday_report(targets_df, latest_date):
    """Generate comprehensive Monday trading report."""
    print("📄 Generating Monday Trading Report")
    print("=" * 60)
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
    
    # BUY Signals
    buy_targets = targets_df[targets_df['signal_type'] == 'BUY'].copy()
    buy_targets = buy_targets.sort_values('score', ascending=False)
    
    if len(buy_targets) > 0:
        recommendations.append("## 🎯 BUY Signals for Monday")
        recommendations.append("")
        recommendations.append("| Symbol | Score | Entry Price | Stop Loss | Take Profit | Trail Stop | ATR | Stop% | Target% | Change |")
        recommendations.append("|--------|-------|-------------|-----------|-------------|------------|-----|-------|---------|-------|")
        
        for _, row in buy_targets.iterrows():
            symbol = row['symbol']
            score = f"{row['score']:.4f}"
            entry_price = f"₹{row['entry_price']:.2f}"
            stop_loss = f"₹{row['stop_loss']:.2f}"
            take_profit = f"₹{row['take_profit']:.2f}"
            trail_stop = f"₹{row['trail_stop']:.2f}"
            atr = f"{row['atr']:.2f}"
            stop_pct = f"{row['stop_loss_pct']:.1f}%"
            target_pct = f"{row['take_profit_pct']:.1f}%"
            change = f"{row['price_change_pct']:+.1f}%"
            
            recommendations.append(f"| {symbol} | {score} | {entry_price} | {stop_loss} | {take_profit} | {trail_stop} | {atr} | {stop_pct} | {target_pct} | {change} |")
        
        recommendations.append("")
        recommendations.append("### 📈 BUY Position Summary")
        recommendations.append(f"- **Total BUY Positions:** {len(buy_targets)}")
        recommendations.append(f"- **Average Score:** {buy_targets['score'].mean():.4f}")
        recommendations.append(f"- **Average Risk:** {buy_targets['stop_loss_pct'].mean():.1f}%")
        recommendations.append(f"- **Average Reward:** {buy_targets['take_profit_pct'].mean():.1f}%")
        recommendations.append("")
    
    # SELL Signals
    sell_targets = targets_df[targets_df['signal_type'] == 'SELL'].copy()
    sell_targets = sell_targets.sort_values('score', ascending=True)
    
    if len(sell_targets) > 0:
        recommendations.append("## 🔴 SELL Signals for Monday")
        recommendations.append("")
        recommendations.append("| Symbol | Score | Current Price | Price Change | ATR | Action |")
        recommendations.append("|--------|-------|---------------|--------------|-----|--------|")
        
        for _, row in sell_targets.iterrows():
            symbol = row['symbol']
            score = f"{row['score']:.4f}"
            current_price = f"₹{row['entry_price']:.2f}"
            change = f"{row['price_change_pct']:+.1f}%"
            atr = f"{row['atr']:.2f}"
            action = "Exit Position" if row['price_change_pct'] < 0 else "Consider Short"
            
            recommendations.append(f"| {symbol} | {score} | {current_price} | {change} | {atr} | {action} |")
        
        recommendations.append("")
        recommendations.append("### 📉 SELL Position Summary")
        recommendations.append(f"- **Total SELL Signals:** {len(sell_targets)}")
        recommendations.append(f"- **Average Score:** {sell_targets['score'].mean():.4f}")
        recommendations.append("")
    
    # Market Summary
    recommendations.append("## 📊 Monday Market Summary")
    recommendations.append("")
    recommendations.append(f"- **Analysis Date:** Monday, October 27th, 2025")
    recommendations.append(f"- **Total Signals:** {len(targets_df)}")
    recommendations.append(f"- **BUY Signals:** {len(buy_targets)} ({len(buy_targets)/len(targets_df)*100:.1f}%)")
    recommendations.append(f"- **SELL Signals:** {len(sell_targets)} ({len(sell_targets)/len(targets_df)*100:.1f}%)")
    recommendations.append("")
    
    # Top Recommendations
    if len(buy_targets) > 0:
        recommendations.append("## ⭐ Top Monday Recommendations")
        recommendations.append("")
        top_3 = buy_targets.head(3)
        for i, (_, row) in enumerate(top_3.iterrows(), 1):
            recommendations.append(f"**{i}. {row['symbol']}**")
            recommendations.append(f"   - Entry: ₹{row['entry_price']:.2f}")
            recommendations.append(f"   - Target: ₹{row['take_profit']:.2f} (+{row['take_profit_pct']:.1f}%)")
            recommendations.append(f"   - Stop: ₹{row['stop_loss']:.2f} ({row['stop_loss_pct']:.1f}%)")
            recommendations.append(f"   - Score: {row['score']:.4f}")
            recommendations.append("")
    
    # Footer
    footer = [
        "---",
        "",
        "## ⚠️ Monday Trading Notes",
        "",
        "- **Market Open:** 9:15 AM IST",
        "- **Pre-Market:** Check for any overnight news or gaps",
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
    print("🚀 MONDAY TRADING RECOMMENDATIONS GENERATOR")
    print("=" * 80)
    print()
    
    # Step 1: Get latest recommendations
    signals_df, latest_signals, latest_date = get_monday_recommendations()
    
    if signals_df is not None and latest_signals is not None:
        # Step 2: Analyze Monday market context
        current_prices, price_changes = analyze_monday_market_context()
        
        # Step 3: Generate Monday-specific signals
        monday_df = generate_monday_signals(latest_signals, current_prices, price_changes)
        
        # Step 4: Calculate Monday targets
        targets_df = calculate_monday_targets(monday_df)
        
        # Step 5: Generate Monday report
        report_success = generate_monday_report(targets_df, latest_date)
        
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
            print(f"   Total positions analyzed: {len(targets_df)}")
            print(f"   BUY signals: {len(targets_df[targets_df['signal_type'] == 'BUY'])}")
            print(f"   SELL signals: {len(targets_df[targets_df['signal_type'] == 'SELL'])}")
        else:
            print("\n❌ Failed to generate Monday report")
    else:
        print("\n❌ Failed to load signals data")
    
    print("\n" + "=" * 80)

if __name__ == "__main__":
    main()

