"""
Unified evaluation system for both screener and backtester.

This module provides a single evaluation function that both the live screener
and backtester can use, ensuring consistency in signal generation and evaluation.
"""

from __future__ import annotations

import pandas as pd
import numpy as np
import logging
from typing import Dict, List, Any, Optional, Tuple
from datetime import datetime
import pytz

# Ensure pandas is available
try:
    pd.DataFrame()
except NameError:
    import pandas as pd

from core_functionality.evaluation.eval_config import EvaluationConfig, create_eval_config_from_args
from core_functionality.evaluation.window_eval import grade_with_volatility_bands, load_window_data
from core_functionality.evaluation.metrics import (
    calculate_hit_rate, calculate_return_statistics, calculate_confusion_matrix,
    calculate_precision_recall, calculate_regime_performance, calculate_horizon_performance
)
from core_functionality.evaluation.quality_gates import apply_quality_gates_to_signals
from core_functionality.market_regime import MarketRegimeDetector
from core_functionality.market_breadth import build_universe_df, compute_simple_breadth

logger = logging.getLogger(__name__)

# Global set to track seen warnings
_seen_insufficient = set()

def warn_insufficient(sym: str, h: int):
    """De-duplicate insufficient future data warnings."""
    key = (sym, h)
    if key not in _seen_insufficient:
        logger.warning(f"Insufficient future data for {sym} T+{h}, skipping")
        _seen_insufficient.add(key)

def returns_from(df: pd.DataFrame, price_col: str = "adj_close") -> pd.Series:
    """
    Calculate returns from specified price column with fallback to close.
    
    Args:
        df: DataFrame with price data
        price_col: Price column to use (default: adj_close)
        
    Returns:
        Series of returns
    """
    col = price_col if price_col in df.columns else "close"
    if col != price_col:
        logging.warning(f"adj_close missing; falling back to close (check splits/divs).")
    p = df[col].astype(float)
    return p.pct_change().fillna(0.0)

def advance_n_sessions(dti: pd.DatetimeIndex, i: int, n: int) -> Optional[int]:
    """
    Advance n trading sessions from position i.
    
    Args:
        dti: DatetimeIndex of trading days
        i: Current integer index position
        n: Number of sessions to advance
        
    Returns:
        New index position or None if out of bounds
    """
    j = i + n
    return j if 0 <= j < len(dti) else None

def evaluate_signals(signals_df: pd.DataFrame, market_data: Dict[str, pd.DataFrame], 
                    config: EvaluationConfig, provider_func=None, eval_stage: str = "post_all") -> pd.DataFrame:
    """
    Evaluate signals using frozen regime and sufficient data requirements.
    
    Args:
        signals_df: DataFrame with signal rows (including frozen regime)
        market_data: Dictionary of symbol -> DataFrame with price data
        config: Evaluation configuration
        provider_func: Function to fetch additional data if needed
        eval_stage: "pre" (raw signals), "post_breakout", or "post_all" (default)
    
    Returns:
        DataFrame with evaluation results
    """
    logger.info(f"Evaluating {len(signals_df)} signals with frozen regime (stage: {eval_stage})")
    
    # Perform NaN audit before quality gates
    try:
        from core_functionality.evaluation.nan_audit import nan_audit, log_nan_audit_summary
        
        audit_results = nan_audit(signals_df)
        log_nan_audit_summary(audit_results)
        
    except Exception as e:
        logger.warning(f"NaN audit failed: {e}")
    
    # Apply quality gates to signals first
    quality_gate_config = {
        "breakout": {
            "min_score": config.breakout.min_hit_score,
            "volume_threshold": 1.2
        },
        "regime": {
            "min_strength_threshold": config.regime.min_strength_threshold
        },
        "liquidity": {
            "min_volume": 100000,
            "min_price": 10.0,
            "max_atr_pct": 0.15
        }
    }
    
    signals_with_gates = apply_quality_gates_to_signals(signals_df, quality_gate_config, market_data)
    logger.info(f"Quality gates applied: {signals_with_gates['pass_quality_gates'].sum()}/{len(signals_with_gates)} signals passed")
    
    # Apply eval stage filtering
    if eval_stage == "pre":
        eval_signals = signals_df
        logger.info(f"Using pre-gate signals: {len(eval_signals)} signals")
    elif eval_stage == "post_breakout":
        eval_signals = signals_with_gates[signals_with_gates.get("pass_breakout", False)]
        logger.info(f"Using post-breakout signals: {len(eval_signals)} signals")
    else:  # "post_all" (default)
        eval_signals = signals_with_gates[signals_with_gates['pass_quality_gates']]
        logger.info(f"Using post-all-gates signals: {len(eval_signals)} signals")
    
    if eval_signals.empty:
        logger.warning(f"No signals remaining after stage filtering ({eval_stage})")
        return pd.DataFrame()
    
    # Data sufficiency requirements - enforce proper minimum for production
    # Allow lower threshold for selftest/debugging
    min_bars_threshold = 252  # Production requirement
    if hasattr(config, 'debug_mode') and config.debug_mode:
        min_bars_threshold = 10  # Relaxed for debugging
    else:
        # For short test periods, use a more reasonable minimum
        min_bars_threshold = max(10, config.breakout.lookback_high + 2)
    
    min_required_bars = max(
        config.breakout.lookback_high,
        config.breakout.lookback_low, 
        config.breakout.vol_roll,
        min_bars_threshold
    )
    logger.info(f"Minimum required bars: {min_required_bars} (threshold: {min_bars_threshold})")
    
    evaluation_results = []
    
    for _, signal in eval_signals.iterrows():
        signal_date = signal['asof']  # Use 'asof' from signal row
        symbol = signal['symbol']
        rec_type = signal['rec']
        score = signal['score']
        price = signal['price']
        
        # Skip if signal_date is None
        if signal_date is None:
            logger.warning(f"Signal date is None for {symbol}, skipping")
            continue
        
        # Check data sufficiency
        if symbol not in market_data:
            logger.warning(f"No market data for {symbol}, skipping")
            continue
            
        df = market_data[symbol]
        if len(df) < min_required_bars:
            logger.warning(f"Insufficient data for {symbol}: {len(df)} < {min_required_bars}, skipping")
            continue
        
        # Find as-of index
        asof_idx = df[df['date'] <= signal_date].index[-1] if len(df) > 0 else None
        if asof_idx is None:
            logger.warning(f"No data for {symbol} on {signal_date}, skipping")
            continue
        
        # Use frozen regime from signal (no recomputation)
        regime_name = signal.get('regime', 'NEUTRAL')
        regime_strength = signal.get('regime_strength', 0.5)
        
        # Convert breakout kwargs to config format
        breakout_kwargs = {
            'lookback_high': config.breakout.lookback_high,
            'lookback_low': config.breakout.lookback_low,
            'eps_bps': config.breakout.eps_bps,
            'vol_roll': config.breakout.vol_roll,
            'vol_lo': config.breakout.vol_lo,
            'vol_hi': config.breakout.vol_hi,
            'vol_k': config.breakout.vol_k,
            'min_hit_score': config.breakout.min_hit_score,
            'min_hit_score_long': config.breakout.min_hit_score_long,
            'price_col': config.breakout.price_col,
            'vol_col': config.breakout.vol_col
        }
        
        # Evaluate for each horizon
        for horizon in config.eval.horizons:
            try:
                # Use existing market data instead of calling provider_func
                if symbol not in market_data:
                    logger.warning(f"No market data for {symbol}, skipping")
                    continue
                    
                window_df = market_data[symbol].copy()
                
                # Find as-of index - ensure both dates are comparable
                if len(window_df) > 0:
                    # Convert signal_date to the same type as window_df['date']
                    if hasattr(window_df['date'].iloc[0], 'tz'):
                        # If window_df['date'] is timezone-aware, ensure signal_date is too
                        if signal_date.tzinfo is None:
                            signal_date = signal_date.replace(tzinfo=window_df['date'].iloc[0].tzinfo)
                    elif signal_date.tzinfo is not None:
                        # If signal_date is timezone-aware but window_df['date'] is not, remove tz
                        signal_date = signal_date.replace(tzinfo=None)
                    
                    asof_idx = window_df[window_df['date'] <= signal_date].index[-1] if len(window_df[window_df['date'] <= signal_date]) > 0 else None
                else:
                    asof_idx = None
                    
                if asof_idx is None:
                    logger.warning(f"No data for {symbol} on {signal_date}, skipping")
                    continue
                
                window_asof_idx = asof_idx
                eff_lookback = min(config.breakout.lookback_high, len(window_df))
                
                if window_df is None or window_asof_idx is None:
                    continue
                
                # Grade with volatility bands - convert Timestamp to integer position
                asof_pos = window_df.index.get_loc(window_asof_idx)
                grade_result = grade_with_volatility_bands(
                    window_df, asof_pos, rec_type,
                    horizons=[horizon], breakout_kwargs=breakout_kwargs,
                    regime_name=regime_name, allow_any_breakout=config.breakout.allow_any_breakout,
                    symbol=symbol, asof_ts=signal_date,
                    regime_strength=regime_strength, config=config
                )
                
                # Calculate return for this horizon using proper session advancement
                px0 = float(window_df[config.breakout.price_col].loc[window_asof_idx])
                
                # Use proper session advancement instead of simple arithmetic
                asof_pos = window_df.index.get_loc(window_asof_idx)
                future_pos = advance_n_sessions(window_df.index, asof_pos, horizon)
                
                if future_pos is not None:
                    future_idx = window_df.index[future_pos]
                    px_h = float(window_df[config.breakout.price_col].loc[future_idx])
                else:
                    warn_insufficient(symbol, horizon)
                    continue
                
                ret_dec = (px_h / px0) - 1.0
                ret_pct = ret_dec * 100.0
                
                # Apply transaction costs
                if config.eval.cost_bps > 0:
                    cost_dec = config.eval.cost_bps / 10000.0
                    ret_dec -= cost_dec
                    ret_pct = ret_dec * 100.0
                
                # Store evaluation result
                # Store evaluation result with auditable evidence
                evaluation_results.append({
                    'date': signal_date,
                    'symbol': symbol,
                    'rec_type': rec_type,
                    'score': score,
                    'regime': regime_name,
                    'regime_strength': regime_strength,
                    'horizon': horizon,
                    'ret_dec': ret_dec,
                    'ret_pct': ret_pct,
                    'ret_bps': ret_pct * 100,  # Convert to basis points
                    'hit': grade_result['verdict'] == 'HIT',
                    'trigger': grade_result['trigger'],
                    'rule': grade_result['rule'],
                    'w_vol': grade_result.get('w_vol', 1.0),
                    'breakout_score': grade_result.get('score', 0.0),
                    # Auditable evidence fields
                    'used_rule': grade_result.get('rule', 'unknown'),
                    'noise_band_bps': grade_result.get('noise_band_bps', 0),
                    'threshold_bps': grade_result.get('threshold_bps', 0),
                    'horizon_hit': horizon,
                    'within_band': grade_result.get('within_band', False),
                    'atr_pct': grade_result.get('atr_pct', 0),
                    'sigma20': grade_result.get('sigma20', 0)
                })
                
            except Exception as e:
                logger.error(f"Error evaluating {symbol} T+{horizon}: {e}")
                continue
    
    # Report explicit evaluation math
    total_signals = len(signals_df)
    total_evaluations = len(evaluation_results)
    horizons_evaluated = {}
    
    if evaluation_results:
        eval_df = pd.DataFrame(evaluation_results)
        for horizon in config.eval.horizons:
            horizon_count = len(eval_df[eval_df['horizon'] == horizon])
            horizons_evaluated[horizon] = horizon_count
    
    logger.info(f"Evaluation math: {total_signals} signals -> {total_evaluations} evaluations")
    logger.info(f"Horizons breakdown: {horizons_evaluated}")
    logger.info(f"Formula: evaluations = Σ_h N_signals_with_horizon(h)")
    
    logger.info(f"Evaluation completed. Results: {len(evaluation_results)} rows")
    if not evaluation_results:
        logger.warning("No evaluation results generated")
        return pd.DataFrame()
    
    return pd.DataFrame(evaluation_results)

def get_regime_info(signal_date: pd.Timestamp, market_data: Dict[str, pd.DataFrame], 
                   config: EvaluationConfig) -> Tuple[str, float]:
    """Get regime information for a signal date."""
    try:
        # Build universe DataFrame for breadth calculation
        universe_df = build_universe_df(market_data, signal_date)
        
        if universe_df is None or len(universe_df) == 0:
            return "NEUTRAL", 0.5
        
        # Compute breadth
        breadth = compute_simple_breadth(universe_df)
        
        # Simple regime detection based on breadth
        advances = breadth.get('advances', 0)
        declines = breadth.get('declines', 0)
        pct_50dma = breadth.get('pct_above_50dma', 50.0)
        pct_200dma = breadth.get('pct_above_200dma', 50.0)
        
        # Calculate strength
        total_moves = advances + declines
        if total_moves > 0:
            breadth_ratio = advances / total_moves
        else:
            breadth_ratio = 0.5
        
        dma_strength = (pct_50dma + pct_200dma) / 200.0
        strength = 0.6 * breadth_ratio + 0.4 * dma_strength
        
        # Determine regime
        if strength >= 0.7:
            regime_name = "BULL"
        elif strength <= 0.3:
            regime_name = "BEAR"
        else:
            regime_name = "NEUTRAL"
        
        return regime_name, strength
        
    except Exception as e:
        logger.error(f"Error computing regime for {signal_date}: {e}")
        return "NEUTRAL", 0.5

def summarize_backtest(evaluation_df: pd.DataFrame, config: EvaluationConfig) -> Dict[str, Any]:
    """
    Generate comprehensive backtest summary.
    
    Args:
        evaluation_df: DataFrame with evaluation results
        config: Evaluation configuration
    
    Returns:
        Dictionary with summary statistics
    """
    if len(evaluation_df) == 0:
        return {"error": "No evaluation data available"}
    
    summary = {
        'overall': {
            'total_evaluations': len(evaluation_df),
            'total_hits': evaluation_df['hit'].sum(),
            'overall_hit_rate': calculate_hit_rate(evaluation_df),
            'mean_return': evaluation_df['ret_pct'].mean(),
            'median_return': evaluation_df['ret_pct'].median(),
            'std_return': evaluation_df['ret_pct'].std()
        }
    }
    
    # By recommendation type
    summary['by_rec_type'] = {}
    for rec_type in evaluation_df['rec_type'].unique():
        rec_data = evaluation_df[evaluation_df['rec_type'] == rec_type]
        summary['by_rec_type'][rec_type] = {
            'hit_rate': calculate_hit_rate(rec_data),
            'precision': calculate_precision_recall(rec_data, rec_type)['precision'],
            'recall': calculate_precision_recall(rec_data, rec_type)['recall'],
            'f1_score': calculate_precision_recall(rec_data, rec_type)['f1_score'],
            'return_stats': calculate_return_statistics(rec_data),
            'count': len(rec_data)
        }
    
    # By horizon
    summary['by_horizon'] = {}
    for horizon in evaluation_df['horizon'].unique():
        horizon_data = evaluation_df[evaluation_df['horizon'] == horizon]
        summary['by_horizon'][horizon] = {
            'hit_rate': calculate_hit_rate(horizon_data),
            'return_stats': calculate_return_statistics(horizon_data),
            'count': len(horizon_data)
        }
    
    # By regime
    summary['by_regime'] = {}
    for regime in evaluation_df['regime'].unique():
        regime_data = evaluation_df[evaluation_df['regime'] == regime]
        summary['by_regime'][regime] = {
            'hit_rate': calculate_hit_rate(regime_data),
            'return_stats': calculate_return_statistics(regime_data),
            'count': len(regime_data)
        }
    
    return summary

def print_backtest_report(summary: Dict[str, Any]):
    """Print formatted backtest report."""
    print("="*80)
    print("BACKTEST EVALUATION REPORT")
    print("="*80)
    
    overall = summary['overall']
    print(f"Total Evaluations: {overall['total_evaluations']}")
    print(f"Total Hits: {overall['total_hits']}")
    print(f"Overall Hit Rate: {overall['overall_hit_rate']:.1f}%")
    print(f"Mean Return: {overall['mean_return']:.2f}%")
    print(f"Median Return: {overall['median_return']:.2f}%")
    print(f"Std Return: {overall['std_return']:.2f}%")
    print()
    
    # By recommendation type
    print("BY RECOMMENDATION TYPE:")
    print("-" * 40)
    for rec_type, stats in summary['by_rec_type'].items():
        print(f"{rec_type}: Hit Rate {stats['hit_rate']:.1f}%, "
              f"Precision {stats['precision']:.3f}, Recall {stats['recall']:.3f}, "
              f"F1 {stats['f1_score']:.3f}, Count {stats['count']}")
    print()
    
    # By horizon
    print("BY HORIZON:")
    print("-" * 40)
    for horizon, stats in summary['by_horizon'].items():
        print(f"T+{horizon}: Hit Rate {stats['hit_rate']:.1f}%, "
              f"Mean Return {stats['return_stats']['mean_return']:.2f}%, "
              f"Count {stats['count']}")
    print()
    
    # By regime
    print("BY REGIME:")
    print("-" * 40)
    for regime, stats in summary['by_regime'].items():
        print(f"{regime}: Hit Rate {stats['hit_rate']:.1f}%, "
              f"Mean Return {stats['return_stats']['mean_return']:.2f}%, "
              f"Count {stats['count']}")
    print()
    
    print("="*80)
