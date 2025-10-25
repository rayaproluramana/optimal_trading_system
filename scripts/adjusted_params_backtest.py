#!/usr/bin/env python3
"""
Adjusted Parameters Backtest for Expanded Universe
Uses original system's sophisticated parameters but adjusted for expanded universe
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

class AdjustedParamsBacktest:
    """Backtest with original system parameters adjusted for expanded universe."""
    
    def __init__(self, config_path: str = "config/baseline_nifty50.yaml"):
        """Initialize with original system configuration."""
        self.config = self._load_config(config_path)
        self.results_dir = Path("results")
        self.results_dir.mkdir(parents=True, exist_ok=True)
        
        # Adjusted parameters for expanded universe
        self.params = {
            # Signal thresholds (adjusted from original)
            'breakout_threshold': 0.35,  # Original: 0.40, Adjusted: 0.35
            'volume_threshold': 1.5,    # Original: 1.80, Adjusted: 1.5
            'regime_threshold': 0.55,    # Original: 0.60, Adjusted: 0.55
            'momentum_threshold': 0.02,  # Original: 0.03, Adjusted: 0.02
            
            # Portfolio parameters
            'top_k': 7,                 # Original: 5, Adjusted: 7 for more diversification
            'position_size': 0.12,      # Original: 0.10, Adjusted: 0.12 per position
            'max_positions': 7,          # Original: 5, Adjusted: 7
            
            # Risk management
            'stop_loss': 0.08,          # Original: 0.05, Adjusted: 0.08 (wider stops)
            'take_profit': 0.15,        # Original: 0.12, Adjusted: 0.15
            'max_drawdown': 0.12,       # Original: 0.10, Adjusted: 0.12
            
            # Cost parameters
            'base_cost_bps': 7.5,       # Original: 7.5 bps
            'spread_cost_bps': 2.5,     # Original: 2.5 bps
            'total_cost_bps': 10.0,     # Total: 10 bps
            
            # Technical analysis parameters
            'sma_short': 20,            # Original: 20
            'sma_long': 50,             # Original: 50
            'volume_window': 20,        # Original: 20
            'momentum_window': 5,       # Original: 5
            'atr_window': 14,           # Original: 14
        }
        
        logger.info("Initialized Adjusted Parameters Backtest")
        logger.info(f"Using adjusted parameters: {self.params}")
    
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
    
    def calculate_advanced_indicators(self, df: pd.DataFrame) -> pd.DataFrame:
        """Calculate advanced technical indicators."""
        df = df.copy()
        
        # Moving averages
        df['sma_20'] = df['close'].rolling(self.params['sma_short']).mean()
        df['sma_50'] = df['close'].rolling(self.params['sma_long']).mean()
        
        # Volume indicators
        df['volume_sma'] = df['volume'].rolling(self.params['volume_window']).mean()
        df['volume_multiple'] = df['volume'] / df['volume_sma']
        
        # Momentum indicators
        df['momentum_5d'] = df['close'].pct_change(self.params['momentum_window'])
        df['momentum_10d'] = df['close'].pct_change(10)
        
        # Volatility indicators
        df['atr'] = self._calculate_atr(df, self.params['atr_window'])
        df['volatility'] = df['close'].pct_change().rolling(20).std() * np.sqrt(252)
        
        # Price position indicators
        df['price_vs_sma20'] = (df['close'] - df['sma_20']) / df['sma_20']
        df['price_vs_sma50'] = (df['close'] - df['sma_50']) / df['sma_50']
        
        # Breakout indicators
        df['high_20'] = df['high'].rolling(20).max()
        df['breakout_strength'] = (df['close'] - df['high_20'].shift(1)) / df['high_20'].shift(1)
        
        # Regime indicators
        df['regime_strength'] = np.where(
            (df['sma_20'] > df['sma_50']) & (df['momentum_5d'] > 0), 1.0,
            np.where((df['sma_20'] < df['sma_50']) & (df['momentum_5d'] < 0), 0.0, 0.5)
        )
        
        return df
    
    def _calculate_atr(self, df: pd.DataFrame, window: int) -> pd.Series:
        """Calculate Average True Range."""
        high_low = df['high'] - df['low']
        high_close = np.abs(df['high'] - df['close'].shift())
        low_close = np.abs(df['low'] - df['close'].shift())
        
        true_range = np.maximum(high_low, np.maximum(high_close, low_close))
        atr = true_range.rolling(window).mean()
        return atr
    
    def generate_sophisticated_signals(self, all_data: Dict[str, pd.DataFrame]) -> pd.DataFrame:
        """Generate sophisticated signals using adjusted parameters."""
        logger.info("Generating sophisticated signals with adjusted parameters...")
        
        signals_data = []
        
        for symbol, df in all_data.items():
            try:
                # Calculate advanced indicators
                df_indicators = self.calculate_advanced_indicators(df)
                
                # Generate signals for each day
                for date in df_indicators.index:
                    if pd.isna(df_indicators.loc[date, 'sma_20']) or pd.isna(df_indicators.loc[date, 'sma_50']):
                        continue
                    
                    # Extract indicators for this date
                    current_price = df_indicators.loc[date, 'close']
                    sma_20 = df_indicators.loc[date, 'sma_20']
                    sma_50 = df_indicators.loc[date, 'sma_50']
                    volume_multiple = df_indicators.loc[date, 'volume_multiple']
                    momentum_5d = df_indicators.loc[date, 'momentum_5d']
                    momentum_10d = df_indicators.loc[date, 'momentum_10d']
                    regime_strength = df_indicators.loc[date, 'regime_strength']
                    breakout_strength = df_indicators.loc[date, 'breakout_strength']
                    price_vs_sma20 = df_indicators.loc[date, 'price_vs_sma20']
                    price_vs_sma50 = df_indicators.loc[date, 'price_vs_sma50']
                    volatility = df_indicators.loc[date, 'volatility']
                    
                    # Skip if any critical indicators are NaN
                    if pd.isna(volume_multiple) or pd.isna(momentum_5d) or pd.isna(regime_strength):
                        continue
                    
                    # Calculate composite signal score
                    score = 0.0
                    
                    # Price momentum component (30% weight)
                    if momentum_5d > self.params['momentum_threshold']:
                        score += 0.3
                    elif momentum_5d > 0:
                        score += 0.15
                    
                    # Volume component (25% weight)
                    if volume_multiple > self.params['volume_threshold']:
                        score += 0.25
                    elif volume_multiple > 1.2:
                        score += 0.15
                    
                    # Regime component (20% weight)
                    if regime_strength > self.params['regime_threshold']:
                        score += 0.20
                    elif regime_strength > 0.4:
                        score += 0.10
                    
                    # Breakout component (15% weight)
                    if breakout_strength > self.params['breakout_threshold']:
                        score += 0.15
                    elif breakout_strength > 0.2:
                        score += 0.08
                    
                    # Price position component (10% weight)
                    if price_vs_sma20 > 0.02 and price_vs_sma50 > 0.01:
                        score += 0.10
                    elif price_vs_sma20 > 0:
                        score += 0.05
                    
                    # Volume bonus
                    if volume_multiple > 2.0:
                        score += 0.05
                    
                    # Volatility adjustment (penalty for high volatility)
                    if volatility > 0.4:  # 40% annual volatility
                        score *= 0.9
                    
                    # Only include signals with score > adjusted threshold
                    if score > self.params['breakout_threshold']:
                        signals_data.append({
                            'date': date,
                            'symbol': symbol,
                            'rec_type': 'BUY',
                            'score': score,
                            'passed_gates': True,
                            'breakout_up_score': score,
                            'volume_multiple': volume_multiple,
                            'regime_strength': regime_strength,
                            'momentum_5d': momentum_5d,
                            'momentum_10d': momentum_10d,
                            'breakout_strength': breakout_strength,
                            'price_vs_sma20': price_vs_sma20,
                            'price_vs_sma50': price_vs_sma50,
                            'volatility': volatility,
                            'risk_level': 'MEDIUM' if volatility < 0.3 else 'HIGH',
                            'current_price': current_price
                        })
            
            except Exception as e:
                logger.warning(f"Error processing {symbol}: {e}")
                continue
        
        # Convert to DataFrame
        signals_df = pd.DataFrame(signals_data)
        if not signals_df.empty:
            signals_df['date'] = pd.to_datetime(signals_df['date'])
            signals_df = signals_df.sort_values(['date', 'score'], ascending=[True, False])
        
        logger.info(f"Generated {len(signals_df)} sophisticated signals total")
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
    
    def run_sophisticated_backtest(self, start_date: str = "2023-01-01", 
                                 end_date: str = "2023-12-31") -> dict:
        """Run a sophisticated backtest with adjusted parameters."""
        logger.info(f"Starting sophisticated backtest from {start_date} to {end_date}")
        
        try:
            # Load data with proper date filtering
            all_data = self.load_expanded_universe_data(start_date, end_date)
            if not all_data:
                return {"error": "No data loaded"}
            
            # Generate sophisticated signals
            signals_df = self.generate_sophisticated_signals(all_data)
            if signals_df.empty:
                return {"error": "No signals generated"}
            
            # Create price panel
            price_panel = self.create_price_panel(all_data, signals_df)
            
            # Sophisticated portfolio simulation
            logger.info("Running sophisticated portfolio simulation...")
            
            # Get all trading dates
            all_dates = sorted(signals_df['date'].unique())
            
            portfolio_history = []
            current_positions = {}
            portfolio_value = 100000  # Starting value
            
            for date in all_dates:
                # Get signals for this date
                day_signals = signals_df[signals_df['date'] == date].sort_values('score', ascending=False)
                
                # Take top K signals
                top_signals = day_signals.head(self.params['top_k'])
                
                # Update existing positions
                positions_to_remove = []
                for symbol, position in current_positions.items():
                    if date in price_panel.index and symbol in price_panel.columns:
                        current_price = price_panel.loc[date, symbol]
                        if not pd.isna(current_price):
                            position['current_value'] = position['shares'] * current_price
                            position['unrealized_pnl'] = position['current_value'] - position['cost_basis']
                            position['unrealized_pnl_pct'] = position['unrealized_pnl'] / position['cost_basis']
                            
                            # Sophisticated exit conditions
                            should_exit = False
                            exit_reason = ""
                            
                            # Stop loss
                            if position['unrealized_pnl_pct'] < -self.params['stop_loss']:
                                should_exit = True
                                exit_reason = "stop_loss"
                            
                            # Take profit
                            elif position['unrealized_pnl_pct'] > self.params['take_profit']:
                                should_exit = True
                                exit_reason = "take_profit"
                            
                            # Time-based exit (hold for max 20 days)
                            elif (date - position['entry_date']).days > 20:
                                should_exit = True
                                exit_reason = "time_exit"
                            
                            if should_exit:
                                positions_to_remove.append((symbol, exit_reason))
                    else:
                        positions_to_remove.append((symbol, "missing_data"))
                
                # Remove positions
                for symbol, reason in positions_to_remove:
                    if symbol in current_positions:
                        del current_positions[symbol]
                
                # Add new positions
                for _, signal in top_signals.iterrows():
                    symbol = signal['symbol']
                    
                    if symbol not in current_positions and len(current_positions) < self.params['max_positions']:
                        if date in price_panel.index and symbol in price_panel.columns:
                            current_price = price_panel.loc[date, symbol]
                            if not pd.isna(current_price):
                                # Sophisticated position sizing
                                position_value = portfolio_value * self.params['position_size']
                                shares = int(position_value / current_price)
                                
                                if shares > 0:
                                    current_positions[symbol] = {
                                        'shares': shares,
                                        'entry_price': current_price,
                                        'cost_basis': shares * current_price,
                                        'current_value': shares * current_price,
                                        'unrealized_pnl': 0,
                                        'unrealized_pnl_pct': 0,
                                        'entry_date': date,
                                        'signal_score': signal['score']
                                    }
                
                # Calculate portfolio metrics
                total_value = sum(pos['current_value'] for pos in current_positions.values())
                total_cost = sum(pos['cost_basis'] for pos in current_positions.values())
                unrealized_pnl = total_value - total_cost
                
                # Sophisticated cost calculation
                total_costs = 0
                for symbol, position in current_positions.items():
                    if date in price_panel.index and symbol in price_panel.columns:
                        current_price = price_panel.loc[date, symbol]
                        if not pd.isna(current_price):
                            # Calculate turnover
                            turnover = abs(position['shares'] * current_price - position['cost_basis'])
                            # Apply costs
                            costs = turnover * (self.params['total_cost_bps'] / 10000)
                            total_costs += costs
                
                portfolio_history.append({
                    'date': date,
                    'portfolio_value': total_value,
                    'unrealized_pnl': unrealized_pnl,
                    'total_costs': total_costs,
                    'num_positions': len(current_positions),
                    'positions': list(current_positions.keys()),
                    'avg_signal_score': np.mean([pos['signal_score'] for pos in current_positions.values()]) if current_positions else 0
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
            
            # Calculate additional metrics
            avg_daily_return = portfolio_df['returns'].mean()
            return_std = portfolio_df['returns'].std()
            skewness = portfolio_df['returns'].skew()
            kurtosis = portfolio_df['returns'].kurtosis()
            
            # Save results
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            
            # Save portfolio
            portfolio_file = self.results_dir / f"adjusted_params_portfolio_{timestamp}.csv"
            portfolio_df.to_csv(portfolio_file, index=False)
            
            # Save signals
            signals_file = self.results_dir / f"adjusted_params_signals_{timestamp}.csv"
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
                'num_signals': len(signals_df),
                'avg_daily_return': avg_daily_return,
                'return_std': return_std,
                'skewness': skewness,
                'kurtosis': kurtosis,
                'parameters_used': self.params
            }
            
            # Save metrics
            metrics_file = self.results_dir / f"adjusted_params_metrics_{timestamp}.json"
            import json
            with open(metrics_file, 'w') as f:
                json.dump(metrics, f, indent=2, default=str)
            
            logger.info(f"Sophisticated backtest completed!")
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
            logger.error(f"Sophisticated backtest failed: {e}")
            import traceback
            traceback.print_exc()
            return {"error": str(e)}

def main():
    """Main function to run the adjusted parameters backtest."""
    import argparse
    
    parser = argparse.ArgumentParser(description="Run adjusted parameters expanded universe backtest")
    parser.add_argument("--start-date", default="2023-01-01", help="Start date (YYYY-MM-DD)")
    parser.add_argument("--end-date", default="2023-12-31", help="End date (YYYY-MM-DD)")
    parser.add_argument("--config", default="config/baseline_nifty50.yaml", help="Configuration file")
    
    args = parser.parse_args()
    
    # Run backtest
    backtest = AdjustedParamsBacktest(args.config)
    result = backtest.run_sophisticated_backtest(args.start_date, args.end_date)
    
    if "error" in result:
        print(f"Backtest failed: {result['error']}")
        return 1
    
    # Print results
    print("\n" + "="*80)
    print("ADJUSTED PARAMETERS EXPANDED UNIVERSE BACKTEST RESULTS")
    print("="*80)
    print(f"Period: {args.start_date} to {args.end_date}")
    print(f"Configuration: {args.config}")
    print("\nAdjusted Parameters:")
    print("-" * 40)
    params = result['metrics']['parameters_used']
    print(f"Breakout Threshold: {params['breakout_threshold']}")
    print(f"Volume Threshold: {params['volume_threshold']}")
    print(f"Regime Threshold: {params['regime_threshold']}")
    print(f"Top K: {params['top_k']}")
    print(f"Position Size: {params['position_size']}")
    print(f"Stop Loss: {params['stop_loss']}")
    print(f"Take Profit: {params['take_profit']}")
    print(f"Total Costs: {params['total_cost_bps']} bps")
    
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
    print(f"Avg Daily Return: {metrics['avg_daily_return']:.4f}")
    print(f"Return Std: {metrics['return_std']:.4f}")
    print(f"Skewness: {metrics['skewness']:.2f}")
    print(f"Kurtosis: {metrics['kurtosis']:.2f}")
    
    print(f"\nFiles saved:")
    print(f"  Portfolio: {result['portfolio_file']}")
    print(f"  Signals: {result['signals_file']}")
    print(f"  Metrics: {result['metrics_file']}")
    print("="*80)
    
    return 0

if __name__ == "__main__":
    exit(main())


