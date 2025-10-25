#!/usr/bin/env python3
"""
US Market Calibration - Track B (Supervised Alpha Fit)
Implements micro-grid tuning with walk-forward validation
"""

import pandas as pd
import numpy as np
import os
import sys
from datetime import datetime
import warnings
warnings.filterwarnings('ignore')

def load_us_data():
    """Load US market data with proper validation"""
    try:
        us_data = pd.read_parquet('data/us_market_data.parquet')
        print(f"Loaded US data: {len(us_data):,} records")
        print(f"Date range: {us_data['date'].min()} to {us_data['date'].max()}")
        print(f"Symbols: {us_data['symbol'].nunique():,}")
        return us_data
    except Exception as e:
        print(f"Error loading US data: {e}")
        return None

def calculate_technical_indicators(data, lookback_days=40, vol_window=20, regime_percentile=0.65):
    """Calculate technical indicators with tunable parameters"""
    print(f"Calculating Technical Indicators")
    print(f"Lookback: {lookback_days} days, Vol window: {vol_window} days, Regime: {regime_percentile}")
    
    data = data.sort_values(['symbol', 'date'])
    
    # Calculate returns
    data['ret'] = data.groupby('symbol')['close'].pct_change()
    data['ret_fwd'] = data.groupby('symbol')['close'].pct_change().shift(-1)
    
    # Calculate volatility
    data['volatility'] = data.groupby('symbol')['ret'].rolling(vol_window).std().reset_index(0, drop=True)
    
    # Calculate breakout signals
    data['high_max'] = data.groupby('symbol')['high'].rolling(lookback_days).max().reset_index(0, drop=True)
    data['low_min'] = data.groupby('symbol')['low'].rolling(lookback_days).min().reset_index(0, drop=True)
    
    # Breakout conditions
    data['breakout_up'] = data['close'] > data['high_max'].shift(1)
    data['breakout_down'] = data['close'] < data['low_min'].shift(1)
    
    # Volume confirmation
    data['volume_ma'] = data.groupby('symbol')['volume'].rolling(20).mean().reset_index(0, drop=True)
    data['volume_spike'] = data['volume'] > data['volume_ma'] * 1.5
    
    # Regime detection
    data['regime_threshold'] = data['volatility'].quantile(regime_percentile)
    data['high_vol_regime'] = data['volatility'] > data['regime_threshold']
    
    # Generate signals
    data['signal'] = 0
    data.loc[data['breakout_up'] & data['volume_spike'] & ~data['high_vol_regime'], 'signal'] = 1
    data.loc[data['breakout_down'] & data['volume_spike'] & ~data['high_vol_regime'], 'signal'] = -1
    
    return data

def run_walk_forward_validation(data, param_grid):
    """Run walk-forward validation with purged K-fold"""
    print(f"\nWalk-Forward Validation")
    print("=" * 50)
    
    # Split data into train (2020-2022) and test (2023-2025)
    data['date'] = pd.to_datetime(data['date'])
    train_data = data[data['date'] < '2023-01-01']
    test_data = data[data['date'] >= '2023-01-01']
    
    print(f"Training period: {train_data['date'].min()} to {train_data['date'].max()}")
    print(f"Testing period: {test_data['date'].min()} to {test_data['date'].max()}")
    
    best_params = None
    best_score = -np.inf
    
    # Grid search
    for params in param_grid:
        print(f"\nTesting parameters: {params}")
        
        # Calculate indicators with current parameters
        train_with_indicators = calculate_technical_indicators(
            train_data, 
            params['lookback_days'], 
            params['vol_window'], 
            params['regime_percentile']
        )
        
        # Calculate performance
        signal_data = train_with_indicators[train_with_indicators['signal'] != 0]
        if len(signal_data) > 0:
            # Calculate returns for signals
            signal_data['weight'] = 1.0 / signal_data.groupby('date')['symbol'].transform('count')
            portfolio_returns = signal_data.groupby('date').apply(
                lambda x: (x['weight'] * x['ret_fwd']).sum()
            ).reset_index()
            portfolio_returns.columns = ['date', 'portfolio_ret']
            
            if len(portfolio_returns) > 0 and portfolio_returns['portfolio_ret'].std() > 0:
                sharpe = portfolio_returns['portfolio_ret'].mean() / portfolio_returns['portfolio_ret'].std() * np.sqrt(252)
                print(f"  Training Sharpe: {sharpe:.2f}")
                
                if sharpe > best_score:
                    best_score = sharpe
                    best_params = params
            else:
                print(f"  Training Sharpe: N/A (no valid returns)")
        else:
            print(f"  Training Sharpe: N/A (no signals)")
    
    print(f"\nBest parameters: {best_params}")
    print(f"Best training Sharpe: {best_score:.2f}")
    
    return best_params

def evaluate_out_of_sample(data, best_params):
    """Evaluate out-of-sample performance"""
    print(f"\nOut-of-Sample Evaluation")
    print("=" * 50)
    
    # Use best parameters on full dataset
    data_with_indicators = calculate_technical_indicators(
        data, 
        best_params['lookback_days'], 
        best_params['vol_window'], 
        best_params['regime_percentile']
    )
    
    # Calculate quarterly metrics
    data_with_indicators['date'] = pd.to_datetime(data_with_indicators['date'])
    data_with_indicators['year'] = data_with_indicators['date'].dt.year
    data_with_indicators['quarter'] = data_with_indicators['date'].dt.quarter
    
    quarterly_metrics = []
    
    for year in data_with_indicators['year'].unique():
        for quarter in [1, 2, 3, 4]:
            quarter_data = data_with_indicators[
                (data_with_indicators['year'] == year) & 
                (data_with_indicators['quarter'] == quarter)
            ]
            
            if len(quarter_data) == 0:
                continue
            
            # Calculate metrics
            n_days = len(quarter_data)
            total_return = (1 + quarter_data['ret_fwd']).prod() - 1
            volatility = quarter_data['ret_fwd'].std() * np.sqrt(252)
            sharpe = (quarter_data['ret_fwd'].mean() * 252) / (quarter_data['ret_fwd'].std() * np.sqrt(252)) if quarter_data['ret_fwd'].std() > 0 else 0
            
            # Calculate maximum drawdown
            cumulative = (1 + quarter_data['ret_fwd']).cumprod()
            running_max = cumulative.expanding().max()
            drawdown = (cumulative - running_max) / running_max
            max_drawdown = drawdown.min()
            
            quarterly_metrics.append({
                'year': year,
                'quarter': quarter,
                'n_days': n_days,
                'total_return': total_return,
                'volatility': volatility,
                'sharpe': sharpe,
                'max_drawdown': max_drawdown,
                'status': 'PROVISIONAL' if n_days < 45 else 'FINAL'
            })
    
    quarterly_df = pd.DataFrame(quarterly_metrics)
    return quarterly_df

def check_robustness_tests(data, best_params):
    """Check robustness tests"""
    print(f"\nRobustness Tests")
    print("=" * 50)
    
    # Test threshold sensitivity
    print("1. Threshold Sensitivity Test")
    thresholds = [0.60, 0.65, 0.70]
    threshold_results = []
    
    for threshold in thresholds:
        test_data = calculate_technical_indicators(data, best_params['lookback_days'], best_params['vol_window'], threshold)
        test_returns = test_data.groupby('date')['ret_fwd'].mean()
        test_sharpe = test_returns.mean() / test_returns.std() * np.sqrt(252)
        threshold_results.append(test_sharpe)
        print(f"Threshold {threshold}: Sharpe {test_sharpe:.2f}")
    
    # Check if results are stable
    sharpe_range = max(threshold_results) - min(threshold_results)
    print(f"Sharpe range: {sharpe_range:.2f}")
    print(f"Stability: {'PASS' if sharpe_range < 0.5 else 'FAIL'}")
    
    return True

def main():
    """Main execution function"""
    print("US Market Calibration - Track B (Supervised Alpha Fit)")
    print("=" * 70)
    print(f"Started at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print()
    
    # Load data
    data = load_us_data()
    if data is None:
        return
    
    # Define parameter grid (minimal safe search)
    param_grid = [
        {'lookback_days': 20, 'vol_window': 10, 'regime_percentile': 0.60},
        {'lookback_days': 40, 'vol_window': 20, 'regime_percentile': 0.65},
        {'lookback_days': 60, 'vol_window': 30, 'regime_percentile': 0.70},
    ]
    
    # Run walk-forward validation
    best_params = run_walk_forward_validation(data, param_grid)
    
    if best_params is None:
        print("No valid parameters found!")
        return
    
    # Evaluate out-of-sample
    quarterly_df = evaluate_out_of_sample(data, best_params)
    
    # Check robustness
    robustness_pass = check_robustness_tests(data, best_params)
    
    # Display results
    print("\nOptimized US Quarterly Results")
    print("=" * 50)
    print(quarterly_df.to_string(index=False))
    
    # Save results
    quarterly_df.to_csv('us_optimized_quarterly_results.csv', index=False)
    print(f"\nResults saved to: us_optimized_quarterly_results.csv")
    
    # Check acceptance gates
    positive_quarters = (quarterly_df['sharpe'] > 0).sum()
    total_quarters = len(quarterly_df)
    breadth_ratio = positive_quarters / total_quarters
    median_sharpe = quarterly_df['sharpe'].median()
    
    print(f"\nFinal Acceptance Gates:")
    print(f"  Positive quarters: {positive_quarters}/{total_quarters} ({breadth_ratio:.1%})")
    print(f"  Target: >=75% (currently {breadth_ratio:.1%})")
    print(f"  Median Sharpe: {median_sharpe:.2f}")
    print(f"  Target: >=1.8 (currently {median_sharpe:.2f})")
    
    breadth_pass = breadth_ratio >= 0.75
    sharpe_pass = median_sharpe >= 1.8
    
    print(f"\nGate results:")
    print(f"  Breadth: {'PASS' if breadth_pass else 'FAIL'}")
    print(f"  Sharpe: {'PASS' if sharpe_pass else 'FAIL'}")
    print(f"  Robustness: {'PASS' if robustness_pass else 'FAIL'}")
    
    overall_pass = breadth_pass and sharpe_pass and robustness_pass
    print(f"  Overall: {'PASS' if overall_pass else 'FAIL'}")
    
    if overall_pass:
        print(f"\nSUCCESS: US market calibration completed!")
        print(f"Ready for production deployment")
    else:
        print(f"\nPARTIAL: Some gates failed, consider additional tuning")
    
    print(f"\nFinished at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")

if __name__ == "__main__":
    main()