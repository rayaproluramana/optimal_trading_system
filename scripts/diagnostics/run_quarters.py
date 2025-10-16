#!/usr/bin/env python3
import os
import subprocess
import sys
import json
import csv


def main() -> int:
    quarters = [
        ("2023-10-01", "2023-12-31"),  # Q4-2023
        ("2024-01-01", "2024-03-31"),  # Q1-2024
        ("2024-04-01", "2024-06-30"),  # Q2-2024
        ("2024-07-01", "2024-09-30"),  # Q3-2024
        ("2024-10-01", "2024-12-31"),  # Q4-2024
        ("2025-01-01", "2025-03-31"),  # Q1-2025
        ("2025-04-01", "2025-06-30"),  # Q2-2025
        ("2025-07-01", "2025-09-30"),  # Q3-2025
    ]

    out_dir = os.path.join("outputs", "analytics")
    os.makedirs(out_dir, exist_ok=True)
    out_csv = os.path.join(out_dir, "quarters_8.csv")

    # start fresh
    try:
        os.remove(out_csv)
    except FileNotFoundError:
        pass

    # CSV header
    header = [
        "start",
        "end",
        "status",
        "ir",
        "ir_gross",
        "net",
        "gross",
        "max_drawdown",
        "p_at_top",
        "precision_days",
        "slip_mean_bps",
        "slip_p99_bps",
        "report_path",
    ]
    with open(out_csv, "w", newline="", encoding="utf-8") as f:
        csv.writer(f).writerow(header)

    def append_from_report(start: str, end: str, report_path: str, status: str) -> None:
        row = {
            "start": start,
            "end": end,
            "status": status,
            "ir": "",
            "ir_gross": "",
            "net": "",
            "gross": "",
            "max_drawdown": "",
            "p_at_top": "",
            "precision_days": "",
            "slip_mean_bps": "",
            "slip_p99_bps": "",
            "report_path": report_path,
        }
        try:
            with open(report_path, "r", encoding="utf-8") as f:
                rep = json.load(f)
        except Exception:
            rep = {}

        # Coalesce from report.json
        def g(*keys, default=""):
            cur = rep
            for k in keys:
                if not isinstance(cur, dict):
                    return default
                cur = cur.get(k)
                if cur is None:
                    return default
            return cur

        row["ir"] = g("pnl", "ir") or g("investor_summary", "ir") or ""
        row["ir_gross"] = g("pnl", "ir_gross") or ""
        row["net"] = g("pnl", "net_total") or g("investor_summary", "net_total") or ""
        row["gross"] = g("pnl", "gross_total") or ""
        row["max_drawdown"] = g("pnl", "max_drawdown") or ""
        row["p_at_top"] = g("precision", "p_at_top") or g("investor_summary", "p_at_top") or ""
        row["precision_days"] = g("precision", "n_days") or ""
        row["slip_mean_bps"] = g("slippage", "mean_bps") or ""
        row["slip_p99_bps"] = g("slippage", "p99_bps") or ""

        with open(out_csv, "a", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=header)
            w.writerow(row)

    for i, (start, end) in enumerate(quarters, 1):
        print(f"[RUN] Quarter {i}/8: {start} -> {end}", flush=True)
        cmd = [
            sys.executable,
            "-m",
            "cli.run_wf",
            "wf",
            "--config",
            "overrides/best_nse.yaml",
            "--set",
            f"data.start={start}",
            "--set",
            f"data.end={end}",
            # Still pass results-csv in case the CLI writes even on non-pass
            "--results-csv",
            out_csv,
        ]
        rc = subprocess.call(cmd)
        status = "ok" if rc == 0 else f"rc={rc}"
        if rc != 0:
            print(f"[WARN] quarter {start}->{end} returned code {rc}", flush=True)
        # Always try to append from latest report
        latest_report = os.path.join("outputs", "latest", "report.json")
        if os.path.exists(latest_report):
            append_from_report(start, end, latest_report, status)
        else:
            # Fallback: try most recent report.json under outputs
            cand = None
            for root, dirs, files in os.walk("outputs"):
                if "report.json" in files:
                    p = os.path.join(root, "report.json")
                    if cand is None or os.path.getmtime(p) > os.path.getmtime(cand):
                        cand = p
            if cand:
                append_from_report(start, end, cand, status)
            else:
                # Append an empty row to keep place
                append_from_report(start, end, "", status)

    print("[DONE] All quarters completed.")
    print(out_csv)

    # Collate KPIs for the 8 most recent rows (no gates enforcement)
    try:
        subprocess.check_call(
            [
                sys.executable,
                "scripts/diagnostics/kpi_batch_from_csv.py",
                out_csv,
                "--latest",
                "8",
            ]
        )
    except Exception as exc:
        print(f"[WARN] KPI collation failed: {exc}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
