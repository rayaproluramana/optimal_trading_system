#!/usr/bin/env python3
"""
Episode-native validation with overlap-corrected metrics.
"""

import json
import numpy as np
import pandas as pd
from pathlib import Path
import sys
import os

# Add parent directory to path for imports
sys.path.append(os.path.join(os.path.dirname(__file__), ".."))

from alphas.metrics.episode_metrics import episode_sharpe
from alphas.metrics.overlap_audit import decimated_sharpe


def create_episode_backtest(scores_df, ohlcv_df, hold_days=7):
    """Create episode-based backtest from scores and OHLCV."""

    # Merge scores with OHLCV
    df = scores_df.merge(ohlcv_df, on=["date", "symbol"], how="inner")

    episodes = []
    episode_id = 0

    # Create episodes by selecting top K each day and holding for hold_days
    for date, group in df.groupby("date"):
        if len(group) < 20:
            continue

        # Select top 10% long, bottom 10% short
        n_long = max(1, int(len(group) * 0.1))
        n_short = max(1, int(len(group) * 0.1))

        top_long = group.nlargest(n_long, "score")
        bottom_short = group.nsmallest(n_short, "score")

        # Create long episodes
        for _, row in top_long.iterrows():
            entry_dt = row["date"]
            entry_price = row["close"]

            # Find exit price after hold_days
            future_data = df[(df["symbol"] == row["symbol"]) & (df["date"] > entry_dt)].sort_values(
                "date"
            )

            if len(future_data) >= hold_days:
                exit_dt = future_data.iloc[hold_days - 1]["date"]
                exit_price = future_data.iloc[hold_days - 1]["close"]

                # Calculate episode return
                pnl_frac = (exit_price - entry_price) / entry_price

                episodes.append(
                    {
                        "episode_id": f"long_{episode_id}",
                        "entry_dt": entry_dt,
                        "exit_dt": exit_dt,
                        "pnl_frac": pnl_frac,
                        "side": "long",
                    }
                )
                episode_id += 1

        # Create short episodes
        for _, row in bottom_short.iterrows():
            entry_dt = row["date"]
            entry_price = row["close"]

            # Find exit price after hold_days
            future_data = df[(df["symbol"] == row["symbol"]) & (df["date"] > entry_dt)].sort_values(
                "date"
            )

            if len(future_data) >= hold_days:
                exit_dt = future_data.iloc[hold_days - 1]["date"]
                exit_price = future_data.iloc[hold_days - 1]["close"]

                # Calculate episode return (short)
                pnl_frac = (entry_price - exit_price) / entry_price

                episodes.append(
                    {
                        "episode_id": f"short_{episode_id}",
                        "entry_dt": entry_dt,
                        "exit_dt": exit_dt,
                        "pnl_frac": pnl_frac,
                        "side": "short",
                    }
                )
                episode_id += 1

    return pd.DataFrame(episodes)


def deflated_precision_at_k(episodes_df, k_pct=5, n_trials=10):
    """
    Deflated Precision@K for episodes (analogous to deflated Sharpe).
    """
    if len(episodes_df) < 20:
        return 0.0

    # Calculate precision at K
    top_k = int(len(episodes_df) * k_pct / 100)
    top_episodes = episodes_df.nlargest(top_k, "pnl_frac")
    precision = (top_episodes["pnl_frac"] > 0).mean()

    # Simple deflation (similar to deflated Sharpe)
    # In practice, this would be more sophisticated
    deflated_precision = precision - 0.1 * np.sqrt(np.log(n_trials)) / np.sqrt(len(episodes_df))

    return max(0.0, deflated_precision)


def run_episode_validation():
    """Run episode-native validation."""

    print("🎯 EPISODE-NATIVE VALIDATION")
    print("=" * 50)

    # Load data
    scores_df = pd.read_parquet("outputs/staging_real_200/price_signals_enhanced.parquet")
    ohlcv_df = pd.read_parquet("data/pit_real_200/ohlcv.parquet")

    print(f"Loaded data:")
    print(f"  - Scores: {len(scores_df)} records")
    print(f"  - OHLCV: {len(ohlcv_df)} records")

    # Create episode backtest
    print(f"\nCreating episode backtest...")
    episodes_df = create_episode_backtest(scores_df, ohlcv_df, hold_days=7)

    print(f"Created {len(episodes_df)} episodes")

    if len(episodes_df) == 0:
        print("❌ No episodes created - insufficient data")
        return

    # Calculate episode metrics
    print(f"\n📊 EPISODE METRICS:")

    # Episode Sharpe
    episode_sharpe_val = episode_sharpe(episodes_df)
    print(f"Episode Sharpe: {episode_sharpe_val:.3f}")

    # Episode statistics
    episode_returns = episodes_df["pnl_frac"]
    print(f"Episode count: {len(episode_returns)}")
    print(f"Episode mean return: {episode_returns.mean():.4f}")
    print(f"Episode std return: {episode_returns.std():.4f}")
    print(f"Episode win rate: {(episode_returns > 0).mean():.1%}")

    # Deflated Precision@K
    deflated_p_at_5 = deflated_precision_at_k(episodes_df, k_pct=5)
    deflated_p_at_10 = deflated_precision_at_k(episodes_df, k_pct=10)
    deflated_p_at_20 = deflated_precision_at_k(episodes_df, k_pct=20)

    print(f"\nDeflated Precision@K:")
    print(f"P@K(5%): {deflated_p_at_5:.3f}")
    print(f"P@K(10%): {deflated_p_at_10:.3f}")
    print(f"P@K(20%): {deflated_p_at_20:.3f}")

    # Compare with daily metrics
    print(f"\n📈 COMPARISON WITH DAILY METRICS:")

    # Load daily metrics
    try:
        with open("outputs/staging_real_200/wf_safe_scaled/aggregated_results.json", "r") as f:
            daily_results = json.load(f)

        daily_sharpe = daily_results.get("deflated_sharpe", 0.0)
        daily_p_at_5 = daily_results.get("p_at_5", {}).get("mean", 0.0)

        print(f"Daily Deflated Sharpe: {daily_sharpe:.3f}")
        print(f"Episode Sharpe: {episode_sharpe_val:.3f}")
        print(f"Sharpe ratio: {daily_sharpe / episode_sharpe_val:.3f}")

        print(f"Daily P@K(5%): {daily_p_at_5:.3f}")
        print(f"Episode P@K(5%): {deflated_p_at_5:.3f}")
        print(f"P@K ratio: {daily_p_at_5 / deflated_p_at_5:.3f}")

        # Assessment
        print(f"\n🎯 ASSESSMENT:")
        if daily_sharpe / episode_sharpe_val > 2.0:
            print(f"🚨 SEVERE INFLATION: Daily Sharpe >> Episode Sharpe")
        elif daily_sharpe / episode_sharpe_val > 1.5:
            print(f"⚠️  MODERATE INFLATION: Daily Sharpe > Episode Sharpe")
        else:
            print(f"✅ LOW INFLATION: Daily Sharpe ≈ Episode Sharpe")

        if daily_p_at_5 / deflated_p_at_5 > 1.5:
            print(f"🚨 P@K INFLATION: Daily P@K >> Episode P@K")
        else:
            print(f"✅ P@K REASONABLE: Daily P@K ≈ Episode P@K")

    except FileNotFoundError:
        print("Daily results not found for comparison")

    # Save episode results
    episode_results = {
        "episode_count": len(episodes_df),
        "episode_sharpe": float(episode_sharpe_val),
        "episode_mean_return": float(episode_returns.mean()),
        "episode_std_return": float(episode_returns.std()),
        "episode_win_rate": float((episode_returns > 0).mean()),
        "deflated_p_at_5": float(deflated_p_at_5),
        "deflated_p_at_10": float(deflated_p_at_10),
        "deflated_p_at_20": float(deflated_p_at_20),
    }

    # Save results
    out_path = Path("outputs/staging_real_200/episode_validation")
    out_path.mkdir(parents=True, exist_ok=True)

    with open(out_path / "episode_results.json", "w") as f:
        json.dump(episode_results, f, indent=2)

    episodes_df.to_parquet(out_path / "episodes.parquet", index=False)

    print(f"\n💾 Episode results saved to: {out_path}")

    return episode_results


if __name__ == "__main__":
    run_episode_validation()
