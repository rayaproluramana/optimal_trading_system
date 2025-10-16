#!/usr/bin/env python3
"""
Extract price data from market data for forensics analysis
"""
import pandas as pd
import numpy as np
from pathlib import Path
import sys
import os

# Add src to path to import modules
sys.path.append('src')

def extract_prices_from_market_data():
    """Extract prices from the market data used in backtesting"""
    try:
        # Import the data generation function from the backtest
        from src.batch_backtest_fixed import generate_backtest_data, get_canonical_symbols
        
        print("📊 Generating market data...")
        
        # Load universe and generate data
        universe_path = Path("../configs/universe_nse.yaml")
        if universe_path.exists():
            import yaml
            with open(universe_path, 'r') as f:
                universe_config = yaml.safe_load(f)
            symbols = universe_config.get('symbols', [])
        else:
            # Fallback to a small set of symbols
            symbols = ['SBIN', 'RELIANCE', 'TCS', 'INFY', 'HDFCBANK']
        
        # Canonicalize symbols
        canonical_symbols = get_canonical_symbols(symbols)
        
        # Generate market data
        market_data = generate_backtest_data(canonical_symbols, '2024-01-01', '2024-12-31')
        
        # Convert to long format
        price_data = []
        for symbol, df in market_data.items():
            for date, row in df.iterrows():
                price_data.append({
                    'date': date,
                    'symbol': symbol,
                    'adj_close': row['Close']
                })
        
        prices_df = pd.DataFrame(price_data)
        prices_df['date'] = pd.to_datetime(prices_df['date'])
        
        # Save to reports directory
        output_path = Path("../reports/prices.parquet")
        prices_df.to_parquet(output_path, index=False)
        
        print(f"✅ Extracted {len(prices_df)} price records for {len(market_data)} symbols")
        print(f"📁 Saved to: {output_path}")
        
        # Show sample
        print("\n📋 Sample data:")
        print(prices_df.head(10))
        
        return prices_df
        
    except Exception as e:
        print(f"❌ Error extracting prices: {e}")
        import traceback
        traceback.print_exc()
        return None

def main():
    """Main execution"""
    print("🔍 Extracting price data for trade forensics...")
    
    prices_df = extract_prices_from_market_data()
    
    if prices_df is not None:
        print("\n🎯 Price data ready for forensics analysis!")
        print("Next steps:")
        print("1. python scripts/trade_forensics.py")
        print("2. python scripts/loss_motifs.py")
    else:
        print("\n❌ Failed to extract price data")

if __name__ == "__main__":
    main()
