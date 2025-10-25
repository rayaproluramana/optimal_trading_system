#!/usr/bin/env python3
# Trading Ops Validation – Robust Sharpe Confidence (v2)
#
# Adds:
# - Probabilistic Sharpe Ratio (PSR) per Bailey & Lopez de Prado (2012)
# - Block-bootstrap 95% CI for Newey–West Sharpe
# - Perturbation tests: ±1D trade delay, sign-flip placebo
# - Optional benchmark (market) to compute Information Ratio and market beta
#
# Usage:
#   python trading_ops_validator_v2.py --csv backtest_daily.csv --config ops_config.yaml --out validation_report.json
#
# Expected CSV columns (daily):
#   date, ret, orders, rt_cost_bps
# Optional columns:
#   mkt_ret (benchmark return to compute alpha/IR)
#   regime (risk_on/chop/risk_off) for per-regime slices

import argparse, json, math, random
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np
import pandas as pd


def newey_west_sharpe(returns: pd.Series, lags: int = 7, annualization: int = 252) -> float:
    r = pd.Series(returns).dropna()
    if len(r) < max(10, lags + 2):
        return float("nan")
    mu = r.mean()
    # Autocovariance with Bartlett weights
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


def psr(sr_hat: float, n: int, skew: float, kurt: float, sr_benchmark: float = 0.0) -> float:
    """
    Probabilistic Sharpe Ratio (PSR): Probability that true Sharpe > sr_benchmark.
    Bailey & Lopez de Prado (2012).
    """
    if not np.isfinite(sr_hat) or n < 3:
        return float("nan")
    numer = (sr_hat - sr_benchmark) * math.sqrt(n - 1)
    denom = math.sqrt(1 - skew * sr_hat + (kurt - 1) / 4.0 * (sr_hat ** 2))
    if denom <= 0 or not np.isfinite(denom):
        return float("nan")
    z = numer / denom
    # CDF of standard normal without scipy
    return 0.5 * (1 + math.erf(z / math.sqrt(2)))


def sample_skew_kurt(returns: pd.Series) -> Tuple[float, float]:
    r = pd.Series(returns).dropna()
    return float(r.skew()), float(r.kurt())  # pandas uses Fisher's definition for kurtosis


def moving_block_bootstrap(series: pd.Series, block_len: int, n_samples: int) -> np.ndarray:
    """
    Simple moving block bootstrap that preserves local autocorrelation.
    Returns n_samples x len(series) resampled arrays.
    """
    x = series.to_numpy()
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
    """Return (point_estimate, lo, hi) for NW-Sharpe via block bootstrap."""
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


@dataclass
class PassBands:
    median_nw_sharpe_min: float = 1.2
    p25_nw_sharpe_min: float = 0.6
    vol_annual_min: float = 0.10
    vol_annual_max: float = 0.15
    orders_per_day_max: float = 4.0
    median_rt_cost_bps_max: float = 40.0
    catastrophic_windows_max: int = 0


def rolling_windows(df: pd.DataFrame, window: int, step: int) -> List[pd.DataFrame]:
    out = []
    for start in range(0, max(0, len(df) - window + 1), step):
        sub = df.iloc[start:start+window]
        if len(sub) == window:
            out.append(sub.copy())
    return out


def window_metrics(sub: pd.DataFrame, nw_lags: int = 7) -> Dict[str, float]:
    r = sub["ret"]
    m = {
        "nw_sharpe": newey_west_sharpe(r, lags=nw_lags),
        "vol_annual": ann_vol(r),
        "orders_per_day": float(sub["orders"].sum()) / float(len(sub)) if "orders" in sub else float("nan"),
        "median_rt_cost_bps": float(sub["rt_cost_bps"].median()) if "rt_cost_bps" in sub else float("nan"),
    }
    m["catastrophic"] = 1 if (np.isfinite(m["nw_sharpe"]) and m["nw_sharpe"] < 0) else 0
    return m


def evaluate(df: pd.DataFrame, windows: List[int], step: int, nw_lags: int, pass_bands: PassBands) -> Dict:
    rows = []
    for w in windows:
        for sub in rolling_windows(df, window=w, step=step):
            rows.append({"window": w, **window_metrics(sub, nw_lags=nw_lags)})
    per_window = pd.DataFrame(rows)
    if per_window.empty:
        raise ValueError("No windows produced; check data length vs windows/step.")

    agg = {
        "median_nw_sharpe": float(per_window["nw_sharpe"].median()),
        "p25_nw_sharpe": float(per_window["nw_sharpe"].quantile(0.25)),
        "median_vol_annual": float(per_window["vol_annual"].median()),
        "median_orders_per_day": float(per_window["orders_per_day"].median()),
        "median_rt_cost_bps": float(per_window["median_rt_cost_bps"].median()),
        "catastrophic_windows": int(per_window["catastrophic"].sum()),
    }
    checks = {
        "median_nw_sharpe_pass": agg["median_nw_sharpe"] >= pass_bands.median_nw_sharpe_min,
        "p25_nw_sharpe_pass": agg["p25_nw_sharpe"] >= pass_bands.p25_nw_sharpe_min,
        "vol_annual_pass": (agg["median_vol_annual"] >= pass_bands.vol_annual_min) and (agg["median_vol_annual"] <= pass_bands.vol_annual_max),
        "orders_per_day_pass": agg["median_orders_per_day"] <= pass_bands.orders_per_day_max,
        "median_rt_cost_bps_pass": agg["median_rt_cost_bps"] <= pass_bands.median_rt_cost_bps_max,
        "catastrophic_windows_pass": agg["catastrophic_windows"] <= pass_bands.catastrophic_windows_max,
    }
    return {
        "per_window": per_window.to_dict(orient="records"),
        "aggregate": agg,
        "checks": checks,
        "overall_pass": bool(all(checks.values())),
    }


def perturbation_tests(r: pd.Series, nw_lags: int = 7) -> Dict[str, float]:
    r = pd.Series(r).dropna()
    # +1D and -1D trade-delay (circular)
    plus1 = r.shift(1).fillna(r.iloc[-1])  # assume you got filled next day
    minus1 = r.shift(-1).fillna(r.iloc[0]) # assume anticipatory (placebo)
    # Sign-flip placebo
    flipped = -r
    return {
        "nw_sharpe_base": newey_west_sharpe(r, nw_lags),
        "nw_sharpe_delay_plus1": newey_west_sharpe(plus1, nw_lags),
        "nw_sharpe_delay_minus1": newey_west_sharpe(minus1, nw_lags),
        "nw_sharpe_sign_flipped": newey_west_sharpe(flipped, nw_lags),
    }


def optional_benchmark_stats(df: pd.DataFrame, annualization: int = 252) -> Dict[str, float]:
    if "mkt_ret" not in df.columns:
        return {}
    x = df["mkt_ret"].astype(float)
    y = df["ret"].astype(float)
    if x.isna().all() or y.isna().all():
        return {}
    # OLS beta/alpha
    xm, ym = x.mean(), y.mean()
    beta = float(np.cov(x, y, ddof=1)[0,1] / np.var(x, ddof=1)) if np.var(x, ddof=1) > 0 else float("nan")
    alpha = float(ym - beta * xm)
    # Information Ratio on residuals
    resid = y - beta * x
    ir = newey_west_sharpe(resid, lags=7, annualization=annualization)  # IR as NW-Sharpe of alpha stream
    return {"beta_to_mkt": beta, "alpha_daily": alpha, "information_ratio": ir}


def main():
    import yaml
    p = argparse.ArgumentParser(description="Robust Sharpe Confidence Validator (v2)")
    p.add_argument("--csv", required=True, help="Daily CSV with columns: date, ret, orders, rt_cost_bps; optional mkt_ret, regime")
    p.add_argument("--config", default="ops_config.yaml")
    p.add_argument("--out", default="validation_report.json")
    p.add_argument("--psr_benchmark", type=float, default=1.5, help="Sharpe benchmark for PSR (default 1.5)")
    p.add_argument("--boot", type=int, default=2000, help="Bootstrap samples for CI")
    p.add_argument("--block", type=int, default=10, help="Block length for bootstrap")
    args = p.parse_args()

    df = pd.read_csv(args.csv)
    if "date" in df.columns:
        df["date"] = pd.to_datetime(df["date"])
        df = df.sort_values("date").reset_index(drop=True)

    for c in ["ret", "orders", "rt_cost_bps"]:
        if c not in df.columns:
            raise ValueError(f"Missing required column: {c}")

    with open(args.config, "r", encoding="utf-8") as f:
        cfg_raw = yaml.safe_load(f)
    cfg = {
        "execution": cfg_raw.get("execution", {}),
        "positions": cfg_raw.get("positions", {}),
        "risk": cfg_raw.get("risk", {}),
        "validation": cfg_raw.get("validation", {}),
    }
    val = cfg["validation"]
    windows = val.get("windows", [63, 126])
    step = int(val.get("step", 21))
    nw_lags = int(val.get("nw_lags", 7))

    # Primary rolling-window evaluation
    bands = PassBands(
        median_nw_sharpe_min=float(val.get("pass_bands", {}).get("median_nw_sharpe_min", 1.2)),
        p25_nw_sharpe_min=float(val.get("pass_bands", {}).get("p25_nw_sharpe_min", 0.6)),
        vol_annual_min=float(val.get("pass_bands", {}).get("vol_annual_min", 0.10)),
        vol_annual_max=float(val.get("pass_bands", {}).get("vol_annual_max", 0.15)),
        orders_per_day_max=float(val.get("pass_bands", {}).get("orders_per_day_max", 4)),
        median_rt_cost_bps_max=float(val.get("pass_bands", {}).get("median_rt_cost_bps_max", 40)),
        catastrophic_windows_max=int(val.get("pass_bands", {}).get("catastrophic_windows_max", 0)),
    )
    eval_out = evaluate(df, windows=windows, step=step, nw_lags=nw_lags, pass_bands=bands)

    # Global Sharpe diagnostics on entire sample
    r = df["ret"].astype(float)
    sr_point, sr_lo, sr_hi = nw_sharpe_ci(r, lags=nw_lags, block_len=args.block, n_boot=args.boot)
    skew, kurt = sample_skew_kurt(r)
    n = int(r.dropna().shape[0])
    psr_val = psr(sr_point, n=n, skew=skew, kurt=kurt, sr_benchmark=args.psr_benchmark)

    # Perturbation sanity checks
    pert = perturbation_tests(r, nw_lags=nw_lags)

    # Optional benchmark/IR
    bench = optional_benchmark_stats(df)

    report = {
        "summary": {
            **eval_out["aggregate"],
            "overall_pass": eval_out["overall_pass"],
        },
        "checks": eval_out["checks"],
        "windows_evaluated": len(eval_out["per_window"]),
        "nw_sharpe_point": sr_point,
        "nw_sharpe_ci95": [sr_lo, sr_hi],
        "psr_vs_benchmark": {
            "benchmark_sr": args.psr_benchmark,
            "psr_probability_true_sr_above_benchmark": psr_val
        },
        "perturbation_tests": pert,
        "benchmark_diagnostics": bench,
    }

    Path(args.out).write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()

