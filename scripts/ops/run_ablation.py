#!/usr/bin/env python3
"""
Ablation matrix runner for feature comparison.
Runs backtests with different feature combinations to compare performance.
"""

import argparse
import copy
import json
import os
import subprocess
import tempfile
import time
from pathlib import Path

# Feature combinations to test
ROWS = [
    {"name": "baseline", "flags": []},
    {"name": "meta", "flags": ["--meta-optimizer"]},
    {"name": "regime", "flags": ["--regime-blender"]},
    {"name": "kelly", "flags": ["--enable-kelly"]},
    {"name": "event", "flags": ["--enable-event-risk"]},
    {"name": "costaware", "flags": ["--enable-cost-aware"]},
    {"name": "meta+regime", "flags": ["--meta-optimizer", "--regime-blender"]},
    {
        "name": "all",
        "flags": [
            "--meta-optimizer",
            "--regime-blender",
            "--enable-kelly",
            "--enable-event-risk",
            "--enable-cost-aware",
        ],
    },
]


def run_one(run_wf, cfg, data, out, row):
    """Run a single backtest with given feature flags."""
    stamp = f"abl_{row['name']}_{int(time.time())}"
    cmd = [
        "python",
        run_wf,
        "best",
        "--config",
        cfg,
        "--data",
        data,
        "--out",
        out,
        "--tag",
        stamp,
        *row["flags"],
    ]
    
    print(f"Running ablation test: {row['name']}")
    print(f"Command: {' '.join(cmd)}")
    
    try:
        result = subprocess.run(cmd, check=True, capture_output=True, text=True)
        print(f"✅ {row['name']} completed successfully")
    except subprocess.CalledProcessError as e:
        print(f"❌ {row['name']} failed: {e}")
        print(f"Error output: {e.stderr}")
        return {
            "name": row["name"],
            "net_ir": None,
            "gross_ir": None,
            "max_dd": None,
            "n_days": 0,
            "slip_mean": None,
            "error": str(e),
        }
    
    # Load results
    report_path = os.path.join(out, "latest", "report.json")
    if not os.path.exists(report_path):
        print(f"⚠️ Report not found at {report_path}")
        return {
            "name": row["name"],
            "net_ir": None,
            "gross_ir": None,
            "max_dd": None,
            "n_days": 0,
            "slip_mean": None,
            "error": "Report file not found",
        }
    
    try:
        with open(report_path, "r") as f:
            rep = json.load(f)
    except Exception as e:
        print(f"⚠️ Failed to load report: {e}")
        return {
            "name": row["name"],
            "net_ir": None,
            "gross_ir": None,
            "max_dd": None,
            "n_days": 0,
            "slip_mean": None,
            "error": f"Failed to load report: {e}",
        }
    
    # Extract metrics
    pnl = rep.get("pnl", {})
    
    # Get slippage metrics (prefer recent, fallback to all-time)
    slip_metrics = rep.get("sections", {}).get("slippage", {}).get("metrics_recent", {})
    if not slip_metrics:
        slip_metrics = rep.get("sections", {}).get("slippage", {}).get("metrics", {})
    
    return {
        "name": row["name"],
        "net_ir": pnl.get("net_ir"),
        "gross_ir": pnl.get("gross_ir"),
        "max_dd": pnl.get("max_drawdown"),
        "n_days": pnl.get("n_days"),
        "slip_mean": slip_metrics.get("mean_abs_bps"),
        "net_cagr": pnl.get("net_cagr"),
        "gross_cagr": pnl.get("gross_cagr"),
        "features": row["flags"],
    }


def print_results_table(results):
    """Print results in a formatted table."""
    print("\n" + "=" * 80)
    print("ABLATION STUDY RESULTS")
    print("=" * 80)
    
    # Header
    print(f"{'Name':<15} {'Net IR':<8} {'Gross IR':<9} {'Max DD':<8} {'Days':<5} {'Slip':<6} {'Features'}")
    print("-" * 80)
    
    # Results
    for r in results:
        name = r["name"]
        net_ir = f"{r['net_ir']:.2f}" if r["net_ir"] is not None else "N/A"
        gross_ir = f"{r['gross_ir']:.2f}" if r["gross_ir"] is not None else "N/A"
        max_dd = f"{r['max_dd']:.1%}" if r["max_dd"] is not None else "N/A"
        days = str(r["n_days"]) if r["n_days"] else "0"
        slip = f"{r['slip_mean']:.1f}" if r["slip_mean"] is not None else "N/A"
        features = ", ".join(r.get("features", [])) if r.get("features") else "none"
        
        print(f"{name:<15} {net_ir:<8} {gross_ir:<9} {max_dd:<8} {days:<5} {slip:<6} {features}")
    
    print("-" * 80)
    
    # Summary statistics
    valid_results = [r for r in results if r["net_ir"] is not None]
    if valid_results:
        net_irs = [r["net_ir"] for r in valid_results]
        gross_irs = [r["gross_ir"] for r in valid_results]
        
        print(f"\nSUMMARY:")
        print(f"  Best Net IR: {max(net_irs):.2f} ({[r['name'] for r in valid_results if r['net_ir'] == max(net_irs)][0]})")
        print(f"  Best Gross IR: {max(gross_irs):.2f} ({[r['name'] for r in valid_results if r['gross_ir'] == max(gross_irs)][0]})")
        print(f"  Average Net IR: {sum(net_irs)/len(net_irs):.2f}")
        print(f"  Average Gross IR: {sum(gross_irs)/len(gross_irs):.2f}")


def main():
    parser = argparse.ArgumentParser(description="Run ablation study for feature comparison")
    parser.add_argument("--run-wf", default="cli/run_wf.py", help="Path to run_wf.py script")
    parser.add_argument("--config", required=True, help="Configuration file path")
    parser.add_argument("--data", required=True, help="Data file path")
    parser.add_argument("--out", default="outputs", help="Output directory")
    parser.add_argument("--rows", nargs="+", help="Specific rows to run (by name)")
    parser.add_argument("--json-only", action="store_true", help="Output JSON only")
    
    args = parser.parse_args()
    
    # Filter rows if specific ones requested
    rows_to_run = ROWS
    if args.rows:
        rows_to_run = [r for r in ROWS if r["name"] in args.rows]
        if not rows_to_run:
            print(f"Error: No matching rows found for {args.rows}")
            return 1
    
    print(f"Running ablation study with {len(rows_to_run)} configurations...")
    print(f"Config: {args.config}")
    print(f"Data: {args.data}")
    print(f"Output: {args.out}")
    
    # Ensure output directory exists
    os.makedirs(args.out, exist_ok=True)
    
    # Run all configurations
    results = []
    for row in rows_to_run:
        result = run_one(args.run_wf, args.config, args.data, args.out, row)
        results.append(result)
        time.sleep(1)  # Brief pause between runs
    
    # Output results
    if args.json_only:
        print(json.dumps(results, indent=2))
    else:
        print_results_table(results)
        
        # Also save JSON
        output_file = os.path.join(args.out, "ablation_results.json")
        with open(output_file, "w") as f:
            json.dump(results, f, indent=2)
        print(f"\nResults saved to: {output_file}")
    
    return 0


if __name__ == "__main__":
    exit(main())

