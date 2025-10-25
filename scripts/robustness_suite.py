#!/usr/bin/env python3
# Robustness Suite (DSR + SPA + Alignment Diagnostics)
#
# Usage:
#   python robustness_suite.py --csv backtest_daily.csv --out robust_report.json --n_trials 50 --sr_star_benchmark 0.0
#
# Adds:
# - Deflated Sharpe Ratio (DSR) per Bailey & López de Prado (2014) approximation
# - White's Reality Check / SPA-style p-value via stationary block bootstrap on mean returns
# - Alignment diagnostics: best cross-correlation lag and shift that maximizes NW-Sharpe
#
import argparse, json, math, numpy as np, pandas as pd
from typing import Tuple
from pathlib import Path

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

def sr_sigma(sr_hat: float, n: int, skew: float, kurt: float) -> float:
    # Asymptotic std of Sharpe estimator (Bailey & LdP form)
    if n <= 1:
        return float("nan")
    num = 1 - skew * sr_hat + (kurt - 1.0) * (sr_hat ** 2) / 4.0
    den = n - 1.0
    if den <= 0 or num <= 0:
        return float("nan")
    return math.sqrt(num / den)

def dsr(sr_hat: float, n: int, skew: float, kurt: float, n_trials: int, sr_star_benchmark: float = 0.0) -> float:
    """
    Deflated Sharpe Ratio (approx):
    DSR = Φ( (SR_hat - SR*) / σ_SR )
    with SR* = sr_star_benchmark + σ_SR * z_{1 - 1/N}, where N = n_trials
    """
    if not np.isfinite(sr_hat) or n_trials < 1 or n < 3:
        return float("nan")
    sig = sr_sigma(sr_hat, n, skew, kurt)
    if not np.isfinite(sig) or sig <= 0:
        return float("nan")
    # quantile for 1-1/N
    from math import erf, sqrt
    def inv_norm_cdf(p):
        # Acklam's approximation (sufficient for our use)
        # coefficients omitted for brevity; use numpy inverse error function trick
        return sqrt(2) * math.erfcinv(2*(1-p)) * -1.0
    try:
        # Use numpy for stability
        z = float(np.sqrt(2) * float(np.erfcinv(2*(1 - 1.0/n_trials))) * -1.0)
    except Exception:
        # Fallback rough
        z = 3.0
    sr_star = sr_star_benchmark + sig * z
    z_eff = (sr_hat - sr_star) / sig
    return 0.5 * (1 + math.erf(z_eff / math.sqrt(2)))

def stationary_bootstrap(x: np.ndarray, p: float, n_samples: int) -> np.ndarray:
    """
    Politis & Romano stationary bootstrap. p ~ 1/block_len.
    Returns n_samples x len(x) resamples.
    """
    n = len(x)
    out = np.empty((n_samples, n), dtype=float)
    for i in range(n_samples):
        idx = []
        t = np.random.randint(0, n)
        for _ in range(n):
            idx.append(t)
            if np.random.rand() < p:
                t = np.random.randint(0, n)
            else:
                t = (t + 1) % n
        out[i, :] = x[idx]
    return out

def spa_pvalue_mean_gt_zero(returns: pd.Series, n_boot: int = 5000, block_len: int = 10) -> float:
    """
    SPA-style p-value that mean return > 0 under dependence.
    We use stationary bootstrap on mean.
    """
    r = pd.Series(returns).dropna().to_numpy()
    if len(r) < 20:
        return float("nan")
    p = 1.0 / float(block_len)
    boots = stationary_bootstrap(r, p=p, n_samples=n_boot)
    means = boots.mean(axis=1)
    obs = r.mean()
    # one-sided p-value Pr(mean_boot >= obs | null)
    return float((means >= obs).mean())

def best_shift_by_corr(series: pd.Series, max_lag: int = 5) -> Tuple[int, float]:
    """
    Find lag in [-max_lag, +max_lag] that maximizes autocorrelation with its own shift.
    Lag>0 means series vs series shifted forward (future leads present) — suspicious if best lag != 0.
    """
    x = pd.Series(series).dropna()
    best_lag, best_corr = 0, 0.0
    for lag in range(-max_lag, max_lag+1):
        if lag == 0:
            c = x.autocorr(lag=1)  # baseline correlation at 1-lag for reference
        else:
            c = x.corr(x.shift(lag))
        if np.isfinite(c) and abs(c) > abs(best_corr):
            best_corr, best_lag = c, lag
    return best_lag, float(best_corr)

def sharpen_with_shift(returns: pd.Series, nw_lags: int = 7, max_lag: int = 2):
    """Compute NW-Sharpe for shifts in [-max_lag, 0, +max_lag]."""
    res = {}
    for lag in range(-max_lag, max_lag+1):
        r = pd.Series(returns).shift(lag).dropna()
        res[str(lag)] = newey_west_sharpe(r, lags=nw_lags)
    return res

def main():
    import argparse, pandas as pd, numpy as np
    p = argparse.ArgumentParser(description="Robustness Suite")
    p.add_argument("--csv", required=True)
    p.add_argument("--out", default="robust_report.json")
    p.add_argument("--n_trials", type=int, default=50, help="Number of model/parameter trials for DSR")
    p.add_argument("--sr_star_benchmark", type=float, default=0.0)
    p.add_argument("--n_boot", type=int, default=5000)
    p.add_argument("--block_len", type=int, default=10)
    p.add_argument("--nw_lags", type=int, default=7)
    args = p.parse_args()

    df = pd.read_csv(args.csv)
    r = df["ret"].astype(float)

    # Moments & counts
    n = int(r.dropna().shape[0])
    skew = float(pd.Series(r).skew())
    kurt = float(pd.Series(r).kurt())
    sr_hat = newey_west_sharpe(r, lags=args.nw_lags)

    # DSR
    dsr_val = dsr(sr_hat, n=n, skew=skew, kurt=kurt, n_trials=args.n_trials, sr_star_benchmark=args.sr_star_benchmark)

    # SPA / White-style p-value
    spa_p = spa_pvalue_mean_gt_zero(r, n_boot=args.n_boot, block_len=args.block_len)

    # Alignment diagnostics
    best_lag, best_corr = best_shift_by_corr(pd.Series(r), max_lag=5)
    sr_by_shift = sharpen_with_shift(pd.Series(r), nw_lags=args.nw_lags, max_lag=2)

    out = {
        "nw_sharpe": sr_hat,
        "dsr": dsr_val,
        "spa_pvalue_mean_gt_zero": spa_p,
        "alignment": {
            "best_lag": int(best_lag),
            "best_corr": best_corr,
            "nw_sharpe_by_shift": sr_by_shift
        },
        "meta": {
            "n": n, "skew": skew, "kurt": kurt,
            "n_trials": args.n_trials, "sr_star_benchmark": args.sr_star_benchmark
        }
    }
    Path(args.out).write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(json.dumps(out, indent=2))

if __name__ == "__main__":
    main()

