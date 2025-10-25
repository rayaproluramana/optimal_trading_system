#!/usr/bin/env python3
"""
Score Calibration Analysis
=========================

Analyzes breakout score calibration by computing decile monotonicity
and regime-based pass rates to ensure proper signal quality.
"""

import logging
import pandas as pd
import numpy as np
from typing import Dict, List, Optional, Tuple, Any
import warnings
from pathlib import Path
import matplotlib.pyplot as plt
import seaborn as sns

warnings.filterwarnings("ignore")
logger = logging.getLogger(__name__)


def compute_score_calibration(signals_df: pd.DataFrame,
                            price_panel: pd.DataFrame,
                            score_col: str = "breakout_up_score",
                            horizon: int = 1,
                            exec_shift: int = 1) -> Dict[str, Any]:
    """
    Compute score calibration analysis by bucketing scores into deciles
    and analyzing forward returns.
    
    Args:
        signals_df: Signals DataFrame with scores
        price_panel: Price panel for forward returns
        score_col: Column name for breakout scores
        horizon: Forward return horizon in days
        exec_shift: Execution shift (1 for next-bar)
        
    Returns:
        Dictionary with calibration analysis results
    """
    logger.info(f"Computing score calibration for {score_col} with H={horizon}")
    
    try:
        # Filter signals with valid scores
        valid_signals = signals_df.dropna(subset=[score_col]).copy()
        
        if len(valid_signals) == 0:
            logger.warning("No valid signals found for calibration")
            return {}
        
        # Compute forward returns
        log_ret = np.log(price_panel / price_panel.shift(1))
        fwd_log = log_ret.shift(-exec_shift).rolling(horizon, min_periods=horizon).sum()
        fwd_returns = np.exp(fwd_log) - 1.0
        
        # Lookup forward returns for each signal
        def get_fwd_return(date, symbol):
            try:
                return fwd_returns.at[pd.Timestamp(date), symbol]
            except:
                return np.nan
        
        valid_signals['fwd_return'] = [
            get_fwd_return(d, s) for d, s in zip(valid_signals['date'], valid_signals['symbol'])
        ]
        
        # Remove signals without forward returns
        valid_signals = valid_signals.dropna(subset=['fwd_return'])
        
        if len(valid_signals) == 0:
            logger.warning("No signals with forward returns found")
            return {}
        
        # Create decile buckets
        valid_signals['score_decile'] = pd.qcut(
            valid_signals[score_col], 
            q=10, 
            labels=False, 
            duplicates='drop'
        )
        
        # Compute decile statistics
        decile_stats = valid_signals.groupby('score_decile').agg({
            score_col: ['count', 'mean', 'median', 'std'],
            'fwd_return': ['mean', 'median', 'std', 'count']
        }).round(4)
        
        # Flatten column names
        decile_stats.columns = ['_'.join(col).strip() for col in decile_stats.columns]
        decile_stats = decile_stats.reset_index()
        
        # Compute monotonicity metrics
        score_means = decile_stats[f'{score_col}_mean'].values
        return_means = decile_stats['fwd_return_mean'].values
        
        # Check monotonicity
        monotonic_up = all(return_means[i] <= return_means[i+1] for i in range(len(return_means)-1))
        monotonic_down = all(return_means[i] >= return_means[i+1] for i in range(len(return_means)-1))
        
        # Compute slope
        if len(score_means) > 1:
            slope = np.polyfit(score_means, return_means, 1)[0]
        else:
            slope = 0
        
        # Compute Q10-Q1 spread
        q10_return = decile_stats[decile_stats['score_decile'] == 9]['fwd_return_mean'].iloc[0] if len(decile_stats[decile_stats['score_decile'] == 9]) > 0 else 0
        q1_return = decile_stats[decile_stats['score_decile'] == 0]['fwd_return_mean'].iloc[0] if len(decile_stats[decile_stats['score_decile'] == 0]) > 0 else 0
        q10_q1_spread = q10_return - q1_return
        
        results = {
            'decile_stats': decile_stats,
            'monotonic_up': monotonic_up,
            'monotonic_down': monotonic_down,
            'slope': slope,
            'q10_q1_spread': q10_q1_spread,
            'total_signals': len(valid_signals),
            'valid_deciles': len(decile_stats),
            'score_col': score_col,
            'horizon': horizon
        }
        
        logger.info(f"Score calibration completed: slope={slope:.4f}, Q10-Q1={q10_q1_spread:.4f}, monotonic_up={monotonic_up}")
        return results
        
    except Exception as e:
        logger.error(f"Error computing score calibration: {e}")
        return {}


def analyze_passrate_by_regime(signals_df: pd.DataFrame,
                             market_data: Optional[Dict[str, pd.DataFrame]] = None) -> Dict[str, Any]:
    """
    Analyze pass rates by market regime (trending vs choppy).
    
    Args:
        signals_df: Signals DataFrame with gate results
        market_data: Market data for regime determination
        
    Returns:
        Dictionary with regime analysis results
    """
    logger.info("Analyzing pass rates by regime")
    
    try:
        # Determine market regime
        regime_data = []
        
        if market_data and 'NIFTY' in market_data:
            nifty_data = market_data['NIFTY']
            if 'adj_close' in nifty_data.columns:
                nifty_close = nifty_data['adj_close']
                ma_50 = nifty_close.rolling(50).mean()
                ma_200 = nifty_close.rolling(200).mean()
                
                # Market uptrend when 50D > 200D
                market_uptrend = ma_50 > ma_200
                
                # Map regime to signal dates
                signal_dates = signals_df['date'].unique()
                regime_by_date = market_uptrend.reindex(signal_dates).fillna(False)
                
                # Add regime to signals
                signals_df['market_regime'] = signals_df['date'].map(regime_by_date)
            else:
                signals_df['market_regime'] = True  # Assume uptrend if no data
        else:
            signals_df['market_regime'] = True  # Assume uptrend if no data
        
        # Analyze pass rates by regime
        regime_analysis = signals_df.groupby('market_regime').agg({
            'passed_gates': ['count', 'sum', 'mean'],
            'gate_breakout': ['sum', 'mean'],
            'gate_regime': ['sum', 'mean'],
            'gate_liquidity': ['sum', 'mean']
        }).round(4)
        
        # Flatten column names
        regime_analysis.columns = ['_'.join(col).strip() for col in regime_analysis.columns]
        regime_analysis = regime_analysis.reset_index()
        
        # Compute regime statistics
        uptrend_data = regime_analysis[regime_analysis['market_regime'] == True]
        downtrend_data = regime_analysis[regime_analysis['market_regime'] == False]
        
        uptrend_passrate = uptrend_data['passed_gates_mean'].iloc[0] if len(uptrend_data) > 0 else 0
        downtrend_passrate = downtrend_data['passed_gates_mean'].iloc[0] if len(downtrend_data) > 0 else 0
        
        results = {
            'regime_analysis': regime_analysis,
            'uptrend_passrate': uptrend_passrate,
            'downtrend_passrate': downtrend_passrate,
            'regime_spread': uptrend_passrate - downtrend_passrate,
            'total_signals': len(signals_df),
            'uptrend_signals': len(signals_df[signals_df['market_regime'] == True]),
            'downtrend_signals': len(signals_df[signals_df['market_regime'] == False])
        }
        
        logger.info(f"Regime analysis: uptrend_passrate={uptrend_passrate:.3f}, downtrend_passrate={downtrend_passrate:.3f}")
        return results
        
    except Exception as e:
        logger.error(f"Error analyzing pass rates by regime: {e}")
        return {}


def track_near_breakout_cohort(signals_df: pd.DataFrame,
                             price_panel: pd.DataFrame,
                             horizon: int = 1) -> Dict[str, Any]:
    """
    Track performance of near-breakout vs true breakout signals.
    
    Args:
        signals_df: Signals DataFrame with breakout analysis
        price_panel: Price panel for forward returns
        horizon: Forward return horizon
        
    Returns:
        Dictionary with near-breakout analysis
    """
    logger.info("Tracking near-breakout cohort performance")
    
    try:
        # Check if we have breakout analysis data
        if 'true_breakout' not in signals_df.columns or 'near_breakout' not in signals_df.columns:
            logger.warning("Breakout analysis columns not found, skipping near-breakout tracking")
            return {}
        
        # Compute forward returns
        log_ret = np.log(price_panel / price_panel.shift(1))
        fwd_log = log_ret.shift(-1).rolling(horizon, min_periods=horizon).sum()
        fwd_returns = np.exp(fwd_log) - 1.0
        
        # Lookup forward returns
        def get_fwd_return(date, symbol):
            try:
                return fwd_returns.at[pd.Timestamp(date), symbol]
            except:
                return np.nan
        
        signals_df['fwd_return'] = [
            get_fwd_return(d, s) for d, s in zip(signals_df['date'], signals_df['symbol'])
        ]
        
        # Filter signals with forward returns
        valid_signals = signals_df.dropna(subset=['fwd_return'])
        
        if len(valid_signals) == 0:
            logger.warning("No signals with forward returns found")
            return {}
        
        # Categorize signals
        true_breakouts = valid_signals[valid_signals['true_breakout'] == True]
        near_breakouts = valid_signals[(valid_signals['near_breakout'] == True) & (valid_signals['true_breakout'] == False)]
        other_signals = valid_signals[(valid_signals['true_breakout'] == False) & (valid_signals['near_breakout'] == False)]
        
        # Compute performance metrics
        def compute_metrics(group):
            if len(group) == 0:
                return {
                    'count': 0,
                    'mean_return': 0,
                    'median_return': 0,
                    'hit_rate': 0,
                    'std_return': 0
                }
            
            return {
                'count': len(group),
                'mean_return': group['fwd_return'].mean(),
                'median_return': group['fwd_return'].median(),
                'hit_rate': (group['fwd_return'] > 0).mean(),
                'std_return': group['fwd_return'].std()
            }
        
        true_metrics = compute_metrics(true_breakouts)
        near_metrics = compute_metrics(near_breakouts)
        other_metrics = compute_metrics(other_signals)
        
        # Compute relative performance
        near_vs_true_return = near_metrics['mean_return'] - true_metrics['mean_return']
        near_vs_true_hitrate = near_metrics['hit_rate'] - true_metrics['hit_rate']
        
        results = {
            'true_breakouts': true_metrics,
            'near_breakouts': near_metrics,
            'other_signals': other_metrics,
            'near_vs_true_return': near_vs_true_return,
            'near_vs_true_hitrate': near_vs_true_hitrate,
            'total_signals': len(valid_signals),
            'near_breakout_pct': len(near_breakouts) / len(valid_signals) if len(valid_signals) > 0 else 0,
            'true_breakout_pct': len(true_breakouts) / len(valid_signals) if len(valid_signals) > 0 else 0
        }
        
        logger.info(f"Near-breakout analysis: near_vs_true_return={near_vs_true_return:.4f}, near_vs_true_hitrate={near_vs_true_hitrate:.4f}")
        return results
        
    except Exception as e:
        logger.error(f"Error tracking near-breakout cohort: {e}")
        return {}


def run_rejected_signals_audit(signals_post: pd.DataFrame,
                              price_panel: pd.DataFrame,
                              horizons: Tuple[int, ...] = (1, 3, 5)) -> Dict[str, Any]:
    """
    Audit rejected signals to ensure they don't systematically beat passers.
    
    Args:
        signals_post: Signals with gate results
        price_panel: Price panel for forward returns
        horizons: Forward return horizons to analyze
        
    Returns:
        Dictionary with rejected signals audit results
    """
    logger.info("Running rejected signals audit")
    
    try:
        # Import the rejected signal analysis
        from core_functionality.rejected_signal_analysis import run_rejected_signal_analysis
        
        # Run rejected signal analysis
        rejected_results = run_rejected_signal_analysis(
            signals_post=signals_post,
            price_panel=price_panel,
            horizons=horizons,
            results_dir="results"
        )
        
        if not rejected_results or 'overall_comparison' not in rejected_results:
            logger.warning("Rejected signal analysis returned no results")
            return {}
        
        overall = rejected_results['overall_comparison']
        
        if overall.empty:
            logger.warning("Overall comparison is empty")
            return {}
        
        # Extract key metrics
        audit_results = {}
        
        for horizon in horizons:
            h_key = f"H{horizon}"
            
            # Check if rejected signals outperform passers
            if f"mean_ret_{h_key}" in overall.index:
                rejected_mean = overall.loc[f"mean_ret_{h_key}", 'rejected'] if 'rejected' in overall.columns else 0
                passed_mean = overall.loc[f"mean_ret_{h_key}", 'passed'] if 'passed' in overall.columns else 0
                
                audit_results[f'{h_key}_rejected_outperforms'] = rejected_mean > passed_mean
                audit_results[f'{h_key}_performance_gap'] = rejected_mean - passed_mean
                
                # Check hit rates
                if f"hit_{h_key}" in overall.index:
                    rejected_hit = overall.loc[f"hit_{h_key}", 'rejected'] if 'rejected' in overall.columns else 0
                    passed_hit = overall.loc[f"hit_{h_key}", 'passed'] if 'passed' in overall.columns else 0
                    
                    audit_results[f'{h_key}_rejected_hitrate_higher'] = rejected_hit > passed_hit
                    audit_results[f'{h_key}_hitrate_gap'] = rejected_hit - passed_hit
        
        # Overall assessment
        audit_results['rejected_signals_beat_passers'] = any(
            audit_results.get(f'{h_key}_rejected_outperforms', False) 
            for h_key in [f"H{h}" for h in horizons]
        )
        
        audit_results['rejected_hitrates_higher'] = any(
            audit_results.get(f'{h_key}_rejected_hitrate_higher', False) 
            for h_key in [f"H{h}" for h in horizons]
        )
        
        logger.info(f"Rejected signals audit: beat_passers={audit_results['rejected_signals_beat_passers']}, hitrates_higher={audit_results['rejected_hitrates_higher']}")
        return audit_results
        
    except Exception as e:
        logger.error(f"Error running rejected signals audit: {e}")
        return {}


def run_comprehensive_calibration_analysis(signals_df: pd.DataFrame,
                                         signals_post: pd.DataFrame,
                                         price_panel: pd.DataFrame,
                                         market_data: Optional[Dict[str, pd.DataFrame]] = None,
                                         results_dir: str = "results") -> Dict[str, Any]:
    """
    Run comprehensive calibration analysis including all checks.
    
    Args:
        signals_df: Raw signals DataFrame
        signals_post: Signals with gate results
        price_panel: Price panel for forward returns
        market_data: Market data for regime analysis
        results_dir: Directory for results
        
    Returns:
        Dictionary with comprehensive calibration analysis
    """
    logger.info("Running comprehensive calibration analysis")
    
    try:
        results = {}
        
        # 1. Score calibration analysis
        logger.info("1. Computing score calibration...")
        score_calibration = compute_score_calibration(signals_post, price_panel)
        results['score_calibration'] = score_calibration
        
        # 2. Pass rate by regime analysis
        logger.info("2. Analyzing pass rates by regime...")
        regime_analysis = analyze_passrate_by_regime(signals_post, market_data)
        results['regime_analysis'] = regime_analysis
        
        # 3. Near-breakout cohort tracking
        logger.info("3. Tracking near-breakout cohort...")
        near_breakout_analysis = track_near_breakout_cohort(signals_post, price_panel)
        results['near_breakout_analysis'] = near_breakout_analysis
        
        # 4. Rejected signals audit
        logger.info("4. Running rejected signals audit...")
        rejected_audit = run_rejected_signals_audit(signals_post, price_panel)
        results['rejected_audit'] = rejected_audit
        
        # 5. Generate summary recommendations
        logger.info("5. Generating recommendations...")
        recommendations = generate_calibration_recommendations(results)
        results['recommendations'] = recommendations
        
        # 6. Export results
        logger.info("6. Exporting calibration analysis...")
        export_calibration_results(results, results_dir)
        
        logger.info("Comprehensive calibration analysis completed successfully")
        return results
        
    except Exception as e:
        logger.error(f"Error running comprehensive calibration analysis: {e}")
        return {}


def generate_calibration_recommendations(results: Dict[str, Any]) -> List[str]:
    """
    Generate recommendations based on calibration analysis.
    
    Args:
        results: Calibration analysis results
        
    Returns:
        List of recommendations
    """
    recommendations = []
    
    try:
        # Score calibration recommendations
        if 'score_calibration' in results and results['score_calibration']:
            calib = results['score_calibration']
            
            if calib.get('slope', 0) <= 0:
                recommendations.append("Score calibration slope ≤ 0: Consider tweaking eps_atr or ref_window")
            
            if calib.get('q10_q1_spread', 0) < 0.01:
                recommendations.append("Q10-Q1 spread < 1%: Score discrimination may be insufficient")
            
            if not calib.get('monotonic_up', False) and not calib.get('monotonic_down', False):
                recommendations.append("Non-monotonic decile returns: Score calibration needs adjustment")
        
        # Regime analysis recommendations
        if 'regime_analysis' in results and results['regime_analysis']:
            regime = results['regime_analysis']
            
            uptrend_passrate = regime.get('uptrend_passrate', 0)
            downtrend_passrate = regime.get('downtrend_passrate', 0)
            
            if uptrend_passrate < 0.10:
                recommendations.append(f"Uptrend pass rate {uptrend_passrate:.1%} < 10%: Consider lowering thresholds")
            
            if downtrend_passrate > 0.15:
                recommendations.append(f"Downtrend pass rate {downtrend_passrate:.1%} > 15%: Consider tightening thresholds")
        
        # Near-breakout recommendations
        if 'near_breakout_analysis' in results and results['near_breakout_analysis']:
            near = results['near_breakout_analysis']
            
            if near.get('near_vs_true_return', 0) > 0.01:
                recommendations.append("Near-breakouts outperform true breakouts: Consider raising threshold or requiring retest")
            
            if near.get('near_breakout_pct', 0) > 0.5:
                recommendations.append("Near-breakouts > 50% of signals: Consider tightening near-breakout criteria")
        
        # Rejected signals recommendations
        if 'rejected_audit' in results and results['rejected_audit']:
            audit = results['rejected_audit']
            
            if audit.get('rejected_signals_beat_passers', False):
                recommendations.append("Rejected signals beat passers: Consider loosening vol_mul_thr or widening ref_window")
            
            if audit.get('rejected_hitrates_higher', False):
                recommendations.append("Rejected signals have higher hit rates: Gate thresholds may be too restrictive")
        
        # Default recommendations if no issues found
        if not recommendations:
            recommendations.append("Calibration analysis looks good - no major issues detected")
        
        logger.info(f"Generated {len(recommendations)} calibration recommendations")
        return recommendations
        
    except Exception as e:
        logger.error(f"Error generating recommendations: {e}")
        return ["Error generating recommendations"]


def export_calibration_results(results: Dict[str, Any], results_dir: str) -> Dict[str, str]:
    """
    Export calibration analysis results to files.
    
    Args:
        results: Calibration analysis results
        results_dir: Directory for results
        
    Returns:
        Dictionary with exported file paths
    """
    logger.info("Exporting calibration analysis results")
    
    try:
        results_path = Path(results_dir)
        results_path.mkdir(exist_ok=True)
        
        exported_files = {}
        
        # Export score calibration
        if 'score_calibration' in results and results['score_calibration']:
            calib_file = results_path / "score_calibration_analysis.csv"
            calib_df = results['score_calibration'].get('decile_stats', pd.DataFrame())
            if not calib_df.empty:
                calib_df.to_csv(calib_file, index=False)
                exported_files['score_calibration'] = str(calib_file)
        
        # Export regime analysis
        if 'regime_analysis' in results and results['regime_analysis']:
            regime_file = results_path / "regime_analysis.csv"
            regime_df = results['regime_analysis'].get('regime_analysis', pd.DataFrame())
            if not regime_df.empty:
                regime_df.to_csv(regime_file, index=False)
                exported_files['regime_analysis'] = str(regime_file)
        
        # Export recommendations
        if 'recommendations' in results and results['recommendations']:
            rec_file = results_path / "calibration_recommendations.txt"
            with open(rec_file, 'w') as f:
                for i, rec in enumerate(results['recommendations'], 1):
                    f.write(f"{i}. {rec}\n")
            exported_files['recommendations'] = str(rec_file)
        
        logger.info(f"Calibration analysis exported to {len(exported_files)} files")
        return exported_files
        
    except Exception as e:
        logger.error(f"Error exporting calibration results: {e}")
        return {}


if __name__ == "__main__":
    # Test the calibration analysis
    import pandas as pd
    import numpy as np
    
    # Create sample data
    dates = pd.date_range('2024-01-01', periods=100, freq='D')
    symbols = ['AAPL', 'MSFT', 'GOOGL', 'AMZN', 'TSLA']
    
    signals_data = []
    for date in dates:
        for symbol in symbols:
            signals_data.append({
                'date': date,
                'symbol': symbol,
                'breakout_up_score': np.random.uniform(0, 1),
                'passed_gates': np.random.choice([True, False], p=[0.2, 0.8]),
                'gate_breakout': np.random.choice([True, False], p=[0.2, 0.8]),
                'gate_regime': np.random.choice([True, False], p=[0.8, 0.2]),
                'gate_liquidity': np.random.choice([True, False], p=[0.9, 0.1]),
                'true_breakout': np.random.choice([True, False], p=[0.1, 0.9]),
                'near_breakout': np.random.choice([True, False], p=[0.2, 0.8])
            })
    
    signals_df = pd.DataFrame(signals_data)
    
    # Create sample price panel
    price_data = {}
    for symbol in symbols:
        price_data[symbol] = np.random.uniform(100, 500, len(dates))
    
    price_panel = pd.DataFrame(price_data, index=dates)
    
    # Run calibration analysis
    results = run_comprehensive_calibration_analysis(signals_df, signals_df, price_panel)
    
    print("Calibration analysis test completed!")
    print(f"Recommendations: {len(results.get('recommendations', []))}")
    print(f"Exported files: {list(results.get('exported_files', {}).keys())}")

