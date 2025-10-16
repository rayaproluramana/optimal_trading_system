#!/usr/bin/env python3
"""
Comprehensive NSE Symbol Fetcher
Fetches all valid NSE symbols from official sources and validates them
"""

import requests
import pandas as pd
import yfinance as yf
from datetime import datetime, timedelta, timezone
import logging
import time
from concurrent.futures import ThreadPoolExecutor
import os

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def fetch_nse_symbols():
    """Fetch NSE symbols from official sources"""
    
    # NSE official URLs for equity symbols
    urls = [
        "https://www.nseindia.com/api/equity-stockIndices?index=SECURITIES%20IN%20F%26O",
        "https://www.nseindia.com/api/equity-stockIndices?index=NIFTY%20500",
        "https://www.nseindia.com/api/equity-stockIndices?index=NIFTY%20SMALLCAP%20100",
        "https://www.nseindia.com/api/equity-stockIndices?index=NIFTY%20MIDCAP%20100"
    ]
    
    symbols = set()
    
    for url in urls:
        try:
            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
                'Accept': 'application/json',
                'Referer': 'https://www.nseindia.com/'
            }
            
            response = requests.get(url, headers=headers, timeout=10)
            if response.status_code == 200:
                data = response.json()
                for item in data.get('data', []):
                    symbol = item.get('symbol', '')
                    if symbol and symbol not in ['NIFTY', 'BANKNIFTY']:
                        symbols.add(symbol)
                logger.info(f"Fetched {len(data.get('data', []))} symbols from {url}")
            else:
                logger.warning(f"Failed to fetch from {url}: {response.status_code}")
                
        except Exception as e:
            logger.error(f"Error fetching from {url}: {e}")
        
        time.sleep(1)  # Rate limiting
    
    # Add comprehensive manual list as fallback
    manual_symbols = [
        # Large Cap
        "RELIANCE", "TCS", "HDFCBANK", "INFY", "HINDUNILVR", "ICICIBANK", "KOTAKBANK", 
        "ITC", "SBIN", "BHARTIARTL", "LT", "ASIANPAINT", "MARUTI", "AXISBANK", "SUNPHARMA",
        "TITAN", "NESTLEIND", "ULTRACEMCO", "WIPRO", "POWERGRID", "NTPC", "ONGC",
        "COALINDIA", "TATAMOTORS", "BAJFINANCE", "HCLTECH", "DRREDDY", "CIPLA", "BRITANNIA",
        "TECHM", "TATASTEEL", "JSWSTEEL", "HINDALCO", "VEDL", "GRASIM", "EICHERMOT",
        "M&M", "BAJAJ-AUTO", "HEROMOTOCO", "ADANIPORTS", "ADANIGREEN", "ADANITRANS",
        "ADANIPOWER", "APOLLOHOSP", "BAJAJHLDNG", "BAJAJFINSV", "DIVISLAB", "HDFCAMC",
        "HDFCLIFE", "INDUSINDBK", "JSWSTEEL", "LUPIN", "MARICO", "NMDC", "PIDILITIND",
        "PAGEIND", "RELAXO", "SHREECEM", "TATASTEEL", "TITAN", "ADANIPORTS", "ADANIGREEN",
        
        # Mid Cap
        "ABB", "ACC", "AMBUJACEM", "AUROPHARMA", "BANDHANBNK", "BERGEPAINT", "BIOCON",
        "BOSCHLTD", "CADILAHC", "CHOLAFIN", "COLPAL", "CONCOR", "CROMPTON", "DABUR",
        "DEEPAKFERT", "DLF", "FEDERALBNK", "GAIL", "GODREJCP", "GODREJPROP", "HAVELLS",
        "HDFC", "HINDZINC", "IDFCFIRSTB", "IGL", "INDIGO", "IRCTC", "JINDALSTEL",
        "LICHSGFIN", "MFSL", "MINDTREE", "MOTHERSON", "MRF", "MPHASIS", "MOTILALOFS",
        "NESTLEIND", "ORIENTELEC", "PERSISTENT", "PETRONET", "PFC", "PGHH", "POWERGRID",
        "RALLIS", "RBLBANK", "RECLTD", "SAIL", "SCHNEIDER", "SIEMENS", "SNOWMAN",
        "SPANDANA", "SUZLON", "TATACOMM", "TATACONSUM", "TATAPOWER", "TORNTPHARM",
        "TORNTPOWER", "TV18BRDCST", "UBL", "UPL", "VARDHMAN", "VGUARD", "VOLTAS",
        "WELSPUNIND", "WHIRLPOOL", "ZEEL", "ZOMATO", "PAYTM", "POLYCAB", "DIVISLAB",
        "BIOCON", "AUROPHARMA", "LUPIN", "CADILAHC", "GLENMARK", "TORNTPHARM",
        
        # Small Cap & Others
        "APOLLOTYRE", "ARVIND", "BOMDYEING", "RAYMOND", "TRIDENT", "WELSPUNIND",
        "KPRMILL", "VARDHMAN", "GRASIM", "ADITYABIRLA", "V-MART", "FABINDIA",
        "TRENT", "SHOPERSTOP", "PURAVANKARA", "MAHLIFE", "SOBHA", "BRIGADE",
        "GODREJPROP", "DLF", "PRESTIGE", "SUNTECK", "UPL", "RALLIS", "DEEPAKFERT",
        "CHAMBLFERT", "GSFC", "GNFC", "FACT", "RCF", "COALINDIA", "NMDC", "MOIL",
        "HINDZINC", "WELCORP", "LT", "NBCC", "HUDCO", "IRCON", "RVNL", "IRFC",
        "SJVN", "ADANIPORTS", "IRCON", "NBCC", "HUDCO", "RVNL", "IRFC", "SJVN"
    ]
    
    symbols.update(manual_symbols)
    
    logger.info(f"Total symbols collected: {len(symbols)}")
    return sorted(list(symbols))

def validate_symbol(symbol):
    """Validate a single symbol"""
    try:
        symbol_with_suffix = f"{symbol}.NS"
        ticker = yf.Ticker(symbol_with_suffix)
        
        # Get data for last 2 years
        end_date = datetime.now(timezone.utc)
        start_date = end_date - timedelta(days=730)
        
        hist = ticker.history(start=start_date, end=end_date)
        
        if hist.empty:
            return None
            
        # Check data quality
        data_points = len(hist)
        if data_points < 400:  # Less than 2 years of data
            return None
            
        # Check for recent data
        last_date = hist.index.max()
        days_since_last = (datetime.now(timezone.utc) - last_date).days
        if days_since_last > 30:
            return None
            
        # Check missing data
        missing_pct = hist['Close'].isna().sum() / len(hist) * 100
        if missing_pct > 5:
            return None
            
        return {
            'symbol': symbol,
            'data_points': data_points,
            'start_date': hist.index.min().strftime('%Y-%m-%d'),
            'end_date': hist.index.max().strftime('%Y-%m-%d'),
            'last_price': hist['Close'].iloc[-1]
        }
        
    except Exception as e:
        logger.debug(f"Error validating {symbol}: {e}")
        return None

def main():
    """Main function"""
    logger.info("Fetching comprehensive NSE symbols...")
    
    # Get all symbols
    all_symbols = fetch_nse_symbols()
    
    # Validate symbols in batches
    valid_symbols = []
    batch_size = 50
    max_workers = 10
    
    logger.info(f"Validating {len(all_symbols)} symbols...")
    
    for i in range(0, len(all_symbols), batch_size):
        batch = all_symbols[i:i + batch_size]
        
        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            results = list(executor.map(validate_symbol, batch))
        
        # Collect valid results
        for result in results:
            if result:
                valid_symbols.append(result['symbol'])
        
        logger.info(f"Processed batch {i//batch_size + 1}/{(len(all_symbols) + batch_size - 1)//batch_size}")
        time.sleep(1)  # Rate limiting
    
    # Save results
    with open('configs/universe_nse_100.txt', 'w') as f:
        for symbol in sorted(valid_symbols):
            f.write(f"{symbol}.NS\n")
    
    logger.info(f"Saved {len(valid_symbols)} valid symbols")
    print(f"SUCCESS: Found {len(valid_symbols)} valid NSE symbols")
    print(f"Symbols saved to: configs/universe_nse_100.txt")

if __name__ == "__main__":
    main()

