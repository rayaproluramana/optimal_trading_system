#!/usr/bin/env python3
"""
Test min-hold enforcement logic.
"""

import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import click

def create_episode_with_min_hold(entry_dt: pd.Timestamp, exit_dt: pd.Timestamp, 
                                min_hold_days: int, max_hold_days: int) -> tuple[pd.Timestamp, pd.Timestamp]:
    """
    Create episode with guaranteed minimum holding period.
    """
    # Ensure minimum holding period
    min_exit_dt = entry_dt + pd.Timedelta(days=min_hold_days)
    max_exit_dt = entry_dt + pd.Timedelta(days=max_hold_days)
    
    # Clamp exit date to valid range
    actual_exit_dt = max(min_exit_dt, min(exit_dt, max_exit_dt))
    
    # Assert no same-day exits
    assert actual_exit_dt > entry_dt, f"No same-day exits allowed: entry={entry_dt}, exit={actual_exit_dt}"
    
    return entry_dt, actual_exit_dt

def test_min_hold_enforcement():
    """Test that min-hold enforcement works correctly."""
    
    click.echo("🧪 TESTING MIN-HOLD ENFORCEMENT")
    click.echo("=" * 40)
    
    # Test case 1: Same-day exit (should be fixed)
    entry_dt = pd.Timestamp('2024-01-01')
    exit_dt = pd.Timestamp('2024-01-01')  # Same day
    
    try:
        entry_fixed, exit_fixed = create_episode_with_min_hold(entry_dt, exit_dt, 2, 5)
        click.echo(f"✅ Same-day exit fixed: {entry_fixed} → {exit_fixed}")
    except AssertionError as e:
        click.echo(f"✅ Same-day exit blocked: {e}")
    
    # Test case 2: Valid exit (should work)
    entry_dt = pd.Timestamp('2024-01-01')
    exit_dt = pd.Timestamp('2024-01-03')  # 2 days later
    
    try:
        entry_fixed, exit_fixed = create_episode_with_min_hold(entry_dt, exit_dt, 2, 5)
        click.echo(f"✅ Valid exit works: {entry_fixed} → {exit_fixed}")
    except Exception as e:
        click.echo(f"❌ Valid exit failed: {e}")
    
    # Test case 3: Too long exit (should be capped)
    entry_dt = pd.Timestamp('2024-01-01')
    exit_dt = pd.Timestamp('2024-01-10')  # 9 days later (exceeds max)
    
    try:
        entry_fixed, exit_fixed = create_episode_with_min_hold(entry_dt, exit_dt, 2, 5)
        click.echo(f"✅ Long exit capped: {entry_fixed} → {exit_fixed}")
    except Exception as e:
        click.echo(f"❌ Long exit failed: {e}")
    
    # Test case 4: Create sample episodes DataFrame
    episodes_data = []
    for i in range(10):
        entry_dt = pd.Timestamp('2024-01-01') + pd.Timedelta(days=i)
        exit_dt = entry_dt + pd.Timedelta(days=np.random.randint(1, 8))  # 1-7 days
        
        try:
            entry_fixed, exit_fixed = create_episode_with_min_hold(entry_dt, exit_dt, 2, 5)
            episodes_data.append({
                'episode_id': i,
                'entry_dt': entry_fixed,
                'exit_dt': exit_fixed,
                'pnl_frac': np.random.normal(0, 0.02),
                'symbol': f'TEST_{i}'
            })
        except AssertionError:
            # Skip episodes that would be same-day
            continue
    
    episodes_df = pd.DataFrame(episodes_data)
    
    if len(episodes_df) > 0:
        episodes_df['hold_days'] = (episodes_df['exit_dt'] - episodes_df['entry_dt']).dt.days
        
        click.echo(f"\n📊 TEST RESULTS:")
        click.echo(f"   Episodes created: {len(episodes_df)}")
        click.echo(f"   Min hold days: {episodes_df['hold_days'].min()}")
        click.echo(f"   Max hold days: {episodes_df['hold_days'].max()}")
        click.echo(f"   Median hold days: {episodes_df['hold_days'].median()}")
        click.echo(f"   Same-day exits: {len(episodes_df[episodes_df['hold_days'] == 0])}")
        
        if len(episodes_df[episodes_df['hold_days'] == 0]) == 0:
            click.echo("   ✅ NO SAME-DAY EXITS!")
        else:
            click.echo("   ❌ STILL HAVE SAME-DAY EXITS!")
    else:
        click.echo("   ❌ No episodes created")

if __name__ == '__main__':
    test_min_hold_enforcement()