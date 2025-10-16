#!/usr/bin/env python3
"""
Test bad weather configuration on Q1 2024 to see if stabilizers help.
"""

import subprocess
import sys
from pathlib import Path


def run_bad_weather_test():
    """Run Q1 2024 with bad weather stabilizers."""
    print("Testing Bad Weather Configuration on Q1 2024...")
    print("=" * 60)

    # Run with bad weather overlay
    cmd = [
        "python",
        "-m",
        "cli.run_wf",
        "backtest",
        "wf",
        "--config",
        "configs/presets/nse_equities.yaml",
        "--overlay",
        "overrides/bad_weather.yaml",
        "--set",
        "backtest.start_date=2024-01-01",
        "--set",
        "backtest.end_date=2024-03-31",
        "--set",
        "backtest.walkforward.train_span=180D",
        "--set",
        "backtest.walkforward.test_span=90D",
        "--set",
        "backtest.walkforward.step=30D",
        "--set",
        "backtest.walkforward.embargo=5D",
        "--set",
        "targets.horizons=[5]",
        "--set",
        "backtest.rebalance=D",
        "--results-csv",
        "outputs/analytics/bad_weather_q1.csv",
    ]

    print("Command:", " ".join(cmd))
    print()

    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=300)

        if result.returncode == 0:
            print("✅ Bad weather test completed successfully!")
            print("\nResults:")
            print(result.stdout)

            # Analyze results
            analyze_results()

        else:
            print("❌ Bad weather test failed!")
            print("Error:", result.stderr)
            return False

    except subprocess.TimeoutExpired:
        print("⏰ Test timed out after 5 minutes")
        return False
    except Exception as e:
        print(f"❌ Error running test: {e}")
        return False

    return True


def analyze_results():
    """Analyze the bad weather results."""
    csv_file = Path("outputs/analytics/bad_weather_q1.csv")

    if not csv_file.exists():
        print("❌ Results CSV not found")
        return

    print("\n" + "=" * 60)
    print("BAD WEATHER ANALYSIS")
    print("=" * 60)

    # Run KPI analysis
    try:
        result = subprocess.run(
            [
                "python",
                "scripts/diagnostics/kpi_batch_from_csv.py",
                str(csv_file),
                "--gates",
                "--compare",
            ],
            capture_output=True,
            text=True,
        )

        if result.returncode == 0:
            print(result.stdout)
        else:
            print("Error analyzing results:", result.stderr)

    except Exception as e:
        print(f"Error running analysis: {e}")


def compare_with_baseline():
    """Compare bad weather results with baseline Q1."""
    print("\n" + "=" * 60)
    print("BASELINE vs BAD WEATHER COMPARISON")
    print("=" * 60)

    baseline_csv = Path("outputs/analytics/q1_q2_comparison.csv")
    bad_weather_csv = Path("outputs/analytics/bad_weather_q1.csv")

    if not baseline_csv.exists() or not bad_weather_csv.exists():
        print("❌ Missing CSV files for comparison")
        return

    try:
        # Run comparison
        result = subprocess.run(
            [
                "python",
                "scripts/diagnostics/kpi_batch_from_csv.py",
                str(bad_weather_csv),
                "--compare",
            ],
            capture_output=True,
            text=True,
        )

        if result.returncode == 0:
            print("Bad Weather Results:")
            print(result.stdout)
        else:
            print("Error in comparison:", result.stderr)

    except Exception as e:
        print(f"Error running comparison: {e}")


def main():
    """Main function."""
    print("🌧️  BAD WEATHER STABILIZER TEST")
    print("Testing stabilizers on Q1 2024 (challenging quarter)")
    print()

    # Check if required files exist
    required_files = ["configs/presets/nse_equities.yaml", "overrides/bad_weather.yaml"]

    for file_path in required_files:
        if not Path(file_path).exists():
            print(f"❌ Required file not found: {file_path}")
            return

    # Run the test
    success = run_bad_weather_test()

    if success:
        compare_with_baseline()

        print("\n" + "=" * 60)
        print("SUMMARY")
        print("=" * 60)
        print("✅ Bad weather configuration tested successfully")
        print("📊 Check outputs/analytics/bad_weather_q1.csv for results")
        print("🔍 Use KPI scripts to analyze performance vs baseline")
        print("\nKey stabilizers applied:")
        print("  • Higher regime shrinkage (tau=400)")
        print("  • Stronger smoothing (5 days)")
        print("  • Tighter risk limits")
        print("  • Cost-aware scoring")
        print("  • Calibration enabled")
        print("  • Higher IC threshold")
    else:
        print("\n❌ Test failed - check configuration and try again")


if __name__ == "__main__":
    main()
