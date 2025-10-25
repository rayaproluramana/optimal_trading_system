#!/usr/bin/env python3
"""
Data Freshness Helper
=====================

Simple helper to check data freshness with ASCII/UTF-8 safe output.
"""

import pandas as pd
import datetime as dt
import sys
from pathlib import Path


def check_data_freshness(data_path: str = "data/eod_prices.parquet") -> bool:
    """
    Check if latest EOD date equals today's trade date.
    
    Args:
        data_path: Path to EOD data file
        
    Returns:
        True if data is fresh, False otherwise
    """
    try:
        # Try parquet first, then CSV fallback
        if Path(data_path).exists():
            df = pd.read_parquet(data_path)
        else:
            csv_path = data_path.replace('.parquet', '.csv')
            if Path(csv_path).exists():
                df = pd.read_csv(csv_path)
            else:
                print(f"ERROR: No data file found at {data_path}")
                return False
        
        # Check latest date
        if 'date' not in df.columns:
            print("ERROR: No date column found in data")
            return False
        
        latest = pd.to_datetime(df["date"]).max().date()
        today = dt.date.today()
        
        if latest == today:
            print(f"PASS: Data is fresh - latest={latest}, expected={today}")
            return True
        else:
            print(f"STALE DATA: latest={latest}, expected={today}")
            return False
            
    except Exception as e:
        print(f"ERROR: Failed to check data freshness: {e}")
        return False


def main():
    """Main function for data freshness check."""
    data_path = sys.argv[1] if len(sys.argv) > 1 else "data/eod_prices.parquet"
    
    is_fresh = check_data_freshness(data_path)
    
    if is_fresh:
        sys.exit(0)
    else:
        sys.exit(1)


if __name__ == "__main__":
    main()


