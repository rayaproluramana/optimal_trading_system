#!/usr/bin/env python3
"""
Diagnose why alpha is negative despite having balanced BUY/SELL trades
"""

import pandas as pd
import numpy as np
from pathlib import Path

def main():
    print("=== ALPHA DIAGNOSTIC ===")
    
    # Load data
    trades = pd.read_parquet('reports/trades.parquet')
    equity = pd.read_parquet('reports/equity_curve.parquet')
    benchmark = pd.read_parquet('reports/benchmark_curve.parquet')
    
    print(f"\n=== TRADES ANALYSIS ===")
    print(f"Trades shape: {trades.shape}")
    print(f"BUY trades: {(trades['side'] == 'BUY').sum()}")
    print(f"SELL trades: {(trades['side'] == 'SELL').sum()}")
    print(f"Average confidence: {trades['confidence'].mean():.4f}")
    print(f"Confidence range: {trades['confidence'].min():.4f} to {trades['confidence'].max():.4f}")
    
    # Check if we have proper position management
    print(f"\n=== POSITION ANALYSIS ===")
    symbol_counts = trades['symbol'].value_counts()
    print("Trades per symbol:")
    for symbol, count in symbol_counts.items():
        buy_count = (trades[trades['symbol'] == symbol]['side'] == 'BUY').sum()
        sell_count = (trades[trades['symbol'] == symbol]['side'] == 'SELL').sum()
        print(f"  {symbol}: {count} total ({buy_count} BUY, {sell_count} SELL)")
    
    print(f"\n=== EQUITY CURVE ANALYSIS ===")
    print(f"Equity curve shape: {equity.shape}")
    print(f"Starting value: {equity['equity'].iloc[0]:.2f}")
    print(f"Ending value: {equity['equity'].iloc[-1]:.2f}")
    print(f"Total return: {(equity['equity'].iloc[-1] / equity['equity'].iloc[0] - 1) * 100:.2f}%")
    
    print(f"\n=== BENCHMARK ANALYSIS ===")
    print(f"Benchmark shape: {benchmark.shape}")
    print(f"Benchmark columns: {benchmark.columns.tolist()}")
    print(f"Benchmark start: {benchmark['benchmark'].iloc[0]:.2f}")
    print(f"Benchmark end: {benchmark['benchmark'].iloc[-1]:.2f}")
    print(f"Benchmark return: {(benchmark['benchmark'].iloc[-1] / benchmark['benchmark'].iloc[0] - 1) * 100:.2f}%")
    
    # Calculate alpha manually
    equity_returns = equity['equity'].pct_change().dropna()
    benchmark_returns = benchmark['benchmark'].pct_change().dropna()
    
    # Align dates
    common_dates = equity_returns.index.intersection(benchmark_returns.index)
    equity_aligned = equity_returns.loc[common_dates]
    benchmark_aligned = benchmark_returns.loc[common_dates]
    
    alpha_returns = equity_aligned - benchmark_aligned
    alpha_ar = alpha_returns.mean() * 252
    
    print(f"\n=== ALPHA CALCULATION ===")
    print(f"Alpha AR: {alpha_ar:.4f}")
    print(f"Alpha returns mean: {alpha_returns.mean():.6f}")
    print(f"Alpha returns std: {alpha_returns.std():.6f}")
    print(f"Hit rate: {(alpha_returns > 0).mean():.2%}")
    
    # Check if benchmark is synthetic
    print(f"\n=== BENCHMARK SOURCE ===")
    if 'synthetic' in str(benchmark.columns):
        print("WARNING: Using synthetic benchmark - this may be the issue!")
    
    # Check for potential issues
    print(f"\n=== POTENTIAL ISSUES ===")
    
    # 1. Check if positions are being closed properly
    position_imbalance = {}
    for symbol in trades['symbol'].unique():
        symbol_trades = trades[trades['symbol'] == symbol]
        buy_qty = symbol_trades[symbol_trades['side'] == 'BUY']['qty'].sum()
        sell_qty = symbol_trades[symbol_trades['side'] == 'SELL']['qty'].sum()
        imbalance = abs(buy_qty - sell_qty)
        position_imbalance[symbol] = imbalance
        if imbalance > 0.1:  # Significant imbalance
            print(f"  Position imbalance in {symbol}: {imbalance:.2f}")
    
    # 2. Check if we're trading against the trend
    print(f"\n=== TREND ANALYSIS ===")
    for symbol in trades['symbol'].unique():
        symbol_trades = trades[trades['symbol'] == symbol].sort_values('exec_dt')
        if len(symbol_trades) > 1:
            # Check if we're buying high and selling low
            buy_prices = symbol_trades[symbol_trades['side'] == 'BUY']['price']
            sell_prices = symbol_trades[symbol_trades['side'] == 'SELL']['price']
            if len(buy_prices) > 0 and len(sell_prices) > 0:
                avg_buy = buy_prices.mean()
                avg_sell = sell_prices.mean()
                if avg_sell < avg_buy:
                    print(f"  {symbol}: Selling below average buy price ({avg_sell:.2f} vs {avg_buy:.2f})")

if __name__ == "__main__":
    main()
