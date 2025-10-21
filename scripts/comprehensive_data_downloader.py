#!/usr/bin/env python3
"""
Comprehensive Historical Data Downloader for NIFTY 200
======================================================

Downloads complete historical data for all NIFTY 200 symbols from 2019-01-01 to current date.
This will maximize our breakout detection capabilities.
"""

import yfinance as yf
import pandas as pd
from pathlib import Path
from datetime import datetime
import logging
import argparse
from typing import List, Dict, Optional
import time
import sys

# Add project root to path
sys.path.append(str(Path(__file__).parent.parent))

# Setup logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class ComprehensiveDataDownloader:
    def __init__(self, universe: str = "nifty_200", start_date: str = "2019-01-01", 
                 end_date: str = None, data_dir: str = "data/historical"):
        self.universe = universe
        self.start_date = start_date
        self.end_date = end_date if end_date else datetime.now().strftime('%Y-%m-%d')
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(parents=True, exist_ok=True)
        
        # Load universe symbols
        from core_functionality.universe_registry import load_universe
        self.symbols = load_universe(universe)
        logger.info(f"Loaded {len(self.symbols)} symbols from {universe} universe")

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

    def _needs_full_download(self, symbol: str) -> bool:
        """Check if symbol needs full historical data download."""
        existing_data = self._get_existing_data(symbol)
        if existing_data is None:
            return True
        
        # Check if we have sufficient historical data
        if len(existing_data) < 1000:  # Less than ~4 years of data
            return True
        
        # Check if data starts from 2019
        start_date = pd.to_datetime(self.start_date)
        if existing_data.index.min() > start_date:
            return True
        
        return False

    def download_symbol_data(self, symbol: str, force_full: bool = False) -> Dict:
        """Download historical data for a single symbol."""
        result = {
            'symbol': symbol,
            'success': False,
            'records': 0,
            'start_date': None,
            'end_date': None,
            'error': None
        }
        
        try:
            logger.info(f"Downloading data for {symbol} from {self.start_date} to {self.end_date}")
            
            # Download data from yfinance
            ticker = yf.Ticker(symbol)
            df = ticker.history(start=self.start_date, end=self.end_date)
            
            if df.empty:
                logger.warning(f"No data found for {symbol}")
                result['error'] = "No data found"
                return result
            
            # Clean and format the data
            df.index.name = 'date'
            df = df.reset_index()
            df['date'] = pd.to_datetime(df['date'])
            df = df.set_index('date')
            
            # Normalize column names to lowercase
            df.columns = df.columns.str.lower()
            
            # Add adj_close column if not present
            if 'adj close' in df.columns:
                df['adj_close'] = df['adj close']
            elif 'close' in df.columns:
                df['adj_close'] = df['close']
            
            # Save to parquet
            file_path = self.data_dir / f"{symbol}_historical.parquet"
            df.to_parquet(file_path)
            
            result.update({
                'success': True,
                'records': len(df),
                'start_date': df.index.min().strftime('%Y-%m-%d'),
                'end_date': df.index.max().strftime('%Y-%m-%d')
            })
            
            logger.info(f"Successfully downloaded {len(df)} records for {symbol}")
            logger.info(f"Date range: {df.index.min().strftime('%Y-%m-%d')} to {df.index.max().strftime('%Y-%m-%d')}")
            
        except Exception as e:
            logger.error(f"Failed to download data for {symbol}: {e}")
            result['error'] = str(e)
        
        return result

    def download_all_symbols(self, force_full: bool = False, max_workers: int = 5) -> Dict:
        """Download historical data for all symbols in the universe."""
        logger.info(f"Starting comprehensive download for {len(self.symbols)} symbols")
        logger.info(f"Date range: {self.start_date} to {self.end_date}")
        logger.info(f"Force full download: {force_full}")
        
        results = {}
        successful_downloads = 0
        failed_downloads = 0
        skipped_downloads = 0
        
        for i, symbol in enumerate(self.symbols, 1):
            logger.info(f"Processing {symbol} ({i}/{len(self.symbols)})")
            
            # Check if we need to download
            if not force_full and not self._needs_full_download(symbol):
                logger.info(f"Skipping {symbol} - already has sufficient historical data")
                skipped_downloads += 1
                continue
            
            # Download data
            result = self.download_symbol_data(symbol, force_full)
            results[symbol] = result
            
            if result['success']:
                successful_downloads += 1
            else:
                failed_downloads += 1
            
            # Add small delay to avoid rate limiting
            time.sleep(0.1)
        
        # Summary
        logger.info(f"\nDownload Summary:")
        logger.info(f"Total symbols: {len(self.symbols)}")
        logger.info(f"Successful downloads: {successful_downloads}")
        logger.info(f"Failed downloads: {failed_downloads}")
        logger.info(f"Skipped downloads: {skipped_downloads}")
        
        return results

    def verify_data_coverage(self) -> Dict:
        """Verify data coverage after download."""
        logger.info("Verifying data coverage...")
        
        coverage_stats = {
            'total_symbols': len(self.symbols),
            'files_found': 0,
            'sufficient_data': 0,
            'full_historical': 0,
            'insufficient_data': 0,
            'missing_files': 0
        }
        
        for symbol in self.symbols:
            file_path = self.data_dir / f"{symbol}_historical.parquet"
            if file_path.exists():
                coverage_stats['files_found'] += 1
                try:
                    df = pd.read_parquet(file_path)
                    record_count = len(df)
                    
                    if record_count >= 50:
                        coverage_stats['sufficient_data'] += 1
                    
                    if record_count >= 1000:
                        coverage_stats['full_historical'] += 1
                    else:
                        coverage_stats['insufficient_data'] += 1
                        
                except Exception as e:
                    logger.warning(f"Failed to read {symbol}: {e}")
            else:
                coverage_stats['missing_files'] += 1
        
        logger.info(f"Coverage Statistics:")
        logger.info(f"Files found: {coverage_stats['files_found']}/{coverage_stats['total_symbols']}")
        logger.info(f"Sufficient data (≥50 records): {coverage_stats['sufficient_data']}")
        logger.info(f"Full historical (≥1000 records): {coverage_stats['full_historical']}")
        logger.info(f"Insufficient data: {coverage_stats['insufficient_data']}")
        logger.info(f"Missing files: {coverage_stats['missing_files']}")
        
        return coverage_stats

def main():
    parser = argparse.ArgumentParser(description="Comprehensive Historical Data Downloader for NIFTY 200")
    parser.add_argument("--universe", type=str, default="nifty_200", help="Universe to download")
    parser.add_argument("--start-date", type=str, default="2019-01-01", help="Start date (YYYY-MM-DD)")
    parser.add_argument("--end-date", type=str, default=None, help="End date (YYYY-MM-DD), defaults to today")
    parser.add_argument("--force-full", action="store_true", help="Force full download for all symbols")
    parser.add_argument("--data-dir", type=str, default="data/historical", help="Data directory")
    parser.add_argument("--verify-only", action="store_true", help="Only verify existing data coverage")
    
    args = parser.parse_args()

    downloader = ComprehensiveDataDownloader(
        universe=args.universe,
        start_date=args.start_date,
        end_date=args.end_date,
        data_dir=args.data_dir
    )

    if args.verify_only:
        downloader.verify_data_coverage()
    else:
        # Download data
        results = downloader.download_all_symbols(force_full=args.force_full)
        
        # Verify coverage
        coverage = downloader.verify_data_coverage()
        
        logger.info("Comprehensive data download completed!")

if __name__ == "__main__":
    main()
