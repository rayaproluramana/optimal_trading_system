#!/usr/bin/env python3
"""Debug yfinance fetch_eod"""

import pandas as pd
import sys
import os

# Add the project root to the Python path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '.')))

from core_functionality.providers.yf_nse import fetch_eod

# Test the fetch_eod function directly
try:
    print("Testing fetch_eod function...")
    start_utc = pd.Timestamp('2025-10-15', tz='UTC')
    end_utc = pd.Timestamp('2025-10-17', tz='UTC')
    
    result = fetch_eod("RELIANCE", start_utc, end_utc)
    print("Fetch successful!")
    print("Result shape:", result.shape)
    print("Result columns:", result.columns.tolist())
    print("Result:")
    print(result)
    print("Result dtypes:")
    print(result.dtypes)
    
except Exception as e:
    print(f"Fetch failed: {e}")
    import traceback
    traceback.print_exc()



