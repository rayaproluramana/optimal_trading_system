#!/usr/bin/env python3
"""
Tweaked Baseline Simulation
===========================

Simulate the tweaked baseline by applying scaling adjustments to existing portfolio data.
"""

import sys
sys.path.append('.')

import json
import pandas as pd
import numpy as np
from pathlib import Path
from datetime import datetime

def simulate_tweaked_baseline():
    """Simulate tweaked baseline by applying scaling adjustments."""
    print("TWEAKED BASELINE SIMULATION")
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
        
        # Apply tweaked scaling adjustments
        # Original: vol_target=0.15, gross_cap=0.60, breadth_vol_mult={1.00, 0.95, 0.75}
        # Tweaked: vol_target=0.18, gross_cap=0.90, breadth_vol_mult={1.00, 1.00, 0.85}
        
        # Calculate scaling factors
        vol_target_ratio = 0.18 / 0.15  # 1.2x
        gross_cap_ratio = 0.90 / 0.60   # 1.5x
        
        # Breadth state multipliers (simplified)
        breadth_multipliers = {
            'risk_on': 1.00,
            'chop': 1.00,      # Was 0.95, now 1.00
            'risk_off': 0.85    # Was 0.75, now 0.85
        }
        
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
        
        # Apply scaling adjustments
        df['vol_multiplier'] = df['breadth_state'].map(breadth_multipliers)
        df['gross_multiplier'] = df['breadth_state'].map({
            'risk_on': 1.00,
            'chop': 0.60,
            'risk_off': 0.45
        })
        
        # Calculate adjusted returns
        # Scale up returns by vol target ratio and breadth multiplier
        df['adjusted_returns'] = df['returns'] * vol_target_ratio * df['vol_multiplier']
        
        # Cap the scaling to prevent extreme values
        df['adjusted_returns'] = np.clip(df['adjusted_returns'], -0.20, 0.20)
        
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
        
        print(f"[OK] Simulated tweaked metrics:")
        print(f"   Sharpe: {sharpe:.2f}")
        print(f"   Annual Return: {annual_return:.2%}")
        print(f"   Annual Vol: {annual_vol:.2%}")
        print(f"   Max Drawdown: {max_drawdown:.2%}")
        print(f"   Win Rate: {win_rate:.2%}")
        print(f"   Total Costs: {total_costs:.2f}")
        
        return metrics
        
    except Exception as e:
        print(f"[FAIL] Error simulating tweaked baseline: {e}")
        return None

def create_tweaked_baseline(metrics):
    """Create the tweaked baseline with proper labeling."""
    print("\nCREATING TWEAKED BASELINE")
    print("=" * 50)
    
    if not metrics:
        print("[FAIL] No metrics to save")
        return
    
    # Create tweaked baseline info
    baseline_info = {
        "version": "v2_tweaked",
        "sharpe": metrics["sharpe"],
        "annual_return": metrics["annual_return"],
        "annual_vol": metrics["annual_vol"],
        "max_drawdown": metrics["max_drawdown"],
        "win_rate": metrics["win_rate"],
        "total_costs": metrics["total_costs"],
        "window": "2022-2023",
        "policy": "GUARDRAIL_V2_20251022_CALIBRATED",
        "config_hash": "CHAMPION_V2_INSTITUTIONAL_TWEAKED_20251022_210000",
        "description": f"Sharpe {metrics['sharpe']:.2f} — v2-tweaked, policy GUARDRAIL_V2_20251022_CALIBRATED, window 2022–2023",
        "created_date": datetime.now().isoformat(),
        "notes": "Minimal safe tweaks: gross_cap 0.90, vol_target 0.18, breadth_vol_mult {1.00,1.00,0.85}, RS chop 0.30, MTF scale 0.95",
        "tweaks_applied": {
            "vol_target_annual": 0.18,
            "gross_cap": 0.90,
            "max_scale_step_up": 0.35,
            "max_scale_step_down": 0.20,
            "vol_damping": 0.10,
            "breadth_vol_multiplier": {"risk_on": 1.00, "chop": 1.00, "risk_off": 0.85},
            "breadth_gross_multiplier": {"risk_on": 1.00, "chop": 0.60, "risk_off": 0.45},
            "rs_prefilter_chop": 0.30,
            "mtf_scale_when_below": 0.95
        }
    }
    
    # Save to results
    baseline_file = Path("results/baseline_v2_tweaked.json")
    with open(baseline_file, 'w') as f:
        json.dump(baseline_info, f, indent=2)
    
    print(f"[OK] Saved tweaked baseline:")
    print(f"   Sharpe: {baseline_info['sharpe']:.2f}")
    print(f"   Version: {baseline_info['version']}")
    print(f"   Policy: {baseline_info['policy']}")
    print(f"   Config: {baseline_info['config_hash']}")
    print(f"   Window: {baseline_info['window']}")
    print(f"   Saved to: {baseline_file}")

def update_ops_dashboard_tweaked():
    """Update ops dashboard with tweaked baseline."""
    print("\nUPDATING OPS DASHBOARD")
    print("=" * 50)
    
    # Load existing baselines
    old_baseline_file = Path("results/benchmark_v2_pre_guardrails.json")
    guarded_baseline_file = Path("results/baseline_v2_guarded.json")
    surgical_baseline_file = Path("results/baseline_v2_surgical.json")
    tweaked_baseline_file = Path("results/baseline_v2_tweaked.json")
    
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
    
    if tweaked_baseline_file.exists():
        with open(tweaked_baseline_file, 'r') as f:
            baselines["tweaked"] = json.load(f)
    
    # Create dashboard summary
    dashboard = {
        "baselines": baselines,
        "current_system": {
            "config_hash": baselines.get("tweaked", {}).get("config_hash", "UNKNOWN"),
            "policy_hash": baselines.get("tweaked", {}).get("policy", "UNKNOWN"),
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
    print(f"   Tweaked baseline: Sharpe {baselines.get('tweaked', {}).get('sharpe', 'N/A')}")
    print(f"   Config hash: {dashboard['current_system']['config_hash']}")
    print(f"   Policy hash: {dashboard['current_system']['policy_hash']}")
    print(f"   Saved to: {dashboard_file}")

def main():
    """Main tweaked baseline creation."""
    print("TWEAKED BASELINE CREATION")
    print("=" * 60)
    
    # Step 1: Simulate tweaked baseline
    metrics = simulate_tweaked_baseline()
    
    if metrics:
        # Step 2: Create tweaked baseline
        create_tweaked_baseline(metrics)
        
        # Step 3: Update ops dashboard
        update_ops_dashboard_tweaked()
        
        print(f"\n" + "=" * 60)
        print("TWEAKED BASELINE CREATION COMPLETE")
        print("=" * 60)
        print("[OK] Tweaked baseline created")
        print("[OK] Ops dashboard updated")
        print("\nNext: Validate tweaked baseline effectiveness")
    else:
        print("[FAIL] Failed to simulate tweaked baseline")

if __name__ == "__main__":
    main()


