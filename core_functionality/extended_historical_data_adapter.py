#!/usr/bin/env python3
"""
Extended Historical Data Adapter
===============================

Modified data adapter that uses cached historical data from 2020-2024
for comprehensive backtesting with longer time periods.
"""

import os
import sys
import logging
import pandas as pd
import numpy as np
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Dict, List, Optional, Any
import yfinance as yf

# Add project root to path
sys.path.append(str(Path(__file__).parent.parent))

from core_functionality.tz_utils import to_utc_timestamp

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class ExtendedHistoricalDataAdapter:
    """
    Data adapter that uses cached historical data from 2020-2024.
    Falls back to yfinance for any missing data.
    """
    
    def __init__(self, historical_cache_dir: str = "data/historical"):
        """Initialize with historical cache directory."""
        self.cache_dir = Path(historical_cache_dir)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        
        logger.info(f"Extended Historical Data Adapter initialized with cache: {self.cache_dir}")
    
    def get_ohlcv(self, symbol: str, start: datetime, end: datetime, 
                  ensure_historical: bool = True, config: Optional[Dict[str, Any]] = None) -> pd.DataFrame:
        """
        Get OHLCV data with extended historical coverage.
        
        Args:
            symbol: Stock symbol
            start: Start date
            end: End date
            ensure_historical: If True, ensures data is available from 2020
            config: Configuration dictionary
            
        Returns:
            DataFrame with OHLCV data
        """
        # Convert dates to UTC timestamps
        start = to_utc_timestamp(start)
        end = to_utc_timestamp(end)
        
        logger.info(f"Fetching OHLCV data for {symbol} from {start} to {end}")
        
        # Check historical cache first
        cache_file = self.cache_dir / f"{symbol}_historical.parquet"
        
        if cache_file.exists():
            logger.info(f"Loading {symbol} from historical cache")
            try:
                data = pd.read_parquet(cache_file)
                
                # Convert date column to datetime if needed
                if 'date' in data.columns:
                    data['date'] = pd.to_datetime(data['date'])
                    data = data.set_index('date')
                
                # Filter to requested date range
                data = data.loc[start:end]
                
                if not data.empty:
                    logger.info(f"Retrieved {len(data)} rows from historical cache for {symbol}")
                    return self._standardize_ohlcv(data, symbol)
                else:
                    logger.warning(f"Historical cache for {symbol} doesn't cover requested range")
                    
            except Exception as e:
                logger.error(f"Failed to load from historical cache for {symbol}: {e}")
        
        # Fallback to yfinance
        logger.info(f"Falling back to yfinance for {symbol}")
        return self._get_yfinance_data(symbol, start, end, config)
    
    def _get_yfinance_data(self, symbol: str, start: datetime, end: datetime, 
                          config: Optional[Dict[str, Any]] = None) -> pd.DataFrame:
        """Get data from yfinance as fallback."""
        try:
            # Add .NS suffix for NSE symbols if not present
            if not symbol.endswith(".NS") and not symbol.endswith(".BO"):
                clean_symbol = f"{symbol}.NS"
            else:
                clean_symbol = symbol
            
            # Calculate expanded start date with warmup buffer
            warmup_days = 220  # Default for EMA200 etc.
            min_history_days = 260  # Safety net
            
            if config:
                warmup_days = config.get("data", {}).get("indicator_warmup_days", 220)
                min_history_days = config.get("data", {}).get("min_history_days", 260)
            
            # Add buffer for warmup + safety margin
            buffer_days = warmup_days + 60  # Extra buffer beyond warmup
            expanded_start = start - pd.Timedelta(days=buffer_days)
            expanded_end = end + pd.Timedelta(days=1)  # yfinance end is exclusive
            
            logger.info(f"Requesting expanded window: {expanded_start.date()} to {expanded_end.date()} (buffer: {buffer_days} days)")
            
            # Primary fetch: start/end based with expanded window
            ticker = yf.Ticker(clean_symbol)
            hist = ticker.history(
                start=expanded_start.date(), 
                end=expanded_end.date(), 
                auto_adjust=True
            )
            
            # Check if we got enough data
            if hist.empty:
                logger.warning(f"No data found for {symbol} with start/end method")
            elif len(hist) < min_history_days:
                logger.warning(f"Insufficient data for {symbol}: {len(hist)} rows < {min_history_days} required")
                
                # Fallback: use period="max" to get maximum available data
                logger.info(f"Falling back to period='max' for {symbol}")
                hist_max = ticker.history(
                    period="max", 
                    auto_adjust=True
                )
                
                if not hist_max.empty:
                    # Filter to our requested range
                    hist_max = hist_max.loc[str(expanded_start.date()):str(expanded_end.date())]
                    if not hist_max.empty:
                        hist = hist_max
                        logger.info(f"Fallback successful: {len(hist)} rows from period='max'")
                    else:
                        logger.warning(f"Period='max' data exists but doesn't cover requested range")
                else:
                    logger.warning(f"No data available even with period='max'")
            
            if hist.empty:
                logger.warning(f"No real data found for {symbol}")
                return pd.DataFrame()
            
            logger.info(f"Retrieved {len(hist)} real data points for {symbol} from yfinance")
            return self._standardize_ohlcv(hist, symbol)
            
        except Exception as e:
            logger.error(f"yfinance error for {symbol}: {e}")
            return pd.DataFrame()
    
    def _standardize_ohlcv(self, data: pd.DataFrame, symbol: str) -> pd.DataFrame:
        """Standardize OHLCV data format."""
        if data.empty:
            return data
        
        # Reset index if it's a DatetimeIndex
        if isinstance(data.index, pd.DatetimeIndex):
            data = data.reset_index()
        
        # Standardize column names
        column_mapping = {
            'Date': 'date',
            'Open': 'open',
            'High': 'high', 
            'Low': 'low',
            'Close': 'close',
            'Volume': 'volume',
            'Adj Close': 'adj_close'
        }
        
        # Rename columns
        for old_name, new_name in column_mapping.items():
            if old_name in data.columns:
                data = data.rename(columns={old_name: new_name})
        
        # Ensure we have the required columns
        required_cols = ['date', 'open', 'high', 'low', 'close', 'volume']
        missing_cols = [col for col in required_cols if col not in data.columns]
        
        if missing_cols:
            logger.warning(f"Missing columns for {symbol}: {missing_cols}")
            # Create dummy columns for missing data
            for col in missing_cols:
                if col == 'volume':
                    data[col] = 1000000  # Default volume
                else:
                    data[col] = data['close'] if 'close' in data.columns else 100.0
        
        # Add symbol column
        data['symbol'] = symbol
        
        # Convert date to datetime
        if 'date' in data.columns:
            data['date'] = pd.to_datetime(data['date'])
        
        # Sort by date
        if 'date' in data.columns:
            data = data.sort_values('date')
        
        return data
    
    def prewarm_cache(self, symbols: List[str], start: datetime, end: datetime) -> None:
        """Prewarm cache for symbols in date range."""
        logger.info(f"Prewarming cache for {len(symbols)} symbols")
        
        for symbol in symbols:
            try:
                # Check if we already have cached data
                cache_file = self.cache_dir / f"{symbol}_historical.parquet"
                
                if cache_file.exists():
                    logger.info(f"Cache already exists for {symbol}")
                    continue
                
                # Fetch and cache data
                data = self.get_ohlcv(symbol, start, end)
                
                if not data.empty:
                    cache_file.parent.mkdir(parents=True, exist_ok=True)
                    data.to_parquet(cache_file)
                    logger.info(f"Cached {len(data)} rows for {symbol}")
                
            except Exception as e:
                logger.error(f"Failed to prewarm cache for {symbol}: {e}")


def main():
    """Test the extended historical data adapter."""
    adapter = ExtendedHistoricalDataAdapter()
    
    # Test with a few symbols
    test_symbols = ["RELIANCE", "TCS", "HDFCBANK"]
    
    for symbol in test_symbols:
        try:
            data = adapter.get_ohlcv(
                symbol, 
                datetime(2022, 1, 1, tzinfo=timezone.utc),
                datetime(2022, 12, 31, tzinfo=timezone.utc)
            )
            
            if not data.empty:
                logger.info(f"{symbol}: {len(data)} rows, {data['date'].min()} to {data['date'].max()}")
            else:
                logger.warning(f"No data for {symbol}")
                
        except Exception as e:
            logger.error(f"Error testing {symbol}: {e}")


if __name__ == "__main__":
    main()

