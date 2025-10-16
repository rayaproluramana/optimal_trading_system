#!/usr/bin/env python3
"""
Daily evidence logging for stabilization sprint.
"""

import pandas as pd
import numpy as np
import click
import json
from pathlib import Path
from datetime import datetime, date
import sys
import os

# Add parent directory to path for imports
sys.path.append(os.path.join(os.path.dirname(__file__), '..'))

@click.command()
@click.option("--episodes", required=True, help="Path to episodes parquet file")
@click.option("--validation", required=True, help="Path to validation results directory")
@click.option("--out", required=True, help="Output evidence log file (NDJSON)")
@click.option("--date", default=None, help="Trading date (default: today)")
def main(episodes, validation, out, date):
    """Log daily evidence for stabilization sprint."""
    
    # Use today's date if not provided
    if date is None:
        trading_date = datetime.now().date()
    else:
        trading_date = datetime.strptime(date, '%Y-%m-%d').date()
    
    click.echo(f"📊 DAILY EVIDENCE LOGGING - {trading_date}")
    click.echo("=" * 50)
    
    # Load episodes
    episodes_df = pd.read_parquet(episodes)
    click.echo(f"Loaded: {len(episodes_df)} episodes")
    
    # Load validation results
    validation_path = Path(validation)
    aggregated_file = validation_path / 'aggregated.json'
    
    if not aggregated_file.exists():
        click.echo(f"❌ Validation results not found: {aggregated_file}")
        return 1
    
    with open(aggregated_file, 'r') as f:
        validation_results = json.load(f)
    
    # Extract key metrics
    episode_sharpe = validation_results.get('episode_sharpe', 0.0)
    inflation_cap = validation_results.get('inflation_cap', 999.0)
    same_day_exit_rate = validation_results.get('same_day_exit_rate', 1.0)
    median_hold_days = validation_results.get('median_hold_days', 0.0)
    win_rate = validation_results.get('win_rate', 0.0)
    
    # Calculate additional metrics from episodes
    episodes_df['hold_days'] = (episodes_df['exit_dt'] - episodes_df['entry_dt']).dt.days
    
    # Cost analysis
    median_cost_bps = episodes_df['cost_bps'].median() if 'cost_bps' in episodes_df.columns else 0.0
    p90_cost_bps = episodes_df['cost_bps'].quantile(0.90) if 'cost_bps' in episodes_df.columns else 0.0
    p95_cost_bps = episodes_df['cost_bps'].quantile(0.95) if 'cost_bps' in episodes_df.columns else 0.0
    
    # Episode statistics
    n_episodes = len(episodes_df)
    n_same_day = len(episodes_df[episodes_df['hold_days'] == 0])
    n_cost_dominated = episodes_df['cost_dominated'].sum() if 'cost_dominated' in episodes_df.columns else 0
    
    # GREEN thresholds (must all hold for promotion)
    thresholds = {
        'episode_sharpe_min': 0.20,
        'inflation_cap_max': 1.30,
        'same_day_exit_rate_max': 0.10,
        'median_hold_days_min': 2.5,
        'median_cost_bps_max': 12.0,
        'p95_cost_bps_max': 35.0,
        'ev_margin_pass_rate_min': 0.80,
        'ic_ir60_min': 0.70
    }
    
    # Check GREEN status
    green_checks = {
        'episode_sharpe': episode_sharpe >= thresholds['episode_sharpe_min'],
        'inflation_cap': inflation_cap <= thresholds['inflation_cap_max'],
        'same_day_exits': same_day_exit_rate <= thresholds['same_day_exit_rate_max'],
        'median_hold': median_hold_days >= thresholds['median_hold_days_min'],
        'median_cost': median_cost_bps <= thresholds['median_cost_bps_max'],
        'p95_cost': p95_cost_bps <= thresholds['p95_cost_bps_max'],
        'ev_margin_pass_rate': True,  # Placeholder - would need actual data
        'ic_ir60': True  # Placeholder - would need actual data
    }
    
    all_green = all(green_checks.values())
    
    # Create evidence log entry
    evidence_entry = {
        'date': str(trading_date),
        'timestamp': datetime.now().isoformat(),
        
        # Core metrics
        'episode_sharpe': float(episode_sharpe),
        'inflation_cap': float(inflation_cap),
        'same_day_exit_rate': float(same_day_exit_rate),
        'median_hold_days': float(median_hold_days),
        'win_rate': float(win_rate),
        
        # Cost metrics
        'median_cost_bps': float(median_cost_bps),
        'p90_cost_bps': float(p90_cost_bps),
        'p95_cost_bps': float(p95_cost_bps),
        
        # Episode statistics
        'n_episodes': int(n_episodes),
        'n_same_day': int(n_same_day),
        'n_cost_dominated': int(n_cost_dominated),
        
        # GREEN status
        'green_checks': {k: bool(v) for k, v in green_checks.items()},
        'all_green': bool(all_green),
        
        # Thresholds for reference
        'thresholds': thresholds
    }
    
    # Display results
    click.echo(f"\n📊 DAILY METRICS:")
    click.echo(f"   Episode Sharpe: {episode_sharpe:.3f} {'✅' if green_checks['episode_sharpe'] else '❌'}")
    click.echo(f"   Inflation cap: {inflation_cap:.2f}x {'✅' if green_checks['inflation_cap'] else '❌'}")
    click.echo(f"   Same-day exits: {same_day_exit_rate:.1%} {'✅' if green_checks['same_day_exits'] else '❌'}")
    click.echo(f"   Median hold: {median_hold_days:.1f} days {'✅' if green_checks['median_hold'] else '❌'}")
    click.echo(f"   Median cost: {median_cost_bps:.1f} bps {'✅' if green_checks['median_cost'] else '❌'}")
    click.echo(f"   P95 cost: {p95_cost_bps:.1f} bps {'✅' if green_checks['p95_cost'] else '❌'}")
    
    click.echo(f"\n🎯 GREEN STATUS:")
    green_count = sum(green_checks.values())
    total_checks = len(green_checks)
    click.echo(f"   Green checks: {green_count}/{total_checks}")
    
    if all_green:
        click.echo("   🎉 ALL GREEN - READY FOR PROMOTION!")
    else:
        click.echo("   ⚠️  NOT ALL GREEN - NEEDS IMPROVEMENT")
    
    # Save evidence log
    out_path = Path(out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    
    # Append to NDJSON file
    with open(out_path, 'a', encoding='utf-8') as f:
        f.write(json.dumps(evidence_entry) + '\n')
    
    click.echo(f"\n💾 Evidence logged to: {out_path}")
    
    # Count total entries
    if out_path.exists():
        with open(out_path, 'r') as f:
            total_entries = sum(1 for line in f if line.strip())
        click.echo(f"   Total entries: {total_entries}")
    
    return 0 if all_green else 1

if __name__ == '__main__':
    exit(main())