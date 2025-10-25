#!/usr/bin/env python3
"""
Live Production Recommendations Script

Gets live trading recommendations based on current market prices.
"""

import sys
import os
import logging
import pandas as pd
import numpy as np
from typing import List, Dict, Any
from datetime import datetime

# Add the project root to the Python path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from core_functionality.unified_production_screener import UnifiedProductionScreener
from core_functionality.data_freshness_warnings import generate_freshness_report, suggest_data_update
from core_functionality.gap_fill import gap_fill_prices
from core_functionality.providers.yf_nse import fetch_eod, test_connection
from core_functionality.data_freshness import last_bar_info

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


def load_live_data(symbols: List[str], refresh: bool = True) -> Dict[str, pd.DataFrame]:
    """
    Load live data with automatic refresh from Yahoo Finance.
    """
    logger.info(f"Loading live data for {len(symbols)} symbols")
    
    stock_universe = {}
    
    for symbol in symbols:
        try:
            logger.info(f"Fetching live data for {symbol}...")
            
            # Fetch last 30 days of data from Yahoo Finance
            end_date = pd.Timestamp.now(tz="UTC")
            start_date = end_date - pd.Timedelta(days=30)
            
            # Fetch data directly from Yahoo Finance
            df = fetch_eod(symbol, start_date, end_date)
            
            if not df.empty:
                # Convert to the format expected by the screener
                df = df.set_index('date')
                stock_universe[symbol] = df
                logger.info(f"Loaded {len(df)} days of live data for {symbol}")
                
                # Show latest price
                latest_price = df['close'].iloc[-1]
                latest_date = df.index[-1]
                logger.info(f"{symbol}: Latest price ₹{latest_price:.2f} as of {latest_date.strftime('%Y-%m-%d')}")
            else:
                logger.warning(f"No data fetched for {symbol}")
                
        except Exception as e:
            logger.error(f"Failed to fetch data for {symbol}: {e}")
    
    return stock_universe


def create_market_data() -> pd.DataFrame:
    """
    Create market data from Nifty 50 stocks.
    """
    logger.info("Creating market data from Nifty 50 stocks")
    
    # Use a representative sample for market data
    market_symbols = ['RELIANCE', 'TCS', 'HDFCBANK', 'ICICIBANK', 'INFY', 'SBIN']
    
    market_data_list = []
    for symbol in market_symbols:
        try:
            end_date = pd.Timestamp.now(tz="UTC")
            start_date = end_date - pd.Timedelta(days=30)
            df = fetch_eod(symbol, start_date, end_date)
            if not df.empty:
                df = df.set_index('date')
                market_data_list.append(df['close'].rename(symbol))
        except Exception as e:
            logger.warning(f"Failed to fetch market data for {symbol}: {e}")
    
    if market_data_list:
        market_data = pd.concat(market_data_list, axis=1)
        logger.info(f"Created market data with {len(market_data)} days")
        return market_data
    else:
        logger.error("Failed to create market data")
        return pd.DataFrame()


def run_live_recommendations():
    """
    Run live recommendations with current market prices.
    """
    logger.info("Starting Live Production Recommendations...")
    
    # Define symbols to analyze (including ADANIPOWER)
    symbols = [
        'RELIANCE', 'TCS', 'HDFCBANK', 'ICICIBANK', 'INFY', 'SBIN', 
        'HINDUNILVR', 'ITC', 'BHARTIARTL', 'KOTAKBANK', 'ADANIPOWER',
        'TATAMOTORS', 'MARUTI', 'BAJFINANCE', 'ASIANPAINT', 'NESTLEIND',
        'SUNPHARMA', 'TITAN', 'ULTRACEMCO', 'POWERGRID'
    ]
    
    # Load live data
    stock_universe = load_live_data(symbols, refresh=True)
    
    if not stock_universe:
        logger.error("No data loaded. Exiting.")
        return []
    
    # Create market data
    market_data = create_market_data()
    if market_data.empty:
        logger.error("Failed to create market data. Exiting.")
        return []
    
    # Create configuration
    config = {
        "data": {
            "start_date": "2025-09-01",
            "end_date": "2025-10-17"
        }
    }
    
    # Initialize screener
    screener = UnifiedProductionScreener(config)
    
    # Run analysis
    logger.info("Running live analysis...")
    results = []
    
    for symbol in symbols:
        stock_data = stock_universe.get(symbol)
        if stock_data is None or stock_data.empty:
            logger.warning(f"No data available for {symbol}. Skipping.")
            continue
        
        try:
            logger.info(f"Analyzing {symbol}...")
            analysis_result = screener.analyze_stock(symbol, stock_data, market_data)
            if analysis_result:
                results.append(analysis_result)
                logger.info(f"{symbol}: Score = {analysis_result.score:.1f}, Recommendation = {analysis_result.recommendation}")
            else:
                logger.warning(f"Failed to analyze {symbol}")
        except Exception as e:
            logger.error(f"Error analyzing {symbol}: {e}")
    
    # Apply regime-aware scoring
    if results:
        logger.info("Applying regime-aware scoring...")
        current_regime = "neutral"  # Could be dynamically detected
        results = screener.apply_regime_scoring(results, current_regime)
        logger.info(f"Applied {current_regime} regime scoring to {len(results)} stocks.")
    
    # Sort results by score
    results.sort(key=lambda x: x.score, reverse=True)
    
    # Display results
    logger.info("\n" + "="*80)
    logger.info("LIVE PRODUCTION RECOMMENDATIONS")
    logger.info("="*80)
    
    if results:
        logger.info(f"Successfully analyzed {len(results)} stocks")
        logger.info(f"Average score: {np.mean([r.score for r in results]):.1f}")
        
        # Show top picks
        logger.info("\nTOP PICKS:")
        for i, result in enumerate(results[:15], 1):
            price_str = f"₹{result.price:.2f}"
            if result.price_change_pct > 0:
                price_str += f" (+{result.price_change_pct:.1f}%)"
            elif result.price_change_pct < 0:
                price_str += f" ({result.price_change_pct:.1f}%)"
            
            price_str += f" — {result.range_position}" if result.range_position else ""
            price_str += f" | {result.freshness}"
            
            logger.info(f"{i:2d}. {result.symbol:<12} | Score: {result.score:5.1f} | {result.recommendation} | {result.risk} | {price_str}")
        
        # Show buy recommendations
        buy_recommendations = [r for r in results if r.recommendation == 'BUY']
        if buy_recommendations:
            logger.info(f"\nBUY RECOMMENDATIONS ({len(buy_recommendations)} stocks):")
            for rec in buy_recommendations:
                price_str = f"₹{rec.price:.2f}"
                if rec.price_change_pct > 0:
                    price_str += f" (+{rec.price_change_pct:.1f}%)"
                elif rec.price_change_pct < 0:
                    price_str += f" ({rec.price_change_pct:.1f}%)"
                logger.info(f"  {rec.symbol:<12} | Score: {rec.score:5.1f} | {price_str}")
        else:
            logger.info("\nNo BUY recommendations at this time.")
        
        # Show hold recommendations
        hold_recommendations = [r for r in results if r.recommendation == 'HOLD']
        if hold_recommendations:
            logger.info(f"\nHOLD RECOMMENDATIONS ({len(hold_recommendations)} stocks):")
            for rec in hold_recommendations[:10]:  # Show top 10 holds
                price_str = f"₹{rec.price:.2f}"
                if rec.price_change_pct > 0:
                    price_str += f" (+{rec.price_change_pct:.1f}%)"
                elif rec.price_change_pct < 0:
                    price_str += f" ({rec.price_change_pct:.1f}%)"
                logger.info(f"  {rec.symbol:<12} | Score: {rec.score:5.1f} | {price_str}")
        
        # Generate freshness report
        logger.info("\n" + generate_freshness_report(results))
        
    else:
        logger.warning("No successful analyses completed.")
    
    logger.info("\nLive recommendations completed successfully!")
    return results


if __name__ == "__main__":
    try:
        results = run_live_recommendations()
        
        if results:
            logger.info(f"\nSummary: {len(results)} stocks analyzed")
            buy_count = len([r for r in results if r.recommendation == 'BUY'])
            hold_count = len([r for r in results if r.recommendation == 'HOLD'])
            avoid_count = len([r for r in results if r.recommendation == 'AVOID'])
            logger.info(f"Buy recommendations: {buy_count}")
            logger.info(f"Hold recommendations: {hold_count}")
            logger.info(f"Avoid recommendations: {avoid_count}")
        
    except Exception as e:
        logger.error(f"Error running live recommendations: {e}")
        import traceback
        traceback.print_exc()



