#!/usr/bin/env python3
"""
Diagnostic Checks for Trading System
===================================

Implements 6 critical checks to identify and fix core issues:
A. Same-sample IC consistency
B. Decile spread sanity
C. Polarity lock
D. Gate attribution
E. Robust scaling
F. Execution parity
"""

import os
import sys
import logging
import pandas as pd
import numpy as np
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Dict, List, Optional, Any, Tuple
import warnings

# Add project root to path
sys.path.append(str(Path(__file__).parent.parent))

from core_functionality.evaluation.metrics import summarize_backtest
from core_functionality.data_pipeline import DataPipeline, DataConfig
from core_functionality.unified_screener import UnifiedTechnicalScreener, ScreenerConfig
from core_functionality.universe_registry import load_universe

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

warnings.filterwarnings("ignore")


class DiagnosticChecker:
    """Comprehensive diagnostic checker for trading system."""
    
    def __init__(self):
        self.results = {}
        self.fixes_applied = []
        
    def run_backtest_with_diagnostics(self, start_date: str, end_date: str, 
                                    universe: str = "nifty_50", max_symbols: int = 5) -> Dict[str, Any]:
        """Run backtest with comprehensive diagnostics."""
        
        logger.info(f"Running diagnostic backtest: {start_date} to {end_date}")
        
        # Load universe
        symbols = load_universe(universe)[:max_symbols]
        logger.info(f"Testing with {len(symbols)} symbols: {symbols}")
        
        # Create data config
        data_config = DataConfig(
            symbols=symbols,
            start_date=datetime.strptime(start_date, "%Y-%m-%d").replace(tzinfo=timezone.utc),
            end_date=datetime.strptime(end_date, "%Y-%m-%d").replace(tzinfo=timezone.utc),
            cache_enabled=True,
            cache_dir="data_cache"
        )
        
        # Initialize data pipeline
        data_pipeline = DataPipeline(data_config)
        market_data = data_pipeline.load_ohlcv_data()
        
        if market_data.empty:
            logger.error("No market data loaded")
            return {}
        
        # Initialize screener
        screener_config = ScreenerConfig()
        screener = UnifiedTechnicalScreener(screener_config)
        
        # Generate signals
        signals_df = screener.scan_universe(market_data)
        
        if signals_df.empty:
            logger.error("No signals generated")
            return {}
        
        logger.info(f"Generated {len(signals_df)} signals")
        
        # Run evaluation
        from core_functionality.evaluation.unified_eval import evaluate_signals
        from core_functionality.evaluation.eval_config import EvaluationConfig
        
        eval_config = EvaluationConfig()
        eval_results = evaluate_signals(signals_df, market_data, eval_config)
        
        if eval_results.empty:
            logger.error("No evaluation results")
            return {}
        
        # Run diagnostics
        diagnostics = self.run_all_diagnostics(signals_df, eval_results, market_data)
        
        return {
            'signals_df': signals_df,
            'eval_results': eval_results,
            'market_data': market_data,
            'diagnostics': diagnostics
        }
    
    def run_all_diagnostics(self, signals_df: pd.DataFrame, eval_results: pd.DataFrame, 
                           market_data: Dict[str, pd.DataFrame]) -> Dict[str, Any]:
        """Run all 6 diagnostic checks."""
        
        logger.info("Running comprehensive diagnostics...")
        
        diagnostics = {}
        
        # A. Same-sample IC consistency
        diagnostics['A_same_sample_ic'] = self.check_same_sample_ic(signals_df, eval_results)
        
        # B. Decile spread sanity
        diagnostics['B_decile_spread'] = self.check_decile_spread_sanity(signals_df, eval_results)
        
        # C. Polarity lock
        diagnostics['C_polarity_lock'] = self.check_polarity_lock(signals_df, eval_results)
        
        # D. Gate attribution
        diagnostics['D_gate_attribution'] = self.check_gate_attribution(signals_df, eval_results)
        
        # E. Robust scaling
        diagnostics['E_robust_scaling'] = self.check_robust_scaling(signals_df)
        
        # F. Execution parity
        diagnostics['F_execution_parity'] = self.check_execution_parity(signals_df, eval_results)
        
        return diagnostics
    
    def check_same_sample_ic(self, signals_df: pd.DataFrame, eval_results: pd.DataFrame) -> Dict[str, Any]:
        """A. Same-sample IC consistency check."""
        
        logger.info("A. Checking same-sample IC consistency...")
        
        try:
            # Merge signals with evaluation results
            merged = signals_df.merge(eval_results, on=['date', 'symbol'], how='inner')
            
            if merged.empty:
                return {'status': 'FAIL', 'reason': 'No merged data'}
            
            # Calculate daily IC for universe vs executed
            def daily_ic(df, score_col, ret_col, mask_col):
                """Calculate daily IC for a subset."""
                if df.empty:
                    return pd.Series(dtype=float)
                
                g = df[df[mask_col]].groupby('date')
                if g.ngroups == 0:
                    return pd.Series(dtype=float)
                
                ic_series = g.apply(
                    lambda x: x[score_col].rank(pct=True).corr(x[ret_col], method='spearman')
                    if len(x) >= 3 else np.nan
                ).dropna()
                
                return ic_series
            
            # Universe IC (all eligible signals)
            universe_ic = daily_ic(merged, 'score', 'ret_h', 'pass_quality_gates')
            
            # Executed IC (signals that actually got traded)
            executed_mask = merged['pass_quality_gates'] & (merged['ret_h'].notna())
            merged['executed'] = executed_mask
            executed_ic = daily_ic(merged, 'score', 'ret_h', 'executed')
            
            # Check consistency
            univ_mean = universe_ic.mean() if not universe_ic.empty else np.nan
            exec_mean = executed_ic.mean() if not executed_ic.empty else np.nan
            
            same_sign = (univ_mean * exec_mean >= 0) if not (np.isnan(univ_mean) or np.isnan(exec_mean)) else True
            
            result = {
                'status': 'PASS' if same_sign else 'FAIL',
                'universe_ic_mean': univ_mean,
                'executed_ic_mean': exec_mean,
                'same_sign': same_sign,
                'universe_ic_days': len(universe_ic),
                'executed_ic_days': len(executed_ic)
            }
            
            if not same_sign:
                result['fix_needed'] = 'Flip score polarity or adjust gate thresholds'
            
            logger.info(f"A. Same-sample IC: {result['status']} (Univ: {univ_mean:.3f}, Exec: {exec_mean:.3f})")
            return result
            
        except Exception as e:
            logger.error(f"A. Same-sample IC check failed: {e}")
            return {'status': 'ERROR', 'error': str(e)}
    
    def check_decile_spread_sanity(self, signals_df: pd.DataFrame, eval_results: pd.DataFrame) -> Dict[str, Any]:
        """B. Decile spread sanity check."""
        
        logger.info("B. Checking decile spread sanity...")
        
        try:
            # Merge signals with evaluation results
            merged = signals_df.merge(eval_results, on=['date', 'symbol'], how='inner')
            
            if merged.empty:
                return {'status': 'FAIL', 'reason': 'No merged data'}
            
            def decile_spread(df, score_col, ret_col):
                """Calculate decile spread."""
                if df.empty:
                    return np.nan
                
                d = df.copy()
                d['q'] = d.groupby('date')[score_col].rank(pct=True)
                
                # Get Q10 and Q1 returns
                q10_returns = d[d['q'] >= 0.9].groupby('date')[ret_col].mean()
                q1_returns = d[d['q'] <= 0.1].groupby('date')[ret_col].mean()
                
                # Calculate spread
                spread = (q10_returns - q1_returns).mean()
                return spread
            
            # Calculate decile spread for eligible signals
            eligible_data = merged[merged['pass_quality_gates']]
            spread = decile_spread(eligible_data, 'score', 'ret_h')
            
            # Check if spread is positive (Q10 > Q1)
            positive_spread = spread > 0 if not np.isnan(spread) else False
            
            result = {
                'status': 'PASS' if positive_spread else 'FAIL',
                'decile_spread': spread,
                'positive_spread': positive_spread,
                'eligible_signals': len(eligible_data)
            }
            
            if not positive_spread:
                result['fix_needed'] = 'Flip score polarity - Q1 outperforming Q10'
            
            logger.info(f"B. Decile spread: {result['status']} (Spread: {spread:.3f})")
            return result
            
        except Exception as e:
            logger.error(f"B. Decile spread check failed: {e}")
            return {'status': 'ERROR', 'error': str(e)}
    
    def check_polarity_lock(self, signals_df: pd.DataFrame, eval_results: pd.DataFrame) -> Dict[str, Any]:
        """C. Polarity lock check."""
        
        logger.info("C. Checking polarity lock...")
        
        try:
            # Merge signals with evaluation results
            merged = signals_df.merge(eval_results, on=['date', 'symbol'], how='inner')
            
            if merged.empty:
                return {'status': 'FAIL', 'reason': 'No merged data'}
            
            # Calculate rolling correlation between score and forward returns
            def rolling_correlation(df, score_col, ret_col, window=20):
                """Calculate rolling correlation."""
                if df.empty:
                    return pd.Series(dtype=float)
                
                df_sorted = df.sort_values('date')
                correlations = []
                
                for i in range(window, len(df_sorted) + 1):
                    window_data = df_sorted.iloc[i-window:i]
                    if len(window_data) >= 10:  # Minimum sample size
                        corr = window_data[score_col].corr(window_data[ret_col], method='spearman')
                        correlations.append(corr)
                    else:
                        correlations.append(np.nan)
                
                return pd.Series(correlations, index=df_sorted.iloc[window-1:].index)
            
            # Calculate rolling correlation
            eligible_data = merged[merged['pass_quality_gates']]
            rolling_corr = rolling_correlation(eligible_data, 'score', 'ret_h')
            
            # Check for consistent polarity
            negative_corr_days = (rolling_corr < -0.1).sum()
            total_days = rolling_corr.notna().sum()
            negative_ratio = negative_corr_days / total_days if total_days > 0 else 0
            
            # Polarity lock: if more than 30% of days show negative correlation, flip is needed
            needs_flip = negative_ratio > 0.3
            
            result = {
                'status': 'PASS' if not needs_flip else 'FAIL',
                'negative_correlation_days': negative_corr_days,
                'total_days': total_days,
                'negative_ratio': negative_ratio,
                'needs_flip': needs_flip,
                'mean_correlation': rolling_corr.mean()
            }
            
            if needs_flip:
                result['fix_needed'] = f'Flip score polarity - {negative_ratio:.1%} days show negative correlation'
            
            logger.info(f"C. Polarity lock: {result['status']} (Neg ratio: {negative_ratio:.1%})")
            return result
            
        except Exception as e:
            logger.error(f"C. Polarity lock check failed: {e}")
            return {'status': 'ERROR', 'error': str(e)}
    
    def check_gate_attribution(self, signals_df: pd.DataFrame, eval_results: pd.DataFrame) -> Dict[str, Any]:
        """D. Gate attribution check."""
        
        logger.info("D. Checking gate attribution...")
        
        try:
            # Merge signals with evaluation results
            merged = signals_df.merge(eval_results, on=['date', 'symbol'], how='inner')
            
            if merged.empty:
                return {'status': 'FAIL', 'reason': 'No merged data'}
            
            # Analyze gate performance
            gate_stats = {}
            
            for gate in ['gate_breakout', 'gate_regime', 'gate_liquidity']:
                if gate in merged.columns:
                    # Calculate returns for signals that pass/fail this gate
                    pass_gate = merged[merged[gate] == True]
                    fail_gate = merged[merged[gate] == False]
                    
                    pass_return = pass_gate['ret_h'].mean() if not pass_gate.empty else np.nan
                    fail_return = fail_gate['ret_h'].mean() if not fail_gate.empty else np.nan
                    
                    gate_stats[gate] = {
                        'pass_return': pass_return,
                        'fail_return': fail_return,
                        'pass_count': len(pass_gate),
                        'fail_count': len(fail_gate),
                        'gate_effect': pass_return - fail_return if not (np.isnan(pass_return) or np.isnan(fail_return)) else np.nan
                    }
            
            # Check for problematic gates
            problematic_gates = []
            for gate, stats in gate_stats.items():
                if stats['gate_effect'] < -0.01:  # Gate is hurting performance by >1%
                    problematic_gates.append(gate)
            
            result = {
                'status': 'PASS' if not problematic_gates else 'FAIL',
                'gate_stats': gate_stats,
                'problematic_gates': problematic_gates
            }
            
            if problematic_gates:
                result['fix_needed'] = f'Tune gates: {problematic_gates}'
            
            logger.info(f"D. Gate attribution: {result['status']} (Problematic: {len(problematic_gates)})")
            return result
            
        except Exception as e:
            logger.error(f"D. Gate attribution check failed: {e}")
            return {'status': 'ERROR', 'error': str(e)}
    
    def check_robust_scaling(self, signals_df: pd.DataFrame) -> Dict[str, Any]:
        """E. Robust scaling check."""
        
        logger.info("E. Checking robust scaling...")
        
        try:
            # Check score distribution consistency across dates
            score_stats_by_date = signals_df.groupby('date')['score'].agg(['mean', 'std', 'min', 'max'])
            
            # Check for extreme variations
            mean_volatility = score_stats_by_date['mean'].std()
            std_volatility = score_stats_by_date['std'].std()
            
            # Robust scaling issues if volatility is too high
            high_mean_vol = mean_volatility > 10.0  # Mean varies by >10 points
            high_std_vol = std_volatility > 5.0     # Std varies by >5 points
            
            scaling_issues = high_mean_vol or high_std_vol
            
            result = {
                'status': 'PASS' if not scaling_issues else 'FAIL',
                'mean_volatility': mean_volatility,
                'std_volatility': std_volatility,
                'high_mean_vol': high_mean_vol,
                'high_std_vol': high_std_vol,
                'scaling_issues': scaling_issues
            }
            
            if scaling_issues:
                result['fix_needed'] = 'Implement robust scaling (rank/quantile normalization)'
            
            logger.info(f"E. Robust scaling: {result['status']} (Mean vol: {mean_volatility:.2f}, Std vol: {std_volatility:.2f})")
            return result
            
        except Exception as e:
            logger.error(f"E. Robust scaling check failed: {e}")
            return {'status': 'ERROR', 'error': str(e)}
    
    def check_execution_parity(self, signals_df: pd.DataFrame, eval_results: pd.DataFrame) -> Dict[str, Any]:
        """F. Execution parity check."""
        
        logger.info("F. Checking execution parity...")
        
        try:
            # Check for consistent date handling
            merged = signals_df.merge(eval_results, on=['date', 'symbol'], how='inner')
            
            if merged.empty:
                return {'status': 'FAIL', 'reason': 'No merged data'}
            
            # Check date consistency
            date_issues = []
            
            # Check for missing dates
            signal_dates = set(signals_df['date'].dt.date)
            eval_dates = set(eval_results['date'].dt.date)
            
            missing_in_eval = signal_dates - eval_dates
            missing_in_signals = eval_dates - signal_dates
            
            if missing_in_eval:
                date_issues.append(f"Missing in eval: {len(missing_in_eval)} dates")
            if missing_in_signals:
                date_issues.append(f"Missing in signals: {len(missing_in_signals)} dates")
            
            # Check for duplicate date-symbol pairs
            signal_dupes = signals_df.groupby(['date', 'symbol']).size()
            eval_dupes = eval_results.groupby(['date', 'symbol']).size()
            
            signal_dupe_count = (signal_dupes > 1).sum()
            eval_dupe_count = (eval_dupes > 1).sum()
            
            if signal_dupe_count > 0:
                date_issues.append(f"Signal duplicates: {signal_dupe_count}")
            if eval_dupe_count > 0:
                date_issues.append(f"Eval duplicates: {eval_dupe_count}")
            
            # Check return distribution consistency
            return_stats = eval_results['ret_h'].describe()
            extreme_returns = (eval_results['ret_h'].abs() > 0.5).sum()  # >50% returns
            
            result = {
                'status': 'PASS' if not date_issues else 'FAIL',
                'date_issues': date_issues,
                'signal_dupe_count': signal_dupe_count,
                'eval_dupe_count': eval_dupe_count,
                'extreme_returns': extreme_returns,
                'return_stats': return_stats.to_dict()
            }
            
            if date_issues:
                result['fix_needed'] = 'Fix date handling and deduplication'
            
            logger.info(f"F. Execution parity: {result['status']} (Issues: {len(date_issues)})")
            return result
            
        except Exception as e:
            logger.error(f"F. Execution parity check failed: {e}")
            return {'status': 'ERROR', 'error': str(e)}
    
    def print_diagnostic_summary(self, diagnostics: Dict[str, Any]):
        """Print comprehensive diagnostic summary."""
        
        logger.info("\n" + "="*80)
        logger.info("DIAGNOSTIC SUMMARY")
        logger.info("="*80)
        
        for check_name, result in diagnostics.items():
            status = result.get('status', 'UNKNOWN')
            logger.info(f"{check_name}: {status}")
            
            if status == 'FAIL':
                fix_needed = result.get('fix_needed', 'No fix specified')
                logger.info(f"  → Fix needed: {fix_needed}")
        
        # Overall assessment
        failed_checks = [name for name, result in diagnostics.items() 
                        if result.get('status') == 'FAIL']
        
        if not failed_checks:
            logger.info("\n✅ ALL CHECKS PASSED - System is ready for optimization")
        else:
            logger.info(f"\n⚠️  {len(failed_checks)} CHECKS FAILED - Fixes needed: {failed_checks}")
        
        logger.info("="*80)


def main():
    """Run diagnostic checks on multiple periods."""
    
    checker = DiagnosticChecker()
    
    # Test periods
    test_periods = [
        ("2021-01-01", "2021-12-31", "2021"),
        ("2022-01-01", "2022-12-31", "2022"),
        ("2023-01-01", "2023-12-31", "2023")
    ]
    
    all_results = {}
    
    for start_date, end_date, period_name in test_periods:
        logger.info(f"\n{'='*60}")
        logger.info(f"RUNNING DIAGNOSTICS FOR {period_name}")
        logger.info(f"{'='*60}")
        
        try:
            result = checker.run_backtest_with_diagnostics(start_date, end_date)
            
            if result and 'diagnostics' in result:
                all_results[period_name] = result['diagnostics']
                checker.print_diagnostic_summary(result['diagnostics'])
            else:
                logger.error(f"Failed to get diagnostics for {period_name}")
                
        except Exception as e:
            logger.error(f"Error running diagnostics for {period_name}: {e}")
    
    # Cross-period analysis
    logger.info(f"\n{'='*80}")
    logger.info("CROSS-PERIOD ANALYSIS")
    logger.info(f"{'='*80}")
    
    for check_name in ['A_same_sample_ic', 'B_decile_spread', 'C_polarity_lock']:
        logger.info(f"\n{check_name}:")
        for period, diagnostics in all_results.items():
            if check_name in diagnostics:
                result = diagnostics[check_name]
                status = result.get('status', 'UNKNOWN')
                logger.info(f"  {period}: {status}")
                
                if check_name == 'A_same_sample_ic':
                    univ_ic = result.get('universe_ic_mean', np.nan)
                    exec_ic = result.get('executed_ic_mean', np.nan)
                    logger.info(f"    Univ IC: {univ_ic:.3f}, Exec IC: {exec_ic:.3f}")
                elif check_name == 'B_decile_spread':
                    spread = result.get('decile_spread', np.nan)
                    logger.info(f"    Spread: {spread:.3f}")
                elif check_name == 'C_polarity_lock':
                    neg_ratio = result.get('negative_ratio', np.nan)
                    logger.info(f"    Neg ratio: {neg_ratio:.1%}")


if __name__ == "__main__":
    main()

