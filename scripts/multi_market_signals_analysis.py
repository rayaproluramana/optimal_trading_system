#!/usr/bin/env python3
"""
Multi-Market Signals Analysis
============================

Analyze existing signals from both NSE and US markets
and create a comprehensive comparison report.
"""

import pandas as pd
import numpy as np
import os
from datetime import datetime

def load_latest_signals():
    """Load the latest signals from both markets."""
    print("Loading Latest Signals from Both Markets")
    print("=" * 60)
    print()
    
    # Load NSE signals
    nse_signals = None
    nse_file = 'results/signals_2025-10-24.csv'
    if os.path.exists(nse_file):
        try:
            nse_signals = pd.read_csv(nse_file)
            print(f"NSE Signals loaded: {len(nse_signals)} records")
            print(f"   File: {nse_file}")
            print(f"   Date range: {nse_signals['date'].min()} to {nse_signals['date'].max()}")
            print(f"   Symbols: {nse_signals['symbol'].nunique()}")
        except Exception as e:
            print(f"ERROR loading NSE signals: {e}")
    
    # Load US signals
    us_signals = None
    us_file = 'results/signals_us_20251025.csv'
    if os.path.exists(us_file):
        try:
            us_signals = pd.read_csv(us_file)
            print(f"US Signals loaded: {len(us_signals)} records")
            print(f"   File: {us_file}")
            print(f"   Date range: {us_signals['date'].min()} to {us_signals['date'].max()}")
            print(f"   Symbols: {us_signals['symbol'].nunique()}")
        except Exception as e:
            print(f"ERROR loading US signals: {e}")
    
    print()
    return nse_signals, us_signals

def analyze_nse_signals(nse_signals):
    """Analyze NSE signals with guardrails."""
    print("Analyzing NSE Signals (with Guardrails)")
    print("=" * 60)
    print()
    
    if nse_signals is None or len(nse_signals) == 0:
        print("No NSE signals to analyze")
        return None
    
    # Get latest signals (most recent date)
    latest_date = nse_signals['date'].max()
    latest_signals = nse_signals[nse_signals['date'] == latest_date]
    
    print(f"Latest NSE signals ({latest_date}):")
    print(f"   Total signals: {len(latest_signals)}")
    print(f"   Symbols: {latest_signals['symbol'].nunique()}")
    
    # Analyze signal distribution
    signal_types = latest_signals['rec_type'].value_counts()
    print(f"   Signal distribution:")
    for signal_type, count in signal_types.items():
        print(f"      {signal_type}: {count}")
    
    # Calculate average score
    avg_score = latest_signals['score'].mean()
    print(f"   Average score: {avg_score:.4f}")
    
    # Show top BUY signals
    buy_signals = latest_signals[latest_signals['rec_type'] == 'BUY']
    if len(buy_signals) > 0:
        top_buy = buy_signals.nlargest(10, 'score')
        print(f"   Top BUY signals:")
        for _, signal in top_buy.iterrows():
            symbol = signal['symbol']
            score = signal['score']
            price = signal['close']
            print(f"      {symbol}: Score {score:.4f}, Price Rs {price:.2f}")
    
    # Show guardrails metrics if available
    if 'atr' in latest_signals.columns:
        avg_atr = latest_signals['atr'].mean()
        print(f"   Average ATR: {avg_atr:.2f}")
    
    if 'volume_multiple' in latest_signals.columns:
        avg_vol_mult = latest_signals['volume_multiple'].mean()
        print(f"   Average Volume Multiple: {avg_vol_mult:.2f}")
    
    if 'regime_strength' in latest_signals.columns:
        avg_regime = latest_signals['regime_strength'].mean()
        print(f"   Average Regime Strength: {avg_regime:.2f}")
    
    print()
    return latest_signals

def analyze_us_signals(us_signals):
    """Analyze US signals (simplified analysis)."""
    print("Analyzing US Signals (Simplified Analysis)")
    print("=" * 60)
    print()
    
    if us_signals is None or len(us_signals) == 0:
        print("No US signals to analyze")
        return None
    
    print(f"US signals:")
    print(f"   Total signals: {len(us_signals)}")
    print(f"   Symbols: {us_signals['symbol'].nunique()}")
    
    # Analyze signal distribution
    signal_types = us_signals['rec_type'].value_counts()
    print(f"   Signal distribution:")
    for signal_type, count in signal_types.items():
        print(f"      {signal_type}: {count}")
    
    # Calculate average score
    avg_score = us_signals['score'].mean()
    print(f"   Average score: {avg_score:.4f}")
    
    # Show top BUY signals
    buy_signals = us_signals[us_signals['rec_type'] == 'BUY']
    if len(buy_signals) > 0:
        top_buy = buy_signals.nlargest(10, 'score')
        print(f"   Top BUY signals:")
        for _, signal in top_buy.iterrows():
            symbol = signal['symbol']
            score = signal['score']
            price = signal['close']
            print(f"      {symbol}: Score {score:.4f}, Price ${price:.2f}")
    
    print()
    return us_signals

def compare_market_performance(nse_signals, us_signals):
    """Compare performance between NSE and US markets."""
    print("Comparing Market Performance")
    print("=" * 60)
    print()
    
    if nse_signals is None and us_signals is None:
        print("No signals to compare")
        return
    
    print("Market Comparison Summary:")
    print()
    
    # NSE Summary
    if nse_signals is not None and len(nse_signals) > 0:
        nse_types = nse_signals['rec_type'].value_counts()
        nse_avg_score = nse_signals['score'].mean()
        
        print(f"NSE Market (with Guardrails):")
        print(f"   Total Signals: {len(nse_signals)}")
        print(f"   Symbols: {nse_signals['symbol'].nunique()}")
        print(f"   Average Score: {nse_avg_score:.4f}")
        for signal_type, count in nse_types.items():
            print(f"   {signal_type}: {count}")
        print()
    
    # US Summary
    if us_signals is not None and len(us_signals) > 0:
        us_types = us_signals['rec_type'].value_counts()
        us_avg_score = us_signals['score'].mean()
        
        print(f"US Market (Simplified Analysis):")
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

def create_comprehensive_report(nse_signals, us_signals):
    """Create comprehensive multi-market report."""
    print("Creating Comprehensive Multi-Market Report")
    print("=" * 60)
    print()
    
    report = []
    
    # Header
    report.append("# Multi-Market Trading System Analysis")
    report.append("")
    report.append(f"**Generated:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S IST')}")
    report.append("**Purpose:** Multi-market trading system analysis")
    report.append("**Markets:** NSE (India with guardrails) + US Markets (simplified)")
    report.append("**Branch:** feature/us-market-compatibility")
    report.append("")
    report.append("---")
    report.append("")
    
    # NSE Results
    if nse_signals is not None and len(nse_signals) > 0:
        report.append("## NSE Market Results (with Champion v2 Guardrails)")
        report.append("")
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
            report.append("### Top NSE BUY Signals (with Guardrails)")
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
        report.append("## US Market Results (Simplified Analysis)")
        report.append("")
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
            report.append("### Top US BUY Signals (Simplified)")
            report.append("")
            report.append("| Symbol | Score | Price | SMA20 | SMA50 | Volume Ratio |")
            report.append("|--------|-------|-------|-------|-------|--------------|")
            for _, signal in top_us.iterrows():
                report.append(f"| {signal['symbol']} | {signal['score']:.4f} | ${signal['close']:.2f} | ${signal.get('sma_20', 'N/A'):.2f} | ${signal.get('sma_50', 'N/A'):.2f} | {signal.get('volume_ratio', 'N/A'):.2f} |")
            report.append("")
    
    # Comparison Analysis
    if nse_signals is not None and us_signals is not None:
        report.append("## Comparison Analysis")
        report.append("")
        
        nse_avg_score = nse_signals['score'].mean() if len(nse_signals) > 0 else 0
        us_avg_score = us_signals['score'].mean() if len(us_signals) > 0 else 0
        
        report.append("### Performance Comparison")
        report.append("")
        report.append(f"- **NSE Average Score (with guardrails):** {nse_avg_score:.4f}")
        report.append(f"- **US Average Score (simplified):** {us_avg_score:.4f}")
        report.append("")
        
        if nse_avg_score > us_avg_score:
            report.append("- **Better Performance:** NSE Market (with guardrails)")
            report.append("- **Analysis:** Champion v2 guardrails provide superior signal quality")
        elif us_avg_score > nse_avg_score:
            report.append("- **Better Performance:** US Market")
            report.append("- **Analysis:** US market conditions may be more favorable")
        else:
            report.append("- **Performance:** Comparable")
            report.append("- **Analysis:** Both approaches show similar effectiveness")
        
        report.append("")
        
        # Guardrails Impact Analysis
        report.append("### Guardrails Impact Analysis")
        report.append("")
        report.append("**NSE Market (Champion v2 Guardrails):**")
        report.append("- Advanced technical indicators (ATR, regime strength)")
        report.append("- Volume confirmation and filtering")
        report.append("- Risk management parameters")
        report.append("- Market regime detection")
        report.append("- Comprehensive signal scoring")
        report.append("")
        
        report.append("**US Market (Simplified Analysis):**")
        report.append("- Basic technical indicators (SMA only)")
        report.append("- Simple volume ratio calculation")
        report.append("- No risk management parameters")
        report.append("- No market regime detection")
        report.append("- Basic signal scoring")
        report.append("")
    
    # Next Steps
    report.append("## Next Steps")
    report.append("")
    report.append("1. **Implement US Guardrails:** Develop champion_v2 equivalent for US markets")
    report.append("2. **Signal Validation:** Test both approaches with paper trading")
    report.append("3. **Risk Management:** Implement market-specific risk parameters")
    report.append("4. **Live Trading:** Deploy multi-market trading system")
    report.append("5. **Performance Monitoring:** Track cross-market performance")
    report.append("6. **Guardrails Enhancement:** Improve US market signal generation")
    report.append("")
    
    # Footer
    footer = [
        "---",
        "",
        "## Technical Notes",
        "",
        "- **NSE Method:** Champion v2 with advanced guardrails",
        "- **US Method:** Simplified SMA-based analysis",
        "- **Data Source:** Yahoo Finance",
        "- **Markets:** NSE (India with guardrails) + US Markets (simplified)",
        "",
        "*Multi-market trading system analysis completed successfully*"
    ]
    
    report.extend(footer)
    
    # Write to file
    with open('docs/MULTI_MARKET_ANALYSIS_REPORT.md', 'w', encoding='utf-8') as f:
        f.write('\n'.join(report))
    
    print("SUCCESS: Comprehensive multi-market report generated!")
    print("Saved to: docs/MULTI_MARKET_ANALYSIS_REPORT.md")
    
    return True

def main():
    """Main function."""
    print("=" * 80)
    print("MULTI-MARKET SIGNALS ANALYSIS")
    print("=" * 80)
    print()
    
    # Step 1: Load latest signals
    nse_signals, us_signals = load_latest_signals()
    
    # Step 2: Analyze NSE signals
    nse_analysis = analyze_nse_signals(nse_signals)
    
    # Step 3: Analyze US signals
    us_analysis = analyze_us_signals(us_signals)
    
    # Step 4: Compare performance
    compare_market_performance(nse_analysis, us_analysis)
    
    # Step 5: Create comprehensive report
    report_success = create_comprehensive_report(nse_analysis, us_analysis)
    
    if report_success:
        print("=" * 80)
        print("MULTI-MARKET ANALYSIS COMPLETE!")
        print("=" * 80)
        print()
        print("SUCCESS: Multi-market analysis completed!")
        print()
        
        if nse_analysis is not None:
            print(f"NSE Market (with guardrails): {len(nse_analysis)} signals analyzed")
        if us_analysis is not None:
            print(f"US Market (simplified): {len(us_analysis)} signals analyzed")
        
        print()
        print("Files Created:")
        print("   - docs/MULTI_MARKET_ANALYSIS_REPORT.md")
        
        print()
        print("Ready for multi-market trading!")
    else:
        print("FAILED: Report generation failed")
    
    print("\n" + "=" * 80)

if __name__ == "__main__":
    main()
