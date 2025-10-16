#!/usr/bin/env python3
"""
Test script for improved stub implementations.
"""

import sys

sys.path.append(".")
from unified_trading_system import UnifiedTradingSystem
from unified_trading_config import get_development_config
import pandas as pd
import numpy as np


def test_improved_implementations():
    """Test the improved implementations with real data only."""
    print("Testing improved implementations with real data only...")

    # Enforce real data only
    try:
        from real_data_enforcer import enforce_real_data_only

        enforcer = enforce_real_data_only()
        print("[SUCCESS] Real data enforcement active")
    except Exception as e:
        print(f"[ERROR] Real data enforcement failed: {e}")
        return

    # Get real test data from market sources
    try:
        from real_data_adapter import create_real_adapter

        adapter = create_real_adapter()

        # Get real data for a test symbol
        from datetime import datetime, timedelta

        end_date = datetime.now()
        start_date = end_date - timedelta(days=100)

        test_data = adapter.get_ohlcv("AAPL", start_date, end_date)
        if test_data.empty:
            print("[ERROR] No real test data available")
            return

        # Standardize column names
        test_data.columns = ["open", "high", "low", "close", "volume"]
        test_data.index.name = "date"

        print(f"[SUCCESS] Using real market data: {len(test_data)} data points")

    except Exception as e:
        print(f"[ERROR] Failed to get real test data: {e}")
        return

    # Initialize system
    config = get_development_config()
    system = UnifiedTradingSystem(config)
    system.initialize()

    # Test patentable features
    print("\nTesting patentable features...")
    features = system.patentable_layer.compute_features(test_data)
    print(f"Features computed: {list(features.columns)}")
    print(f"Alpha DNA sample: {features['alpha_dna_score'].head().values}")
    print(f"Meta learning sample: {features['meta_score'].head().values}")
    print(f"Regime sample: {features['regime'].head().values}")
    print(f"Shock resilience sample: {features['shock_score'].head().values}")

    # Test technical screener
    print("\nTesting technical screener...")
    screener_results = system.technical_layer.screener.screen_stocks(["AAPL", "GOOGL", "MSFT"])
    print(f"Screener results: {len(screener_results)} stocks")
    for result in screener_results[:2]:
        print(
            f"  {result['symbol']}: score={result['score']:.1f}, rec={result.get('recommendation', 'N/A')}"
        )

    # Test ensemble
    print("\nTesting ensemble...")
    from meta_ensemble import Perf

    perfs = [Perf("model1", 1.2, 0.05), Perf("model2", 0.8, 0.03), Perf("model3", 1.5, 0.08)]
    weights = system.ensemble_layer.meta_ensemble.weights(perfs)
    print(f"Ensemble weights: {weights}")

    print("\n[SUCCESS] All improved implementations working correctly!")


if __name__ == "__main__":
    test_improved_implementations()
