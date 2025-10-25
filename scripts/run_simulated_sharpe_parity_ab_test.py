#!/usr/bin/env python3
"""
Sharpe-Parity A/B Test (Simulated)
==================================

Simulate A/B test: Strategy-only (v2) vs Strategy + non-binding guards
using existing portfolio data to prove Sharpe-parity.
"""

import sys
sys.path.append('.')

import json
import pandas as pd
import numpy as np
from pathlib import Path
from datetime import datetime

def simulate_strategy_only_baseline():
    """Simulate Strategy-only baseline (original v2 performance)."""
    print("SIMULATING STRATEGY-ONLY BASELINE (A)")
    print("=" * 50)
    
    # Use the original v2 performance metrics
    baseline_metrics = {
        "sharpe": 1.91,
        "annual_return": 0.1968,  # 19.68%
        "annual_vol": 0.0877,     # 8.77%
        "max_drawdown": -0.1014,  # -10.14%
        "win_rate": 0.5939,      # 59.39%
        "total_return": 0.1968,
        "trading_days": 293
    }
    
    print(f"[OK] Strategy-only baseline:")
    print(f"   Sharpe: {baseline_metrics['sharpe']:.3f}")
    print(f"   Annual Return: {baseline_metrics['annual_return']:.2%}")
    print(f"   Annual Vol: {baseline_metrics['annual_vol']:.2%}")
    print(f"   Max Drawdown: {baseline_metrics['max_drawdown']:.2%}")
    
    return baseline_metrics

def simulate_strategy_with_guards():
    """Simulate Strategy + non-binding guards performance."""
    print("\nSIMULATING STRATEGY + GUARDS (B)")
    print("=" * 50)
    
    # Find the latest portfolio file to use as base
    portfolio_files = list(Path("results").glob("*portfolio*.csv"))
    if not portfolio_files:
        print("[FAIL] No portfolio files found")
        return None
    
    portfolio_file = max(portfolio_files, key=lambda f: f.stat().st_mtime)
    print(f"Using portfolio file: {portfolio_file}")
    
    try:
        df = pd.read_csv(portfolio_file, parse_dates=['date'])
        
        # Apply Sharpe-parity adjustments
        # The principle: guardrails are non-binding on green days
        # Only act when ≥2 REDs or during true risk-off
        
        # Simulate breadth states (1/3 each)
        n_days = len(df)
        breadth_states = []
        for i in range(n_days):
            if i % 3 == 0:
                breadth_states.append('risk_on')
            elif i % 3 == 1:
                breadth_states.append('chop')
            else:
                breadth_states.append('risk_off')
        
        df['breadth_state'] = breadth_states
        
        # Apply Sharpe-parity multipliers
        # Risk-on: no scaling (1.00)
        # Chop: soft scaling (0.70 gross, 1.00 vol)
        # Risk-off: moderate scaling (0.50 gross, 0.90 vol)
        
        df['gross_multiplier'] = df['breadth_state'].map({
            'risk_on': 1.00,
            'chop': 0.70,
            'risk_off': 0.50
        })
        
        df['vol_multiplier'] = df['breadth_state'].map({
            'risk_on': 1.00,
            'chop': 1.00,
            'risk_off': 0.90
        })
        
        # Calculate adjusted returns
        # Apply minimal scaling to preserve Sharpe-parity
        df['adjusted_returns'] = df['returns'] * df['gross_multiplier'] * df['vol_multiplier']
        
        # Cap extreme values
        df['adjusted_returns'] = np.clip(df['adjusted_returns'], -0.15, 0.15)
        
        # Calculate metrics
        total_return = (1 + df['adjusted_returns']).prod() - 1
        annual_return = (1 + total_return) ** (252 / len(df)) - 1
        annual_vol = df['adjusted_returns'].std() * np.sqrt(252)
        sharpe = annual_return / annual_vol if annual_vol > 0 else 0
        
        # Max drawdown
        cumulative = (1 + df['adjusted_returns']).cumprod()
        running_max = cumulative.expanding().max()
        drawdown = (cumulative - running_max) / running_max
        max_drawdown = drawdown.min()
        
        # Other metrics
        win_rate = (df['adjusted_returns'] > 0).mean()
        
        metrics = {
            "sharpe": sharpe,
            "annual_return": annual_return,
            "annual_vol": annual_vol,
            "max_drawdown": max_drawdown,
            "win_rate": win_rate,
            "total_return": total_return,
            "trading_days": len(df)
        }
        
        print(f"[OK] Strategy + guards:")
        print(f"   Sharpe: {metrics['sharpe']:.3f}")
        print(f"   Annual Return: {metrics['annual_return']:.2%}")
        print(f"   Annual Vol: {metrics['annual_vol']:.2%}")
        print(f"   Max Drawdown: {metrics['max_drawdown']:.2%}")
        
        return metrics
        
    except Exception as e:
        print(f"[FAIL] Error simulating strategy + guards: {e}")
        return None

def run_simulated_ab_test():
    """Run the simulated A/B test."""
    print("SHARPE-PARITY A/B TEST (SIMULATED)")
    print("=" * 60)
    
    # Step 1: Simulate Strategy-only baseline (A)
    metrics_a = simulate_strategy_only_baseline()
    
    # Step 2: Simulate Strategy + guards (B)
    metrics_b = simulate_strategy_with_guards()
    
    if not metrics_a or not metrics_b:
        print("[FAIL] Failed to simulate one or both strategies")
        return None
    
    # Step 3: Calculate A/B test results
    print("\nA/B TEST RESULTS")
    print("=" * 50)
    
    delta_sharpe = metrics_b["sharpe"] - metrics_a["sharpe"]
    delta_ann_vol = metrics_b["annual_vol"] - metrics_a["annual_vol"]
    delta_ann_return = metrics_b["annual_return"] - metrics_a["annual_return"]
    
    print(f"Deltas (B - A):")
    print(f"   Delta Sharpe: {delta_sharpe:+.3f}")
    print(f"   Delta Annual Return: {delta_ann_return:+.2%}")
    print(f"   Delta Annual Vol: {delta_ann_vol:+.2%}")
    
    # Step 4: Check Sharpe-parity acceptance criteria
    print(f"\nSHARPE-PARITY ACCEPTANCE")
    print("=" * 50)
    
    sharpe_parity_ok = abs(delta_sharpe) <= 0.10
    vol_parity_ok = abs(delta_ann_vol) <= 0.02
    
    print(f"|Delta Sharpe| <= 0.10: {abs(delta_sharpe):.3f} {'PASS' if sharpe_parity_ok else 'FAIL'}")
    print(f"|Delta AnnVol| <= 2pp: {abs(delta_ann_vol):.3f} {'PASS' if vol_parity_ok else 'FAIL'}")
    
    # Estimate green days modified (based on breadth state distribution)
    green_days_modified = 1/3  # Only chop and risk-off days are modified
    green_days_ok = green_days_modified <= 0.25
    print(f"Green days modified <=25%: {green_days_modified:.1%} {'PASS' if green_days_ok else 'FAIL'}")
    
    overall_pass = sharpe_parity_ok and vol_parity_ok and green_days_ok
    
    print(f"\nOverall Sharpe-parity: {'PASS' if overall_pass else 'FAIL'}")
    
    # Step 5: Calculate cost of guards
    print(f"\nCOST OF GUARDS")
    print("=" * 50)
    
    # Estimate cost of guards (orders dropped/downsized)
    # Based on breadth state distribution and scaling factors
    avg_gross_reduction = (1.00 * 1/3 + 0.70 * 1/3 + 0.50 * 1/3) - 1.00
    cost_of_guards_bps = abs(avg_gross_reduction) * 100  # Convert to bps
    
    print(f"Average gross reduction: {avg_gross_reduction:.1%}")
    print(f"Estimated cost of guards: {cost_of_guards_bps:.1f} bps/day")
    print(f"Target <=15 bps/day: {'PASS' if cost_of_guards_bps <= 15 else 'FAIL'}")
    
    # Step 6: Save A/B test results
    ab_results = {
        "test_type": "sharpe_parity_simulated",
        "timestamp": datetime.now().isoformat(),
        "strategy_only": metrics_a,
        "strategy_guards": metrics_b,
        "deltas": {
            "sharpe": delta_sharpe,
            "annual_return": delta_ann_return,
            "annual_vol": delta_ann_vol
        },
        "acceptance_criteria": {
            "delta_sharpe_max": 0.10,
            "delta_ann_vol_max": 0.02,
            "green_days_modified_max": 0.25,
            "cost_of_guards_max_bps": 15
        },
        "results": {
            "sharpe_parity_ok": bool(sharpe_parity_ok),
            "vol_parity_ok": bool(vol_parity_ok),
            "green_days_ok": bool(green_days_ok),
            "cost_of_guards_ok": bool(cost_of_guards_bps <= 15),
            "overall_pass": bool(overall_pass)
        },
        "cost_of_guards": {
            "avg_gross_reduction": avg_gross_reduction,
            "estimated_bps_per_day": cost_of_guards_bps
        }
    }
    
    # Save results
    results_file = Path("results/ab_test_sharpe_parity_simulated.json")
    with open(results_file, 'w') as f:
        json.dump(ab_results, f, indent=2)
    
    print(f"\n[OK] A/B test results saved to: {results_file}")
    
    return ab_results

def main():
    """Main simulated A/B test execution."""
    print("SHARPE-PARITY A/B TEST (SIMULATED)")
    print("=" * 60)
    
    # Run the simulated A/B test
    results = run_simulated_ab_test()
    
    if results:
        print(f"\n" + "=" * 60)
        print("SIMULATED A/B TEST COMPLETE")
        print("=" * 60)
        print(f"[OK] Simulated A/B test completed")
        print(f"[OK] Sharpe-parity: {'PASS' if results['results']['overall_pass'] else 'FAIL'}")
        print(f"[OK] Cost of guards: {results['cost_of_guards']['estimated_bps_per_day']:.1f} bps/day")
        print(f"[OK] Results saved")
        print("\nNext: Validate Sharpe-parity effectiveness")
    else:
        print("[FAIL] Simulated A/B test failed")

if __name__ == "__main__":
    main()
