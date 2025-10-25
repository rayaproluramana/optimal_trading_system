#!/usr/bin/env python3
"""
Quarterly Sharpe Report (NW-adjusted) with Confidence Intervals & PSR
---------------------------------------------------------------------
- Groups performance by calendar quarter (YYYYQ#).
- Computes Newey–West Sharpe (lags=7), annualized vol, 95% block-bootstrap CI,
  Probabilistic Sharpe Ratio (PSR vs SR*=1.5), orders/day (median/P90/max), and costs.
- Identifies "normal" quarters as those whose realized volatility is closest to
  the median across quarters (based on market returns if available, else strategy returns).
- Optional stress-day exclusion: drop top X% days by |mkt_ret| (or |ret| fallback).

Usage:
  python quarterly_sharpe_report.py --csv daily.csv --out_prefix report     --sr_star 1.5 --boot 2000 --block 10 --stress_exclusion_pct 0

Examples:
  # Full report for all quarters
  python quarterly_sharpe_report.py --csv daily.csv --out_prefix qreport

  # Focus only on 2024Q3 and exclude top 5% stress days
  python quarterly_sharpe_report.py --csv daily.csv --quarter 2024Q3 --stress_exclusion_pct 5 --out_prefix q3_clean

Outputs:
  - <out_prefix>_quarterly.csv : per-quarter metrics
  - <out_prefix>_summary.md    : human-readable summary (incl. "normal" quarter pick)
"""
import argparse, math, json
from dataclasses import dataclass
from typing import Dict, List, Tuple

import numpy as np
import pandas as pd


def newey_west_sharpe(returns: pd.Series, lags: int = 7, annualization: int = 252) -> float:
    r = pd.Series(returns).dropna()
    if len(r) < max(10, lags + 2):
        return float("nan")
    mu = r.mean()
    gamma0 = ((r - mu) * (r.shift(0) - mu)).dropna().mean()
    var_nw = gamma0
    for L in range(1, lags + 1):
        cov = ((r[L:] - mu) * (r.shift(L)[L:] - mu)).mean()
        w = 1 - L / (lags + 1)
        var_nw += 2 * w * cov
    mu_ann = mu * annualization
    var_ann = var_nw * annualization
    if not np.isfinite(var_ann) or var_ann <= 0:
        return float("nan")
    return float(mu_ann / math.sqrt(var_ann))


def ann_vol(returns: pd.Series, annualization: int = 252) -> float:
    r = pd.Series(returns).dropna()
    if len(r) < 2:
        return float("nan")
    return float(r.std(ddof=1) * math.sqrt(annualization))


def moving_block_bootstrap(series: pd.Series, block_len: int, n_samples: int) -> np.ndarray:
    x = series.dropna().to_numpy()
    n = len(x)
    if n < block_len:
        raise ValueError("Series too short for chosen block length.")
    starts = np.arange(0, n - block_len + 1)
    out = np.empty((n_samples, n), dtype=float)
    for i in range(n_samples):
        buf = []
        while len(buf) < n:
            s = np.random.choice(starts)
            block = x[s:s+block_len]
            buf.extend(block.tolist())
        out[i, :] = np.array(buf[:n])
    return out


def nw_sharpe_ci(returns: pd.Series, lags: int = 7, annualization: int = 252,
                 block_len: int = 10, n_boot: int = 2000, ci: float = 0.95) -> Tuple[float, float, float]:
    point = newey_west_sharpe(returns, lags=lags, annualization=annualization)
    boot = moving_block_bootstrap(pd.Series(returns).dropna(), block_len, n_boot)
    boot_stats = [newey_west_sharpe(pd.Series(boot[i, :]), lags=lags, annualization=annualization)
                  for i in range(n_boot)]
    boot_stats = np.array([b for b in boot_stats if np.isfinite(b)])
    if len(boot_stats) == 0:
        return point, float("nan"), float("nan")
    lo = float(np.quantile(boot_stats, (1 - ci) / 2))
    hi = float(np.quantile(boot_stats, 1 - (1 - ci) / 2))
    return point, lo, hi


def psr(sr_hat: float, n: int, skew: float, kurt: float, sr_benchmark: float = 1.5) -> float:
    if not np.isfinite(sr_hat) or n < 3:
        return float("nan")
    numer = (sr_hat - sr_benchmark) * math.sqrt(n - 1)
    denom_term = 1 - skew * sr_hat + (kurt - 1) / 4.0 * (sr_hat ** 2)
    if denom_term <= 0 or not np.isfinite(denom_term):
        return float("nan")
    denom = math.sqrt(denom_term)
    if denom <= 0 or not np.isfinite(denom):
        return float("nan")
    z = numer / denom
    return 0.5 * (1 + math.erf(z / math.sqrt(2)))


def quarter_label(dt: pd.Series) -> pd.Series:
    per = pd.PeriodIndex(dt, freq="Q")
    return per.astype(str)  # e.g., '2025Q1'


def exclude_stress(df: pd.DataFrame, pct: float) -> pd.DataFrame:
    if pct <= 0:
        return df.copy()
    base = "mkt_ret" if "mkt_ret" in df.columns else "ret"
    s = df[base].abs().dropna()
    if s.empty:
        return df.copy()
    thr = s.quantile(1 - pct / 100.0)
    return df.loc[df[base].abs() <= thr].copy()


def summarize_quarter(sub: pd.DataFrame, sr_star: float, boot: int, block: int) -> Dict:
    r = sub["ret"].astype(float)
    n = int(r.dropna().shape[0])
    skew = float(r.skew())
    kurt = float(r.kurt())
    sr, lo, hi = nw_sharpe_ci(r, lags=7, block_len=block, n_boot=boot)
    vol = ann_vol(r)
    orders_median = float(sub["orders"].median()) if "orders" in sub.columns else float("nan")
    orders_p90 = float(sub["orders"].quantile(0.90)) if "orders" in sub.columns else float("nan")
    orders_max = float(sub["orders"].max()) if "orders" in sub.columns else float("nan")
    cost_med = float(sub["rt_cost_bps"].median()) if "rt_cost_bps" in sub.columns else float("nan")
    return {
        "n_days": n,
        "nw_sharpe": sr,
        "nw_sharpe_ci_lo": lo,
        "nw_sharpe_ci_hi": hi,
        "psr_vs_%.2f" % sr_star: psr(sr, n=n, skew=skew, kurt=kurt, sr_benchmark=sr_star),
        "ann_vol": vol,
        "orders_median": orders_median,
        "orders_p90": orders_p90,
        "orders_max": orders_max,
        "median_rt_cost_bps": cost_med,
        "start": str(sub["date"].min().date()) if "date" in sub.columns else "",
        "end": str(sub["date"].max().date()) if "date" in sub.columns else "",
    }


def pick_normal_quarters(qdf: pd.DataFrame, use_mkt: bool = True, top_k: int = 3) -> List[str]:
    # Choose quarters whose realized volatility is closest to the median across quarters
    vol_col = "mkt_vol" if use_mkt and ("mkt_vol" in qdf.columns) else "ann_vol"
    med = qdf[vol_col].median()
    qdf = qdf.assign(_dist=(qdf[vol_col] - med).abs())
    out = qdf.sort_values("_dist").head(top_k)["quarter"].tolist()
    return out


def main():
    p = argparse.ArgumentParser(description="Quarterly NW-Sharpe report")
    p.add_argument("--csv", required=True, help="Daily CSV with columns: date, ret, (orders), (rt_cost_bps), optional mkt_ret")
    p.add_argument("--out_prefix", default="quarterly_report")
    p.add_argument("--quarter", default=None, help="Specific quarter to compute (e.g., 2024Q3). If omitted, all quarters are reported.")
    p.add_argument("--sr_star", type=float, default=1.5, help="PSR benchmark Sharpe (default 1.5)")
    p.add_argument("--boot", type=int, default=2000, help="Bootstrap samples for CI")
    p.add_argument("--block", type=int, default=10, help="Block length for bootstrap")
    p.add_argument("--stress_exclusion_pct", type=float, default=0.0, help="Exclude top X%% stress days by |mkt_ret| (or |ret| fallback).")
    args = p.parse_args()

    df = pd.read_csv(args.csv)
    if "date" not in df.columns:
        raise ValueError("CSV must include a 'date' column.")
    df["date"] = pd.to_datetime(df["date"])
    df = df.sort_values("date").reset_index(drop=True)

    # Optional stress-day exclusion
    df_clean = exclude_stress(df, args.stress_exclusion_pct)

    # Compute market vol per quarter if mkt_ret exists
    if "mkt_ret" in df_clean.columns:
        tmp = df_clean.assign(quarter=quarter_label(df_clean["date"]))
        mkt_vol = tmp.groupby("quarter")["mkt_ret"].apply(ann_vol).rename("mkt_vol")
    else:
        mkt_vol = None

    tmp = df_clean.assign(quarter=quarter_label(df_clean["date"]))
    quarters = sorted(tmp["quarter"].unique()) if args.quarter is None else [args.quarter]
    rows = []
    for q in quarters:
        sub = tmp.loc[tmp["quarter"] == q].copy()
        if sub.empty:
            continue
        row = {"quarter": q, **summarize_quarter(sub, sr_star=args.sr_star, boot=args.boot, block=args.block)}
        rows.append(row)

    qdf = pd.DataFrame(rows)
    if qdf.empty:
        raise SystemExit("No quarters found for the provided selection.")

    # Merge market vol if available
    if mkt_vol is not None:
        qdf = qdf.merge(mkt_vol.reset_index(), on="quarter", how="left")

    # Pick "normal" quarters
    normal_list = pick_normal_quarters(qdf, use_mkt=("mkt_vol" in qdf.columns), top_k=3)

    # Save CSV
    out_csv = f"{args.out_prefix}_quarterly.csv"
    qdf.to_csv(out_csv, index=False)

    # Write summary
    lines = []
    lines.append(f"# Quarterly NW-Sharpe Report")
    lines.append(f"- File: `{args.csv}`")
    lines.append(f"- Stress exclusion: top {args.stress_exclusion_pct}% days removed")
    lines.append("")
    lines.append("## Per-Quarter Summary")
    cols = ["quarter","n_days","nw_sharpe","nw_sharpe_ci_lo","nw_sharpe_ci_hi","ann_vol","orders_median","orders_p90","orders_max","median_rt_cost_bps","start","end"]
    if "mkt_vol" in qdf.columns:
        cols.insert(cols.index("ann_vol")+1, "mkt_vol")
    lines.append(qdf[cols].to_string(index=False, float_format="%.4f"))
    lines.append("")
    lines.append("## 'Normal' Quarters (closest to median realized volatility)")
    for i, q in enumerate(normal_list, 1):
        lines.append(f"{i}. {q}")
    lines.append("")
    lines.append("## Notes")
    lines.append("- NW-Sharpe lags=7; CI via block bootstrap (default 2000 samples, block=10).")
    lines.append("- PSR computed vs SR* benchmark (default 1.5).")
    lines.append("- 'Normal' uses market vol if available; otherwise strategy vol.")
    lines.append("- Use --quarter to drill into a single quarter and --stress_exclusion_pct to drop stress days.")
    out_md = f"{args.out_prefix}_summary.md"
    with open(out_md, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))

    print(json.dumps({"csv": out_csv, "summary_md": out_md, "normal_quarters": normal_list}, indent=2))


if __name__ == "__main__":
    main()
