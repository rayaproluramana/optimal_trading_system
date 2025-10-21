#!/usr/bin/env python3
"""
Large Universe Experiment
========================

Generate trading signals for NIFTY 200 universe (145 symbols) 
to test scalability and discover new opportunities.
"""

import pandas as pd
import numpy as np
from pathlib import Path
import sys
from datetime import datetime, timedelta
import logging

# Add project root to path
sys.path.append(str(Path(__file__).parent.parent))

from core_functionality.unified_screener import UnifiedTechnicalScreener
from core_functionality.universe_registry import load_universe

# Setup logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

def load_historical_data(symbols, start_date="2019-01-01", end_date=None):
    """Load historical data from our downloaded files."""
    if end_date is None:
        end_date = datetime.now().strftime('%Y-%m-%d')
    
    logger.info(f"Loading historical data from {start_date} to {end_date}")
    
    data_dir = Path("data/historical")
    market_data = {}
    
    for symbol in symbols:
        file_path = data_dir / f"{symbol}_historical.parquet"
        if file_path.exists():
            try:
                df = pd.read_parquet(file_path)
                
                # Handle different index formats and ensure 'date' column exists
                if hasattr(df.index, 'strftime'):
                    df.index = pd.to_datetime(df.index)
                    df['date'] = df.index
                elif 'date' in df.columns:
                    df = df.set_index('date')
                    df.index = pd.to_datetime(df.index)
                    df['date'] = df.index
                else:
                    # If no date column, create one from index
                    df['date'] = df.index
                
                # Filter by date range
                df = df[(df.index >= start_date) & (df.index <= end_date)]
                
                if not df.empty:
                    # Ensure we have the required columns
                    required_cols = ['open', 'high', 'low', 'close', 'volume']
                    if all(col in df.columns for col in required_cols):
                        # Add adj_close if not present
                        if 'adj_close' not in df.columns:
                            df['adj_close'] = df['close']
                        
                        market_data[symbol] = df
                        logger.info(f"Loaded {len(df)} records for {symbol}")
                    else:
                        logger.warning(f"Missing required columns for {symbol}: {df.columns.tolist()}")
                else:
                    logger.warning(f"No data in date range for {symbol}")
                    
            except Exception as e:
                logger.error(f"Failed to load data for {symbol}: {e}")
        else:
            logger.warning(f"File not found for {symbol}: {file_path}")
    
    logger.info(f"Successfully loaded data for {len(market_data)} symbols")
    return market_data

def generate_signals_for_large_universe():
    """Generate trading signals for NIFTY 200 universe."""
    logger.info("Starting large universe signal generation...")
    
    # Get NIFTY 200 symbols
    symbols = load_universe('nifty_200')
    logger.info(f"Loaded {len(symbols)} symbols from NIFTY 200 universe")
    
    # Load historical data (last 30 days for context)
    end_date = datetime.now().strftime('%Y-%m-%d')
    start_date = (datetime.now() - timedelta(days=30)).strftime('%Y-%m-%d')
    
    market_data = load_historical_data(symbols, start_date, end_date)
    
    if not market_data:
        logger.error("No market data loaded")
        return None
    
    # Initialize the unified screener
    logger.info("Initializing Unified Technical Screener...")
    screener = UnifiedTechnicalScreener()
    
    # Generate signals
    logger.info("Generating signals...")
    signals = []
    
    for symbol, data in market_data.items():
        try:
            # Generate signals for this symbol
            result = screener.analyze_stock(symbol, data)
            
            if result is not None and 'signals' in result:
                signal_data = result['signals']
                if signal_data is not None and not signal_data.empty:
                    # Get the latest signal (today's signal)
                    latest_signal = signal_data.iloc[-1].copy()
                    latest_signal['symbol'] = symbol
                    latest_signal['date'] = latest_signal.name
                    signals.append(latest_signal)
                
        except Exception as e:
            logger.warning(f"Failed to generate signals for {symbol}: {e}")
    
    if not signals:
        logger.warning("No signals generated")
        return None
    
    # Convert to DataFrame
    signals_df = pd.DataFrame(signals)
    
    # Sort by score (highest first)
    signals_df = signals_df.sort_values('score', ascending=False)
    
    logger.info(f"Generated {len(signals_df)} signals")
    
    # Save to file
    output_file = Path("results/signals_large_universe.csv")
    output_file.parent.mkdir(exist_ok=True)
    signals_df.to_csv(output_file, index=False)
    
    logger.info(f"Signals saved to {output_file}")
    
    # Display top signals
    print("\n" + "="*80)
    print("LARGE UNIVERSE TRADING SIGNALS (NIFTY 200)")
    print("="*80)
    print(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"Total signals: {len(signals_df)}")
    print(f"Universe: NIFTY 200 ({len(symbols)} symbols)")
    print("\nTop 20 Signals:")
    print("-" * 80)
    
    top_signals = signals_df.head(20)
    for idx, (_, signal) in enumerate(top_signals.iterrows(), 1):
        print(f"{idx:2d}. {signal['symbol']:<15} | Score: {signal['score']:.3f} | "
              f"Breakout: {signal.get('breakout_up_score', 'N/A'):.3f} | "
              f"Volume: {signal.get('volume_multiple', 'N/A'):.2f} | "
              f"Regime: {signal.get('regime_strength', 'N/A'):.2f}")
    
    print("\n" + "="*80)
    
    # Analyze signal distribution
    print("\nSIGNAL ANALYSIS:")
    print("-" * 40)
    print(f"High Score (>0.7): {len(signals_df[signals_df['score'] > 0.7])}")
    print(f"Medium Score (0.4-0.7): {len(signals_df[(signals_df['score'] >= 0.4) & (signals_df['score'] <= 0.7)])}")
    print(f"Low Score (<0.4): {len(signals_df[signals_df['score'] < 0.4])}")
    
    # Sector analysis if available
    if 'sector' in signals_df.columns:
        print(f"\nTOP SECTORS:")
        sector_counts = signals_df['sector'].value_counts().head(5)
        for sector, count in sector_counts.items():
            print(f"  {sector}: {count} signals")
    
    return signals_df

if __name__ == "__main__":
    try:
        signals = generate_signals_for_large_universe()
        if signals is not None:
            print(f"\n[SUCCESS] Successfully generated {len(signals)} trading signals for large universe!")
        else:
            print("\n[ERROR] No signals generated")
    except Exception as e:
        logger.error(f"Signal generation failed: {e}")
        print(f"\n[ERROR] Signal generation failed: {e}")
