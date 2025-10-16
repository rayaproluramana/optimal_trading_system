#!/usr/bin/env python3
"""
Guarded promotion helper - promote only if candidate improves weak quarter and doesn't dent Q2.
"""

import argparse
import json
import shutil
import sys
import pathlib


def load_report(p):
    """Load report from path (file or directory with report.json)."""
    p = pathlib.Path(p)
    if p.is_dir():
        p = p / "report.json"
    return json.loads(p.read_text())


def get_metric(rep, kpath, default=None):
    """Get nested metric from report using dot notation."""
    cur = rep
    for k in kpath.split("."):
        cur = (cur or {}).get(k)
        if cur is None:
            return default
    return cur


def checks(
    baseline,
    candidate,
    max_q2_ir_drop=0.05,
    max_q2_p10_drop=0.02,
    turnover_cap=0.80,
    maxdd_worsen_cap=0.02,
    p99_slip_cap=25.0,
):
    """Check if candidate passes promotion rules."""
    ok = True
    msgs = []

    q2_ir_base = baseline.get("ir")
    q2_ir_cand = candidate.get("ir")
    q2_p10_base = baseline.get("precision_at_10%")
    q2_p10_cand = candidate.get("precision_at_10%")

    if q2_ir_cand < q2_ir_base - max_q2_ir_drop:
        ok = False
        msgs.append(f"Q2 IR drop {q2_ir_base - q2_ir_cand:.3f} > {max_q2_ir_drop}")
    if q2_p10_cand < q2_p10_base - max_q2_p10_drop:
        ok = False
        msgs.append(f"Q2 p@10% drop {q2_p10_base - q2_p10_cand:.3f} > {max_q2_p10_drop}")

    if candidate.get("turnover", 0.0) > turnover_cap:
        ok = False
        msgs.append(f"Turnover {candidate.get('turnover'):.2f} > {turnover_cap}")

    if (candidate.get("max_drawdown", 0.0) - baseline.get("max_drawdown", 0.0)) < -maxdd_worsen_cap:
        ok = False
        msgs.append("MaxDD worsened too much")

    slip = candidate.get("slippage") or {}
    if (slip.get("p99_bps") or 0.0) > p99_slip_cap:
        ok = False
        msgs.append(f"Slippage p99 {slip.get('p99_bps')} > {p99_slip_cap} bps")

    gates = candidate.get("gates", {})
    if not gates or not all(gates.values()):
        ok = False
        msgs.append("Acceptance gates FAILED")

    return ok, msgs


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--q2-report", required=True, help="Q2 baseline report.json (guard)")
    ap.add_argument("--weak-report", required=True, help="Weak-quarter candidate report.json")
    ap.add_argument("--candidate-overlay", required=True, help="YAML to promote if rules pass")
    ap.add_argument("--dest", default="overrides/best_nse.yaml", help="Where to write baseline")
    args = ap.parse_args()

    q2 = load_report(args.q2_report)
    cand = load_report(args.weak_report)
    ok, msgs = checks(q2, cand)

    if not ok:
        print("PROMOTE: NO")
        for m in msgs:
            print(" -", m)
        sys.exit(2)

    shutil.copyfile(args.candidate_overlay, args.dest)
    print("PROMOTE: YES ->", args.dest)
