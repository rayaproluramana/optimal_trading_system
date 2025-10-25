#!/usr/bin/env python3
# Trading Ops Rolling Validation Harness (Oct-2025)
#
# Inputs: CSV or DataFrame with columns:
#   - date (YYYY-MM-DD)
#   - ret (decimal daily net return, e.g., 0.003 = 30 bps)
#   - orders (int)
#   - rt_cost_bps (float, bps)
#
# Usage:
#   python trading_ops_validator.py --csv backtest_daily.csv --config ops_config.yaml
#
# Output:
#   validation_report.json with aggregate metrics, checks, and suggested patch.

import argparse
import json
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List

import numpy as np
import pandas as pd


def newey_west_sharpe(returns: pd.Series, lags: int = 7, annualization: int = 252) -> float:
    """Newey–West adjusted Sharpe ratio."""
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
    windows = []
    for start in range(0, max(0, len(df) - window + 1), step):
        chunk = df.iloc[start:start+window]
        if len(chunk) == window:
            windows.append(chunk.copy())
    return windows


def window_metrics(sub: pd.DataFrame, nw_lags: int = 7) -> Dict[str, float]:
    r = sub["ret"]
    out = {
        "nw_sharpe": newey_west_sharpe(r, lags=nw_lags),
        "vol_annual": ann_vol(r),
        "orders_per_day": float(sub["orders"].sum()) / float(len(sub)) if "orders" in sub else float("nan"),
        "median_rt_cost_bps": float(sub["rt_cost_bps"].median()) if "rt_cost_bps" in sub else float("nan"),
    }
    # Define catastrophic as NW Sharpe < 0 (adjust per your internal standard)
    out["catastrophic"] = 1 if (np.isfinite(out["nw_sharpe"]) and out["nw_sharpe"] < 0) else 0
    return out


def evaluate(df: pd.DataFrame, windows: List[int], step: int, nw_lags: int, pass_bands: PassBands) -> Dict:
    rows = []
    for w in windows:
        for sub in rolling_windows(df, window=w, step=step):
            rows.append({"window": w, **window_metrics(sub, nw_lags=nw_lags)})
    per_window = pd.DataFrame(rows)
    if per_window.empty:
        raise ValueError("No windows produced. Check data length vs windows/step.")

    # Aggregations
    median_nw = float(per_window["nw_sharpe"].median())
    p25_nw = float(per_window["nw_sharpe"].quantile(0.25))
    median_vol = float(per_window["vol_annual"].median())
    median_orders = float(per_window["orders_per_day"].median())
    median_cost = float(per_window["median_rt_cost_bps"].median())
    catastrophic_windows = int(per_window["catastrophic"].sum())

    checks = {
        "median_nw_sharpe_pass": median_nw >= pass_bands.median_nw_sharpe_min,
        "p25_nw_sharpe_pass": p25_nw >= pass_bands.p25_nw_sharpe_min,
        "vol_annual_pass": (median_vol >= pass_bands.vol_annual_min) and (median_vol <= pass_bands.vol_annual_max),
        "orders_per_day_pass": median_orders <= pass_bands.orders_per_day_max,
        "median_rt_cost_bps_pass": median_cost <= pass_bands.median_rt_cost_bps_max,
        "catastrophic_windows_pass": catastrophic_windows <= pass_bands.catastrophic_windows_max,
    }

    aggregate = {
        "median_nw_sharpe": median_nw,
        "p25_nw_sharpe": p25_nw,
        "median_vol_annual": median_vol,
        "median_orders_per_day": median_orders,
        "median_rt_cost_bps": median_cost,
        "catastrophic_windows": catastrophic_windows,
    }

    return {
        "per_window": per_window.to_dict(orient="records"),
        "aggregate": aggregate,
        "checks": checks,
        "overall_pass": bool(all(checks.values())),
    }


def suggest_patch(aggregate: Dict[str, float], checks: Dict[str, bool], current_cfg: Dict) -> Dict:
    cfg = json.loads(json.dumps(current_cfg))  # deep copy

    exec_cfg = cfg.get("execution", {})
    risk_cfg = cfg.get("risk", {})

    # Orders/cost high → +10 bps epsilon or adv_cap_p95 −0.005
    if not checks.get("orders_per_day_pass", True) or not checks.get("median_rt_cost_bps_pass", True):
        exec_cfg["rebalance_epsilon_bps"] = int(exec_cfg.get("rebalance_epsilon_bps", 150)) + 10
        if (aggregate.get("median_rt_cost_bps", 0) > 40) or (aggregate.get("median_orders_per_day", 0) > 4):
            exec_cfg["adv_cap_p95"] = round(float(exec_cfg.get("adv_cap_p95", 0.070)) - 0.005, 3)

    # Vol <10% → raise vol_target_annual to 0.20; ensure scaler can step up
    if (not checks.get("vol_annual_pass", True)) and (aggregate.get("median_vol_annual", 1.0) < 0.10):
        risk_cfg["vol_target_annual"] = 0.20
        if float(risk_cfg.get("max_scale_step_up", 0.50)) < 0.50:
            risk_cfg["max_scale_step_up"] = 0.50

    cfg["execution"] = exec_cfg
    cfg["risk"] = risk_cfg
    return cfg


def load_config(path: Path) -> Dict:
    import yaml
    with open(path, "r", encoding="utf-8") as f:
        data = yaml.safe_load(f)
    return {
        "execution": data.get("execution", {}),
        "positions": data.get("positions", {}),
        "risk": data.get("risk", {}),
        "validation": data.get("validation", {}),
    }


def main():
    parser = argparse.ArgumentParser(description="Trading Ops Rolling Validation Harness (Oct-2025)")
    parser.add_argument("--csv", type=str, required=True, help="Input daily CSV with columns: date, ret, orders, rt_cost_bps")
    parser.add_argument("--config", type=str, default="ops_config.yaml", help="Path to ops_config.yaml")
    parser.add_argument("--out", type=str, default="validation_report.json", help="Path to write JSON report")
    args = parser.parse_args()

    df = pd.read_csv(args.csv)
    if "date" in df.columns:
        df["date"] = pd.to_datetime(df["date"])
        df = df.sort_values("date").reset_index(drop=True)

    required = ["ret", "orders", "rt_cost_bps"]
    missing = [c for c in required if c not in df.columns]
    if missing:
        raise ValueError(f"Missing required columns: {missing}")

    cfg = load_config(Path(args.config))
    val = cfg.get("validation", {})
    windows = val.get("windows", [63, 126])
    step = int(val.get("step", 21))
    nw_lags = int(val.get("nw_lags", 7))

    bands = PassBands(
        median_nw_sharpe_min=float(val.get("pass_bands", {}).get("median_nw_sharpe_min", 1.2)),
        p25_nw_sharpe_min=float(val.get("pass_bands", {}).get("p25_nw_sharpe_min", 0.6)),
        vol_annual_min=float(val.get("pass_bands", {}).get("vol_annual_min", 0.10)),
        vol_annual_max=float(val.get("pass_bands", {}).get("vol_annual_max", 0.15)),
        orders_per_day_max=float(val.get("pass_bands", {}).get("orders_per_day_max", 4)),
        median_rt_cost_bps_max=float(val.get("pass_bands", {}).get("median_rt_cost_bps_max", 40)),
        catastrophic_windows_max=int(val.get("pass_bands", {}).get("catastrophic_windows_max", 0)),
    )

    report = evaluate(df, windows=windows, step=step, nw_lags=nw_lags, pass_bands=bands)
    patched_cfg = suggest_patch(report["aggregate"], report["checks"], cfg)

    out = {
        "summary": {
            "overall_pass": report["overall_pass"],
            **report["aggregate"],
        },
        "checks": report["checks"],
        "windows_evaluated": len(report["per_window"]),
        "suggested_patch": patched_cfg,
    }

    out_path = Path(args.out)
    out_path.write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
