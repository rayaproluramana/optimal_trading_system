#!/usr/bin/env python3
"""
Comprehensive Backtest for Expanded Universe (142 symbols)
April 2024 to April 2025
"""

import pandas as pd
import numpy as np
from pathlib import Path
import sys
import yaml
from datetime import datetime

# Add project root to path
sys.path.append(str(Path(__file__).parent.parent))

def create_expanded_universe_config():
    """Create configuration for the expanded universe backtest."""
    
    # Get all available symbols
    data_dir = Path("data/historical")
    symbols = [f.stem.replace("_historical", "") for f in data_dir.glob("*_historical.parquet")]
    
    config = {
        "env": "backtest",
        "universe": "expanded_142",
        "data_root": "data/historical",
        "prices_basis": "adjusted",
        
        # Backtest parameters
        "backtest": {
            "start_date": "2024-04-01",
            "end_date": "2025-04-30",
            "universe_symbols": symbols,
            "max_symbols_per_day": 8,  # Increased from 5 to 8 for expanded universe
            "rebalance_frequency": "daily"
        },
        
        # Signal generation
        "signals": {
            "breakout_threshold": 0.6,
            "volume_threshold": 1.5,
            "regime_threshold": 0.6,
            "min_score": 0.40,
            "top_k_cap": 8
        },
        
        # Risk management
        "risk_limits": {
            "name_cap": 0.12,  # 12% max per name
            "sector_cap": 0.35,  # 35% max per sector
            "vol_target_annual": 0.15,  # 15% annual volatility target
            "max_drawdown": 0.25,  # 25% max drawdown
            "rebalance_epsilon_bps": 50  # 50 bps rebalance threshold
        },
        
        # Costs
        "costs": {
            "base_bps": 8.0,  # 8 bps base cost
            "spread_bps": 3.0,  # 3 bps spread
            "impact_bps": 2.0,  # 2 bps impact
            "total_bps": 13.0  # Total 13 bps
        },
        
        # Portfolio construction
        "portfolio": {
            "holding_period_days": 5,
            "vol_lookback_days": 20,
            "breadth_floor": 3,  # Minimum 3 positions
            "carry_forward": True
        },
        
        # Evaluation
        "evaluation": {
            "benchmark": "NIFTY_50",
            "risk_free_rate": 0.06,  # 6% risk-free rate
            "evaluation_frequency": "daily"
        }
    }
    
    return config

def run_expanded_backtest():
    """Run the comprehensive backtest for the expanded universe."""
    
    print("="*80)
    print("COMPREHENSIVE BACKTEST - EXPANDED UNIVERSE")
    print("="*80)
    print("Period: April 2024 to April 2025")
    print("Universe: 142 symbols")
    print("="*80)
    
    # Create configuration
    config = create_expanded_universe_config()
    
    # Save configuration
    config_file = Path("config/expanded_universe_backtest.yaml")
    with open(config_file, 'w') as f:
        yaml.dump(config, f, default_flow_style=False)
    
    print(f"Configuration saved to: {config_file}")
    print(f"Universe size: {len(config['backtest']['universe_symbols'])} symbols")
    print(f"Backtest period: {config['backtest']['start_date']} to {config['backtest']['end_date']}")
    
    # Run the backtest using the existing backtest framework
    try:
        from scripts.run_clean_backtest import main as run_backtest
        
        # Prepare arguments for the backtest
        import argparse
        args = argparse.Namespace(
            config=str(config_file),
            start_date=config['backtest']['start_date'],
            end_date=config['backtest']['end_date'],
            universe='expanded_142',
            max_symbols=config['backtest']['max_symbols_per_day'],
            regime_threshold=config['signals']['regime_threshold'],
            vol_hi=config['signals']['volume_threshold'],
            top_k=config['signals']['top_k_cap'],
            direction_adaptor=True,
            export_returns=True
        )
        
        print("\nStarting backtest execution...")
        result = run_backtest(args)
        
        print("\n" + "="*80)
        print("BACKTEST COMPLETED")
        print("="*80)
        
        return result
        
    except Exception as e:
        print(f"Backtest failed: {e}")
        return None

if __name__ == "__main__":
    run_expanded_backtest()


