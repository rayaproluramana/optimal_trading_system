#!/usr/bin/env python3
"""
Simple buy-and-hold strategy test to isolate the issue
"""

import pandas as pd
import numpy as np
from pathlib import Path
import sys
import subprocess
import yaml
import tempfile

def create_buy_and_hold_config():
    """Create a simple buy-and-hold configuration"""
    config = {
        "execution": {
            "hard_block_regime": False,
            "min_confidence": 0.0,  # No confidence filtering
            "min_notional": 1000,   # Lower minimum
            "max_pct_adv": 0.1,     # Higher ADV limit
            "kelly_fraction": 0.5,  # Higher position size
            "sanity_allow_first_n_trades": 0,
            "fee_bps": 0,           # No fees for testing
            "slippage_bps": 0,      # No slippage for testing
            "min_gap_days": 0,
            "min_hold_days": 0,
            "blocklist_file": "configs/blocked_symbols.yaml"
        },
        "signals": {
            "min_confidence_entry": 0.0,  # No confidence filtering
            "exit_on_sign_flip": False,   # No exit on sign flip
            "max_hold_days": None,        # No max hold days
            "stop_loss_pct": None,        # No stop loss
            "take_profit_pct": None,      # No take profit
            "target_notional_per_trade": 10000.0
        },
        "backtest": {
            "start": "2024-01-01",
            "end": "2024-12-31",
            "capital": 1000000,
            "deploy_fraction": 1.0,  # Use full capital
            "filters": {
                "only_strong_bullish": False,
                "min_confidence": 0.0,
                "risk_band": "SAFE",
                "min_expected_return": 0.0
            }
        }
    }
    return config

def create_simple_long_only_signals():
    """Create simple long-only signals for testing"""
    # Use the same symbols that were trained
    symbols = ["SBIN", "ICICIBANK", "HDFCBANK", "TCS", "INFY"]
    
    # Create simple signals: buy on first day, hold
    signals = []
    for symbol in symbols:
        signals.append({
            'date': '2024-01-01',
            'symbol': symbol,
            'prediction': 0.1,  # Positive prediction
            'confidence': 0.8,  # High confidence
            'side': 'BUY'
        })
    
    return pd.DataFrame(signals)

def main():
    print("=== BUY-AND-HOLD STRATEGY TEST ===")
    
    # Create test configuration
    config = create_buy_and_hold_config()
    
    # Write config to temporary file
    with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
        yaml.dump(config, f)
        config_path = f.name
    
    try:
        # Run backtest with simple configuration
        cmd = [
            "python", "src/batch_backtest_fixed.py",
            "--config", config_path,
            "--model", "models",
            "--report", "reports/buy_and_hold_test.md"
        ]
        
        print(f"Running command: {' '.join(cmd)}")
        result = subprocess.run(cmd, capture_output=True, text=True)
        
        if result.returncode == 0:
            print("✅ Buy-and-hold test completed successfully")
            
            # Check results
            try:
                import json
                with open("reports/KPIS.json", "r") as f:
                    kpis = json.load(f)
                
                print(f"\n=== RESULTS ===")
                print(f"Alpha_AR: {kpis['alpha']['Alpha_AR']:.4f}")
                print(f"Sharpe: {kpis['portfolio']['Sharpe']:.4f}")
                print(f"MaxDD: {kpis['portfolio']['MaxDD']:.4f}")
                print(f"Total Return: {kpis['portfolio']['TotalReturn']:.4f}")
                
                if kpis['alpha']['Alpha_AR'] > 0:
                    print("✅ Buy-and-hold strategy has positive alpha!")
                    print("The issue is with our model predictions, not execution.")
                else:
                    print("❌ Even buy-and-hold has negative alpha.")
                    print("The issue is with execution or benchmark.")
                    
            except Exception as e:
                print(f"Error reading results: {e}")
        else:
            print(f"❌ Buy-and-hold test failed: {result.stderr}")
            
    finally:
        # Clean up
        Path(config_path).unlink(missing_ok=True)

if __name__ == "__main__":
    main()
