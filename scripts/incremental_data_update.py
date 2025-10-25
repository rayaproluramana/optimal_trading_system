#!/usr/bin/env python3
"""
Incremental Data Updater
Downloads only new data since last update
"""

import sys
from pathlib import Path
import argparse
from datetime import datetime, timedelta
import logging

# Add project root to path
sys.path.append(str(Path(__file__).parent.parent))

from scripts.download_historical_data import HistoricalDataDownloader

# Setup logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

def main():
    parser = argparse.ArgumentParser(description="Update historical data incrementally")
    parser.add_argument("--data-dir", default="data/historical", help="Data directory")
    parser.add_argument("--days-back", type=int, default=7, help="Days to look back for updates")
    parser.add_argument("--force", action="store_true", help="Force update even if data seems current")
    
    args = parser.parse_args()
    
    logger.info("Starting incremental data update...")
    
    # Calculate date range
    end_date = datetime.now().strftime('%Y-%m-%d')
    start_date = (datetime.now() - timedelta(days=args.days_back)).strftime('%Y-%m-%d')
    
    logger.info(f"Updating data from {start_date} to {end_date}")
    
    # Initialize downloader
    downloader = HistoricalDataDownloader(data_dir=args.data_dir)
    
    # Check current status
    summary = downloader.get_data_summary()
    logger.info(f"Current status: {summary['downloaded_symbols']}/{summary['total_symbols']} symbols")
    
    # Download incremental updates
    results = downloader.download_all_data(
        start_date=start_date,
        end_date=end_date,
        force_full=False
    )
    
    # Report results
    successful = sum(1 for success in results.values() if success)
    failed = len(results) - successful
    
    logger.info(f"Incremental update completed: {successful} successful, {failed} failed")
    
    if failed > 0:
        failed_symbols = [symbol for symbol, success in results.items() if not success]
        logger.warning(f"Failed symbols: {', '.join(failed_symbols)}")
    
    # Create updated combined dataset
    logger.info("Updating combined dataset...")
    combined_df = downloader.create_combined_dataset()
    
    if not combined_df.empty:
        logger.info(f"Combined dataset updated with {len(combined_df)} total records")
    
    logger.info("Incremental update completed successfully!")

if __name__ == "__main__":
    main()

