#!/usr/bin/env python3
"""
Historical Data Downloader
Downloads NIFTY 50 data from January 1, 2019 to today with incremental updates
"""

import pandas as pd
import numpy as np
import yfinance as yf
from datetime import datetime, timedelta
from pathlib import Path
import argparse
import sys
import logging
import json
from typing import List, Dict, Optional
import time

# Setup logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# NIFTY 50 symbols
NIFTY_50_SYMBOLS = [
    "TCS.NS", "RELIANCE.NS", "INFY.NS", "HDFCBANK.NS", "ICICIBANK.NS",
    "LT.NS", "HCLTECH.NS", "ASIANPAINT.NS", "BAJFINANCE.NS", "KOTAKBANK.NS",
    "WIPRO.NS", "BHARTIARTL.NS", "ITC.NS", "MARUTI.NS", "NESTLEIND.NS",
    "ONGC.NS", "POWERGRID.NS", "SUNPHARMA.NS", "TATAMOTORS.NS", "TECHM.NS",
    "TITAN.NS", "ULTRACEMCO.NS", "ADANIPORTS.NS", "APOLLOHOSP.NS", "AXISBANK.NS",
    "BAJAJFINSV.NS", "BAJAJHLDNG.NS", "BPCL.NS", "BRITANNIA.NS", "CIPLA.NS",
    "COALINDIA.NS", "DRREDDY.NS", "EICHERMOT.NS", "GRASIM.NS", "HDFCLIFE.NS",
    "HEROMOTOCO.NS", "HINDALCO.NS", "HINDUNILVR.NS", "INDUSINDBK.NS", "JSWSTEEL.NS",
    "M&M.NS", "NTPC.NS", "SBILIFE.NS", "SBIN.NS", "TATACONSUM.NS",
    "TATASTEEL.NS", "UPL.NS", "DIVISLAB.NS"
]

class HistoricalDataDownloader:
    """Downloads and manages historical market data with incremental updates."""
    
    def __init__(self, data_dir: str = "data/historical", cache_dir: str = "data_cache"):
        self.data_dir = Path(data_dir)
        self.cache_dir = Path(cache_dir)
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        
        # Metadata file to track download status
        self.metadata_file = self.data_dir / "download_metadata.json"
        self.metadata = self._load_metadata()
        
    def _load_metadata(self) -> Dict:
        """Load download metadata."""
        if self.metadata_file.exists():
            with open(self.metadata_file, 'r') as f:
                return json.load(f)
        return {
            "last_update": None,
            "symbols_status": {},
            "total_downloads": 0,
            "last_full_download": None
        }
    
    def _save_metadata(self):
        """Save download metadata."""
        with open(self.metadata_file, 'w') as f:
            json.dump(self.metadata, f, indent=2)
    
    def _get_existing_data(self, symbol: str) -> Optional[pd.DataFrame]:
        """Load existing data for a symbol."""
        file_path = self.data_dir / f"{symbol}_historical.parquet"
        if file_path.exists():
            try:
                df = pd.read_parquet(file_path)
                # Handle different index formats
                if hasattr(df.index, 'strftime'):
                    df.index = pd.to_datetime(df.index)
                elif 'date' in df.columns:
                    df = df.set_index('date')
                    df.index = pd.to_datetime(df.index)
                return df
            except Exception as e:
                logger.warning(f"Failed to load existing data for {symbol}: {e}")
        return None
    
    def _save_data(self, symbol: str, df: pd.DataFrame):
        """Save data for a symbol."""
        file_path = self.data_dir / f"{symbol}_historical.parquet"
        df.to_parquet(file_path)
        logger.info(f"Saved {len(df)} records for {symbol}")
    
    def _download_symbol_data(self, symbol: str, start_date: str, end_date: str, 
                            force_full: bool = False) -> bool:
        """Download data for a single symbol."""
        try:
            logger.info(f"Downloading data for {symbol} from {start_date} to {end_date}")
            
            # Check if we have existing data
            existing_data = self._get_existing_data(symbol)
            
            if existing_data is not None and not force_full:
                # Determine the last date we have
                last_date = existing_data.index.max()
                if pd.to_datetime(last_date).date() >= pd.to_datetime(end_date).date():
                    logger.info(f"{symbol}: Data already up to date (last: {last_date})")
                    return True
                
                # Download only missing data
                missing_start = (pd.to_datetime(last_date) + timedelta(days=1)).strftime('%Y-%m-%d')
                if pd.to_datetime(missing_start) > pd.to_datetime(end_date):
                    logger.info(f"{symbol}: No new data needed")
                    return True
                
                logger.info(f"{symbol}: Downloading missing data from {missing_start}")
                start_date = missing_start
            
            # Download data from yfinance
            ticker = yf.Ticker(symbol)
            df = ticker.history(start=start_date, end=end_date, auto_adjust=True)
            
            if df.empty:
                logger.warning(f"No data downloaded for {symbol}")
                return False
            
            # Clean and standardize the data
            df = df.dropna()
            df.columns = df.columns.str.lower()
            df['symbol'] = symbol
            df['date'] = df.index
            
            # Ensure we have the required columns
            required_cols = ['open', 'high', 'low', 'close', 'volume']
            if not all(col in df.columns for col in required_cols):
                logger.error(f"Missing required columns for {symbol}: {df.columns.tolist()}")
                return False
            
            # Add adj_close if not present (use close as fallback)
            if 'adj_close' not in df.columns:
                df['adj_close'] = df['close']
            
            # Reorder columns
            df = df[['symbol', 'date', 'open', 'high', 'low', 'close', 'adj_close', 'volume']]
            
            # Merge with existing data if available
            if existing_data is not None and not force_full:
                # Remove overlapping dates from existing data
                existing_data = existing_data[existing_data.index < df.index.min()]
                df = pd.concat([existing_data, df])
                df = df.sort_index()
                df = df[~df.index.duplicated(keep='last')]  # Remove duplicates
            
            # Save the data
            self._save_data(symbol, df)
            
            # Update metadata
            self.metadata["symbols_status"][symbol] = {
                "last_update": datetime.now().isoformat(),
                "records_count": len(df),
                "date_range": f"{df.index.min().date()} to {df.index.max().date()}"
            }
            
            return True
            
        except Exception as e:
            logger.error(f"Failed to download data for {symbol}: {e}")
            return False
    
    def download_all_data(self, start_date: str = "2019-01-01", 
                         end_date: str = None, force_full: bool = False) -> Dict[str, bool]:
        """Download data for all symbols."""
        if end_date is None:
            end_date = datetime.now().strftime('%Y-%m-%d')
        
        logger.info(f"Starting data download from {start_date} to {end_date}")
        logger.info(f"Force full download: {force_full}")
        
        results = {}
        successful_downloads = 0
        
        for i, symbol in enumerate(NIFTY_50_SYMBOLS, 1):
            logger.info(f"Processing {symbol} ({i}/{len(NIFTY_50_SYMBOLS)})")
            
            success = self._download_symbol_data(symbol, start_date, end_date, force_full)
            results[symbol] = success
            
            if success:
                successful_downloads += 1
            
            # Add small delay to avoid rate limiting
            time.sleep(0.1)
        
        # Update metadata
        self.metadata["last_update"] = datetime.now().isoformat()
        self.metadata["total_downloads"] += successful_downloads
        if force_full:
            self.metadata["last_full_download"] = datetime.now().isoformat()
        
        self._save_metadata()
        
        logger.info(f"Download completed: {successful_downloads}/{len(NIFTY_50_SYMBOLS)} symbols successful")
        return results
    
    def get_data_summary(self) -> Dict:
        """Get summary of downloaded data."""
        summary = {
            "total_symbols": len(NIFTY_50_SYMBOLS),
            "downloaded_symbols": 0,
            "date_ranges": {},
            "total_records": 0,
            "last_update": self.metadata.get("last_update"),
            "missing_symbols": []
        }
        
        for symbol in NIFTY_50_SYMBOLS:
            file_path = self.data_dir / f"{symbol}_historical.parquet"
            if file_path.exists():
                try:
                    df = pd.read_parquet(file_path)
                    summary["downloaded_symbols"] += 1
                    summary["total_records"] += len(df)
                    summary["date_ranges"][symbol] = {
                        "start": df.index.min().strftime('%Y-%m-%d'),
                        "end": df.index.max().strftime('%Y-%m-%d'),
                        "records": len(df)
                    }
                except Exception as e:
                    logger.warning(f"Failed to read data for {symbol}: {e}")
                    summary["missing_symbols"].append(symbol)
            else:
                summary["missing_symbols"].append(symbol)
        
        return summary
    
    def create_combined_dataset(self) -> pd.DataFrame:
        """Create a combined dataset from all symbols."""
        logger.info("Creating combined dataset...")
        
        all_data = []
        for symbol in NIFTY_50_SYMBOLS:
            file_path = self.data_dir / f"{symbol}_historical.parquet"
            if file_path.exists():
                try:
                    df = pd.read_parquet(file_path)
                    all_data.append(df)
                except Exception as e:
                    logger.warning(f"Failed to load {symbol}: {e}")
        
        if not all_data:
            logger.error("No data available to combine")
            return pd.DataFrame()
        
        combined_df = pd.concat(all_data, ignore_index=True)
        combined_df = combined_df.sort_values(['symbol', 'date'])
        
        # Save combined dataset
        combined_file = self.data_dir / "nifty_50_combined.parquet"
        combined_df.to_parquet(combined_file, index=False)
        
        logger.info(f"Combined dataset created with {len(combined_df)} records")
        return combined_df

def main():
    parser = argparse.ArgumentParser(description="Download historical NIFTY 50 data")
    parser.add_argument("--start-date", default="2019-01-01", help="Start date (YYYY-MM-DD)")
    parser.add_argument("--end-date", help="End date (YYYY-MM-DD), defaults to today")
    parser.add_argument("--force-full", action="store_true", help="Force full download (ignore existing data)")
    parser.add_argument("--data-dir", default="data/historical", help="Data directory")
    parser.add_argument("--summary", action="store_true", help="Show data summary only")
    parser.add_argument("--combine", action="store_true", help="Create combined dataset")
    
    args = parser.parse_args()
    
    downloader = HistoricalDataDownloader(data_dir=args.data_dir)
    
    if args.summary:
        summary = downloader.get_data_summary()
        print("\n=== Data Summary ===")
        print(f"Total symbols: {summary['total_symbols']}")
        print(f"Downloaded symbols: {summary['downloaded_symbols']}")
        print(f"Missing symbols: {len(summary['missing_symbols'])}")
        print(f"Total records: {summary['total_records']:,}")
        print(f"Last update: {summary['last_update']}")
        
        if summary['missing_symbols']:
            print(f"\nMissing symbols: {', '.join(summary['missing_symbols'])}")
        
        return
    
    if args.combine:
        combined_df = downloader.create_combined_dataset()
        if not combined_df.empty:
            print(f"Combined dataset created with {len(combined_df)} records")
        return
    
    # Download data
    results = downloader.download_all_data(
        start_date=args.start_date,
        end_date=args.end_date,
        force_full=args.force_full
    )
    
    # Print results
    successful = sum(1 for success in results.values() if success)
    failed = len(results) - successful
    
    print(f"\n=== Download Results ===")
    print(f"Successful: {successful}")
    print(f"Failed: {failed}")
    
    if failed > 0:
        failed_symbols = [symbol for symbol, success in results.items() if not success]
        print(f"Failed symbols: {', '.join(failed_symbols)}")

if __name__ == "__main__":
    main()
