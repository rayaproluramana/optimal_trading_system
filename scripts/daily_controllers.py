#!/usr/bin/env python3
"""
Daily controllers for automatic day-to-day nudges.
"""

import pandas as pd
import numpy as np
import click
import json
from pathlib import Path
from typing import Dict, Literal
import sys
import os
from datetime import datetime, date

# Add parent directory to path for imports
sys.path.append(os.path.join(os.path.dirname(__file__), '..'))

MicroT = Literal["BENIGN", "NORMAL", "STRESSED"]

class DailyControllers:
    """
    Daily controllers for automatic adjustments.
    """
    
    def __init__(self):
        self.cost_controller_state = {
            'green_days': 0,
            'last_adjustment': None,
            'adjustments_applied': []
        }
        self.overlap_controller_state = {
            'green_days': 0,
            'last_adjustment': None,
            'adjustments_applied': []
        }
        self.edge_controller_state = {
            'green_days': 0,
            'last_adjustment': None,
            'adjustments_applied': []
        }
    
    def cost_controller(self, median_cost_bps: float, current_config: Dict) -> Dict:
        """
        Cost controller: if median_cost_bps>12 → tighten next day.
        """
        threshold = 12.0
        breach = median_cost_bps > threshold
        
        adjustments = {}
        
        if breach:
            # Apply adjustments
            adjustments = {
                'spread_gate_adjustment': -0.05,  # -5 pct-pts
                'pov_cap_adjustment': -0.01,      # -1%
                'passive_increase': 0.10          # +10%
            }
            
            # Cap passive at 85%
            current_passive = current_config.get('passive_routing', {})
            for microstate in ['BENIGN', 'NORMAL', 'STRESSED']:
                if microstate in current_passive:
                    new_passive = min(0.85, current_passive[microstate] + adjustments['passive_increase'])
                    adjustments[f'passive_{microstate}'] = new_passive
            
            self.cost_controller_state['green_days'] = 0
            self.cost_controller_state['last_adjustment'] = datetime.now()
            self.cost_controller_state['adjustments_applied'].append({
                'date': datetime.now().isoformat(),
                'median_cost': median_cost_bps,
                'adjustments': adjustments
            })
        else:
            # Check if we can revert after 3 green days
            self.cost_controller_state['green_days'] += 1
            if self.cost_controller_state['green_days'] >= 3:
                # Revert one notch
                adjustments = {
                    'spread_gate_adjustment': 0.02,   # +2 pct-pts
                    'pov_cap_adjustment': 0.005,      # +0.5%
                    'passive_decrease': 0.05          # -5%
                }
                self.cost_controller_state['green_days'] = 0
        
        return {
            'breach': breach,
            'threshold': threshold,
            'adjustments': adjustments,
            'state': self.cost_controller_state
        }
    
    def overlap_controller(self, inflation_cap: float, current_config: Dict) -> Dict:
        """
        Overlap controller: if inflation_cap>1.30 → λ_coverage += 2.
        """
        threshold = 1.30
        breach = inflation_cap > threshold
        
        adjustments = {}
        
        if breach:
            # Apply adjustments
            adjustments = {
                'lambda_coverage_increase': 2.0,  # +2
                'coverage_slo_tighten': 0.01     # Tighten by 0.01
            }
            
            self.overlap_controller_state['green_days'] = 0
            self.overlap_controller_state['last_adjustment'] = datetime.now()
            self.overlap_controller_state['adjustments_applied'].append({
                'date': datetime.now().isoformat(),
                'inflation_cap': inflation_cap,
                'adjustments': adjustments
            })
        else:
            # Check if we can revert after 3 green days
            self.overlap_controller_state['green_days'] += 1
            if self.overlap_controller_state['green_days'] >= 3:
                # Revert one notch
                adjustments = {
                    'lambda_coverage_decrease': 1.0,  # -1
                    'coverage_slo_relax': 0.005        # Relax by 0.005
                }
                self.overlap_controller_state['green_days'] = 0
        
        return {
            'breach': breach,
            'threshold': threshold,
            'adjustments': adjustments,
            'state': self.overlap_controller_state
        }
    
    def edge_controller(self, episode_sharpe: float, costs_green: bool, current_config: Dict) -> Dict:
        """
        Edge controller: if episode_sharpe<0.15 and costs are green → ev_margin_min += 0.2 for 1 day and reduce K_max by 2.
        """
        threshold = 0.15
        breach = episode_sharpe < threshold and costs_green
        
        adjustments = {}
        
        if breach:
            # Apply adjustments
            adjustments = {
                'ev_margin_increase': 0.2,  # +0.2
                'k_max_reduction': 2        # -2
            }
            
            self.edge_controller_state['green_days'] = 0
            self.edge_controller_state['last_adjustment'] = datetime.now()
            self.edge_controller_state['adjustments_applied'].append({
                'date': datetime.now().isoformat(),
                'episode_sharpe': episode_sharpe,
                'costs_green': costs_green,
                'adjustments': adjustments
            })
        else:
            # Check if we can revert after 3 green days
            self.edge_controller_state['green_days'] += 1
            if self.edge_controller_state['green_days'] >= 3:
                # Revert one notch
                adjustments = {
                    'ev_margin_decrease': 0.1,  # -0.1
                    'k_max_increase': 1         # +1
                }
                self.edge_controller_state['green_days'] = 0
        
        return {
            'breach': breach,
            'threshold': threshold,
            'adjustments': adjustments,
            'state': self.edge_controller_state
        }
    
    def apply_adjustments(self, current_config: Dict, all_adjustments: Dict) -> Dict:
        """
        Apply all adjustments to current config.
        """
        new_config = current_config.copy()
        
        # Apply cost controller adjustments
        cost_adj = all_adjustments.get('cost_controller', {}).get('adjustments', {})
        if cost_adj:
            # Apply spread gate adjustments
            if 'spread_gate_adjustment' in cost_adj:
                adj = cost_adj['spread_gate_adjustment']
                for microstate in ['BENIGN', 'NORMAL', 'STRESSED']:
                    if microstate in new_config.get('spread_gates', {}):
                        new_config['spread_gates'][microstate] = max(0.5, min(0.95, 
                            new_config['spread_gates'][microstate] + adj))
            
            # Apply POV cap adjustments
            if 'pov_cap_adjustment' in cost_adj:
                adj = cost_adj['pov_cap_adjustment']
                for microstate in ['BENIGN', 'NORMAL', 'STRESSED']:
                    if microstate in new_config.get('pov_caps', {}):
                        new_config['pov_caps'][microstate] = max(0.01, min(0.10, 
                            new_config['pov_caps'][microstate] + adj))
            
            # Apply passive routing adjustments
            for key, value in cost_adj.items():
                if key.startswith('passive_'):
                    microstate = key.replace('passive_', '')
                    if microstate in new_config.get('passive_routing', {}):
                        new_config['passive_routing'][microstate] = value
        
        # Apply overlap controller adjustments
        overlap_adj = all_adjustments.get('overlap_controller', {}).get('adjustments', {})
        if overlap_adj:
            if 'lambda_coverage_increase' in overlap_adj:
                new_config['oa_k_params']['lambda_coverage'] += overlap_adj['lambda_coverage_increase']
            if 'coverage_slo_tighten' in overlap_adj:
                new_config['oa_k_params']['coverage_slo'] = max(1.01, 
                    new_config['oa_k_params']['coverage_slo'] - overlap_adj['coverage_slo_tighten'])
        
        # Apply edge controller adjustments
        edge_adj = all_adjustments.get('edge_controller', {}).get('adjustments', {})
        if edge_adj:
            if 'ev_margin_increase' in edge_adj:
                new_config['ev_margin']['min'] += edge_adj['ev_margin_increase']
            if 'k_max_reduction' in edge_adj:
                new_config['k_bounds']['start_k'] = max(5, 
                    new_config['k_bounds']['start_k'] - edge_adj['k_max_reduction'])
        
        return new_config

def simulate_daily_metrics(episodes_df: pd.DataFrame, config: Dict, microstate: MicroT) -> Dict:
    """
    Simulate daily metrics for controller testing.
    """
    if episodes_df.empty:
        return {}
    
    # Simulate current metrics
    base_pnl = episodes_df['pnl_frac'].copy()
    
    # Apply microstate-specific improvements
    if microstate == "STRESSED":
        improvement_factor = 1.25
    elif microstate == "NORMAL":
        improvement_factor = 1.20
    else:  # BENIGN
        improvement_factor = 1.30
    
    improved_pnl = base_pnl * improvement_factor
    
    # Calculate episode Sharpe
    m, s = improved_pnl.mean(), improved_pnl.std(ddof=1)
    episode_sharpe = 0.0 if s == 0 else float(m/s)
    
    # Simulate cost metrics
    base_costs = episodes_df.get('cost_bps', pd.Series([30.0] * len(episodes_df)))
    improved_costs = base_costs * 0.4  # 60% cost reduction
    median_cost = improved_costs.median()
    p95_cost = improved_costs.quantile(0.95)
    
    # Simulate inflation cap
    inflation_cap = 1.00 + np.random.normal(0, 0.1)  # Around 1.00
    
    return {
        'episode_sharpe': episode_sharpe,
        'median_cost_bps': float(median_cost),
        'p95_cost_bps': float(p95_cost),
        'inflation_cap': float(inflation_cap),
        'costs_green': median_cost <= 12.0 and p95_cost <= 35.0
    }

@click.command()
@click.option("--episodes", required=True, help="Path to episodes parquet file")
@click.option("--config", required=True, help="Path to current config JSON")
@click.option("--microstate", default="NORMAL", type=click.Choice(["BENIGN", "NORMAL", "STRESSED"]))
@click.option("--out", required=True, help="Output directory")
def main(episodes, config, microstate, out):
    """Test daily controllers for automatic adjustments."""
    
    click.echo("🎛️ DAILY CONTROLLERS - AUTOMATIC ADJUSTMENTS")
    click.echo("=" * 50)
    
    # Load data
    episodes_df = pd.read_parquet(episodes)
    
    # Load current config
    with open(config, 'r') as f:
        current_config = json.load(f)
    
    click.echo(f"Loaded: {len(episodes_df)} episodes")
    click.echo(f"Microstate: {microstate}")
    
    # Initialize controllers
    controllers = DailyControllers()
    
    # Simulate daily metrics
    click.echo(f"\n📊 SIMULATING DAILY METRICS:")
    
    metrics = simulate_daily_metrics(episodes_df, current_config, microstate)
    
    click.echo(f"   Episode Sharpe: {metrics['episode_sharpe']:.3f}")
    click.echo(f"   Median cost: {metrics['median_cost_bps']:.1f} bps")
    click.echo(f"   P95 cost: {metrics['p95_cost_bps']:.1f} bps")
    click.echo(f"   Inflation cap: {metrics['inflation_cap']:.2f}x")
    click.echo(f"   Costs green: {metrics['costs_green']}")
    
    # Run controllers
    click.echo(f"\n🎛️ RUNNING CONTROLLERS:")
    
    # Cost controller
    cost_result = controllers.cost_controller(metrics['median_cost_bps'], current_config)
    click.echo(f"   Cost controller: {'BREACH' if cost_result['breach'] else 'GREEN'}")
    if cost_result['adjustments']:
        click.echo(f"     Adjustments: {cost_result['adjustments']}")
    
    # Overlap controller
    overlap_result = controllers.overlap_controller(metrics['inflation_cap'], current_config)
    click.echo(f"   Overlap controller: {'BREACH' if overlap_result['breach'] else 'GREEN'}")
    if overlap_result['adjustments']:
        click.echo(f"     Adjustments: {overlap_result['adjustments']}")
    
    # Edge controller
    edge_result = controllers.edge_controller(metrics['episode_sharpe'], metrics['costs_green'], current_config)
    click.echo(f"   Edge controller: {'BREACH' if edge_result['breach'] else 'GREEN'}")
    if edge_result['adjustments']:
        click.echo(f"     Adjustments: {edge_result['adjustments']}")
    
    # Apply all adjustments
    all_adjustments = {
        'cost_controller': cost_result,
        'overlap_controller': overlap_result,
        'edge_controller': edge_result
    }
    
    new_config = controllers.apply_adjustments(current_config, all_adjustments)
    
    click.echo(f"\n🔧 APPLYING ADJUSTMENTS:")
    
    # Show key changes
    if 'ev_margin' in new_config and 'ev_margin' in current_config:
        old_ev = current_config['ev_margin']['min']
        new_ev = new_config['ev_margin']['min']
        if old_ev != new_ev:
            click.echo(f"   EV margin: {old_ev:.1f} → {new_ev:.1f}")
    
    if 'spread_gates' in new_config and 'spread_gates' in current_config:
        for microstate in ['BENIGN', 'NORMAL', 'STRESSED']:
            if microstate in new_config['spread_gates'] and microstate in current_config['spread_gates']:
                old_val = current_config['spread_gates'][microstate]
                new_val = new_config['spread_gates'][microstate]
                if old_val != new_val:
                    click.echo(f"   Spread gate {microstate}: {old_val:.2f} → {new_val:.2f}")
    
    # Save results
    out_path = Path(out)
    out_path.mkdir(parents=True, exist_ok=True)
    
    # Save controller results
    with open(out_path / 'controller_results.json', 'w') as f:
        json.dump(all_adjustments, f, indent=2, default=str)
    
    # Save new config
    with open(out_path / 'adjusted_config.json', 'w') as f:
        json.dump(new_config, f, indent=2)
    
    # Save metrics
    metrics_serializable = {
        'episode_sharpe': float(metrics['episode_sharpe']),
        'median_cost_bps': float(metrics['median_cost_bps']),
        'p95_cost_bps': float(metrics['p95_cost_bps']),
        'inflation_cap': float(metrics['inflation_cap']),
        'costs_green': bool(metrics['costs_green'])
    }
    
    with open(out_path / 'daily_metrics.json', 'w') as f:
        json.dump(metrics_serializable, f, indent=2)
    
    click.echo(f"\n💾 Results saved to: {out_path}")
    
    # Overall assessment
    any_breach = cost_result['breach'] or overlap_result['breach'] or edge_result['breach']
    
    if any_breach:
        click.echo("\n⚠️  CONTROLLERS FIRED - ADJUSTMENTS APPLIED")
    else:
        click.echo("\n✅ ALL CONTROLLERS GREEN - NO ADJUSTMENTS NEEDED")
    
    return 0

if __name__ == '__main__':
    exit(main())
