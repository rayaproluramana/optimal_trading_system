"""
Unified Metrics Reporting
=========================

Forces EB, returns, and IC to read from the same canonical weight path.
Eliminates analytics drift by ensuring object identity.

Robust metrics calculation with proper math instead of hard caps.
"""

import numpy as np
import pandas as pd
from .schema_utils import ensure_symbol_date_cols, to_utc_date
from .portfolio_post import canonicalize_weights
from .metrics_utils import nanmin_or, nanmax_or, nanmean_or, nanstd_or, nansum_or


def compute_equity_and_dd(port_ret: pd.Series):
    """Compute drawdown on EQUITY (not daily returns) — no caps"""
    r = port_ret.dropna().astype("float64")
    # sanity: daily returns must be finite and reasonable
    if not np.isfinite(r).all():
        raise ValueError("Non-finite daily returns detected")

    equity = (1.0 + r).cumprod()
    # prevent negative or zero due to data bugs; but don't cap — fail noisy runs
    if (equity <= 0).any():
        raise ValueError("Equity path reached <= 0; check returns scaling")

    running_max = np.maximum.accumulate(equity.values)
    dd = equity.values / running_max - 1.0
    max_dd = float(nanmin_or(dd))  # e.g., -0.012 = -1.2%
    return equity, max_dd


def compute_sharpe_daily(port_ret: pd.Series, trading_days=252, std_floor=1e-6, min_obs=42):
    """Robust Sharpe (no hard cap), with floors + minimum sample"""
    r = port_ret.dropna().astype("float64")
    if r.size < min_obs:
        return 0.0  # not enough data for a stable estimate
    std = r.std(ddof=1)
    if std < std_floor:
        return 0.0
    return float(nanmean_or(r.to_numpy()) / std * np.sqrt(trading_days))


def compute_total_return(port_ret: pd.Series):
    """Correct total return (no ±200% cap), and sanity checks"""
    r = port_ret.dropna().astype("float64")
    total = float((1.0 + r).prod() - 1.0)
    # sanity only; don't cap — fail if absurd
    if abs(total) > 5.0:  # > +500%/-500% in a quarter is almost surely a bug
        raise ValueError(f"Unrealistic total return {total:.2%}; check scaling")
    return total


def summarize_quarter(port_ret: pd.Series):
    """One canonical 'summarize quarter' that uses the correct math"""
    # P&L vector must already be w(t-1)*r(t) with costs subtracted
    equity, max_dd = compute_equity_and_dd(port_ret)
    sharpe = compute_sharpe_daily(port_ret)
    total = compute_total_return(port_ret)

    # diagnostics (optional but very useful)
    diag = {
        "days": int(port_ret.dropna().shape[0]),
        "ret_mean_bp": float(nanmean_or(port_ret.to_numpy()) * 1e4),  # in bps
        "ret_std_bp": float(nanstd_or(port_ret.to_numpy()) * 1e4),
        "pos_frac": float(nanmean_or((port_ret > 0).astype(float).to_numpy())),
        "zero_frac": float(nanmean_or((port_ret == 0).astype(float).to_numpy())),
    }
    return {"total": total, "sharpe": sharpe, "max_dd": max_dd, "diag": diag}


def cross_sectional_ic(scores_t: pd.Series, next_ret: pd.Series):
    """Compute Spearman IC properly: ranks at t vs returns t+1, same universe, PIT-safe"""
    s, r = scores_t.align(next_ret, join="inner")
    if len(s) < 30:
        return np.nan
    return float(s.rank(pct=True).corr(r.rank(pct=True), method="spearman"))


def _entropy_eb(weights_long: pd.DataFrame, eps: float = 1e-12) -> pd.Series:
    """EB = exp(Shannon entropy of |weights| normalized) per day"""
    w = ensure_symbol_date_cols(weights_long.copy())
    w["date"] = to_utc_date(w["date"])
    w = w.set_index(["date", "symbol"])["weight"].unstack("symbol").fillna(0.0)
    gross = w.abs().sum(axis=1)
    # safe normalize: EB=0 on zero-gross days (no NaNs)
    p = w.div(gross.replace(0, np.nan), axis=0).fillna(0.0)
    H = -(p * np.log(p.add(eps))).sum(axis=1)
    return np.exp(H).where(gross.gt(0.0), 0.0)


def compute_quarter_metrics(
    portfolio_weights: pd.DataFrame,
    returns_df: pd.DataFrame,
    traded_signal: pd.DataFrame,
) -> dict:
    """
    Enforce a single canonical calendar for EB, returns, and IC.
    Uses robust metrics calculation with proper math instead of hard caps.
    Uses calc_decimal_returns to ensure returns are in decimal format.
    - portfolio_weights: (symbol,date,weight[,_pre_kelly]) after neutrality
    - returns_df:       (symbol,date,ret_fwd)
    - traded_signal:    (symbol,date,signal_traded) same transforms as weights
    """
    from .returns import calc_decimal_returns, _print_return_diagnostics

    # 1) build canonical traded path (100% coverage)
    w_canon = canonicalize_weights(portfolio_weights, returns_df, use_post_kelly=True)

    # 2) align returns to the exact dates of w_canon
    r = ensure_symbol_date_cols(returns_df[["symbol", "date", "ret_fwd"]].copy())
    r["date"] = to_utc_date(r["date"])
    w_dates = pd.Index(w_canon["date"].unique(), name="date")
    r = r[r["date"].isin(w_dates)]

    # integrity: object identity at the date layer
    w_coverage = len(w_dates)
    r_coverage = r["date"].nunique()
    assert w_coverage == r_coverage, f"coverage drift: weights={w_coverage} vs returns={r_coverage}"

    # 3) daily portfolio return on the same calendar (W_t * ret_fwd_t)
    w = (
        w_canon.set_index(["symbol", "date"])["weight"]
        .unstack("symbol")
        .reindex(w_dates)
        .fillna(0.0)
    )

    # Use calc_decimal_returns for proper scaling (single source of truth)
    # Reconstruct close prices from returns_df if available, otherwise use ret_fwd directly
    if "close" in returns_df.columns:
        close_wide = (
            returns_df.set_index(["symbol", "date"])["close"]
            .unstack("symbol")
            .reindex(w_dates)
            .fillna(0.0)
        )
        r_wide = calc_decimal_returns(close_wide)
        _print_return_diagnostics(r_wide)
    else:
        # Fallback: use ret_fwd directly but ensure it's decimal
        r_wide = (
            r.set_index(["symbol", "date"])["ret_fwd"]
            .unstack("symbol")
            .reindex(w_dates)
            .fillna(0.0)
        )
        # Check if ret_fwd looks like percent-scale and normalize
        if nanmax_or(r_wide.abs().to_numpy()) > 1.0:  # Any return > 100%
            print("⚠️  WARNING: ret_fwd appears to be in percent format, normalizing...")
            r_wide = r_wide / 100.0

    pnl = (w * r_wide).sum(axis=1)

    # 4) Use robust metrics calculation (no hard caps)
    metrics = summarize_quarter(pnl)

    # Propagate NaN Sharpe when coverage is low (so summary prints 'nan')
    try:
        gross_series = w.abs().sum(axis=1)
        coverage = float((gross_series > 1e-9).mean())
        if coverage < 0.50:
            metrics["sharpe"] = np.nan
            if "diag" in metrics and isinstance(metrics["diag"], dict):
                metrics["diag"]["reason"] = f"coverage={coverage:.1%} < 50%"
    except Exception:
        coverage = np.nan

    # 5) EB from the same weight path
    eb = _entropy_eb(w_canon)
    eb_mean = nanmean_or(eb.replace([np.inf, -np.inf], np.nan).fillna(0.0).to_numpy())

    # 6) IC on *traded* signal (same calendar, same cross-section)
    sig = ensure_symbol_date_cols(traded_signal.copy())
    sig["date"] = to_utc_date(sig["date"])
    sig = (
        sig.set_index(["symbol", "date"])["signal_traded"]
        .unstack("symbol")
        .reindex(w_dates)
        .fillna(0.0)
    )
    # cross-sectional Spearman each day
    from scipy.stats import spearmanr

    def _cs_ic(row_sig, row_ret):
        # mask symbols present on both
        mask = ~(row_sig.isna() | row_ret.isna())
        if mask.sum() < 5:
            return np.nan
        return spearmanr(row_sig[mask], row_ret[mask]).correlation

    if len(w_dates) == 0:
        ic_series = pd.Series(dtype=float)
    else:
        # Use make_unique_columns to avoid duplicate key errors
        from core_functionality.metrics_utils import make_unique_columns

        ic_data = []
        for d in w_dates:
            ic_val = _cs_ic(sig.loc[d], r_wide.loc[d])
            ic_data.append(pd.Series(ic_val, index=[d]))

        if ic_data:
            ic_series = pd.concat(ic_data)
            ic_series = make_unique_columns(ic_series.to_frame()).iloc[:, 0]
        else:
            ic_series = pd.Series(dtype=float)
    ic_mean = nanmean_or(ic_series.to_numpy()) if len(ic_series) > 0 else np.nan

    return {
        "total_return": metrics["total"],
        "sharpe": metrics["sharpe"],
        "max_drawdown": metrics["max_dd"],
        "eb_mean": float(eb_mean),
        "ic_mean": float(ic_mean),
        "coverage_days": int(w_coverage),
        "nonzero_days": int(nansum_or((w.abs().sum(axis=1) > 0).astype(float).to_numpy())),
        "diagnostics": metrics["diag"],
        "coverage": coverage,
    }
