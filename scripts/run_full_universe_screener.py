#!/usr/bin/env python3
"""
Full Universe Production Screener

Runs the production screener on all available symbols in the dataset.
Processes in batches for memory efficiency.
"""

import sys
import os
import logging
import pandas as pd
import numpy as np
from typing import List, Dict
from datetime import datetime

# Add the project root to the Python path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from core_functionality.unified_production_screener import UnifiedProductionScreener
from config.loader import load_config

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

def load_all_symbols() -> List[str]:
    """Load all available symbols from the dataset."""
    try:
        # Load the comprehensive returns data to get all symbols
        df = pd.read_parquet("data/comprehensive_returns.parquet")
        symbols = sorted(df['symbol'].unique().tolist())
        logger.info(f"Found {len(symbols)} symbols in dataset")
        return symbols
    except Exception as e:
        logger.error(f"Failed to load symbols: {e}")
        return []

def load_real_data_batch(symbols: List[str], start_date: str, end_date: str) -> Dict[str, pd.DataFrame]:
    """Load real data for a batch of symbols."""
    stock_universe = {}
    
    try:
        # Load OHLCV data
        df = pd.read_parquet("data/prices.parquet")
        df['date'] = pd.to_datetime(df['date'])
        
        # Filter by date range
        df = df[(df['date'] >= start_date) & (df['date'] <= end_date)]
        
        logger.info(f"Processing {len(symbols)} symbols...")
        
        for symbol in symbols:
            symbol_data = df[df['symbol'] == symbol].copy()
            if not symbol_data.empty:
                # Check minimum data requirement (120 days)
                if len(symbol_data) >= 120:
                    required_cols = ['open', 'high', 'low', 'close', 'volume']
                    if all(col in symbol_data.columns for col in required_cols):
                        symbol_data = symbol_data.sort_values('date')
                        ohlcv_data = pd.DataFrame({
                            'open': symbol_data['open'].values,
                            'high': symbol_data['high'].values,
                            'low': symbol_data['low'].values,
                            'close': symbol_data['close'].values,
                            'volume': symbol_data['volume'].values
                        }, index=symbol_data['date'].values)
                        ohlcv_data.index = pd.to_datetime(ohlcv_data.index)
                        stock_universe[symbol] = ohlcv_data
                        logger.info(f"Loaded {len(symbol_data)} days of data for {symbol}")
                    else:
                        logger.warning(f"Missing required columns for {symbol}: {required_cols}")
                else:
                    logger.warning(f"Insufficient data for {symbol}: {len(symbol_data)} days (< 120 required)")
            else:
                logger.warning(f"No data found for {symbol}")
                
    except Exception as e:
        logger.error(f"Error loading data: {e}")
        
    return stock_universe

def create_market_data(stock_universe: Dict[str, pd.DataFrame]) -> pd.DataFrame:
    """Create market data from available stocks."""
    if not stock_universe:
        return pd.DataFrame()
    
    # Use first few stocks to create market proxy
    market_symbols = list(stock_universe.keys())[:10]  # Use first 10 for market proxy
    market_data_list = []
    
    for symbol in market_symbols:
        df = stock_universe[symbol].copy()
        df['symbol'] = symbol
        market_data_list.append(df)
    
    if market_data_list:
        market_data = pd.concat(market_data_list, ignore_index=True)
        logger.info(f"Created market data with {len(market_data)} records from {len(market_symbols)} symbols")
        return market_data
    
    return pd.DataFrame()

def process_batch(symbols: List[str], config: Dict, start_date: str, end_date: str) -> List:
    """Process a batch of symbols."""
    logger.info(f"Processing batch of {len(symbols)} symbols...")
    
    # Load data for this batch
    stock_universe = load_real_data_batch(symbols, start_date, end_date)
    
    if not stock_universe:
        logger.warning("No data loaded for this batch")
        return []
    
    # Create market data
    market_data = create_market_data(stock_universe)
    
    if market_data.empty:
        logger.warning("No market data created")
        return []
    
    # Initialize screener
    screener = UnifiedProductionScreener(config)
    
    # Run screening
    results = []
    
    for symbol, stock_data in stock_universe.items():
        try:
            logger.info(f"Analyzing {symbol}...")
            
            # Analyze individual stock
            analysis_result = screener.analyze_stock(symbol, stock_data, market_data)
            
            if analysis_result:
                results.append(analysis_result)
                logger.info(f"{symbol}: Score = {getattr(analysis_result, 'score', analysis_result['score']):.1f}, "
                           f"Recommendation = {getattr(analysis_result, 'recommendation', analysis_result['recommendation'])}")
            else:
                logger.warning(f"Failed to analyze {symbol}")
                
        except Exception as e:
            logger.error(f"Error analyzing {symbol}: {e}")
            continue
    
    return results

def main():
    """Main execution function."""
    logger.info("Starting Full Universe Production Screener...")
    
    # Configuration
    config_path = "configs/simple_universe.yaml"
    start_date = "2025-09-01"  # Last 2 months for better analysis
    end_date = "2025-10-10"    # Latest available data
    batch_size = 5  # Process 5 symbols at a time for testing
    
    # Load configuration
    try:
        config = {"data": {"start_date": start_date, "end_date": end_date}}
        logger.info("Using simple configuration")
    except Exception as e:
        logger.error(f"Failed to load config: {e}")
        return
    
    # Load all symbols
    all_symbols = load_all_symbols()
    if not all_symbols:
        logger.error("No symbols found")
        return
    
    logger.info(f"Processing {len(all_symbols)} symbols in batches of {batch_size}")
    
    # Process in batches
    all_results = []
    for i in range(0, len(all_symbols), batch_size):
        batch_symbols = all_symbols[i:i + batch_size]
        batch_num = i // batch_size + 1
        total_batches = (len(all_symbols) + batch_size - 1) // batch_size
        
        logger.info(f"\n--- Processing Batch {batch_num}/{total_batches} ---")
        batch_results = process_batch(batch_symbols, config, start_date, end_date)
        all_results.extend(batch_results)
        
        logger.info(f"Batch {batch_num} completed: {len(batch_results)} results")
    
    # Apply regime-aware scoring to all results
    if all_results:
        logger.info("\nApplying regime-aware scoring to all results...")
        screener = UnifiedProductionScreener(config)
        current_regime = "neutral"  # Could be enhanced to detect from market data
        all_results = screener.apply_regime_scoring(all_results, current_regime)
        logger.info(f"Applied {current_regime} regime scoring to {len(all_results)} stocks")
    
    # Sort and display final results
    all_results.sort(key=lambda x: getattr(x, "score", x["score"]), reverse=True)
    
    logger.info("\n" + "="*80)
    logger.info("FULL UNIVERSE PRODUCTION SCREENER RESULTS")
    logger.info("="*80)
    
    if all_results:
        logger.info(f"Successfully analyzed {len(all_results)} stocks")
        logger.info(f"Average score: {np.mean([getattr(r, 'score', r['score']) for r in all_results]):.1f}")
        
        # Show top picks
        logger.info("\nTOP 20 PICKS:")
        for i, result in enumerate(all_results[:20], 1):
            score = getattr(result, "score", result["score"])
            symbol = getattr(result, "symbol", result["symbol"])
            reco = getattr(result, "recommendation", result["recommendation"])
            risk = getattr(result, "risk", result["risk"])
            logger.info(f"{i:2d}. {symbol:<12} | Score: {score:5.1f} | Recommendation: {reco} | Risk: {risk}")
        
        # Show buy recommendations
        buy_recommendations = [r for r in all_results if getattr(r, 'recommendation', r['recommendation']) == 'BUY']
        if buy_recommendations:
            logger.info(f"\nBUY RECOMMENDATIONS ({len(buy_recommendations)} stocks):")
            for rec in buy_recommendations:
                symbol = getattr(rec, "symbol", rec["symbol"])
                score = getattr(rec, "score", rec["score"])
                logger.info(f"  {symbol:<12} | Score: {score:5.1f}")
        else:
            logger.info("\nNo BUY recommendations at this time.")
        
        # Show hold recommendations
        hold_recommendations = [r for r in all_results if getattr(r, 'recommendation', r['recommendation']) == 'HOLD']
        if hold_recommendations:
            logger.info(f"\nHOLD RECOMMENDATIONS ({len(hold_recommendations)} stocks):")
            for rec in hold_recommendations[:10]:  # Show top 10 holds
                symbol = getattr(rec, "symbol", rec["symbol"])
                score = getattr(rec, "score", rec["score"])
                logger.info(f"  {symbol:<12} | Score: {score:5.1f}")
        
        # Summary statistics
        recommendations = [getattr(r, 'recommendation', r['recommendation']) for r in all_results]
        buy_count = recommendations.count('BUY')
        hold_count = recommendations.count('HOLD')
        avoid_count = recommendations.count('AVOID')
        
        logger.info(f"\nSUMMARY:")
        logger.info(f"Total analyzed: {len(all_results)}")
        logger.info(f"BUY: {buy_count} ({buy_count/len(all_results)*100:.1f}%)")
        logger.info(f"HOLD: {hold_count} ({hold_count/len(all_results)*100:.1f}%)")
        logger.info(f"AVOID: {avoid_count} ({avoid_count/len(all_results)*100:.1f}%)")
        
    else:
        logger.warning("No results generated")
    
    logger.info("\nFull universe screener completed successfully!")

if __name__ == "__main__":
    main()
