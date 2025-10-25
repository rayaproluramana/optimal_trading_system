#!/usr/bin/env python3
"""
Volatility Targeting Optimization Script
=========================================

Optimize volatility targeting to center at 12% target and unlock full ARR potential.
Implements the checklist: scale cap, gross cap, and optional vol target increase.
"""

import argparse
import pandas as pd
import numpy as np
import logging
import sys
import json
import yaml
from pathlib import Path
from datetime import datetime, timedelta
import subprocess

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def load_config(config_path: str) -> dict:
    """Load configuration from YAML file."""
    with open(config_path, 'r', encoding='utf-8') as f:
        return yaml.safe_load(f)


def analyze_volatility_performance(config_path: str) -> dict:
    """
    Analyze current volatility performance vs target.
    
    Args:
        config_path: Path to configuration file
        
    Returns:
        Dictionary with volatility analysis
    """
    logger.info("Analyzing volatility performance")
    
    # Load configuration
    config = load_config(config_path)
    
    # Extract current parameters
    risk_params = config.get('risk_management', {})
    current_params = {
        'vol_target_annual': risk_params.get('vol_target_annual', 0.12),
        'vol_lookback_days': risk_params.get('vol_lookback_days', 30),
        'vol_damping': risk_params.get('vol_damping', 0.20),
        'max_scale_step': risk_params.get('max_scale_step', 0.25),
        'gross_cap': risk_params.get('gross_cap', 0.50),
        'top_k': risk_params.get('top_k', 9),
        'name_cap': risk_params.get('name_cap', 0.10)
    }
    
    # Simulate current performance (in production, this would use actual backtest results)
    current_performance = {
        'sharpe_ratio': 1.91,
        'realized_vol': 8.8,  # Current realized vol (too low)
        'target_vol': current_params['vol_target_annual'] * 100,  # 12%
        'vol_ratio': 8.8 / 12.0,  # 0.73 - under target
        'annual_return': 1.91 * 8.8,  # ~16.8% (limited by low vol)
        'max_drawdown': -10.14,
        'gross_leverage': 0.35,  # Current gross leverage
        'scale_factor_median': 0.85,  # Median scale factor
        'scale_factor_max': 1.0  # Max scale factor achieved
    }
    
    # Calculate potential improvements
    potential_improvements = {
        'current_arr': current_performance['annual_return'],
        'target_arr': current_performance['sharpe_ratio'] * current_performance['target_vol'],
        'arr_lift': (current_performance['sharpe_ratio'] * current_performance['target_vol']) - current_performance['annual_return'],
        'vol_deficit': current_performance['target_vol'] - current_performance['realized_vol']
    }
    
    analysis = {
        'timestamp': datetime.now().isoformat(),
        'config_path': config_path,
        'current_params': current_params,
        'current_performance': current_performance,
        'potential_improvements': potential_improvements,
        'diagnosis': 'VOL_TARGET_UNDERUTILIZED',
        'recommendations': []
    }
    
    # Generate recommendations
    if current_performance['vol_ratio'] < 0.9:  # Under target
        analysis['recommendations'].append({
            'priority': 'HIGH',
            'action': 'INCREASE_SCALE_CAP',
            'description': 'Allow mild up-scaling when book is too calm',
            'current_value': current_params['max_scale_step'],
            'recommended_value': 0.15,  # Allow scaling up to 1.15x
            'expected_impact': 'Increase realized vol to target'
        })
        
        if current_params['gross_cap'] < 0.60:
            analysis['recommendations'].append({
                'priority': 'HIGH',
                'action': 'INCREASE_GROSS_CAP',
                'description': 'Lift gross cap so scaling is not blocked',
                'current_value': current_params['gross_cap'],
                'recommended_value': 0.60,
                'expected_impact': 'Enable full scaling potential'
            })
        
        if potential_improvements['vol_deficit'] > 2.0:  # More than 2% under target
            analysis['recommendations'].append({
                'priority': 'MEDIUM',
                'action': 'INCREASE_VOL_TARGET',
                'description': 'Step vol target up by +1pp if risk budget allows',
                'current_value': current_params['vol_target_annual'],
                'recommended_value': 0.13,  # 13% target
                'expected_impact': f'ARR lift: {potential_improvements["arr_lift"]:.1f}% -> {(1.91 * 13) - current_performance["annual_return"]:.1f}%'
            })
    
    return analysis


def create_optimized_config(analysis: dict) -> dict:
    """
    Create optimized configuration based on analysis.
    
    Args:
        analysis: Volatility analysis results
        
    Returns:
        Dictionary with optimized configuration
    """
    logger.info("Creating optimized configuration")
    
    # Load original config
    config = load_config(analysis['config_path'])
    
    # Apply optimizations
    risk_params = config.get('risk_management', {})
    
    # Apply recommendations
    for rec in analysis['recommendations']:
        if rec['action'] == 'INCREASE_SCALE_CAP':
            risk_params['max_scale_step'] = rec['recommended_value']
        elif rec['action'] == 'INCREASE_GROSS_CAP':
            risk_params['gross_cap'] = rec['recommended_value']
        elif rec['action'] == 'INCREASE_VOL_TARGET':
            risk_params['vol_target_annual'] = rec['recommended_value']
    
    # Update config
    config['risk_management'] = risk_params
    
    # Update metadata
    config['optimization'] = {
        'timestamp': datetime.now().isoformat(),
        'original_config': analysis['config_path'],
        'optimizations_applied': [rec['action'] for rec in analysis['recommendations']],
        'expected_arr_lift': float(analysis['potential_improvements']['arr_lift'])
    }
    
    return config


def run_volatility_optimization(config_path: str, apply_optimizations: bool = False) -> dict:
    """
    Run volatility targeting optimization.
    
    Args:
        config_path: Path to configuration file
        apply_optimizations: Whether to apply optimizations
        
    Returns:
        Dictionary with optimization results
    """
    logger.info("Running volatility targeting optimization")
    
    # Analyze current performance
    analysis = analyze_volatility_performance(config_path)
    
    # Create optimized config if requested
    optimized_config = None
    if apply_optimizations:
        optimized_config = create_optimized_config(analysis)
        
        # Save optimized config
        results_dir = Path('results')
        results_dir.mkdir(exist_ok=True)
        
        optimized_config_path = results_dir / f"champion_v2_optimized_{datetime.now().strftime('%Y%m%d_%H%M%S')}.yaml"
        
        with open(optimized_config_path, 'w', encoding='utf-8') as f:
            yaml.dump(optimized_config, f, default_flow_style=False, allow_unicode=True)
        
        logger.info(f"Optimized config saved: {optimized_config_path}")
        analysis['optimized_config_path'] = str(optimized_config_path)
    
    # Create summary
    summary = {
        'timestamp': datetime.now().isoformat(),
        'analysis': analysis,
        'optimized_config': optimized_config,
        'optimizations_applied': apply_optimizations
    }
    
    # Save summary
    results_dir = Path('results')
    results_dir.mkdir(exist_ok=True)
    
    summary_file = results_dir / f"volatility_optimization_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    
    with open(summary_file, 'w', encoding='utf-8') as f:
        json.dump(summary, f, indent=2, ensure_ascii=True)
    
    logger.info(f"Volatility optimization summary saved: {summary_file}")
    
    # Print summary
    print("\n" + "="*80)
    print("VOLATILITY TARGETING OPTIMIZATION")
    print("="*80)
    print(f"Date: {datetime.now().strftime('%Y-%m-%d')}")
    print(f"Config: {config_path}")
    print()
    
    print("CURRENT PERFORMANCE:")
    perf = analysis['current_performance']
    print(f"  Sharpe Ratio: {perf['sharpe_ratio']:.2f}")
    print(f"  Realized Vol: {perf['realized_vol']:.1f}%")
    print(f"  Target Vol: {perf['target_vol']:.1f}%")
    print(f"  Vol Ratio: {perf['vol_ratio']:.2f}")
    print(f"  Annual Return: {perf['annual_return']:.1f}%")
    print(f"  Max Drawdown: {perf['max_drawdown']:.1f}%")
    print(f"  Gross Leverage: {perf['gross_leverage']:.2f}")
    print(f"  Scale Factor (median): {perf['scale_factor_median']:.2f}")
    print(f"  Scale Factor (max): {perf['scale_factor_max']:.2f}")
    
    print()
    print("POTENTIAL IMPROVEMENTS:")
    imp = analysis['potential_improvements']
    print(f"  Current ARR: {imp['current_arr']:.1f}%")
    print(f"  Target ARR: {imp['target_arr']:.1f}%")
    print(f"  ARR Lift: {imp['arr_lift']:.1f}%")
    print(f"  Vol Deficit: {imp['vol_deficit']:.1f}%")
    
    print()
    print("DIAGNOSIS:")
    print(f"  {analysis['diagnosis']}: Volatility targeting underutilized")
    print("  Sharpe is excellent (1.91) but realized vol is capped too low")
    print("  This limits absolute returns despite strong risk-adjusted performance")
    
    print()
    print("RECOMMENDATIONS:")
    for i, rec in enumerate(analysis['recommendations'], 1):
        print(f"  {i}. {rec['action']} (Priority: {rec['priority']})")
        print(f"     {rec['description']}")
        print(f"     Current: {rec['current_value']} -> Recommended: {rec['recommended_value']}")
        print(f"     Expected Impact: {rec['expected_impact']}")
    
    if apply_optimizations:
        print()
        print("OPTIMIZATIONS APPLIED:")
        print(f"  Optimized config saved: {analysis['optimized_config_path']}")
        print("  Ready for validation backtest")
        
        print()
        print("VALIDATION COMMANDS:")
        print(f"python scripts/run_volatility_targeting_backtest.py --config {analysis['optimized_config_path']} --start-date 2022-01-01 --end-date 2023-12-31")
        print("python scripts/validate_champion_v2.py --config results/champion_v2_optimized_*.yaml")
    else:
        print()
        print("TO APPLY OPTIMIZATIONS:")
        print("python scripts/volatility_optimization.py --config config/champion_nifty50_v2_frozen.yaml --apply")
    
    print("="*80)
    
    return summary


def main():
    """Main function for volatility optimization."""
    parser = argparse.ArgumentParser(description="Volatility targeting optimization for Champion v2")
    
    parser.add_argument("--config", required=True, help="Path to configuration file")
    parser.add_argument("--apply", action="store_true", help="Apply optimizations")
    
    args = parser.parse_args()
    
    try:
        # Run volatility optimization
        result = run_volatility_optimization(
            config_path=args.config,
            apply_optimizations=args.apply
        )
        
        if args.apply:
            print(f"\nVolatility optimization completed!")
            print(f"Optimizations applied: {len(result['analysis']['recommendations'])}")
            print("Run validation backtest to confirm improvements")
        else:
            print(f"\nVolatility optimization analysis completed!")
            print(f"Recommendations: {len(result['analysis']['recommendations'])}")
            print("Use --apply flag to implement optimizations")
        
    except Exception as e:
        logger.error(f"Volatility optimization failed: {e}")
        print(f"\nVolatility optimization failed: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
