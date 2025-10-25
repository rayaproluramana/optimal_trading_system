#!/usr/bin/env python3
"""
Simple diagnostic checks for the trading system.
Focuses on core issues without complex dependencies.
"""

import sys
import os
import pandas as pd
import numpy as np
import logging
from datetime import datetime, timedelta

# Add the project root to the Python path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core_functionality.data_pipeline import DataPipeline, DataConfig
from core_functionality.universe_registry import load_universe
from core_functionality.unified_screener import UnifiedTechnicalScreener
from core_functionality.evaluation.unified_eval import evaluate_signals
from core_functionality.evaluation.metrics import summarize_backtest

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(levelname)s:%(name)s:%(message)s')
logger = logging.getLogger(__name__)

def run_simple_diagnostics():
    """Run simple diagnostic checks."""
    
    logger.info("=" * 80)
    logger.info("SIMPLE DIAGNOSTIC CHECKS")
    logger.info("=" * 80)
    
    # Test years
    test_years = [2021, 2022, 2023]
    results = {}
    
    for year in test_years:
        logger.info(f"\n{'='*60}")
        logger.info(f"TESTING {year}")
        logger.info(f"{'='*60}")
        
        try:
            # Setup
            start_date = f"{year}-01-01"
            end_date = f"{year}-12-31"
            
            # Get universe
            universe = load_universe("nifty_50")
            test_symbols = universe[:5]  # Use first 5 symbols
            
            logger.info(f"Testing with symbols: {test_symbols}")
            
            # Load data
            data_config = DataConfig(
                symbols=test_symbols,
                start_date=start_date,
                end_date=end_date,
                cache_dir="data/historical"
            )
            data_pipeline = DataPipeline(data_config)
            market_data = data_pipeline.load_ohlcv_data()
            
            if market_data is None or len(market_data) == 0:
                logger.error(f"No market data loaded for {year}")
                continue
                
            logger.info(f"Loaded data for {len(market_data)} symbols")
            
            # Generate signals using the screener
            screener = UnifiedTechnicalScreener()
            
            # Generate signals for each symbol
            all_signals = []
            for symbol in test_symbols:
                # Extract data for this symbol from the combined DataFrame
                symbol_data = market_data[market_data.index.get_level_values('symbol') == symbol]
                if len(symbol_data) < 50:  # Need minimum data
                    continue
                
                # Generate signals for this symbol
                try:
                    result = screener.analyze_stock(symbol, symbol_data)
                    if result and 'score' in result:
                        all_signals.append({
                            'date': symbol_data.index[-1],  # Use last available date
                            'symbol': symbol,
                            'score': result['score'],
                            'rec': result.get('recommendation', 'HOLD'),
                            'risk': result.get('risk_level', 'MEDIUM'),
                            'breakout_up_score': result.get('patterns', {}).get('breakout_up_score', 0.0),
                            'breakout_dn_score': result.get('patterns', {}).get('breakout_dn_score', 0.0),
                        })
                except Exception as e:
                    logger.warning(f"Error analyzing {symbol}: {e}")
                    continue
            
            if not all_signals:
                logger.error(f"No signals generated for {year}")
                continue
                
            signals_df = pd.DataFrame(all_signals)
            logger.info(f"Generated {len(signals_df)} signals for {year}")
            
            # Basic signal analysis
            logger.info(f"Signal score range: {signals_df['score'].min():.2f} to {signals_df['score'].max():.2f}")
            logger.info(f"Signal score mean: {signals_df['score'].mean():.2f}")
            logger.info(f"Breakout up scores: {signals_df['breakout_up_score'].sum()}")
            logger.info(f"Breakout dn scores: {signals_df['breakout_dn_score'].sum()}")
            
            # Evaluate signals
            try:
                eval_results = evaluate_signals(signals_df, market_data, None)
                if eval_results is not None and len(eval_results) > 0:
                    logger.info(f"Evaluation completed: {len(eval_results)} results")
                    
                    # Basic performance metrics
                    if 'ret_h' in eval_results.columns:
                        returns = eval_results['ret_h'].dropna()
                        if len(returns) > 0:
                            mean_return = returns.mean()
                            std_return = returns.std()
                            sharpe = mean_return / std_return if std_return > 0 else 0
                            
                            logger.info(f"Mean return: {mean_return:.4f}")
                            logger.info(f"Return std: {std_return:.4f}")
                            logger.info(f"Sharpe ratio: {sharpe:.2f}")
                            
                            results[year] = {
                                'signals': len(signals_df),
                                'evaluations': len(eval_results),
                                'mean_return': mean_return,
                                'std_return': std_return,
                                'sharpe': sharpe,
                                'hit_rate': eval_results['is_hit'].mean() if 'is_hit' in eval_results.columns else 0
                            }
                        else:
                            logger.warning(f"No valid returns for {year}")
                    else:
                        logger.warning(f"No return column in evaluation results for {year}")
                else:
                    logger.error(f"No evaluation results for {year}")
                    
            except Exception as e:
                logger.error(f"Error evaluating signals for {year}: {e}")
                continue
                
        except Exception as e:
            logger.error(f"Error processing {year}: {e}")
            continue
    
    # Cross-period analysis
    logger.info(f"\n{'='*80}")
    logger.info("CROSS-PERIOD ANALYSIS")
    logger.info(f"{'='*80}")
    
    if results:
        df_results = pd.DataFrame(results).T
        logger.info(f"\nPerformance Summary:")
        logger.info(df_results.to_string())
        
        # Check for consistency issues
        sharpe_values = df_results['sharpe'].dropna()
        if len(sharpe_values) > 1:
            sharpe_std = sharpe_values.std()
            logger.info(f"\nSharpe ratio consistency: std={sharpe_std:.2f}")
            
            if sharpe_std > 1.0:
                logger.warning("High Sharpe ratio variability - potential regime sensitivity")
            
        # Check signal generation consistency
        signal_counts = df_results['signals'].dropna()
        if len(signal_counts) > 1:
            signal_std = signal_counts.std()
            logger.info(f"Signal generation consistency: std={signal_std:.1f}")
            
            if signal_std > signal_counts.mean() * 0.3:
                logger.warning("High signal count variability - potential data issues")
    
    else:
        logger.error("No results to analyze")
    
    logger.info(f"\n{'='*80}")
    logger.info("DIAGNOSTIC COMPLETE")
    logger.info(f"{'='*80}")

if __name__ == "__main__":
    run_simple_diagnostics()
