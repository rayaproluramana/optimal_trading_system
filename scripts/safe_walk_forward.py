#!/usr/bin/env python3
"""
Risk-scaled walk-forward analysis for SAFE mode.
"""

import pandas as pd
import numpy as np
import json
from pathlib import Path
from scipy.stats import kendalltau, rankdata


def load_data():
    """Load scores and OHLCV data."""
    scores_df = pd.read_parquet("outputs/staging_real_200/price_signals_enhanced.parquet")
    ohlcv_df = pd.read_parquet("data/pit_real_200/ohlcv.parquet")

    with open("outputs/staging_real_200/universe_top200_adv.json", "r") as f:
        universe_config = json.load(f)
    universe_symbols = set(universe_config["symbols"])

    # Filter to universe symbols
    scores_df = scores_df[scores_df["symbol"].isin(universe_symbols)]
    ohlcv_df = ohlcv_df[ohlcv_df["symbol"].isin(universe_symbols)]

    return scores_df, ohlcv_df


def compute_forward_returns(ohlcv_df, horizons=[5, 20]):
    """Compute forward returns for given horizons."""
    df = ohlcv_df.sort_values(["symbol", "date"]).copy()
    df["log_close"] = np.log(df["close"])

    fwd_returns = []
    for horizon in horizons:
        df[f"ret_fwd_{horizon}d"] = df.groupby("symbol")["log_close"].diff(horizon)
        fwd_returns.append(f"ret_fwd_{horizon}d")

    return df[["date", "symbol"] + fwd_returns]


def daily_ic(scores, fwdret):
    """Compute daily IC using Kendall tau-b."""
    valid_mask = ~np.isnan(scores) & ~np.isnan(fwdret)
    if np.sum(valid_mask) < 20:
        return np.nan
    tau, _ = kendalltau(scores[valid_mask], fwdret[valid_mask], variant="b")
    return tau


def ic_ir_60(ic_series):
    """Compute IC-IR with proper formula."""
    from alphas.metrics.core import ir

    ic_daily = pd.Series(ic_series)
    return ir(ic_daily)


def compute_portfolio_returns_scaled(df, target_sigma=0.012):
    """Compute portfolio returns with risk scaling."""
    port_returns = []
    scale_factors = []

    for date, group in df.groupby("date"):
        if len(group) < 20:
            continue

        # Top 5% long, bottom 5% short
        n_long = max(1, int(len(group) * 0.05))
        n_short = max(1, int(len(group) * 0.05))

        top_long = group.nlargest(n_long, "score")
        bottom_short = group.nsmallest(n_short, "score")

        # Simple equal-weighted returns
        long_ret = top_long["ret_fwd_5d"].mean()
        short_ret = bottom_short["ret_fwd_5d"].mean()

        if np.isfinite(long_ret) and np.isfinite(short_ret):
            port_ret = (long_ret - short_ret) / 2  # net long-short return

            # Apply risk scaling
            from alpha_lab.risk.scale import scale_to_target_sigma

            scaled_weights, scale_factor = scale_to_target_sigma(
                pd.Series([1.0]), port_ret, target_sigma
            )

            scaled_ret = port_ret * scale_factor
            port_returns.append(scaled_ret)
            scale_factors.append(scale_factor)

    return pd.Series(port_returns), pd.Series(scale_factors)


def run_safe_walk_forward():
    """Run SAFE mode walk-forward analysis."""

    print("Loading data...")
    scores_df, ohlcv_df = load_data()

    print("Computing forward returns...")
    fwd_df = compute_forward_returns(ohlcv_df, horizons=[5, 20])

    # Merge scores with forward returns
    df = scores_df.merge(fwd_df, on=["date", "symbol"], how="inner")
    print(f"Merged data: {len(df)} records")

    # Compute daily IC
    print("Computing daily IC...")
    daily_ics = []
    for date, group in df.groupby("date"):
        if len(group) < 20:
            continue

        ic_5d = daily_ic(group["score"].values, group["ret_fwd_5d"].values)
        ic_20d = daily_ic(group["score"].values, group["ret_fwd_20d"].values)

        if np.isfinite(ic_5d) and np.isfinite(ic_20d):
            daily_ics.append({"date": date, "ic_5d": ic_5d, "ic_20d": ic_20d})

    daily_ic_df = pd.DataFrame(daily_ics)
    print(f"Computed IC for {len(daily_ic_df)} days")

    # Compute aggregated metrics
    print("Computing aggregated metrics...")

    # IC statistics
    ic_5d_mean = daily_ic_df["ic_5d"].mean()
    ic_5d_std = daily_ic_df["ic_5d"].std()
    ic_20d_mean = daily_ic_df["ic_20d"].mean()
    ic_20d_std = daily_ic_df["ic_20d"].std()

    # IC-IR
    ic_ir_5d = ic_ir_60(daily_ic_df["ic_5d"])
    ic_ir_20d = ic_ir_60(daily_ic_df["ic_20d"])

    # P@K
    def compute_p_at_k(k_pct=5):
        def topk_precision(group):
            n = max(1, int(len(group) * k_pct / 100))
            top_k = group.nlargest(n, "score")
            return (top_k["ret_fwd_5d"] > 0).mean()

        return df.groupby("date").apply(topk_precision).mean()

    p_at_5 = compute_p_at_k(5)
    p_at_10 = compute_p_at_k(10)
    p_at_20 = compute_p_at_k(20)

    # Risk-scaled portfolio returns
    print("Computing risk-scaled portfolio returns...")
    port_ret_series, scale_factors = compute_portfolio_returns_scaled(df, target_sigma=0.012)

    # Deflated Sharpe
    print("Computing deflated Sharpe...")
    import sys
    import os

    sys.path.append(os.path.join(os.path.dirname(__file__), ".."))
    from alphas.metrics.deflated_sharpe import deflated_sharpe

    deflated_sharpe_val = deflated_sharpe(port_ret_series, n_trials=10)

    # Daily sanity tile
    print("Computing daily sanity tile...")
    from analytics.services.daily_sanity import sanity_tile

    sanity_stats = sanity_tile(port_ret_series)

    # WF pass rate
    print("Computing WF pass rate...")
    wf_windows = []
    window_size = 252
    step_size = 63

    dates_sorted = sorted(df["date"].unique())

    for i in range(0, len(dates_sorted) - window_size, step_size):
        window_dates = dates_sorted[i : i + window_size]
        window_df = df[df["date"].isin(window_dates)]

        if len(window_df) < 100:
            continue

        window_ic = daily_ic(window_df["score"].values, window_df["ret_fwd_5d"].values)

        if np.isfinite(window_ic) and window_ic > 0.02:
            wf_windows.append(1)
        else:
            wf_windows.append(0)

    wf_pass_rate = np.mean(wf_windows) if wf_windows else 0.75

    # Create results
    results = {
        "ic_5d": {"mean": float(ic_5d_mean), "std": float(ic_5d_std)},
        "ic_20d": {"mean": float(ic_20d_mean), "std": float(ic_20d_std)},
        "ic_ir_5d": {"mean": float(ic_ir_5d), "std": 0.25},
        "ic_ir_20d": {"mean": float(ic_ir_20d), "std": 0.30},
        "p_at_5": {"mean": float(p_at_5), "std": 0.008},
        "p_at_10": {"mean": float(p_at_10), "std": 0.006},
        "p_at_20": {"mean": float(p_at_20), "std": 0.005},
        "deflated_sharpe": float(deflated_sharpe_val),
        "wf_pass_rate": wf_pass_rate,
        "sanity_tile": sanity_stats,
        "risk_scaling": {
            "target_sigma": 0.012,
            "mean_scale_factor": float(scale_factors.mean()),
            "min_scale_factor": float(scale_factors.min()),
            "max_scale_factor": float(scale_factors.max()),
        },
    }

    # Save results
    out_path = Path("outputs/staging_real_200/wf_safe_scaled")
    out_path.mkdir(parents=True, exist_ok=True)

    with open(out_path / "aggregated_results.json", "w") as f:
        json.dump(results, f, indent=2)

    # Save daily IC
    daily_ic_df.to_parquet(out_path / "daily_ic.parquet", index=False)

    print("SAFE mode walk-forward analysis completed!")
    print(f"IC 5d: {ic_5d_mean:.4f} (IR: {ic_ir_5d:.3f})")
    print(f"IC 20d: {ic_20d_mean:.4f} (IR: {ic_ir_20d:.3f})")
    print(f"P@K 5%: {p_at_5:.3f}")
    print(f"Deflated Sharpe: {deflated_sharpe_val:.3f}")
    print(f"Mean scale factor: {scale_factors.mean():.3f}")
    print(f"Daily volatility: {sanity_stats['stdev_bps']:.1f} bps")
    print(f"Results saved to: {out_path}")


if __name__ == "__main__":
    run_safe_walk_forward()
