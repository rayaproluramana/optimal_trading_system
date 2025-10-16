#!/usr/bin/env python3
"""
Enhanced CSV Sweep Results Ranker with Fisher CI and Gates
=========================================================
Ranks results by IR, IC with 95% confidence intervals, and applies guardrails.
"""

import csv
import math
import sys
from pathlib import Path


def safe_float(row, k, default=0.0):
    """Safely convert value to float with default fallback."""
    try:
        return float(row.get(k, default))
    except (ValueError, TypeError):
        return default


def fisher_ci(ic_mean, n, alpha=0.05):
    """Calculate Fisher z-transform confidence interval for correlation."""
    if n < 3:
        return (ic_mean, ic_mean)

    # Fisher z transform for correlation
    z = 0.5 * math.log((1 + ic_mean) / (1 - ic_mean + 1e-15))
    se = 1 / math.sqrt(max(n - 3, 1))
    z_lo = z - 1.96 * se
    z_hi = z + 1.96 * se

    def inv(zv):
        """Inverse Fisher z-transform."""
        e = math.exp(2 * zv)
        return (e - 1) / (e + 1)

    return (inv(z_lo), inv(z_hi))


def meets_gates(r):
    """Check if results meet production gates."""
    return (
        safe_float(r, "ir") >= 0.35
        and safe_float(r, "coverage") >= 0.60
        and safe_float(r, "turnover") <= 0.80
        and safe_float(r, "max_drawdown") >= -0.15  # max drawdown <= 15%
        and abs(safe_float(r, "beta", 0.0)) <= 0.3  # beta exposure <= 30%
        and int(float(r.get("n_days", 0))) >= 120  # ~6 months of dailies
    )


def main(csv_path: str):
    """Main ranking function."""
    if not Path(csv_path).exists():
        print(f"Error: CSV file not found: {csv_path}")
        return

    # Read and parse CSV
    rows = []
    try:
        with open(csv_path, "r", newline="") as f:
            reader = csv.DictReader(f)
            rows = list(reader)
    except Exception as e:
        print(f"Error reading CSV: {e}")
        return

    if not rows:
        print("No data found in CSV file")
        return

    # Calculate Fisher CI for each row
    for r in rows:
        n_days = int(float(r.get("n_days", 0)))
        ic_mean = safe_float(r, "ic")
        r["ic_ci_lo"], r["ic_ci_hi"] = fisher_ci(ic_mean, n_days)

    # Sort by IR (primary), IC (secondary), net PnL (tertiary)
    rows.sort(
        key=lambda r: (safe_float(r, "ir"), safe_float(r, "ic"), safe_float(r, "net")), reverse=True
    )

    # Print header
    print(
        "label".rjust(22),
        "IR".rjust(7),
        "IC".rjust(8),
        "[IC 95%]".rjust(21),
        "net".rjust(10),
        "to".rjust(7),
        "cov".rjust(7),
        "n".rjust(6),
        "gates".rjust(8),
        sep=" | ",
    )
    print("-" * 100)

    # Print ranked results
    for r in rows:
        print(
            f"{r['label']:>22} | {safe_float(r, 'ir'):.3f} | {safe_float(r, 'ic'):.4f} | "
            f"[{r['ic_ci_lo']:.4f},{r['ic_ci_hi']:.4f}] | {safe_float(r, 'net'):.3f} | "
            f"{safe_float(r, 'turnover'):.2f} | {safe_float(r, 'coverage'):.2f} | {int(float(r.get('n_days', 0))):>6} | "
            f"{'PASS' if meets_gates(r) else '—':>8}"
        )

    # Quick winner summary
    best = rows[0] if rows else None
    if best:
        print(
            f"\nBEST: {best['label']} IR={safe_float(best, 'ir'):.3f} IC={safe_float(best, 'ic'):.4f} n={best.get('n_days')}"
        )
        print(f"report: {best.get('report')}")

        # Check if best meets gates
        if meets_gates(best):
            print("PASS: BEST CONFIG MEETS PRODUCTION GATES")
        else:
            print("WARN: BEST CONFIG FAILS PRODUCTION GATES")
            print("   Consider filtering by gates before promotion")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("usage: python scripts/diagnostics/rank_sweep_csv.py <results.csv>")
        sys.exit(1)
    main(sys.argv[1])
