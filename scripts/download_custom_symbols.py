#!/usr/bin/env python3
"""
Download Custom Symbols Data
============================

Download historical data for specific symbols not in the standard NIFTY 50 universe.
"""

import argparse
import logging
import sys
from pathlib import Path
from datetime import datetime, timedelta
import pandas as pd
import yfinance as yf

# Add project root to path
sys.path.append(str(Path(__file__).parent.parent))

# Setup logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


def download_symbol_data(symbol: str, start_date: str, end_date: str, data_dir: Path) -> bool:
    """
    Download historical data for a single symbol.
    
    Args:
        symbol: Symbol to download (e.g., "QPOWER.NS")
        start_date: Start date (YYYY-MM-DD)
        end_date: End date (YYYY-MM-DD)
        data_dir: Directory to save data
        
    Returns:
        True if successful, False otherwise
    """
    try:
        logger.info(f"Downloading data for {symbol} from {start_date} to {end_date}")
        
        # Download data using yfinance
        ticker = yf.Ticker(symbol)
        data = ticker.history(start=start_date, end=end_date)
        
        if data.empty:
            logger.warning(f"No data found for {symbol}")
            return False
        
        # Save to parquet file
        output_file = data_dir / f"{symbol}_historical.parquet"
        data.to_parquet(output_file)
        
        logger.info(f"Successfully downloaded {len(data)} records for {symbol}")
        logger.info(f"Data saved to: {output_file}")
        
        return True
        
    except Exception as e:
        logger.error(f"Failed to download data for {symbol}: {e}")
        return False


def main():
    parser = argparse.ArgumentParser(description="Download historical data for custom symbols")
    parser.add_argument("--symbols", nargs="+", required=True, help="Symbols to download (e.g., QPOWER.NS PARAS.NS)")
    parser.add_argument("--start-date", default="2019-01-01", help="Start date (YYYY-MM-DD)")
    parser.add_argument("--end-date", default=None, help="End date (YYYY-MM-DD), defaults to today")
    parser.add_argument("--data-dir", default="data/historical", help="Data directory")
    parser.add_argument("--force-full", action="store_true", help="Force full download (ignore existing data)")
    
    args = parser.parse_args()
    
    # Set end date to today if not provided
    if args.end_date is None:
        args.end_date = datetime.now().strftime('%Y-%m-%d')
    
    # Create data directory
    data_dir = Path(args.data_dir)
    data_dir.mkdir(parents=True, exist_ok=True)
    
    logger.info(f"Starting download for symbols: {args.symbols}")
    logger.info(f"Date range: {args.start_date} to {args.end_date}")
    logger.info(f"Data directory: {data_dir}")
    
    successful_downloads = 0
    failed_downloads = 0
    
    for symbol in args.symbols:
        # Check if data already exists (unless force-full is specified)
        output_file = data_dir / f"{symbol}_historical.parquet"
        if output_file.exists() and not args.force_full:
            logger.info(f"Data already exists for {symbol}, skipping (use --force-full to overwrite)")
            continue
        
        if download_symbol_data(symbol, args.start_date, args.end_date, data_dir):
            successful_downloads += 1
        else:
            failed_downloads += 1
    
    logger.info(f"Download completed: {successful_downloads} successful, {failed_downloads} failed")
    
    # Show summary
    if successful_downloads > 0:
        logger.info("\nData summary:")
        for symbol in args.symbols:
            output_file = data_dir / f"{symbol}_historical.parquet"
            if output_file.exists():
                try:
                    df = pd.read_parquet(output_file)
                    logger.info(f"{symbol}: {len(df)} records, {df.index.min().date()} to {df.index.max().date()}")
                except Exception as e:
                    logger.warning(f"Could not read summary for {symbol}: {e}")


if __name__ == "__main__":
    main()

