#!/usr/bin/env python3
# Stress-Day Evaluator: splits days into stress vs normal and reports NW-Sharpe & ops metrics.
import argparse, numpy as np, pandas as pd, math, json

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

def block_boot_ci(sr_func, r: pd.Series, block_len: int = 10, n_boot: int = 2000, ci: float = 0.95) -> tuple:
    x = r.dropna().to_numpy()
    n = len(x)
    if n < block_len:
        return (float("nan"), float("nan"))
    starts = np.arange(0, n - block_len + 1)
    if len(starts) == 0:
        return (float("nan"), float("nan"))
    stats = []
    for _ in range(n_boot):
        buf = []
        while len(buf) < n:
            s = np.random.choice(starts)
            buf.extend(x[s:s+block_len].tolist())
        stats.append(sr_func(pd.Series(buf[:n])))
    stats = np.array([s for s in stats if np.isfinite(s)])
    if len(stats) == 0:
        return (float("nan"), float("nan"))
    lo = float(np.quantile(stats, (1-ci)/2))
    hi = float(np.quantile(stats, 1-(1-ci)/2))
    return (lo, hi)

def main():
    p = argparse.ArgumentParser(description="Stress-Day Evaluator")
    p.add_argument("--csv", required=True, help="Daily CSV: date, ret, (mkt_ret), (orders), (rt_cost_bps)")
    p.add_argument("--threshold_pct", type=float, default=95.0, help="Top X%% by |mkt_ret| marked as stress")
    p.add_argument("--out", default="stress_eval.json")
    args = p.parse_args()

    df = pd.read_csv(args.csv)
    df["date"] = pd.to_datetime(df["date"])
    base = "mkt_ret" if "mkt_ret" in df.columns else "ret"
    thr = df[base].abs().quantile(args.threshold_pct/100.0)
    df["is_stress"] = (df[base].abs() >= thr)

    out = {}
    for label, sub in [("normal", df[~df["is_stress"]]), ("stress", df[df["is_stress"]])]:
        r = sub["ret"].astype(float)
        metrics = {
            "n_days": int(sub.shape[0]),
            "nw_sharpe": newey_west_sharpe(r),
            "ann_vol": ann_vol(r),
            "orders_median": float(sub["orders"].median()) if "orders" in sub.columns else float("nan"),
            "orders_p90": float(sub["orders"].quantile(0.90)) if "orders" in sub.columns else float("nan"),
            "orders_max": float(sub["orders"].max()) if "orders" in sub.columns else float("nan"),
            "median_rt_cost_bps": float(sub["rt_cost_bps"].median()) if "rt_cost_bps" in sub.columns else float("nan"),
        }
        lo, hi = block_boot_ci(lambda x: newey_west_sharpe(x), r, block_len=10, n_boot=2000, ci=0.95)
        metrics["nw_sharpe_ci95"] = [lo, hi]
        out[label] = metrics

    # Sharpe delta when removing stress days
    out["delta_nw_sharpe_excluding_stress"] = float(out["normal"]["nw_sharpe"] - newey_west_sharpe(df["ret"]))

    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2)
    print(json.dumps(out, indent=2))

if __name__ == "__main__":
    main()
