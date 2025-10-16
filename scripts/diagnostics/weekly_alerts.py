#!/usr/bin/env python3
"""
Weekly Performance Alerts
========================
Monitor IR deterioration and generate alerts for weekly performance tracking.
"""

import csv
import json
import sys
import statistics as st
from pathlib import Path
from datetime import datetime


def analyze_weekly_performance(csv_path: str) -> dict:
    """
    Analyze weekly performance and generate alerts.

    Args:
        csv_path: Path to CSV with historical performance data

    Returns:
        Dict with alert status and message
    """
    alert = {"ok": True, "message": "", "timestamp": datetime.now().isoformat()}

    try:
        # Read CSV data
        rows = list(csv.DictReader(open(csv_path, "r")))

        if len(rows) < 2:
            alert["message"] = "Insufficient data for analysis (need at least 2 weeks)"
            return alert

        # Extract IR values (last 4 weeks)
        ir_values = []
        for row in rows[-4:]:  # Last 4 weeks
            try:
                ir_val = float(row.get("ir", 0))
                if ir_val != 0:  # Skip zero values
                    ir_values.append(ir_val)
            except (ValueError, TypeError):
                continue

        if len(ir_values) < 2:
            alert["message"] = "Insufficient valid IR data for analysis"
            return alert

        current_ir = ir_values[-1]
        historical_ir = ir_values[:-1] if len(ir_values) > 1 else []

        # Alert conditions
        alerts_triggered = []

        # 1. Low absolute IR
        if current_ir < 0.2:
            alerts_triggered.append(f"Low IR: {current_ir:.3f} < 0.2")

        # 2. Significant deterioration (if we have historical data)
        if len(historical_ir) >= 2:
            max_historical = max(historical_ir)
            if current_ir < 0.7 * max_historical:
                alerts_triggered.append(
                    f"IR deterioration: {current_ir:.3f} < 70% of max {max_historical:.3f}"
                )

        # 3. Declining trend (if we have 3+ weeks)
        if len(ir_values) >= 3:
            recent_trend = st.mean(ir_values[-2:]) - st.mean(ir_values[-3:-1])
            if recent_trend < -0.05:  # 5% decline
                alerts_triggered.append(f"Declining trend: {recent_trend:.3f}")

        # 4. Volatility spike (if we have enough data)
        if len(ir_values) >= 4:
            recent_vol = st.stdev(ir_values[-2:])
            historical_vol = st.stdev(ir_values[-4:-2])
            if recent_vol > 2 * historical_vol and historical_vol > 0:
                alerts_triggered.append(
                    f"Volatility spike: {recent_vol:.3f} vs {historical_vol:.3f}"
                )

        # Generate alert
        if alerts_triggered:
            alert["ok"] = False
            alert["message"] = "; ".join(alerts_triggered)
            alert["details"] = {
                "current_ir": current_ir,
                "historical_ir": historical_ir,
                "ir_values": ir_values,
                "alerts": alerts_triggered,
            }
        else:
            alert["message"] = f"Performance stable: IR={current_ir:.3f}"
            alert["details"] = {
                "current_ir": current_ir,
                "historical_ir": historical_ir,
                "ir_values": ir_values,
            }

    except Exception as e:
        alert["ok"] = False
        alert["message"] = f"Error analyzing performance: {e}"

    return alert


def main():
    """Main function for command-line usage."""
    if len(sys.argv) < 2:
        print("Usage: python scripts/diagnostics/weekly_alerts.py <performance.csv>")
        sys.exit(1)

    csv_path = sys.argv[1]
    if not Path(csv_path).exists():
        print(f"Error: CSV file not found: {csv_path}")
        sys.exit(1)

    # Analyze performance
    alert = analyze_weekly_performance(csv_path)

    # Write alert to file
    alert_path = Path("outputs/monitoring/alerts.json")
    alert_path.parent.mkdir(parents=True, exist_ok=True)

    with open(alert_path, "w") as f:
        json.dump(alert, f, indent=2)

    # Print alert for logging
    print(json.dumps(alert))

    # Exit with appropriate code
    if alert["ok"]:
        print("✅ Performance monitoring: OK")
        sys.exit(0)
    else:
        print("⚠️  Performance monitoring: ALERT")
        sys.exit(1)


if __name__ == "__main__":
    main()
