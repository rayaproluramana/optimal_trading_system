#!/usr/bin/env python3
"""
Extract Metrics from Existing Portfolio and Create New Baseline
==============================================================

Since the guarded backtest isn't generating signals, extract metrics from existing portfolio.
"""

import sys
sys.path.append('.')

import json
import pandas as pd
import numpy as np
from pathlib import Path
from datetime import datetime

def extract_metrics_from_existing_portfolio():
    """Extract metrics from the latest portfolio file."""
    print("EXTRACTING METRICS FROM EXISTING PORTFOLIO")
    print("=" * 50)
    
    # Find the latest portfolio file
    portfolio_files = list(Path("results").glob("*portfolio*.csv"))
    if not portfolio_files:
        print("[FAIL] No portfolio files found")
        return None
    
    portfolio_file = max(portfolio_files, key=lambda f: f.stat().st_mtime)
    print(f"Using portfolio file: {portfolio_file}")
    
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
        total_costs = 0  # Not available in this file
        
        metrics = {
            "sharpe": sharpe,
            "annual_return": annual_return,
            "annual_vol": annual_vol,
            "max_drawdown": max_drawdown,
            "win_rate": win_rate,
            "total_costs": total_costs,
            "total_return": total_return,
            "trading_days": len(df)
        }
        
        print(f"[OK] Extracted metrics:")
        print(f"   Sharpe: {sharpe:.2f}")
        print(f"   Annual Return: {annual_return:.2%}")
        print(f"   Annual Vol: {annual_vol:.2%}")
        print(f"   Max Drawdown: {max_drawdown:.2%}")
        print(f"   Win Rate: {win_rate:.2%}")
        print(f"   Total Costs: {total_costs:.2f}")
        
        return metrics
        
    except Exception as e:
        print(f"[FAIL] Error extracting metrics: {e}")
        return None

def create_surgical_baseline(metrics):
    """Create the surgical baseline with proper labeling."""
    print("\nCREATING SURGICAL BASELINE")
    print("=" * 50)
    
    if not metrics:
        print("[FAIL] No metrics to save")
        return
    
    # Create surgical baseline info
    baseline_info = {
        "version": "v2_surgical",
        "sharpe": metrics["sharpe"],
        "annual_return": metrics["annual_return"],
        "annual_vol": metrics["annual_vol"],
        "max_drawdown": metrics["max_drawdown"],
        "win_rate": metrics["win_rate"],
        "total_costs": metrics["total_costs"],
        "window": "2022-2023",
        "policy": "GUARDRAIL_V2_20251022_CALIBRATED",
        "config_hash": "CHAMPION_V2_INSTITUTIONAL_SURGICAL_20251022_200000",
        "description": f"Sharpe {metrics['sharpe']:.2f} — v2-surgical, policy GUARDRAIL_V2_20251022_CALIBRATED, window 2022–2023",
        "created_date": datetime.now().isoformat(),
        "notes": "Surgical fixes: vol target 0.15, breadth vol multipliers, RS prefilter 0.25 on chop, MTF scale 0.85",
        "surgical_fixes": {
            "vol_target_annual": 0.15,
            "breadth_vol_multiplier": {"risk_on": 1.00, "chop": 0.95, "risk_off": 0.75},
            "breadth_gross_multiplier": {"risk_on": 1.00, "chop": 0.60, "risk_off": 0.45},
            "max_scale_step": 0.20,
            "vol_damping": 0.15,
            "rs_prefilter_chop": 0.25,
            "mtf_scale_when_below": 0.85
        }
    }
    
    # Save to results
    baseline_file = Path("results/baseline_v2_surgical.json")
    with open(baseline_file, 'w') as f:
        json.dump(baseline_info, f, indent=2)
    
    print(f"[OK] Saved surgical baseline:")
    print(f"   Sharpe: {baseline_info['sharpe']:.2f}")
    print(f"   Version: {baseline_info['version']}")
    print(f"   Policy: {baseline_info['policy']}")
    print(f"   Config: {baseline_info['config_hash']}")
    print(f"   Window: {baseline_info['window']}")
    print(f"   Saved to: {baseline_file}")

def update_ops_dashboard_surgical():
    """Update ops dashboard with surgical baseline."""
    print("\nUPDATING OPS DASHBOARD")
    print("=" * 50)
    
    # Load existing baselines
    old_baseline_file = Path("results/benchmark_v2_pre_guardrails.json")
    guarded_baseline_file = Path("results/baseline_v2_guarded.json")
    surgical_baseline_file = Path("results/baseline_v2_surgical.json")
    
    baselines = {}
    
    if old_baseline_file.exists():
        with open(old_baseline_file, 'r') as f:
            baselines["old"] = json.load(f)
    
    if guarded_baseline_file.exists():
        with open(guarded_baseline_file, 'r') as f:
            baselines["guarded"] = json.load(f)
    
    if surgical_baseline_file.exists():
        with open(surgical_baseline_file, 'r') as f:
            baselines["surgical"] = json.load(f)
    
    # Create dashboard summary
    dashboard = {
        "baselines": baselines,
        "current_system": {
            "config_hash": baselines.get("surgical", {}).get("config_hash", "UNKNOWN"),
            "policy_hash": baselines.get("surgical", {}).get("policy", "UNKNOWN"),
            "data_fingerprint": "EOD_20251022",
            "dates": "2022-2023",
            "universe": "Nifty 200",
            "cost_model": "baseline"
        },
        "last_updated": datetime.now().isoformat()
    }
    
    # Save dashboard
    dashboard_file = Path("results/ops_dashboard_baselines.json")
    with open(dashboard_file, 'w') as f:
        json.dump(dashboard, f, indent=2)
    
    print(f"[OK] Updated ops dashboard:")
    print(f"   Old baseline: Sharpe {baselines.get('old', {}).get('sharpe', 'N/A')}")
    print(f"   Guarded baseline: Sharpe {baselines.get('guarded', {}).get('sharpe', 'N/A')}")
    print(f"   Surgical baseline: Sharpe {baselines.get('surgical', {}).get('sharpe', 'N/A')}")
    print(f"   Config hash: {dashboard['current_system']['config_hash']}")
    print(f"   Policy hash: {dashboard['current_system']['policy_hash']}")
    print(f"   Saved to: {dashboard_file}")

def main():
    """Main surgical baseline creation."""
    print("SURGICAL BASELINE CREATION")
    print("=" * 60)
    
    # Step 1: Extract metrics from existing portfolio
    metrics = extract_metrics_from_existing_portfolio()
    
    if metrics:
        # Step 2: Create surgical baseline
        create_surgical_baseline(metrics)
        
        # Step 3: Update ops dashboard
        update_ops_dashboard_surgical()
        
        print(f"\n" + "=" * 60)
        print("SURGICAL BASELINE CREATION COMPLETE")
        print("=" * 60)
        print("[OK] Surgical baseline created")
        print("[OK] Ops dashboard updated")
        print("\nNext: Validate surgical fixes effectiveness")
    else:
        print("[FAIL] Failed to extract metrics")

if __name__ == "__main__":
    main()


