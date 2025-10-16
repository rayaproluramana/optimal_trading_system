#!/usr/bin/env python3
"""
KPI extraction from single backtest report.
Prints clean KPI block with all key metrics.
"""

import json
import sys
import pathlib
import math


def g(d, *ks, default=None):
    """Get nested dictionary value with fallback."""
    cur = d
    for k in ks:
        if cur is None:
            return default
        cur = cur.get(k)
    return cur if cur is not None else default


def fmt(x, p=3):
    """Format number with specified precision."""
    return ("{0:." + str(p) + "f}").format(float(x)) if x is not None else "-"


def main(report_path):
    """Extract and display KPIs from report."""
    p = pathlib.Path(report_path)
    if p.is_dir():
        p = p / "report.json"

    if not p.exists():
        print(f"Report not found: {p}")
        return

    try:
        rep = json.loads(p.read_text())
    except Exception as e:
        print(f"Failed to read report: {e}")
        return

    # Core metrics
    ic = g(rep, "ic")
    ir = g(rep, "ir")
    p10 = g(rep, "precision", "precision_at_10%")
    cov = g(rep, "coverage")
    to = g(rep, "turnover")
    net = g(rep, "pnl", "net")
    gross = g(rep, "pnl", "gross")
    mdd = g(rep, "exposures", "max_drawdown")
    beta = g(rep, "exposures", "beta")
    enb = g(rep, "enb")

    # Slippage metrics
    slip = g(rep, "slippage", "summary") or {}
    s_mean = slip.get("mean_bps")
    s_p90 = slip.get("p90_bps")
    s_p99 = slip.get("p99_bps")

    # Date range
    n_days = g(rep, "n_days")
    start = g(rep, "start")
    end = g(rep, "end")

    # Regime metrics
    reg = g(rep, "regime_metrics") or {}
    sec = g(rep, "sector_precision") or {}

    # Gates
    gates = g(rep, "gates", "overall_pass")

    print("\n" + "=" * 50)
    print("BACKTEST KPIs")
    print("=" * 50)

    print(f"Dates        : {start} to {end}   (n_days={n_days})")
    print(
        f"Quality      : IC={fmt(ic, 4)}  IR={fmt(ir)}  p@10%={fmt(p10, 3)}  Coverage={fmt(cov, 3)}  Turnover={fmt(to, 3)}"
    )
    print(
        f"PnL          : Gross={fmt(gross)}  Net={fmt(net)}  MaxDD={fmt(mdd, 3)}  ENB={fmt(enb, 3)}  Beta={fmt(beta, 3)}"
    )
    print(f"Slippage(bps): mean={fmt(s_mean, 2)}  p90={fmt(s_p90, 2)}  p99={fmt(s_p99, 2)}")

    if gates is not None:
        status = "PASS" if gates else "FAIL"
        print(f"Gates        : {status}")

    if reg:
        print("\nPer-Regime:")
        for k, v in reg.items():
            print(
                f"  Regime {k}: IC={fmt(v.get('ic'), 4)}  IR={fmt(v.get('ir'))}  n={v.get('n_samples', 0)}"
            )

    if sec:
        print("\nPer-Sector (top 6 by p@10%):")
        rows = []
        for k, v in sec.items():
            rows.append((k, v.get("precision_at_10%"), v.get("ic"), v.get("n_samples", 0)))
        rows.sort(key=lambda x: (x[1] or 0.0, x[2] or 0.0), reverse=True)
        for k, pk, icv, n in rows[:6]:
            print(f"  {k:>10}: p@10%={fmt(pk, 3)}  IC={fmt(icv, 4)}  n={n}")

    # Detailed gates breakdown
    gates_detail = g(rep, "gates")
    if gates_detail and isinstance(gates_detail, dict):
        print("\nGate Details:")
        for category, gate_dict in gates_detail.items():
            if isinstance(gate_dict, dict):
                for gate_name, passed in gate_dict.items():
                    status = "PASS" if passed else "FAIL"
                    print(f"  {category}.{gate_name:20} : {status}")

    print("=" * 50)

    # Single-line summary for terminals
    print(
        "\nSUMMARY:",
        f"IR={fmt(ir)} | IC={fmt(ic, 4)} | p@10%={fmt(p10, 3)} | Net={fmt(net)} | To={fmt(to, 3)} | Cov={fmt(cov, 3)} | MDD={fmt(mdd, 3)}",
    )


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("usage: python scripts/diagnostics/kpi_from_report.py <report.json|run_dir>")
        sys.exit(1)
    main(sys.argv[1])
