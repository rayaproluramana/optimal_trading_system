#!/usr/bin/env python3
"""
Extended Historical Data Fetcher
=================================

Fetches historical data going back to 2020 for comprehensive backtesting.
Uses yfinance to get maximum available historical data for Nifty 50 stocks.
"""

import os
import sys
import logging
import pandas as pd
import numpy as np
from datetime import datetime, timedelta, timezone
from pathlib import Path
import yfinance as yf
from typing import List, Dict, Optional
import time

# Add project root to path
sys.path.append(str(Path(__file__).parent.parent))

from core_functionality.universe_registry import load_universe
from core_functionality.real_data_adapter import RealDataAdapter

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def fetch_extended_historical_data(
    symbols: List[str], 
    start_date: str = "2020-01-01",
    end_date: str = "2024-12-31",
    cache_dir: str = "data/historical",
    max_symbols: Optional[int] = None
) -> Dict[str, pd.DataFrame]:
    """
    Fetch extended historical data for symbols.
    
    Args:
        symbols: List of symbols to fetch
        start_date: Start date (YYYY-MM-DD)
        end_date: End date (YYYY-MM-DD)
        cache_dir: Directory to cache data
        max_symbols: Maximum number of symbols to process
        
    Returns:
        Dictionary mapping symbols to DataFrames
    """
    cache_path = Path(cache_dir)
    cache_path.mkdir(parents=True, exist_ok=True)
    
    if max_symbols:
        symbols = symbols[:max_symbols]
    
    logger.info(f"Fetching historical data for {len(symbols)} symbols from {start_date} to {end_date}")
    
    data_dict = {}
    failed_symbols = []
    
    for i, symbol in enumerate(symbols):
        try:
            logger.info(f"Processing {i+1}/{len(symbols)}: {symbol}")
            
            # Check cache first
            cache_file = cache_path / f"{symbol}_historical.parquet"
            
            if cache_file.exists():
                logger.info(f"Loading {symbol} from cache")
                data = pd.read_parquet(cache_file)
                data_dict[symbol] = data
                continue
            
            # Fetch from yfinance
            clean_symbol = f"{symbol}.NS" if not symbol.endswith(".NS") else symbol
            
            ticker = yf.Ticker(clean_symbol)
            
            # Try to get maximum available data
            hist = ticker.history(
                start=start_date,
                end=end_date,
                auto_adjust=True
            )
            
            if hist.empty:
                logger.warning(f"No data found for {symbol}")
                failed_symbols.append(symbol)
                continue
            
            # Standardize the data
            hist = hist.reset_index()
            hist.columns = hist.columns.str.lower()
            hist['symbol'] = symbol
            hist['date'] = pd.to_datetime(hist['date'])
            
            # Cache the data
            hist.to_parquet(cache_file)
            data_dict[symbol] = hist
            
            logger.info(f"Successfully fetched {len(hist)} rows for {symbol}")
            
            # Rate limiting
            time.sleep(0.1)
            
        except Exception as e:
            logger.error(f"Failed to fetch data for {symbol}: {e}")
            failed_symbols.append(symbol)
    
    logger.info(f"Data fetch completed: {len(data_dict)} successful, {len(failed_symbols)} failed")
    if failed_symbols:
        logger.warning(f"Failed symbols: {failed_symbols}")
    
    return data_dict


def test_data_coverage(data_dict: Dict[str, pd.DataFrame]) -> None:
    """Test the coverage and quality of fetched data."""
    logger.info("Testing data coverage...")
    
    coverage_stats = []
    
    for symbol, data in data_dict.items():
        if data.empty:
            continue
            
        stats = {
            'symbol': symbol,
            'rows': len(data),
            'start_date': data['date'].min(),
            'end_date': data['date'].max(),
            'missing_days': 0,
            'avg_volume': data['volume'].mean() if 'volume' in data.columns else 0,
            'price_range': (data['close'].max() - data['close'].min()) / data['close'].mean() if 'close' in data.columns else 0
        }
        
        # Check for missing trading days (rough estimate)
        if len(data) > 1:
            date_diff = (data['date'].max() - data['date'].min()).days
            expected_trading_days = date_diff * 0.7  # Rough estimate (excludes weekends/holidays)
            stats['missing_days'] = max(0, expected_trading_days - len(data))
        
        coverage_stats.append(stats)
    
    # Summary statistics
    if not coverage_stats:
        logger.warning("No data available for coverage analysis")
        return
        
    df_stats = pd.DataFrame(coverage_stats)
    
    logger.info(f"Data Coverage Summary:")
    logger.info(f"  Total symbols: {len(df_stats)}")
    logger.info(f"  Average rows per symbol: {df_stats['rows'].mean():.0f}")
    logger.info(f"  Date range: {df_stats['start_date'].min()} to {df_stats['end_date'].max()}")
    logger.info(f"  Symbols with >1000 rows: {(df_stats['rows'] > 1000).sum()}")
    logger.info(f"  Symbols with >500 rows: {(df_stats['rows'] > 500).sum()}")
    
    # Show top symbols by data quality
    logger.info(f"\nTop 10 symbols by data completeness:")
    top_symbols = df_stats.nlargest(10, 'rows')[['symbol', 'rows', 'start_date', 'end_date']]
    for _, row in top_symbols.iterrows():
        logger.info(f"  {row['symbol']}: {row['rows']} rows ({row['start_date'].date()} to {row['end_date'].date()})")


def main():
    """Main function to fetch extended historical data."""
    
    # Load Nifty 50 universe
    try:
        nifty_symbols = load_universe("nifty_50")
        logger.info(f"Loaded {len(nifty_symbols)} symbols from Nifty 50 universe")
    except Exception as e:
        logger.error(f"Failed to load universe: {e}")
        # Fallback symbols
        nifty_symbols = [
            "RELIANCE", "TCS", "HDFCBANK", "INFY", "HINDUNILVR", "ICICIBANK", 
            "KOTAKBANK", "HDFC", "ITC", "LT", "SBIN", "BHARTIARTL", "ASIANPAINT",
            "AXISBANK", "MARUTI", "SUNPHARMA", "TITAN", "ULTRACEMCO", "WIPRO",
            "NESTLEIND", "POWERGRID", "NTPC", "COALINDIA", "ONGC", "TECHM"
        ]
        logger.info(f"Using fallback symbols: {len(nifty_symbols)} symbols")
    
    # Fetch historical data
    data_dict = fetch_extended_historical_data(
        symbols=nifty_symbols,
        start_date="2020-01-01",
        end_date="2024-12-31",
        max_symbols=25  # Limit for testing
    )
    
    # Test data coverage
    test_data_coverage(data_dict)
    
    # Save summary
    summary_file = Path("data/historical/data_summary.csv")
    summary_file.parent.mkdir(parents=True, exist_ok=True)
    
    coverage_stats = []
    for symbol, data in data_dict.items():
        if not data.empty:
            coverage_stats.append({
                'symbol': symbol,
                'rows': len(data),
                'start_date': data['date'].min(),
                'end_date': data['date'].max(),
                'avg_volume': data['volume'].mean() if 'volume' in data.columns else 0
            })
    
    pd.DataFrame(coverage_stats).to_csv(summary_file, index=False)
    logger.info(f"Data summary saved to {summary_file}")
    
    logger.info("Extended historical data fetch completed successfully!")


if __name__ == "__main__":
    main()
