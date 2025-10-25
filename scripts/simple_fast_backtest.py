#!/usr/bin/env python3
"""
Simple and Fast Expanded Universe Backtest
Fixes the date range and performance issues
"""

import pandas as pd
import numpy as np
from pathlib import Path
import yaml
from datetime import datetime, timedelta
import logging
from typing import Dict, List, Tuple
import sys

# Add project root to path
sys.path.append(str(Path(__file__).parent.parent))

# Setup logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class SimpleFastBacktest:
    """Simple and fast backtest with proper date filtering."""
    
    def __init__(self, config_path: str = "config/baseline_nifty50.yaml"):
        """Initialize with original system configuration."""
        self.config = self._load_config(config_path)
        self.results_dir = Path("results")
        self.results_dir.mkdir(parents=True, exist_ok=True)
        
        logger.info("Initialized Simple Fast Backtest")
    
    def _load_config(self, config_path: str) -> dict:
        """Load configuration from YAML file."""
        with open(config_path, 'r') as f:
            return yaml.safe_load(f)
    
    def load_expanded_universe_data(self, start_date: str, end_date: str) -> Dict[str, pd.DataFrame]:
        """Load data for expanded universe with proper date filtering."""
        logger.info(f"Loading expanded universe data from {start_date} to {end_date}...")
        
        start_dt = pd.to_datetime(start_date).tz_localize('UTC')
        end_dt = pd.to_datetime(end_date).tz_localize('UTC')
        
        data_dir = Path("data/historical")
        all_data = {}
        
        # Load only symbols that have data in the target date range
        for file in data_dir.glob("*_historical.parquet"):
            symbol = file.stem.replace("_historical", "")
            try:
                df = pd.read_parquet(file)
                df.index = pd.to_datetime(df.index)
                # Ensure timezone-aware index
                if df.index.tz is None:
                    df.index = df.index.tz_localize('UTC')
                
                # Filter to target date range FIRST
                df_filtered = df.loc[start_dt:end_dt]
                
                if len(df_filtered) > 50:  # Only include symbols with sufficient data
                    all_data[symbol] = df_filtered
                    logger.info(f"Loaded {symbol}: {len(df_filtered)} rows in target range")
                else:
                    logger.info(f"Skipped {symbol}: insufficient data in range ({len(df_filtered)} rows)")
                    
            except Exception as e:
                logger.warning(f"Failed to load {symbol}: {e}")
        
        logger.info(f"Loaded data for {len(all_data)} symbols with sufficient data in range")
        return all_data
    
    def generate_simple_signals(self, all_data: Dict[str, pd.DataFrame]) -> pd.DataFrame:
        """Generate simple signals using basic technical analysis."""
        logger.info("Generating simple signals...")
        
        signals_data = []
        
        for symbol, df in all_data.items():
            try:
                # Calculate simple technical indicators
                df = df.copy()
                df['sma_20'] = df['close'].rolling(20).mean()
                df['sma_50'] = df['close'].rolling(50).mean()
                df['volume_sma'] = df['volume'].rolling(20).mean()
                df['volume_multiple'] = df['volume'] / df['volume_sma']
                df['momentum_5d'] = df['close'].pct_change(5)
                
                # Generate signals for each day
                for date in df.index:
                    if pd.isna(df.loc[date, 'sma_20']) or pd.isna(df.loc[date, 'sma_50']):
                        continue
                    
                    # Simple signal criteria (relaxed thresholds)
                    price_above_sma20 = df.loc[date, 'close'] > df.loc[date, 'sma_20']
                    price_above_sma50 = df.loc[date, 'close'] > df.loc[date, 'sma_50']
                    volume_ok = df.loc[date, 'volume_multiple'] > 1.2  # Relaxed from 1.8
                    momentum_positive = df.loc[date, 'momentum_5d'] > 0.01  # Relaxed
                    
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
                    if df.loc[date, 'volume_multiple'] > 1.5:
                        score += 0.1
                    
                    # Only include signals with score > 0.3 (relaxed from 0.5)
                    if score > 0.3:
                        signals_data.append({
                            'date': date,
                            'symbol': symbol,
                            'rec_type': 'BUY',
                            'score': score,
                            'passed_gates': True,
                            'breakout_up_score': score,
                            'volume_multiple': df.loc[date, 'volume_multiple'],
                            'regime_strength': 0.7,  # Mock value
                            'risk_level': 'MEDIUM',
                            'current_price': df.loc[date, 'close']
                        })
            
            except Exception as e:
                logger.warning(f"Error processing {symbol}: {e}")
                continue
        
        # Convert to DataFrame
        signals_df = pd.DataFrame(signals_data)
        if not signals_df.empty:
            signals_df['date'] = pd.to_datetime(signals_df['date'])
            signals_df = signals_df.sort_values(['date', 'score'], ascending=[True, False])
        
        logger.info(f"Generated {len(signals_df)} signals total")
        return signals_df
    
    def create_price_panel(self, all_data: Dict[str, pd.DataFrame], 
                          signals_df: pd.DataFrame) -> pd.DataFrame:
        """Create price panel in original format."""
        logger.info("Creating price panel...")
        
        # Get all unique dates from signals
        unique_dates = sorted(signals_df['date'].unique())
        
        # Get all unique symbols from signals
        unique_symbols = sorted(signals_df['symbol'].unique())
        
        # Create price panel
        price_data = {}
        for symbol in unique_symbols:
            if symbol in all_data:
                symbol_prices = []
                for date in unique_dates:
                    if date in all_data[symbol].index:
                        price = all_data[symbol].loc[date, 'close']
                        symbol_prices.append(price)
                    else:
                        # Forward fill if missing
                        symbol_prices.append(symbol_prices[-1] if symbol_prices else np.nan)
                price_data[symbol] = symbol_prices
        
        price_panel = pd.DataFrame(price_data, index=unique_dates)
        logger.info(f"Created price panel: {price_panel.shape}")
        return price_panel
    
    def run_simple_backtest(self, start_date: str = "2024-04-01", 
                          end_date: str = "2024-06-01") -> dict:
        """Run a simple and fast backtest."""
        logger.info(f"Starting simple fast backtest from {start_date} to {end_date}")
        
        try:
            # Load data with proper date filtering
            all_data = self.load_expanded_universe_data(start_date, end_date)
            if not all_data:
                return {"error": "No data loaded"}
            
            # Generate simple signals
            signals_df = self.generate_simple_signals(all_data)
            if signals_df.empty:
                return {"error": "No signals generated"}
            
            # Create price panel
            price_panel = self.create_price_panel(all_data, signals_df)
            
            # Simple portfolio simulation
            logger.info("Running simple portfolio simulation...")
            
            # Get all trading dates
            all_dates = sorted(signals_df['date'].unique())
            
            portfolio_history = []
            current_positions = {}
            portfolio_value = 100000  # Starting value
            
            for date in all_dates:
                # Get signals for this date
                day_signals = signals_df[signals_df['date'] == date].sort_values('score', ascending=False)
                
                # Take top 5 signals (relaxed from 7)
                top_signals = day_signals.head(5)
                
                # Update existing positions
                positions_to_remove = []
                for symbol, position in current_positions.items():
                    if date in price_panel.index and symbol in price_panel.columns:
                        current_price = price_panel.loc[date, symbol]
                        if not pd.isna(current_price):
                            position['current_value'] = position['shares'] * current_price
                            position['unrealized_pnl'] = position['current_value'] - position['cost_basis']
                            
                            # Simple exit condition: 5% stop loss
                            if position['unrealized_pnl'] < -0.05 * position['cost_basis']:
                                positions_to_remove.append(symbol)
                    else:
                        positions_to_remove.append(symbol)
                
                # Remove positions
                for symbol in positions_to_remove:
                    if symbol in current_positions:
                        del current_positions[symbol]
                
                # Add new positions
                for _, signal in top_signals.iterrows():
                    symbol = signal['symbol']
                    
                    if symbol not in current_positions and len(current_positions) < 5:
                        if date in price_panel.index and symbol in price_panel.columns:
                            current_price = price_panel.loc[date, symbol]
                            if not pd.isna(current_price):
                                # Simple position sizing: equal weight
                                position_value = portfolio_value * 0.1  # 10% per position
                                shares = int(position_value / current_price)
                                
                                if shares > 0:
                                    current_positions[symbol] = {
                                        'shares': shares,
                                        'entry_price': current_price,
                                        'cost_basis': shares * current_price,
                                        'current_value': shares * current_price,
                                        'unrealized_pnl': 0
                                    }
                
                # Calculate portfolio metrics
                total_value = sum(pos['current_value'] for pos in current_positions.values())
                total_cost = sum(pos['cost_basis'] for pos in current_positions.values())
                unrealized_pnl = total_value - total_cost
                
                # Simple cost calculation
                total_costs = 0
                for symbol, position in current_positions.items():
                    if date in price_panel.index and symbol in price_panel.columns:
                        current_price = price_panel.loc[date, symbol]
                        if not pd.isna(current_price):
                            turnover = abs(position['shares'] * current_price - position['cost_basis'])
                            costs = turnover * 0.001  # 10 bps
                            total_costs += costs
                
                portfolio_history.append({
                    'date': date,
                    'portfolio_value': total_value,
                    'unrealized_pnl': unrealized_pnl,
                    'total_costs': total_costs,
                    'num_positions': len(current_positions),
                    'positions': list(current_positions.keys())
                })
            
            # Calculate performance metrics
            portfolio_df = pd.DataFrame(portfolio_history)
            if len(portfolio_df) < 2:
                return {"error": "Insufficient portfolio data"}
            
            portfolio_df['returns'] = portfolio_df['portfolio_value'].pct_change()
            portfolio_df['cumulative_returns'] = (1 + portfolio_df['returns']).cumprod() - 1
            
            total_return = portfolio_df['cumulative_returns'].iloc[-1]
            annualized_return = (1 + total_return) ** (252 / len(portfolio_df)) - 1
            volatility = portfolio_df['returns'].std() * np.sqrt(252)
            sharpe_ratio = annualized_return / volatility if volatility > 0 else 0
            
            # Calculate drawdown
            portfolio_df['cumulative_max'] = portfolio_df['portfolio_value'].cummax()
            portfolio_df['drawdown'] = (portfolio_df['portfolio_value'] - portfolio_df['cumulative_max']) / portfolio_df['cumulative_max']
            max_drawdown = portfolio_df['drawdown'].min()
            
            # Calculate win rate
            positive_days = (portfolio_df['returns'] > 0).sum()
            total_days = len(portfolio_df)
            win_rate = positive_days / total_days if total_days > 0 else 0
            
            # Save results
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            
            # Save portfolio
            portfolio_file = self.results_dir / f"simple_fast_portfolio_{timestamp}.csv"
            portfolio_df.to_csv(portfolio_file, index=False)
            
            # Save signals
            signals_file = self.results_dir / f"simple_fast_signals_{timestamp}.csv"
            signals_df.to_csv(signals_file, index=False)
            
            metrics = {
                'total_return': total_return,
                'annualized_return': annualized_return,
                'volatility': volatility,
                'sharpe_ratio': sharpe_ratio,
                'max_drawdown': max_drawdown,
                'win_rate': win_rate,
                'total_costs': portfolio_df['total_costs'].sum(),
                'total_days': total_days,
                'positive_days': positive_days,
                'num_signals': len(signals_df)
            }
            
            # Save metrics
            metrics_file = self.results_dir / f"simple_fast_metrics_{timestamp}.json"
            import json
            with open(metrics_file, 'w') as f:
                json.dump(metrics, f, indent=2, default=str)
            
            logger.info(f"Simple fast backtest completed!")
            logger.info(f"  Portfolio: {portfolio_file}")
            logger.info(f"  Signals: {signals_file}")
            logger.info(f"  Metrics: {metrics_file}")
            
            return {
                "status": "success",
                "metrics": metrics,
                "portfolio_file": str(portfolio_file),
                "signals_file": str(signals_file),
                "metrics_file": str(metrics_file)
            }
            
        except Exception as e:
            logger.error(f"Simple fast backtest failed: {e}")
            import traceback
            traceback.print_exc()
            return {"error": str(e)}

def main():
    """Main function to run the simple fast backtest."""
    import argparse
    
    parser = argparse.ArgumentParser(description="Run simple fast expanded universe backtest")
    parser.add_argument("--start-date", default="2024-04-01", help="Start date (YYYY-MM-DD)")
    parser.add_argument("--end-date", default="2024-06-01", help="End date (YYYY-MM-DD)")
    parser.add_argument("--config", default="config/baseline_nifty50.yaml", help="Configuration file")
    
    args = parser.parse_args()
    
    # Run backtest
    backtest = SimpleFastBacktest(args.config)
    result = backtest.run_simple_backtest(args.start_date, args.end_date)
    
    if "error" in result:
        print(f"Backtest failed: {result['error']}")
        return 1
    
    # Print results
    print("\n" + "="*80)
    print("SIMPLE FAST EXPANDED UNIVERSE BACKTEST RESULTS")
    print("="*80)
    print(f"Period: {args.start_date} to {args.end_date}")
    print(f"Configuration: {args.config}")
    print("\nPerformance Metrics:")
    print("-" * 40)
    
    metrics = result['metrics']
    print(f"Total Return: {metrics['total_return']:.2%}")
    print(f"Annualized Return: {metrics['annualized_return']:.2%}")
    print(f"Volatility: {metrics['volatility']:.2%}")
    print(f"Sharpe Ratio: {metrics['sharpe_ratio']:.2f}")
    print(f"Max Drawdown: {metrics['max_drawdown']:.2%}")
    print(f"Win Rate: {metrics['win_rate']:.2%}")
    print(f"Total Costs: {metrics['total_costs']:.2f}")
    print(f"Total Days: {metrics['total_days']}")
    print(f"Positive Days: {metrics['positive_days']}")
    print(f"Signals Generated: {metrics['num_signals']}")
    
    print(f"\nFiles saved:")
    print(f"  Portfolio: {result['portfolio_file']}")
    print(f"  Signals: {result['signals_file']}")
    print(f"  Metrics: {result['metrics_file']}")
    print("="*80)
    
    return 0

if __name__ == "__main__":
    exit(main())
