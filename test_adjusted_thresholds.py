"""
Test Adjusted Thresholds
========================

Test the PIT-safe indicators with more realistic thresholds for current market conditions.
"""

import pandas as pd
import numpy as np
import logging
from core.pit_safe_indicators import enrich_and_gate, sanity_check_indicators, IndicatorConfig

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def test_adjusted_thresholds():
    """Test with adjusted thresholds for better flow."""
    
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
        
        # Test different threshold configurations
        threshold_configs = [
            {
                'name': 'Original (Too Strict)',
                'breakout_thr': 0.35,
                'volume_thr': 1.20,
                'regime_thr': 0.60
            },
            {
                'name': 'Adjusted (Realistic)',
                'breakout_thr': 0.25,
                'volume_thr': 0.80,
                'regime_thr': 0.40
            },
            {
                'name': 'Permissive (For Testing)',
                'breakout_thr': 0.15,
                'volume_thr': 0.60,
                'regime_thr': 0.30
            }
        ]
        
        results = {}
        
        for config in threshold_configs:
            print(f"\n=== TESTING {config['name']} ===")
            
            # Create configuration
            cfg = IndicatorConfig(
                breakout_thr=config['breakout_thr'],
                volume_thr=config['volume_thr'],
                regime_thr=config['regime_thr']
            )
            
            # Compute indicators and apply gates
            enriched_data = enrich_and_gate(test_data, cfg)
            
            # Run sanity checks
            sanity_results = sanity_check_indicators(enriched_data)
            
            # Store results
            results[config['name']] = {
                'config': config,
                'sanity': sanity_results,
                'daily_passers': enriched_data.groupby('date')['passed_gates'].sum().tail(10).mean()
            }
            
            print(f"Average daily passers (last 10 days): {results[config['name']]['daily_passers']:.1f}")
        
        # Show comparison
        print("\n=== THRESHOLD COMPARISON ===")
        for name, result in results.items():
            sanity = result['sanity']
            print(f"\n{name}:")
            print(f"  Passers today: {sanity['passers_today']}")
            print(f"  Avg daily passers: {result['daily_passers']:.1f}")
            print(f"  Overall healthy: {sanity['overall_healthy']}")
        
        # Find best configuration
        best_config = max(results.keys(), key=lambda k: results[k]['daily_passers'])
        print(f"\n=== RECOMMENDED CONFIGURATION ===")
        print(f"Best: {best_config}")
        print(f"Thresholds: {results[best_config]['config']}")
        
        return results[best_config]
        
    except Exception as e:
        logger.error(f"Test failed: {e}")
        import traceback
        traceback.print_exc()
        return None

if __name__ == "__main__":
    best_result = test_adjusted_thresholds()
    
    if best_result and best_result['sanity']['overall_healthy']:
        print("\n[SUCCESS] Found healthy configuration!")
    else:
        print("\n[INFO] Best configuration found, but may need further adjustment")


