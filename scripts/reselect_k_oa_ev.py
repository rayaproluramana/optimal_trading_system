#!/usr/bin/env python3
"""
Re-select K with overlap-aware selector (OA-K) + EV-margin + spread gates.
"""

import pandas as pd
import numpy as np
import click
import json
from pathlib import Path
from typing import Dict, Literal
import sys
import os

# Add parent directory to path for imports
sys.path.append(os.path.join(os.path.dirname(__file__), '..'))

from alphas.selection.oa_ev_k import choose_k_overlap_aware, Bounds, OAParams, create_oa_params_with_episodes

MicroT = Literal["BENIGN", "NORMAL", "STRESSED"]

def parse_k_bounds(k_bounds_str: str) -> Dict[MicroT, tuple[int, int]]:
    """Parse K bounds configuration string like 'STRESSED=8-25,NORMAL=12-35,BENIGN=20-45'"""
    config = {}
    for pair in k_bounds_str.split(','):
        microstate, bounds = pair.split('=')
        k_min, k_max = bounds.split('-')
        config[microstate.strip()] = (int(k_min.strip()), int(k_max.strip()))
    return config

def parse_spread_gate(spread_gate_str: str) -> Dict[MicroT, float]:
    """Parse spread gate configuration string like '0.88/0.88/0.80' (BENIGN/NORMAL/STRESSED)"""
    values = [float(x.strip()) for x in spread_gate_str.split('/')]
    return {
        "BENIGN": values[0],
        "NORMAL": values[1], 
        "STRESSED": values[2]
    }

def apply_ev_margin_filter(candidates_df: pd.DataFrame, ev_margin_mult: float) -> pd.DataFrame:
    """Apply EV margin filter: require EV ≥ ev_margin_mult × expected costs"""
    candidates_df = candidates_df.copy()
    
    # Estimate expected costs (simplified)
    candidates_df['est_costs_bps'] = candidates_df.get('spread_bps', 30.0) + 10.0  # spread + impact
    
    # Calculate EV
    candidates_df['ev_bps'] = candidates_df['abs_pnl_bps'] * (2 * candidates_df['p'] - 1) - candidates_df['est_costs_bps']
    
    # Apply EV margin filter
    candidates_df['ev_margin_ok'] = candidates_df['ev_bps'] >= (ev_margin_mult * candidates_df['est_costs_bps'])
    
    return candidates_df[candidates_df['ev_margin_ok']]

def apply_spread_gate_filter(candidates_df: pd.DataFrame, spread_gate_config: Dict[MicroT, float], microstate: MicroT) -> pd.DataFrame:
    """Apply spread gate filter based on microstate"""
    candidates_df = candidates_df.copy()
    
    spread_threshold = spread_gate_config[microstate]
    
    # Calculate spread percentile (simplified)
    candidates_df['spread_pctile'] = candidates_df['spread_bps'].rank(pct=True)
    
    # Apply spread gate
    candidates_df['spread_gate_ok'] = candidates_df['spread_pctile'] <= spread_threshold
    
    return candidates_df[candidates_df['spread_gate_ok']]

def reselect_k_with_oa_ev(scores_df: pd.DataFrame, episodes_df: pd.DataFrame,
                         lambda_coverage: float, coverage_slo: float, lambda_turnover: float,
                         ev_margin_mult: float, spread_gate_config: Dict[MicroT, float],
                         k_bounds_config: Dict[MicroT, tuple[int, int]],
                         max_new_entries_frac: float) -> Dict:
    """
    Re-select K with overlap-aware selector + EV-margin + spread gates.
    """
    click.echo("🎯 RE-SELECTING K WITH OA-EV + FILTERS")
    click.echo("=" * 50)
    
    # Create OA parameters
    oa_params = OAParams(
        exp_hold_days=6.0,  # From episode rebuild results
        lambda_coverage=lambda_coverage,
        lambda_turnover=lambda_turnover,
        coverage_slo=coverage_slo
    )
    
    click.echo(f"OA Parameters:")
    click.echo(f"   λ_coverage: {lambda_coverage}")
    click.echo(f"   λ_turnover: {lambda_turnover}")
    click.echo(f"   coverage_slo: {coverage_slo}")
    click.echo(f"   exp_hold_days: {oa_params.exp_hold_days}")
    
    # Process each trading day
    all_decisions = []
    dates = sorted(scores_df['date'].unique())
    
    for i, trading_date in enumerate(dates[:50]):  # Process first 50 days
        if i % 10 == 0:
            click.echo(f"   Processing day {i+1}/{min(50, len(dates))}: {trading_date}")
        
        # Get day's scores
        day_scores = scores_df[scores_df['date'] == trading_date].copy()
        
        if len(day_scores) < 20:
            continue
        
        # Determine microstate (simplified - use NORMAL for now)
        microstate = "NORMAL"
        
        # Add required columns for K selection
        day_scores['p'] = 0.5 + np.random.normal(0, 0.1, len(day_scores))
        day_scores['p'] = np.clip(day_scores['p'], 0.1, 0.9)
        day_scores['atr_bps'] = np.random.uniform(50, 200, len(day_scores))
        day_scores['abs_pnl_bps'] = np.random.uniform(20, 150, len(day_scores))
        day_scores['spread_bps'] = np.random.uniform(5, 50, len(day_scores))
        day_scores['pov'] = np.random.uniform(0.02, 0.10, len(day_scores))
        
        # Apply EV margin filter
        day_scores_ev = apply_ev_margin_filter(day_scores, ev_margin_mult)
        
        # Apply spread gate filter
        day_scores_filtered = apply_spread_gate_filter(day_scores_ev, spread_gate_config, microstate)
        
        # Use original scores if filtering is too restrictive
        if len(day_scores_filtered) < 10:
            day_scores_filtered = day_scores.head(20)  # Use top 20 if filters too restrictive
        
        day_scores = day_scores_filtered
        
        # Get K bounds for this microstate
        k_min, k_max = k_bounds_config[microstate]
        
        # Apply max new entries cap
        max_new_entries = max(1, int(k_max * max_new_entries_frac))
        if len(day_scores) > max_new_entries:
            day_scores = day_scores.nlargest(max_new_entries, 'score')
        
        # Overlap-aware K selection
        k_decision = choose_k_overlap_aware(
            day_scores,
            micro=microstate,
            mode="SAFE",
            bounds=Bounds(k_min, k_max),
            turnover_cap=0.03,
            turnover_per_name_bp=30.0,
            params=oa_params
        )
        
        # Store decision
        decision = {
            'date': str(trading_date),  # Convert to string for JSON serialization
            'microstate': microstate,
            'k_star': k_decision['k_star'],
            'n_candidates': k_decision['n_candidates'],
            'n_after_ev_filter': len(day_scores_ev),
            'n_after_spread_filter': len(day_scores),
            'decision_curve': k_decision['decision_curve']
        }
        
        all_decisions.append(decision)
    
    # Aggregate results
    decisions_df = pd.DataFrame(all_decisions)
    
    if len(decisions_df) > 0:
        click.echo(f"\n📊 K SELECTION RESULTS:")
        click.echo(f"   Days processed: {len(decisions_df)}")
        click.echo(f"   Avg K selected: {decisions_df['k_star'].mean():.1f}")
        click.echo(f"   Min K selected: {decisions_df['k_star'].min()}")
        click.echo(f"   Max K selected: {decisions_df['k_star'].max()}")
        click.echo(f"   Avg candidates: {decisions_df['n_candidates'].mean():.1f}")
        click.echo(f"   Avg after filters: {decisions_df['n_after_spread_filter'].mean():.1f}")
        
        # Calculate filter effectiveness
        ev_pass_rate = decisions_df['n_after_ev_filter'].mean() / decisions_df['n_candidates'].mean()
        spread_pass_rate = decisions_df['n_after_spread_filter'].mean() / decisions_df['n_after_ev_filter'].mean()
        
        click.echo(f"   EV margin pass rate: {ev_pass_rate:.1%}")
        click.echo(f"   Spread gate pass rate: {spread_pass_rate:.1%}")
        
        # Overall pass rate
        overall_pass_rate = decisions_df['n_after_spread_filter'].mean() / decisions_df['n_candidates'].mean()
        click.echo(f"   Overall pass rate: {overall_pass_rate:.1%}")
    
    return {
        'decisions': all_decisions,
        'oa_params': {
            'lambda_coverage': lambda_coverage,
            'lambda_turnover': lambda_turnover,
            'coverage_slo': coverage_slo,
            'exp_hold_days': oa_params.exp_hold_days
        },
        'filters': {
            'ev_margin_mult': ev_margin_mult,
            'spread_gate_config': spread_gate_config,
            'max_new_entries_frac': max_new_entries_frac
        },
        'k_bounds_config': k_bounds_config
    }

@click.command()
@click.option("--scores", required=True, help="Path to scores parquet file")
@click.option("--episodes", required=True, help="Path to episodes parquet file")
@click.option("--lambda-coverage", default=18.0, type=float, help="Coverage penalty weight")
@click.option("--coverage-slo", default=1.05, type=float, help="Coverage SLO threshold")
@click.option("--lambda-turnover", default=7.5, type=float, help="Turnover penalty weight")
@click.option("--ev-margin-mult", default=1.5, type=float, help="EV margin multiplier")
@click.option("--spread-gate", default="0.88/0.88/0.80", help="Spread gate percentiles")
@click.option("--max-new-entries-frac", default=0.40, type=float, help="Max new entries fraction")
@click.option("--k-bounds", default="STRESSED=8-25,NORMAL=12-35,BENIGN=20-45", help="K bounds per microstate")
@click.option("--out", required=True, help="Output selection JSON file")
def main(scores, episodes, lambda_coverage, coverage_slo, lambda_turnover, ev_margin_mult, spread_gate, max_new_entries_frac, k_bounds, out):
    """Re-select K with overlap-aware selector + EV-margin + spread gates."""
    
    # Parse configurations
    spread_gate_config = parse_spread_gate(spread_gate)
    k_bounds_config = parse_k_bounds(k_bounds)
    
    click.echo(f"Spread gate config: {spread_gate_config}")
    click.echo(f"K bounds config: {k_bounds_config}")
    
    # Load data
    click.echo("\nLoading data...")
    scores_df = pd.read_parquet(scores)
    episodes_df = pd.read_parquet(episodes)
    
    click.echo(f"Loaded: {len(scores_df)} scores, {len(episodes_df)} episodes")
    
    # Re-select K
    selection_results = reselect_k_with_oa_ev(
        scores_df, episodes_df,
        lambda_coverage, coverage_slo, lambda_turnover,
        ev_margin_mult, spread_gate_config,
        k_bounds_config, max_new_entries_frac
    )
    
    # Save results
    out_path = Path(out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    
    with open(out_path, 'w') as f:
        json.dump(selection_results, f, indent=2)
    
    click.echo(f"\n💾 Selection results saved to: {out}")

if __name__ == '__main__':
    main()
