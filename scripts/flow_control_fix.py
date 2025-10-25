#!/usr/bin/env python3
"""
Quick Flow Control Fix Script
=============================

Applies the safe flow control fixes identified by triage.
Implements adaptive volume gate, quantile trickle, and candidate rules.
"""

import argparse
import pandas as pd
import numpy as np
import logging
import sys
import json
import yaml
from pathlib import Path
from datetime import datetime

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def load_config(config_path: str) -> dict:
    """Load configuration from YAML file."""
    with open(config_path, 'r', encoding='utf-8') as f:
        return yaml.safe_load(f)


def save_config(config: dict, output_path: str) -> None:
    """Save configuration to YAML file."""
    with open(output_path, 'w', encoding='utf-8') as f:
        yaml.dump(config, f, default_flow_style=False, allow_unicode=True)


def apply_flow_control_fixes(config: dict) -> dict:
    """
    Apply flow control fixes to configuration.
    
    Args:
        config: Configuration dictionary
        
    Returns:
        Updated configuration with flow control fixes
    """
    logger.info("Applying flow control fixes")
    
    # 1. Enable adaptive volume gate and quantile trickle
    if 'flow_control' not in config:
        config['flow_control'] = {}
    
    config['flow_control'] = {
        'adaptive_volume_gate': {
            'enabled': True,
            'quantile': 0.60,  # per-symbol, last 60 sessions
            'hard_floor': 1.10  # won't drop below this
        },
        'quantile_trickle': 0.50,  # when zero-flow, allow top 50% by score to trickle
        'breadth_floor': 1  # never zero the book on sparse days
    }
    
    # 2. Add candidate rules (display-only, keeps portfolio rules intact)
    config['candidate_rules'] = {
        'strict_min': {
            'score': 0.40,
            'vol_mult': 1.20,
            'regime': 0.60
        },
        'fallback_min': {
            'score': 0.35,
            'vol_mult': 1.10,
            'regime': 0.55,
            'near_breakout_atr': 0.30
        },
        'max_watchlist': 12
    }
    
    # 3. Add scheduling sanity checks
    config['scheduling'] = {
        'run_after_feed_delay_minutes': 10,  # Start daily ops T+10 min after feed
        'preflight_checks': {
            'latest_date_today': True,
            'min_signals': 1,
            'required_tech_columns': 67,
            'abort_on_stale_data': True
        }
    }
    
    # 4. Update signal generation for adaptive volume
    if 'signal_generation' not in config:
        config['signal_generation'] = {}
    
    config['signal_generation'].update({
        'adaptive_volume_enabled': True,
        'vol_percentile': 60,
        'near_breakout_band_atr': 0.30
    })
    
    # 5. Add flow control metadata
    config['flow_control_metadata'] = {
        'timestamp': datetime.now().isoformat(),
        'triage_root_cause': 'DATA_TIMING',
        'fixes_applied': [
            'adaptive_volume_gate_enabled',
            'quantile_trickle_50_percent',
            'breadth_floor_set_to_1',
            'candidate_rules_fallback_added',
            'scheduling_sanity_checks'
        ],
        'expected_outcome': {
            'candidates_per_day': '5-9',
            'pass_rate': '5-15% (>=10% on trend days)',
            'scale_utilization': '0.90-1.15',
            'ir20d': '>= 0',
            'realized_vol': '10-15%'
        }
    }
    
    # 6. Update config hash
    if 'lock_artifacts' in config:
        config['lock_artifacts']['config_hash'] = f"CHAMPION_V2_FLOW_CONTROL_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
    
    return config


def run_flow_control_fix(config_path: str, output_path: str = None, dry_run: bool = False) -> dict:
    """
    Run flow control fix on configuration.
    
    Args:
        config_path: Path to input configuration file
        output_path: Path to output configuration file
        dry_run: Whether to only show changes without applying
        
    Returns:
        Dictionary with fix results
    """
    logger.info("Running flow control fix")
    
    # Load configuration
    config = load_config(config_path)
    original_config = config.copy()
    
    # Apply fixes
    config = apply_flow_control_fixes(config)
    
    # Check if changes were made
    changes_made = config != original_config
    
    if changes_made and not dry_run:
        # Save fixed configuration
        if output_path is None:
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            output_path = f"config/champion_v2_flow_fixed_{timestamp}.yaml"
        
        save_config(config, output_path)
        logger.info(f"Flow control fixed configuration saved: {output_path}")
    
    # Create fix summary
    summary = {
        'timestamp': datetime.now().isoformat(),
        'original_config': config_path,
        'output_config': output_path if not dry_run else None,
        'changes_made': changes_made,
        'dry_run': dry_run,
        'fixes_applied': [
            'Adaptive volume gate enabled (quantile=0.60, hard_floor=1.10)',
            'Quantile trickle enabled (50% by score)',
            'Breadth floor set to 1',
            'Candidate rules fallback added',
            'Scheduling sanity checks added'
        ]
    }
    
    # Print summary
    print("\n" + "="*80)
    print("QUICK FLOW CONTROL FIX")
    print("="*80)
    print(f"Date: {datetime.now().strftime('%Y-%m-%d')}")
    print(f"Original Config: {config_path}")
    print(f"Dry Run: {dry_run}")
    print()
    
    print("FIXES APPLIED:")
    for i, fix in enumerate(summary['fixes_applied'], 1):
        print(f"  {i}. {fix}")
    print()
    
    print("EXPECTED OUTCOME:")
    print("  Candidates: 5-9/day")
    print("  Pass-rate: 5-15% (>=10% on trend days)")
    print("  Scale utilization: 0.90-1.15")
    print("  IR20D: >= 0")
    print("  Realized vol: 10-15%")
    print()
    
    if changes_made:
        print("CHANGES APPLIED:")
        if not dry_run:
            print(f"  Fixed config saved: {output_path}")
            print("  Ready for validation backtest")
        else:
            print("  Changes would be applied (dry run mode)")
    else:
        print("NO CHANGES: Configuration already has flow control fixes")
    
    print("="*80)
    
    return summary


def main():
    """Main function for flow control fix."""
    parser = argparse.ArgumentParser(description="Quick flow control fix for candidate flow issues")
    
    parser.add_argument("--config", required=True, help="Path to configuration file")
    parser.add_argument("--output", help="Path to output configuration file")
    parser.add_argument("--dry-run", action="store_true", help="Show changes without applying")
    
    args = parser.parse_args()
    
    try:
        # Run flow control fix
        result = run_flow_control_fix(
            config_path=args.config,
            output_path=args.output,
            dry_run=args.dry_run
        )
        
        if result['changes_made']:
            print(f"\nFlow control fix completed!")
            print(f"Fixes applied: {len(result['fixes_applied'])}")
            if not args.dry_run:
                print("Configuration updated and ready for validation")
        else:
            print(f"\nFlow control fix completed!")
            print("No changes needed - configuration already has flow control fixes")
        
    except Exception as e:
        logger.error(f"Flow control fix failed: {e}")
        print(f"\nFlow control fix failed: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()


