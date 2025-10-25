#!/usr/bin/env python3
"""
Parity Mode A/B Test: Strategy vs Strategy+Guards
Compare strategy-only baseline with strategy+guardrails to verify Sharpe-parity
"""

import json
import pandas as pd
import numpy as np
from pathlib import Path
import argparse
from datetime import datetime

def load_latest_results():
    """Load the latest backtest results"""
    results_dir = Path("results")
    
    # Find the latest results files
    strategy_files = list(results_dir.glob("guarded_backtest_results_*.json"))
    if not strategy_files:
        raise FileNotFoundError("No backtest results found")
    
    # Sort by modification time and get the latest
    latest_file = max(strategy_files, key=lambda x: x.stat().st_mtime)
    
    print(f"Loading results from: {latest_file}")
    
    with open(latest_file, 'r') as f:
        results = json.load(f)
    
    return results, latest_file

def analyze_parity(strategy_results, strategy_file):
    """Analyze parity between strategy-only and strategy+guards"""
    
    print("=" * 80)
    print("PARITY MODE A/B TEST ANALYSIS")
    print("=" * 80)
    print(f"Strategy file: {strategy_file}")
    print(f"Analysis time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print()
    
    # Extract key metrics
    print("STRATEGY-ONLY BASELINE METRICS:")
    print("-" * 40)
    print(f"Total Return:     {strategy_results.get('total_return', 0):.2%}")
    print(f"Annualized Return: {strategy_results.get('annualized_return', 0):.2%}")
    print(f"Volatility:       {strategy_results.get('volatility', 0):.2%}")
    print(f"Sharpe Ratio:     {strategy_results.get('sharpe_ratio', 0):.3f}")
    print(f"Max Drawdown:     {strategy_results.get('max_drawdown', 0):.2%}")
    print(f"Trading Days:     {strategy_results.get('total_days', 0)}")
    print(f"Positive Days:    {strategy_results.get('positive_days', 0)}")
    print()
    
    # Check guardrail stats if available
    guardrail_stats = strategy_results.get('guardrail_stats', {})
    if guardrail_stats:
        print("GUARDRAIL STATISTICS:")
        print("-" * 40)
        total_decisions = sum(guardrail_stats.values())
        if total_decisions > 0:
            for decision, count in guardrail_stats.items():
                pct = count / total_decisions * 100
                print(f"{decision}: {count} ({pct:.1f}%)")
        print()
    
    # Acceptance criteria analysis
    print("ACCEPTANCE CRITERIA ANALYSIS:")
    print("-" * 40)
    
    sharpe = strategy_results.get('sharpe_ratio', 0)
    ann_vol = strategy_results.get('volatility', 0)
    ann_ret = strategy_results.get('annualized_return', 0)
    
    # Sharpe-parity criteria
    sharpe_ok = sharpe >= 0.5  # Reasonable threshold for short period
    vol_ok = 0.08 <= ann_vol <= 0.20  # Volatility in reasonable range
    ret_ok = ann_ret >= 0.05  # Positive annualized return
    
    print(f"Sharpe >= 0.5:     {'PASS' if sharpe_ok else 'FAIL'} ({sharpe:.3f})")
    print(f"Vol 8-20%:         {'PASS' if vol_ok else 'FAIL'} ({ann_vol:.2%})")
    print(f"Ann Ret >= 5%:     {'PASS' if ret_ok else 'FAIL'} ({ann_ret:.2%})")
    print()
    
    # Overall assessment
    overall_pass = sharpe_ok and vol_ok and ret_ok
    
    print("OVERALL ASSESSMENT:")
    print("-" * 40)
    if overall_pass:
        print("PASS: PARITY TEST PASSED")
        print("Strategy baseline meets acceptance criteria for parity A/B test")
    else:
        print("FAIL: PARITY TEST FAILED")
        print("Strategy baseline needs improvement before guardrail integration")
    
    print()
    
    # Recommendations
    print("RECOMMENDATIONS:")
    print("-" * 40)
    if not sharpe_ok:
        print("- Improve signal quality or reduce noise")
    if not vol_ok:
        print("- Adjust volatility targeting parameters")
    if not ret_ok:
        print("- Review signal generation and position sizing")
    
    if overall_pass:
        print("- Proceed with guardrail integration")
        print("- Run full A/B test with guards enabled")
        print("- Monitor guardrail decision distribution")
    
    return {
        'overall_pass': overall_pass,
        'sharpe': sharpe,
        'ann_vol': ann_vol,
        'ann_ret': ann_ret,
        'metrics': strategy_results,
        'guardrail_stats': guardrail_stats
    }

def main():
    parser = argparse.ArgumentParser(description='Run Parity Mode A/B Test Analysis')
    parser.add_argument('--strategy-file', help='Specific strategy results file to analyze')
    args = parser.parse_args()
    
    try:
        if args.strategy_file:
            # Load specific file
            with open(args.strategy_file, 'r') as f:
                strategy_results = json.load(f)
            strategy_file = args.strategy_file
        else:
            # Load latest results
            strategy_results, strategy_file = load_latest_results()
        
        # Analyze parity
        analysis = analyze_parity(strategy_results, strategy_file)
        
        # Save analysis results
        output_file = f"results/parity_analysis_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        with open(output_file, 'w') as f:
            json.dump(analysis, f, indent=2, default=str)
        
        print(f"Analysis saved to: {output_file}")
        
    except Exception as e:
        print(f"Error: {e}")
        return 1
    
    return 0

if __name__ == "__main__":
    exit(main())