#!/usr/bin/env python3
"""
Data Downloader - Cache market data locally for faster backtesting
"""

import os
import json
import pandas as pd
from datetime import datetime, timedelta
from pathlib import Path
import yfinance as yf
import argparse
import logging
from typing import List, Dict, Any
import time

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class DataDownloader:
    """Download and cache market data locally."""
    
    def __init__(self, cache_dir: str = "artifacts/data_cache"):
        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        
    def get_indian_symbol(self, symbol: str) -> str:
        """Convert symbol to Yahoo Finance Indian format."""
        # Common Indian stock symbols
        indian_symbols = {
            'RELIANCE': 'RELIANCE.NS',
            'TCS': 'TCS.NS', 
            'INFY': 'INFY.NS',
            'HDFCBANK': 'HDFCBANK.NS',
            'ICICIBANK': 'ICICIBANK.NS',
            'SBIN': 'SBIN.NS',
            'BHARTIARTL': 'BHARTIARTL.NS',
            'ITC': 'ITC.NS',
            'KOTAKBANK': 'KOTAKBANK.NS',
            'LT': 'LT.NS',
            'ASIANPAINT': 'ASIANPAINT.NS',
            'MARUTI': 'MARUTI.NS',
            'HCLTECH': 'HCLTECH.NS',
            'TITAN': 'TITAN.NS',
            'ULTRACEMCO': 'ULTRACEMCO.NS',
            'AXISBANK': 'AXISBANK.NS',
            'BAJFINANCE': 'BAJFINANCE.NS',
            'WIPRO': 'WIPRO.NS',
            'NESTLEIND': 'NESTLEIND.NS',
            'POWERGRID': 'POWERGRID.NS'
        }
        
        # If symbol already has .NS suffix, return as is
        if symbol.endswith('.NS'):
            return symbol
            
        # Try to find the symbol in our mapping
        return indian_symbols.get(symbol.upper(), f"{symbol.upper()}.NS")
    
    def download_symbol_data(self, symbol: str, start_date: datetime, end_date: datetime) -> pd.DataFrame:
        """Download OHLCV data for a symbol."""
        yahoo_symbol = self.get_indian_symbol(symbol)
        
        try:
            logger.info(f"Downloading {symbol} ({yahoo_symbol}) from {start_date.date()} to {end_date.date()}")
            
            # Download with some buffer for indicators
            buffer_start = start_date - timedelta(days=100)
            
            ticker = yf.Ticker(yahoo_symbol)
            data = ticker.history(
                start=buffer_start.strftime('%Y-%m-%d'),
                end=(end_date + timedelta(days=1)).strftime('%Y-%m-%d'),
                interval='1d'
            )
            
            if data.empty:
                logger.warning(f"No data found for {symbol} ({yahoo_symbol})")
                return pd.DataFrame()
            
            # Standardize column names
            data.columns = [col.lower() for col in data.columns]
            data = data.rename(columns={
                'adj close': 'adj_close'
            })
            
            # Reset index to make Date a column
            data = data.reset_index()
            data['symbol'] = symbol
            
            logger.info(f"Downloaded {len(data)} rows for {symbol}")
            return data
            
        except Exception as e:
            logger.error(f"Failed to download {symbol}: {e}")
            return pd.DataFrame()
    
    def cache_symbol_data(self, symbol: str, data: pd.DataFrame):
        """Save symbol data to cache."""
        if data.empty:
            return
            
        cache_file = self.cache_dir / f"{symbol.upper()}_daily.parquet"
        data.to_parquet(cache_file, index=False)
        logger.info(f"Cached {len(data)} rows for {symbol} to {cache_file}")
    
    def load_cached_data(self, symbol: str) -> pd.DataFrame:
        """Load cached data for a symbol."""
        cache_file = self.cache_dir / f"{symbol.upper()}_daily.parquet"
        
        if cache_file.exists():
            try:
                data = pd.read_parquet(cache_file)
                logger.info(f"Loaded {len(data)} cached rows for {symbol}")
                return data
            except Exception as e:
                logger.error(f"Failed to load cached data for {symbol}: {e}")
        
        return pd.DataFrame()
    
    def download_symbols(self, symbols: List[str], start_date: datetime, end_date: datetime, 
                        force_refresh: bool = False) -> Dict[str, pd.DataFrame]:
        """Download data for multiple symbols."""
        
        logger.info(f"Downloading data for {len(symbols)} symbols")
        logger.info(f"Date range: {start_date.date()} to {end_date.date()}")
        
        results = {}
        
        for i, symbol in enumerate(symbols):
            logger.info(f"Processing {symbol} ({i+1}/{len(symbols)})")
            
            # Check cache first
            if not force_refresh:
                cached_data = self.load_cached_data(symbol)
                if not cached_data.empty:
                    # Check if we have enough date range
                    cached_data['date'] = pd.to_datetime(cached_data['date'])
                    min_date = cached_data['date'].min()
                    max_date = cached_data['date'].max()
                    
                    buffer_start = start_date - timedelta(days=100)
                    if min_date <= buffer_start and max_date >= end_date:
                        logger.info(f"Using cached data for {symbol}")
                        results[symbol] = cached_data
                        continue
            
            # Download fresh data
            data = self.download_symbol_data(symbol, start_date, end_date)
            
            if not data.empty:
                self.cache_symbol_data(symbol, data)
                results[symbol] = data
            
            # Rate limiting to be nice to Yahoo Finance
            time.sleep(0.5)
        
        logger.info(f"Successfully downloaded data for {len(results)}/{len(symbols)} symbols")
        return results
    
    def create_unified_dataset(self, data_dict: Dict[str, pd.DataFrame]) -> pd.DataFrame:
        """Combine all symbol data into one dataset."""
        
        all_data = []
        for symbol, data in data_dict.items():
            if not data.empty:
                data_copy = data.copy()
                data_copy['symbol'] = symbol
                all_data.append(data_copy)
        
        if not all_data:
            return pd.DataFrame()
        
        unified = pd.concat(all_data, ignore_index=True)
        unified['date'] = pd.to_datetime(unified['date'])
        unified = unified.sort_values(['symbol', 'date']).reset_index(drop=True)
        
        # Save unified dataset
        unified_file = self.cache_dir / "unified_daily_data.parquet"
        unified.to_parquet(unified_file, index=False)
        
        logger.info(f"Created unified dataset with {len(unified)} rows")
        logger.info(f"Saved to {unified_file}")
        
        return unified
    
    def get_data_summary(self) -> Dict[str, Any]:
        """Get summary of cached data."""
        
        cache_files = list(self.cache_dir.glob("*_daily.parquet"))
        
        summary = {
            'cache_dir': str(self.cache_dir),
            'total_files': len(cache_files),
            'symbols': [],
            'date_ranges': {},
            'total_rows': 0
        }
        
        for cache_file in cache_files:
            symbol = cache_file.stem.replace('_daily', '')
            
            try:
                data = pd.read_parquet(cache_file)
                data['date'] = pd.to_datetime(data['date'])
                
                summary['symbols'].append(symbol)
                summary['date_ranges'][symbol] = {
                    'start': data['date'].min().strftime('%Y-%m-%d'),
                    'end': data['date'].max().strftime('%Y-%m-%d'),
                    'rows': len(data)
                }
                summary['total_rows'] += len(data)
                
            except Exception as e:
                logger.error(f"Error reading {cache_file}: {e}")
        
        return summary

def main():
    """CLI interface for data downloader."""
    
    parser = argparse.ArgumentParser(description="Download and cache market data")
    parser.add_argument("--symbols", required=True, help="Comma-separated symbols or file path")
    parser.add_argument("--start", required=True, help="Start date (YYYY-MM-DD)")
    parser.add_argument("--end", required=True, help="End date (YYYY-MM-DD)")
    parser.add_argument("--cache-dir", default="artifacts/data_cache", help="Cache directory")
    parser.add_argument("--force-refresh", action="store_true", help="Force refresh cached data")
    parser.add_argument("--summary", action="store_true", help="Show cache summary")
    
    args = parser.parse_args()
    
    downloader = DataDownloader(args.cache_dir)
    
    if args.summary:
        summary = downloader.get_data_summary()
        print(json.dumps(summary, indent=2))
        return
    
    # Parse symbols
    if args.symbols.endswith('.txt'):
        with open(args.symbols) as f:
            symbols = [line.strip() for line in f if line.strip()]
    else:
        symbols = [s.strip() for s in args.symbols.split(',')]
    
    # Parse dates
    start_date = datetime.fromisoformat(args.start)
    end_date = datetime.fromisoformat(args.end)
    
    # Download data
    data_dict = downloader.download_symbols(symbols, start_date, end_date, args.force_refresh)
    
    # Create unified dataset
    unified = downloader.create_unified_dataset(data_dict)
    
    # Print summary
    print(f"\n✅ Download Complete!")
    print(f"Symbols: {len(data_dict)}/{len(symbols)}")
    print(f"Total rows: {len(unified)}")
    print(f"Cache directory: {downloader.cache_dir}")
    
    # Show per-symbol summary
    print(f"\nPer-Symbol Summary:")
    for symbol in symbols:
        if symbol in data_dict and not data_dict[symbol].empty:
            data = data_dict[symbol]
            data['date'] = pd.to_datetime(data['date'])
            print(f"  {symbol}: {len(data)} rows ({data['date'].min().date()} to {data['date'].max().date()})")
        else:
            print(f"  {symbol}: Failed to download")

if __name__ == "__main__":
    main()
