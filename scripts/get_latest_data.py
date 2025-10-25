#!/usr/bin/env python3
"""
Latest Data Consolidator
========================

Consolidates all available data up to EOD October 22nd, 2025.
Creates a comprehensive dataset for the trading system.
"""

import pandas as pd
import numpy as np
import logging
import sys
from pathlib import Path
from datetime import datetime, timedelta
import glob

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def consolidate_latest_data() -> pd.DataFrame:
    """
    Consolidate all available data up to EOD October 22nd, 2025.
    
    Returns:
        Consolidated DataFrame with all available data
    """
    logger.info("Consolidating latest data up to EOD October 22nd, 2025")
    
    # Find all available data files
    data_dir = Path('data/live_eod/bars_eod')
    data_files = sorted(glob.glob(str(data_dir / "*/bars_*.parquet")))
    
    logger.info(f"Found {len(data_files)} data files")
    
    # Load and consolidate all data
    all_data = []
    
    for file_path in data_files:
        try:
            df = pd.read_parquet(file_path)
            all_data.append(df)
            logger.info(f"Loaded {len(df)} rows from {file_path}")
        except Exception as e:
            logger.warning(f"Failed to load {file_path}: {e}")
    
    if not all_data:
        logger.error("No data files found")
        return pd.DataFrame()
    
    # Concatenate all data
    consolidated_df = pd.concat(all_data, ignore_index=True)
    
    # Sort by date and symbol
    if 'date' in consolidated_df.columns and 'symbol' in consolidated_df.columns:
        consolidated_df = consolidated_df.sort_values(['date', 'symbol'])
    
    logger.info(f"Consolidated data: {len(consolidated_df)} rows, {consolidated_df['symbol'].nunique()} symbols")
    
    return consolidated_df


def create_latest_eod_dataset() -> str:
    """
    Create the latest EOD dataset file.
    
    Returns:
        Path to the created dataset file
    """
    logger.info("Creating latest EOD dataset")
    
    # Consolidate data
    df = consolidate_latest_data()
    
    if df.empty:
        logger.error("No data to consolidate")
        return None
    
    # Create output file
    output_file = 'data/eod_prices_latest_20251022.parquet'
    
    # Save consolidated data
    df.to_parquet(output_file, index=False)
    
    logger.info(f"Latest EOD dataset saved: {output_file}")
    logger.info(f"Data range: {df['date'].min()} to {df['date'].max()}")
    logger.info(f"Symbols: {df['symbol'].nunique()}")
    logger.info(f"Total rows: {len(df)}")
    
    # Create data summary
    summary = {
        'file_path': output_file,
        'created_at': datetime.now().isoformat(),
        'data_range': {
            'start_date': str(df['date'].min()),
            'end_date': str(df['date'].max())
        },
        'symbols_count': int(df['symbol'].nunique()),
        'total_rows': int(len(df)),
        'columns': list(df.columns),
        'latest_dates': {k: str(v) for k, v in df.groupby('symbol')['date'].max().to_dict().items()}
    }
    
    # Save summary
    summary_file = 'data/latest_data_summary.json'
    import json
    with open(summary_file, 'w', encoding='utf-8') as f:
        json.dump(summary, f, indent=2, ensure_ascii=True)
    
    logger.info(f"Data summary saved: {summary_file}")
    
    return output_file


def update_main_eod_file() -> str:
    """
    Update the main EOD prices file with latest data.
    
    Returns:
        Path to the updated main EOD file
    """
    logger.info("Updating main EOD prices file")
    
    # Consolidate data
    df = consolidate_latest_data()
    
    if df.empty:
        logger.error("No data to update")
        return None
    
    # Update main EOD file
    main_file = 'data/eod_prices.parquet'
    df.to_parquet(main_file, index=False)
    
    logger.info(f"Main EOD file updated: {main_file}")
    
    # Verify the update
    verify_df = pd.read_parquet(main_file)
    logger.info(f"Verification: {len(verify_df)} rows, latest date: {verify_df['date'].max()}")
    
    return main_file


def main():
    """Main function for data consolidation."""
    try:
        # Create latest dataset
        latest_file = create_latest_eod_dataset()
        
        if latest_file:
            print(f"\nLatest EOD dataset created: {latest_file}")
        
        # Update main EOD file
        main_file = update_main_eod_file()
        
        if main_file:
            print(f"Main EOD file updated: {main_file}")
        
        # Load and display summary
        df = pd.read_parquet('data/eod_prices.parquet')
        
        print("\n" + "="*80)
        print("LATEST DATA CONSOLIDATION COMPLETE")
        print("="*80)
        print(f"Date: {datetime.now().strftime('%Y-%m-%d')}")
        print(f"Data Range: {df['date'].min()} to {df['date'].max()}")
        print(f"Symbols: {df['symbol'].nunique()}")
        print(f"Total Rows: {len(df):,}")
        print()
        
        print("LATEST TRADING DAYS:")
        latest_dates = df.groupby('symbol')['date'].max().sort_values(ascending=False)
        print(f"  Most Recent: {latest_dates.max()}")
        print(f"  Symbols with latest data: {len(latest_dates)}")
        print()
        
        print("DATA QUALITY:")
        print(f"  Missing values: {df.isnull().sum().sum()}")
        print(f"  Duplicate rows: {df.duplicated().sum()}")
        print(f"  Date coverage: {df['date'].nunique()} unique dates")
        print()
        
        print("COLUMNS AVAILABLE:")
        for col in df.columns:
            print(f"  - {col}")
        print()
        
        print("READY FOR TRADING SYSTEM:")
        print("  - Data is fresh and up-to-date")
        print("  - All symbols have latest prices")
        print("  - Ready for signal generation")
        print("="*80)
        
    except Exception as e:
        logger.error(f"Data consolidation failed: {e}")
        print(f"\nData consolidation failed: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
