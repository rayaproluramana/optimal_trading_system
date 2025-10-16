#!/usr/bin/env python3
"""
Comprehensive Sector Categorization Script
Categorizes NSE symbols into appropriate sectors based on company names and business models
"""

import pandas as pd
import re
from pathlib import Path

def categorize_symbol(symbol):
    """Categorize a symbol based on its name and common patterns."""
    symbol_clean = symbol.replace('.NS', '').upper()
    
    # Banking & Financial Services
    if any(keyword in symbol_clean for keyword in [
        'BANK', 'HDFC', 'ICICI', 'AXIS', 'KOTAK', 'INDUS', 'FEDERAL', 'RBL', 'IDFC',
        'BANDHAN', 'AUBANK', 'BAJAJFINSV', 'BAJFINANCE', 'CHOLAFIN', 'LICHSGFIN',
        'MFSL', 'MOTILALOFS', 'PFC', 'RECLTD', 'HDFCAMC', 'ICICIGI'
    ]):
        return 'Banking'
    
    # IT & Technology
    if any(keyword in symbol_clean for keyword in [
        'TCS', 'INFY', 'HCL', 'WIPRO', 'TECHM', 'LTTS', 'MPHASIS', 'PERSISTENT',
        'COFORGE', 'MINDTREE', 'LTI', 'HEXAWARE', 'CYIENT', 'ZENSAR', 'KPITTECH'
    ]):
        return 'IT'
    
    # Energy & Oil & Gas
    if any(keyword in symbol_clean for keyword in [
        'RELIANCE', 'ONGC', 'IOC', 'BPCL', 'HPCL', 'GAIL', 'PETRONET', 'ADANIGREEN',
        'ADANIPOWER', 'TATAPOWER', 'TORNTPOWER', 'SUZLON', 'CESC', 'POWERGRID',
        'NTPC', 'ADANIENSOL', 'ADANIENT', 'ADANIPORTS'
    ]):
        return 'Energy'
    
    # Auto & Transportation
    if any(keyword in symbol_clean for keyword in [
        'MARUTI', 'TATAMOTORS', 'BAJAJ-AUTO', 'HEROMOTOCO', 'EICHERMOT', 'M&M',
        'ASHOKLEY', 'BOSCHLTD', 'MOTHERSON', 'MRF', 'APOLLOTYRE', 'TVSMOTORS',
        'BHARATFORG', 'EXIDEIND', 'AMARA', 'BALKRISIND', 'ESCORTS', 'MAHINDCIE'
    ]):
        return 'Auto'
    
    # FMCG & Consumer Goods
    if any(keyword in symbol_clean for keyword in [
        'HINDUNILVR', 'ITC', 'NESTLEIND', 'BRITANNIA', 'DABUR', 'MARICO', 'COLPAL',
        'GODREJCP', 'PGHH', 'UBL', 'TATACONSUM', 'DIVISLAB', 'ALKEM', 'AUROPHARMA',
        'BIOCON', 'CIPLA', 'DRREDDY', 'GLENMARK', 'LUPIN', 'SUNPHARMA', 'TORNTPHARM'
    ]):
        return 'FMCG'
    
    # Pharma & Healthcare
    if any(keyword in symbol_clean for keyword in [
        'SUNPHARMA', 'CIPLA', 'DRREDDY', 'LUPIN', 'BIOCON', 'DIVISLAB', 'GLENMARK',
        'TORNTPHARM', 'AUROPHARMA', 'ALKEM', 'CADILA', 'REDINGTON', 'APOLLOHOSP',
        'FORTIS', 'NARAYANK', 'MAXHEALTH', 'STAR', 'LAXMIMACH'
    ]):
        return 'Pharma'
    
    # Metals & Mining
    if any(keyword in symbol_clean for keyword in [
        'TATASTEEL', 'JSWSTEEL', 'HINDALCO', 'VEDL', 'SAIL', 'JINDALSTEL', 'NMDC',
        'COALINDIA', 'HINDZINC', 'MOIL', 'WELCORP', 'NMDC', 'COALINDIA'
    ]):
        return 'Metals'
    
    # Real Estate & Construction
    if any(keyword in symbol_clean for keyword in [
        'DLF', 'GODREJPROP', 'MAHLIFE', 'PRESTIGE', 'SOBHA', 'SUNTECK', 'BRIGADE',
        'LT', 'IRCON', 'IRFC', 'RVNL', 'NBCC', 'HUDCO', 'CONCOR', 'MAHLOG',
        'BLUEDART', 'SNOWMAN', 'SPANDANA', 'IRCTC'
    ]):
        return 'Real Estate'
    
    # Telecom
    if any(keyword in symbol_clean for keyword in [
        'BHARTIARTL', 'TATACOMM', 'RCOM', 'RAILTEL', 'VODAFONE', 'IDEA'
    ]):
        return 'Telecom'
    
    # Media & Entertainment
    if any(keyword in symbol_clean for keyword in [
        'ZEEL', 'SUNTV', 'NETWORK18', 'DISHTV', 'BALAJI', 'PVR', 'INOX'
    ]):
        return 'Media'
    
    # Textiles
    if any(keyword in symbol_clean for keyword in [
        'ARVIND', 'KPRMILL', 'RAYMOND', 'TRIDENT', 'BOMDYEING', 'GRASIM',
        'WELSPUN', 'VARDHMAN', 'SPENTEX'
    ]):
        return 'Textiles'
    
    # Consumer Durables
    if any(keyword in symbol_clean for keyword in [
        'TITAN', 'WHIRLPOOL', 'VOLTAS', 'VGUARD', 'ORIENTELEC', 'AMBER',
        'BLUESTARCO', 'CROMPTON', 'HAVELLS', 'BAJAJHLDNG'
    ]):
        return 'Consumer Durables'
    
    # Cement & Construction Materials
    if any(keyword in symbol_clean for keyword in [
        'ULTRACEMCO', 'SHREECEM', 'AMBUJACEM', 'ACC', 'RAMCOCEM', 'HEIDELBERG',
        'JKLAKSHMI', 'ORIENTCEM', 'PRISM'
    ]):
        return 'Cement'
    
    # Chemicals & Fertilizers
    if any(keyword in symbol_clean for keyword in [
        'UPL', 'CHAMBLFERT', 'DEEPAKFERT', 'FACT', 'GNFC', 'GSFC', 'RALLIS',
        'RCF', 'COROMANDEL', 'NFL', 'KRIBHCO'
    ]):
        return 'Chemicals'
    
    # Infrastructure & Utilities
    if any(keyword in symbol_clean for keyword in [
        'ADANIPORTS', 'SJVN', 'POWERGRID', 'NTPC', 'CESC', 'TORNTPOWER',
        'SUZLON', 'TATAPOWER', 'ADANIPOWER'
    ]):
        return 'Infrastructure'
    
    # Apparel & Retail
    if any(keyword in symbol_clean for keyword in [
        'TRENT', 'SHOPERSTOP', 'PAGEIND', 'RELAXO', 'BATA', 'ADITYABIRLA'
    ]):
        return 'Apparel'
    
    # Others (catch-all for remaining)
    return 'Others'

def main():
    """Main function to categorize all symbols and update sector mapping."""
    
    # Read current universe
    universe_file = Path('configs/universe_nse_100.txt')
    with open(universe_file, 'r') as f:
        symbols = [line.strip() for line in f.readlines() if line.strip()]
    
    print(f"Processing {len(symbols)} symbols...")
    
    # Categorize each symbol
    categorized_symbols = []
    for symbol in symbols:
        sector = categorize_symbol(symbol)
        categorized_symbols.append({
            'symbol': symbol.replace('.NS', ''),  # Remove .NS suffix for consistency
            'sector': sector
        })
        print(f"{symbol} -> {sector}")
    
    # Create DataFrame and save
    df = pd.DataFrame(categorized_symbols)
    
    # Save to sector_map.csv
    output_file = Path('configs/sector_map.csv')
    df.to_csv(output_file, index=False)
    
    print(f"\n[SUCCESS] Sector mapping saved to {output_file}")
    print(f"Total symbols categorized: {len(df)}")
    
    # Show sector distribution
    sector_counts = df['sector'].value_counts()
    print(f"\nSector distribution:")
    for sector, count in sector_counts.items():
        print(f"  {sector}: {count} symbols")
    
    return df

if __name__ == "__main__":
    main()
