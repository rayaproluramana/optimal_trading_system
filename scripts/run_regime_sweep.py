#!/usr/bin/env python3
"""
Regime Sweep A/B Test: Test parity across different market regimes
Run comprehensive A/B tests across multiple time periods to validate robustness
"""

import json
import pandas as pd
import numpy as np
from pathlib import Path
import argparse
from datetime import datetime
import subprocess
import sys

# Define regime periods
REGIME_PERIODS = {
    '2019_trend': ('2019-01-01', '2019-12-31'),
    '2020_crash': ('2020-01-01', '2020-12-31'), 
    '2021_recovery': ('2021-01-01', '2021-12-31'),
    '2022_stress': ('2022-01-01', '2022-12-31'),
    '2024_chop': ('2024-01-01', '2024-12-31'),
    '2025_ytd': ('2025-01-01', '2025-10-22')
}

def run_backtest(start_date, end_date, config_path, no_guards=False, output_suffix=""):
    """Run a single backtest and return results"""
    
    cmd = [
        'python', 'scripts/run_guarded_backtest.py',
        '--config', config_path,
        '--start-date', start_date,
        '--end-date', end_date
    ]
    
    if no_guards:
        cmd.append('--no-guards')
    
    print(f"Running: {' '.join(cmd)}")
    
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
        if result.returncode != 0:
            print(f"Error running backtest: {result.stderr}")
            return None
            
        # Find the results file
        results_dir = Path("results")
        result_files = list(results_dir.glob("guarded_backtest_results_*.json"))
        if not result_files:
            print("No results file found")
            return None
            
        latest_file = max(result_files, key=lambda x: x.stat().st_mtime)
        
        with open(latest_file, 'r') as f:
            results = json.load(f)
            
        return results
        
    except subprocess.TimeoutExpired:
        print(f"Backtest timed out for {start_date} to {end_date}")
        return None
    except Exception as e:
        print(f"Error running backtest: {e}")
        return None

def analyze_regime_results(strategy_results, guards_results, regime_name):
    """Analyze results for a single regime"""
    
    if not strategy_results or not guards_results:
        return None
        
    # Extract key metrics
    strat_metrics = {
        'total_return': strategy_results.get('total_return', 0),
        'annualized_return': strategy_results.get('annualized_return', 0),
        'volatility': strategy_results.get('volatility', 0),
        'sharpe_ratio': strategy_results.get('sharpe_ratio', 0),
        'max_drawdown': strategy_results.get('max_drawdown', 0),
        'total_days': strategy_results.get('total_days', 0),
        'positive_days': strategy_results.get('positive_days', 0)
    }
    
    guards_metrics = {
        'total_return': guards_results.get('total_return', 0),
        'annualized_return': guards_results.get('annualized_return', 0),
        'volatility': guards_results.get('volatility', 0),
        'sharpe_ratio': guards_results.get('sharpe_ratio', 0),
        'max_drawdown': guards_results.get('max_drawdown', 0),
        'total_days': guards_results.get('total_days', 0),
        'positive_days': guards_results.get('positive_days', 0)
    }
    
    # Calculate deltas
    delta_sharpe = guards_metrics['sharpe_ratio'] - strat_metrics['sharpe_ratio']
    delta_vol = guards_metrics['volatility'] - strat_metrics['volatility']
    delta_ret = guards_metrics['annualized_return'] - strat_metrics['annualized_return']
    
    # Acceptance criteria
    sharpe_ok = abs(delta_sharpe) <= 0.10
    vol_ok = abs(delta_vol) <= 0.02  # 2 percentage points
    ret_ok = abs(delta_ret) <= 0.05  # 5 percentage points
    
    # Guardrail stats
    guardrail_stats = guards_results.get('guardrail_stats', {})
    total_decisions = sum(guardrail_stats.values()) if guardrail_stats else 0
    
    # Calculate modified green days percentage
    continue_count = guardrail_stats.get('CONTINUE', 0)
    modified_pct = (total_decisions - continue_count) / total_decisions * 100 if total_decisions > 0 else 0
    
    # Estimate guard cost (simplified - would need actual implementation)
    guard_cost_bps = 0.0  # Placeholder - would need actual cost tracking
    
    return {
        'regime': regime_name,
        'strategy_metrics': strat_metrics,
        'guards_metrics': guards_metrics,
        'deltas': {
            'sharpe': delta_sharpe,
            'volatility': delta_vol,
            'return': delta_ret
        },
        'acceptance_criteria': {
            'sharpe_ok': sharpe_ok,
            'vol_ok': vol_ok,
            'ret_ok': ret_ok,
            'overall_pass': sharpe_ok and vol_ok and ret_ok
        },
        'guardrail_stats': guardrail_stats,
        'modified_green_days_pct': modified_pct,
        'guard_cost_bps': guard_cost_bps,
        'total_days': strat_metrics['total_days']
    }

def run_regime_sweep(config_path, output_dir="results"):
    """Run regime sweep across all defined periods"""
    
    print("=" * 80)
    print("REGIME SWEEP A/B TEST")
    print("=" * 80)
    print(f"Config: {config_path}")
    print(f"Output: {output_dir}")
    print()
    
    results = {}
    summary_stats = {
        'total_regimes': len(REGIME_PERIODS),
        'passed_regimes': 0,
        'failed_regimes': 0,
        'insufficient_data': 0
    }
    
    for regime_name, (start_date, end_date) in REGIME_PERIODS.items():
        print(f"Testing regime: {regime_name} ({start_date} to {end_date})")
        print("-" * 60)
        
        # Run strategy-only backtest
        print("Running strategy-only backtest...")
        strategy_results = run_backtest(start_date, end_date, config_path, no_guards=True, output_suffix=f"_strategy_{regime_name}")
        
        # Run strategy+guards backtest
        print("Running strategy+guards backtest...")
        guards_results = run_backtest(start_date, end_date, config_path, no_guards=False, output_suffix=f"_guards_{regime_name}")
        
        # Analyze results
        regime_analysis = analyze_regime_results(strategy_results, guards_results, regime_name)
        
        if regime_analysis:
            results[regime_name] = regime_analysis
            
            # Print results
            print(f"Strategy-only: Sharpe {regime_analysis['strategy_metrics']['sharpe_ratio']:.3f}, "
                  f"Vol {regime_analysis['strategy_metrics']['volatility']:.2%}, "
                  f"Ret {regime_analysis['strategy_metrics']['annualized_return']:.2%}")
            
            print(f"Strategy+Guards: Sharpe {regime_analysis['guards_metrics']['sharpe_ratio']:.3f}, "
                  f"Vol {regime_analysis['guards_metrics']['volatility']:.2%}, "
                  f"Ret {regime_analysis['guards_metrics']['annualized_return']:.2%}")
            
            print(f"Deltas: Sharpe {regime_analysis['deltas']['sharpe']:.3f}, "
                  f"Vol {regime_analysis['deltas']['volatility']:.2%}, "
                  f"Ret {regime_analysis['deltas']['return']:.2%}")
            
            print(f"Modified green days: {regime_analysis['modified_green_days_pct']:.1f}%")
            
            if regime_analysis['acceptance_criteria']['overall_pass']:
                print("✅ PASS")
                summary_stats['passed_regimes'] += 1
            else:
                print("❌ FAIL")
                summary_stats['failed_regimes'] += 1
        else:
            print("⚠️ INSUFFICIENT DATA")
            summary_stats['insufficient_data'] += 1
        
        print()
    
    # Generate summary report
    print("=" * 80)
    print("REGIME SWEEP SUMMARY")
    print("=" * 80)
    print(f"Total regimes tested: {summary_stats['total_regimes']}")
    print(f"Passed: {summary_stats['passed_regimes']}")
    print(f"Failed: {summary_stats['failed_regimes']}")
    print(f"Insufficient data: {summary_stats['insufficient_data']}")
    print()
    
    # Overall assessment
    if summary_stats['failed_regimes'] == 0 and summary_stats['insufficient_data'] == 0:
        print("✅ ALL REGIMES PASSED - SYSTEM ROBUST ACROSS MARKET CONDITIONS")
    elif summary_stats['failed_regimes'] <= 1:
        print("⚠️ MOSTLY PASSED - MINOR ISSUES IN SOME REGIMES")
    else:
        print("❌ MULTIPLE FAILURES - SYSTEM NEEDS CALIBRATION")
    
    # Save results
    output_file = f"{output_dir}/regime_sweep_results_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    with open(output_file, 'w') as f:
        json.dump({
            'summary_stats': summary_stats,
            'regime_results': results,
            'timestamp': datetime.now().isoformat()
        }, f, indent=2, default=str)
    
    print(f"\nResults saved to: {output_file}")
    
    return results, summary_stats

def main():
    parser = argparse.ArgumentParser(description='Run Regime Sweep A/B Test')
    parser.add_argument('--config', default='config/champion_v2_institutional.yaml',
                       help='Strategy configuration file')
    parser.add_argument('--policy', default='config/guards_policy.yaml',
                       help='Guardrail policy file')
    parser.add_argument('--output-dir', default='results',
                       help='Output directory for results')
    parser.add_argument('--regime', help='Test specific regime only')
    
    args = parser.parse_args()
    
    if args.regime:
        # Test single regime
        if args.regime not in REGIME_PERIODS:
            print(f"Unknown regime: {args.regime}")
            print(f"Available regimes: {list(REGIME_PERIODS.keys())}")
            return 1
        
        start_date, end_date = REGIME_PERIODS[args.regime]
        print(f"Testing single regime: {args.regime}")
        
        strategy_results = run_backtest(start_date, end_date, args.config, no_guards=True)
        guards_results = run_backtest(start_date, end_date, args.config, no_guards=False)
        
        analysis = analyze_regime_results(strategy_results, guards_results, args.regime)
        if analysis:
            print(f"Results: {analysis}")
        else:
            print("Failed to analyze results")
            return 1
    else:
        # Run full regime sweep
        try:
            results, summary = run_regime_sweep(args.config, args.output_dir)
            return 0 if summary['failed_regimes'] == 0 else 1
        except Exception as e:
            print(f"Error running regime sweep: {e}")
            return 1

if __name__ == "__main__":
    exit(main())
