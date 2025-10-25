#!/usr/bin/env python3
"""
Analyze Generated Signals and Create Recommendations
===================================================

Analyze the signals that were generated and create recommendations
based on the latest available data.
"""

import pandas as pd
from datetime import datetime, timedelta

def analyze_signals():
    """Analyze the generated signals."""
    print("📊 Analyzing Generated Signals")
    print("=" * 50)
    print()
    
    try:
        signals_df = pd.read_csv('results/signals_2025-10-24.csv')
        
        print(f"📈 Signals Summary:")
        print(f"   Total signals: {len(signals_df):,}")
        print(f"   Date range: {signals_df['date'].min()} to {signals_df['date'].max()}")
        print(f"   Unique symbols: {signals_df['symbol'].nunique()}")
        print()
        
        # Analyze by date
        print("📅 Signals by date (last 10 dates):")
        date_counts = signals_df['date'].value_counts().sort_index()
        for date, count in date_counts.tail(10).items():
            print(f"   {date}: {count} signals")
        print()
        
        # Analyze signal types
        print("🎯 Signal types:")
        signal_types = signals_df['rec_type'].value_counts()
        for signal_type, count in signal_types.items():
            print(f"   {signal_type}: {count} signals")
        print()
        
        # Get latest signals
        latest_date = signals_df['date'].max()
        latest_signals = signals_df[signals_df['date'] == latest_date]
        
        print(f"📊 Latest signals ({latest_date}):")
        print(f"   Total: {len(latest_signals)} signals")
        
        if len(latest_signals) > 0:
            latest_buy = latest_signals[latest_signals['rec_type'] == 'BUY']
            latest_sell = latest_signals[latest_signals['rec_type'] == 'SELL']
            
            print(f"   BUY: {len(latest_buy)} signals")
            print(f"   SELL: {len(latest_sell)} signals")
            
            # Show top BUY signals
            if len(latest_buy) > 0:
                print("\n🎯 Top BUY Signals:")
                top_buy = latest_buy.nlargest(10, 'score')
                for _, row in top_buy.iterrows():
                    print(f"   {row['symbol']}: Score {row['score']:.4f}, Price ₹{row['close']:.2f}")
            
            # Show top SELL signals
            if len(latest_sell) > 0:
                print("\n🔴 Top SELL Signals:")
                top_sell = latest_sell.nsmallest(5, 'score')
                for _, row in top_sell.iterrows():
                    print(f"   {row['symbol']}: Score {row['score']:.4f}, Price ₹{row['close']:.2f}")
        
        return signals_df, latest_signals
        
    except Exception as e:
        print(f"❌ Error analyzing signals: {e}")
        return None, None

def create_latest_recommendations(signals_df, latest_signals):
    """Create recommendations based on latest signals."""
    print("\n📄 Creating Latest Recommendations")
    print("=" * 50)
    print()
    
    try:
        latest_date = latest_signals['date'].iloc[0]
        
        recommendations = []
        
        # Header
        recommendations.append("# 🚀 Latest Trading Recommendations")
        recommendations.append("")
        recommendations.append(f"**Generated:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S IST')}")
        recommendations.append(f"**Signal Date:** {latest_date}")
        recommendations.append(f"**Data Source:** Complete Historical Dataset")
        recommendations.append(f"**Total Signals:** {len(latest_signals)}")
        recommendations.append("")
        recommendations.append("---")
        recommendations.append("")
        
        # BUY Signals
        buy_signals = latest_signals[latest_signals['rec_type'] == 'BUY'].copy()
        buy_signals = buy_signals.sort_values('score', ascending=False)
        
        if len(buy_signals) > 0:
            recommendations.append("## 🎯 BUY Signals with Target Prices")
            recommendations.append("")
            recommendations.append("| Symbol | Score | Entry Price | Stop Loss | Take Profit | Trail Stop | ATR | Stop% | Target% |")
            recommendations.append("|--------|-------|-------------|-----------|-------------|------------|-----|-------|---------|")
            
            for _, row in buy_signals.iterrows():
                entry_price = row['close']
                atr = row['atr']
                
                stop_loss = entry_price - (1.0 * atr)
                take_profit = entry_price + (1.8 * atr)
                trail_stop = entry_price + (1.0 * atr)
                
                symbol = row['symbol']
                score = f"{row['score']:.4f}"
                entry_price_str = f"₹{entry_price:.2f}"
                stop_loss_str = f"₹{stop_loss:.2f}"
                take_profit_str = f"₹{take_profit:.2f}"
                trail_stop_str = f"₹{trail_stop:.2f}"
                atr_str = f"{atr:.2f}"
                stop_pct = f"{((stop_loss-entry_price)/entry_price*100):.1f}%"
                target_pct = f"{((take_profit-entry_price)/entry_price*100):.1f}%"
                
                recommendations.append(f"| {symbol} | {score} | {entry_price_str} | {stop_loss_str} | {take_profit_str} | {trail_stop_str} | {atr_str} | {stop_pct} | {target_pct} |")
            
            recommendations.append("")
            recommendations.append("### 📈 BUY Position Summary")
            recommendations.append(f"- **Total BUY Positions:** {len(buy_signals)}")
            recommendations.append(f"- **Average Score:** {buy_signals['score'].mean():.4f}")
            recommendations.append(f"- **Highest Score:** {buy_signals['score'].max():.4f}")
            recommendations.append("")
        
        # SELL Signals
        sell_signals = latest_signals[latest_signals['rec_type'] == 'SELL'].copy()
        sell_signals = sell_signals.sort_values('score', ascending=True)
        
        if len(sell_signals) > 0:
            recommendations.append("## 🔴 SELL Signals")
            recommendations.append("")
            recommendations.append("| Symbol | Score | Rec Type | Breakout Score | Volume Multiple | Regime Strength | ATR | Close Price |")
            recommendations.append("|--------|-------|----------|----------------|-----------------|-----------------|-----|-------------|")
            
            for _, row in sell_signals.iterrows():
                symbol = row['symbol']
                score = f"{row['score']:.4f}"
                rec_type = row['rec_type']
                breakout_score = f"{row.get('breakout_up_score', 0):.4f}"
                volume_multiple = f"{row.get('volume_multiple', 0):.4f}"
                regime_strength = f"{row.get('regime_strength', 0):.4f}"
                atr = f"{row.get('atr', 0):.4f}"
                close_price = f"₹{row.get('close', 0):.2f}"
                
                recommendations.append(f"| {symbol} | {score} | {rec_type} | {breakout_score} | {volume_multiple} | {regime_strength} | {atr} | {close_price} |")
            
            recommendations.append("")
            recommendations.append("### 📉 SELL Position Summary")
            recommendations.append(f"- **Total SELL Positions:** {len(sell_signals)}")
            recommendations.append(f"- **Average Score:** {sell_signals['score'].mean():.4f}")
            recommendations.append("")
        
        # Market Summary
        recommendations.append("## 📊 Market Summary")
        recommendations.append("")
        recommendations.append(f"- **Analysis Date:** {latest_date}")
        recommendations.append(f"- **Total Signals:** {len(latest_signals)}")
        recommendations.append(f"- **BUY Signals:** {len(buy_signals)} ({len(buy_signals)/len(latest_signals)*100:.1f}%)")
        recommendations.append(f"- **SELL Signals:** {len(sell_signals)} ({len(sell_signals)/len(latest_signals)*100:.1f}%)")
        recommendations.append("")
        
        # Footer
        footer = [
            "---",
            "",
            "## ⚠️ Important Notes",
            "",
            "- **Data Source:** Complete historical dataset (75,913 records)",
            "- **Analysis:** Based on latest available signals",
            "- **Risk Management:** ATR-based targets (1.0× stop, 1.8× target)",
            "- **Signal Logic:** Technical analysis with regime filtering",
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
            "- **Dataset:** Complete historical data (2023-2025)",
            "- **Universe:** 141 symbols",
            "- **Guards:** Ultra-conservative active",
            "",
            f"*Based on latest signals from {latest_date}*"
        ]
        
        recommendations.extend(footer)
        
        # Write to file
        output_file = f'results/latest_recommendations_{latest_date.replace("-", "")}.md'
        with open(output_file, 'w', encoding='utf-8') as f:
            f.write('\n'.join(recommendations))
        
        print(f"✅ Latest recommendations generated!")
        print(f"📄 Saved to: {output_file}")
        
        return True
        
    except Exception as e:
        print(f"❌ Error creating recommendations: {e}")
        return False

def main():
    """Main function."""
    print("=" * 80)
    print("📊 SIGNALS ANALYSIS & LATEST RECOMMENDATIONS")
    print("=" * 80)
    print()
    
    # Step 1: Analyze signals
    signals_df, latest_signals = analyze_signals()
    
    if signals_df is not None and latest_signals is not None:
        # Step 2: Create recommendations
        rec_success = create_latest_recommendations(signals_df, latest_signals)
        
        if rec_success:
            print("\n" + "=" * 80)
            print("✅ SUCCESS!")
            print("=" * 80)
            print()
            print("🎯 Latest recommendations generated!")
            print("📄 Check the results folder for the latest recommendations file")
        else:
            print("\n❌ Failed to create recommendations")
    else:
        print("\n❌ Failed to analyze signals")
    
    print("\n" + "=" * 80)

if __name__ == "__main__":
    main()

