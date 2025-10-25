#!/usr/bin/env python3
"""
One-Week Pressure Tests
=======================

High value, low effort pressure tests for signal quality validation.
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


def test_score_return_calibration_by_regime(signals_df: pd.DataFrame, 
                                           price_panel: pd.DataFrame,
                                           regime_column: str = 'market_regime') -> Dict[str, Any]:
    """
    Test score->return calibration by regime.
    
    Args:
        signals_df: Signals dataframe
        price_panel: Price panel for returns
        regime_column: Column name for market regime
        
    Returns:
        Dictionary with calibration results by regime
    """
    logger.info("Testing score->return calibration by regime")
    
    try:
        results = {
            'uptrend_calibration': {},
            'downtrend_calibration': {},
            'recommendations': []
        }
        
        # Ensure we have the required columns
        required_cols = ['date', 'symbol', 'breakout_up_score', regime_column]
        if not all(col in signals_df.columns for col in required_cols):
            logger.warning(f"Missing required columns: {required_cols}")
            return results
        
        # Calculate returns
        returns = price_panel.pct_change().shift(-1)  # Next-day returns
        
        # Merge signals with returns
        merged = signals_df.merge(returns, left_on=['date', 'symbol'], 
                                 right_index=True, how='left')
        
        # Split by regime
        uptrend_signals = merged[merged[regime_column] == 'uptrend']
        downtrend_signals = merged[merged[regime_column] == 'downtrend']
        
        # Test uptrend calibration
        if len(uptrend_signals) > 10:
            uptrend_results = _test_decile_monotonicity(uptrend_signals, 'uptrend')
            results['uptrend_calibration'] = uptrend_results
            
            if uptrend_results.get('slope', 0) <= 0:
                results['recommendations'].append(
                    "Uptrend decile slope is flat/negative - consider raising eps_atr to 0.15 or widening ref_window to 20"
                )
        
        # Test downtrend calibration
        if len(downtrend_signals) > 10:
            downtrend_results = _test_decile_monotonicity(downtrend_signals, 'downtrend')
            results['downtrend_calibration'] = downtrend_results
        
        logger.info("Score->return calibration by regime completed")
        return results
        
    except Exception as e:
        logger.error(f"Error testing score->return calibration by regime: {e}")
        return {'error': str(e)}


def _test_decile_monotonicity(signals_subset: pd.DataFrame, regime: str) -> Dict[str, Any]:
    """Test decile monotonicity for a regime subset."""
    try:
        # Calculate deciles
        signals_subset['score_decile'] = pd.qcut(
            signals_subset['breakout_up_score'], 
            q=10, 
            labels=False, 
            duplicates='drop'
        )
        
        # Group by decile and calculate mean returns
        decile_returns = signals_subset.groupby('score_decile').agg({
            'breakout_up_score': 'mean',
            'returns': ['mean', 'std', 'count']
        }).round(4)
        
        # Calculate slope
        x = decile_returns.index.values
        y = decile_returns[('returns', 'mean')].values
        
        if len(x) > 1 and len(y) > 1:
            slope = np.polyfit(x, y, 1)[0]
            q10_q1_spread = y[-1] - y[0] if len(y) > 1 else 0
        else:
            slope = 0
            q10_q1_spread = 0
        
        return {
            'regime': regime,
            'n_signals': len(signals_subset),
            'slope': slope,
            'q10_q1_spread': q10_q1_spread,
            'decile_returns': decile_returns.to_dict(),
            'monotonic': slope > 0
        }
        
    except Exception as e:
        logger.error(f"Error testing decile monotonicity for {regime}: {e}")
        return {'error': str(e)}


def test_near_breakout_cohort_ab(signals_df: pd.DataFrame, 
                                price_panel: pd.DataFrame) -> Dict[str, Any]:
    """
    Test near-breakout cohort A/B performance.
    
    Args:
        signals_df: Signals dataframe
        price_panel: Price panel for returns
        
    Returns:
        Dictionary with A/B test results
    """
    logger.info("Testing near-breakout cohort A/B performance")
    
    try:
        results = {
            'true_breakouts': {},
            'near_breakouts': {},
            'comparison': {},
            'recommendations': []
        }
        
        # Ensure we have the required columns
        required_cols = ['date', 'symbol', 'true_breakout', 'near_breakout']
        if not all(col in signals_df.columns for col in required_cols):
            logger.warning("Missing breakout analysis columns, skipping near-breakout A/B test")
            return results
        
        # Calculate returns
        returns = price_panel.pct_change().shift(-1)  # Next-day returns
        
        # Merge signals with returns
        merged = signals_df.merge(returns, left_on=['date', 'symbol'], 
                                 right_index=True, how='left')
        
        # Split by breakout type
        true_breakouts = merged[merged['true_breakout'] == True]
        near_breakouts = merged[merged['near_breakout'] == True]
        
        # Analyze true breakouts
        if len(true_breakouts) > 5:
            true_results = _analyze_breakout_cohort(true_breakouts, 'true_breakouts')
            results['true_breakouts'] = true_results
        
        # Analyze near breakouts
        if len(near_breakouts) > 5:
            near_results = _analyze_breakout_cohort(near_breakouts, 'near_breakouts')
            results['near_breakouts'] = near_results
        
        # Compare cohorts
        if len(true_breakouts) > 5 and len(near_breakouts) > 5:
            comparison = _compare_breakout_cohorts(true_breakouts, near_breakouts)
            results['comparison'] = comparison
            
            if comparison.get('near_underperforms', False):
                results['recommendations'].append(
                    "Near-breakouts materially underperform - consider requiring retest close back above ref_high within 3 bars"
                )
        
        logger.info("Near-breakout cohort A/B test completed")
        return results
        
    except Exception as e:
        logger.error(f"Error testing near-breakout cohort A/B: {e}")
        return {'error': str(e)}


def _analyze_breakout_cohort(cohort_df: pd.DataFrame, cohort_type: str) -> Dict[str, Any]:
    """Analyze a breakout cohort."""
    try:
        returns = cohort_df['returns'].dropna()
        
        if len(returns) == 0:
            return {'error': 'No valid returns'}
        
        # Calculate metrics
        hit_rate = (returns > 0).mean()
        mean_return = returns.mean()
        std_return = returns.std()
        sharpe = mean_return / std_return if std_return > 0 else 0
        
        return {
            'cohort_type': cohort_type,
            'n_trades': len(returns),
            'hit_rate': hit_rate,
            'mean_return': mean_return,
            'std_return': std_return,
            'sharpe': sharpe,
            'win_rate': hit_rate
        }
        
    except Exception as e:
        logger.error(f"Error analyzing {cohort_type} cohort: {e}")
        return {'error': str(e)}


def _compare_breakout_cohorts(true_breakouts: pd.DataFrame, near_breakouts: pd.DataFrame) -> Dict[str, Any]:
    """Compare breakout cohorts."""
    try:
        true_returns = true_breakouts['returns'].dropna()
        near_returns = near_breakouts['returns'].dropna()
        
        if len(true_returns) == 0 or len(near_returns) == 0:
            return {'error': 'Insufficient data for comparison'}
        
        # Calculate performance metrics
        true_hit_rate = (true_returns > 0).mean()
        near_hit_rate = (near_returns > 0).mean()
        
        true_mean = true_returns.mean()
        near_mean = near_returns.mean()
        
        # Statistical test (simplified)
        performance_gap = true_mean - near_mean
        hit_rate_gap = true_hit_rate - near_hit_rate
        
        return {
            'performance_gap': performance_gap,
            'hit_rate_gap': hit_rate_gap,
            'near_underperforms': performance_gap > 0.01,  # 1% threshold
            'true_breakouts_hit_rate': true_hit_rate,
            'near_breakouts_hit_rate': near_hit_rate,
            'true_breakouts_mean_return': true_mean,
            'near_breakouts_mean_return': near_mean
        }
        
    except Exception as e:
        logger.error(f"Error comparing breakout cohorts: {e}")
        return {'error': str(e)}


def test_pass_rate_guardrails(signals_df: pd.DataFrame, 
                             regime_column: str = 'market_regime') -> Dict[str, Any]:
    """
    Test pass-rate guardrails by regime.
    
    Args:
        signals_df: Signals dataframe
        regime_column: Column name for market regime
        
    Returns:
        Dictionary with pass-rate analysis
    """
    logger.info("Testing pass-rate guardrails by regime")
    
    try:
        results = {
            'uptrend_pass_rate': {},
            'downtrend_pass_rate': {},
            'recommendations': []
        }
        
        # Ensure we have the required columns
        if regime_column not in signals_df.columns:
            logger.warning(f"Missing regime column: {regime_column}")
            return results
        
        # Calculate daily pass rates by regime
        daily_stats = signals_df.groupby(['date', regime_column]).agg({
            'symbol': 'count',
            'passed_gates': 'sum'
        }).reset_index()
        
        daily_stats['pass_rate'] = daily_stats['passed_gates'] / daily_stats['symbol']
        
        # Analyze uptrend pass rates
        uptrend_days = daily_stats[daily_stats[regime_column] == 'uptrend']
        if len(uptrend_days) > 0:
            uptrend_pass_rate = uptrend_days['pass_rate'].mean()
            results['uptrend_pass_rate'] = {
                'mean_pass_rate': uptrend_pass_rate,
                'n_days': len(uptrend_days),
                'target_met': 0.10 <= uptrend_pass_rate <= 0.25
            }
            
            if uptrend_pass_rate < 0.10:
                results['recommendations'].append(
                    "Uptrend pass rate < 10% - consider dropping VOL_THR to 1.0 or enabling OBV/VWAP volume proxy"
                )
            elif uptrend_pass_rate > 0.25:
                results['recommendations'].append(
                    "Uptrend pass rate > 25% - consider tightening volume thresholds"
                )
        
        # Analyze downtrend pass rates
        downtrend_days = daily_stats[daily_stats[regime_column] == 'downtrend']
        if len(downtrend_days) > 0:
            downtrend_pass_rate = downtrend_days['pass_rate'].mean()
            results['downtrend_pass_rate'] = {
                'mean_pass_rate': downtrend_pass_rate,
                'n_days': len(downtrend_days),
                'expected_low': downtrend_pass_rate < 0.10
            }
        
        logger.info("Pass-rate guardrails test completed")
        return results
        
    except Exception as e:
        logger.error(f"Error testing pass-rate guardrails: {e}")
        return {'error': str(e)}


def test_rejected_vs_passed_forward_returns(signals_df: pd.DataFrame, 
                                           price_panel: pd.DataFrame) -> Dict[str, Any]:
    """
    Test rejected vs passed forward returns.
    
    Args:
        signals_df: Signals dataframe
        price_panel: Price panel for returns
        
    Returns:
        Dictionary with forward returns analysis
    """
    logger.info("Testing rejected vs passed forward returns")
    
    try:
        results = {
            'rejected_signals': {},
            'passed_signals': {},
            'comparison': {},
            'recommendations': []
        }
        
        # Ensure we have the required columns
        if 'passed_gates' not in signals_df.columns:
            logger.warning("Missing passed_gates column")
            return results
        
        # Calculate returns
        returns = price_panel.pct_change().shift(-1)  # Next-day returns
        
        # Merge signals with returns
        merged = signals_df.merge(returns, left_on=['date', 'symbol'], 
                                 right_index=True, how='left')
        
        # Split by gate status
        rejected_signals = merged[merged['passed_gates'] == False]
        passed_signals = merged[merged['passed_gates'] == True]
        
        # Analyze rejected signals
        if len(rejected_signals) > 10:
            rejected_results = _analyze_signal_cohort(rejected_signals, 'rejected')
            results['rejected_signals'] = rejected_results
        
        # Analyze passed signals
        if len(passed_signals) > 10:
            passed_results = _analyze_signal_cohort(passed_signals, 'passed')
            results['passed_signals'] = passed_results
        
        # Compare cohorts
        if len(rejected_signals) > 10 and len(passed_signals) > 10:
            comparison = _compare_signal_cohorts(rejected_signals, passed_signals)
            results['comparison'] = comparison
            
            if comparison.get('rejected_outperforms', False):
                results['recommendations'].append(
                    "Rejected signals consistently outperform passed signals - consider loosening the gate that explains the delta"
                )
        
        logger.info("Rejected vs passed forward returns test completed")
        return results
        
    except Exception as e:
        logger.error(f"Error testing rejected vs passed forward returns: {e}")
        return {'error': str(e)}


def _analyze_signal_cohort(cohort_df: pd.DataFrame, cohort_type: str) -> Dict[str, Any]:
    """Analyze a signal cohort."""
    try:
        returns = cohort_df['returns'].dropna()
        
        if len(returns) == 0:
            return {'error': 'No valid returns'}
        
        # Calculate metrics
        hit_rate = (returns > 0).mean()
        mean_return = returns.mean()
        std_return = returns.std()
        sharpe = mean_return / std_return if std_return > 0 else 0
        
        return {
            'cohort_type': cohort_type,
            'n_signals': len(returns),
            'hit_rate': hit_rate,
            'mean_return': mean_return,
            'std_return': std_return,
            'sharpe': sharpe
        }
        
    except Exception as e:
        logger.error(f"Error analyzing {cohort_type} cohort: {e}")
        return {'error': str(e)}


def _compare_signal_cohorts(rejected_signals: pd.DataFrame, passed_signals: pd.DataFrame) -> Dict[str, Any]:
    """Compare signal cohorts."""
    try:
        rejected_returns = rejected_signals['returns'].dropna()
        passed_returns = passed_signals['returns'].dropna()
        
        if len(rejected_returns) == 0 or len(passed_returns) == 0:
            return {'error': 'Insufficient data for comparison'}
        
        # Calculate performance metrics
        rejected_mean = rejected_returns.mean()
        passed_mean = passed_returns.mean()
        
        performance_gap = rejected_mean - passed_mean
        
        return {
            'performance_gap': performance_gap,
            'rejected_outperforms': performance_gap > 0.005,  # 0.5% threshold
            'rejected_mean_return': rejected_mean,
            'passed_mean_return': passed_mean
        }
        
    except Exception as e:
        logger.error(f"Error comparing signal cohorts: {e}")
        return {'error': str(e)}


def test_alternative_breakout_confirmation(signals_df: pd.DataFrame) -> Dict[str, Any]:
    """
    Test alternative breakout confirmation with Donchian high.
    
    Args:
        signals_df: Signals dataframe
        
    Returns:
        Dictionary with confirmation analysis
    """
    logger.info("Testing alternative breakout confirmation")
    
    try:
        results = {
            'confirmation_analysis': {},
            'disagreements': [],
            'recommendations': []
        }
        
        # Ensure we have the required columns
        required_cols = ['ref_high', 'donchian_high']
        if not all(col in signals_df.columns for col in required_cols):
            logger.warning("Missing required columns for breakout confirmation test")
            return results
        
        # Calculate disagreement
        signals_df['ref_donchian_diff'] = abs(signals_df['ref_high'] - signals_df['donchian_high'])
        signals_df['ref_donchian_diff_pct'] = signals_df['ref_donchian_diff'] / signals_df['ref_high']
        
        # Find significant disagreements (>5%)
        significant_disagreements = signals_df[signals_df['ref_donchian_diff_pct'] > 0.05]
        
        if len(significant_disagreements) > 0:
            results['disagreements'] = significant_disagreements[['date', 'symbol', 'ref_high', 'donchian_high', 'ref_donchian_diff_pct']].to_dict('records')
            results['recommendations'].append(
                f"Found {len(significant_disagreements)} significant disagreements between ref_high and DonchianBreak - review edge cases"
            )
        
        # Summary statistics
        results['confirmation_analysis'] = {
            'total_signals': len(signals_df),
            'significant_disagreements': len(significant_disagreements),
            'mean_diff_pct': signals_df['ref_donchian_diff_pct'].mean(),
            'max_diff_pct': signals_df['ref_donchian_diff_pct'].max()
        }
        
        logger.info("Alternative breakout confirmation test completed")
        return results
        
    except Exception as e:
        logger.error(f"Error testing alternative breakout confirmation: {e}")
        return {'error': str(e)}


def run_one_week_pressure_tests(signals_df: pd.DataFrame, 
                               price_panel: pd.DataFrame) -> Dict[str, Any]:
    """
    Run all one-week pressure tests.
    
    Args:
        signals_df: Signals dataframe
        price_panel: Price panel for returns
        
    Returns:
        Dictionary with all test results
    """
    logger.info("Running one-week pressure tests")
    
    try:
        results = {
            'timestamp': datetime.now().isoformat(),
            'tests': {}
        }
        
        # Test 1: Score->return calibration by regime
        logger.info("1. Testing score->return calibration by regime...")
        results['tests']['score_return_calibration'] = test_score_return_calibration_by_regime(signals_df, price_panel)
        
        # Test 2: Near-breakout cohort A/B
        logger.info("2. Testing near-breakout cohort A/B...")
        results['tests']['near_breakout_ab'] = test_near_breakout_cohort_ab(signals_df, price_panel)
        
        # Test 3: Pass-rate guardrails
        logger.info("3. Testing pass-rate guardrails...")
        results['tests']['pass_rate_guardrails'] = test_pass_rate_guardrails(signals_df)
        
        # Test 4: Rejected vs passed forward returns
        logger.info("4. Testing rejected vs passed forward returns...")
        results['tests']['rejected_vs_passed'] = test_rejected_vs_passed_forward_returns(signals_df, price_panel)
        
        # Test 5: Alternative breakout confirmation
        logger.info("5. Testing alternative breakout confirmation...")
        results['tests']['breakout_confirmation'] = test_alternative_breakout_confirmation(signals_df)
        
        # Generate overall recommendations
        all_recommendations = []
        for test_name, test_results in results['tests'].items():
            if 'recommendations' in test_results:
                all_recommendations.extend(test_results['recommendations'])
        
        results['overall_recommendations'] = all_recommendations
        
        logger.info("One-week pressure tests completed successfully")
        return results
        
    except Exception as e:
        logger.error(f"Error running one-week pressure tests: {e}")
        return {'error': str(e)}


if __name__ == "__main__":
    # Test the pressure tests
    print("Testing one-week pressure tests...")
    
    # Create mock data
    dates = pd.date_range('2024-01-01', periods=10, freq='D')
    symbols = ['STOCK1', 'STOCK2', 'STOCK3', 'STOCK4', 'STOCK5']
    
    signals_df = pd.DataFrame({
        'date': np.repeat(dates, len(symbols)),
        'symbol': np.tile(symbols, len(dates)),
        'breakout_up_score': np.random.uniform(0, 1, len(dates) * len(symbols)),
        'passed_gates': np.random.choice([True, False], len(dates) * len(symbols), p=[0.2, 0.8]),
        'market_regime': np.random.choice(['uptrend', 'downtrend'], len(dates) * len(symbols)),
        'true_breakout': np.random.choice([True, False], len(dates) * len(symbols), p=[0.1, 0.9]),
        'near_breakout': np.random.choice([True, False], len(dates) * len(symbols), p=[0.1, 0.9]),
        'ref_high': np.random.uniform(100, 200, len(dates) * len(symbols)),
        'donchian_high': np.random.uniform(100, 200, len(dates) * len(symbols))
    })
    
    price_panel = pd.DataFrame(
        np.random.uniform(100, 200, (len(dates), len(symbols))),
        index=dates,
        columns=symbols
    )
    
    # Run pressure tests
    results = run_one_week_pressure_tests(signals_df, price_panel)
    
    print(f"Pressure tests completed: {len(results['tests'])} tests run")
    print(f"Overall recommendations: {len(results.get('overall_recommendations', []))}")
    
    print("One-week pressure tests test completed!")
