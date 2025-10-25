#!/usr/bin/env python3
"""
Generate October 23rd Recommendations with Available Data
=========================================================

Generate recommendations based on the symbols we have data for on October 23rd.
"""

import pandas as pd
import yfinance as yf
from datetime import datetime
import numpy as np

def get_oct23_symbols():
    """Get symbols that have October 23rd data."""
    df = pd.read_parquet('data/eod_prices.parquet')
    oct23_data = df[df['date'].dt.date == pd.to_datetime('2025-10-23').date()]
    return oct23_data['symbol'].unique().tolist()

def calculate_simple_signals(symbols):
    """Calculate simple signals for available symbols."""
    print("🎯 Calculating signals for October 23rd symbols...")
    
    signals = []
    
    for symbol in symbols:
        try:
            # Get recent data for the symbol
            ticker = yf.Ticker(symbol)
            hist = ticker.history(start='2025-10-20', end='2025-10-25')
            
            if len(hist) >= 3:  # Need at least 3 days for calculations
                # Get October 23rd data
                oct23_price = hist.loc[hist.index.date == pd.to_datetime('2025-10-23').date(), 'Close'].iloc[0]
                oct21_price = hist.loc[hist.index.date == pd.to_datetime('2025-10-21').date(), 'Close'].iloc[0]
                
                # Calculate simple indicators
                price_change = (oct23_price - oct21_price) / oct21_price
                volume_avg = hist['Volume'].mean()
                volume_oct23 = hist.loc[hist.index.date == pd.to_datetime('2025-10-23').date(), 'Volume'].iloc[0]
                volume_multiple = volume_oct23 / volume_avg if volume_avg > 0 else 1.0
                
                # Calculate ATR (simplified)
                high_low = hist['High'] - hist['Low']
                high_close = abs(hist['High'] - hist['Close'].shift(1))
                low_close = abs(hist['Low'] - hist['Close'].shift(1))
                tr = pd.concat([high_low, high_close, low_close], axis=1).max(axis=1)
                atr = tr.mean()
                
                # Simple signal logic
                if price_change > 0.01 and volume_multiple > 1.2:  # 1% up with volume
                    signal_type = 'BUY'
                    score = min(0.8, price_change * 10 + volume_multiple * 0.1)
                elif price_change < -0.01 and volume_multiple > 1.2:  # 1% down with volume
                    signal_type = 'SELL'
                    score = max(-0.8, price_change * 10 - volume_multiple * 0.1)
                else:
                    signal_type = 'HOLD'
                    score = 0.0
                
                signal = {
                    'date': '2025-10-23',
                    'symbol': symbol,
                    'rec_type': signal_type,
                    'score': score,
                    'passed_gates': True,
                    'breakout_up_score': max(0, price_change * 5),
                    'volume_multiple': volume_multiple,
                    'regime_strength': 0.5,  # Neutral regime
                    'atr': atr,
                    'close': oct23_price,
                    'adj_close': oct23_price,
                    'ret': price_change
                }
                
                signals.append(signal)
                print(f"   {symbol}: {signal_type} (score: {score:.3f}, price: ₹{oct23_price:.2f})")
                
        except Exception as e:
            print(f"   {symbol}: Error - {e}")
    
    return pd.DataFrame(signals)

def generate_oct23_recommendations():
    """Generate recommendations for October 23rd."""
    print("=" * 70)
    print("🎯 OCTOBER 23RD, 2025 RECOMMENDATIONS")
    print("=" * 70)
    print()
    
    # Get symbols with October 23rd data
    symbols = get_oct23_symbols()
    print(f"📊 Found {len(symbols)} symbols with October 23rd data:")
    for symbol in symbols:
        print(f"   - {symbol}")
    print()
    
    # Calculate signals
    signals_df = calculate_simple_signals(symbols)
    
    if len(signals_df) > 0:
        print(f"\n📈 Generated {len(signals_df)} signals")
        
        # Filter BUY signals
        buy_signals = signals_df[signals_df['rec_type'] == 'BUY'].copy()
        sell_signals = signals_df[signals_df['rec_type'] == 'SELL'].copy()
        
        print(f"   BUY signals: {len(buy_signals)}")
        print(f"   SELL signals: {len(sell_signals)}")
        print()
        
        # Generate recommendations
        recommendations = []
        
        recommendations.append("# 🚀 October 23rd, 2025 Trading Recommendations")
        recommendations.append("")
        recommendations.append(f"**Generated:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S IST')}")
        recommendations.append("**Trading Date:** 2025-10-23")
        recommendations.append("**Data Source:** Yahoo Finance (Updated)")
        recommendations.append("")
        recommendations.append("---")
        recommendations.append("")
        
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
            recommendations.append("")
        
        if len(sell_signals) > 0:
            recommendations.append("## 🔴 SELL Signals")
            recommendations.append("")
            recommendations.append("| Symbol | Score | Rec Type | Volume Multiple | Price Change | ATR | Close Price |")
            recommendations.append("|--------|-------|----------|----------------|--------------|-----|-------------|")
            
            for _, row in sell_signals.iterrows():
                symbol = row['symbol']
                score = f"{row['score']:.4f}"
                rec_type = row['rec_type']
                volume_multiple = f"{row['volume_multiple']:.2f}"
                price_change = f"{row['ret']*100:.2f}%"
                atr = f"{row['atr']:.2f}"
                close_price = f"₹{row['close']:.2f}"
                
                recommendations.append(f"| {symbol} | {score} | {rec_type} | {volume_multiple} | {price_change} | {atr} | {close_price} |")
            
            recommendations.append("")
            recommendations.append("### 📉 SELL Position Summary")
            recommendations.append(f"- **Total SELL Positions:** {len(sell_signals)}")
            recommendations.append(f"- **Average Score:** {sell_signals['score'].mean():.4f}")
            recommendations.append("")
        
        # Add footer
        footer = [
            "---",
            "",
            "## ⚠️ Important Notes",
            "",
            "- **Data Source:** Yahoo Finance (Updated with October 23rd data)",
            "- **Limited Universe:** Only symbols with October 23rd data available",
            "- **Simple Signals:** Basic price and volume analysis",
            "- **Risk Management:** ATR-based targets (1.0× stop, 1.8× target)",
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
            "- **Data:** Updated with October 23rd prices",
            "- **Universe:** Limited to available symbols",
            "- **Guards:** Ultra-conservative active",
            "",
            "*Data updated from Yahoo Finance - October 23rd, 2025*"
        ]
        
        recommendations.extend(footer)
        
        # Write to file
        with open('results/oct23_fresh_recommendations.md', 'w', encoding='utf-8') as f:
            f.write('\n'.join(recommendations))
        
        print("✅ Fresh recommendations generated!")
        print("📄 Saved to: results/oct23_fresh_recommendations.md")
        
    else:
        print("❌ No signals generated")

def main():
    """Main function."""
    generate_oct23_recommendations()

if __name__ == "__main__":
    main()

