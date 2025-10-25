#!/usr/bin/env python3
"""
Comprehensive Diagnostics Script
================================

This script runs comprehensive diagnostics including:
- Decile monotonicity analysis
- Per-sector attribution analysis  
- Trade archetype analysis
- Signal flow analysis
"""

import argparse
import logging
import sys
import pandas as pd
import numpy as np
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Any, List, Tuple, Optional

# Add project root to path
sys.path.append(str(Path(__file__).parent.parent))

from core_functionality.universe_registry import load_universe, to_provider_symbol
from core_functionality.unified_screener import UnifiedTechnicalScreener, ScreenerConfig
from core_functionality.evaluation.unified_eval import evaluate_signals
from core_functionality.evaluation.metrics import summarize_backtest, fmt, fmt_int
from core_functionality.evaluation.signal_adapter import (
    adapt_screener_result_to_signal_dict, 
    adapt_screener_results_to_signals_df,
    validate_signals_schema,
    validate_signals_contract,
    enrich_signals_with_market_data
)
from core_functionality.evaluation.quality_gates import apply_quality_gates_to_signals
from core_functionality.evaluation.eval_config import EvaluationConfig, EvalParams, BreakoutParams
from core_functionality.data_pipeline import DataPipeline, DataConfig

# Configure logging
logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


def run_decile_monotonicity_analysis(eval_results: pd.DataFrame, 
                                  signals_df: pd.DataFrame,
                                  price_panel: pd.DataFrame) -> Dict[str, Any]:
    """
    Run decile monotonicity analysis to check if higher scores lead to better returns.
    
    Args:
        eval_results: DataFrame with evaluation results
        signals_df: DataFrame with signals
        price_panel: DataFrame with price data
        
    Returns:
        Dictionary with decile analysis results
    """
    logger.info("Running decile monotonicity analysis...")
    
    try:
        # Filter to BUY signals that passed gates
        buy_signals = signals_df[
            (signals_df['rec_type'] == 'BUY') & 
            (signals_df.get('passed_gates', False))
        ].copy()
        
        if buy_signals.empty:
            logger.warning("No BUY signals found for decile analysis")
            return {"error": "No BUY signals found"}
        
        # Calculate forward returns for each signal
        buy_signals['forward_return'] = np.nan
        
        for idx, row in buy_signals.iterrows():
            symbol = row['symbol']
            signal_date = row['date']
            
            if symbol in price_panel.columns:
                # Find the signal date in price panel
                price_dates = price_panel.index
                if signal_date in price_dates:
                    signal_idx = price_dates.get_loc(signal_date)
                    if signal_idx < len(price_dates) - 1:  # Ensure we have next day
                        next_date = price_dates[signal_idx + 1]
                        current_price = price_panel.loc[signal_date, symbol]
                        next_price = price_panel.loc[next_date, symbol]
                        
                        if not pd.isna(current_price) and not pd.isna(next_price) and current_price > 0:
                            buy_signals.loc[idx, 'forward_return'] = (next_price / current_price) - 1
        
        # Remove signals with missing forward returns
        valid_signals = buy_signals.dropna(subset=['forward_return'])
        
        if len(valid_signals) < 10:
            logger.warning(f"Only {len(valid_signals)} valid signals for decile analysis")
            return {"error": f"Insufficient valid signals: {len(valid_signals)}"}
        
        # Create deciles based on score
        valid_signals['decile'] = pd.qcut(
            valid_signals['score'], 
            q=10, 
            labels=range(1, 11), 
            duplicates='drop'
        )
        
        # Calculate decile statistics
        decile_stats = []
        for decile in sorted(valid_signals['decile'].dropna().unique()):
            decile_data = valid_signals[valid_signals['decile'] == decile]
            stats = {
                'decile': int(decile),
                'count': len(decile_data),
                'mean_score': decile_data['score'].mean(),
                'mean_return': decile_data['forward_return'].mean(),
                'std_return': decile_data['forward_return'].std(),
                'hit_rate': (decile_data['forward_return'] > 0).mean(),
                'median_return': decile_data['forward_return'].median()
            }
            decile_stats.append(stats)
        
        decile_df = pd.DataFrame(decile_stats)
        
        # Calculate monotonicity metrics
        returns_by_decile = decile_df['mean_return'].values
        monotonicity_score = np.corrcoef(range(len(returns_by_decile)), returns_by_decile)[0, 1]
        
        # Q10-Q1 spread
        q10_q1_spread = decile_df[decile_df['decile'] == 10]['mean_return'].iloc[0] - \
                       decile_df[decile_df['decile'] == 1]['mean_return'].iloc[0]
        
        results = {
            'decile_stats': decile_df,
            'monotonicity_score': monotonicity_score,
            'q10_q1_spread': q10_q1_spread,
            'total_signals': len(valid_signals),
            'decile_counts': decile_df['count'].tolist()
        }
        
        logger.info(f"Decile monotonicity analysis completed:")
        logger.info(f"  Monotonicity score: {monotonicity_score:.3f}")
        logger.info(f"  Q10-Q1 spread: {q10_q1_spread:.3f}")
        logger.info(f"  Total signals: {len(valid_signals)}")
        
        return results
        
    except Exception as e:
        logger.error(f"Decile monotonicity analysis failed: {e}")
        return {"error": str(e)}


def run_per_sector_attribution_analysis(signals_df: pd.DataFrame,
                                       eval_results: pd.DataFrame) -> Dict[str, Any]:
    """
    Run per-sector attribution analysis to identify sector-specific performance.
    
    Args:
        signals_df: DataFrame with signals
        eval_results: DataFrame with evaluation results
        
    Returns:
        Dictionary with sector attribution results
    """
    logger.info("Running per-sector attribution analysis...")
    
    try:
        # Load sector mapping
        from core_functionality.sector_mapping import NSESectorMapping
        
        sector_mapper = NSESectorMapping()
        sector_map = sector_mapper.get_sector_mapping()
        
        # Add sector information to signals
        signals_with_sector = signals_df.copy()
        signals_with_sector['sector'] = signals_with_sector['symbol'].map(sector_map)
        signals_with_sector['sector'] = signals_with_sector['sector'].fillna('Unknown')
        
        # Filter to BUY signals that passed gates
        buy_signals = signals_with_sector[
            (signals_with_sector['rec_type'] == 'BUY') & 
            (signals_with_sector.get('passed_gates', False))
        ].copy()
        
        if buy_signals.empty:
            logger.warning("No BUY signals found for sector analysis")
            return {"error": "No BUY signals found"}
        
        # Calculate sector statistics
        sector_stats = []
        for sector in buy_signals['sector'].unique():
            sector_data = buy_signals[buy_signals['sector'] == sector]
            
            # Calculate hit rate from eval_results if available
            sector_symbols = sector_data['symbol'].unique()
            sector_eval = eval_results[eval_results['symbol'].isin(sector_symbols)]
            
            hit_rate = sector_eval['hit'].mean() if not sector_eval.empty else np.nan
            hit_count = sector_eval['hit'].sum() if not sector_eval.empty else 0
            total_count = len(sector_eval) if not sector_eval.empty else 0
            
            stats = {
                'sector': sector,
                'signal_count': len(sector_data),
                'unique_symbols': len(sector_symbols),
                'mean_score': sector_data['score'].mean(),
                'std_score': sector_data['score'].std(),
                'hit_rate': hit_rate,
                'hit_count': hit_count,
                'total_evaluations': total_count,
                'avg_breakout_score': sector_data.get('breakout_up_score', pd.Series()).mean(),
                'avg_volume_multiple': sector_data.get('volume_multiple', pd.Series()).mean()
            }
            sector_stats.append(stats)
        
        sector_df = pd.DataFrame(sector_stats)
        sector_df = sector_df.sort_values('signal_count', ascending=False)
        
        # Calculate sector performance metrics
        total_signals = len(buy_signals)
        sector_concentration = sector_df['signal_count'].sum()
        
        results = {
            'sector_stats': sector_df,
            'total_signals': total_signals,
            'sector_concentration': sector_concentration,
            'top_sector': sector_df.iloc[0]['sector'] if not sector_df.empty else None,
            'top_sector_pct': (sector_df.iloc[0]['signal_count'] / total_signals * 100) if not sector_df.empty else 0
        }
        
        logger.info(f"Per-sector attribution analysis completed:")
        logger.info(f"  Total signals: {total_signals}")
        logger.info(f"  Top sector: {results['top_sector']} ({results['top_sector_pct']:.1f}%)")
        logger.info(f"  Sectors analyzed: {len(sector_df)}")
        
        return results
        
    except Exception as e:
        logger.error(f"Per-sector attribution analysis failed: {e}")
        return {"error": str(e)}


def run_trade_archetype_analysis(signals_df: pd.DataFrame,
                               eval_results: pd.DataFrame,
                               price_panel: pd.DataFrame) -> Dict[str, Any]:
    """
    Run trade archetype analysis to identify patterns in winners vs losers.
    
    Args:
        signals_df: DataFrame with signals
        eval_results: DataFrame with evaluation results
        price_panel: DataFrame with price data
        
    Returns:
        Dictionary with trade archetype results
    """
    logger.info("Running trade archetype analysis...")
    
    try:
        # Merge signals with evaluation results
        merged_data = signals_df.merge(
            eval_results[['symbol', 'date', 'hit', 'forward_return']], 
            on=['symbol', 'date'], 
            how='inner'
        )
        
        # Filter to BUY signals that passed gates
        buy_signals = merged_data[
            (merged_data['rec_type'] == 'BUY') & 
            (merged_data.get('passed_gates', False))
        ].copy()
        
        if buy_signals.empty:
            logger.warning("No BUY signals found for archetype analysis")
            return {"error": "No BUY signals found"}
        
        # Define archetype features
        archetype_features = [
            'breakout_up_score',
            'volume_multiple', 
            'regime_strength',
            'score'
        ]
        
        # Calculate archetype statistics for winners vs losers
        winners = buy_signals[buy_signals['hit'] == True]
        losers = buy_signals[buy_signals['hit'] == False]
        
        archetype_stats = []
        
        for feature in archetype_features:
            if feature in buy_signals.columns:
                winner_stats = {
                    'feature': feature,
                    'group': 'winners',
                    'count': len(winners),
                    'mean': winners[feature].mean(),
                    'std': winners[feature].std(),
                    'median': winners[feature].median(),
                    'q25': winners[feature].quantile(0.25),
                    'q75': winners[feature].quantile(0.75)
                }
                archetype_stats.append(winner_stats)
                
                loser_stats = {
                    'feature': feature,
                    'group': 'losers', 
                    'count': len(losers),
                    'mean': losers[feature].mean(),
                    'std': losers[feature].std(),
                    'median': losers[feature].median(),
                    'q25': losers[feature].quantile(0.25),
                    'q75': losers[feature].quantile(0.75)
                }
                archetype_stats.append(loser_stats)
        
        archetype_df = pd.DataFrame(archetype_stats)
        
        # Calculate feature importance (difference between winners and losers)
        feature_importance = []
        for feature in archetype_features:
            if feature in buy_signals.columns:
                winner_mean = winners[feature].mean()
                loser_mean = losers[feature].mean()
                difference = winner_mean - loser_mean
                
                # Statistical significance test (simplified)
                winner_std = winners[feature].std()
                loser_std = losers[feature].std()
                pooled_std = np.sqrt((winner_std**2 + loser_std**2) / 2)
                t_stat = difference / pooled_std if pooled_std > 0 else 0
                
                feature_importance.append({
                    'feature': feature,
                    'winner_mean': winner_mean,
                    'loser_mean': loser_mean,
                    'difference': difference,
                    't_stat': t_stat,
                    'importance': abs(difference)
                })
        
        importance_df = pd.DataFrame(feature_importance)
        importance_df = importance_df.sort_values('importance', ascending=False)
        
        results = {
            'archetype_stats': archetype_df,
            'feature_importance': importance_df,
            'total_trades': len(buy_signals),
            'winners': len(winners),
            'losers': len(losers),
            'win_rate': len(winners) / len(buy_signals) if len(buy_signals) > 0 else 0
        }
        
        logger.info(f"Trade archetype analysis completed:")
        logger.info(f"  Total trades: {len(buy_signals)}")
        logger.info(f"  Win rate: {results['win_rate']:.1%}")
        logger.info(f"  Top distinguishing feature: {importance_df.iloc[0]['feature'] if not importance_df.empty else 'N/A'}")
        
        return results
        
    except Exception as e:
        logger.error(f"Trade archetype analysis failed: {e}")
        return {"error": str(e)}


def run_signal_flow_analysis(signals_df: pd.DataFrame) -> Dict[str, Any]:
    """
    Run signal flow analysis to understand signal generation patterns.
    
    Args:
        signals_df: DataFrame with signals
        
    Returns:
        Dictionary with signal flow results
    """
    logger.info("Running signal flow analysis...")
    
    try:
        # Daily signal counts
        daily_counts = signals_df.groupby('date').size()
        
        # Signal type breakdown
        signal_type_counts = signals_df['rec_type'].value_counts()
        
        # Gate pass rates
        gate_stats = {}
        if 'passed_gates' in signals_df.columns:
            gate_stats['pass_rate'] = signals_df['passed_gates'].mean()
            gate_stats['total_signals'] = len(signals_df)
            gate_stats['passed_signals'] = signals_df['passed_gates'].sum()
        
        # Score distribution
        score_stats = {
            'mean': signals_df['score'].mean(),
            'std': signals_df['score'].std(),
            'min': signals_df['score'].min(),
            'max': signals_df['score'].max(),
            'median': signals_df['score'].median()
        }
        
        # Breakout score analysis
        breakout_stats = {}
        if 'breakout_up_score' in signals_df.columns:
            breakout_stats = {
                'mean': signals_df['breakout_up_score'].mean(),
                'std': signals_df['breakout_up_score'].std(),
                'min': signals_df['breakout_up_score'].min(),
                'max': signals_df['breakout_up_score'].max(),
                'median': signals_df['breakout_up_score'].median()
            }
        
        # Volume analysis
        volume_stats = {}
        if 'volume_multiple' in signals_df.columns:
            volume_stats = {
                'mean': signals_df['volume_multiple'].mean(),
                'std': signals_df['volume_multiple'].std(),
                'min': signals_df['volume_multiple'].min(),
                'max': signals_df['volume_multiple'].max(),
                'median': signals_df['volume_multiple'].median()
            }
        
        results = {
            'daily_counts': daily_counts,
            'signal_type_counts': signal_type_counts,
            'gate_stats': gate_stats,
            'score_stats': score_stats,
            'breakout_stats': breakout_stats,
            'volume_stats': volume_stats,
            'date_range': {
                'start': signals_df['date'].min(),
                'end': signals_df['date'].max(),
                'days': len(daily_counts)
            }
        }
        
        logger.info(f"Signal flow analysis completed:")
        logger.info(f"  Date range: {results['date_range']['start']} to {results['date_range']['end']}")
        logger.info(f"  Total days: {results['date_range']['days']}")
        logger.info(f"  Gate pass rate: {gate_stats.get('pass_rate', 0):.1%}")
        
        return results
        
    except Exception as e:
        logger.error(f"Signal flow analysis failed: {e}")
        return {"error": str(e)}


def main():
    """Main function to run comprehensive diagnostics."""
    parser = argparse.ArgumentParser(description="Run comprehensive diagnostics")
    parser.add_argument("--universe", default="nifty50", help="Universe to analyze")
    parser.add_argument("--start-date", default="2024-01-01", help="Start date")
    parser.add_argument("--end-date", default="2024-12-31", help="End date")
    parser.add_argument("--max-symbols", type=int, default=50, help="Maximum symbols to analyze")
    parser.add_argument("--output-dir", default="results", help="Output directory")
    
    args = parser.parse_args()
    
    # Create output directory
    output_dir = Path(args.output_dir)
    output_dir.mkdir(exist_ok=True)
    
    logger.info("Starting comprehensive diagnostics...")
    logger.info(f"Universe: {args.universe}")
    logger.info(f"Date range: {args.start_date} to {args.end_date}")
    logger.info(f"Max symbols: {args.max_symbols}")
    
    try:
        # Load universe
        symbols = load_universe(args.universe)
        if args.max_symbols:
            symbols = symbols[:args.max_symbols]
        
        logger.info(f"Loaded {len(symbols)} symbols")
        
        # Load data
        data_config = DataConfig(
            symbols=symbols,
            start_date=args.start_date,
            end_date=args.end_date
        )
        
        data_pipeline = DataPipeline(data_config)
        price_data = data_pipeline.load_ohlcv_data()
        
        logger.info(f"Loaded price data: {price_data.shape}")
        
        # Generate signals
        screener_config = ScreenerConfig()
        screener = UnifiedTechnicalScreener(screener_config)
        
        signals = []
        for symbol in symbols:
            if symbol in price_data.columns:
                symbol_data = price_data[[symbol]].dropna()
                if len(symbol_data) > 50:  # Minimum data requirement
                    result = screener.screen(symbol, symbol_data)
                    if result and result.get('signals'):
                        signals.extend(result['signals'])
        
        if not signals:
            logger.error("No signals generated")
            return
        
        # Convert to DataFrame
        signals_df = pd.DataFrame(signals)
        logger.info(f"Generated {len(signals_df)} signals")
        
        # Apply quality gates
        quality_gate_config = {
            "breakout": {
                "min_score": 0.55,
                "volume_threshold": 1.0  # Lowered for more signals
            },
            "regime": {
                "min_strength": 0.3
            },
            "liquidity": {
                "min_price": 10.0,
                "max_atr_pct": 0.05
            },
            "market_trend": {
                "enabled": True,
                "use_index_trend": True,
                "breadth_threshold": 0.6
            }
        }
        
        signals_with_gates = apply_quality_gates_to_signals(signals_df, quality_gate_config)
        logger.info(f"After quality gates: {len(signals_with_gates)} signals")
        
        # Evaluate signals
        eval_config = EvaluationConfig(
            eval=EvalParams(horizons=[1], cost_bps=5.0),
            debug_mode=True,
            breakout=BreakoutParams(min_hit_score=0.55, min_hit_score_long=0.80)
        )
        
        eval_results = evaluate_signals(signals_with_gates, eval_config)
        logger.info(f"Evaluation completed: {len(eval_results)} results")
        
        # Run diagnostics
        logger.info("=" * 60)
        logger.info("RUNNING COMPREHENSIVE DIAGNOSTICS")
        logger.info("=" * 60)
        
        # 1. Decile monotonicity analysis
        decile_results = run_decile_monotonicity_analysis(eval_results, signals_with_gates, price_data)
        
        # 2. Per-sector attribution analysis
        sector_results = run_per_sector_attribution_analysis(signals_with_gates, eval_results)
        
        # 3. Trade archetype analysis
        archetype_results = run_trade_archetype_analysis(signals_with_gates, eval_results, price_data)
        
        # 4. Signal flow analysis
        flow_results = run_signal_flow_analysis(signals_with_gates)
        
        # Save results
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        
        # Save decile results
        if 'decile_stats' in decile_results:
            decile_results['decile_stats'].to_csv(
                output_dir / f"decile_analysis_{timestamp}.csv", index=False
            )
        
        # Save sector results
        if 'sector_stats' in sector_results:
            sector_results['sector_stats'].to_csv(
                output_dir / f"sector_analysis_{timestamp}.csv", index=False
            )
        
        # Save archetype results
        if 'feature_importance' in archetype_results:
            archetype_results['feature_importance'].to_csv(
                output_dir / f"archetype_analysis_{timestamp}.csv", index=False
            )
        
        # Print summary
        logger.info("=" * 60)
        logger.info("DIAGNOSTICS SUMMARY")
        logger.info("=" * 60)
        
        if 'monotonicity_score' in decile_results:
            logger.info(f"Decile Monotonicity Score: {decile_results['monotonicity_score']:.3f}")
            logger.info(f"Q10-Q1 Spread: {decile_results['q10_q1_spread']:.3f}")
        
        if 'top_sector' in sector_results:
            logger.info(f"Top Sector: {sector_results['top_sector']} ({sector_results['top_sector_pct']:.1f}%)")
        
        if 'win_rate' in archetype_results:
            logger.info(f"Win Rate: {archetype_results['win_rate']:.1%}")
            if 'feature_importance' in archetype_results and not archetype_results['feature_importance'].empty:
                top_feature = archetype_results['feature_importance'].iloc[0]
                logger.info(f"Top Distinguishing Feature: {top_feature['feature']} (diff: {top_feature['difference']:.3f})")
        
        if 'gate_stats' in flow_results:
            logger.info(f"Gate Pass Rate: {flow_results['gate_stats'].get('pass_rate', 0):.1%}")
        
        logger.info("=" * 60)
        logger.info("Diagnostics completed successfully!")
        
    except Exception as e:
        logger.error(f"Diagnostics failed: {e}")
        raise


if __name__ == "__main__":
    main()
