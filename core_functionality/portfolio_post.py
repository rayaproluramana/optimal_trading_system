"""
Portfolio Post-Processing Utilities
===================================

Surgical patches to eliminate analytics drift by canonicalizing the traded weight path.
"""

import numpy as np
import pandas as pd
from .schema_utils import ensure_symbol_date_cols, to_utc_date


def project_to_neutrality(weights: pd.DataFrame, beta_panel: pd.DataFrame = None) -> pd.DataFrame:
    """
    Project portfolio weights to neutrality (zero net exposure, zero beta exposure).
    """
    w = weights.copy()

    # Zero net exposure
    w = w - w.mean()

    # Zero beta exposure (if beta panel provided)
    if beta_panel is not None:
        # Simple beta neutralization - subtract beta-weighted average
        beta_weighted_avg = (
            (w * beta_panel).sum() / beta_panel.sum() if beta_panel.sum() != 0 else 0
        )
        w = w - beta_weighted_avg * beta_panel

    return w


def renormalize_gross(weights: pd.DataFrame, target_gross: float = 1.0) -> pd.DataFrame:
    """
    Renormalize weights to target gross exposure while preserving neutrality.
    """
    w = weights.copy()
    current_gross = w.abs().sum()

    if current_gross > 0:
        w = w * (target_gross / current_gross)

    return w


def _project_two_constraints(weights: pd.Series, beta: pd.Series) -> pd.Series:
    """
    Project weights to satisfy two constraints: zero net exposure and zero beta exposure.

    Args:
        weights: Portfolio weights (pd.Series)
        beta: Beta values for each asset (pd.Series)

    Returns:
        Projected weights satisfying both constraints
    """
    w = weights.copy()

    # Constraint 1: Zero net exposure (sum of weights = 0)
    w = w - w.mean()

    # Constraint 2: Zero beta exposure (sum of beta-weighted positions = 0)
    if beta is not None and not beta.isna().all():
        # Fill NaN betas with 0
        beta_filled = beta.fillna(0.0)

        # Calculate beta-weighted average
        beta_weighted_sum = (w * beta_filled).sum()
        beta_sum = beta_filled.sum()

        if beta_sum != 0:
            beta_weighted_avg = beta_weighted_sum / beta_sum
            w = w - beta_weighted_avg * beta_filled

    return w


def canonicalize_weights(
    weights: pd.DataFrame,
    returns: pd.DataFrame,
    *,
    decay: float = 0.50,  # carry between rebalances
    reproject_fn=None,  # callable(date, row_series)->Series (optional)
    beta_panel: pd.DataFrame = None,  # MultiIndex (symbol,date)->beta (optional)
    use_post_kelly: bool = True,  # keep True if your returns use post-Kelly weights
    eps: float = 1e-12,
) -> pd.DataFrame:
    """
    Produce a daily-complete weight path aligned to the returns calendar.
    - Fills missing days with 0, then decays-carry from prior day when selection skipped.
    - Optionally reprojects neutrality per-day, then L1 renormalizes (preserving zero-gross days).
    - Returns long (symbol,date,weight) with unique (symbol,date).
    """
    # normalize inputs
    w = ensure_symbol_date_cols(weights.copy())
    r = ensure_symbol_date_cols(returns[["symbol", "date", "ret_fwd"]].copy())
    w["date"] = to_utc_date(w["date"])
    r["date"] = to_utc_date(r["date"])

    # master trading calendar from returns (prevents coverage drift)
    cal = pd.Index(r["date"].drop_duplicates().sort_values(), name="date")

    # pick weight column according to your convention
    weight_col = "weight" if use_post_kelly else "weight_pre_kelly"
    if weight_col not in w.columns:
        # fall back to 'weight' if only one path exists
        weight_col = "weight"

    # wide -> reindex -> zeros
    w_wide = (
        w.pivot_table(index="date", columns="symbol", values=weight_col, aggfunc="last")
        .reindex(cal)
        .fillna(0.0)
    )

    # if a day has zero gross (no rebalance produced weights), decay-carry previous day
    gross = w_wide.abs().sum(axis=1)
    empty = gross.le(eps)
    if empty.any():
        w_wide.loc[empty] = (w_wide.shift().fillna(0.0) * decay).loc[empty]

    # optional neutrality re-projection per day (keeps discipline)
    if reproject_fn is not None and beta_panel is not None:
        # beta_panel expected long (symbol,date,beta) or MI Series
        if not isinstance(beta_panel.index, pd.MultiIndex):
            beta_panel = beta_panel.set_index(["symbol", "date"]).sort_index()
        for d in w_wide.index:
            row = w_wide.loc[d]
            b = (
                beta_panel.xs(d, level="date", drop_level=False)["beta"]
                .reindex(row.index)
                .fillna(0.0)
            )
            w_wide.loc[d] = reproject_fn(d, row, b)

    # L1 renorm per day, preserving zero-gross days exactly
    def _l1_renorm(row: pd.Series) -> pd.Series:
        s = row.abs().sum()
        if s <= eps:
            return row * 0.0
        return row / s

    w_wide = w_wide.apply(_l1_renorm, axis=1)

    # back to long, unique (symbol,date)
    w_long = w_wide.stack().rename("weight").reset_index().astype({"symbol": "string"})
    # integrity
    assert not w_long.duplicated(subset=["symbol", "date"]).any(), (
        "canonicalize_weights produced duplicates"
    )
    return w_long
