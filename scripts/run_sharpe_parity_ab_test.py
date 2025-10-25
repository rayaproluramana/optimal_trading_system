#!/usr/bin/env python3
"""
Sharpe-Parity A/B Test
======================

Run A/B test: Strategy-only (v2) vs Strategy + non-binding guards
to prove we didn't dent Sharpe.
"""

import sys
sys.path.append('.')

import json
import pandas as pd
import numpy as np
from pathlib import Path
from datetime import datetime
import subprocess

def run_strategy_only_backtest():
    """Run Strategy-only backtest (v2 without guards)."""
    print("RUNNING STRATEGY-ONLY BACKTEST (A)")
    print("=" * 50)
    
    # Use a clean v2 config without guardrails
    config_file = "config/champion_nifty50_v2_frozen.yaml"
    
    try:
        # Run the backtest
        result = subprocess.run([
            "python", "scripts/run_clean_backtest.py",
            "--config", config_file,
            "--start-date", "2022-01-01",
            "--end-date", "2023-12-31"
        ], capture_output=True, text=True)
        
        if result.returncode == 0:
            print("[OK] Strategy-only backtest completed")
            return True
        else:
            print(f"[FAIL] Strategy-only backtest failed: {result.stderr}")
            return False
            
    except Exception as e:
        print(f"[FAIL] Error running strategy-only backtest: {e}")
        return False

def run_strategy_with_guards_backtest():
    """Run Strategy + non-binding guards backtest (B)."""
    print("\nRUNNING STRATEGY + GUARDS BACKTEST (B)")
    print("=" * 50)
    
    # Use the Sharpe-parity config with guards
    config_file = "config/champion_v2_institutional.yaml"
    
    try:
        # Run the guarded backtest
        result = subprocess.run([
            "python", "scripts/run_guarded_backtest.py",
            "--config", config_file,
            "--start-date", "2022-01-01",
            "--end-date", "2023-12-31"
        ], capture_output=True, text=True)
        
        if result.returncode == 0:
            print("[OK] Strategy + guards backtest completed")
            return True
        else:
            print(f"[FAIL] Strategy + guards backtest failed: {result.stderr}")
            return False
            
    except Exception as e:
        print(f"[FAIL] Error running strategy + guards backtest: {e}")
        return False

def extract_metrics_from_portfolio(portfolio_file):
    """Extract metrics from a portfolio file."""
    try:
        df = pd.read_csv(portfolio_file, parse_dates=['date'])
        
        # Calculate metrics
        total_return = df['cumulative_returns'].iloc[-1]
        annual_return = (1 + total_return) ** (252 / len(df)) - 1
        annual_vol = df['returns'].std() * np.sqrt(252)
        sharpe = annual_return / annual_vol if annual_vol > 0 else 0
        
        # Max drawdown
        cumulative = (1 + df['returns']).cumprod()
        running_max = cumulative.expanding().max()
        drawdown = (cumulative - running_max) / running_max
        max_drawdown = drawdown.min()
        
        # Other metrics
        win_rate = (df['returns'] > 0).mean()
        
        return {
            "sharpe": sharpe,
            "annual_return": annual_return,
            "annual_vol": annual_vol,
            "max_drawdown": max_drawdown,
            "win_rate": win_rate,
            "total_return": total_return,
            "trading_days": len(df)
        }
        
    except Exception as e:
        print(f"[FAIL] Error extracting metrics from {portfolio_file}: {e}")
        return None

def run_ab_test():
    """Run the A/B test."""
    print("SHARPE-PARITY A/B TEST")
    print("=" * 60)
    
    # Step 1: Run Strategy-only backtest (A)
    strategy_only_success = run_strategy_only_backtest()
    
    # Step 2: Run Strategy + guards backtest (B)
    strategy_guards_success = run_strategy_with_guards_backtest()
    
    if not strategy_only_success or not strategy_guards_success:
        print("[FAIL] One or both backtests failed")
        return None
    
    # Step 3: Extract metrics from both
    print("\nEXTRACTING METRICS")
    print("=" * 50)
    
    # Find latest portfolio files
    portfolio_files = list(Path("results").glob("*portfolio*.csv"))
    if len(portfolio_files) < 2:
        print("[FAIL] Need at least 2 portfolio files for A/B test")
        return None
    
    # Sort by modification time and take the latest two
    portfolio_files.sort(key=lambda f: f.stat().st_mtime, reverse=True)
    
    # Assume the latest is Strategy + guards, second latest is Strategy-only
    strategy_guards_file = portfolio_files[0]
    strategy_only_file = portfolio_files[1]
    
    print(f"Strategy-only file: {strategy_only_file}")
    print(f"Strategy + guards file: {strategy_guards_file}")
    
    # Extract metrics
    metrics_a = extract_metrics_from_portfolio(strategy_only_file)
    metrics_b = extract_metrics_from_portfolio(strategy_guards_file)
    
    if not metrics_a or not metrics_b:
        print("[FAIL] Failed to extract metrics from one or both files")
        return None
    
    # Step 4: Calculate A/B test results
    print("\nA/B TEST RESULTS")
    print("=" * 50)
    
    delta_sharpe = metrics_b["sharpe"] - metrics_a["sharpe"]
    delta_ann_vol = metrics_b["annual_vol"] - metrics_a["annual_vol"]
    delta_ann_return = metrics_b["annual_return"] - metrics_a["annual_return"]
    
    print(f"Strategy-only (A):")
    print(f"   Sharpe: {metrics_a['sharpe']:.3f}")
    print(f"   Annual Return: {metrics_a['annual_return']:.2%}")
    print(f"   Annual Vol: {metrics_a['annual_vol']:.2%}")
    print(f"   Max Drawdown: {metrics_a['max_drawdown']:.2%}")
    
    print(f"\nStrategy + guards (B):")
    print(f"   Sharpe: {metrics_b['sharpe']:.3f}")
    print(f"   Annual Return: {metrics_b['annual_return']:.2%}")
    print(f"   Annual Vol: {metrics_b['annual_vol']:.2%}")
    print(f"   Max Drawdown: {metrics_b['max_drawdown']:.2%}")
    
    print(f"\nDeltas (B - A):")
    print(f"   Delta Sharpe: {delta_sharpe:+.3f}")
    print(f"   Delta Annual Return: {delta_ann_return:+.2%}")
    print(f"   Delta Annual Vol: {delta_ann_vol:+.2%}")
    
    # Step 5: Check Sharpe-parity acceptance criteria
    print(f"\nSHARPE-PARITY ACCEPTANCE")
    print("=" * 50)
    
    sharpe_parity_ok = abs(delta_sharpe) <= 0.10
    vol_parity_ok = abs(delta_ann_vol) <= 0.02
    
    print(f"|Delta Sharpe| ≤ 0.10: {abs(delta_sharpe):.3f} {'✓' if sharpe_parity_ok else '✗'}")
    print(f"|Delta AnnVol| ≤ 2pp: {abs(delta_ann_vol):.3f} {'✓' if vol_parity_ok else '✗'}")
    
    # Note: We can't easily measure green days modified without guardrail decision logs
    print(f"Green days modified ≤25%: [Need guardrail decision logs]")
    
    overall_pass = sharpe_parity_ok and vol_parity_ok
    
    print(f"\nOverall Sharpe-parity: {'PASS' if overall_pass else 'FAIL'}")
    
    # Step 6: Save A/B test results
    ab_results = {
        "test_type": "sharpe_parity",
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
            "green_days_modified_max": 0.25
        },
        "results": {
            "sharpe_parity_ok": sharpe_parity_ok,
            "vol_parity_ok": vol_parity_ok,
            "overall_pass": overall_pass
        }
    }
    
    # Save results
    results_file = Path("results/ab_test_sharpe_parity.json")
    with open(results_file, 'w') as f:
        json.dump(ab_results, f, indent=2)
    
    print(f"\n[OK] A/B test results saved to: {results_file}")
    
    return ab_results

def main():
    """Main A/B test execution."""
    print("SHARPE-PARITY A/B TEST EXECUTION")
    print("=" * 60)
    
    # Run the A/B test
    results = run_ab_test()
    
    if results:
        print(f"\n" + "=" * 60)
        print("A/B TEST COMPLETE")
        print("=" * 60)
        print(f"[OK] A/B test completed")
        print(f"[OK] Sharpe-parity: {'PASS' if results['results']['overall_pass'] else 'FAIL'}")
        print(f"[OK] Results saved")
        print("\nNext: Validate Sharpe-parity effectiveness")
    else:
        print("[FAIL] A/B test failed")

if __name__ == "__main__":
    main()


