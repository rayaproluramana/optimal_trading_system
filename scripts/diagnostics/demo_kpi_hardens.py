#!/usr/bin/env python3
"""
Example script demonstrating all KPI micro-hardens.
Shows CI-friendly exit codes, filtering, enrichment, and provenance.
"""

import subprocess
import sys
import tempfile
import json
from pathlib import Path


def run_command(cmd, description):
    """Run a command and return success status."""
    print(f"\n🔧 {description}")
    print(f"Command: {cmd}")

    result = subprocess.run(cmd, shell=True, capture_output=True, text=True)

    if result.returncode == 0:
        print("✅ Success")
        if result.stdout:
            print("Output:", result.stdout.strip())
    elif result.returncode == 2:
        print("⚠️  Gate check failed (expected for demo)")
        if result.stderr:
            print("Error:", result.stderr.strip())
    else:
        print("❌ Failed")
        if result.stderr:
            print("Error:", result.stderr.strip())

    return result.returncode


def create_demo_csv():
    """Create a demo CSV with sample data."""
    demo_data = [
        {
            "ts": "2024-01-15 10:00:00",
            "label": "h5_rD_tr365",
            "ic": "0.0523",
            "ir": "0.847",
            "hit_rate": "0.62",
            "turnover": "0.45",
            "coverage": "0.78",
            "gross": "1250.0",
            "net": "1180.0",
            "max_drawdown": "-0.089",
            "run_dir": "outputs/backtests/demo1",
            "report": "outputs/backtests/demo1/report.json",
            "lineage": "outputs/backtests/demo1/lineage_stamp.json",
            "horizon": "5",
            "rebalance": "D",
            "train_span": "365D",
            "universe_n": "300",
            "n_days": "180",
            "start": "2023-01-01",
            "end": "2023-06-30",
            "schema_version": "1",
            "git_sha": "abc12345",
            "seed": "42",
        },
        {
            "ts": "2024-01-15 11:00:00",
            "label": "h10_rW-FRI_tr730",
            "ic": "0.0487",
            "ir": "0.723",
            "hit_rate": "0.58",
            "turnover": "0.32",
            "coverage": "0.82",
            "gross": "980.0",
            "net": "920.0",
            "max_drawdown": "-0.067",
            "run_dir": "outputs/backtests/demo2",
            "report": "outputs/backtests/demo2/report.json",
            "lineage": "outputs/backtests/demo2/lineage_stamp.json",
            "horizon": "10",
            "rebalance": "W-FRI",
            "train_span": "730D",
            "universe_n": "300",
            "n_days": "180",
            "start": "2023-01-01",
            "end": "2023-06-30",
            "schema_version": "1",
            "git_sha": "abc12345",
            "seed": "42",
        },
    ]

    # Create demo report files
    demo_report = {
        "ic": 0.0523,
        "ir": 0.847,
        "hit_rate": 0.62,
        "turnover": 0.45,
        "coverage": 0.78,
        "pnl": {"gross": 1250.0, "net": 1180.0},
        "precision": {"precision_at_10%": 0.634},
        "exposures": {"max_drawdown": -0.089, "beta": 0.23},
        "enb": 12.4,
        "slippage": {"summary": {"mean_bps": 2.1, "p90_bps": 8.5, "p99_bps": 18.2}},
        "regime_metrics": {
            "0": {"ic": 0.048, "ir": 0.72, "n_samples": 45},
            "1": {"ic": 0.055, "ir": 0.89, "n_samples": 78},
        },
        "sector_precision": {
            "TECH": {"precision_at_10%": 0.68, "ic": 0.061, "n_samples": 35},
            "FIN": {"precision_at_10%": 0.59, "ic": 0.048, "n_samples": 28},
        },
        "gates": {"overall_pass": True, "performance": {"ir_acceptable": True}},
        "ensemble": {"weights": {"lgbm": 0.45, "xgb": 0.35, "rf": 0.20}},
        "explainability": {"top_features": ["momentum_5d", "mean_reversion_20d", "volatility_30d"]},
        "n_days": 180,
        "start": "2023-01-01",
        "end": "2023-06-30",
    }

    # Write demo files
    demo_csv = Path("outputs/analytics/demo_runs.csv")
    demo_csv.parent.mkdir(parents=True, exist_ok=True)

    import csv

    with demo_csv.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=demo_data[0].keys())
        writer.writeheader()
        writer.writerows(demo_data)

    # Create demo report files
    for i, data in enumerate(demo_data, 1):
        report_path = Path(data["report"])
        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_text(json.dumps(demo_report, indent=2))

    print(f"✅ Created demo CSV: {demo_csv}")
    return str(demo_csv)


def main():
    """Demonstrate all KPI micro-hardens."""
    print("🚀 KPI Micro-Hardens Demo")
    print("=" * 50)

    # Create demo data
    demo_csv = create_demo_csv()

    # 1) Basic analysis
    run_command(
        f"python scripts/diagnostics/kpi_batch_from_csv.py {demo_csv} --top 2 --gates",
        "Basic analysis with gates",
    )

    # 2) CI-friendly exit codes
    run_command(
        f"python scripts/diagnostics/kpi_batch_from_csv.py {demo_csv} --latest 1 --require-pass",
        "CI-friendly gate check (will pass)",
    )

    # 3) Time filtering
    run_command(
        f"python scripts/diagnostics/kpi_batch_from_csv.py {demo_csv} --since 2023-06-01 --top 1",
        "Time filtering (since June 2023)",
    )

    # 4) Label filtering
    run_command(
        f"python scripts/diagnostics/kpi_batch_from_csv.py {demo_csv} --label-like h5 --gates",
        "Label filtering (horizon=5 only)",
    )

    # 5) A/B comparison
    run_command(
        f"python scripts/diagnostics/kpi_batch_from_csv.py {demo_csv} --compare",
        "A/B comparison (last two runs)",
    )

    # 6) Single report analysis
    demo_report = "outputs/backtests/demo1/report.json"
    if Path(demo_report).exists():
        run_command(
            f"python scripts/diagnostics/kpi_from_report.py {demo_report}",
            "Single report KPI extraction",
        )

    print("\n" + "=" * 50)
    print("🎉 Demo complete! All micro-hardens demonstrated.")
    print("\n📋 Ready-to-run examples:")
    print("1. Baseline: python -m cli.run_wf best --results-csv outputs/analytics/nse_runs.csv")
    print(
        "2. Analysis: python scripts/diagnostics/kpi_batch_from_csv.py outputs/analytics/nse_runs.csv --latest 1 --gates --require-pass"
    )
    print(
        "3. A/B Test: python scripts/diagnostics/kpi_batch_from_csv.py outputs/analytics/ab.csv --compare --require-pass"
    )
    print(
        "4. Weekly: python scripts/diagnostics/kpi_batch_from_csv.py outputs/analytics/weekly_best.csv --since 2025-01-01 --top 5 --gates"
    )


if __name__ == "__main__":
    main()
