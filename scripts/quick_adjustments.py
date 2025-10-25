#!/usr/bin/env python3
"""
Quick Adjustment Script for 20-Day Validation
============================================

Provides quick configuration adjustments based on validation metrics.
Implements the two main knobs: scale utilization and concentration control.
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


def adjust_scale_utilization(config: dict, realized_vol: float, scale_at_cap: bool) -> dict:
    """
    Adjust scale utilization based on realized volatility.
    
    Args:
        config: Configuration dictionary
        realized_vol: Current realized volatility
        scale_at_cap: Whether scale is hitting the cap
        
    Returns:
        Updated configuration
    """
    risk_params = config.get('risk_management', {})
    
    if realized_vol < 10 and not scale_at_cap:
        # Vol too low and scale not at cap - raise limits
        logger.info(f"Vol {realized_vol:.1f}% < 10% and scale not at cap - raising limits")
        
        # Option 1: Raise gross cap
        if risk_params.get('gross_cap', 0.5) < 0.65:
            risk_params['gross_cap'] = min(0.65, risk_params.get('gross_cap', 0.5) + 0.05)
            logger.info(f"Raised gross_cap to {risk_params['gross_cap']}")
        
        # Option 2: Allow more scaling
        if risk_params.get('max_scale_step', 0.25) > 0.15:
            risk_params['max_scale_step'] = max(0.15, risk_params.get('max_scale_step', 0.25) - 0.05)
            logger.info(f"Reduced max_scale_step to {risk_params['max_scale_step']} (allows more scaling)")
    
    elif realized_vol > 15:
        # Vol too high - reduce limits
        logger.info(f"Vol {realized_vol:.1f}% > 15% - reducing limits")
        
        # Reduce scaling
        if risk_params.get('max_scale_step', 0.25) < 0.20:
            risk_params['max_scale_step'] = min(0.20, risk_params.get('max_scale_step', 0.25) + 0.05)
            logger.info(f"Increased max_scale_step to {risk_params['max_scale_step']} (reduces scaling)")
        
        # Add damping
        if risk_params.get('vol_damping', 0.2) < 0.3:
            risk_params['vol_damping'] = min(0.3, risk_params.get('vol_damping', 0.2) + 0.05)
            logger.info(f"Increased vol_damping to {risk_params['vol_damping']}")
    
    config['risk_management'] = risk_params
    return config


def adjust_concentration_control(config: dict, sector_correlation: float, realized_vol: float) -> dict:
    """
    Adjust concentration control based on sector correlation and volatility.
    
    Args:
        config: Configuration dictionary
        sector_correlation: Current sector correlation
        realized_vol: Current realized volatility
        
    Returns:
        Updated configuration
    """
    risk_params = config.get('risk_management', {})
    
    # Check if we need to reduce sector concentration
    if sector_correlation > 0.7 and realized_vol > 12:
        logger.info(f"High sector correlation {sector_correlation:.2f} and vol {realized_vol:.1f}% - reducing sector cap")
        
        current_sector_cap = risk_params.get('sector_cap', 0.3)
        if current_sector_cap > 0.25:
            risk_params['sector_cap'] = max(0.25, current_sector_cap - 0.05)
            logger.info(f"Reduced sector_cap to {risk_params['sector_cap']}")
    
    config['risk_management'] = risk_params
    return config


def adjust_cost_control(config: dict, cost_deviation: float) -> dict:
    """
    Adjust cost control based on cost deviation from baseline.
    
    Args:
        config: Configuration dictionary
        cost_deviation: Cost deviation from baseline in bps
        
    Returns:
        Updated configuration
    """
    risk_params = config.get('risk_management', {})
    
    if cost_deviation > 25:
        logger.info(f"Cost deviation +{cost_deviation:.1f} bps - raising rebalance epsilon")
        
        current_epsilon = risk_params.get('rebalance_epsilon_bps', 50)
        if current_epsilon < 60:
            risk_params['rebalance_epsilon_bps'] = min(60, current_epsilon + 10)
            logger.info(f"Raised rebalance_epsilon_bps to {risk_params['rebalance_epsilon_bps']}")
    
    config['risk_management'] = risk_params
    return config


def adjust_flow_control(config: dict, avg_candidates: float) -> dict:
    """
    Adjust flow control based on candidate count.
    
    Args:
        config: Configuration dictionary
        avg_candidates: Average daily candidates
        
    Returns:
        Updated configuration
    """
    signal_params = config.get('signal_generation', {})
    
    if avg_candidates <= 2:
        logger.info(f"Low candidates {avg_candidates:.1f} - enabling adaptive volume gate")
        
        # Enable adaptive volume gate
        signal_params['adaptive_volume_enabled'] = True
        signal_params['vol_percentile'] = 60
        logger.info("Enabled adaptive volume gate at 60th percentile")
    
    config['signal_generation'] = signal_params
    return config


def run_quick_adjustments(config_path: str, realized_vol: float = None, 
                         scale_at_cap: bool = None, sector_correlation: float = None,
                         cost_deviation: float = None, avg_candidates: float = None,
                         dry_run: bool = False) -> dict:
    """
    Run quick adjustments based on validation metrics.
    
    Args:
        config_path: Path to configuration file
        realized_vol: Current realized volatility
        scale_at_cap: Whether scale is hitting the cap
        sector_correlation: Current sector correlation
        cost_deviation: Cost deviation from baseline
        avg_candidates: Average daily candidates
        dry_run: Whether to only show changes without applying
        
    Returns:
        Dictionary with adjustment results
    """
    logger.info("Running quick adjustments for validation period")
    
    # Load configuration
    config = load_config(config_path)
    original_config = config.copy()
    
    adjustments_made = []
    
    # Apply adjustments based on provided metrics
    if realized_vol is not None and scale_at_cap is not None:
        config = adjust_scale_utilization(config, realized_vol, scale_at_cap)
        adjustments_made.append("Scale utilization adjustment")
    
    if sector_correlation is not None and realized_vol is not None:
        config = adjust_concentration_control(config, sector_correlation, realized_vol)
        adjustments_made.append("Concentration control adjustment")
    
    if cost_deviation is not None:
        config = adjust_cost_control(config, cost_deviation)
        adjustments_made.append("Cost control adjustment")
    
    if avg_candidates is not None:
        config = adjust_flow_control(config, avg_candidates)
        adjustments_made.append("Flow control adjustment")
    
    # Check if any changes were made
    changes_made = config != original_config
    
    if changes_made and not dry_run:
        # Save adjusted configuration
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        adjusted_config_path = f"config/champion_v2_adjusted_{timestamp}.yaml"
        save_config(config, adjusted_config_path)
        logger.info(f"Adjusted configuration saved: {adjusted_config_path}")
    
    # Create adjustment summary
    summary = {
        'timestamp': datetime.now().isoformat(),
        'original_config': config_path,
        'adjustments_made': adjustments_made,
        'changes_made': changes_made,
        'dry_run': dry_run,
        'metrics_used': {
            'realized_vol': realized_vol,
            'scale_at_cap': scale_at_cap,
            'sector_correlation': sector_correlation,
            'cost_deviation': cost_deviation,
            'avg_candidates': avg_candidates
        }
    }
    
    if changes_made and not dry_run:
        summary['adjusted_config'] = f"config/champion_v2_adjusted_{timestamp}.yaml"
    
    # Print summary
    print("\n" + "="*80)
    print("QUICK ADJUSTMENTS FOR 20-DAY VALIDATION")
    print("="*80)
    print(f"Date: {datetime.now().strftime('%Y-%m-%d')}")
    print(f"Original Config: {config_path}")
    print(f"Dry Run: {dry_run}")
    print()
    
    print("METRICS USED:")
    for metric, value in summary['metrics_used'].items():
        if value is not None:
            print(f"  {metric}: {value}")
    print()
    
    print("ADJUSTMENTS MADE:")
    if adjustments_made:
        for i, adjustment in enumerate(adjustments_made, 1):
            print(f"  {i}. {adjustment}")
    else:
        print("  No adjustments needed")
    print()
    
    if changes_made:
        print("CHANGES APPLIED:")
        if not dry_run:
            print(f"  Adjusted config saved: {summary['adjusted_config']}")
            print("  Ready for validation backtest")
        else:
            print("  Changes would be applied (dry run mode)")
    else:
        print("NO CHANGES: Configuration already optimal")
    
    print("="*80)
    
    return summary


def main():
    """Main function for quick adjustments."""
    parser = argparse.ArgumentParser(description="Quick adjustments for 20-day validation")
    
    parser.add_argument("--config", required=True, help="Path to configuration file")
    parser.add_argument("--realized-vol", type=float, help="Current realized volatility")
    parser.add_argument("--scale-at-cap", action="store_true", help="Whether scale is hitting the cap")
    parser.add_argument("--sector-correlation", type=float, help="Current sector correlation")
    parser.add_argument("--cost-deviation", type=float, help="Cost deviation from baseline in bps")
    parser.add_argument("--avg-candidates", type=float, help="Average daily candidates")
    parser.add_argument("--dry-run", action="store_true", help="Show changes without applying")
    
    args = parser.parse_args()
    
    try:
        # Run quick adjustments
        result = run_quick_adjustments(
            config_path=args.config,
            realized_vol=args.realized_vol,
            scale_at_cap=args.scale_at_cap,
            sector_correlation=args.sector_correlation,
            cost_deviation=args.cost_deviation,
            avg_candidates=args.avg_candidates,
            dry_run=args.dry_run
        )
        
        if result['changes_made']:
            print(f"\nQuick adjustments completed!")
            print(f"Adjustments: {len(result['adjustments_made'])}")
            if not args.dry_run:
                print("Configuration updated and ready for validation")
        else:
            print(f"\nQuick adjustments completed!")
            print("No changes needed - configuration already optimal")
        
    except Exception as e:
        logger.error(f"Quick adjustments failed: {e}")
        print(f"\nQuick adjustments failed: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()


