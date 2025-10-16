#!/usr/bin/env python3
import sys, os, csv, json, pathlib


def coalesce(d, *keys, default=None):
    for k in keys:
        if isinstance(d, dict) and k in d and d[k] not in (None, "", "null"):
            return d[k]
    return default


def read_last_row(csv_path):
    last = None
    with open(csv_path, "r", newline="", encoding="utf-8") as f:
        r = csv.DictReader(f)
        for row in r:
            last = row
    if not last:
        raise SystemExit("CSV is empty.")
    return last


def read_report(path):
    if not path or not os.path.exists(path):
        return {}
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def main(csv_path):
    row = read_last_row(csv_path)
    rep = read_report(row.get("report"))

    ir = float(
        coalesce(row, "ir", default=0)
        or coalesce(rep.get("pnl", {}), "net_ir", "ir", default=0)
        or 0
    )
    ir_gross = float(
        coalesce(row, "ir_gross", default=0)
        or coalesce(rep.get("pnl", {}), "gross_ir", default=0)
        or 0
    )
    ic = float(coalesce(row, "ic", default=0) or rep.get("ic", 0) or 0)

    p_at_top = coalesce(row, "precision_at_10%", "precision_at_top", default=None)
    if p_at_top is None:
        p_at_top = coalesce(rep.get("precision", {}), "p_at_top", default=0)
    p_at_top = float(p_at_top or 0)

    p_days = int(
        coalesce(row, "precision_days", default=0)
        or coalesce(rep.get("precision", {}), "n_days", default=0)
        or 0
    )

    cov = float(coalesce(row, "coverage", default=0) or rep.get("coverage", 0) or 0)
    to = float(coalesce(row, "turnover", default=0) or rep.get("turnover", 0) or 0)

    net = float(
        coalesce(row, "net", default=0) or coalesce(rep.get("pnl", {}), "net_total", default=0) or 0
    )
    gpn = float(
        coalesce(row, "gross", default=0)
        or coalesce(rep.get("pnl", {}), "gross_total", default=0)
        or 0
    )
    mdd = float(
        coalesce(row, "max_drawdown", default=0)
        or coalesce(rep.get("pnl", {}), "max_drawdown", default=0)
        or 0
    )
    beta = float(coalesce(row, "beta", default=0) or rep.get("beta", 0) or 0)

    slip = rep.get("slippage", {})
    slip_mean = float(coalesce(row, "slip_mean_bps", default=slip.get("mean_bps", 0)) or 0)
    slip_p99 = float(coalesce(row, "slip_p99_bps", default=slip.get("p99_bps", 0)) or 0)
    slip_days = int(coalesce(row, "slip_days", default=slip.get("n_days", 0)) or 0)

    gates = rep.get("gates", {})
    overall = gates.get("overall_pass", None)

    label = row.get("label") or "<unlabeled>"
    start = coalesce(row, "start", default="")
    end = coalesce(row, "end", default="")
    rpt = row.get("report") or ""

    print("\n=== KPI SNAPSHOT ===")
    print(f"Label       : {label}")
    if start or end:
        print(f"Period      : {start} -> {end}")
    print(f"IR (net)    : {ir:.3f}  (gross {ir_gross:.3f})")
    print(f"IC          : {ic:.4f}")
    print(f"p@Top       : {p_at_top:.3f}  days={p_days}")
    print(f"Coverage    : {cov:.2f}   Turnover={to:.2f}")
    print(f"Net / Gross : {net:.3f} / {gpn:.3f}")
    print(f"MaxDD / beta: {mdd:.3f} / {beta:.3f}")
    print(f"Slippage    : mean={slip_mean:.1f}bps  p99={slip_p99:.1f}bps  days={slip_days}")
    if overall is not None:
        print(f"Gates       : {'PASS' if overall else 'FAIL'}")

    if rpt:
        rp = pathlib.Path(rpt)
        print(f"\nReport      : {rp.as_posix()}")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python scripts/diagnostics/print_kpis.py <csv_path>")
        sys.exit(1)
    main(sys.argv[1])
