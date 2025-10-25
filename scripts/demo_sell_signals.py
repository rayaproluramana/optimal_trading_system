#!/usr/bin/env python3
"""
Demo: How SELL Signals Are Generated
===================================

This script demonstrates how SELL signals would be generated
when market conditions change from risk-on to risk-off.
"""

import pandas as pd
import numpy as np
from datetime import datetime, timedelta

def create_demo_sell_signals():
    """Create demo SELL signals to show how they would appear."""
    
    # Demo symbols that might generate SELL signals
    demo_symbols = [
        'RELIANCE.NS', 'TCS.NS', 'HDFCBANK.NS', 'INFY.NS', 'HINDUNILVR.NS'
    ]
    
    # Demo SELL signal data
    sell_signals = []
    
    for symbol in demo_symbols:
        # Generate realistic SELL signal parameters
        base_price = np.random.uniform(2000, 5000)  # Random base price
        atr = base_price * np.random.uniform(0.02, 0.04)  # 2-4% ATR
        
        sell_signal = {
            'date': '2025-10-21',
            'symbol': symbol,
            'rec_type': 'SELL',
            'score': np.random.uniform(-0.8, -0.2),  # Negative scores for SELL
            'passed_gates': True,
            'breakout_up_score': np.random.uniform(-0.5, 0.1),  # Weak/negative breakout
            'volume_multiple': np.random.uniform(0.3, 0.8),  # Low volume confirmation
            'regime_strength': np.random.uniform(-0.5, 0.2),  # Weak regime
            'atr': atr,
            'close': base_price,
            'adj_close': base_price,
            'ret': np.random.uniform(-0.05, 0.01)  # Negative to slightly positive returns
        }
        
        sell_signals.append(sell_signal)
    
    return pd.DataFrame(sell_signals)

def generate_demo_recommendations():
    """Generate demo recommendations showing both BUY and SELL signals."""
    
    # Load actual BUY signals
    try:
        actual_signals = pd.read_csv('results/signals_2025-10-24.csv')
        buy_signals = actual_signals[actual_signals['rec_type'] == 'BUY'].copy()
    except FileNotFoundError:
        print("❌ Actual signals file not found. Creating demo BUY signals...")
        buy_signals = pd.DataFrame({
            'date': ['2025-10-21'] * 2,
            'symbol': ['DCBBANK.NS', 'CIPLA.NS'],
            'rec_type': ['BUY', 'BUY'],
            'score': [0.8, 0.4],
            'passed_gates': [True, True],
            'breakout_up_score': [0.89, 0.45],
            'volume_multiple': [5.31, 2.28],
            'regime_strength': [0.5, 0.3],
            'atr': [5.10, 29.32],
            'close': [158.06, 1663.60],
            'adj_close': [158.06, 1663.60],
            'ret': [0.002, 0.001]
        })
    
    # Create demo SELL signals
    sell_signals = create_demo_sell_signals()
    
    # Combine signals
    all_signals = pd.concat([buy_signals, sell_signals], ignore_index=True)
    
    return all_signals

def calculate_target_prices(row, config_params=None):
    """Calculate target prices based on ATR multiples."""
    if config_params is None:
        config_params = {
            'stop_atr_multiple': 1.0,
            'target_atr_multiple': 1.8,
            'trail_atr_multiple': 1.0
        }
    
    entry_price = row['close']
    atr = row.get('atr', 0)
    
    if atr <= 0:
        atr = entry_price * 0.02  # Use 2% of price as ATR proxy
    
    stop_loss = entry_price - (config_params['stop_atr_multiple'] * atr)
    take_profit = entry_price + (config_params['target_atr_multiple'] * atr)
    trail_stop = entry_price + (config_params['trail_atr_multiple'] * atr)
    
    return {
        'entry_price': entry_price,
        'stop_loss': stop_loss,
        'take_profit': take_profit,
        'trail_stop': trail_stop,
        'atr': atr,
        'stop_loss_pct': (stop_loss - entry_price) / entry_price * 100,
        'take_profit_pct': (take_profit - entry_price) / entry_price * 100
    }

def generate_demo_report(signals_df, output_path):
    """Generate demo report showing both BUY and SELL signals."""
    
    recommendations = []
    
    # Separate BUY and SELL signals
    buy_signals = signals_df[signals_df['rec_type'] == 'BUY'].copy()
    sell_signals = signals_df[signals_df['rec_type'] == 'SELL'].copy()
    
    recommendations.append("# 🚀 Champion v2.1 Trading Recommendations (Demo)")
    recommendations.append("")
    recommendations.append(f"**Generated:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S IST')}")
    recommendations.append("**Trading Date:** 2025-10-21")
    recommendations.append("**Data Source:** Demo signals (BUY + SELL)")
    recommendations.append("")
    recommendations.append("---")
    recommendations.append("")
    
    # BUY Signals with Target Prices
    if len(buy_signals) > 0:
        recommendations.append("## 🎯 BUY Signals with Target Prices")
        recommendations.append("")
        recommendations.append("| Symbol | Score | Entry Price | Stop Loss | Take Profit | Trail Stop | ATR | Stop% | Target% |")
        recommendations.append("|--------|-------|-------------|-----------|-------------|------------|-----|-------|---------|")
        
        for _, row in buy_signals.iterrows():
            targets = calculate_target_prices(row)
            symbol = row['symbol']
            score = f"{row['score']:.4f}"
            entry_price = f"₹{targets['entry_price']:.2f}"
            stop_loss = f"₹{targets['stop_loss']:.2f}"
            take_profit = f"₹{targets['take_profit']:.2f}"
            trail_stop = f"₹{targets['trail_stop']:.2f}"
            atr = f"{targets['atr']:.2f}"
            stop_pct = f"{targets['stop_loss_pct']:.1f}%"
            target_pct = f"{targets['take_profit_pct']:.1f}%"
            
            recommendations.append(f"| {symbol} | {score} | {entry_price} | {stop_loss} | {take_profit} | {trail_stop} | {atr} | {stop_pct} | {target_pct} |")
        
        recommendations.append("")
        recommendations.append("### 📈 BUY Position Summary")
        recommendations.append(f"- **Total BUY Positions:** {len(buy_signals)}")
        recommendations.append(f"- **Average Score:** {buy_signals['score'].mean():.4f}")
        recommendations.append("")
    
    # SELL Signals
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
            atr = f"{row.get('atr', 0):.2f}"
            close_price = f"₹{row.get('close', 0):.2f}"
            
            recommendations.append(f"| {symbol} | {score} | {rec_type} | {breakout_score} | {volume_multiple} | {regime_strength} | {atr} | {close_price} |")
        
        recommendations.append("")
        recommendations.append("### 📉 SELL Position Summary")
        recommendations.append(f"- **Total SELL Positions:** {len(sell_signals)}")
        recommendations.append(f"- **Average Score:** {sell_signals['score'].mean():.4f}")
        recommendations.append(f"- **Strongest Sell:** {sell_signals['score'].min():.4f}")
        recommendations.append("")
    
    # Add footer
    footer = [
        "---",
        "",
        "## ⚠️ Demo Notes",
        "",
        "- **This is a demonstration** of how SELL signals would appear",
        "- **Actual SELL signals** are generated when market conditions change",
        "- **Risk Management** applies to both BUY and SELL positions",
        "- **Target Prices** are calculated using the same ATR methodology",
        "",
        "## 🎯 When SELL Signals Appear",
        "",
        "- **Regime Change**: Market shifts from risk-on to risk-off",
        "- **Breakout Failure**: Upward breakouts fail and reverse",
        "- **Volume Divergence**: Price up but volume declining",
        "- **Technical Deterioration**: Indicators turn bearish",
        "- **Risk-Off Conditions**: High volatility, negative sentiment",
        "",
        "## 🔧 System Status",
        "",
        "- **Mode:** Paper Trading (5% canary allocation)",
        "- **Guards:** Ultra-conservative active",
        "- **Signal Types:** BUY (current) + SELL (when conditions change)",
        "- **Risk Management:** ATR-based targets for all positions",
        "",
        "*Demo generated for educational purposes*"
    ]
    
    recommendations.extend(footer)
    
    # Write to file
    with open(output_path, 'w', encoding='utf-8') as f:
        f.write('\n'.join(recommendations))
    
    print(f"Demo recommendations saved to: {output_path}")

def main():
    """Main function to generate demo recommendations."""
    print("🎯 Generating demo recommendations with BUY and SELL signals...")
    
    # Generate demo signals
    demo_signals = generate_demo_recommendations()
    
    print(f"📊 Generated {len(demo_signals)} demo signals:")
    print(f"   - BUY signals: {len(demo_signals[demo_signals['rec_type'] == 'BUY'])}")
    print(f"   - SELL signals: {len(demo_signals[demo_signals['rec_type'] == 'SELL'])}")
    
    # Generate demo report
    generate_demo_report(demo_signals, 'results/demo_trading_candidates.md')
    
    print("✅ Demo recommendations generated successfully!")
    print("\n📖 This demonstrates how SELL signals would appear when market conditions change.")

if __name__ == "__main__":
    main()

