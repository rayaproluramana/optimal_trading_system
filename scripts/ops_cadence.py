#!/usr/bin/env python3
"""
Ops cadence script - Daily, Weekly, Monthly operations for the lock + lift system.
"""

import subprocess
import sys
import pathlib
from datetime import datetime, timedelta


def run_command(cmd, description):
    """Run a command and handle errors."""
    print(f"\n{'=' * 60}")
    print(f"RUNNING: {description}")
    print(f"COMMAND: {cmd}")
    print(f"{'=' * 60}")

    try:
        result = subprocess.run(cmd, shell=True, check=True, capture_output=True, text=True)
        print("SUCCESS:")
        print(result.stdout)
        if result.stderr:
            print("STDERR:")
            print(result.stderr)
        return True
    except subprocess.CalledProcessError as e:
        print(f"FAILED: {e}")
        print("STDOUT:", e.stdout)
        print("STDERR:", e.stderr)
        return False


def daily_ops():
    """Daily operations - best run + KPIs + gates."""
    print("DAILY OPS - Q2 Baseline Run")
    print(f"Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")

    # Run best configuration
    cmd1 = "python -m cli.run_wf best --results-csv outputs/analytics/daily_best.csv"
    success1 = run_command(cmd1, "Daily Q2 baseline run")

    if not success1:
        print("❌ Daily run failed - check logs")
        return False

    # Check KPIs and gates
    cmd2 = "python scripts/diagnostics/kpi_batch_from_csv.py outputs/analytics/daily_best.csv --latest 1 --gates --require-pass"
    success2 = run_command(cmd2, "KPI and gates check")

    if not success2:
        print("❌ Gates failed - investigate")
        return False

    # Rolling trend analysis
    cmd3 = "python scripts/diagnostics/rolling_trend.py outputs/analytics/daily_best.csv"
    run_command(cmd3, "Rolling trend analysis")

    print("✅ Daily ops completed successfully")
    return True


def weekly_ops():
    """Weekly operations - sweep weak quarters + A/B testing."""
    print("WEEKLY OPS - Weak Quarter Sweep & A/B Testing")
    print(f"Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")

    # Run weak quarter sweep
    cmd1 = "bash scripts/sweep_weak_quarters.sh"
    success1 = run_command(cmd1, "Weak quarter sweep")

    if not success1:
        print("❌ Weak quarter sweep failed")
        return False

    # Analyze sweep results
    cmd2 = "python scripts/diagnostics/kpi_batch_from_csv.py outputs/analytics/sweep_weak.csv --sort-by p@k --gates"
    run_command(cmd2, "Sweep results analysis")

    print("✅ Weekly ops completed - review sweep results for A/B candidates")
    return True


def monthly_ops():
    """Monthly operations - capacity stress + investor summary."""
    print("MONTHLY OPS - Capacity Stress & Investor Summary")
    print(f"Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")

    # Capacity stress test
    print("\nRunning capacity stress test...")
    cost_scales = [0.8, 1.0, 1.2, 1.5, 2.0]

    for scale in cost_scales:
        cmd = f"python -m cli.run_wf best --set backtest.costs.scale={scale} --results-csv outputs/analytics/capacity_stress.csv"
        run_command(cmd, f"Capacity test - scale {scale}")

    # Analyze capacity results
    cmd_analysis = "python scripts/diagnostics/kpi_batch_from_csv.py outputs/analytics/capacity_stress.csv --gates"
    run_command(cmd_analysis, "Capacity stress analysis")

    # Generate investor summary
    print("\nGenerating investor summary...")
    print("Check outputs/analytics/daily_best.csv for latest investor_summary data")

    print("✅ Monthly ops completed")
    return True


def promote_candidate(q2_report, weak_report, candidate_overlay):
    """Promote a candidate if it passes rules."""
    print("PROMOTION CHECK")
    print(f"Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")

    cmd = f"python scripts/promote_if_rules.py --q2-report {q2_report} --weak-report {weak_report} --candidate-overlay {candidate_overlay}"
    success = run_command(cmd, "Promotion rules check")

    if success:
        print("✅ Candidate promoted successfully")
    else:
        print("❌ Candidate failed promotion rules")

    return success


def main():
    """Main ops cadence dispatcher."""
    if len(sys.argv) < 2:
        print("Usage:")
        print("  python scripts/ops_cadence.py daily")
        print("  python scripts/ops_cadence.py weekly")
        print("  python scripts/ops_cadence.py monthly")
        print(
            "  python scripts/ops_cadence.py promote <q2_report> <weak_report> <candidate_overlay>"
        )
        sys.exit(1)

    operation = sys.argv[1].lower()

    if operation == "daily":
        daily_ops()
    elif operation == "weekly":
        weekly_ops()
    elif operation == "monthly":
        monthly_ops()
    elif operation == "promote":
        if len(sys.argv) < 5:
            print(
                "Usage: python scripts/ops_cadence.py promote <q2_report> <weak_report> <candidate_overlay>"
            )
            sys.exit(1)
        promote_candidate(sys.argv[2], sys.argv[3], sys.argv[4])
    else:
        print(f"Unknown operation: {operation}")
        sys.exit(1)


if __name__ == "__main__":
    main()
