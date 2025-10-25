#!/usr/bin/env python3
"""
Diagnose Signal Thresholds
==========================

This script analyzes the distribution of signal indicators to understand
why no signals are being generated.
"""

import sys
import pandas as pd
import numpy as np
from pathlib import Path
import yaml

# Add project root to path
sys.path.append(str(Path(__file__).parent.parent))

from core.pit_safe_indicators import (
    compute_atr, compute_regime_strength,
    compute_volume_multiple, compute_breakout_up_score
)

def load_universe_data(start_date: str, end_date: str, max_symbols: int = 141):
    """Load universe data from parquet file."""
    print(f"Loading universe data from {start_date} to {end_date} (max {max_symbols} symbols)...")
    
    # Load price data
    price_file = Path("data/eod_prices.parquet")
    if not price_file.exists():
        raise FileNotFoundError(f"Price file not found: {price_file}")
    
    df_prices = pd.read_parquet(price_file)
    print(f"Loaded {len(df_prices)} rows from eod_prices.parquet")
    
    # Filter by date range
    df_prices['date'] = pd.to_datetime(df_prices['date'])
    df_prices = df_prices[(df_prices['date'] >= start_date) & (df_prices['date'] <= end_date)]
    
    # Get unique symbols
    symbols = sorted(df_prices['symbol'].unique())[:max_symbols]
    print(f"Found {len(symbols)} symbols")
    
    # Convert to wide format for each symbol
    all_data = {}
    for symbol in symbols:
        symbol_data = df_prices[df_prices['symbol'] == symbol].copy()
        if len(symbol_data) < 50:  # Need enough data for indicators
            continue
            
        symbol_data = symbol_data.set_index('date').sort_index()
        all_data[symbol] = symbol_data
    
    print(f"Loaded data for {len(all_data)} symbols")
    return all_data

def analyze_indicators(all_data: dict):
    """Analyze the distribution of indicators across all symbols."""
    print("\n=== ANALYZING INDICATOR DISTRIBUTIONS ===")
    
    all_indicators = []
    
    for symbol, df in all_data.items():
        try:
            # Convert to long format for PIT-safe indicators
            df_long = df.reset_index().copy()
            df_long['symbol'] = symbol
            
            # Compute PIT-safe indicators
            df_enriched = compute_atr(df_long, n=14)
            df_enriched = compute_regime_strength(df_enriched)
            df_enriched = compute_volume_multiple(df_enriched)
            df_enriched = compute_breakout_up_score(df_enriched, lookback=20, near_band_atr=0.30)
            
            # Add to collection
            indicators = df_enriched[['date', 'symbol', 'breakout_up_score', 'volume_multiple', 
                                    'regime_strength', 'regime_strength_entry']].copy()
            
            # Add weekly trend filter
            indicators['weekly_trend'] = (df_enriched['close'] > 
                                        df_enriched.groupby('symbol')['close'].transform(
                                            lambda s: s.rolling(100, min_periods=30).mean()).shift(1))
            
            all_indicators.append(indicators)
            
        except Exception as e:
            print(f"Error processing {symbol}: {e}")
            continue
    
    if not all_indicators:
        print("No indicators computed!")
        return
    
    # Combine all indicators
    combined = pd.concat(all_indicators, ignore_index=True)
    print(f"Total indicator observations: {len(combined)}")
    
    # Analyze distributions
    print("\n=== BREAKOUT SCORE DISTRIBUTION ===")
    print(f"Min: {combined['breakout_up_score'].min():.3f}")
    print(f"Max: {combined['breakout_up_score'].max():.3f}")
    print(f"Mean: {combined['breakout_up_score'].mean():.3f}")
    print(f"Median: {combined['breakout_up_score'].median():.3f}")
    print(f"Q90: {combined['breakout_up_score'].quantile(0.9):.3f}")
    print(f"Q95: {combined['breakout_up_score'].quantile(0.95):.3f}")
    print(f"Above 0.35: {(combined['breakout_up_score'] >= 0.35).sum()} ({(combined['breakout_up_score'] >= 0.35).mean():.1%})")
    
    print("\n=== VOLUME MULTIPLE DISTRIBUTION ===")
    print(f"Min: {combined['volume_multiple'].min():.3f}")
    print(f"Max: {combined['volume_multiple'].max():.3f}")
    print(f"Mean: {combined['volume_multiple'].mean():.3f}")
    print(f"Median: {combined['volume_multiple'].median():.3f}")
    print(f"Q90: {combined['volume_multiple'].quantile(0.9):.3f}")
    print(f"Q95: {combined['volume_multiple'].quantile(0.95):.3f}")
    print(f"Above 1.20: {(combined['volume_multiple'] >= 1.20).sum()} ({(combined['volume_multiple'] >= 1.20).mean():.1%})")
    print(f"Above 1.50: {(combined['volume_multiple'] >= 1.50).sum()} ({(combined['volume_multiple'] >= 1.50).mean():.1%})")
    
    print("\n=== REGIME STRENGTH DISTRIBUTION ===")
    print(f"Min: {combined['regime_strength'].min():.3f}")
    print(f"Max: {combined['regime_strength'].max():.3f}")
    print(f"Mean: {combined['regime_strength'].mean():.3f}")
    print(f"Median: {combined['regime_strength'].median():.3f}")
    print(f"Q90: {combined['regime_strength'].quantile(0.9):.3f}")
    print(f"Q95: {combined['regime_strength'].quantile(0.95):.3f}")
    print(f"Above 0.60: {(combined['regime_strength'] >= 0.60).sum()} ({(combined['regime_strength'] >= 0.60).mean():.1%})")
    
    print("\n=== WEEKLY TREND DISTRIBUTION ===")
    print(f"True: {combined['weekly_trend'].sum()} ({combined['weekly_trend'].mean():.1%})")
    print(f"False: {(~combined['weekly_trend']).sum()} ({(~combined['weekly_trend']).mean():.1%})")
    
    # Test different threshold combinations
    print("\n=== THRESHOLD COMBINATION ANALYSIS ===")
    
    # Current thresholds
    current_mask = ((combined['breakout_up_score'] >= 0.35) & 
                   (combined['volume_multiple'] >= 1.20) & 
                   (combined['regime_strength'] >= 0.60) & 
                   combined['weekly_trend'].fillna(False))
    
    print(f"Current thresholds (0.35, 1.20, 0.60, weekly): {current_mask.sum()} signals ({(current_mask.sum() / len(combined)):.1%})")
    
    # Relaxed thresholds
    relaxed_mask = ((combined['breakout_up_score'] >= 0.25) & 
                   (combined['volume_multiple'] >= 1.10) & 
                   (combined['regime_strength'] >= 0.50) & 
                   combined['weekly_trend'].fillna(False))
    
    print(f"Relaxed thresholds (0.25, 1.10, 0.50, weekly): {relaxed_mask.sum()} signals ({(relaxed_mask.sum() / len(combined)):.1%})")
    
    # Very relaxed thresholds
    very_relaxed_mask = ((combined['breakout_up_score'] >= 0.20) & 
                        (combined['volume_multiple'] >= 1.05) & 
                        (combined['regime_strength'] >= 0.45) & 
                        combined['weekly_trend'].fillna(False))
    
    print(f"Very relaxed thresholds (0.20, 1.05, 0.45, weekly): {very_relaxed_mask.sum()} signals ({(very_relaxed_mask.sum() / len(combined)):.1%})")
    
    # Without weekly trend filter
    no_weekly_mask = ((combined['breakout_up_score'] >= 0.25) & 
                     (combined['volume_multiple'] >= 1.10) & 
                     (combined['regime_strength'] >= 0.50))
    
    print(f"Without weekly filter (0.25, 1.10, 0.50): {no_weekly_mask.sum()} signals ({(no_weekly_mask.sum() / len(combined)):.1%})")
    
    # Show top signals by score
    print("\n=== TOP SIGNALS BY BREAKOUT SCORE ===")
    top_signals = combined.nlargest(10, 'breakout_up_score')[['date', 'symbol', 'breakout_up_score', 'volume_multiple', 'regime_strength', 'weekly_trend']]
    print(top_signals.to_string(index=False))

def main():
    """Main function."""
    # Load data for a reasonable period
    all_data = load_universe_data("2023-08-14", "2023-12-31")
    
    if not all_data:
        print("No data loaded!")
        return
    
    # Analyze indicators
    analyze_indicators(all_data)

if __name__ == "__main__":
    main()
