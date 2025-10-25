#!/usr/bin/env python3
"""
Safe Dial Ranges and Guardrails for Strategic Filters
====================================================

Safe parameter ranges and guardrails for fine-tuning strategic filters.
Prevents over-filtering while maintaining edge.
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

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def get_safe_dial_ranges() -> dict:
    """
    Get safe dial ranges for strategic filters.
    
    Returns:
        Dictionary with safe parameter ranges
    """
    return {
        'breadth_master_switch': {
            'risk_on_threshold': {
                'default': 0.55,
                'min': 0.50,
                'max': 0.65,
                'description': 'Risk-on threshold (% universe above MA50)',
                'adjustment': 'Lower for more risk-on days, higher for stricter risk-on'
            },
            'risk_off_threshold': {
                'default': 0.35,
                'min': 0.25,
                'max': 0.40,
                'description': 'Risk-off threshold (% universe above MA50)',
                'adjustment': 'Lower for fewer risk-off days, higher for more risk-off'
            },
            'gross_scale_in_chop': {
                'default': 0.50,
                'min': 0.40,
                'max': 0.70,
                'description': 'Gross scaling in chop periods',
                'adjustment': 'Higher for more exposure in chop, lower for less exposure'
            },
            'gross_floor_in_risk_off': {
                'default': 0.30,
                'min': 0.20,
                'max': 0.40,
                'description': 'Minimum gross in risk-off periods',
                'adjustment': 'Higher for more exposure in risk-off, lower for less exposure'
            }
        },
        'rs_prefilter': {
            'top_pct': {
                'default': 0.20,
                'min': 0.15,
                'max': 0.35,
                'description': 'Top percentage for RS cohort',
                'adjustment': 'Lower for higher quality, higher for more flow'
            },
            'lookback_days': {
                'default': 126,
                'min': 90,
                'max': 180,
                'description': 'Lookback period for RS calculation',
                'adjustment': 'Shorter for more responsive, longer for more stable'
            }
        },
        'mtf_confirmation': {
            'scale_when_below': {
                'default': 0.60,
                'min': 0.50,
                'max': 0.80,
                'description': 'Scaling factor when below weekly trend',
                'adjustment': 'Higher for more exposure, lower for less exposure'
            },
            'tolerance_atr': {
                'default': 0.20,
                'min': 0.10,
                'max': 0.40,
                'description': 'ATR tolerance for weekly trend',
                'adjustment': 'Higher for more tolerance, lower for stricter trend'
            },
            'weekly_ema_weeks': {
                'default': 20,
                'min': 15,
                'max': 30,
                'description': 'Weekly EMA period',
                'adjustment': 'Shorter for more responsive, longer for more stable'
            }
        }
    }


def get_guardrails() -> dict:
    """
    Get guardrails for strategic filters.
    
    Returns:
        Dictionary with guardrail configurations
    """
    return {
        'hysteresis': {
            'enabled': True,
            'description': 'Prevent flip-flops in breadth state transitions',
            'rule': 'Require 2-of-3 days before flipping state',
            'implementation': 'Track state history and require confirmation'
        },
        'rs_decay_cap': {
            'enabled': True,
            'description': 'Prevent rapid RS cohort changes',
            'rule': "Don't drop a name from RS cohort until it's outside top 35% for N=3 days",
            'implementation': 'Track RS rank history and apply stability filter'
        },
        'weekly_slope_check': {
            'enabled': False,
            'description': 'Optional: require 20W EMA slope >= 0 when weekly_ok is true',
            'rule': 'Cuts counter-trend bounces',
            'implementation': 'Calculate EMA slope and apply additional filter'
        },
        'flow_starvation_protection': {
            'enabled': True,
            'description': 'Prevent flow starvation',
            'rule': 'If candidates < 4 for 2+ days, temporarily loosen filters',
            'implementation': 'Monitor candidate count and auto-adjust parameters'
        },
        'volatility_protection': {
            'enabled': True,
            'description': 'Prevent excessive volatility',
            'rule': 'If realized vol > 15% for 3+ days, tighten filters',
            'implementation': 'Monitor realized volatility and auto-adjust parameters'
        }
    }


def suggest_adjustments(validation_results: dict, ab_results: dict) -> dict:
    """
    Suggest parameter adjustments based on validation and A/B test results.
    
    Args:
        validation_results: Results from validation checks
        ab_results: Results from A/B tests
        
    Returns:
        Dictionary with suggested adjustments
    """
    suggestions = {
        'timestamp': datetime.now().isoformat(),
        'adjustments': [],
        'reasoning': []
    }
    
    # Analyze validation results
    if 'checks' in validation_results:
        for check_name, check_result in validation_results['checks'].items():
            if check_result['status'] == 'WARNING':
                if check_name == 'flow_sanity':
                    if check_result.get('rs_cohort_size', 0) < 0.15:
                        suggestions['adjustments'].append({
                            'parameter': 'rs_prefilter.top_pct',
                            'current_value': 0.20,
                            'suggested_value': 0.30,
                            'reason': 'RS cohort too small, widen to increase flow'
                        })
                        suggestions['reasoning'].append('RS cohort < 15% for 2+ days')
                
                elif check_name == 'state_sanity':
                    if 'High risk-off percentage' in check_result.get('message', ''):
                        suggestions['adjustments'].append({
                            'parameter': 'breadth_master_switch.risk_off_threshold',
                            'current_value': 0.35,
                            'suggested_value': 0.30,
                            'reason': 'Too many risk-off days, lower threshold'
                        })
                        suggestions['reasoning'].append('Risk-off percentage > 10%')
                
                elif check_name == 'risk_behavior':
                    if 'Gross scaling off target' in check_result.get('message', ''):
                        suggestions['adjustments'].append({
                            'parameter': 'breadth_master_switch.gross_floor_in_risk_off',
                            'current_value': 0.30,
                            'suggested_value': 0.25,
                            'reason': 'Gross scaling too high in risk-off'
                        })
                        suggestions['reasoning'].append('Gross scaling off target')
    
    # Analyze A/B test results
    if 'tests' in ab_results:
        for test_name, test_result in ab_results['tests'].items():
            if test_name == 'breadth_master_switch':
                if test_result['winner'] == 'OFF':
                    suggestions['adjustments'].append({
                        'parameter': 'breadth_master_switch.enabled',
                        'current_value': True,
                        'suggested_value': False,
                        'reason': 'A/B test shows breadth master switch may be over-filtering'
                    })
                    suggestions['reasoning'].append('Breadth master switch A/B test: OFF wins')
            
            elif test_name == 'rs_prefilter':
                if test_result['winner'] == 'TIGHT':
                    suggestions['adjustments'].append({
                        'parameter': 'rs_prefilter.top_pct',
                        'current_value': 0.30,
                        'suggested_value': 0.20,
                        'reason': 'A/B test shows tight RS prefilter provides higher Sharpe'
                    })
                    suggestions['reasoning'].append('RS prefilter A/B test: TIGHT wins')
            
            elif test_name == 'mtf_confirmation':
                if test_result['winner'] == 'SCALE':
                    suggestions['adjustments'].append({
                        'parameter': 'mtf_confirmation.action',
                        'current_value': 'block',
                        'suggested_value': 'scale',
                        'reason': 'A/B test shows scale keeps flow better than block'
                    })
                    suggestions['reasoning'].append('MTF confirmation A/B test: SCALE wins')
    
    return suggestions


def apply_safe_adjustments(config_path: str, adjustments: list) -> dict:
    """
    Apply safe adjustments to configuration.
    
    Args:
        config_path: Path to configuration file
        adjustments: List of adjustments to apply
        
    Returns:
        Dictionary with adjustment results
    """
    logger.info("Applying safe adjustments to configuration")
    
    # Load configuration
    with open(config_path, 'r', encoding='utf-8') as f:
        config = yaml.safe_load(f)
    
    # Apply adjustments
    applied_adjustments = []
    
    for adjustment in adjustments:
        parameter = adjustment['parameter']
        suggested_value = adjustment['suggested_value']
        
        # Parse parameter path (e.g., 'rs_prefilter.top_pct')
        parts = parameter.split('.')
        
        if len(parts) == 2:
            section, param = parts
            
            if section in config.get('strategic_filters', {}):
                current_value = config['strategic_filters'][section].get(param)
                config['strategic_filters'][section][param] = suggested_value
                
                applied_adjustments.append({
                    'parameter': parameter,
                    'old_value': current_value,
                    'new_value': suggested_value,
                    'reason': adjustment['reason']
                })
    
    # Save adjusted configuration
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    adjusted_config_path = f"config/champion_v2_adjusted_{timestamp}.yaml"
    
    with open(adjusted_config_path, 'w', encoding='utf-8') as f:
        yaml.dump(config, f, default_flow_style=False, allow_unicode=True)
    
    logger.info(f"Adjusted configuration saved: {adjusted_config_path}")
    
    return {
        'timestamp': datetime.now().isoformat(),
        'original_config': config_path,
        'adjusted_config': adjusted_config_path,
        'applied_adjustments': applied_adjustments
    }


def run_safe_dial_analysis(config_path: str) -> dict:
    """
    Run safe dial analysis and provide recommendations.
    
    Args:
        config_path: Path to configuration file
        
    Returns:
        Dictionary with analysis results
    """
    logger.info("Running safe dial analysis")
    
    # Load configuration
    with open(config_path, 'r', encoding='utf-8') as f:
        config = yaml.safe_load(f)
    
    # Get safe dial ranges
    safe_ranges = get_safe_dial_ranges()
    
    # Get guardrails
    guardrails = get_guardrails()
    
    # Analyze current configuration
    analysis = {
        'timestamp': datetime.now().isoformat(),
        'config_path': config_path,
        'safe_ranges': safe_ranges,
        'guardrails': guardrails,
        'current_settings': {},
        'recommendations': []
    }
    
    # Check current settings against safe ranges
    if 'strategic_filters' in config:
        for filter_name, filter_config in config['strategic_filters'].items():
            if filter_name in safe_ranges:
                analysis['current_settings'][filter_name] = {}
                
                for param_name, param_value in filter_config.items():
                    if param_name in safe_ranges[filter_name]:
                        safe_range = safe_ranges[filter_name][param_name]
                        
                        analysis['current_settings'][filter_name][param_name] = {
                            'current_value': param_value,
                            'safe_range': safe_range,
                            'within_range': safe_range['min'] <= param_value <= safe_range['max']
                        }
                        
                        if not (safe_range['min'] <= param_value <= safe_range['max']):
                            analysis['recommendations'].append({
                                'parameter': f"{filter_name}.{param_name}",
                                'current_value': param_value,
                                'safe_range': f"{safe_range['min']}-{safe_range['max']}",
                                'recommendation': f"Adjust {param_name} to within safe range"
                            })
    
    # Print analysis
    print("\n" + "="*80)
    print("SAFE DIAL RANGES AND GUARDRAILS ANALYSIS")
    print("="*80)
    print(f"Date: {datetime.now().strftime('%Y-%m-%d')}")
    print(f"Config: {config_path}")
    print()
    
    print("SAFE DIAL RANGES:")
    for filter_name, filter_ranges in safe_ranges.items():
        print(f"  {filter_name.upper()}:")
        for param_name, param_range in filter_ranges.items():
            print(f"    {param_name}: {param_range['default']} (range: {param_range['min']}-{param_range['max']})")
            print(f"      {param_range['description']}")
        print()
    
    print("GUARDRAILS:")
    for guardrail_name, guardrail_config in guardrails.items():
        status = "ENABLED" if guardrail_config['enabled'] else "DISABLED"
        print(f"  {guardrail_name}: {status}")
        print(f"    {guardrail_config['description']}")
        print(f"    Rule: {guardrail_config['rule']}")
        print()
    
    print("CURRENT SETTINGS ANALYSIS:")
    for filter_name, filter_settings in analysis['current_settings'].items():
        print(f"  {filter_name.upper()}:")
        for param_name, param_info in filter_settings.items():
            status = "SAFE" if param_info['within_range'] else "OUTSIDE RANGE"
            print(f"    {param_name}: {param_info['current_value']} ({status})")
        print()
    
    if analysis['recommendations']:
        print("RECOMMENDATIONS:")
        for rec in analysis['recommendations']:
            print(f"  - {rec['parameter']}: {rec['current_value']} -> {rec['safe_range']}")
            print(f"    {rec['recommendation']}")
        print()
    
    print("QUICK ADJUSTMENT COMMANDS:")
    print("  # Thin flow in chop? widen breadth thresholds")
    print("  python scripts/quick_adjustments.py --config {config_path} --breadth-thresholds 0.50 0.30")
    print()
    print("  # RS cohort too small? widen to 0.30")
    print("  python scripts/quick_adjustments.py --config {config_path} --rs-cohort 0.30")
    print()
    print("  # MTF over-filtering? increase tolerance")
    print("  python scripts/quick_adjustments.py --config {config_path} --mtf-tolerance 0.30")
    print("="*80)
    
    return analysis


def main():
    """Main function for safe dial analysis."""
    parser = argparse.ArgumentParser(description="Safe dial ranges and guardrails for strategic filters")
    
    parser.add_argument("--config", required=True, help="Path to configuration file")
    parser.add_argument("--action", choices=['analyze', 'adjust'], default='analyze',
                       help="Action to perform")
    
    args = parser.parse_args()
    
    try:
        if args.action == 'analyze':
            result = run_safe_dial_analysis(args.config)
            print(f"\nSafe dial analysis completed!")
            print("Review recommendations and adjust parameters as needed")
        else:
            print("Adjustment functionality not implemented yet")
            print("Use --action analyze to see current recommendations")
        
    except Exception as e:
        logger.error(f"Safe dial analysis failed: {e}")
        print(f"\nSafe dial analysis failed: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()


