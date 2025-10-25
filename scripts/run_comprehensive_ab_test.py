#!/usr/bin/env python3
"""
Comprehensive A/B Test Comparison: Strategy vs Strategy+Guards
Compare strategy-only baseline with strategy+guardrails to verify Sharpe-parity
"""

import json
import pandas as pd
import numpy as np
from pathlib import Path
import argparse
from datetime import datetime

def load_results_files():
    """Load both strategy-only and strategy+guards results"""
    results_dir = Path("results")
    
    # Find the latest results files
    strategy_files = list(results_dir.glob("guarded_backtest_results_*.json"))
    if len(strategy_files) < 2:
        raise FileNotFoundError("Need at least 2 backtest results files")
    
    # Sort by modification time and get the latest two
    latest_files = sorted(strategy_files, key=lambda x: x.stat().st_mtime, reverse=True)[:2]
    
    print(f"Loading results from:")
    print(f"  Strategy-only: {latest_files[1]}")
    print(f"  Strategy+Guards: {latest_files[0]}")
    
    # Load strategy-only (older file)
    with open(latest_files[1], 'r') as f:
        strategy_only = json.load(f)
    
    # Load strategy+guards (newer file)
    with open(latest_files[0], 'r') as f:
        strategy_guards = json.load(f)
    
    return strategy_only, strategy_guards, latest_files[1], latest_files[0]

def analyze_ab_test(strategy_only, strategy_guards, strategy_file, guards_file):
    """Analyze A/B test between strategy-only and strategy+guards"""
    
    print("=" * 80)
    print("COMPREHENSIVE A/B TEST ANALYSIS")
    print("=" * 80)
    print(f"Strategy-only file: {strategy_file}")
    print(f"Strategy+Guards file: {guards_file}")
    print(f"Analysis time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print()
    
    # Extract metrics
    strat_metrics = {
        'total_return': strategy_only.get('total_return', 0),
        'annualized_return': strategy_only.get('annualized_return', 0),
        'volatility': strategy_only.get('volatility', 0),
        'sharpe_ratio': strategy_only.get('sharpe_ratio', 0),
        'max_drawdown': strategy_only.get('max_drawdown', 0),
        'total_days': strategy_only.get('total_days', 0),
        'positive_days': strategy_only.get('positive_days', 0)
    }
    
    guards_metrics = {
        'total_return': strategy_guards.get('total_return', 0),
        'annualized_return': strategy_guards.get('annualized_return', 0),
        'volatility': strategy_guards.get('volatility', 0),
        'sharpe_ratio': strategy_guards.get('sharpe_ratio', 0),
        'max_drawdown': strategy_guards.get('max_drawdown', 0),
        'total_days': strategy_guards.get('total_days', 0),
        'positive_days': strategy_guards.get('positive_days', 0)
    }
    
    print("PERFORMANCE COMPARISON:")
    print("-" * 60)
    print(f"{'Metric':<20} {'Strategy-Only':<15} {'Strategy+Guards':<15} {'Delta':<15}")
    print("-" * 60)
    
    # Calculate deltas
    delta_total_ret = guards_metrics['total_return'] - strat_metrics['total_return']
    delta_ann_ret = guards_metrics['annualized_return'] - strat_metrics['annualized_return']
    delta_vol = guards_metrics['volatility'] - strat_metrics['volatility']
    delta_sharpe = guards_metrics['sharpe_ratio'] - strat_metrics['sharpe_ratio']
    delta_maxdd = guards_metrics['max_drawdown'] - strat_metrics['max_drawdown']
    
    print(f"{'Total Return':<20} {strat_metrics['total_return']:<15.2%} {guards_metrics['total_return']:<15.2%} {delta_total_ret:<15.2%}")
    print(f"{'Ann. Return':<20} {strat_metrics['annualized_return']:<15.2%} {guards_metrics['annualized_return']:<15.2%} {delta_ann_ret:<15.2%}")
    print(f"{'Volatility':<20} {strat_metrics['volatility']:<15.2%} {guards_metrics['volatility']:<15.2%} {delta_vol:<15.2%}")
    print(f"{'Sharpe Ratio':<20} {strat_metrics['sharpe_ratio']:<15.3f} {guards_metrics['sharpe_ratio']:<15.3f} {delta_sharpe:<15.3f}")
    print(f"{'Max Drawdown':<20} {strat_metrics['max_drawdown']:<15.2%} {guards_metrics['max_drawdown']:<15.2%} {delta_maxdd:<15.2%}")
    print(f"{'Trading Days':<20} {strat_metrics['total_days']:<15} {guards_metrics['total_days']:<15} {guards_metrics['total_days'] - strat_metrics['total_days']:<15}")
    print(f"{'Positive Days':<20} {strat_metrics['positive_days']:<15} {guards_metrics['positive_days']:<15} {guards_metrics['positive_days'] - strat_metrics['positive_days']:<15}")
    print()
    
    # Acceptance criteria analysis
    print("ACCEPTANCE CRITERIA ANALYSIS:")
    print("-" * 60)
    
    # Sharpe-parity criteria
    sharpe_delta_ok = abs(delta_sharpe) <= 0.10
    vol_delta_ok = abs(delta_vol) <= 0.02  # 2 percentage points
    ret_delta_ok = abs(delta_ann_ret) <= 0.05  # 5 percentage points
    
    print(f"Sharpe Delta <= 0.10:     {'PASS' if sharpe_delta_ok else 'FAIL'} ({delta_sharpe:.3f})")
    print(f"Vol Delta <= 2pp:         {'PASS' if vol_delta_ok else 'FAIL'} ({delta_vol:.2%})")
    print(f"Ret Delta <= 5pp:        {'PASS' if ret_delta_ok else 'FAIL'} ({delta_ann_ret:.2%})")
    print()
    
    # Guardrail impact analysis
    print("GUARDRAIL IMPACT ANALYSIS:")
    print("-" * 60)
    
    # Check if guardrails are non-binding (similar performance)
    non_binding = sharpe_delta_ok and vol_delta_ok and ret_delta_ok
    
    if non_binding:
        print("PASS: Guardrails are non-binding on green days")
        print("Strategy+Guards maintains parity with Strategy-only")
    else:
        print("FAIL: Guardrails are impacting performance")
        print("Strategy+Guards shows material deviation from Strategy-only")
    
    print()
    
    # Overall assessment
    print("OVERALL ASSESSMENT:")
    print("-" * 60)
    
    if non_binding:
        print("PASS: A/B TEST PASSED")
        print("Guardrails achieve Sharpe-parity with protection")
        print("System ready for production deployment")
    else:
        print("FAIL: A/B TEST FAILED")
        print("Guardrails need recalibration")
        print("Consider adjusting guardrail parameters")
    
    print()
    
    # Recommendations
    print("RECOMMENDATIONS:")
    print("-" * 60)
    
    if non_binding:
        print("- Proceed with guardrail integration")
        print("- Deploy to production with monitoring")
        print("- Monitor guardrail decision distribution")
        print("- Track guardrail cost impact")
    else:
        if not sharpe_delta_ok:
            print("- Adjust guardrail sensitivity")
            print("- Review breadth state thresholds")
        if not vol_delta_ok:
            print("- Calibrate volatility targeting")
            print("- Check gross scaling parameters")
        if not ret_delta_ok:
            print("- Review signal filtering")
            print("- Check position sizing logic")
    
    return {
        'overall_pass': non_binding,
        'strategy_metrics': strat_metrics,
        'guards_metrics': guards_metrics,
        'deltas': {
            'total_return': delta_total_ret,
            'annualized_return': delta_ann_ret,
            'volatility': delta_vol,
            'sharpe_ratio': delta_sharpe,
            'max_drawdown': delta_maxdd
        },
        'acceptance_criteria': {
            'sharpe_delta_ok': sharpe_delta_ok,
            'vol_delta_ok': vol_delta_ok,
            'ret_delta_ok': ret_delta_ok
        }
    }

def main():
    parser = argparse.ArgumentParser(description='Run Comprehensive A/B Test Analysis')
    parser.add_argument('--strategy-file', help='Specific strategy-only results file')
    parser.add_argument('--guards-file', help='Specific strategy+guards results file')
    args = parser.parse_args()
    
    try:
        if args.strategy_file and args.guards_file:
            # Load specific files
            with open(args.strategy_file, 'r') as f:
                strategy_only = json.load(f)
            with open(args.guards_file, 'r') as f:
                strategy_guards = json.load(f)
            strategy_file = args.strategy_file
            guards_file = args.guards_file
        else:
            # Load latest results
            strategy_only, strategy_guards, strategy_file, guards_file = load_results_files()
        
        # Analyze A/B test
        analysis = analyze_ab_test(strategy_only, strategy_guards, strategy_file, guards_file)
        
        # Save analysis results
        output_file = f"results/ab_test_comparison_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        with open(output_file, 'w') as f:
            json.dump(analysis, f, indent=2, default=str)
        
        print(f"Analysis saved to: {output_file}")
        
    except Exception as e:
        print(f"Error: {e}")
        return 1
    
    return 0

if __name__ == "__main__":
    exit(main())


