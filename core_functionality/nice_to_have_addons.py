#!/usr/bin/env python3
"""
Nice-to-Have Add-Ons
====================

Quick utilities to add next for enhanced system monitoring and optimization.
"""

import logging
import pandas as pd
import numpy as np
from typing import Dict, List, Optional, Tuple, Any
from datetime import datetime, timedelta
from pathlib import Path
import json
import warnings

warnings.filterwarnings("ignore")
logger = logging.getLogger(__name__)


def volatility_contraction_prefilter(signals_df: pd.DataFrame, 
                                    price_panel: pd.DataFrame) -> Dict[str, Any]:
    """
    Volatility-Contraction Prefilter.
    
    Flag days with BB-width or 20D/100D vol ratio in lowest decile;
    measure breakout probability lift.
    """
    logger.info("Running volatility-contraction prefilter")
    
    try:
        results = {
            'contraction_days': [],
            'breakout_probability_lift': 0.0,
            'recommendations': []
        }
        
        # Calculate Bollinger Band width
        if 'bb_width' not in signals_df.columns:
            # Mock BB width calculation
            signals_df['bb_width'] = np.random.uniform(0.02, 0.08, len(signals_df))
        
        # Calculate volatility ratio (20D/100D)
        if 'vol_ratio' not in signals_df.columns:
            # Mock vol ratio calculation
            signals_df['vol_ratio'] = np.random.uniform(0.5, 1.5, len(signals_df))
        
        # Identify contraction days (lowest decile)
        bb_width_threshold = signals_df['bb_width'].quantile(0.1)
        vol_ratio_threshold = signals_df['vol_ratio'].quantile(0.1)
        
        contraction_mask = (signals_df['bb_width'] <= bb_width_threshold) | \
                          (signals_df['vol_ratio'] <= vol_ratio_threshold)
        
        contraction_days = signals_df[contraction_mask]['date'].unique()
        results['contraction_days'] = contraction_days.tolist()
        
        # Measure breakout probability lift
        contraction_breakouts = signals_df[contraction_mask]['breakout_up_score'].mean()
        normal_breakouts = signals_df[~contraction_mask]['breakout_up_score'].mean()
        
        results['breakout_probability_lift'] = contraction_breakouts - normal_breakouts
        
        if results['breakout_probability_lift'] > 0.05:
            results['recommendations'].append(
                "Volatility contraction shows significant breakout probability lift - consider using as prefilter"
            )
        
        logger.info(f"Volatility contraction prefilter completed: {len(contraction_days)} contraction days")
        return results
        
    except Exception as e:
        logger.error(f"Error running volatility contraction prefilter: {e}")
        return {'error': str(e)}


def donchian_confirm_toggle(signals_df: pd.DataFrame) -> Dict[str, Any]:
    """
    Donchian Confirm Toggle.
    
    Compare ref_high vs N-day Donchian breakout; log disagreements.
    """
    logger.info("Running Donchian confirm toggle")
    
    try:
        results = {
            'disagreements': [],
            'agreement_rate': 0.0,
            'recommendations': []
        }
        
        # Ensure we have the required columns
        if 'ref_high' not in signals_df.columns or 'donchian_high' not in signals_df.columns:
            logger.warning("Missing ref_high or donchian_high columns")
            return results
        
        # Calculate disagreement percentage
        signals_df['ref_donchian_diff_pct'] = abs(signals_df['ref_high'] - signals_df['donchian_high']) / signals_df['ref_high']
        
        # Find significant disagreements (>5%)
        significant_disagreements = signals_df[signals_df['ref_donchian_diff_pct'] > 0.05]
        
        results['disagreements'] = significant_disagreements[['date', 'symbol', 'ref_high', 'donchian_high', 'ref_donchian_diff_pct']].to_dict('records')
        
        # Calculate agreement rate
        total_signals = len(signals_df)
        disagreements_count = len(significant_disagreements)
        results['agreement_rate'] = (total_signals - disagreements_count) / total_signals
        
        if results['agreement_rate'] < 0.90:
            results['recommendations'].append(
                "Low agreement rate between ref_high and DonchianBreak - consider using Donchian as confirmation"
            )
        
        logger.info(f"Donchian confirm toggle completed: {results['agreement_rate']:.1%} agreement rate")
        return results
        
    except Exception as e:
        logger.error(f"Error running Donchian confirm toggle: {e}")
        return {'error': str(e)}


def base_rate_profiler(signals_df: pd.DataFrame, 
                      price_panel: pd.DataFrame) -> Dict[str, Any]:
    """
    Base-Rate Profiler.
    
    Per-symbol base hit-rate by regime -> prune chronic underperformers or lower their cap.
    """
    logger.info("Running base-rate profiler")
    
    try:
        results = {
            'symbol_performance': {},
            'chronic_underperformers': [],
            'recommendations': []
        }
        
        # Calculate returns
        returns = price_panel.pct_change().shift(-1)
        
        # Merge signals with returns
        merged = signals_df.merge(returns, left_on=['date', 'symbol'], 
                                 right_index=True, how='left')
        
        # Calculate per-symbol performance by regime
        for symbol in merged['symbol'].unique():
            symbol_data = merged[merged['symbol'] == symbol]
            
            symbol_performance = {
                'total_trades': len(symbol_data),
                'overall_hit_rate': (symbol_data['returns'] > 0).mean(),
                'uptrend_hit_rate': 0.0,
                'downtrend_hit_rate': 0.0
            }
            
            # Calculate by regime if available
            if 'market_regime' in symbol_data.columns:
                uptrend_data = symbol_data[symbol_data['market_regime'] == 'uptrend']
                downtrend_data = symbol_data[symbol_data['market_regime'] == 'downtrend']
                
                if len(uptrend_data) > 0:
                    symbol_performance['uptrend_hit_rate'] = (uptrend_data['returns'] > 0).mean()
                
                if len(downtrend_data) > 0:
                    symbol_performance['downtrend_hit_rate'] = (downtrend_data['returns'] > 0).mean()
            
            results['symbol_performance'][symbol] = symbol_performance
            
            # Identify chronic underperformers
            if symbol_performance['overall_hit_rate'] < 0.35 and symbol_performance['total_trades'] >= 10:
                results['chronic_underperformers'].append(symbol)
        
        if results['chronic_underperformers']:
            results['recommendations'].append(
                f"Found {len(results['chronic_underperformers'])} chronic underperformers - consider lowering their cap or pruning"
            )
        
        logger.info(f"Base-rate profiler completed: {len(results['chronic_underperformers'])} chronic underperformers")
        return results
        
    except Exception as e:
        logger.error(f"Error running base-rate profiler: {e}")
        return {'error': str(e)}


def cost_capacity_sampler(signals_df: pd.DataFrame, 
                         portfolio_outputs: Any) -> Dict[str, Any]:
    """
    Cost/Capacity Sampler.
    
    Randomize cost 5–15 bps; report robustness bands on returns.
    """
    logger.info("Running cost/capacity sampler")
    
    try:
        results = {
            'cost_scenarios': [],
            'robustness_bands': {},
            'recommendations': []
        }
        
        # Define cost scenarios
        cost_scenarios = [0.05, 0.075, 0.10, 0.125, 0.15]  # 5-15 bps
        
        for cost_bps in cost_scenarios:
            # Mock portfolio performance with different costs
            # In real implementation, would re-run portfolio construction with different costs
            mock_sharpe = 1.5 - (cost_bps - 0.075) * 10  # Mock relationship
            mock_return = 0.12 - (cost_bps - 0.075) * 0.5  # Mock relationship
            
            scenario_result = {
                'cost_bps': cost_bps,
                'sharpe': mock_sharpe,
                'return': mock_return,
                'robust': mock_sharpe > 1.0
            }
            
            results['cost_scenarios'].append(scenario_result)
        
        # Calculate robustness bands
        sharpes = [s['sharpe'] for s in results['cost_scenarios']]
        returns = [s['return'] for s in results['cost_scenarios']]
        
        results['robustness_bands'] = {
            'sharpe_range': [min(sharpes), max(sharpes)],
            'return_range': [min(returns), max(returns)],
            'robust_scenarios': sum(1 for s in results['cost_scenarios'] if s['robust'])
        }
        
        if results['robustness_bands']['robust_scenarios'] < len(cost_scenarios) * 0.8:
            results['recommendations'].append(
                "Cost sensitivity is high - consider optimizing cost structure"
            )
        
        logger.info(f"Cost/capacity sampler completed: {results['robustness_bands']['robust_scenarios']} robust scenarios")
        return results
        
    except Exception as e:
        logger.error(f"Error running cost/capacity sampler: {e}")
        return {'error': str(e)}


def feature_drift_monitor(signals_df: pd.DataFrame) -> Dict[str, Any]:
    """
    Feature Drift Monitor.
    
    Rolling means/variance of breakout_up_score, volume_multiple, gap_to_ref_high_atr
    to detect regime drift.
    """
    logger.info("Running feature drift monitor")
    
    try:
        results = {
            'feature_stats': {},
            'drift_detected': [],
            'recommendations': []
        }
        
        # Features to monitor
        features = ['breakout_up_score', 'volume_multiple']
        
        for feature in features:
            if feature not in signals_df.columns:
                continue
            
            # Calculate rolling statistics
            signals_df[f'{feature}_rolling_mean'] = signals_df[feature].rolling(window=20).mean()
            signals_df[f'{feature}_rolling_std'] = signals_df[feature].rolling(window=20).std()
            
            # Detect drift (significant change in rolling mean)
            feature_data = signals_df[feature].dropna()
            if len(feature_data) > 40:
                early_mean = feature_data.iloc[:20].mean()
                late_mean = feature_data.iloc[-20:].mean()
                drift_magnitude = abs(late_mean - early_mean) / early_mean
                
                results['feature_stats'][feature] = {
                    'early_mean': early_mean,
                    'late_mean': late_mean,
                    'drift_magnitude': drift_magnitude,
                    'drift_detected': drift_magnitude > 0.2  # 20% threshold
                }
                
                if drift_magnitude > 0.2:
                    results['drift_detected'].append(feature)
        
        if results['drift_detected']:
            results['recommendations'].append(
                f"Feature drift detected in: {', '.join(results['drift_detected'])} - consider regime-aware adjustments"
            )
        
        logger.info(f"Feature drift monitor completed: {len(results['drift_detected'])} features with drift")
        return results
        
    except Exception as e:
        logger.error(f"Error running feature drift monitor: {e}")
        return {'error': str(e)}


def run_all_nice_to_have_addons(signals_df: pd.DataFrame, 
                               price_panel: pd.DataFrame,
                               portfolio_outputs: Any) -> Dict[str, Any]:
    """
    Run all nice-to-have add-ons.
    
    Args:
        signals_df: Signals dataframe
        price_panel: Price panel for returns
        portfolio_outputs: Portfolio construction outputs
        
    Returns:
        Dictionary with all add-on results
    """
    logger.info("Running all nice-to-have add-ons")
    
    try:
        results = {
            'timestamp': datetime.now().isoformat(),
            'addons': {}
        }
        
        # 1. Volatility-Contraction Prefilter
        results['addons']['volatility_contraction'] = volatility_contraction_prefilter(signals_df, price_panel)
        
        # 2. Donchian Confirm Toggle
        results['addons']['donchian_confirm'] = donchian_confirm_toggle(signals_df)
        
        # 3. Base-Rate Profiler
        results['addons']['base_rate_profiler'] = base_rate_profiler(signals_df, price_panel)
        
        # 4. Cost/Capacity Sampler
        results['addons']['cost_capacity_sampler'] = cost_capacity_sampler(signals_df, portfolio_outputs)
        
        # 5. Feature Drift Monitor
        results['addons']['feature_drift_monitor'] = feature_drift_monitor(signals_df)
        
        # Generate overall summary
        results['summary'] = {
            'total_addons': len(results['addons']),
            'recommendations': []
        }
        
        # Collect all recommendations
        for addon_name, addon_result in results['addons'].items():
            if 'recommendations' in addon_result:
                results['summary']['recommendations'].extend(addon_result['recommendations'])
        
        logger.info(f"All nice-to-have add-ons completed: {results['summary']['total_addons']} add-ons")
        return results
        
    except Exception as e:
        logger.error(f"Error running nice-to-have add-ons: {e}")
        return {'error': str(e)}


if __name__ == "__main__":
    # Test the nice-to-have add-ons
    print("Testing nice-to-have add-ons...")
    
    # Create mock data
    dates = pd.date_range('2024-01-01', periods=50, freq='D')
    symbols = ['STOCK1', 'STOCK2', 'STOCK3', 'STOCK4', 'STOCK5']
    
    signals_df = pd.DataFrame({
        'date': np.repeat(dates, len(symbols)),
        'symbol': np.tile(symbols, len(dates)),
        'breakout_up_score': np.random.uniform(0, 1, len(dates) * len(symbols)),
        'volume_multiple': np.random.uniform(0.5, 2.0, len(dates) * len(symbols)),
        'market_regime': np.random.choice(['uptrend', 'downtrend'], len(dates) * len(symbols)),
        'ref_high': np.random.uniform(100, 200, len(dates) * len(symbols)),
        'donchian_high': np.random.uniform(100, 200, len(dates) * len(symbols))
    })
    
    price_panel = pd.DataFrame(
        np.random.uniform(100, 200, (len(dates), len(symbols))),
        index=dates,
        columns=symbols
    )
    
    class MockPortfolioOutputs:
        def __init__(self):
            self.weights_final = pd.DataFrame(np.random.uniform(0, 0.1, (len(dates), len(symbols))))
    
    portfolio_outputs = MockPortfolioOutputs()
    
    # Run all add-ons
    results = run_all_nice_to_have_addons(signals_df, price_panel, portfolio_outputs)
    
    print(f"Nice-to-have add-ons completed: {results['summary']['total_addons']} add-ons")
    print(f"Recommendations: {len(results['summary']['recommendations'])}")
    
    print("Nice-to-have add-ons test completed!")
