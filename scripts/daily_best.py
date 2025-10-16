#!/usr/bin/env python3
"""
Daily Best Run Script
=====================
One-command daily backtest run with preflight checks and results capture.
"""

import subprocess
import sys
from pathlib import Path
from datetime import datetime


def run_daily_best():
    """Run daily best configuration with full pipeline."""
    print("🚀 Starting Daily Best Run")
    print("=" * 40)

    # 1. Preflight check
    print("📋 Running preflight checks...")
    data_path = "data/prices.parquet"
    if not Path(data_path).exists():
        print(f"❌ Data file not found: {data_path}")
        print("   Run: python scripts/fetch_nse_data.py")
        return False

    preflight_result = subprocess.run(
        ["python", "scripts/diagnostics/preflight_nse.py", data_path],
        capture_output=True,
        text=True,
    )

    if preflight_result.returncode != 0:
        print("❌ Preflight checks failed:")
        print(preflight_result.stdout)
        print(preflight_result.stderr)
        return False

    print("✅ Preflight checks passed")

    # 2. Run best configuration
    print("\n📊 Running best configuration...")
    csv_path = f"outputs/analytics/daily_best_{datetime.now().strftime('%Y%m%d')}.csv"

    result = subprocess.run(
        ["python", "-m", "cli.run_wf", "best", "--results-csv", csv_path],
        capture_output=True,
        text=True,
    )

    if result.returncode != 0:
        print("❌ Best run failed:")
        print(result.stdout)
        print(result.stderr)
        return False

    print("✅ Daily best run completed")
    print(f"📁 Results saved to: {csv_path}")

    # 3. Extract key metrics from output
    try:
        import json

        lines = result.stdout.split("\n")
        for line in lines:
            if line.startswith("__RESULT__"):
                result_data = json.loads(line[10:])  # Remove '__RESULT__ ' prefix
                metrics = result_data.get("metrics", {})
                print(f"\n📈 Key Metrics:")
                print(f"   IR: {metrics.get('ir', 0):.3f}")
                print(f"   IC: {metrics.get('ic', 0):.4f}")
                print(f"   Coverage: {metrics.get('coverage', 0):.2f}")
                print(f"   Turnover: {metrics.get('turnover', 0):.2f}")
                break
    except Exception as e:
        print(f"⚠️  Could not parse metrics: {e}")

    print("\n✅ Daily run completed successfully")
    return True


def main():
    """Main function."""
    success = run_daily_best()
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()

