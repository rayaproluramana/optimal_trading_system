#!/usr/bin/env python3
"""
Drawdown forensics script to identify worst drawdown days and symbols.
Helps debug extreme drawdowns by pinpointing specific problematic periods.
"""

import json
import sys
import pathlib
import pandas as pd
import numpy as np


def load_daily(report_path: str):
    """Load daily returns from report."""
    p = pathlib.Path(report_path)
    if p.is_dir():
        p = p / "report.json"

    rep = json.loads(p.read_text())

    # Try to get daily returns from various possible locations
    daily_returns = None

    # Check trace.daily_returns first
    if "trace" in rep and "daily_returns" in rep["trace"]:
        daily_returns = pd.Series(rep["trace"]["daily_returns"], dtype=float)

    # Check if we have wealth_curve and can derive returns
    elif "wealth_curve" in rep:
        wealth = pd.Series(rep["wealth_curve"])
        daily_returns = wealth.pct_change().dropna()

    # Check if we have daily_ic and can use that as proxy
    elif "ic" in rep and isinstance(rep["ic"], list):
        daily_returns = pd.Series(rep["ic"], dtype=float)

    if daily_returns is None or daily_returns.empty:
        raise SystemExit(
            "No daily_returns found in report. Need trace.daily_returns, wealth_curve, or ic."
        )

    return daily_returns, rep


def top_offenders(rep, date):
    """Get top symbol offenders for a specific date."""
    # Check if we store per-symbol pnl in trace
    per = rep.get("trace", {}).get("pnl_by_symbol", {}).get(str(date), {})
    if not per:
        return []

    items = sorted(per.items(), key=lambda kv: kv[1])[:10]
    return items


def analyze_drawdown(daily_returns):
    """Analyze drawdown patterns."""
    # Apply the same robust MaxDD calculation
    r = daily_returns.copy()

    # Handle log returns
    if r.median() < -0.7 or r.median() > 0.7:
        print("WARNING: Detected log returns, converting to simple returns")
        r = np.expm1(r)

    # Prevent impossible < -100% days
    r = r.fillna(0.0).clip(lower=-0.999999)

    # Calculate equity curve and drawdown
    eq = (1.0 + r).cumprod()
    peak = eq.cummax()
    dd = eq / peak - 1.0

    return eq, peak, dd


def main():
    if len(sys.argv) < 2:
        print("usage: python scripts/diagnostics/dd_forensics.py <report.json|run_dir>")
        sys.exit(1)

    try:
        daily_returns, rep = load_daily(sys.argv[1])
        print(f"Loaded {len(daily_returns)} daily returns")
        print(f"Date range: {daily_returns.index.min()} to {daily_returns.index.max()}")

        # Analyze drawdown
        eq, peak, dd = analyze_drawdown(daily_returns)

        # Find worst drawdown
        worst_date = dd.idxmin()
        worst_dd = dd.loc[worst_date]

        print(f"\nWorst DD: {worst_dd:.4f} ({worst_dd * 100:.2f}%) on {worst_date}")

        # Show worst 5 days
        print("\nWorst 5 drawdown days:")
        worst_5 = dd.nsmallest(5)
        for date, dd_val in worst_5.items():
            print(f"  {date}: {dd_val:.4f} ({dd_val * 100:.2f}%)")

        # Show daily returns for worst days
        print("\nDaily returns for worst 5 days:")
        for date in worst_5.index:
            ret = daily_returns.loc[date]
            print(f"  {date}: {ret:.4f} ({ret * 100:.2f}%)")

        # Check for extreme single-day returns
        extreme_returns = daily_returns[daily_returns < -0.5]  # < -50%
        if not extreme_returns.empty:
            print(f"\nExtreme single-day returns (< -50%):")
            for date, ret in extreme_returns.items():
                print(f"  {date}: {ret:.4f} ({ret * 100:.2f}%)")

        # Try to get symbol-level offenders
        offenders = top_offenders(rep, worst_date)
        if offenders:
            print(f"\nTop symbol offenders on worst day ({worst_date}):")
            for symbol, pnl in offenders:
                print(f"  {symbol:>10}: {pnl: .6f}")
        else:
            print(f"\nNo per-symbol data available for {worst_date}")

        # Summary statistics
        print(f"\nSummary:")
        print(f"  Mean daily return: {daily_returns.mean():.4f}")
        print(f"  Std daily return: {daily_returns.std():.4f}")
        print(f"  Min daily return: {daily_returns.min():.4f}")
        print(f"  Max daily return: {daily_returns.max():.4f}")
        print(f"  Days with < -10%: {(daily_returns < -0.1).sum()}")
        print(f"  Days with < -20%: {(daily_returns < -0.2).sum()}")

    except Exception as e:
        print(f"Error: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
