#!/usr/bin/env python3
"""Test yfinance availability"""

try:
    import yfinance
    print("yfinance is available")
    print("Testing connection...")
    import pandas as pd
    from core_functionality.providers.yf_nse import test_connection
    if test_connection("RELIANCE"):
        print("Yahoo Finance connection working")
    else:
        print("Yahoo Finance connection failed")
except ImportError:
    print("yfinance not installed")
    print("Install with: pip install yfinance")
except Exception as e:
    print(f"Error: {e}")
