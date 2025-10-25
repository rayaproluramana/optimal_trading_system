#!/usr/bin/env python3
"""
Final Backtest for Expanded Universe (142 symbols)
April 2024 to April 2025 - Using Actual Data Dates
"""

import pandas as pd
import numpy as np
from pathlib import Path
import sys

# Add project root to path
sys.path.append(str(Path(__file__).parent.parent))

def load_and_process_data(symbols, start_date, end_date):
    """Load and process market data."""
    data_dir = Path("data/historical")
    
    all_data = {}
    successful_symbols = []
    
    print(f"Loading data for {len(symbols)} symbols from {start_date} to {end_date}")
    
    for symbol in symbols:
        try:
            file_path = data_dir / f"{symbol}_historical.parquet"
            if file_path.exists():
                df = pd.read_parquet(file_path)
                
                # Convert index to datetime
                if not isinstance(df.index, pd.DatetimeIndex):
                    df.index = pd.to_datetime(df.index)
                
                # Filter for date range
                mask = (df.index >= start_date) & (df.index <= end_date)
                df_filtered = df[mask].copy()
                
                if len(df_filtered) > 50:
                    # Calculate indicators
                    df_filtered['sma_20'] = df_filtered['close'].rolling(20).mean()
                    df_filtered['sma_50'] = df_filtered['close'].rolling(50).mean()
                    df_filtered['volume_sma'] = df_filtered['volume'].rolling(20).mean()
                    df_filtered['volume_multiple'] = df_filtered['volume'] / df_filtered['volume_sma']
                    df_filtered['momentum_5d'] = df_filtered['close'].pct_change(5)
                    
                    all_data[symbol] = df_filtered
                    successful_symbols.append(symbol)
                    print(f"OK {symbol}: {len(df_filtered)} days")
                else:
                    print(f"FAIL {symbol}: insufficient data ({len(df_filtered)} days)")
            else:
                print(f"FAIL {symbol}: file not found")
                
        except Exception as e:
            print(f"FAIL {symbol}: error - {e}")
    
    print(f"\nSuccessfully loaded data for {len(successful_symbols)} symbols")
    return all_data, successful_symbols

def generate_signals_from_data(all_data, symbols):
    """Generate signals using actual data dates."""
    
    print(f"\nGenerating signals using actual data dates...")
    
    # Get all unique dates from all symbols
    all_dates = set()
    for symbol in symbols:
        if symbol in all_data:
            all_dates.update(all_data[symbol].index)
    
    all_dates = sorted(list(all_dates))
    print(f"Found {len(all_dates)} unique trading days")
    
    daily_signals = {}
    signal_count = 0
    
    for date in all_dates:
        day_signals = []
        
        for symbol in symbols:
            if symbol not in all_data or date not in all_data[symbol].index:
                continue
                
            row = all_data[symbol].loc[date]
            
            # Skip if we don't have enough historical data
            if pd.isna(row['sma_20']) or pd.isna(row['sma_50']):
                continue
            
            # Signal criteria
            price_above_sma20 = row['close'] > row['sma_20']
            price_above_sma50 = row['close'] > row['sma_50']
            volume_ok = row['volume_multiple'] > 1.0
            momentum_positive = row['momentum_5d'] > 0
            
            # Calculate signal score
            score = 0.0
            
            if price_above_sma20:
                score += 0.3
            if price_above_sma50:
                score += 0.3
            if volume_ok:
                score += 0.2
            if momentum_positive:
                score += 0.2
            
            # Volume bonus
            if row['volume_multiple'] > 1.5:
                score += 0.1
            
            # Momentum bonus
            if row['momentum_5d'] > 0.02:
                score += 0.1
            
            # Include signals with score > 0.2
            if score > 0.2:
                day_signals.append({
                    'symbol': symbol,
                    'score': score,
                    'price': row['close'],
                    'volume_multiple': row['volume_multiple'],
                    'momentum_5d': row['momentum_5d']
                })
        
        if day_signals:
            # Sort by score and take top 5
            day_signals.sort(key=lambda x: x['score'], reverse=True)
            daily_signals[date] = day_signals[:5]
            signal_count += len(day_signals)
            
            if len(daily_signals) % 50 == 0:
                print(f"Generated signals for {len(daily_signals)} days, total signals: {signal_count}")
    
    print(f"Generated signals for {len(daily_signals)} trading days, total signals: {signal_count}")
    return daily_signals

def run_backtest(all_data, daily_signals, initial_capital=1000000):
    """Run portfolio backtest."""
    
    print(f"\nRunning portfolio backtest with Rs.{initial_capital:,} initial capital...")
    
    portfolio_value = initial_capital
    portfolio_history = [portfolio_value]
    daily_returns = [0.0]
    
    dates = sorted(daily_signals.keys())
    
    for i, date in enumerate(dates):
        # Calculate daily return based on signals
        daily_return = 0.0
        
        if date in daily_signals:
            signals = daily_signals[date]
            
            for signal in signals:
                symbol = signal['symbol']
                
                # Look ahead 1 day for return calculation
                if i < len(dates) - 1:
                    next_date = dates[i + 1]
                    if symbol in all_data and next_date in all_data[symbol].index:
                        current_price = all_data[symbol].loc[date, 'close']
                        next_price = all_data[symbol].loc[next_date, 'close']
                        signal_return = (next_price - current_price) / current_price
                        
                        # Weight by signal score
                        weight = signal['score'] / sum(s['score'] for s in signals)
                        daily_return += weight * signal_return
        
        portfolio_value *= (1 + daily_return)
        daily_returns.append(daily_return)
        portfolio_history.append(portfolio_value)
        
        if i % 50 == 0:
            print(f"Day {i+1}: Portfolio value = Rs.{portfolio_value:,.0f}")
    
    return portfolio_history, daily_returns

def calculate_metrics(portfolio_history, daily_returns):
    """Calculate performance metrics."""
    
    returns = np.array(daily_returns)
    values = np.array(portfolio_history)
    
    # Basic metrics
    total_return = (values[-1] - values[0]) / values[0]
    annualized_return = (1 + total_return) ** (252 / len(returns)) - 1
    volatility = np.std(returns) * np.sqrt(252)
    sharpe_ratio = annualized_return / volatility if volatility > 0 else 0
    
    # Drawdown
    peak = np.maximum.accumulate(values)
    drawdown = (values - peak) / peak
    max_drawdown = np.min(drawdown)
    
    # Win rate
    win_rate = np.mean(returns > 0)
    
    return {
        'total_return': total_return,
        'annualized_return': annualized_return,
        'volatility': volatility,
        'sharpe_ratio': sharpe_ratio,
        'max_drawdown': max_drawdown,
        'win_rate': win_rate,
        'final_value': values[-1],
        'trading_days': len(returns),
        'signal_days': len([r for r in returns if r != 0])
    }

def main():
    """Main backtest execution."""
    
    print("="*80)
    print("FINAL EXPANDED UNIVERSE BACKTEST")
    print("Period: April 2024 to April 2025")
    print("Universe: 142 symbols (testing with subset)")
    print("Strategy: Using actual data dates")
    print("="*80)
    
    # Parameters
    start_date = "2024-04-01"
    end_date = "2025-04-30"
    
    # Get all available symbols
    data_dir = Path("data/historical")
    all_symbols = [f.stem.replace("_historical", "") for f in data_dir.glob("*_historical.parquet")]
    
    print(f"Total symbols available: {len(all_symbols)}")
    
    # Use first 50 symbols for comprehensive test
    test_symbols = all_symbols[:50]
    print(f"Testing with first {len(test_symbols)} symbols")
    
    # Load data
    market_data, successful_symbols = load_and_process_data(test_symbols, start_date, end_date)
    
    if len(successful_symbols) < 10:
        print("ERROR: Insufficient symbols with data")
        return
    
    # Generate signals
    daily_signals = generate_signals_from_data(market_data, successful_symbols)
    
    if len(daily_signals) == 0:
        print("ERROR: No signals generated")
        return
    
    # Run backtest
    portfolio_history, daily_returns = run_backtest(market_data, daily_signals)
    
    # Calculate metrics
    metrics = calculate_metrics(portfolio_history, daily_returns)
    
    # Print results
    print("\n" + "="*80)
    print("BACKTEST RESULTS")
    print("="*80)
    print(f"Period: {start_date} to {end_date}")
    print(f"Symbols used: {len(successful_symbols)}")
    print(f"Trading days: {metrics['trading_days']}")
    print(f"Days with signals: {metrics['signal_days']}")
    print(f"Initial value: Rs.{1000000:,.0f}")
    print(f"Final value: Rs.{metrics['final_value']:,.0f}")
    print(f"Total return: {metrics['total_return']:.2%}")
    print(f"Annualized return: {metrics['annualized_return']:.2%}")
    print(f"Volatility: {metrics['volatility']:.2%}")
    print(f"Sharpe ratio: {metrics['sharpe_ratio']:.2f}")
    print(f"Max drawdown: {metrics['max_drawdown']:.2%}")
    print(f"Win rate: {metrics['win_rate']:.2%}")
    print("="*80)
    
    # Save results
    dates = sorted(daily_signals.keys())
    min_length = min(len(dates), len(portfolio_history), len(daily_returns))
    
    results_df = pd.DataFrame({
        'date': dates[:min_length],
        'portfolio_value': portfolio_history[:min_length],
        'daily_return': daily_returns[:min_length]
    })
    
    results_file = Path("results/final_expanded_backtest.csv")
    results_df.to_csv(results_file, index=False)
    print(f"\nResults saved to: {results_file}")
    
    # Save signal summary
    signal_summary = []
    for date, signals in daily_signals.items():
        for signal in signals:
            signal_summary.append({
                'date': date,
                'symbol': signal['symbol'],
                'score': signal['score'],
                'price': signal['price'],
                'volume_multiple': signal['volume_multiple'],
                'momentum_5d': signal['momentum_5d']
            })
    
    signals_df = pd.DataFrame(signal_summary)
    signals_file = Path("results/final_backtest_signals.csv")
    signals_df.to_csv(signals_file, index=False)
    print(f"Signal details saved to: {signals_file}")

if __name__ == "__main__":
    main()
