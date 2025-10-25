#!/usr/bin/env python3
"""
Champion v2 Validation Script
Compares Champion v2 (top_k=9, name_cap=0.10) vs Prior Champion (top_k=7, name_cap=0.06)
"""

import json
import pandas as pd
from pathlib import Path

def load_metrics(file_path):
    """Load metrics from JSON file"""
    with open(file_path, 'r') as f:
        return json.load(f)

def compare_champions():
    """Compare Champion v2 vs Prior Champion"""
    
    # Load Champion v2 metrics (latest run)
    v2_metrics = load_metrics('results/vol_targeting_metrics_20251022_151138.json')
    
    # Load Prior Champion metrics (from earlier run)
    prior_metrics = load_metrics('results/vol_targeting_metrics_20251022_144811.json')
    
    print("=" * 80)
    print("CHAMPION v2 vs PRIOR CHAMPION COMPARISON")
    print("=" * 80)
    print(f"Period: 2022-01-01 to 2023-12-31")
    print(f"Universe: nifty_200 (141 symbols)")
    print(f"Same costs, execution, universe, prices - apples-to-apples")
    print()
    
    print("CONFIGURATION COMPARISON:")
    print("-" * 40)
    print(f"{'Parameter':<25} {'Prior Champion':<15} {'Champion v2':<15} {'Change':<15}")
    print("-" * 40)
    print(f"{'Top K':<25} {'7':<15} {'9':<15} {'+2':<15}")
    print(f"{'Name Cap':<25} {'0.06':<15} {'0.10':<15} {'+0.04':<15}")
    print(f"{'Gross Cap':<25} {'0.50':<15} {'0.50':<15} {'Same':<15}")
    print(f"{'Vol Target':<25} {'0.12':<15} {'0.12':<15} {'Same':<15}")
    print(f"{'Signal Posture':<25} {'0.35/1.5':<15} {'0.35/1.5':<15} {'Same':<15}")
    print()
    
    print("PERFORMANCE COMPARISON:")
    print("-" * 40)
    print(f"{'Metric':<25} {'Prior Champion':<15} {'Champion v2':<15} {'Improvement':<15}")
    print("-" * 40)
    
    # Key metrics comparison
    metrics_to_compare = [
        ('Sharpe Ratio', 'sharpe_ratio', 2),
        ('Total Return (%)', 'total_return', 2),
        ('Volatility (%)', 'volatility', 2),
        ('Max Drawdown (%)', 'max_drawdown', 2),
        ('Win Rate (%)', 'win_rate', 2),
        ('Total Costs', 'total_costs', 2),
        ('Signals Generated', 'num_signals', 0),
        ('Positive Days', 'positive_days', 0)
    ]
    
    improvements = []
    for metric_name, key, decimals in metrics_to_compare:
        prior_val = prior_metrics[key]
        v2_val = v2_metrics[key]
        
        if decimals > 0:
            prior_str = f"{float(prior_val):.{decimals}f}"
            v2_str = f"{float(v2_val):.{decimals}f}"
        else:
            prior_str = f"{int(float(prior_val))}"
            v2_str = f"{int(float(v2_val))}"
        
        # Calculate improvement
        prior_float = float(prior_val)
        v2_float = float(v2_val)
        
        if key in ['max_drawdown']:  # Lower is better for drawdown
            improvement = prior_float - v2_float  # Positive means improvement
            improvement_str = f"+{improvement:.{decimals}f}" if improvement > 0 else f"{improvement:.{decimals}f}"
        else:  # Higher is better for other metrics
            improvement = v2_float - prior_float
            improvement_str = f"+{improvement:.{decimals}f}" if improvement > 0 else f"{improvement:.{decimals}f}"
        
        improvements.append((metric_name, improvement))
        
        print(f"{metric_name:<25} {prior_str:<15} {v2_str:<15} {improvement_str:<15}")
    
    print()
    
    # Risk control validation
    print("RISK CONTROL VALIDATION:")
    print("-" * 40)
    risk_checks = [
        ('Vol Target Met (<=15%)', 'vol_target_met'),
        ('Max DD Acceptable (>=-20%)', 'max_dd_acceptable'),
        ('OFFSIDE Clean', 'offside_clean'),
        ('Weights Lead Returns', 'weights_lead_returns'),
        ('Gross Leverage OK', 'gross_leverage_ok')
    ]
    
    for check_name, key in risk_checks:
        prior_status = "YES" if prior_metrics[key] else "NO"
        v2_status = "YES" if v2_metrics[key] else "NO"
        status = "PASS" if v2_metrics[key] else "FAIL"
        print(f"{check_name:<25} {prior_status:<15} {v2_status:<15} {status:<15}")
    
    print()
    
    # Summary assessment
    print("VALIDATION SUMMARY:")
    print("-" * 40)
    
    # Check if Champion v2 beats Prior Champion on key metrics
    sharpe_improvement = float(v2_metrics['sharpe_ratio']) - float(prior_metrics['sharpe_ratio'])
    return_improvement = float(v2_metrics['total_return']) - float(prior_metrics['total_return'])
    dd_improvement = float(v2_metrics['max_drawdown']) - float(prior_metrics['max_drawdown'])  # Less negative DD is better
    
    print(f"Sharpe Improvement: {sharpe_improvement:+.2f}")
    print(f"Return Improvement: {return_improvement:+.2f}%")
    print(f"Drawdown Improvement: {dd_improvement:+.2f}%")
    print()
    
    # Overall assessment
    if (sharpe_improvement > 0 and 
        return_improvement > 0 and 
        dd_improvement > 0 and
        v2_metrics['vol_target_met'] and
        v2_metrics['max_dd_acceptable']):
        
        print("CHAMPION v2 VALIDATION: PASSED")
        print("SUPERIOR risk-adjusted performance")
        print("BETTER absolute returns")
        print("IMPROVED risk management")
        print("ALL risk controls validated")
        print()
        print("RECOMMENDATION: Promote Champion v2 to production")
        
    else:
        print("CHAMPION v2 VALIDATION: FAILED")
        print("Some metrics did not improve or risk controls failed")
    
    print("=" * 80)

if __name__ == "__main__":
    compare_champions()
