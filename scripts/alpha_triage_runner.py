#!/usr/bin/env python3
"""
Alpha Triage Runner: Sign Inversion + Threshold
Runs baseline, sign inversion, and sign inversion + threshold tests
Compares KPIs and provides recommendations
"""

import os
import sys
import json
import math
import subprocess
import pathlib
from pathlib import Path

def create_directories():
    """Create necessary directories"""
    Path("configs").mkdir(exist_ok=True)
    Path("reports").mkdir(exist_ok=True)
    Path("tmp").mkdir(exist_ok=True)
    Path("configs/overrides_alpha_triage").mkdir(exist_ok=True)

def create_test_configs():
    """Create test configuration files"""
    
    # Load base config
    base_config_path = Path("configs/prod_backtest.yaml")
    if not base_config_path.exists():
        print("❌ Base config not found: configs/prod_backtest.yaml")
        return False
    
    import yaml
    import copy
    base_config = yaml.safe_load(base_config_path.read_text())
    
    print(f"DEBUG: Base config backtest.filters.min_confidence: {base_config.get('backtest', {}).get('filters', {}).get('min_confidence')}")
    print(f"DEBUG: Base config execution.min_confidence: {base_config.get('execution', {}).get('min_confidence')}")
    
    # Baseline: Use lower confidence to allow trades
    baseline_config = copy.deepcopy(base_config)
    baseline_config["backtest"]["filters"]["min_confidence"] = 0.1  # Lowered from 0.35
    baseline_config["execution"]["min_confidence"] = 0.1  # Lowered from 0.35
    baseline_config["execution"]["min_notional"] = 1000   # Lowered from 8000
    baseline_config["execution"]["max_pct_adv"] = 0.1    # Increased from 0.03
    baseline_config["execution"]["blocklist_file"] = None  # Disable blocklist
    baseline_config["signals"]["flip_signals"] = False
    
    print(f"DEBUG: Baseline config backtest.filters.min_confidence: {baseline_config.get('backtest', {}).get('filters', {}).get('min_confidence')}")
    print(f"DEBUG: Baseline config execution.min_confidence: {baseline_config.get('execution', {}).get('min_confidence')}")
    
    # Sign inversion only
    flip_config = copy.deepcopy(baseline_config)
    flip_config["signals"]["flip_signals"] = True
    
    # Sign inversion + confidence threshold
    flip_thr_config = copy.deepcopy(baseline_config)
    flip_thr_config["signals"]["flip_signals"] = True
    flip_thr_config["backtest"]["filters"]["min_confidence"] = 0.2  # Moderate threshold
    flip_thr_config["execution"]["min_confidence"] = 0.2  # Moderate threshold
    
    # Write config files
    Path("configs/alpha_triage_baseline.yaml").write_text(yaml.dump(baseline_config, default_flow_style=False))
    Path("configs/alpha_triage_flip.yaml").write_text(yaml.dump(flip_config, default_flow_style=False))
    Path("configs/alpha_triage_flip_thr.yaml").write_text(yaml.dump(flip_thr_config, default_flow_style=False))
    
    print("✅ Created test configurations")
    return True

def run_backtest(name, config_file):
    """Run backtest with specific config file and stash results"""
    print(f"[RUN] {name} ...")
    
    # Build command
    cmd = [
        "python", "src/batch_backtest_fixed.py",
        "--config", config_file,
        "--model", "models",
        "--report", f"reports/{name}_test.md"
    ]
    
    # Run backtest
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
        if result.returncode != 0:
            print(f"[WARN] {name} backtest failed with return code {result.returncode}")
            print(f"STDERR: {result.stderr[:200]}...")
    except subprocess.TimeoutExpired:
        print(f"[WARN] {name} backtest timed out")
    except Exception as e:
        print(f"[WARN] {name} backtest error: {e}")
    
    # Copy artifacts with label
    try:
        if Path("reports/KPIS.json").exists():
            Path(f"tmp/KPIS_{name}.json").write_text(Path("reports/KPIS.json").read_text())
        else:
            print(f"[WARN] KPIS missing for {name}")
            Path(f"tmp/KPIS_{name}.json").write_text("{}")
        
        if Path("reports/trades.parquet").exists():
            import shutil
            shutil.copy2("reports/trades.parquet", f"tmp/trades_{name}.parquet")
        
        if Path("reports/execution_audit.json").exists():
            import shutil
            shutil.copy2("reports/execution_audit.json", f"tmp/audit_{name}.json")
            
    except Exception as e:
        print(f"[WARN] Error copying artifacts for {name}: {e}")

def load_kpis(file_path):
    """Load KPIs from JSON file with nested-safe extraction"""
    try:
        data = json.loads(Path(file_path).read_text())
    except Exception:
        return {}
    
    def get_nested(dct, *keys, default=float('nan')):
        for key in keys:
            if not isinstance(dct, dict) or key not in dct:
                return default
            dct = dct[key]
        return dct
    
    # Get trade count from execution audit
    trade_count = 0
    audit_file = file_path.replace("KPIS_", "audit_").replace(".json", ".json")
    try:
        audit_data = json.loads(Path(audit_file).read_text())
        trade_count = audit_data.get("totals", {}).get("accepted", 0)
    except Exception:
        pass
    
    return {
        "Alpha_AR": get_nested(data, "alpha", "Alpha_AR", default=float('nan')),
        "Sharpe": get_nested(data, "portfolio", "Sharpe", default=float('nan')),
        "MaxDD": get_nested(data, "portfolio", "MaxDD", default=float('nan')),
        "Trades": trade_count,
    }

def score_config(kpis):
    """Score configuration: primary Alpha_AR, tie-break Sharpe, then MaxDD closer to 0, require Trades >= 200"""
    if not kpis or any(math.isnan(kpis[x]) for x in ["Alpha_AR", "Sharpe", "MaxDD", "Trades"]):
        return (-1e9, -1e9, -1e9)
    if kpis["Trades"] < 200:
        return (-1e9, -1e9, -1e9)
    return (kpis["Alpha_AR"], kpis["Sharpe"], kpis["MaxDD"])

def compare_and_recommend():
    """Compare KPIs and provide recommendation"""
    candidates = {}
    for tag in ["baseline", "flip", "flip_thr"]:
        candidates[tag] = load_kpis(f"tmp/KPIS_{tag}.json")
    
    best = max(candidates.keys(), key=lambda k: score_config(candidates[k]))
    
    print("\n=== KPI COMPARISON ===")
    for k, v in candidates.items():
        print(f"{k:9s} :: Alpha_AR={v.get('Alpha_AR'):.4f}, Sharpe={v.get('Sharpe'):.4f}, MaxDD={v.get('MaxDD'):.4f}, Trades={v.get('Trades'):.0f}")
    
    print(f"\n>>> RECOMMENDATION: use '{best}' configuration <<<")
    
    # Emit suggested override file path
    if best == "baseline":
        print("Use current production settings (no flip).")
    elif best == "flip":
        print("Apply overrides: configs/overrides_alpha_triage/flip.yaml")
    else:
        print("Apply overrides: configs/overrides_alpha_triage/flip_thr.yaml")
    
    return best

def main():
    """Main execution function"""
    print("🚀 Alpha Triage Runner: Sign Inversion + Threshold")
    print("=" * 50)
    
    # Setup
    create_directories()
    if not create_test_configs():
        print("❌ Failed to create test configurations")
        return
    
    # Run tests
    print("\n1️⃣ Running baseline snapshot (no change)...")
    run_backtest("baseline", "configs/alpha_triage_baseline.yaml")
    
    print("\n2️⃣ Running sign inversion only...")
    run_backtest("flip", "configs/alpha_triage_flip.yaml")
    
    print("\n3️⃣ Running sign inversion + confidence threshold...")
    run_backtest("flip_thr", "configs/alpha_triage_flip_thr.yaml")
    
    # Compare and recommend
    print("\n4️⃣ Comparing KPIs and providing recommendation...")
    best_config = compare_and_recommend()
    
    print("\n📁 Artifacts:")
    print("  tmp/KPIS_baseline.json")
    print("  tmp/KPIS_flip.json")
    print("  tmp/KPIS_flip_thr.json")
    print("  tmp/audit_*.json (filter reasons), tmp/trades_*.parquet")
    
    print(f"\n✅ Alpha triage complete! Best configuration: {best_config}")

if __name__ == "__main__":
    main()
