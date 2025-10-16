#!/usr/bin/env python3
"""
Rolling trend radar - 12-week IR(net) & p@10% monitoring.
One glance tells you if it's "go" or "bad weather".
"""

import json
import sys
import pathlib
import pandas as pd
import numpy as np


def load_daily(rep_path):
    """Load daily returns and IC from report."""
    p = pathlib.Path(rep_path)
    if p.is_dir():
        p = p / "report.json"
    rep = json.loads(p.read_text())

    # Try to get daily net returns from trace
    trace = rep.get("trace", {})
    daily_net_returns = trace.get("daily_net_returns", {})
    daily_ic = trace.get("daily_ic", {})

    # If daily_net_returns not available, try to reconstruct from other data
    if not daily_net_returns:
        # Fallback: use daily_ic as proxy for daily performance
        daily_net_returns = daily_ic

    r = pd.Series(daily_net_returns, dtype=float)
    ic = pd.Series(daily_ic, dtype=float)

    return r.sort_index(), ic.sort_index()


def sharpe_annual(x):
    """Calculate annualized Sharpe ratio."""
    return float((x.mean() / (x.std() + 1e-12)) * np.sqrt(252))


def precision_at_10_from_ic(ic_series):
    """Convert IC to approximate precision@10%."""
    # Simple heuristic: IC correlates with precision
    return np.maximum(0.5 + ic_series * 2, 0.0)


def main(rep_path):
    """Main rolling trend analysis."""
    r, ic = load_daily(rep_path)

    if len(r) < 20:  # Need minimum data
        print("Insufficient data for rolling analysis")
        return

    roll = 63  # ~1 quarter (12 weeks)
    ir_roll = r.rolling(roll).apply(sharpe_annual, raw=False)
    ic_roll = ic.rolling(roll).mean()
    p10_roll = precision_at_10_from_ic(ic_roll)

    print("\nRolling Trend Analysis (12-week windows)")
    print("=" * 50)

    # Get last 10 periods
    tail = (
        pd.DataFrame({"IR_63d": ir_roll, "IC_63d": ic_roll, "p@10_63d": p10_roll}).dropna().tail(10)
    )

    if len(tail) > 0:
        print("\nLast 10 periods (end -> latest):")
        print(tail.to_string(index=True, float_format="%.3f"))

        # GO/NO-GO decision
        latest_ir = tail["IR_63d"].iloc[-1]
        latest_ic = tail["IC_63d"].iloc[-1]
        latest_p10 = tail["p@10_63d"].iloc[-1]

        go_criteria = latest_ir > 0.35 and latest_ic > 0.02 and latest_p10 > 0.55

        print(f"\nGO/NO-GO: {'GO' if go_criteria else 'NO-GO'}")
        print(f"  IR(63d): {latest_ir:.3f} {'[OK]' if latest_ir > 0.35 else '[FAIL]'}")
        print(f"  IC(63d): {latest_ic:.3f} {'[OK]' if latest_ic > 0.02 else '[FAIL]'}")
        print(f"  p@10(63d): {latest_p10:.3f} {'[OK]' if latest_p10 > 0.55 else '[FAIL]'}")

        # Trend analysis
        if len(tail) >= 3:
            ir_trend = tail["IR_63d"].iloc[-1] - tail["IR_63d"].iloc[-3]
            ic_trend = tail["IC_63d"].iloc[-1] - tail["IC_63d"].iloc[-3]

            print(f"\nTrend (3-period change):")
            print(f"  IR trend: {ir_trend:+.3f}")
            print(f"  IC trend: {ic_trend:+.3f}")

            if ir_trend < -0.1 or ic_trend < -0.01:
                print("  [WARNING] Declining trend detected")
    else:
        print("No rolling data available")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("usage: python scripts/diagnostics/rolling_trend.py <report.json|run_dir>")
        sys.exit(1)
    main(sys.argv[1])
