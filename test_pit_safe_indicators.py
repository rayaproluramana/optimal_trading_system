"""
Test PIT-Safe Indicators
========================

Quick validation of the fixed indicator calculations using real data.
"""

import pandas as pd
import numpy as np
import logging
from core.pit_safe_indicators import enrich_and_gate, sanity_check_indicators, IndicatorConfig

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def test_indicators():
    """Test the PIT-safe indicators with real data."""
    
    print("Loading EOD data...")
    try:
        # Load the EOD data
        eod_data = pd.read_parquet('data/eod_prices.parquet')
        print(f"Loaded {len(eod_data)} rows, {eod_data['symbol'].nunique()} symbols")
        
        # Convert date and ensure proper sorting
        eod_data['date'] = pd.to_datetime(eod_data['date'])
        eod_data = eod_data.sort_values(['symbol', 'date']).reset_index(drop=True)
        
        # Take a subset for testing (last 6 months)
        latest_date = eod_data['date'].max()
        start_date = latest_date - pd.Timedelta(days=180)
        test_data = eod_data[eod_data['date'] >= start_date].copy()
        
        print(f"Testing with {len(test_data)} rows from {start_date.date()} to {latest_date.date()}")
        
        # Check data quality
        print(f"Symbols: {test_data['symbol'].nunique()}")
        print(f"Date range: {test_data['date'].min()} to {test_data['date'].max()}")
        print(f"Missing values: {test_data.isnull().sum().sum()}")
        
        # Create configuration
        cfg = IndicatorConfig(
            breakout_thr=0.35,
            volume_thr=1.20,
            regime_thr=0.60
        )
        
        print("\nComputing indicators...")
        
        # Compute indicators and apply gates
        enriched_data = enrich_and_gate(test_data, cfg)
        
        print("\nRunning sanity checks...")
        
        # Run sanity checks
        sanity_results = sanity_check_indicators(enriched_data)
        
        # Show some sample data
        print("\n=== SAMPLE DATA (Latest Date) ===")
        latest_data = enriched_data[enriched_data['date'] == enriched_data['date'].max()]
        sample_cols = ['symbol', 'close', 'atr', 'atr_entry', 'regime_strength', 'breakout_up_score', 'volume_multiple', 'passed_gates']
        print(latest_data[sample_cols].head(10))
        
        # Show passers
        passers = latest_data[latest_data['passed_gates']]
        print(f"\n=== PASSERS TODAY ({len(passers)}) ===")
        if len(passers) > 0:
            print(passers[['symbol', 'close', 'breakout_up_score', 'volume_multiple', 'regime_strength']].head(10))
        else:
            print("No passers today")
        
        # Show time series of passers
        print("\n=== PASSER TIME SERIES ===")
        daily_passers = enriched_data.groupby('date')['passed_gates'].sum()
        print(f"Daily passers (last 10 days):")
        print(daily_passers.tail(10))
        
        return sanity_results, enriched_data
        
    except Exception as e:
        logger.error(f"Test failed: {e}")
        import traceback
        traceback.print_exc()
        return None, None

if __name__ == "__main__":
    results, data = test_indicators()
    
    if results and results['overall_healthy']:
        print("\n[SUCCESS] ALL INDICATORS HEALTHY - Ready for backtest!")
    else:
        print("\n[WARNING] INDICATORS NEED ATTENTION - Check health checks above")
