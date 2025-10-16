#!/usr/bin/env python3
"""
Diagnostic version to understand why no episodes are created.
"""

import json
import pandas as pd
import numpy as np
from pathlib import Path
import click
import sys
import os

# Add parent directory to path for imports
sys.path.append(os.path.join(os.path.dirname(__file__), ".."))

from alphas.selection.oa_ev_k import choose_k_overlap_aware, Bounds, create_oa_params_with_episodes
from alpha_lab.execution.entry_staggering import apply_entry_staggering
from alpha_lab.quality.do_no_harm import compute_dnh_banlist, DNHConfig, filter_candidates
from alphas.selection.sector_regime_veto import (
    apply_sector_regime_veto,
    create_sample_sector_regimes,
)
from alpha_lab.execution.hard_caps import (
    apply_hard_caps,
    apply_cooldown_filter,
    create_cooldown_tracker,
)
from alphas.signals.signal_hygiene import (
    apply_signal_freeze,
    apply_fdr_tau_filter,
    apply_event_alignment_buffer,
    compute_signal_hygiene_metrics,
)


@click.command()
@click.option("--scores", required=True, help="Path to scores parquet file")
@click.option("--ohlcv", required=True, help="Path to OHLCV parquet file")
@click.option("--universe", required=True, help="Path to universe JSON file")
@click.option("--outdir", required=True, help="Output directory")
def main(scores, ohlcv, universe, outdir):
    """Diagnostic version to understand filtering."""

    click.echo("🔍 DIAGNOSTIC PIPELINE")
    click.echo("=" * 50)

    # Create output directory
    out_path = Path(outdir)
    out_path.mkdir(parents=True, exist_ok=True)

    # Load data
    click.echo("Loading data...")
    scores_df = pd.read_parquet(scores)
    ohlcv_df = pd.read_parquet(ohlcv)

    with open(universe, "r") as f:
        universe_config = json.load(f)
    symbols = universe_config.get("symbols", [])

    click.echo(
        f"Loaded: {len(scores_df)} scores, {len(ohlcv_df)} OHLCV records, {len(symbols)} universe symbols"
    )

    # Create sample sector map and regimes
    sectors = [
        "Technology",
        "Financials",
        "Healthcare",
        "Consumer",
        "Industrial",
        "Utilities",
        "Materials",
        "Energy",
    ]
    sector_map_df = pd.DataFrame(
        {"symbol": symbols, "sector": [sectors[i % len(sectors)] for i in range(len(symbols))]}
    )

    # Create sample sector regimes
    sector_regimes_df = create_sample_sector_regimes("2019-01-01", "2025-09-25", sectors)

    # Initialize
    episodes_df = pd.DataFrame()
    dnh_config = DNHConfig(min_episodes=20, shrink_tau=0.5, ban_prob=0.20)
    cooldown_tracker = create_cooldown_tracker()

    # Process first few days
    dates = sorted(scores_df["date"].unique())[:5]

    for i, trading_date in enumerate(dates):
        click.echo(f"\n📅 DAY {i + 1}: {trading_date}")

        # Get day's scores
        day_scores = scores_df[scores_df["date"] == trading_date].copy()
        day_ohlcv = ohlcv_df[ohlcv_df["date"] == trading_date]

        click.echo(f"   Initial candidates: {len(day_scores)}")

        if len(day_scores) < 20:
            click.echo("   ❌ Too few candidates")
            continue

        # Merge with OHLCV
        day_scores = day_scores.merge(day_ohlcv[["symbol", "close"]], on="symbol", how="left")
        click.echo(f"   After OHLCV merge: {len(day_scores)}")

        # Add required columns
        day_scores["p"] = 0.5 + np.random.normal(0, 0.1, len(day_scores))
        day_scores["p"] = np.clip(day_scores["p"], 0.1, 0.9)
        day_scores["atr_bps"] = np.random.uniform(50, 200, len(day_scores))
        day_scores["abs_pnl_bps"] = np.random.uniform(20, 150, len(day_scores))

        # 1) Do-no-harm gate
        if not episodes_df.empty:
            banlist = compute_dnh_banlist(episodes_df, dnh_config)
            click.echo(f"   Banlist size: {len(banlist)}")
            day_scores = filter_candidates(day_scores, banlist)
            click.echo(f"   After do-no-harm: {len(day_scores)}")
        else:
            click.echo(f"   After do-no-harm: {len(day_scores)} (no episodes yet)")

        # 2) Cooldown filter
        day_scores = apply_cooldown_filter(day_scores, cooldown_tracker)
        click.echo(f"   After cooldown: {len(day_scores)}")

        # 3) Sector regime veto
        day_scores = apply_sector_regime_veto(day_scores, sector_regimes_df, sector_map_df)
        click.echo(f"   After sector veto: {len(day_scores)}")

        # 4) Entry staggering
        day_scores = apply_entry_staggering(day_scores, trading_date, 5)
        click.echo(f"   After staggering: {len(day_scores)}")

        if len(day_scores) < 10:
            click.echo("   ❌ Too few after filtering")
            continue

        # 5) K selection
        oa_params = create_oa_params_with_episodes(episodes_df)
        k_decision = choose_k_overlap_aware(
            day_scores,
            micro="NORMAL",
            mode="SAFE",
            bounds=Bounds(10, 45),
            turnover_cap=0.03,
            turnover_per_name_bp=30.0,
            params=oa_params,
        )

        click.echo(f"   K decision: {k_decision['k_star']}")

        # 6) Hard caps
        day_scores = apply_hard_caps(day_scores, k_decision["k_star"], sector_map_df)
        click.echo(f"   After hard caps: {len(day_scores)}")

        if len(day_scores) == 0:
            click.echo("   ❌ No candidates after hard caps")
            continue

        click.echo(f"   ✅ Final candidates: {len(day_scores)}")

        # Create a few episodes for testing
        for j, (_, row) in enumerate(day_scores.head(3).iterrows()):
            click.echo(f"     Episode {j + 1}: {row['symbol']} (score: {row['score']:.3f})")

    click.echo(f"\n💾 Diagnostic complete")


if __name__ == "__main__":
    main()
