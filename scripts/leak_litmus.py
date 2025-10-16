#!/usr/bin/env python3
import json, sys, numpy as np, pandas as pd


def read(rep):
    with open(rep, "r", encoding="utf-8") as f:
        return json.loads(f.read())


def h_plus_one(rep):
    tr = rep.get("trace", {})
    p = pd.Series(tr.get("meta_final", {}), dtype=float)
    r = pd.Series(tr.get("y_te", {}), dtype=float)
    r2 = r.shift(-1)
    if p.empty or r2.empty:
        return float("nan")
    return float(p.corr(np.sign(r2), method="spearman"))


def day_shuffle(rep):
    tr = rep.get("trace", {})
    p = pd.Series(tr.get("meta_final", {}), dtype=float)
    r = pd.Series(tr.get("y_te", {}), dtype=float)
    if p.empty or r.empty:
        return float("nan")
    df = pd.DataFrame({"p": p, "r": r}).dropna()
    if df.empty:
        return float("nan")
    df["d"] = [d.split("T")[0] if isinstance(d, str) and "T" in d else d for d in df.index]
    corr = []
    for _, g in df.groupby("d"):
        corr.append(g["p"].corr(g["r"].sample(frac=1.0, random_state=7), method="spearman"))
    return float(np.nanmean(corr)) if len(corr) else float("nan")


def same_day(rep):
    tr = rep.get("trace", {})
    p = pd.Series(tr.get("meta_final", {}), dtype=float)
    rc = pd.Series(tr.get("ret_same_day", {}), dtype=float)
    if p.empty or rc.empty:
        return float("nan")
    return float(p.corr(rc, method="spearman"))


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: leak_litmus.py <report.json>")
        sys.exit(2)
    rep = read(sys.argv[1])
    print("H+1 corr:", h_plus_one(rep))
    print("Day-shuffle corr:", day_shuffle(rep))
    print("Same-day corr:", same_day(rep))
