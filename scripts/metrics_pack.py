# scripts/metrics_pack.py
from __future__ import annotations
import numpy as np
import pandas as pd

def _safe_series(x: pd.Series) -> pd.Series:
    x = pd.Series(x).astype(float)
    x = x.replace([np.inf, -np.inf], np.nan).dropna()
    return x

def kpis_from_equity(equity: pd.Series, rf: float = 0.0, freq: int = 252) -> dict:
    eq = _safe_series(equity)
    if eq.empty:
        return {"CAGR": 0.0, "Sharpe": 0.0, "MaxDD": 0.0, "Volatility": 0.0, "TotalReturn": 0.0}
    eq = eq.clip(lower=1e-9)
    returns = eq.pct_change().fillna(0.0)
    total_ret = float(eq.iloc[-1] / eq.iloc[0] - 1.0)
    cagr = float((eq.iloc[-1] / eq.iloc[0]) ** (freq / max(1, len(eq))) - 1.0)
    vol = float(returns.std(ddof=0) * np.sqrt(freq))
    sharpe = float(0.0 if vol == 0 else (returns.mean() * freq - rf) / vol)

    # Max drawdown
    roll_max = eq.cummax()
    dd = (eq / roll_max) - 1.0
    maxdd = float(dd.min())  # in [-1, 0]

    return {"CAGR": cagr, "Sharpe": sharpe, "MaxDD": maxdd, "Volatility": vol, "TotalReturn": total_ret}

def alpha_vs_bench(port_eq: pd.Series, bench_eq: pd.Series, freq: int = 252) -> dict:
    p = _safe_series(port_eq).align(_safe_series(bench_eq), join="inner")[0]
    b = _safe_series(bench_eq).align(_safe_series(port_eq), join="inner")[0]
    if len(p) < 2 or len(b) < 2:
        return {"Alpha_AR": 0.0, "Alpha_Sharpe": 0.0, "HitRate_vs_Bench": 0.5, "Beta": 0.0, "TrackingError": 0.0}
    pr = p.pct_change().fillna(0.0)
    br = b.pct_change().fillna(0.0)

    # Beta via covariance
    cov = np.cov(pr, br, ddof=0)
    beta = 0.0 if cov[1,1] == 0 else cov[0,1] / cov[1,1]

    # Alpha_AR (Jensen's alpha annualized)
    alpha_ar = float((pr.mean() - beta * br.mean()) * freq)

    # Tracking error & alpha Sharpe
    active = pr - br
    te = float(active.std(ddof=0) * np.sqrt(freq))
    alpha_sharpe = float(0.0 if te == 0 else (active.mean() * freq) / te)

    hit = float((pr > br).mean()) if len(pr) else 0.5
    return {"Alpha_AR": alpha_ar, "Alpha_Sharpe": alpha_sharpe, "HitRate_vs_Bench": hit, "Beta": float(beta), "TrackingError": te}

def equal_weight_benchmark(prices_long: pd.DataFrame, symbols: list[str]) -> pd.Series:
    # prices_long: ['date','symbol','adj_close']
    df = prices_long[prices_long["symbol"].isin(symbols)].copy()
    wide = df.pivot(index="date", columns="symbol", values="adj_close").sort_index().ffill().dropna(how="all")
    weights = np.ones(len(wide.columns)) / max(1, len(wide.columns))
    rets = wide.pct_change().fillna(0.0).dot(weights)
    eq = (1.0 + rets).cumprod()
    return eq.rename("eq_ew")


















