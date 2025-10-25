#!/usr/bin/env python3
"""
Download NIFTY 200 Historical Data
==================================

Downloads historical data for all NIFTY 200 symbols to enable large universe trading.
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

# Add project root to path
sys.path.append(str(Path(__file__).parent.parent))

from core_functionality.universe_registry import load_universe

class Nifty200DataDownloader:
    """Downloads historical data for NIFTY 200 universe."""
    
    def __init__(self, data_dir: str = "data/historical"):
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(exist_ok=True)
        self.metadata_file = self.data_dir / "nifty200_metadata.json"
        
    def download_all_symbols(self, start_date: str = "2019-01-01", end_date: str = None):
        """Download historical data for all NIFTY 200 symbols."""
        if end_date is None:
            end_date = datetime.now().strftime('%Y-%m-%d')
        
        # Get NIFTY 200 symbols
        symbols = load_universe('nifty_200')
        logger.info(f"Downloading data for {len(symbols)} NIFTY 200 symbols")
        
        successful = 0
        failed = 0
        results = {}
        
        for i, symbol in enumerate(symbols, 1):
            logger.info(f"Processing {symbol} ({i}/{len(symbols)})")
            
            try:
                # Download data
                data = self._download_symbol_data(symbol, start_date, end_date)
                
                if data is not None and not data.empty:
                    # Save to file
                    file_path = self.data_dir / f"{symbol}_historical.parquet"
                    data.to_parquet(file_path)
                    
                    results[symbol] = {
                        'status': 'success',
                        'records': len(data),
                        'start_date': data.index.min().strftime('%Y-%m-%d'),
                        'end_date': data.index.max().strftime('%Y-%m-%d'),
                        'file_path': str(file_path)
                    }
                    successful += 1
                    logger.info(f"Saved {len(data)} records for {symbol}")
                else:
                    results[symbol] = {'status': 'failed', 'error': 'No data returned'}
                    failed += 1
                    logger.warning(f"No data returned for {symbol}")
                    
            except Exception as e:
                results[symbol] = {'status': 'failed', 'error': str(e)}
                failed += 1
                logger.error(f"Failed to download {symbol}: {e}")
            
            # Rate limiting
            time.sleep(0.1)
        
        # Save metadata
        metadata = {
            'download_date': datetime.now().isoformat(),
            'start_date': start_date,
            'end_date': end_date,
            'total_symbols': len(symbols),
            'successful': successful,
            'failed': failed,
            'results': results
        }
        
        with open(self.metadata_file, 'w') as f:
            json.dump(metadata, f, indent=2)
        
        logger.info(f"Download completed: {successful}/{len(symbols)} symbols successful")
        return metadata
    
    def _download_symbol_data(self, symbol: str, start_date: str, end_date: str) -> Optional[pd.DataFrame]:
        """Download data for a single symbol."""
        try:
            # Download from yfinance
            ticker = yf.Ticker(symbol)
            data = ticker.history(start=start_date, end=end_date)
            
            if data.empty:
                return None
            
            # Clean and standardize data
            data = data.dropna()
            data.columns = data.columns.str.lower()
            
            # Ensure required columns
            required_cols = ['open', 'high', 'low', 'close', 'volume']
            if not all(col in data.columns for col in required_cols):
                logger.warning(f"Missing required columns for {symbol}: {data.columns.tolist()}")
                return None
            
            # Add adj_close if not present
            if 'adj close' in data.columns:
                data['adj_close'] = data['adj close']
            else:
                data['adj_close'] = data['close']
            
            # Remove adj close column if it exists
            if 'adj close' in data.columns:
                data = data.drop('adj close', axis=1)
            
            return data
            
        except Exception as e:
            logger.error(f"Error downloading {symbol}: {e}")
            return None
    
    def get_summary(self) -> Dict:
        """Get summary of downloaded data."""
        if not self.metadata_file.exists():
            return {'error': 'No metadata file found'}
        
        with open(self.metadata_file, 'r') as f:
            metadata = json.load(f)
        
        return {
            'total_symbols': metadata['total_symbols'],
            'successful': metadata['successful'],
            'failed': metadata['failed'],
            'success_rate': f"{metadata['successful']/metadata['total_symbols']*100:.1f}%",
            'download_date': metadata['download_date'],
            'date_range': f"{metadata['start_date']} to {metadata['end_date']}"
        }

def main():
    parser = argparse.ArgumentParser(description="Download NIFTY 200 historical data")
    parser.add_argument("--start-date", default="2019-01-01", help="Start date (YYYY-MM-DD)")
    parser.add_argument("--end-date", help="End date (YYYY-MM-DD)")
    parser.add_argument("--summary", action="store_true", help="Show summary of existing data")
    
    args = parser.parse_args()
    
    downloader = Nifty200DataDownloader()
    
    if args.summary:
        summary = downloader.get_summary()
        if 'error' in summary:
            print(f"Error: {summary['error']}")
        else:
            print("NIFTY 200 Data Summary:")
            print("=" * 40)
            for key, value in summary.items():
                print(f"{key}: {value}")
    else:
        print("Starting NIFTY 200 data download...")
        print(f"Date range: {args.start_date} to {args.end_date or 'today'}")
        print("This may take several minutes...")
        
        metadata = downloader.download_all_symbols(args.start_date, args.end_date)
        
        print("\nDownload Results:")
        print("=" * 40)
        print(f"Total symbols: {metadata['total_symbols']}")
        print(f"Successful: {metadata['successful']}")
        print(f"Failed: {metadata['failed']}")
        print(f"Success rate: {metadata['successful']/metadata['total_symbols']*100:.1f}%")

if __name__ == "__main__":
    main()

