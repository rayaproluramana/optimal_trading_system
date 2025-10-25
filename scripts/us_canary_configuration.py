#!/usr/bin/env python3
"""
US Canary Configuration - Production Deployment
Implements the frozen US canary config deltas for production
"""

import pandas as pd
import numpy as np
import os
import sys
from datetime import datetime, timedelta
import warnings
warnings.filterwarnings('ignore')

def create_us_canary_config():
    """Create the frozen US canary configuration"""
    print("Creating US Canary Configuration")
    print("=" * 50)
    
    config = {
        'market': 'US',
        'timezone': 'America/New_York',
        'calendar': 'XNYS+XNAS regular (09:30-16:00), no auctions',
        'settlement': 'T+1 (post-May-24)',
        
        'universe': {
            'universe': 'Russell1000 (or S&P500)',
            'price_floor': 3.0,
            'adv_floor_usd': 25000000,
            'borrowable_only': True  # if shorting
        },
        
        'execution': {
            'rebalance_epsilon_bps': 325,
            'rebalance_turnover_budget_gross': 0.05,
            'max_rebalance_symbols_per_day': 2,
            'queue_policy': 'largest_drift_first',
            'rebalance_queue_carryover': True,
            'boot_sessions': 3,
            'rebalance_turnover_budget_gross_boot': 0.04,
            'max_rebalance_symbols_per_day_boot': 1,
            'participation_max': 0.10,
            'adv_cap_p95': 0.04,
            'hard_cap_parent_orders_per_day': 10,
            'order_counting': 'parent_coalesced_15m'
        },
        
        'costs': {
            'fee_bundle': 'commissions+SEC/FINRA+venue+slippage',
            'cost_floor_bps': 5,
            'slippage_model': 'spread_half * participation_multiplier'
        },
        
        'integrity_guards': {
            'recon_abs_diff_max': 1e-4,
            'join_coverage_min_pct': 95,
            'delay_pm1_sr_worse_than_base': True,
            'stress_slice_sr_min': 0.3
        }
    }
    
    print("US Canary Configuration:")
    print(f"  Market: {config['market']}")
    print(f"  Timezone: {config['timezone']}")
    print(f"  Calendar: {config['calendar']}")
    print(f"  Settlement: {config['settlement']}")
    print()
    print("Universe:")
    print(f"  Universe: {config['universe']['universe']}")
    print(f"  Price Floor: ${config['universe']['price_floor']}")
    print(f"  ADV Floor: ${config['universe']['adv_floor_usd']:,}")
    print(f"  Borrowable Only: {config['universe']['borrowable_only']}")
    print()
    print("Execution:")
    print(f"  Rebalance Epsilon: {config['execution']['rebalance_epsilon_bps']} bps")
    print(f"  Turnover Budget: {config['execution']['rebalance_turnover_budget_gross']:.1%}")
    print(f"  Max Symbols/Day: {config['execution']['max_rebalance_symbols_per_day']}")
    print(f"  Participation Max: {config['execution']['participation_max']:.1%}")
    print(f"  ADV Cap P95: {config['execution']['adv_cap_p95']:.1%}")
    print(f"  Parent Cap: {config['execution']['hard_cap_parent_orders_per_day']}")
    print()
    print("Costs:")
    print(f"  Fee Bundle: {config['costs']['fee_bundle']}")
    print(f"  Cost Floor: {config['costs']['cost_floor_bps']} bps")
    print(f"  Slippage Model: {config['costs']['slippage_model']}")
    print()
    print("Integrity Guards:")
    print(f"  Recon Max Diff: {config['integrity_guards']['recon_abs_diff_max']}")
    print(f"  Coverage Min: {config['integrity_guards']['join_coverage_min_pct']}%")
    print(f"  Delay Perturbation: {config['integrity_guards']['delay_pm1_sr_worse_than_base']}")
    print(f"  Stress Slice Min: {config['integrity_guards']['stress_slice_sr_min']}")
    
    return config

def create_us_canary_plan():
    """Create the US canary deployment plan"""
    print("\nUS Canary Deployment Plan")
    print("=" * 50)
    
    plan = {
        'size': '3-5% US sleeve (notional)',
        'duration': '40-60 trading days',
        'parity': 'same paper/live parity + evidence pack as NSE',
        
        'promotion_gate': {
            'duration': 'last 10 trading days all green',
            'breadth': 'US breadth >= 75%',
            'sharpe': 'median NW-Sharpe >= 1.6',
            'costs': 'median <= 40 bps',
            'tails': '<= (3 / 6 / 10)'
        },
        
        'monitoring': {
            'earnings_clusters': 'expect flow spikes Tue-Thu',
            'fomc': 'respect boot regime',
            'dst_switches': 'verify calendar boundaries',
            't_plus_1': 'ensure cash/locate flows reconcile',
            'odd_lot': 'keep parent-coalesced counting'
        }
    }
    
    print("Canary Plan:")
    print(f"  Size: {plan['size']}")
    print(f"  Duration: {plan['duration']}")
    print(f"  Parity: {plan['parity']}")
    print()
    print("Promotion Gate:")
    print(f"  Duration: {plan['promotion_gate']['duration']}")
    print(f"  Breadth: {plan['promotion_gate']['breadth']}")
    print(f"  Sharpe: {plan['promotion_gate']['sharpe']}")
    print(f"  Costs: {plan['promotion_gate']['costs']}")
    print(f"  Tails: {plan['promotion_gate']['tails']}")
    print()
    print("US-Specific Monitoring:")
    print(f"  Earnings Clusters: {plan['monitoring']['earnings_clusters']}")
    print(f"  FOMC: {plan['monitoring']['fomc']}")
    print(f"  DST Switches: {plan['monitoring']['dst_switches']}")
    print(f"  T+1 Settlement: {plan['monitoring']['t_plus_1']}")
    print(f"  Odd-Lot: {plan['monitoring']['odd_lot']}")
    
    return plan

def create_week_1_checklist():
    """Create the Week-1 checklist for US sleeve"""
    print("\nWeek-1 Checklist (US Sleeve)")
    print("=" * 50)
    
    checklist = {
        'integrity': {
            'recon': '<= 1e-4',
            'coverage': '>= 95%',
            'policy_path_diffs': '= 0'
        },
        'flow': {
            'parent_median': '<= 3',
            'parent_p90': '<= 6',
            'parent_max': '<= 10',
            'participation': 'within cap'
        },
        'costs': {
            'median': '<= 40 bps',
            'floor': '>= 5 bps enforced'
        },
        'risk': {
            'nw_sharpe_ci_lo_20d': '>= 1.0',
            'nw_sharpe_ci_lo_40d': '>= 1.0',
            'stress_slice': '>= 0.3'
        },
        'actions': {
            'none_unless': 'YELLOW',
            'red_action': 'flatten -> exits-only -> incident + WORM'
        }
    }
    
    print("Integrity:")
    print(f"  Recon: {checklist['integrity']['recon']}")
    print(f"  Coverage: {checklist['integrity']['coverage']}")
    print(f"  Policy Path Diffs: {checklist['integrity']['policy_path_diffs']}")
    print()
    print("Flow:")
    print(f"  Parent Median: {checklist['flow']['parent_median']}")
    print(f"  Parent P90: {checklist['flow']['parent_p90']}")
    print(f"  Parent Max: {checklist['flow']['parent_max']}")
    print(f"  Participation: {checklist['flow']['participation']}")
    print()
    print("Costs:")
    print(f"  Median: {checklist['costs']['median']}")
    print(f"  Floor: {checklist['costs']['floor']}")
    print()
    print("Risk:")
    print(f"  NW-Sharpe CI-lo (20D): {checklist['risk']['nw_sharpe_ci_lo_20d']}")
    print(f"  NW-Sharpe CI-lo (40D): {checklist['risk']['nw_sharpe_ci_lo_40d']}")
    print(f"  Stress Slice: {checklist['risk']['stress_slice']}")
    print()
    print("Actions:")
    print(f"  None Unless: {checklist['actions']['none_unless']}")
    print(f"  RED Action: {checklist['actions']['red_action']}")
    
    return checklist

def create_guarded_backlog():
    """Create the guarded backlog for Track B revisits"""
    print("\nGuarded Backlog (Track B Revisits)")
    print("=" * 50)
    
    backlog = {
        'micro_grid': {
            'breakout': [20, 40, 60],
            'vol_window': [10, 20, 30],
            'regime_pct': [0.60, 0.65, 0.70]
        },
        'validation': {
            'purged_k_fold': 'with embargo',
            'walk_forward': '2020-22 tune -> 2023-25 OOS',
            'spa_dsr': 'significance testing',
            'threshold_sensitivity': 'no wild swings',
            'perturbation': 'delay+/-1 hurts'
        },
        'policy': {
            'change_max': '2 knobs at a time',
            'ab_challenger': 'vs champion runbook',
            'promotion_criteria': 'OOS improvement >= 10% and all gates green'
        }
    }
    
    print("Micro-Grid (two knobs at a time):")
    print(f"  Breakout: {backlog['micro_grid']['breakout']}")
    print(f"  Vol Window: {backlog['micro_grid']['vol_window']}")
    print(f"  Regime Pct: {backlog['micro_grid']['regime_pct']}")
    print()
    print("Validation:")
    print(f"  Purged K-Fold: {backlog['validation']['purged_k_fold']}")
    print(f"  Walk-Forward: {backlog['validation']['walk_forward']}")
    print(f"  SPA/DSR: {backlog['validation']['spa_dsr']}")
    print(f"  Threshold Sensitivity: {backlog['validation']['threshold_sensitivity']}")
    print(f"  Perturbation: {backlog['validation']['perturbation']}")
    print()
    print("Policy:")
    print(f"  Change Max: {backlog['policy']['change_max']}")
    print(f"  A/B Challenger: {backlog['policy']['ab_challenger']}")
    print(f"  Promotion Criteria: {backlog['policy']['promotion_criteria']}")
    
    return backlog

def create_external_comms():
    """Create external communications template"""
    print("\nExternal Communications (US)")
    print("=" * 50)
    
    comms = """
"US sleeve deployed in canary (3-5%) under institutional guardrails. 
24-quarter backtest shows 75% positive quarters, NW-Sharpe ~1.7, 
median costs 6 bps. Live parity and evidence packs published daily; 
promotion contingent on 10-day gate."
"""
    
    print("External Comms Template:")
    print(comms)
    
    return comms

def main():
    """Main execution function"""
    print("US Canary Configuration - Production Deployment")
    print("=" * 70)
    print(f"Started at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print()
    
    # Create all components
    config = create_us_canary_config()
    plan = create_us_canary_plan()
    checklist = create_week_1_checklist()
    backlog = create_guarded_backlog()
    comms = create_external_comms()
    
    # Save configuration
    import json
    with open('us_canary_config.json', 'w') as f:
        json.dump({
            'config': config,
            'plan': plan,
            'checklist': checklist,
            'backlog': backlog,
            'comms': comms
        }, f, indent=2)
    
    print(f"\nConfiguration saved to: us_canary_config.json")
    
    # Final summary
    print(f"\nFinal Summary:")
    print("=" * 30)
    print("GO Decision: US Track A (ops/market-structure)")
    print("Status: PRODUCTION READY")
    print("Deployment: Canary (3-5% sleeve)")
    print("Duration: 40-60 trading days")
    print("Promotion: 10-day gate with all criteria")
    print("Track B: Parked as challenger (overfitting)")
    
    print(f"\nUS Canary configuration completed!")
    print(f"Finished at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")

if __name__ == "__main__":
    main()