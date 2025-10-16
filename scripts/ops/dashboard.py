#!/usr/bin/env python3
"""
Trading System Ops Dashboard
Real-time monitoring dashboard for the trading system.
"""

import json
import os
import sys
from datetime import datetime, timedelta
from pathlib import Path
import pandas as pd


def load_latest_report():
    """Load the latest report.json."""
    report_path = Path("outputs/latest/report.json")
    if not report_path.exists():
        return None

    try:
        with open(report_path, "r") as f:
            return json.load(f)
    except Exception as e:
        print(f"Error loading report: {e}")
        return None


def format_metric(value, format_type="float"):
    """Format metric values for display."""
    if value is None:
        return "N/A"

    if format_type == "float":
        return f"{float(value):.3f}"
    elif format_type == "percent":
        return f"{float(value) * 100:.1f}%"
    elif format_type == "bps":
        return f"{float(value):.1f} bps"
    elif format_type == "int":
        return f"{int(value)}"
    else:
        return str(value)


def print_header(title):
    """Print a formatted header."""
    print(f"\n{'=' * 60}")
    print(f"{title:^60}")
    print(f"{'=' * 60}")


def print_section(title):
    """Print a formatted section header."""
    print(f"\n{title}")
    print("-" * len(title))


def print_metric(name, value, status="", format_type="float"):
    """Print a formatted metric."""
    formatted_value = format_metric(value, format_type)
    status_symbol = (
        "PASS"
        if status == "PASS"
        else "FAIL"
        if status == "FAIL"
        else "WARN"
        if status == "WARNING"
        else ""
    )
    print(f"{name:25} {formatted_value:>12} {status_symbol}")


def print_dashboard():
    """Print the main dashboard."""
    report = load_latest_report()
    if not report:
        print("ERROR: No latest report found")
        return

    # Header
    print_header("TRADING SYSTEM DASHBOARD")
    print(f"Last Updated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")

    # System Health
    print_section("SYSTEM HEALTH")
    report_time = datetime.fromtimestamp(Path("outputs/latest/report.json").stat().st_mtime)
    hours_ago = (datetime.now() - report_time).total_seconds() / 3600
    print_metric("Report Age", hours_ago, format_type="float")
    print(f"{'':25} {'hours ago':>12}")

    # Performance Metrics
    print_section("PERFORMANCE METRICS")

    # IR
    ir = report.get("pnl", {}).get("net_ir", 0)
    ir_status = "PASS" if ir >= 1.0 else "FAIL"
    print_metric("IR (Net)", ir, ir_status)

    # IC
    ic = report.get("ic", 0)
    ic_status = "PASS" if ic >= 0.015 else "FAIL"
    print_metric("IC", ic, ic_status)

    # Precision
    precision = report.get("precision", {}).get("p_at_top", 0)
    precision_days = report.get("precision", {}).get("n_days", 0)
    precision_status = "PASS" if precision >= 0.50 and precision_days >= 40 else "FAIL"
    print_metric("Precision@10%", precision, precision_status)
    print_metric("Precision Days", precision_days, format_type="int")

    # Coverage
    coverage = report.get("coverage", 0)
    coverage_status = "PASS" if coverage >= 0.90 else "FAIL"
    print_metric("Coverage", coverage, coverage_status, "percent")

    # Turnover
    turnover = report.get("turnover", 0)
    turnover_status = "PASS" if turnover <= 0.60 else "FAIL"
    print_metric("Turnover", turnover, turnover_status)

    # Max Drawdown
    max_dd = report.get("pnl", {}).get("max_drawdown", 0)
    max_dd_status = "PASS" if max_dd >= -0.25 else "FAIL"
    print_metric("Max Drawdown", max_dd, max_dd_status, "percent")

    # Risk Metrics
    print_section("RISK METRICS")

    # Beta
    beta = report.get("risk", {}).get("beta", 0)
    beta_status = "PASS" if abs(beta) <= 0.1 else "FAIL"
    print_metric("Beta", beta, beta_status)

    # Slippage
    slippage = report.get("slippage", {})
    slippage_days = slippage.get("n_days", 0)
    slippage_mean = slippage.get("mean_bps", 0)
    slippage_p99 = slippage.get("p99_bps", 0)

    slippage_status = (
        "PASS"
        if (slippage_days >= 40 and slippage_mean <= 5.0 and slippage_p99 <= 25.0)
        else "FAIL"
    )

    print_metric("Slippage Days", slippage_days, format_type="int")
    print_metric("Slippage Mean", slippage_mean, slippage_status, "bps")
    print_metric("Slippage P99", slippage_p99, slippage_status, "bps")

    # Gates Status
    print_section("GATES STATUS")

    gates = report.get("gates", {})
    overall_pass = gates.get("overall_pass", False)
    overall_status = "PASS" if overall_pass else "FAIL"
    print_metric("Overall Gates", overall_pass, overall_status)

    # Gate Details
    gate_categories = ["performance", "risk", "operational", "stability", "costs"]
    for category in gate_categories:
        if category in gates:
            category_gates = gates[category]
            if isinstance(category_gates, dict):
                for gate_name, gate_status in category_gates.items():
                    if isinstance(gate_status, bool):
                        status_symbol = "PASS" if gate_status else "FAIL"
                        print(f"{'':2}{category}.{gate_name:20} {status_symbol}")

    # Strict Readiness
    print_section("STRICT READINESS")

    precision_ready = precision_days >= 60
    slippage_ready = slippage_days >= 60
    strict_ready = precision_ready and slippage_ready

    print_metric("Precision Ready", precision_ready, "PASS" if precision_ready else "FAIL")
    print_metric("Slippage Ready", slippage_ready, "PASS" if slippage_ready else "FAIL")
    print_metric("Strict Ready", strict_ready, "PASS" if strict_ready else "FAIL")

    # Recent Performance
    print_section("RECENT PERFORMANCE")

    # Daily returns
    daily_returns = report.get("trace", {}).get("daily_net_returns", [])
    if daily_returns:
        recent_returns = daily_returns[-5:]  # Last 5 days
        avg_recent = sum(recent_returns) / len(recent_returns)
        print_metric("Avg Recent (5d)", avg_recent, format_type="percent")

        positive_days = sum(1 for r in recent_returns if r > 0)
        print(f"{'Positive Days':25} {f'{positive_days}/5':>12}")

    # Investor Summary
    print_section("INVESTOR SUMMARY")

    investor = report.get("investor_summary", {})
    if investor:
        print_metric("Net IR", investor.get("net_ir", 0))
        print_metric("Net CAGR", investor.get("net_cagr", 0), format_type="percent")
        print_metric("P@Top", investor.get("p_at_top", 0))
        print_metric(
            "Pct Positive Days", investor.get("pct_positive_days", 0), format_type="percent"
        )
        print_metric("Max DD", investor.get("max_dd", 0), format_type="percent")

    # Recommendations
    print_section("RECOMMENDATIONS")

    if not overall_pass:
        print("WARN: Gates failed - check specific gate failures above")

    if not strict_ready:
        print("WARN: Not ready for strict gates - continue nightly accumulation")

    if precision < 0.50:
        print("WARN: Precision below threshold - consider calibration or top adjustment")

    if slippage_mean > 5.0:
        print("WARN: Slippage high - check execution costs")

    if turnover > 0.60:
        print("WARN: Turnover high - consider stability caps")

    if overall_pass and strict_ready:
        print("PASS: System ready for strict gates and live trading")

    # Footer
    print_header("END OF DASHBOARD")


def main():
    """Main function."""
    if len(sys.argv) > 1 and sys.argv[1] == "--help":
        print("Trading System Ops Dashboard")
        print("Usage: python dashboard.py")
        print("Shows real-time system status and performance metrics")
        return

    print_dashboard()


if __name__ == "__main__":
    main()
