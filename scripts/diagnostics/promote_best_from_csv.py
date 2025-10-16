#!/usr/bin/env python3
"""
Promote Best Config from CSV Results
===================================
Automatically promotes the best performing configuration to a reusable overlay.
"""

import csv
import json
import sys
import yaml
from pathlib import Path


def safe_float(row, k, default=0.0):
    """Safely convert value to float with default fallback."""
    try:
        return float(row.get(k, default))
    except (ValueError, TypeError):
        return default


def meets_gates(r):
    """Check if results meet production gates."""
    return (
        safe_float(r, "ir") >= 0.35
        and safe_float(r, "coverage") >= 0.60
        and safe_float(r, "turnover") <= 0.80
        and safe_float(r, "max_drawdown") >= -0.15  # max drawdown <= 15%
        and int(float(r.get("n_days", 0))) >= 120  # ~6 months of dailies
    )


def main(csv_path: str, out_yaml: str = "overrides/best_nse.yaml"):
    """Promote the best config to a reusable overlay."""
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

    # Sort by IR (primary), IC (secondary), net PnL (tertiary)
    rows.sort(
        key=lambda r: (safe_float(r, "ir"), safe_float(r, "ic"), safe_float(r, "net")), reverse=True
    )

    # Find best config that meets gates
    best = None
    for r in rows:
        if meets_gates(r):
            best = r
            break

    # If no config meets gates, use the best overall but warn
    if best is None:
        best = rows[0]
        print(f"WARN: Best config '{best['label']}' does not meet production gates")
        print(
            f"   IR={safe_float(best, 'ir'):.3f} (min: 0.35), Coverage={safe_float(best, 'coverage'):.2f} (min: 0.60)"
        )
        print(
            f"   Turnover={safe_float(best, 'turnover'):.2f} (max: 0.80), n_days={best.get('n_days')} (min: 120)"
        )
        print("   Proceeding with best overall config...")
    else:
        print(f"PASS: Promoting '{best['label']}' - meets all production gates")

    # Derive fields from label, but prefer explicit columns if present
    H = best.get("horizon") or 5
    R = best.get("rebalance") or "D"
    TR = best.get("train_span") or "365D"

    # Create config overlay
    cfg = {
        "targets": {"horizons": [int(H)]},
        "backtest": {"rebalance": R, "walkforward": {"train_span": TR}},
    }

    # Write overlay file
    p = Path(out_yaml)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(yaml.dump(cfg, sort_keys=False))

    print(f"Wrote overlay: {p}")
    print(f"Best config: H={H}, R={R}, TR={TR}")
    print(
        f"Performance: IR={safe_float(best, 'ir'):.3f}, IC={safe_float(best, 'ic'):.4f}, Net={safe_float(best, 'net'):.3f}"
    )
    print(
        f"Usage: python -m cli.run_wf wf --config configs/presets/nse_equities.yaml --overlay {p}"
    )


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("usage: python scripts/diagnostics/promote_best_from_csv.py <results.csv> [out.yaml]")
        sys.exit(1)

    csv_path = sys.argv[1]
    out_yaml = sys.argv[2] if len(sys.argv) > 2 else "overrides/best_nse.yaml"
    main(csv_path, out_yaml)
