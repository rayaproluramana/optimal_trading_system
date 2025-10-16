#!/usr/bin/env python3
"""
Episode diagnostics for quality analysis.
"""

import pandas as pd
import numpy as np
import click
from pathlib import Path

@click.command()
@click.option("--episodes", required=True, help="Path to episodes parquet file")
@click.option("--sector-map", help="Path to sector map parquet file (optional)")
@click.option("--out", default="outputs/episode_diagnostics.md", help="Output diagnostics file")
def main(episodes, sector_map, out):
    """Run episode diagnostics."""
    
    click.echo("🔍 EPISODE DIAGNOSTICS")
    click.echo("=" * 40)
    
    # Load episodes
    episodes_df = pd.read_parquet(episodes)
    click.echo(f"Loaded {len(episodes_df)} episodes")
    
    if episodes_df.empty:
        click.echo("No episodes to analyze")
        return
    
    # Compute holding days
    episodes_df = episodes_df.copy()
    episodes_df['hold'] = (episodes_df['exit_dt'] - episodes_df['entry_dt']).dt.days.clip(lower=1)
    
    # 1) Episodes coverage diagnostics
    click.echo(f"\n📊 HOLDING PERIOD ANALYSIS:")
    median_hold = episodes_df['hold'].median()
    mean_hold = episodes_df['hold'].mean()
    unique_symbols = episodes_df['symbol'].nunique()
    
    click.echo(f"   Median holding: {median_hold:.1f} days")
    click.echo(f"   Mean holding: {mean_hold:.1f} days")
    click.echo(f"   Unique symbols: {unique_symbols}")
    
    # 2) Per-symbol N distribution
    click.echo(f"\n📈 PER-SYMBOL EPISODE DISTRIBUTION:")
    symbol_counts = episodes_df.groupby('symbol').size()
    symbol_stats = symbol_counts.describe()
    
    click.echo(f"   Min episodes/symbol: {symbol_stats['min']:.0f}")
    click.echo(f"   Median episodes/symbol: {symbol_stats['50%']:.0f}")
    click.echo(f"   Max episodes/symbol: {symbol_stats['max']:.0f}")
    click.echo(f"   Std episodes/symbol: {symbol_stats['std']:.1f}")
    
    # 3) Loss decomposition by deciles
    click.echo(f"\n💰 P&L DECILE ANALYSIS:")
    try:
        episodes_df['q'] = pd.qcut(episodes_df['pnl_frac'], 10, duplicates='drop')
        decile_stats = episodes_df.groupby('q')['pnl_frac'].agg(['count', 'mean'])
        
        for i, (decile, stats) in enumerate(decile_stats.iterrows()):
            click.echo(f"   Decile {i+1}: {stats['count']:3.0f} episodes, mean P&L: {stats['mean']:6.3f}")
    except Exception as e:
        click.echo(f"   Could not compute deciles: {e}")
    
    # 4) Sector contribution (if sector map provided)
    if sector_map:
        click.echo(f"\n🏢 SECTOR CONTRIBUTION:")
        try:
            sector_map_df = pd.read_parquet(sector_map)
            episodes_with_sector = episodes_df.merge(sector_map_df, on='symbol', how='left')
            
            sector_stats = episodes_with_sector.groupby('sector')['pnl_frac'].agg(['count', 'mean']).sort_values('mean')
            
            for sector, stats in sector_stats.iterrows():
                click.echo(f"   {sector:15s}: {stats['count']:3.0f} episodes, mean P&L: {stats['mean']:6.3f}")
        except Exception as e:
            click.echo(f"   Could not analyze sectors: {e}")
    
    # 5) Overall statistics
    click.echo(f"\n📋 OVERALL STATISTICS:")
    click.echo(f"   Total episodes: {len(episodes_df)}")
    click.echo(f"   Mean P&L: {episodes_df['pnl_frac'].mean():.4f}")
    click.echo(f"   Std P&L: {episodes_df['pnl_frac'].std():.4f}")
    click.echo(f"   Win rate: {(episodes_df['pnl_frac'] > 0).mean():.1%}")
    click.echo(f"   Min P&L: {episodes_df['pnl_frac'].min():.4f}")
    click.echo(f"   Max P&L: {episodes_df['pnl_frac'].max():.4f}")
    
    # 6) Episode Sharpe by symbol (top/bottom performers)
    click.echo(f"\n🎯 TOP/BOTTOM SYMBOL PERFORMERS:")
    symbol_sharpes = episodes_df.groupby('symbol')['pnl_frac'].apply(
        lambda x: x.mean() / x.std(ddof=1) if x.std(ddof=1) > 0 else 0.0
    ).sort_values(ascending=False)
    
    click.echo(f"   Top 5 symbols:")
    for symbol, sharpe in symbol_sharpes.head(5).items():
        click.echo(f"     {symbol}: {sharpe:.3f}")
    
    click.echo(f"   Bottom 5 symbols:")
    for symbol, sharpe in symbol_sharpes.tail(5).items():
        click.echo(f"     {symbol}: {sharpe:.3f}")
    
    # Save diagnostics to file
    diagnostics_content = []
    diagnostics_content.append("# Episode Diagnostics")
    diagnostics_content.append("")
    diagnostics_content.append(f"- Total episodes: {len(episodes_df)}")
    diagnostics_content.append(f"- Median holding: {median_hold:.1f} days")
    diagnostics_content.append(f"- Mean holding: {mean_hold:.1f} days")
    diagnostics_content.append(f"- Unique symbols: {unique_symbols}")
    diagnostics_content.append(f"- Mean P&L: {episodes_df['pnl_frac'].mean():.4f}")
    diagnostics_content.append(f"- Win rate: {(episodes_df['pnl_frac'] > 0).mean():.1%}")
    diagnostics_content.append("")
    
    if not symbol_sharpes.empty:
        diagnostics_content.append("## Top Performers")
        for symbol, sharpe in symbol_sharpes.head(10).items():
            diagnostics_content.append(f"- {symbol}: {sharpe:.3f}")
        
        diagnostics_content.append("")
        diagnostics_content.append("## Bottom Performers")
        for symbol, sharpe in symbol_sharpes.tail(10).items():
            diagnostics_content.append(f"- {symbol}: {sharpe:.3f}")
    
    # Save to file
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    with open(out, 'w') as f:
        f.write('\n'.join(diagnostics_content))
    
    click.echo(f"\n💾 Diagnostics saved to: {out}")

if __name__ == '__main__':
    main()
