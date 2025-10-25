#!/usr/bin/env python3
"""
Multi-Market Deployment Framework
Implements the locked-in execution plan for NSE and US markets
"""

import pandas as pd
import numpy as np
import os
import sys
from datetime import datetime, timedelta
import warnings
warnings.filterwarnings('ignore')

def create_capital_split_options():
    """Create capital split options as specified"""
    print("Capital Split Options")
    print("=" * 50)
    
    options = {
        'conservative': {
            'nse': 90,
            'us': 3,
            'cash_buffer': 7,
            'description': '90% NSE / 10% cash buffer; US 3-5% inside the 10%'
        },
        'balanced': {
            'nse': 80,
            'us': 5,
            'cash_buffer': 15,
            'description': '80% NSE / US 5% / 15% cash (gives room for stress overrides)'
        },
        'aggressive': {
            'nse': 75,
            'us': 8,
            'cash_buffer': 17,
            'description': '75% NSE / US 5-8% / 17-20% cash (only after 20D green)'
        }
    }
    
    for strategy, config in options.items():
        print(f"{strategy.upper()}:")
        print(f"  NSE: {config['nse']}%")
        print(f"  US: {config['us']}%")
        print(f"  Cash Buffer: {config['cash_buffer']}%")
        print(f"  Description: {config['description']}")
        print()
    
    return options

def create_book_level_risk_budget():
    """Create book-level risk budget configuration"""
    print("Book-Level Risk Budget")
    print("=" * 50)
    
    risk_budget = {
        'target_portfolio_vol': '10-15%',
        'sleeve_rc_caps': {
            'nse': '<= 70% RC',
            'us': '<= 30% RC'
        },
        'parent_caps': {
            'per_sleeve': '<= 10',
            'book_level': '<= 10',
            'rule': 'whichever is stricter at any minute'
        },
        'fx_hedge': {
            'usd_exposure': '80-100%',
            'instrument': 'USDINR forwards',
            'logging': 'hedge notionals in evidence pack'
        }
    }
    
    print(f"Target Portfolio Vol: {risk_budget['target_portfolio_vol']}")
    print()
    print("Sleeve RC Caps:")
    print(f"  NSE: {risk_budget['sleeve_rc_caps']['nse']}")
    print(f"  US: {risk_budget['sleeve_rc_caps']['us']}")
    print()
    print("Parent Caps:")
    print(f"  Per Sleeve: {risk_budget['parent_caps']['per_sleeve']}")
    print(f"  Book Level: {risk_budget['parent_caps']['book_level']}")
    print(f"  Rule: {risk_budget['parent_caps']['rule']}")
    print()
    print("FX Hygiene (if base in INR):")
    print(f"  USD Exposure: {risk_budget['fx_hedge']['usd_exposure']}")
    print(f"  Instrument: {risk_budget['fx_hedge']['instrument']}")
    print(f"  Logging: {risk_budget['fx_hedge']['logging']}")
    
    return risk_budget

def create_daily_guards():
    """Create daily guards for both sleeves"""
    print("\nDaily Guards (Both Sleeves)")
    print("=" * 50)
    
    guards = {
        'integrity': {
            'recon': '<= 1e-4',
            'coverage': '>= 95% on order days',
            'policy_path_diffs': '= 0'
        },
        'flow_tails': {
            'parent_coalesced': '15-min',
            'median': '<= 3',
            'p90': '<= 6',
            'max': '<= 10'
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
        'capacity_shock': {
            'sim_15bps': 'within limits',
            'sim_30bps': 'within limits'
        }
    }
    
    print("Integrity:")
    print(f"  Recon: {guards['integrity']['recon']}")
    print(f"  Coverage: {guards['integrity']['coverage']}")
    print(f"  Policy Path Diffs: {guards['integrity']['policy_path_diffs']}")
    print()
    print("Flow Tails (parent, 15-min coalesced):")
    print(f"  Median: {guards['flow_tails']['median']}")
    print(f"  P90: {guards['flow_tails']['p90']}")
    print(f"  Max: {guards['flow_tails']['max']}")
    print()
    print("Costs:")
    print(f"  Median: {guards['costs']['median']}")
    print(f"  Floor: {guards['costs']['floor']}")
    print()
    print("Risk:")
    print(f"  20D NW-Sharpe CI-lo: {guards['risk']['nw_sharpe_ci_lo_20d']}")
    print(f"  40D NW-Sharpe CI-lo: {guards['risk']['nw_sharpe_ci_lo_40d']}")
    print(f"  Stress Slice: {guards['risk']['stress_slice']}")
    print()
    print("Capacity Shock:")
    print(f"  +15 bps sim: {guards['capacity_shock']['sim_15bps']}")
    print(f"  +30 bps sim: {guards['capacity_shock']['sim_30bps']}")
    
    return guards

def create_us_specific_nudges():
    """Create US-specific nudges for Track A"""
    print("\nUS-Specific Nudges (Track A)")
    print("=" * 50)
    
    nudges = {
        'earnings_fomc_weeks': {
            'boot_sessions': 'keep active',
            'participation_max': '0.10',
            'parent_cap': 'never relax'
        },
        'calendars_dst': {
            'ny_clocks': 'confirm at each DST switch',
            'cron_cutover': 'keep alerts on'
        },
        't_plus_1': {
            'cash_reconcile': 'EOD',
            'borrows_reconcile': 'EOD',
            'fail_closed': 'if imbalance'
        }
    }
    
    print("Earnings/FOMC Weeks:")
    print(f"  Boot Sessions: {nudges['earnings_fomc_weeks']['boot_sessions']}")
    print(f"  Participation Max: {nudges['earnings_fomc_weeks']['participation_max']}")
    print(f"  Parent Cap: {nudges['earnings_fomc_weeks']['parent_cap']}")
    print()
    print("Calendars/DST:")
    print(f"  NY Clocks: {nudges['calendars_dst']['ny_clocks']}")
    print(f"  Cron Cutover: {nudges['calendars_dst']['cron_cutover']}")
    print()
    print("T+1 Cash & Locates:")
    print(f"  Cash Reconcile: {nudges['t_plus_1']['cash_reconcile']}")
    print(f"  Borrows Reconcile: {nudges['t_plus_1']['borrows_reconcile']}")
    print(f"  Fail Closed: {nudges['t_plus_1']['fail_closed']}")
    
    return nudges

def create_promotion_logic():
    """Create promotion logic for both markets"""
    print("\nPromotion Logic")
    print("=" * 50)
    
    promotion = {
        'us_canary': {
            'current': '3-5%',
            'target': '8-10%',
            'criteria': [
                '10 consecutive green days',
                'breadth >= 75%',
                'median NW-Sharpe >= 1.6',
                'costs <= 40 bps',
                'tails within 3/6/10'
            ]
        },
        'nse_ramp': {
            'status': 'continue existing promotion drumbeat',
            'change': 'no change'
        }
    }
    
    print("US Canary (3-5% -> 8-10%):")
    print("  Promote only after:")
    for criterion in promotion['us_canary']['criteria']:
        print(f"    - {criterion}")
    print()
    print("NSE Ramp:")
    print(f"  Status: {promotion['nse_ramp']['status']}")
    print(f"  Change: {promotion['nse_ramp']['change']}")
    
    return promotion

def create_daily_reporting_template():
    """Create daily reporting template"""
    print("\nDaily Reporting Template")
    print("=" * 50)
    
    reporting = {
        'integrity': 'recon PASS / coverage PASS / parity diffs = 0 (both sleeves)',
        'flow': 'NSE and US parent median/P90/Max',
        'costs': 'median bps vs model (per sleeve)',
        'risk': '20D/40D NW-Sharpe CI-lo, stress slice; capacity-shock results',
        'fx': 'hedge ratio and P&L attribution line',
        'actions': 'any knobs changed (who/when/why)',
        'hashes': 'commit, data, WORM object IDs'
    }
    
    print("Single Page Per Day:")
    print(f"  Integrity: {reporting['integrity']}")
    print(f"  Flow: {reporting['flow']}")
    print(f"  Costs: {reporting['costs']}")
    print(f"  Risk: {reporting['risk']}")
    print(f"  FX: {reporting['fx']}")
    print(f"  Actions: {reporting['actions']}")
    print(f"  Hashes: {reporting['hashes']}")
    
    return reporting

def create_deployment_summary():
    """Create deployment summary"""
    print("\nDeployment Summary")
    print("=" * 50)
    
    summary = {
        'nse_status': 'Production book - keep phased ramp (currently 5% canary)',
        'us_status': 'Canary sleeve 3-5% - same parity, guards, evidence pack',
        'track_b_status': 'Stays challenger until live data justifies it',
        'bottom_line': 'NSE stays the core; US Track A runs as tightly-guarded canary',
        'benefit': 'Diversification without sacrificing boringly safe launch profile'
    }
    
    print("NSE:")
    print(f"  Status: {summary['nse_status']}")
    print()
    print("US:")
    print(f"  Status: {summary['us_status']}")
    print(f"  Track B: {summary['track_b_status']}")
    print()
    print("Bottom Line:")
    print(f"  {summary['bottom_line']}")
    print(f"  Benefit: {summary['benefit']}")
    
    return summary

def main():
    """Main execution function"""
    print("Multi-Market Deployment Framework")
    print("=" * 70)
    print(f"Started at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print()
    
    # Create all components
    capital_options = create_capital_split_options()
    risk_budget = create_book_level_risk_budget()
    daily_guards = create_daily_guards()
    us_nudges = create_us_specific_nudges()
    promotion_logic = create_promotion_logic()
    reporting_template = create_daily_reporting_template()
    deployment_summary = create_deployment_summary()
    
    # Save configuration
    import json
    with open('multi_market_deployment_config.json', 'w') as f:
        json.dump({
            'capital_split_options': capital_options,
            'risk_budget': risk_budget,
            'daily_guards': daily_guards,
            'us_specific_nudges': us_nudges,
            'promotion_logic': promotion_logic,
            'reporting_template': reporting_template,
            'deployment_summary': deployment_summary
        }, f, indent=2)
    
    print(f"\nConfiguration saved to: multi_market_deployment_config.json")
    
    # Final summary
    print(f"\nFinal Summary:")
    print("=" * 30)
    print("NSE: Production book (phased ramp)")
    print("US: Canary sleeve 3-5% (Track A)")
    print("Track B: Parked as challenger")
    print("Status: LOCKED IN - Ready for execution")
    
    print(f"\nMulti-market deployment framework completed!")
    print(f"Finished at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")

if __name__ == "__main__":
    main()