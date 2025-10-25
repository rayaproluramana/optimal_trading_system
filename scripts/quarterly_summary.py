#!/usr/bin/env python3
"""
Multi-Market Quarterly Comparison Summary
========================================

Create a summary of quarterly backtest results for both NSE and US markets.
"""

import pandas as pd
import numpy as np

def main():
    print('=' * 80)
    print('MULTI-MARKET QUARTERLY BACKTEST COMPARISON SUMMARY')
    print('=' * 80)
    print()

    # Load NSE quarterly data
    try:
        nse_data = pd.read_csv('allq_clean_quarterly.csv')
        print('NSE Market (Indian Stocks) - Quarterly Results:')
        print(f'   Quarters: {len(nse_data)}')
        print(f'   Date Range: {nse_data["start"].min()} to {nse_data["end"].max()}')
        
        if 'nw_sharpe' in nse_data.columns:
            nse_positive = (nse_data['nw_sharpe'] > 0).sum()
            nse_avg_sharpe = nse_data['nw_sharpe'].mean()
            print(f'   Positive Sharpe Quarters: {nse_positive}/{len(nse_data)}')
            print(f'   Average NW-Sharpe: {nse_avg_sharpe:.2f}')
        
        print()
    except Exception as e:
        print(f'NSE data error: {e}')
        nse_data = None

    # Load US quarterly data
    try:
        us_data = pd.read_csv('results/us_quarterly_backtest.csv')
        print('US Market - Quarterly Results:')
        print(f'   Quarters: {len(us_data)}')
        print(f'   Date Range: {us_data["start"].min()} to {us_data["end"].max()}')
        
        us_positive = (us_data['nw_sharpe'] > 0).sum()
        us_avg_sharpe = us_data['nw_sharpe'].mean()
        us_avg_return = us_data['ann_return'].mean()
        us_avg_vol = us_data['volatility'].mean()
        
        print(f'   Positive Sharpe Quarters: {us_positive}/{len(us_data)}')
        print(f'   Average NW-Sharpe: {us_avg_sharpe:.2f}')
        print(f'   Average Annual Return: {us_avg_return:.1f}%')
        print(f'   Average Volatility: {us_avg_vol:.1f}%')
        
        print()
    except Exception as e:
        print(f'US data error: {e}')
        us_data = None

    # Comparison
    if nse_data is not None and us_data is not None:
        print('Comparison Analysis:')
        if 'nw_sharpe' in nse_data.columns:
            nse_avg_sharpe = nse_data['nw_sharpe'].mean()
            if nse_avg_sharpe > us_avg_sharpe:
                print(f'   Better Performance: NSE Market (Sharpe: {nse_avg_sharpe:.2f} vs {us_avg_sharpe:.2f})')
            else:
                print(f'   Better Performance: US Market (Sharpe: {us_avg_sharpe:.2f} vs {nse_avg_sharpe:.2f})')
        
        nse_consistency = nse_positive / len(nse_data) * 100 if 'nw_sharpe' in nse_data.columns else 0
        us_consistency = us_positive / len(us_data) * 100
        
        print(f'   NSE Consistency: {nse_consistency:.1f}% positive quarters')
        print(f'   US Consistency: {us_consistency:.1f}% positive quarters')
        
        if nse_consistency > us_consistency:
            print('   More Consistent: NSE Market')
        else:
            print('   More Consistent: US Market')

    print()
    print('=' * 80)

if __name__ == "__main__":
    main()
