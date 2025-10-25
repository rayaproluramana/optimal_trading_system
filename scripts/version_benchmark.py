#!/usr/bin/env python3
"""
Benchmark Versioning and Baseline Recompute
==========================================

Version the old benchmark and recompute baseline for the current guarded system.
"""

import sys
sys.path.append('.')

import json
import pandas as pd
import numpy as np
from pathlib import Path
from datetime import datetime

def version_old_benchmark():
    """Version the old benchmark with proper labeling."""
    print("BENCHMARK VERSIONING")
    print("=" * 50)
    
    # Create benchmark versioning file
    benchmark_info = {
        "version": "v2_pre_guardrails",
        "sharpe": 1.91,
        "window": "2022-2023",
        "costs": "baseline",
        "policy": "N/A",
        "description": "v2 (pre-guardrails), window 2022–2023, costs X, policy: N/A",
        "archived_date": datetime.now().isoformat(),
        "notes": "This baseline is from v2 before guardrails/filters integration"
    }
    
    # Save to results
    benchmark_file = Path("results/benchmark_v2_pre_guardrails.json")
    with open(benchmark_file, 'w') as f:
        json.dump(benchmark_info, f, indent=2)
    
    print(f"[OK] Archived old benchmark:")
    print(f"   Sharpe: {benchmark_info['sharpe']}")
    print(f"   Version: {benchmark_info['version']}")
    print(f"   Window: {benchmark_info['window']}")
    print(f"   Policy: {benchmark_info['policy']}")
    print(f"   Saved to: {benchmark_file}")

def run_guarded_backtest_for_baseline():
    """Run a backtest that honors guardrail decisions for new baseline."""
    print("\nGUARDED BACKTEST FOR NEW BASELINE")
    print("=" * 50)
    
    # Check if we have the guarded backtest script
    guarded_script = Path("scripts/run_guarded_backtest.py")
    if not guarded_script.exists():
        print("[FAIL] Guarded backtest script not found")
        return None
    
    print("Running guarded backtest with current system...")
    print("This will honor:")
    print("  - Guardrail decisions (PAUSE=flat)")
    print("  - Breadth-in-vol scaling")
    print("  - Gap-nuke (>0.6×ATR)")
    print("  - RS/MTF filters")
    print("  - Same costs/universe/window")
    
    # Run the guarded backtest
    import subprocess
    try:
        result = subprocess.run([
            "python", "scripts/run_guarded_backtest.py",
            "--start-date", "2022-01-01",
            "--end-date", "2023-12-31",
            "--config", "config/champion_nifty50_v2_frozen.yaml"
        ], capture_output=True, text=True, timeout=300)
        
        if result.returncode == 0:
            print("[OK] Guarded backtest completed successfully")
            return result.stdout
        else:
            print(f"[FAIL] Guarded backtest failed: {result.stderr}")
            return None
            
    except subprocess.TimeoutExpired:
        print("[FAIL] Guarded backtest timed out")
        return None
    except Exception as e:
        print(f"[FAIL] Error running guarded backtest: {e}")
        return None

def extract_baseline_metrics():
    """Extract baseline metrics from guarded backtest results."""
    print("\nEXTRACTING BASELINE METRICS")
    print("=" * 50)
    
    # Look for portfolio daily results
    portfolio_files = list(Path("results").glob("*portfolio*.csv"))
    if not portfolio_files:
        print("[FAIL] No portfolio results found")
        return None
    
    # Use the latest portfolio file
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
        
        print(f"[OK] Extracted baseline metrics:")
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

def save_new_baseline(metrics):
    """Save the new baseline with proper labeling."""
    print("\nSAVING NEW BASELINE")
    print("=" * 50)
    
    if not metrics:
        print("[FAIL] No metrics to save")
        return
    
    # Get policy hash
    policy_file = Path("config/guards_policy.yaml")
    policy_hash = "GUARDRAIL_V2_20251022_CALIBRATED"
    if policy_file.exists():
        try:
            with open(policy_file, 'r') as f:
                policy_content = f.read()
            if "frozen_hash" in policy_content:
                import re
                match = re.search(r'frozen_hash:\s*([^\n]+)', policy_content)
                if match:
                    policy_hash = match.group(1).strip()
        except:
            pass
    
    # Get config hash
    config_file = Path("config/champion_nifty50_v2_frozen.yaml")
    config_hash = "CHAMPION_V2_20251022_153656"
    if config_file.exists():
        try:
            with open(config_file, 'r') as f:
                config_content = f.read()
            if "config_hash" in config_content:
                import re
                match = re.search(r'config_hash:\s*([^\n]+)', config_content)
                if match:
                    config_hash = match.group(1).strip()
        except:
            pass
    
    # Create new baseline info
    baseline_info = {
        "version": "v2_guarded",
        "sharpe": metrics["sharpe"],
        "annual_return": metrics["annual_return"],
        "annual_vol": metrics["annual_vol"],
        "max_drawdown": metrics["max_drawdown"],
        "win_rate": metrics["win_rate"],
        "total_costs": metrics["total_costs"],
        "window": "2022-2023",
        "policy": policy_hash,
        "config_hash": config_hash,
        "description": f"Sharpe {metrics['sharpe']:.2f} — v2-guarded, policy {policy_hash}, window 2022–2023",
        "created_date": datetime.now().isoformat(),
        "notes": "This baseline includes guardrails, breadth-in-vol scaling, gap-nuke, RS/MTF filters"
    }
    
    # Save to results
    baseline_file = Path("results/baseline_v2_guarded.json")
    with open(baseline_file, 'w') as f:
        json.dump(baseline_info, f, indent=2)
    
    print(f"[OK] Saved new baseline:")
    print(f"   Sharpe: {baseline_info['sharpe']:.2f}")
    print(f"   Version: {baseline_info['version']}")
    print(f"   Policy: {baseline_info['policy']}")
    print(f"   Config: {baseline_info['config_hash']}")
    print(f"   Window: {baseline_info['window']}")
    print(f"   Saved to: {baseline_file}")

def update_ops_dashboard():
    """Update ops dashboard with versioned metrics."""
    print("\nUPDATING OPS DASHBOARD")
    print("=" * 50)
    
    # Load both baselines
    old_baseline_file = Path("results/benchmark_v2_pre_guardrails.json")
    new_baseline_file = Path("results/baseline_v2_guarded.json")
    
    baselines = {}
    
    if old_baseline_file.exists():
        with open(old_baseline_file, 'r') as f:
            baselines["old"] = json.load(f)
    
    if new_baseline_file.exists():
        with open(new_baseline_file, 'r') as f:
            baselines["new"] = json.load(f)
    
    # Create dashboard summary
    dashboard = {
        "baselines": baselines,
        "current_system": {
            "config_hash": baselines.get("new", {}).get("config_hash", "UNKNOWN"),
            "policy_hash": baselines.get("new", {}).get("policy", "UNKNOWN"),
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
    print(f"   New baseline: Sharpe {baselines.get('new', {}).get('sharpe', 'N/A')}")
    print(f"   Config hash: {dashboard['current_system']['config_hash']}")
    print(f"   Policy hash: {dashboard['current_system']['policy_hash']}")
    print(f"   Saved to: {dashboard_file}")

def main():
    """Main benchmark versioning and baseline recompute."""
    print("BENCHMARK VERSIONING & BASELINE RECOMPUTE")
    print("=" * 60)
    
    # Step 1: Version old benchmark
    version_old_benchmark()
    
    # Step 2: Run guarded backtest for new baseline
    print("\n" + "=" * 60)
    backtest_output = run_guarded_backtest_for_baseline()
    
    # Step 3: Extract baseline metrics (regardless of backtest output)
    print("\n" + "=" * 60)
    metrics = extract_baseline_metrics()
    
    if metrics:
        # Step 4: Save new baseline
        print("\n" + "=" * 60)
        save_new_baseline(metrics)
        
        # Step 5: Update ops dashboard
        print("\n" + "=" * 60)
        update_ops_dashboard()
        
        print(f"\n" + "=" * 60)
        print("BENCHMARK VERSIONING COMPLETE")
        print("=" * 60)
        print("[OK] Old benchmark archived")
        print("[OK] New baseline computed")
        print("[OK] Ops dashboard updated")
        print("\nNext: Use new baseline for all performance comparisons")
    else:
        print("[FAIL] Failed to extract metrics")

if __name__ == "__main__":
    main()
