#!/usr/bin/env python3
"""
Convert signals CSV to Markdown recommendations
===============================================

Converts model signals to ops-ready recommendations format.
Auto-detects column names and splits into Entries/Adds/Trims/Exits/Holds.
"""

import pandas as pd
import argparse
import sys
from datetime import datetime
from pathlib import Path

def detect_column_mapping(df):
    """Auto-detect column names for different signal formats."""
    mapping = {}
    
    # Common column name variations
    weight_cols = ['weight', 'target_weight', 'w_target', 'position_weight']
    confidence_cols = ['confidence', 'score', 'signal_strength', 'rec_score']
    symbol_cols = ['symbol', 'ticker', 'instrument']
    date_cols = ['date', 'timestamp', 'trade_date']
    action_cols = ['action', 'rec_type', 'signal_type', 'recommendation']
    
    # Detect columns
    for col in df.columns:
        col_lower = col.lower()
        if any(w in col_lower for w in weight_cols):
            mapping['weight'] = col
        elif any(c in col_lower for c in confidence_cols):
            mapping['confidence'] = col
        elif any(s in col_lower for s in symbol_cols):
            mapping['symbol'] = col
        elif any(d in col_lower for d in date_cols):
            mapping['date'] = col
        elif any(a in col_lower for a in action_cols):
            mapping['action'] = col
    
    return mapping

def categorize_signals(df, mapping):
    """Categorize signals into Entries/Adds/Trims/Exits/Holds."""
    categories = {
        'entries': [],
        'adds': [],
        'trims': [],
        'exits': [],
        'holds': []
    }
    
    if 'action' not in mapping:
        # Default categorization based on weight
        if 'weight' in mapping:
            for _, row in df.iterrows():
                weight = row[mapping['weight']]
                if weight > 0.05:  # >5% weight
                    categories['entries'].append(row)
                elif weight > 0.02:  # 2-5% weight
                    categories['adds'].append(row)
                elif weight > 0.005:  # 0.5-2% weight
                    categories['trims'].append(row)
                elif weight > 0:
                    categories['holds'].append(row)
                else:
                    categories['exits'].append(row)
    else:
        # Use action column
        for _, row in df.iterrows():
            action = str(row[mapping['action']]).upper()
            if action in ['BUY', 'ENTER', 'LONG']:
                categories['entries'].append(row)
            elif action in ['ADD', 'INCREASE']:
                categories['adds'].append(row)
            elif action in ['TRIM', 'REDUCE']:
                categories['trims'].append(row)
            elif action in ['SELL', 'EXIT', 'SHORT']:
                categories['exits'].append(row)
            elif action in ['HOLD', 'MAINTAIN']:
                categories['holds'].append(row)
    
    return categories

def format_recommendation_row(row, mapping):
    """Format a single recommendation row."""
    symbol = row[mapping['symbol']] if 'symbol' in mapping else 'N/A'
    weight = row[mapping['weight']] if 'weight' in mapping else 0.0
    confidence = row[mapping['confidence']] if 'confidence' in mapping else 0.0
    
    return f"| {symbol} | {weight:.1%} | {confidence:.2f} |"

def generate_recommendations(signals_file, target_date, output_file):
    """Generate recommendations from signals file."""
    
    # Load signals
    df = pd.read_csv(signals_file)
    df['date'] = pd.to_datetime(df['date'])
    
    # Filter for target date
    target_date = pd.to_datetime(target_date)
    daily_signals = df[df['date'].dt.date == target_date.date()]
    
    if daily_signals.empty:
        print(f"No signals found for {target_date.date()}")
        return
    
    # Detect column mapping
    mapping = detect_column_mapping(daily_signals)
    print(f"Detected mapping: {mapping}")
    
    # Categorize signals
    categories = categorize_signals(daily_signals, mapping)
    
    # Generate markdown report
    report = []
    report.append(f"# Trading Recommendations - {target_date.strftime('%Y-%m-%d')}")
    report.append("")
    report.append(f"**Generated:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    report.append(f"**Signal Date:** {target_date.strftime('%Y-%m-%d')}")
    report.append(f"**Total Signals:** {len(daily_signals)}")
    report.append("")
    
    # Summary
    report.append("## Summary")
    report.append("")
    report.append(f"- **New Entries:** {len(categories['entries'])}")
    report.append(f"- **Position Adds:** {len(categories['adds'])}")
    report.append(f"- **Position Trims:** {len(categories['trims'])}")
    report.append(f"- **Exits:** {len(categories['exits'])}")
    report.append(f"- **Holds:** {len(categories['holds'])}")
    report.append("")
    
    # Entries
    if categories['entries']:
        report.append("## New Entries")
        report.append("")
        report.append("| Symbol | Weight | Confidence |")
        report.append("|--------|--------|------------|")
        for row in categories['entries']:
            report.append(format_recommendation_row(row, mapping))
        report.append("")
    
    # Adds
    if categories['adds']:
        report.append("## Position Adds")
        report.append("")
        report.append("| Symbol | Weight | Confidence |")
        report.append("|--------|--------|------------|")
        for row in categories['adds']:
            report.append(format_recommendation_row(row, mapping))
        report.append("")
    
    # Trims
    if categories['trims']:
        report.append("## Position Trims")
        report.append("")
        report.append("| Symbol | Weight | Confidence |")
        report.append("|--------|--------|------------|")
        for row in categories['trims']:
            report.append(format_recommendation_row(row, mapping))
        report.append("")
    
    # Exits
    if categories['exits']:
        report.append("## Exits")
        report.append("")
        report.append("| Symbol | Weight | Confidence |")
        report.append("|--------|--------|------------|")
        for row in categories['exits']:
            report.append(format_recommendation_row(row, mapping))
        report.append("")
    
    # Holds
    if categories['holds']:
        report.append("## Holds")
        report.append("")
        report.append("| Symbol | Weight | Confidence |")
        report.append("|--------|--------|------------|")
        for row in categories['holds']:
            report.append(format_recommendation_row(row, mapping))
        report.append("")
    
    # Risk Notes
    report.append("## Risk Management")
    report.append("")
    report.append("- **Stop Loss:** 1.0x ATR")
    report.append("- **Take Profit:** 1.8x ATR")
    report.append("- **Max Holding Period:** 10 days")
    report.append("- **Cooldown Period:** 4 days")
    report.append("")
    
    # Save report
    with open(output_file, 'w') as f:
        f.write('\n'.join(report))
    
    print(f"Recommendations saved to: {output_file}")

def main():
    parser = argparse.ArgumentParser(description="Convert signals to recommendations")
    parser.add_argument("--signals", required=True, help="Path to signals CSV file")
    parser.add_argument("--date", required=True, help="Target date (YYYY-MM-DD)")
    parser.add_argument("--out", required=True, help="Output markdown file")
    
    args = parser.parse_args()
    
    try:
        generate_recommendations(args.signals, args.date, args.out)
    except Exception as e:
        print(f"Error generating recommendations: {e}")
        return 1
    
    return 0

if __name__ == "__main__":
    sys.exit(main())

