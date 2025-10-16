#!/usr/bin/env python3
"""
KPI batch analysis from results CSV.
Reads CSV from --results-csv, fetches report.json for each run, prints ranked table.
Supports --latest, --top, and --compare (A/B) modes.
"""

import csv
import json
import sys
import pathlib
import argparse
import os


def f(r, k, d=0.0):
    """Extract float value from row with fallback."""
    try:
        return float(r.get(k, d))
    except (ValueError, TypeError):
        return d


def read_report(path):
    """Read report.json from path."""
    p = pathlib.Path(path)
    if p.is_dir():
        p = p / "report.json"

    if not p.exists():
        return {}

    try:
        return json.loads(p.read_text())
    except Exception:
        return {}


def load_rows(csv_path):
    """Load and normalize CSV rows."""
    try:
        rows = list(csv.DictReader(open(csv_path, newline="")))
    except Exception as e:
        print(f"❌ Failed to read CSV: {e}")
        return []

    # Normalize key names and infer label if absent
    for r in rows:
        if not r.get("label"):
            horizon = r.get("horizon", "?")
            rebalance = r.get("rebalance", "?")
            train_span = r.get("train_span", "?")
            r["label"] = f"h{horizon}_r{rebalance}_tr{train_span}"

    return rows


# --- Coalesce helpers ---


def _read_report_safe(path: str) -> dict:
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def _coalesce_metric(row: dict, report: dict | None, *candidates, default=0.0):
    """
    Try several keys from CSV row, then several JSON paths from report.
    Example: _coalesce_metric(row, rep, ("ir",), ("pnl","net_ir"), default=0.0)
    """
    # 1) CSV columns
    for key in candidates:
        k = key[0] if isinstance(key, tuple) and len(key) == 1 else key
        if isinstance(k, str) and k in row and str(row[k]).strip() != "":
            try:
                return float(row[k])
            except Exception:
                pass
    # 2) report paths
    if report:
        for path in candidates:
            path = (path,) if isinstance(path, str) else tuple(path)
            cur = report
            ok = True
            for seg in path:
                if isinstance(cur, dict) and seg in cur:
                    cur = cur[seg]
                else:
                    ok = False
                    break
            if ok:
                try:
                    return float(cur)
                except Exception:
                    pass
    return float(default)


def _enrich_from_report_if_needed(row: dict) -> dict:
    rep = None
    rp = row.get("report") or row.get("report_path")  # Handle both keys
    if rp and os.path.exists(rp):
        rep = _read_report_safe(rp)

    # Prefer CSV, fallback to report
    row["ir"] = _coalesce_metric(row, rep, ("ir",), ("ir",), ("pnl", "net_ir"), default=0.0)
    row["ir_gross"] = _coalesce_metric(row, rep, ("ir_gross",), ("pnl", "gross_ir"), default=0.0)
    row["net"] = _coalesce_metric(row, rep, ("net",), ("pnl", "net_total"), default=0.0)
    row["gross"] = _coalesce_metric(row, rep, ("gross",), ("pnl", "gross_total"), default=0.0)
    row["max_drawdown"] = _coalesce_metric(
        row, rep, ("max_drawdown",), ("pnl", "max_drawdown"), default=0.0
    )
    row["beta"] = _coalesce_metric(row, rep, ("beta",), ("pnl", "beta"), default=0.0)
    # Slippage metrics
    row["slip_mean_bps"] = _coalesce_metric(
        row, rep, ("slip_mean_bps",), ("slippage", "mean_bps"), default=0.0
    )
    row["slip_p99_bps"] = _coalesce_metric(
        row, rep, ("slip_p99_bps",), ("slippage", "p99_bps"), default=0.0
    )
    # Investor extras
    row["sharpe"] = _coalesce_metric(row, rep, ("sharpe",), ("ir",), ("pnl", "net_ir"), default=0.0)
    row["sortino"] = _coalesce_metric(row, rep, ("sortino",), ("pnl", "sortino"), default=0.0)
    row["cagr"] = _coalesce_metric(
        row, rep, ("cagr",), ("pnl", "cagr"), ("pnl", "net_cagr"), default=0.0
    )
    row["pct_pos_days"] = _coalesce_metric(
        row, rep, ("pct_pos_days",), ("pnl", "pct_positive_days"), default=0.0
    )
    row["total_return"] = _coalesce_metric(
        row, rep, ("total_return",), ("pnl", "total_return_net"), default=0.0
    )
    row["n_days"] = int(_coalesce_metric(row, rep, ("n_days",), ("pnl", "n_days"), default=0))

    # IC coalesce: prefer CSV if present, else pull from report
    if (row.get("ic") in (None, "", 0, "0", "0.0")) and rep:
        val = None
        try:
            val = float(rep.get("ic"))
        except Exception:
            val = None
        if val is None:
            # fallback to daily IC mean
            try:
                daily_ic = rep.get("trace", {}).get("daily_ic", [])
                if daily_ic:
                    import numpy as np

                    val = float(np.nanmean(daily_ic))
            except Exception:
                val = None
        if val is not None:
            row["ic"] = val

    # Coverage coalesce: prefer CSV if present, else pull from report
    if (row.get("coverage") in (None, "", 0, "0", "0.0")) and rep:
        val = None
        try:
            val = float(rep.get("coverage"))
        except Exception:
            val = None
        if val is not None:
            row["coverage"] = val

    # Turnover coalesce: prefer CSV if present, else pull from report
    if (row.get("turnover") in (None, "", 0, "0", "0.0")) and rep:
        val = None
        try:
            val = float(rep.get("turnover"))
        except Exception:
            val = None
        if val is not None:
            row["turnover"] = val

    # Precision coalesce: prefer CSV if present, else pull from report
    if (row.get("precision_at_10%") in (None, "", 0, "0", "0.0")) and rep:
        # try primary location
        val = None
        try:
            val = float(rep.get("precision", {}).get("p_at_top"))
        except Exception:
            val = None
        if val is None:
            # fallback to investor summary mirror
            try:
                val = float(rep.get("investor_summary", {}).get("p_at_top"))
            except Exception:
                val = None
        if val is not None:
            row["precision_at_10%"] = val

    # Precision days coalesce: prefer CSV if present, else pull from report
    if (row.get("precision_days") in (None, "", 0, "0", "0.0")) and rep:
        val = None
        try:
            val = int(rep.get("precision", {}).get("n_days"))
        except Exception:
            val = None
        if val is None:
            # fallback to precision_count length
            try:
                precision_count = rep.get("trace", {}).get("precision_count", {})
                val = len(precision_count) if isinstance(precision_count, dict) else 0
            except Exception:
                val = None
        if val is not None:
            row["precision_days"] = val

    # Expose precision_days if available
    if (row.get("precision_days") in (None, "")) and rep:
        nd = rep.get("precision", {}).get("n_days")
        if nd is not None:
            try:
                row["precision_days"] = int(nd)
            except Exception:
                pass

    # Optional: surface precision mode/top for visibility
    if row.get("precision_mode") in (None, "") and rep:
        row["precision_mode"] = (
            (rep.get("config", {}) or {}).get("metrics", {}).get("precision", {}).get("mode", "")
        )
    if row.get("precision_top") in (None, "") and rep:
        row["precision_top"] = (
            (rep.get("config", {}) or {}).get("metrics", {}).get("precision", {}).get("top", "")
        )

    # Gates pretty fallback
    if row.get("gates") in (None, "", "FAIL", "PASS") and rep:
        gates = rep.get("gates", {})
        overall = gates.get("overall_pass")
        if overall is not None:
            row["gates"] = "PASS" if overall else "FAIL"
            row["gates_pass"] = bool(overall)

    return row


def enrich_from_report(r):
    """Enrich CSV row with data from report.json (legacy; kept for precision/slippage)."""
    rp = r.get("report")
    if rp:
        try:
            rep = read_report(rp)
            # Pull additional metrics from report
            r.setdefault("precision_at_10%", rep.get("precision", {}).get("precision_at_10%"))
            r.setdefault("max_drawdown", rep.get("exposures", {}).get("max_drawdown"))
            r.setdefault("beta", rep.get("exposures", {}).get("beta"))
            r.setdefault("enb", rep.get("enb"))

            # Slippage metrics
            slippage = rep.get("slippage", {}).get("summary", {})
            r.setdefault("slippage_mean", slippage.get("mean_bps"))
            r.setdefault("slippage_p99", slippage.get("p99_bps"))

            # Gates status
            gates = rep.get("gates", {})
            r.setdefault("gates_pass", gates.get("overall_pass"))
        except Exception:
            pass

    return r


def show(rows, show_gates=False):
    """Display ranked table of results."""
    print("\n" + "=" * 100)
    print("BACKTEST RESULTS RANKING")
    print("=" * 100)

    # Header
    header = (
        "Label".ljust(22),
        "IR".rjust(7),
        "IC".rjust(8),
        "p@10%".rjust(8),
        "Net".rjust(9),
        "TO".rjust(7),
        "Cov".rjust(7),
        "Days".rjust(6),
        "MaxDD".rjust(8),
        "Beta".rjust(7),
    )

    if show_gates:
        header += ("Gates".rjust(7),)

    print(" | ".join(header))
    print("-" * 100)

    # Data rows
    for r in rows:
        label = r["label"][:22] if len(r["label"]) > 22 else r["label"]

        row_data = [
            label.ljust(22),
            f"{f(r, 'ir'):.3f}".rjust(7),
            f"{f(r, 'ic'):.4f}".rjust(8),
            f"{f(r, 'precision_at_10%'):.3f}".rjust(8),
            f"{f(r, 'net'):.3f}".rjust(9),
            f"{f(r, 'turnover'):.2f}".rjust(7),
            f"{f(r, 'coverage'):.2f}".rjust(7),
            f"{int(f(r, 'n_days', 0))}".rjust(6),
            f"{f(r, 'max_drawdown'):.3f}".rjust(8),
            f"{f(r, 'beta'):.3f}".rjust(7),
        ]

        if show_gates:
            gates_status = "PASS" if r.get("gates_pass") else "FAIL"
            row_data.append(gates_status.rjust(7))

        print(" | ".join(row_data))

        # Show weights and top features if available
        try:
            rep = read_report(r.get("report"))
            w = rep.get("ensemble", {}).get("weights", {})
            topw = sorted(w.items(), key=lambda kv: -kv[1])[:2]
            tf = rep.get("explainability", {}).get("top_features", []) or []
            if topw:
                print("    weights:", ", ".join(f"{k}:{v:.2f}" for k, v in topw))
            if tf:
                print("    top_feats:", ", ".join(tf[:3]))
        except Exception:
            pass


def show_summary_stats(rows):
    """Show summary statistics."""
    if not rows:
        return

    print("\nSUMMARY STATISTICS")
    print("-" * 50)

    irs = [f(r, "ir") for r in rows]
    ics = [f(r, "ic") for r in rows]
    nets = [f(r, "net") for r in rows]

    print(f"IR  : mean={sum(irs) / len(irs):.3f}  max={max(irs):.3f}  min={min(irs):.3f}")
    print(f"IC  : mean={sum(ics) / len(ics):.4f}  max={max(ics):.4f}  min={min(ics):.4f}")
    print(f"Net : mean={sum(nets) / len(nets):.3f}  max={max(nets):.3f}  min={min(nets):.3f}")

    # Count passing gates
    gates_passed = sum(1 for r in rows if r.get("gates_pass"))
    print(f"Gates: {gates_passed}/{len(rows)} runs passed all gates")


def main(
    csv_path,
    latest=0,
    top=0,
    compare=False,
    show_gates=False,
    require_pass=False,
    since=None,
    label_like=None,
):
    """Main analysis function."""
    rows = load_rows(csv_path)
    if not rows:
        return

    # Apply filters
    if since:
        rows = [r for r in rows if r.get("end", "") >= since]
    if label_like:
        rows = [r for r in rows if label_like.lower() in r["label"].lower()]

    # De-duplicate: keep last row per label to avoid stale zeros
    def dedupe_keep_last_by_key(rows, key="label"):
        """Keep only the last row per unique key value."""
        seen = {}
        for row in rows:
            k = row.get(key, "")
            seen[k] = row
        return list(seen.values())

    rows = dedupe_keep_last_by_key(rows, key="label")

    # If latest requested, take the last N rows BEFORE sorting (preserves recency)
    if latest > 0:
        rows = rows[-latest:]

    # Enrich with report data and coalesce KPIs from report if CSV missing
    rows = [_enrich_from_report_if_needed(enrich_from_report(r)) for r in rows]

    # Sort by IR, then IC, then Net PnL (only when not using latest selection of 1)
    if not latest or latest > 1:
        rows.sort(key=lambda r: (f(r, "ir"), f(r, "ic"), f(r, "net")), reverse=True)
    if top > 0:
        rows = rows[:top]

    # Display results
    show(rows, show_gates)
    show_summary_stats(rows)

    # A/B comparison
    if compare and len(rows) >= 2:
        a, b = rows[-2], rows[-1]  # Last two runs

        def delta(k):
            return f(b, k) - f(a, k)

        print("\nA/B UPLIFT (last two runs)")
        print("-" * 50)
        print(f"Delta IR      : {delta('ir'):+.3f}")
        print(f"Delta IC      : {delta('ic'):+.4f}")
        print(f"Delta p@10%   : {delta('precision_at_10%'):+.3f}")
        print(f"Delta Net PnL : {delta('net'):+.3f}")
        print(f"Delta MaxDD   : {delta('max_drawdown'):+.3f}")
        print(f"Delta Beta    : {delta('beta'):+.3f}")

    # Gate check for CI
    if require_pass:
        any_fail = False
        for r in rows:
            rp = r.get("report")
            if not rp:
                continue
            try:
                rep = read_report(rp)
                gates = rep.get("gates", {})
                if not gates or not all(gates.values()):
                    any_fail = True
            except Exception:
                any_fail = True

        if any_fail:
            print("\nGate check: FAIL (one or more runs failed acceptance gates).")
            sys.exit(2)
        print("\nGate check: PASS")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Analyze backtest results from CSV")
    parser.add_argument("csv_path", help="Path to results CSV file")
    parser.add_argument("--latest", type=int, default=0, help="Show only latest N runs")
    parser.add_argument("--top", type=int, default=0, help="Show only top N runs")
    parser.add_argument("--compare", action="store_true", help="Show A/B comparison")
    parser.add_argument("--gates", action="store_true", help="Show gates status")
    parser.add_argument(
        "--require-pass", action="store_true", help="Exit with code 2 if any gates fail"
    )
    parser.add_argument("--since", help="YYYY-MM-DD filter on end date")
    parser.add_argument("--label-like", help="substring to filter label")

    args = parser.parse_args()
    main(
        args.csv_path,
        args.latest,
        args.top,
        args.compare,
        args.gates,
        args.require_pass,
        args.since,
        args.label_like,
    )
