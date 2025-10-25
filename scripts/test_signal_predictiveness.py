#!/usr/bin/env python3
"""
Test signal predictiveness by examining forward returns of signals.
"""

import pandas as pd
import numpy as np
import sys
import os

# Add project root to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from scripts.run_guarded_backtest import GuardedVolatilityBacktest

def test_signal_predictiveness():
    """Test if signals have predictive power."""
    print("Testing signal predictiveness...")
    
    # Initialize backtest
    backtest = GuardedVolatilityBacktest("config/champion_v2_minimal_working.yaml")
    
    # Load data
    all_data = backtest.load_universe_data("2023-08-14", "2023-12-31", max_symbols=50)
    
    if not all_data:
        print("No data loaded")
        return
    
    print(f"Loaded data for {len(all_data)} symbols")
    
    # Generate signals
    signals_df = backtest.generate_signals(all_data)
    
    if signals_df.empty:
        print("No signals generated")
        return
    
    print(f"Generated {len(signals_df)} signals")
    
    # Load price data for forward returns
    eod_data = pd.read_parquet('data/eod_prices.parquet')
    eod_data['date'] = pd.to_datetime(eod_data['date']).dt.date  # Remove timezone for matching
    
    # Calculate forward returns for each signal
    signal_returns = []
    
    for _, signal in signals_df.iterrows():
        symbol = signal['symbol']
        signal_date = signal['date'].date()  # Convert to date for matching
        
        # Get price data for this symbol
        symbol_data = eod_data[eod_data['symbol'] == symbol].copy()
        symbol_data = symbol_data.set_index('date').sort_index()
        
        # Find the signal date in the data
        if signal_date in symbol_data.index:
            signal_idx = symbol_data.index.get_loc(signal_date)
            
            # Calculate forward returns (1, 3, 5, 10 days)
            for horizon in [1, 3, 5, 10]:
                if signal_idx + horizon < len(symbol_data):
                    entry_price = symbol_data.iloc[signal_idx]['close']
                    exit_price = symbol_data.iloc[signal_idx + horizon]['close']
                    forward_ret = (exit_price - entry_price) / entry_price
                    
                    signal_returns.append({
                        'symbol': symbol,
                        'date': signal_date,
                        'horizon': horizon,
                        'forward_return': forward_ret,
                        'breakout_score': signal['breakout_up_score'],
                        'volume_multiple': signal['volume_multiple'],
                        'regime_strength': signal['regime_strength']
                    })
    
    if not signal_returns:
        print("No forward returns calculated")
        return
    
    returns_df = pd.DataFrame(signal_returns)
    
    print(f"\n=== SIGNAL PREDICTIVENESS ANALYSIS ===")
    print(f"Total signal-return pairs: {len(returns_df)}")
    
    # Analyze by horizon
    for horizon in [1, 3, 5, 10]:
        horizon_data = returns_df[returns_df['horizon'] == horizon]
        if len(horizon_data) > 0:
            mean_ret = horizon_data['forward_return'].mean()
            median_ret = horizon_data['forward_return'].median()
            std_ret = horizon_data['forward_return'].std()
            win_rate = (horizon_data['forward_return'] > 0).mean()
            
            print(f"\n{horizon}-day forward returns:")
            print(f"  Count: {len(horizon_data)}")
            print(f"  Mean: {mean_ret:.4f} ({mean_ret*100:.2f}%)")
            print(f"  Median: {median_ret:.4f} ({median_ret*100:.2f}%)")
            print(f"  Std: {std_ret:.4f} ({std_ret*100:.2f}%)")
            print(f"  Win rate: {win_rate:.3f} ({win_rate*100:.1f}%)")
    
    # Analyze by signal quality
    print(f"\n=== SIGNAL QUALITY ANALYSIS ===")
    
    # High breakout scores
    high_breakout = returns_df[returns_df['breakout_score'] >= 0.8]
    if len(high_breakout) > 0:
        print(f"High breakout signals (>=0.8): {len(high_breakout)}")
        print(f"  Mean 1-day return: {high_breakout[high_breakout['horizon']==1]['forward_return'].mean():.4f}")
        print(f"  Win rate: {(high_breakout[high_breakout['horizon']==1]['forward_return'] > 0).mean():.3f}")
    
    # High volume multiple
    high_volume = returns_df[returns_df['volume_multiple'] >= 2.0]
    if len(high_volume) > 0:
        print(f"High volume signals (>=2.0): {len(high_volume)}")
        print(f"  Mean 1-day return: {high_volume[high_volume['horizon']==1]['forward_return'].mean():.4f}")
        print(f"  Win rate: {(high_volume[high_volume['horizon']==1]['forward_return'] > 0).mean():.3f}")
    
    # High regime strength
    high_regime = returns_df[returns_df['regime_strength'] >= 0.8]
    if len(high_regime) > 0:
        print(f"High regime signals (>=0.8): {len(high_regime)}")
        print(f"  Mean 1-day return: {high_regime[high_regime['horizon']==1]['forward_return'].mean():.4f}")
        print(f"  Win rate: {(high_regime[high_regime['horizon']==1]['forward_return'] > 0).mean():.3f}")
    
    # Check for regime strength = 0 issue
    zero_regime = returns_df[returns_df['regime_strength'] == 0.0]
    if len(zero_regime) > 0:
        print(f"\nZero regime strength signals: {len(zero_regime)}")
        print(f"  Mean 1-day return: {zero_regime[zero_regime['horizon']==1]['forward_return'].mean():.4f}")
        print(f"  Win rate: {(zero_regime[zero_regime['horizon']==1]['forward_return'] > 0).mean():.3f}")

if __name__ == "__main__":
    test_signal_predictiveness()
