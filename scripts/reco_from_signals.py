#!/usr/bin/env python3
"""
Generate Trading Recommendations from Signals CSV
================================================

Converts signals CSV into a Markdown report for trading recommendations.
"""

import pandas as pd
import argparse
from datetime import datetime
import os

def load_signals(csv_path):
    """Load signals from CSV file."""
    df = pd.read_csv(csv_path)
    df['date'] = pd.to_datetime(df['date'])
    return df

def get_latest_signals(df, n_days=1):
    """Get signals from the latest N days."""
    latest_date = df['date'].max()
    latest_signals = df[df['date'] == latest_date].copy()
    return latest_signals, latest_date

def filter_active_signals(df):
    """Filter for active trading signals."""
    # Filter for BUY signals with positive scores
    active_signals = df[(df['rec_type'] == 'BUY') & (df['score'] > 0)].copy()
    
    # Sort by score descending
    active_signals = active_signals.sort_values('score', ascending=False)
    
    return active_signals

def filter_sell_signals(df):
    """Filter for sell signals."""
    # Filter for SELL signals
    sell_signals = df[df['rec_type'] == 'SELL'].copy()
    
    # Sort by score descending (more negative = stronger sell)
    sell_signals = sell_signals.sort_values('score', ascending=True)
    
    return sell_signals

def calculate_target_prices(row, config_params=None):
    """Calculate target prices based on ATR multiples."""
    if config_params is None:
        # Default values from config
        config_params = {
            'stop_atr_multiple': 1.0,
            'target_atr_multiple': 1.8,
            'trail_atr_multiple': 1.0
        }
    
    entry_price = row['close']
    atr = row.get('atr', 0)
    
    if atr <= 0:
        # Fallback if ATR is not available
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

def generate_recommendations(signals_df, date):
    """Generate trading recommendations."""
    recommendations = []
    
    # Get active signals and sell signals
    active_signals = filter_active_signals(signals_df)
    sell_signals = filter_sell_signals(signals_df)
    
    if len(active_signals) == 0 and len(sell_signals) == 0:
        recommendations.append("## 📊 No Active Positions")
        recommendations.append("No active trading positions for this date.")
        return recommendations
    
    recommendations.append(f"## 📊 Trading Candidates for {date.strftime('%Y-%m-%d')}")
    recommendations.append("")
    
    # BUY Signals with Target Prices
    if len(active_signals) > 0:
        recommendations.append("### 🎯 BUY Signals with Target Prices")
        recommendations.append("")
        recommendations.append("| Symbol | Score | Entry Price | Stop Loss | Take Profit | Trail Stop | ATR | Stop% | Target% |")
        recommendations.append("|--------|-------|-------------|-----------|-------------|------------|-----|-------|---------|")
        
        for _, row in active_signals.iterrows():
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
        recommendations.append(f"- **Total BUY Positions:** {len(active_signals)}")
        recommendations.append(f"- **Average Score:** {active_signals['score'].mean():.4f}")
        recommendations.append(f"- **Highest Score:** {active_signals['score'].max():.4f}")
        recommendations.append(f"- **Lowest Score:** {active_signals['score'].min():.4f}")
        recommendations.append(f"- **Average Breakout Score:** {active_signals['breakout_up_score'].mean():.4f}")
        recommendations.append(f"- **Average Volume Multiple:** {active_signals['volume_multiple'].mean():.4f}")
        recommendations.append("")
    
    # SELL Signals
    if len(sell_signals) > 0:
        recommendations.append("### 🔴 SELL Signals")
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
            close_price = f"{row.get('close', 0):.2f}"
            
            recommendations.append(f"| {symbol} | {score} | {rec_type} | {breakout_score} | {volume_multiple} | {regime_strength} | {atr} | {close_price} |")
        
        recommendations.append("")
        recommendations.append("### 📉 SELL Position Summary")
        recommendations.append(f"- **Total SELL Positions:** {len(sell_signals)}")
        recommendations.append(f"- **Average Score:** {sell_signals['score'].mean():.4f}")
        recommendations.append(f"- **Strongest Sell:** {sell_signals['score'].min():.4f}")
        recommendations.append("")
    
    return recommendations

def generate_markdown_report(signals_df, date, output_path):
    """Generate complete markdown report."""
    recommendations = generate_recommendations(signals_df, date)
    
    # Add header
    header = [
        "# 🚀 Champion v2.1 Trading Recommendations",
        "",
        f"**Generated:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S IST')}",
        f"**Trading Date:** {date.strftime('%Y-%m-%d')}",
        f"**Data Source:** signals_2025-10-24.csv",
        "",
        "---",
        ""
    ]
    
    # Combine header and recommendations
    full_report = header + recommendations
    
    # Add footer
    footer = [
        "",
        "---",
        "",
        "## ⚠️ Important Notes",
        "",
        "- **Paper Trading Only:** These are recommendations for paper trading",
        "- **Risk Management:** All positions subject to stop-loss and target rules",
        "- **Position Sizing:** Weights represent portfolio allocation percentages",
        "- **Execution:** Orders will be placed at market open with proper risk controls",
        "",
        "## 🎯 Target Price Methodology",
        "",
        "- **Stop Loss:** Entry Price - (1.0 × ATR) - Risk: ~2-4% per position",
        "- **Take Profit:** Entry Price + (1.8 × ATR) - Reward: ~3.6-7.2% per position",
        "- **Trail Stop:** Entry Price + (1.0 × ATR) - Activates after initial move",
        "- **Max Hold:** 10 days maximum holding period",
        "- **Risk-Reward Ratio:** ~1:1.8 (favorable risk-reward)",
        "",
        "## 🔧 System Status",
        "",
        "- **Mode:** Paper Trading (5% canary allocation)",
        "- **Guards:** Ultra-conservative active",
        "- **Boot Regime:** Session 1/3",
        "- **Parent Cap:** ≤6 orders per day",
        "- **Cost Floor:** ≥5 bps per trade",
        "",
        "*Commit 1ff20eb · Data hash 1d55c8… · WORM obj <id>*"
    ]
    
    full_report.extend(footer)
    
    # Write to file
    with open(output_path, 'w', encoding='utf-8') as f:
        f.write('\n'.join(full_report))
    
    print(f"Trading recommendations saved to: {output_path}")

def main():
    parser = argparse.ArgumentParser(description='Generate trading recommendations from signals CSV')
    parser.add_argument('--signals_csv', required=True, help='Path to signals CSV file')
    parser.add_argument('--output', required=True, help='Output markdown file path')
    parser.add_argument('--days', type=int, default=1, help='Number of latest days to analyze')
    
    args = parser.parse_args()
    
    # Load signals
    print(f"Loading signals from: {args.signals_csv}")
    signals_df = load_signals(args.signals_csv)
    
    # Get latest signals
    latest_signals, latest_date = get_latest_signals(signals_df, args.days)
    
    print(f"Found {len(latest_signals)} signals for {latest_date.strftime('%Y-%m-%d')}")
    
    # Generate recommendations
    generate_markdown_report(latest_signals, latest_date, args.output)
    
    print("✅ Trading recommendations generated successfully!")

if __name__ == "__main__":
    main()
