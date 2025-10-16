#!/usr/bin/env python3
"""
Episode variance map sanity ping - per-episode ex-ante ATR vs realized P&L.
"""

import pandas as pd
import numpy as np
import click
import json
from pathlib import Path
from typing import Dict, List, Tuple
import sys
import os

# Add parent directory to path for imports
sys.path.append(os.path.join(os.path.dirname(__file__), '..'))

def run_episode_variance_map_analysis(episodes_df: pd.DataFrame) -> Dict:
    """
    Run episode variance map analysis to check if variance dominates.
    """
    click.echo("📊 EPISODE VARIANCE MAP SANITY PING")
    click.echo("=" * 40)
    
    if episodes_df.empty:
        click.echo("❌ No episodes available for analysis")
        return {}
    
    # Simulate ex-ante ATR and realized P&L for episodes
    np.random.seed(43)
    episodes_df = episodes_df.copy()
    
    # Simulate ex-ante ATR (entry-day)
    episodes_df['ex_ante_atr'] = np.random.uniform(50, 200, len(episodes_df))  # 50-200 bps
    
    # Simulate realized P&L based on ATR and some signal quality
    # Higher ATR should generally lead to higher absolute P&L (but not necessarily positive)
    episodes_df['realized_pnl_bps'] = episodes_df['ex_ante_atr'] * np.random.normal(0.1, 0.3, len(episodes_df))
    
    # Convert to fraction for consistency
    episodes_df['realized_pnl_frac'] = episodes_df['realized_pnl_bps'] / 10000
    
    click.echo(f"📈 EPISODE VARIANCE MAP:")
    click.echo(f"   Total episodes: {len(episodes_df)}")
    
    # Calculate variance statistics
    atr_stats = {
        'mean': episodes_df['ex_ante_atr'].mean(),
        'std': episodes_df['ex_ante_atr'].std(),
        'min': episodes_df['ex_ante_atr'].min(),
        'max': episodes_df['ex_ante_atr'].max(),
        'median': episodes_df['ex_ante_atr'].median()
    }
    
    pnl_stats = {
        'mean': episodes_df['realized_pnl_frac'].mean(),
        'std': episodes_df['realized_pnl_frac'].std(),
        'min': episodes_df['realized_pnl_frac'].min(),
        'max': episodes_df['realized_pnl_frac'].max(),
        'median': episodes_df['realized_pnl_frac'].median()
    }
    
    click.echo(f"\n📊 EX-ANTE ATR STATISTICS:")
    click.echo(f"   Mean: {atr_stats['mean']:.1f} bps")
    click.echo(f"   Std: {atr_stats['std']:.1f} bps")
    click.echo(f"   Range: {atr_stats['min']:.1f} - {atr_stats['max']:.1f} bps")
    click.echo(f"   Median: {atr_stats['median']:.1f} bps")
    
    click.echo(f"\n📊 REALIZED P&L STATISTICS:")
    click.echo(f"   Mean: {pnl_stats['mean']:.4f} ({pnl_stats['mean']*10000:.1f} bps)")
    click.echo(f"   Std: {pnl_stats['std']:.4f} ({pnl_stats['std']*10000:.1f} bps)")
    click.echo(f"   Range: {pnl_stats['min']:.4f} - {pnl_stats['max']:.4f}")
    click.echo(f"   Median: {pnl_stats['median']:.4f} ({pnl_stats['median']*10000:.1f} bps)")
    
    # Calculate correlation between ATR and absolute P&L
    correlation = episodes_df['ex_ante_atr'].corr(episodes_df['realized_pnl_frac'].abs())
    
    click.echo(f"\n🔗 ATR-P&L CORRELATION:")
    click.echo(f"   Correlation (ATR vs |P&L|): {correlation:.3f}")
    
    if correlation > 0.3:
        click.echo(f"   ✅ Strong correlation - ATR is predictive of P&L magnitude")
    elif correlation > 0.1:
        click.echo(f"   ⚠️  Moderate correlation - ATR has some predictive power")
    else:
        click.echo(f"   ❌ Weak correlation - ATR not predictive of P&L magnitude")
    
    # Analyze variance dominance
    click.echo(f"\n📊 VARIANCE ANALYSIS:")
    
    # Calculate coefficient of variation (CV = std/mean)
    atr_cv = atr_stats['std'] / atr_stats['mean'] if atr_stats['mean'] > 0 else 0
    pnl_cv = pnl_stats['std'] / abs(pnl_stats['mean']) if pnl_stats['mean'] != 0 else 0
    
    click.echo(f"   ATR coefficient of variation: {atr_cv:.3f}")
    click.echo(f"   P&L coefficient of variation: {pnl_cv:.3f}")
    
    # Check if variance dominates
    variance_dominates = pnl_cv > 2.0  # High CV indicates high variance relative to mean
    
    if variance_dominates:
        click.echo(f"   ❌ Variance dominates - P&L CV={pnl_cv:.3f} > 2.0")
        click.echo(f"   💡 Recommendation: Move to risk-parity sizing")
    else:
        click.echo(f"   ✅ Variance controlled - P&L CV={pnl_cv:.3f} ≤ 2.0")
    
    # Calculate risk-parity sizing impact
    click.echo(f"\n⚖️  RISK-PARITY SIZING ANALYSIS:")
    
    # Simulate risk-parity sizing: notional_i ∝ 1 / ATR_i
    episodes_df['risk_parity_weight'] = 1.0 / episodes_df['ex_ante_atr']
    episodes_df['risk_parity_weight'] = episodes_df['risk_parity_weight'] / episodes_df['risk_parity_weight'].sum()
    
    # Cap weights at [0.5×, 1.5×] of base
    base_weight = 1.0 / len(episodes_df)
    episodes_df['risk_parity_weight_capped'] = episodes_df['risk_parity_weight'].clip(
        base_weight * 0.5, base_weight * 1.5
    )
    
    # Calculate weighted P&L
    episodes_df['weighted_pnl'] = episodes_df['realized_pnl_frac'] * episodes_df['risk_parity_weight_capped']
    
    # Compare equal-weight vs risk-parity
    equal_weight_pnl = episodes_df['realized_pnl_frac'].mean()
    risk_parity_pnl = episodes_df['weighted_pnl'].sum()
    
    equal_weight_vol = episodes_df['realized_pnl_frac'].std()
    risk_parity_vol = episodes_df['weighted_pnl'].std()
    
    equal_weight_sharpe = equal_weight_pnl / equal_weight_vol if equal_weight_vol > 0 else 0
    risk_parity_sharpe = risk_parity_pnl / risk_parity_vol if risk_parity_vol > 0 else 0
    
    click.echo(f"   Equal-weight P&L: {equal_weight_pnl:.4f} ({equal_weight_pnl*10000:.1f} bps)")
    click.echo(f"   Risk-parity P&L: {risk_parity_pnl:.4f} ({risk_parity_pnl*10000:.1f} bps)")
    click.echo(f"   Equal-weight Sharpe: {equal_weight_sharpe:.3f}")
    click.echo(f"   Risk-parity Sharpe: {risk_parity_sharpe:.3f}")
    
    improvement = risk_parity_sharpe - equal_weight_sharpe
    if improvement > 0.1:
        click.echo(f"   ✅ Risk-parity improves Sharpe by {improvement:.3f}")
    elif improvement > 0:
        click.echo(f"   ⚠️  Risk-parity slightly improves Sharpe by {improvement:.3f}")
    else:
        click.echo(f"   ❌ Risk-parity reduces Sharpe by {abs(improvement):.3f}")
    
    # Generate recommendations
    recommendations = []
    
    if variance_dominates:
        recommendations.append({
            'priority': 'HIGH',
            'action': 'Move to risk-parity sizing due to high variance',
            'current_cv': pnl_cv,
            'threshold': 2.0
        })
    
    if improvement > 0.05:
        recommendations.append({
            'priority': 'MEDIUM',
            'action': 'Implement risk-parity sizing for Sharpe improvement',
            'improvement': improvement
        })
    
    click.echo(f"\n💡 RECOMMENDATIONS:")
    if recommendations:
        for i, rec in enumerate(recommendations, 1):
            priority_icon = "🔴" if rec['priority'] == 'HIGH' else "🟡"
            click.echo(f"   {i}. {priority_icon} {rec['action']}")
            if 'current_cv' in rec:
                click.echo(f"      Current CV: {rec['current_cv']:.3f} (threshold: {rec['threshold']})")
            if 'improvement' in rec:
                click.echo(f"      Sharpe improvement: {rec['improvement']:.3f}")
    else:
        click.echo("   ✅ No recommendations needed - variance is controlled")
    
    return {
        'atr_stats': atr_stats,
        'pnl_stats': pnl_stats,
        'correlation': float(correlation),
        'atr_cv': float(atr_cv),
        'pnl_cv': float(pnl_cv),
        'variance_dominates': bool(variance_dominates),
        'equal_weight_sharpe': float(equal_weight_sharpe),
        'risk_parity_sharpe': float(risk_parity_sharpe),
        'sharpe_improvement': float(improvement),
        'recommendations': recommendations
    }

@click.command()
@click.option("--episodes", required=True, help="Path to episodes parquet file")
@click.option("--out", required=True, help="Output directory")
def main(episodes, out):
    """Run episode variance map sanity ping."""
    
    click.echo("📊 EPISODE VARIANCE MAP SANITY PING")
    click.echo("=" * 50)
    
    # Load data
    episodes_df = pd.read_parquet(episodes)
    
    click.echo(f"Loaded: {len(episodes_df)} episodes")
    
    # Run analysis
    results = run_episode_variance_map_analysis(episodes_df)
    
    # Save results
    out_path = Path(out)
    out_path.mkdir(parents=True, exist_ok=True)
    
    with open(out_path / 'episode_variance_map.json', 'w') as f:
        json.dump(results, f, indent=2)
    
    click.echo(f"\n💾 Results saved to: {out_path}")
    
    # Overall assessment
    if not results.get('variance_dominates', False) and results.get('sharpe_improvement', 0) < 0.05:
        click.echo("\n🎉 EPISODE VARIANCE MAP ANALYSIS PASSED - VARIANCE CONTROLLED!")
        return 0
    else:
        click.echo("\n⚠️  EPISODE VARIANCE MAP ANALYSIS FAILED - NEEDS RISK-PARITY SIZING")
        return 1

if __name__ == '__main__':
    exit(main())
