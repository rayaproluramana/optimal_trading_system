#!/usr/bin/env python3
"""
Calculate overall returns after 530 trading days
"""

import pandas as pd
import numpy as np

def calculate_overall_returns():
    # Load the latest daily data
    df = pd.read_csv('results/daily_backtest_data_20251024_124350.csv')
    df['date'] = pd.to_datetime(df['date'])
    
    # Calculate cumulative returns
    df['cumulative_return'] = (1 + df['basket_ret']).cumprod() - 1
    
    # Get the final cumulative return
    final_return = df['cumulative_return'].iloc[-1]
    total_days = len(df)
    
    print(f"Total Trading Days: {total_days}")
    print(f"Overall Return: {final_return:.4f} ({final_return*100:.2f}%)")
    print(f"Start Date: {df['date'].iloc[0].strftime('%Y-%m-%d')}")
    print(f"End Date: {df['date'].iloc[-1].strftime('%Y-%m-%d')}")
    
    # Calculate annualized return
    years = total_days / 252  # Assuming 252 trading days per year
    annualized_return = (1 + final_return) ** (1/years) - 1
    print(f"Annualized Return: {annualized_return:.4f} ({annualized_return*100:.2f}%)")
    
    # Show some key statistics
    print(f"\nKey Statistics:")
    print(f"Average Daily Return: {df['basket_ret'].mean():.6f} ({df['basket_ret'].mean()*100:.4f}%)")
    print(f"Daily Return Std Dev: {df['basket_ret'].std():.6f} ({df['basket_ret'].std()*100:.4f}%)")
    print(f"Max Daily Return: {df['basket_ret'].max():.6f} ({df['basket_ret'].max()*100:.4f}%)")
    print(f"Min Daily Return: {df['basket_ret'].min():.6f} ({df['basket_ret'].min()*100:.4f}%)")
    print(f"Positive Days: {(df['basket_ret'] > 0).sum()} / {total_days} ({(df['basket_ret'] > 0).mean()*100:.1f}%)")
    
    # Calculate Sharpe ratio
    sharpe_ratio = df['basket_ret'].mean() / df['basket_ret'].std() * np.sqrt(252)
    print(f"Sharpe Ratio: {sharpe_ratio:.2f}")
    
    # Show quarterly breakdown
    print(f"\nQuarterly Performance Summary:")
    df['quarter'] = df['date'].dt.to_period('Q')
    quarterly_returns = df.groupby('quarter')['cumulative_return'].last()
    
    for quarter, ret in quarterly_returns.items():
        print(f"{quarter}: {ret:.4f} ({ret*100:.2f}%)")

if __name__ == "__main__":
    calculate_overall_returns()

