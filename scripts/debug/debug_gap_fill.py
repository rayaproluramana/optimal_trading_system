#!/usr/bin/env python3
"""Debug gap-fill issue"""

import pandas as pd
import sys
import os

# Add the project root to the Python path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '.')))

from core_functionality.gap_fill import gap_fill_prices
from core_functionality.providers.yf_nse import fetch_eod

# Create a test DataFrame
test_data = pd.DataFrame({
    'date': pd.date_range('2025-10-01', periods=5, freq='D'),
    'open': [100, 101, 102, 103, 104],
    'high': [105, 106, 107, 108, 109],
    'low': [95, 96, 97, 98, 99],
    'close': [102, 103, 104, 105, 106],
    'volume': [1000, 1100, 1200, 1300, 1400]
})

print("Test DataFrame:")
print(test_data)
print("\nColumns:", test_data.columns.tolist())
print("Data types:", test_data.dtypes)

try:
    print("\nTesting gap-fill...")
    result = gap_fill_prices(test_data, fetch_eod, "RELIANCE", max_days=5)
    print("Gap-fill successful!")
    print("Result shape:", result.shape)
except Exception as e:
    print(f"Gap-fill failed: {e}")
    import traceback
    traceback.print_exc()



