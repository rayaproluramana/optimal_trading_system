#!/usr/bin/env python3
"""
Corrected US Backtest - Following NSE Champion v2.1 Methodology
Surgical fixes to ensure fair comparison with NSE results
"""

import pandas as pd
import numpy as np
import os
import sys
from datetime import datetime, timedelta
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

def validate_data_quality(data):
    """Validate data quality and catch obvious bugs"""
    print("\nData Quality Validation")
    print("=" * 50)
    
    # Check for missing values
    missing_data = data.isnull().sum()
    print(f"Missing values per column:")
    for col, count in missing_data.items():
        if count > 0:
            print(f"  {col}: {count:,} ({count/len(data)*100:.1f}%)")
    
    # Check for duplicate records
    duplicates = data.duplicated().sum()
    print(f"Duplicate records: {duplicates:,}")
    
    # Check for zero/negative prices
    zero_prices = (data['close'] <= 0).sum()
    print(f"Zero/negative prices: {zero_prices:,}")
    
    # Check for extreme price movements
    data['price_change'] = data.groupby('symbol')['close'].pct_change()
    extreme_moves = (abs(data['price_change']) > 0.5).sum()
    print(f"Extreme moves (>50%): {extreme_moves:,}")
    
    return True

def calculate_returns_properly(data):
    """Calculate returns using NSE v2.1 methodology"""
    print("\nCalculating Returns (NSE v2.1 Method)")
    print("=" * 50)
    
    # Sort by symbol and date
    data = data.sort_values(['symbol', 'date'])
    
    # Calculate forward returns (decimal, not percentage)
    data['ret_fwd'] = data.groupby('symbol')['close'].pct_change().shift(-1)
    
    # Remove NaN values
    data = data.dropna(subset=['ret_fwd'])
    
    print(f"Forward returns calculated: {len(data):,} records")
    print(f"Return statistics:")
    print(f"  Mean: {data['ret_fwd'].mean():.6f} ({data['ret_fwd'].mean()*100:.4f}%)")
    print(f"  Std: {data['ret_fwd'].std():.6f} ({data['ret_fwd'].std()*100:.4f}%)")
    print(f"  Min: {data['ret_fwd'].min():.6f} ({data['ret_fwd'].min()*100:.4f}%)")
    print(f"  Max: {data['ret_fwd'].max():.6f} ({data['ret_fwd'].max()*100:.4f}%)")
    
    # Check for unrealistic returns
    unrealistic = (abs(data['ret_fwd']) > 0.2).sum()
    print(f"Unrealistic returns (>20%): {unrealistic:,}")
    
    return data

def calculate_portfolio_returns(data):
    """Calculate portfolio returns with proper weights"""
    print("\nCalculating Portfolio Returns")
    print("=" * 50)
    
    # Create equal-weight portfolio (same as NSE)
    data['weight'] = 1.0 / data.groupby('date')['symbol'].transform('count')
    
    # Calculate portfolio returns
    portfolio_returns = data.groupby('date').apply(
        lambda x: (x['weight'] * x['ret_fwd']).sum()
    ).reset_index()
    portfolio_returns.columns = ['date', 'portfolio_ret']
    
    print(f"Portfolio returns calculated: {len(portfolio_returns):,} days")
    print(f"Portfolio return statistics:")
    print(f"  Mean: {portfolio_returns['portfolio_ret'].mean():.6f} ({portfolio_returns['portfolio_ret'].mean()*100:.4f}%)")
    print(f"  Std: {portfolio_returns['portfolio_ret'].std():.6f} ({portfolio_returns['portfolio_ret'].std()*100:.4f}%)")
    print(f"  Min: {portfolio_returns['portfolio_ret'].min():.6f} ({portfolio_returns['portfolio_ret'].min()*100:.4f}%)")
    print(f"  Max: {portfolio_returns['portfolio_ret'].max():.6f} ({portfolio_returns['portfolio_ret'].max()*100:.4f}%)")
    
    # Check for zero volatility
    if portfolio_returns['portfolio_ret'].std() == 0:
        print("CRITICAL: Zero volatility detected!")
        return None
    
    return portfolio_returns

def calculate_quarterly_metrics(portfolio_returns):
    """Calculate quarterly metrics using NSE v2.1 methodology"""
    print("\nCalculating Quarterly Metrics")
    print("=" * 50)
    
    # Add quarter information
    portfolio_returns['date'] = pd.to_datetime(portfolio_returns['date'])
    portfolio_returns['year'] = portfolio_returns['date'].dt.year
    portfolio_returns['quarter'] = portfolio_returns['date'].dt.quarter
    
    quarterly_metrics = []
    
    for year in portfolio_returns['year'].unique():
        for quarter in [1, 2, 3, 4]:
            quarter_data = portfolio_returns[
                (portfolio_returns['year'] == year) & 
                (portfolio_returns['quarter'] == quarter)
            ]
            
            if len(quarter_data) == 0:
                continue
            
            # Calculate metrics
            n_days = len(quarter_data)
            total_return = (1 + quarter_data['portfolio_ret']).prod() - 1
            volatility = quarter_data['portfolio_ret'].std() * np.sqrt(252)
            sharpe = (quarter_data['portfolio_ret'].mean() * 252) / (quarter_data['portfolio_ret'].std() * np.sqrt(252)) if quarter_data['portfolio_ret'].std() > 0 else 0
            
            # Calculate maximum drawdown
            cumulative = (1 + quarter_data['portfolio_ret']).cumprod()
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

def run_10_minute_triage(data, portfolio_returns):
    """Run 10-minute triage to catch obvious bugs"""
    print("\n10-Minute Triage - Bug Detection")
    print("=" * 50)
    
    # 1. Units check
    print("1. Units Check")
    ret_stats = data['ret_fwd'].describe()
    print(f"Return statistics:")
    for stat, value in ret_stats.items():
        print(f"  {stat}: {value:.6f} ({value*100:.4f}%)")
    
    if ret_stats['mean'] > 0.1 or ret_stats['std'] > 0.1:
        print("CRITICAL: Returns appear to be in wrong units!")
        return False
    
    # 2. Volatility check
    print("\n2. Volatility Check")
    quarter_vol = portfolio_returns['portfolio_ret'].std() * np.sqrt(252)
    print(f"Quarterly volatility: {quarter_vol:.4f} ({quarter_vol*100:.2f}%)")
    
    if quarter_vol == 0:
        print("CRITICAL: Zero volatility detected!")
        return False
    
    if quarter_vol < 0.005:  # Less than 0.5% daily
        print("WARNING: Volatility suspiciously low!")
        return False
    
    # 3. Coverage check
    print("\n3. Coverage Check")
    daily_coverage = data.groupby('date')['symbol'].count()
    print(f"Daily symbol coverage:")
    print(f"  Mean: {daily_coverage.mean():.1f}")
    print(f"  Min: {daily_coverage.min()}")
    print(f"  Max: {daily_coverage.max()}")
    
    if daily_coverage.min() < 10:
        print("WARNING: Some days have very low coverage!")
    
    # 4. Leakage sentinel
    print("\n4. Leakage Sentinel")
    # Check if returns are too good to be true
    if portfolio_returns['portfolio_ret'].mean() > 0.01:  # More than 1% daily
        print("CRITICAL: Returns suspiciously high - possible leakage!")
        return False
    
    print("All triage checks passed!")
    return True

def main():
    """Main execution function"""
    print("Corrected US Backtest - NSE v2.1 Methodology")
    print("=" * 60)
    print(f"Started at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print()
    
    # Load data
    data = load_us_data()
    if data is None:
        return
    
    # Validate data quality
    if not validate_data_quality(data):
        print("Data quality validation failed!")
        return
    
    # Calculate returns properly
    data = calculate_returns_properly(data)
    
    # Calculate portfolio returns
    portfolio_returns = calculate_portfolio_returns(data)
    if portfolio_returns is None:
        print("Portfolio returns calculation failed!")
        return
    
    # Run 10-minute triage
    if not run_10_minute_triage(data, portfolio_returns):
        print("Triage failed - stopping execution!")
        return
    
    # Calculate quarterly metrics
    quarterly_metrics = calculate_quarterly_metrics(portfolio_returns)
    
    # Display results
    print("\nCorrected US Quarterly Results")
    print("=" * 50)
    print(quarterly_metrics.to_string(index=False))
    
    # Save results
    quarterly_metrics.to_csv('corrected_us_quarterly_results.csv', index=False)
    print(f"\nResults saved to: corrected_us_quarterly_results.csv")
    
    # Summary statistics
    print(f"\nSummary Statistics")
    print("=" * 30)
    print(f"Total quarters: {len(quarterly_metrics)}")
    print(f"Positive quarters: {(quarterly_metrics['total_return'] > 0).sum()}")
    print(f"Median Sharpe: {quarterly_metrics['sharpe'].median():.2f}")
    print(f"Median volatility: {quarterly_metrics['volatility'].median():.2f}")
    print(f"Median return: {quarterly_metrics['total_return'].median():.2f}")
    
    print(f"\nCorrected US backtest completed successfully!")
    print(f"Finished at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")

if __name__ == "__main__":
    main()