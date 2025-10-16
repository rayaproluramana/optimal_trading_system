#!/usr/bin/env python3
"""
Weekly Best Run Script
=====================
One-command weekly backtest run with monitoring alerts.
"""

import subprocess
import sys
from pathlib import Path
from datetime import datetime


def run_weekly_best():
    """Run weekly best configuration with monitoring."""
    print("🚀 Starting Weekly Best Run")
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
    csv_path = f"outputs/analytics/weekly_best_{datetime.now().strftime('%Y%m%d')}.csv"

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

    print("✅ Weekly best run completed")
    print(f"📁 Results saved to: {csv_path}")

    # 3. Run monitoring alerts
    print("\n🔔 Running performance monitoring...")
    alert_result = subprocess.run(
        ["python", "scripts/diagnostics/weekly_alerts.py", csv_path], capture_output=True, text=True
    )

    if alert_result.returncode == 0:
        print("✅ Performance monitoring: OK")
    else:
        print("⚠️  Performance monitoring: ALERT")
        print(alert_result.stdout)

    # 4. Extract key metrics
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
                print(f"   Max DD: {metrics.get('max_drawdown', 0):.3f}")
                break
    except Exception as e:
        print(f"⚠️  Could not parse metrics: {e}")

    # 5. Check alert file
    alert_file = Path("outputs/monitoring/alerts.json")
    if alert_file.exists():
        try:
            import json

            with open(alert_file, "r") as f:
                alert_data = json.load(f)
            if not alert_data.get("ok", True):
                print(f"\n🚨 ALERT: {alert_data.get('message', 'Unknown issue')}")
            else:
                print(f"\n✅ Status: {alert_data.get('message', 'All good')}")
        except Exception as e:
            print(f"⚠️  Could not read alert file: {e}")

    print("\n✅ Weekly run completed successfully")
    return True


def main():
    """Main function."""
    success = run_weekly_best()
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()

