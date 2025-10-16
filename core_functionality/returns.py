"""
Returns Normalization Module
============================

Single source of truth for decimal returns calculation.
Prevents percent-scaled returns from leaking downstream.
"""

from __future__ import annotations
import numpy as np
import pandas as pd


def calc_decimal_returns_from_prices(close, adj_close=None, method="simple"):
    """
    Returns wide [date x symbol] of *decimal* daily returns using adjusted close when available.
    - Uses adj_close for P&L/IC calculations to handle corporate actions
    - Falls back to close if adj_close not available
    - method="simple" => pct_change()
    - method="log"    => log returns
    """
    px = adj_close if adj_close is not None else close  # prefer adjusted for P&L/IC
    px = px.sort_index()

    if method == "simple":
        r = px.pct_change()
    elif method == "log":
        r = np.log(px).diff()
    else:
        raise ValueError(f"Unknown method: {method}")

    # Robust percent→decimal detection (whole-frame)
    q01, q99 = r.quantile(0.01, numeric_only=True), r.quantile(0.99, numeric_only=True)
    suspect_percent = (q99 > 0.5).any() or (q01 < -0.5).any()

    if suspect_percent:
        r = r / 100.0

    # Column-level sanity (in case a few columns were %)
    med_abs = r.abs().median()
    cols_percent = med_abs[med_abs > 0.5].index  # >50% typical day is implausible
    if len(cols_percent) > 0:
        r[cols_percent] = r[cols_percent] / 100.0

    # Final sanity: no infinities, dtype float64
    r = r.replace([np.inf, -np.inf], np.nan).astype("float64")
    return r


def detect_corporate_actions(rets, threshold=0.60):
    """
    Detect potential corporate action days where returns exceed threshold.
    Returns DataFrame with boolean mask of extreme return days.
    """
    extreme = rets.abs() > threshold
    return extreme


def neutralize_corporate_action_positions(weights_exec, rets, ca_mask):
    """
    Zero out positions on detected corporate action days to prevent P&L spikes.
    """
    weights_exec = weights_exec.copy()
    rets = rets.copy()

    # Zero exposure for t-1 so P&L on t is flat
    weights_exec[ca_mask] = 0.0
    rets[ca_mask] = 0.0

    return weights_exec, rets


def generate_ca_report(ca_mask, symbols=None):
    """
    Generate corporate action report for detected extreme return days.
    """
    if not ca_mask.any().any():
        return pd.DataFrame(columns=["symbol", "date", "return"])

    ca_dates = ca_mask[ca_mask.any(axis=1)].index
    ca_symbols = ca_mask.columns[ca_mask.any(axis=0)]

    report_data = []
    for date in ca_dates:
        for symbol in ca_symbols:
            if ca_mask.loc[date, symbol]:
                report_data.append(
                    {
                        "symbol": symbol,
                        "date": date,
                        "return": "extreme",  # Could add actual return value if needed
                    }
                )

    return pd.DataFrame(report_data)


def calc_decimal_returns(close: pd.DataFrame, method: str = "simple") -> pd.DataFrame:
    """
    Returns wide [date x symbol] of *decimal* daily returns.
    - method="simple" => pct_change()
    - method="log"    => log returns
    Auto-normalizes if inputs are accidentally in % units.
    """
    return calc_decimal_returns_from_prices(close, adj_close=None, method=method)


def _print_return_diagnostics(r: pd.DataFrame):
    """Print return diagnostics to catch scaling issues early (ASCII-safe)."""
    import numpy as np

    # Defensive quantiles: mask NaN values before computing
    valid_r = np.asarray(r.stack()).astype(float)
    valid_r = valid_r[~np.isnan(valid_r)]
    if valid_r.size:
        q1, q50, q99 = np.quantile(valid_r, [0.01, 0.50, 0.99])
    else:
        q1 = q50 = q99 = np.nan
    print(f"Return quantiles (1%, 50%, 99%): [{q1:.6f}, {q50:.6f}, {q99:.6f}]")
    print("Any |r| > 100% daily? ", (r.abs() > 1.0).any().any())
    gt20_mask = (r.abs() > 0.2).any(axis=1)
    gt20_days = int(gt20_mask.sum())
    n_days = int(len(r)) if len(r) else 0
    pct = (gt20_days / n_days) if n_days else 0.0
    print(f"Days with |r| > 20%: {gt20_days}/{n_days} ({pct:.1%})")

    # Check for any remaining percent-scale leaks
    if (r.abs() > 1.0).any().any():
        print("WARNING: Detected returns > 100% - possible percent-scale leak!")
        extreme_cols = r.columns[(r.abs() > 1.0).any()]
        print(f"   Problematic columns: {list(extreme_cols)}")
