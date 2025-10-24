#!/usr/bin/env python3
import argparse, math, json
from typing import Dict, List, Tuple, Optional
import numpy as np
import pandas as pd
from pathlib import Path

def quarter_label(dt: pd.Series) -> pd.Series:
    per = pd.PeriodIndex(dt, freq="Q")
    return per.astype(str)

def ann_vol(returns: pd.Series, annualization: int = 252) -> float:
    r = pd.Series(returns).dropna()
    if len(r) < 2: return float("nan")
    return float(r.std(ddof=1) * math.sqrt(annualization))

def newey_west_sharpe(returns: pd.Series, lags: int = 7, annualization: int = 252) -> float:
    r = pd.Series(returns).dropna()
    if len(r) < max(10, lags + 2): return float("nan")
    mu = r.mean()
    gamma0 = ((r - mu) * (r.shift(0) - mu)).dropna().mean()
    var_nw = gamma0
    for L in range(1, lags + 1):
        cov = ((r[L:] - mu) * (r.shift(L)[L:] - mu)).mean()
        w = 1 - L / (lags + 1)
        var_nw += 2 * w * cov
    mu_ann = mu * annualization
    var_ann = var_nw * annualization
    if not np.isfinite(var_ann) or var_ann <= 0: return float("nan")
    return float(mu_ann / math.sqrt(var_ann))

def moving_block_bootstrap(series: pd.Series, block_len: int, n_samples: int) -> np.ndarray:
    x = series.dropna().to_numpy()
    n = len(x)
    if n < block_len: raise ValueError("Series too short for chosen block length.")
    starts = np.arange(0, n - block_len + 1)
    out = np.empty((n_samples, n), dtype=float)
    for i in range(n_samples):
        buf = []
        while len(buf) < n:
            s = np.random.choice(starts)
            buf.extend(x[s:s+block_len].tolist())
        out[i, :] = np.array(buf[:n])
    return out

def nw_sharpe_ci(returns: pd.Series, lags: int, block_len: int, n_boot: int, ci: float = 0.95) -> Tuple[float,float,float]:
    point = newey_west_sharpe(returns, lags=lags)
    if not np.isfinite(point): return point, float("nan"), float("nan")
    try:
        boot = moving_block_bootstrap(pd.Series(returns).dropna(), block_len, n_boot)
        boot_stats = [ newey_west_sharpe(pd.Series(boot[i,:]), lags=lags) for i in range(n_boot) ]
        boot_stats = np.array([b for b in boot_stats if np.isfinite(b)])
        if len(boot_stats) == 0: return point, float("nan"), float("nan")
        lo = float(np.quantile(boot_stats, (1-ci)/2)); hi = float(np.quantile(boot_stats, 1 - (1-ci)/2))
        return point, lo, hi
    except Exception:
        return point, float("nan"), float("nan")

def psr(sr_hat: float, n: int, skew: float, kurt: float, sr_benchmark: float = 1.5) -> float:
    if not np.isfinite(sr_hat) or n < 3: return float("nan")
    if not np.isfinite(skew) or not np.isfinite(kurt): return float("nan")
    
    # Cap extreme values to prevent numerical issues
    sr_hat = max(-10, min(10, sr_hat))  # Cap Sharpe ratio
    skew = max(-5, min(5, skew))  # Cap skewness
    kurt = max(-10, min(10, kurt))  # Cap kurtosis
    
    numer = (sr_hat - sr_benchmark) * math.sqrt(n - 1)
    denom_squared = 1 - skew * sr_hat + (kurt - 1) / 4.0 * (sr_hat ** 2)
    
    # Ensure denominator is positive and finite
    if denom_squared <= 0 or not np.isfinite(denom_squared):
        return float("nan")
    
    denom = math.sqrt(denom_squared)
    if denom <= 0 or not np.isfinite(denom): return float("nan")
    
    z = numer / denom
    # Cap z to prevent overflow in erf
    z = max(-6, min(6, z))
    
    return 0.5 * (1 + math.erf(z / math.sqrt(2)))

def per_quarter_metrics(dfq: pd.DataFrame, nw_lags: int, block_len: int, n_boot: int, sr_star: float, stress_pct: int) -> Dict:
    r = dfq["ret"].astype(float)
    n = int(r.dropna().shape[0])
    sr, lo, hi = nw_sharpe_ci(r, lags=nw_lags, block_len=block_len, n_boot=n_boot)
    vol = ann_vol(r)
    skew = float(pd.Series(r).skew()); kurt = float(pd.Series(r).kurt())
    psr_v = psr(sr, n=n, skew=skew, kurt=kurt, sr_benchmark=sr_star)
    orders_median = float(dfq["orders"].median()) if "orders" in dfq.columns else float("nan")
    orders_p90    = float(dfq["orders"].quantile(0.90)) if "orders" in dfq.columns else float("nan")
    orders_max    = float(dfq["orders"].max()) if "orders" in dfq.columns else float("nan")
    cost_med      = float(dfq["rt_cost_bps"].median()) if "rt_cost_bps" in dfq.columns else float("nan")
    # stress slice
    base = "mkt_ret" if "mkt_ret" in dfq.columns else "ret"
    thr = dfq[base].abs().quantile(1 - stress_pct/100.0) if dfq[base].dropna().shape[0] > 0 else None
    stress = dfq.loc[dfq[base].abs() >= thr] if thr is not None else pd.DataFrame()
    stress_sr = newey_west_sharpe(stress["ret"]) if not stress.empty else float("nan")
    stress_mean = float(stress["ret"].mean()) if not stress.empty else float("nan")
    return {
        "n_days": n,
        "nw_sharpe": sr,
        "nw_sharpe_ci_lo": lo,
        "nw_sharpe_ci_hi": hi,
        "psr_vs_1p5": psr_v,
        "ann_vol": vol,
        "orders_median": orders_median,
        "orders_p90": orders_p90,
        "orders_max": orders_max,
        "median_rt_cost_bps": cost_med,
        "stress_n": int(stress.shape[0]) if not stress.empty else 0,
        "stress_sr": stress_sr,
        "stress_mean": stress_mean,
        "start": str(dfq["date"].min().date()) if "date" in dfq.columns else "",
        "end": str(dfq["date"].max().date()) if "date" in dfq.columns else "",
    }

def merge_regime_health(per_day: pd.DataFrame) -> Optional[pd.DataFrame]:
    # Expected columns: date, regime_coverage (0..1), gate_block_rate (0..1), silent_failure (0/1)
    req = {"date","regime_coverage","gate_block_rate","silent_failure"}
    if not req.issubset(set(per_day.columns)): return None
    per_day = per_day.copy()
    per_day["date"] = pd.to_datetime(per_day["date"])
    per_day["quarter"] = pd.PeriodIndex(per_day["date"], freq="Q").astype(str)
    g = per_day.groupby("quarter")
    out = g.agg(
        regime_coverage_avg=("regime_coverage","mean"),
        regime_coverage_median=("regime_coverage","median"),
        gate_block_rate_avg=("gate_block_rate","mean"),
        silent_failure_days=("silent_failure","sum"),
    ).reset_index()
    return out

def evaluate_gates(qdf: pd.DataFrame, regime_q: Optional[pd.DataFrame]) -> Dict:
    reasons = []
    ok = True
    # fraction of quarters with nw_sharpe > 0 and ci defined
    with_ci = qdf["nw_sharpe_ci_lo"].notna()
    frac_pos = float((qdf["nw_sharpe"] > 0).where(with_ci, False).sum()) / float(len(qdf)) if len(qdf)>0 else 0.0
    if frac_pos < 0.70:
        ok = False; reasons.append(f"Only {frac_pos:.0%} quarters have NW-Sharpe>0 with CI defined (<70%).")
    # median quarter CI-lo >= 0.8
    med_ci_lo = float(qdf.loc[qdf["nw_sharpe_ci_lo"].notna(),"nw_sharpe_ci_lo"].median()) if (qdf["nw_sharpe_ci_lo"].notna().any()) else float("nan")
    if not np.isfinite(med_ci_lo) or med_ci_lo < 0.8:
        ok = False; reasons.append(f"Median quarter CI-lo {med_ci_lo if np.isfinite(med_ci_lo) else 'NaN'} < 0.8.")
    # orders/costs
    med_orders = float(qdf["orders_median"].median()) if "orders_median" in qdf.columns else float("nan")
    p90_orders = float(qdf["orders_p90"].median()) if "orders_p90" in qdf.columns else float("nan")
    max_orders = float(qdf["orders_max"].max()) if "orders_max" in qdf.columns else float("nan")
    med_costs  = float(qdf["median_rt_cost_bps"].median()) if "median_rt_cost_bps" in qdf.columns else float("nan")
    if np.isfinite(med_orders) and med_orders > 3.0:
        ok = False; reasons.append(f"Orders/day median {med_orders:.2f} > 3.0.")
    if np.isfinite(p90_orders) and p90_orders > 6.0:
        ok = False; reasons.append(f"Orders/day P90 {p90_orders:.2f} > 6.0.")
    if np.isfinite(max_orders) and max_orders > 10.0:
        ok = False; reasons.append(f"Orders/day max {max_orders:.2f} > 10.")
    if np.isfinite(med_costs) and med_costs > 40.0:
        ok = False; reasons.append(f"Median RT cost {med_costs:.1f} bps > 40 bps.")
    # stress slice
    if qdf["stress_n"].median() >= 3:
        med_stress_sr = float(qdf["stress_sr"].median())
        if np.isfinite(med_stress_sr):
            if med_stress_sr < 0.3:
                ok = False; reasons.append(f"Median stress-day Sharpe {med_stress_sr:.2f} < 0.3.")
        else:
            med_stress_mean = float(qdf["stress_mean"].median())
            if not np.isfinite(med_stress_mean) or med_stress_mean <= 0:
                ok = False; reasons.append("Stress-day metrics undefined or non-positive.")
    # regime gates
    if regime_q is not None and len(regime_q)>0:
        merged = qdf.merge(regime_q, on="quarter", how="left")
        med_cov = float(merged["regime_coverage_median"].median())
        med_block = float(merged["gate_block_rate_avg"].median())
        max_silent = int(merged["silent_failure_days"].fillna(0).max())
        if not np.isfinite(med_cov) or med_cov < 0.60:
            ok = False; reasons.append(f"Regime Coverage median {med_cov if np.isfinite(med_cov) else 'NaN'} < 0.60.")
        if np.isfinite(med_block) and med_block > 0.60:
            ok = False; reasons.append(f"Gate Block Rate median {med_block:.0%} > 60%.")
        if max_silent > 2:
            ok = False; reasons.append(f"A quarter has {max_silent} silent-failure days (>2).")
        regime_summary = merged[["quarter","regime_coverage_median","gate_block_rate_avg","silent_failure_days"]].to_dict(orient="records")
    else:
        regime_summary = None

    return {"ok": ok, "reasons": reasons, "regime_summary": regime_summary}

def main():
    p = argparse.ArgumentParser(description="All-quarters sweep with GO/NO-GO evaluation")
    p.add_argument("--daily_csv", required=True, help="Daily CSV: date, ret, (orders), (rt_cost_bps), optional mkt_ret")
    p.add_argument("--regime_csv", default=None, help="Optional per-day regime KPI CSV: date, regime_coverage, gate_block_rate, silent_failure")
    p.add_argument("--out_json", default="all_quarters_sweep_results.json")
    p.add_argument("--out_md", default="all_quarters_sweep_summary.md")
    p.add_argument("--nw_lags", type=int, default=7)
    p.add_argument("--boot", type=int, default=2000)
    p.add_argument("--block", type=int, default=10)
    p.add_argument("--sr_star", type=float, default=1.5)
    p.add_argument("--stress_pct", type=int, default=10)
    args = p.parse_args()

    df = pd.read_csv(args.daily_csv)
    
    # Handle both old and new column names
    if "date" not in df.columns:
        raise SystemExit("daily_csv must include 'date' column")
    
    if "ret" in df.columns:
        ret_col = "ret"
    elif "basket_ret" in df.columns:
        ret_col = "basket_ret"
        df["ret"] = df["basket_ret"]  # Create alias for compatibility
    else:
        raise SystemExit("daily_csv must include 'ret' or 'basket_ret' column")
    
    df["date"] = pd.to_datetime(df["date"])
    df = df.sort_values("date").reset_index(drop=True)
    df["quarter"] = quarter_label(df["date"])
    
    # Handle orders column name
    if "orders" in df.columns:
        orders_col = "orders"
    elif "orders_parent" in df.columns:
        orders_col = "orders_parent"
        df["orders"] = df["orders_parent"]  # Create alias for compatibility
    else:
        df["orders"] = 0  # Default to 0 if no orders column

    rows = []
    for q, sub in df.groupby("quarter"):
        row = {"quarter": q, **per_quarter_metrics(sub, args.nw_lags, args.block, args.boot, args.sr_star, args.stress_pct)}
        rows.append(row)
    qdf = pd.DataFrame(rows).sort_values("quarter").reset_index(drop=True)

    regime_q = None
    if args.regime_csv:
        try:
            regime_day = pd.read_csv(args.regime_csv)
            regime_q = merge_regime_health(regime_day)
        except Exception:
            regime_q = None

    gates = evaluate_gates(qdf, regime_q)
    verdict = "GO" if gates["ok"] else "NO-GO"

    out = {"verdict": verdict, "quarters": qdf.to_dict(orient="records"), "gates": gates}
    Path(args.out_json).write_text(json.dumps(out, indent=2), encoding="utf-8")

    lines = []
    lines.append(f"# All-Quarters Sweep — {verdict}")
    lines.append("")
    lines.append("## Gate Evaluation")
    if gates["ok"]:
        lines.append("- All gates PASSED.")
    else:
        lines.append("- Gates FAILED:")
        for r in gates["reasons"]:
            lines.append(f"  - {r}")
    lines.append("")
    if regime_q is not None and isinstance(gates.get("regime_summary"), list):
        rq = pd.DataFrame(gates["regime_summary"])
        lines.append("## Regime Health (per quarter)")
        lines.append(rq.to_string(index=False, float_format='.3f'))
        lines.append("")
    lines.append("## Quarter Metrics")
    cols = ["quarter","n_days","nw_sharpe","nw_sharpe_ci_lo","nw_sharpe_ci_hi","psr_vs_1p5","ann_vol","orders_median","orders_p90","orders_max","median_rt_cost_bps","stress_n","stress_sr","start","end"]
    lines.append(qdf[cols].to_string(index=False, float_format='.4f'))
    Path(args.out_md).write_text("\n".join(lines), encoding="utf-8")

    print(json.dumps({"out_json": args.out_json, "out_md": args.out_md}, indent=2))

if __name__ == "__main__":
    main()
