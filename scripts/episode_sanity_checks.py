#!/usr/bin/env python3
"""
Sanity checks for episode analysis.
"""

import pandas as pd
import numpy as np
import click
from pathlib import Path

@click.command()
@click.option("--episodes", required=True, help="Path to episodes parquet file")
@click.option("--out", default="outputs/sanity_checks.md", help="Output sanity checks file")
def main(episodes, out):
    """Run sanity checks on episodes."""
    
    click.echo("🔍 EPISODE SANITY CHECKS")
    click.echo("=" * 40)
    
    # Load episodes
    episodes_df = pd.read_parquet(episodes)
    click.echo(f"Loaded {len(episodes_df)} episodes")
    
    if episodes_df.empty:
        click.echo("No episodes to analyze")
        return
    
    # Compute holding days
    episodes_df = episodes_df.copy()
    episodes_df['hold_days'] = (episodes_df['exit_dt'] - episodes_df['entry_dt']).dt.days
    
    # 1) Gross vs Net Attribution
    click.echo(f"\n💰 GROSS VS NET ATTRIBUTION:")
    
    if 'cost_bps' in episodes_df.columns:
        episodes_df['gross_pnl'] = episodes_df['pnl_frac'] + (episodes_df['cost_bps'] / 10000)
        episodes_df['net_pnl'] = episodes_df['pnl_frac']
        
        median_cost = episodes_df['cost_bps'].median()
        cost_dominated = len(episodes_df[episodes_df['cost_bps'] > episodes_df['gross_pnl'].abs() * 10000])
        cost_dominated_pct = cost_dominated / len(episodes_df) * 100
        
        click.echo(f"   Median cost: {median_cost:.1f} bps")
        click.echo(f"   Cost-dominated episodes: {cost_dominated} ({cost_dominated_pct:.1f}%)")
        
        if cost_dominated_pct > 50:
            click.echo(f"   🚨 COSTS DOMINATE: {cost_dominated_pct:.1f}% > 50%")
        else:
            click.echo(f"   ✅ Acceptable cost share: {cost_dominated_pct:.1f}% ≤ 50%")
    else:
        click.echo("   ⚠️ No cost data available")
    
    # 2) Same-day Exits Share
    click.echo(f"\n📅 SAME-DAY EXITS:")
    
    same_day_exits = len(episodes_df[episodes_df['hold_days'] == 0])
    same_day_pct = same_day_exits / len(episodes_df) * 100
    
    click.echo(f"   Same-day exits: {same_day_exits} ({same_day_pct:.1f}%)")
    
    if same_day_pct > 10:
        click.echo(f"   🚨 TOO MANY SAME-DAY: {same_day_pct:.1f}% > 10%")
    else:
        click.echo(f"   ✅ Acceptable same-day: {same_day_pct:.1f}% ≤ 10%")
    
    # 3) Holding Period Distribution
    click.echo(f"\n⏱️ HOLDING PERIOD DISTRIBUTION:")
    
    hold_stats = episodes_df['hold_days'].describe()
    click.echo(f"   Min: {hold_stats['min']:.0f} days")
    click.echo(f"   Median: {hold_stats['50%']:.0f} days")
    click.echo(f"   Mean: {hold_stats['mean']:.1f} days")
    click.echo(f"   Max: {hold_stats['max']:.0f} days")
    
    # 4) P&L Distribution
    click.echo(f"\n📊 P&L DISTRIBUTION:")
    
    pnl_stats = episodes_df['pnl_frac'].describe()
    click.echo(f"   Min: {pnl_stats['min']:.4f}")
    click.echo(f"   Median: {pnl_stats['50%']:.4f}")
    click.echo(f"   Mean: {pnl_stats['mean']:.4f}")
    click.echo(f"   Max: {pnl_stats['max']:.4f}")
    
    win_rate = (episodes_df['pnl_frac'] > 0).mean()
    click.echo(f"   Win rate: {win_rate:.1%}")
    
    # 5) Top-bucket EV vs Realized (if available)
    click.echo(f"\n🎯 TOP-BUCKET ANALYSIS:")
    
    if 'predicted_pnl' in episodes_df.columns:
        top_episodes = episodes_df.nlargest(50, 'score')
        predicted_pnl = top_episodes['predicted_pnl'].mean()
        realized_pnl = top_episodes['pnl_frac'].mean()
        
        click.echo(f"   Top 50 predicted P&L: {predicted_pnl:.4f}")
        click.echo(f"   Top 50 realized P&L: {realized_pnl:.4f}")
        
        if realized_pnl < predicted_pnl * 0.5:
            click.echo(f"   🚨 OPTIMISTIC MODEL: realized << predicted")
        else:
            click.echo(f"   ✅ Model calibration OK")
    else:
        click.echo("   ⚠️ No predicted P&L data available")
    
    # 6) Cost Tails on Bursty Days
    click.echo(f"\n💸 COST TAILS ANALYSIS:")
    
    if 'cost_bps' in episodes_df.columns:
        cost_90p = episodes_df['cost_bps'].quantile(0.90)
        cost_95p = episodes_df['cost_bps'].quantile(0.95)
        
        click.echo(f"   90th percentile cost: {cost_90p:.1f} bps")
        click.echo(f"   95th percentile cost: {cost_95p:.1f} bps")
        
        if cost_95p > cost_90p * 2:
            click.echo(f"   🚨 WIDE COST TAILS: 95p >> 90p")
        else:
            click.echo(f"   ✅ Acceptable cost tails")
    else:
        click.echo("   ⚠️ No cost data available")
    
    # 7) Symbol Performance Distribution
    click.echo(f"\n📈 SYMBOL PERFORMANCE:")
    
    symbol_performance = episodes_df.groupby('symbol')['pnl_frac'].agg(['count', 'mean', 'std']).reset_index()
    symbol_performance = symbol_performance[symbol_performance['count'] >= 3]  # Min 3 episodes
    
    if len(symbol_performance) > 0:
        avg_symbol_pnl = symbol_performance['mean'].mean()
        std_symbol_pnl = symbol_performance['mean'].std()
        
        click.echo(f"   Avg symbol P&L: {avg_symbol_pnl:.4f}")
        click.echo(f"   Std symbol P&L: {std_symbol_pnl:.4f}")
        
        bad_symbols = len(symbol_performance[symbol_performance['mean'] < -0.02])
        click.echo(f"   Bad symbols (< -2%): {bad_symbols}")
    else:
        click.echo("   ⚠️ Insufficient symbol-level data")
    
    # Save sanity checks
    sanity_content = []
    sanity_content.append("# Episode Sanity Checks")
    sanity_content.append("")
    sanity_content.append(f"- Total episodes: {len(episodes_df)}")
    sanity_content.append(f"- Same-day exits: {same_day_pct:.1f}%")
    sanity_content.append(f"- Win rate: {win_rate:.1%}")
    sanity_content.append(f"- Median holding: {hold_stats['50%']:.0f} days")
    sanity_content.append(f"- Mean P&L: {pnl_stats['mean']:.4f}")
    
    if 'cost_bps' in episodes_df.columns:
        sanity_content.append(f"- Cost-dominated episodes: {cost_dominated_pct:.1f}%")
        sanity_content.append(f"- Median cost: {median_cost:.1f} bps")
    
    # Save to file
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    with open(out, 'w') as f:
        f.write('\n'.join(sanity_content))
    
    click.echo(f"\n💾 Sanity checks saved to: {out}")

if __name__ == '__main__':
    main()




