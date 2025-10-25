#!/usr/bin/env python3
"""
Proper Expanded Universe Backtest with Original System Parameters
Following the exact same methodology as the original system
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

from core_functionality.unified_screener import UnifiedTechnicalScreener, ScreenerConfig
from core_functionality.simplified_components import RiskManager, CostModel, PortfolioConstructor

# Setup logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class ProperExpandedBacktest:
    """Proper backtest using original system parameters on expanded universe."""
    
    def __init__(self, config_path: str = "config/baseline_nifty50.yaml"):
        """Initialize with original system configuration."""
        self.config = self._load_config(config_path)
        self.results_dir = Path("results")
        self.results_dir.mkdir(parents=True, exist_ok=True)
        
        # Initialize components with original parameters
        self.screener_config = self._create_screener_config()
        self.screener = UnifiedTechnicalScreener(self.screener_config)
        
        # Initialize risk management with original parameters
        self.risk_manager = RiskManager(
            vol_target_annual=self.config.get('vol_target_annual', 0.12),
            drawdown_throttle=self.config.get('drawdown_throttle', 1.8),
            name_cap=self.config.get('risk_limits', {}).get('name_cap', 0.10),
            sector_cap=self.config.get('risk_limits', {}).get('sector_cap', 0.30)
        )
        
        # Initialize cost model with original parameters
        self.cost_model = CostModel(
            base_bps=self.config.get('costs', {}).get('base_bps', 7.5),
            spread_bps=self.config.get('costs', {}).get('spread_bps', 2.5),
            impact_on=self.config.get('costs', {}).get('impact_on', False)
        )
        
        # Initialize portfolio constructor with original parameters
        self.portfolio_constructor = PortfolioConstructor(
            top_k_cap=self.config.get('top_k_cap', 7),
            breadth_floor=self.config.get('breadth_floor', 1),
            rebalance_epsilon_bps=self.config.get('rebalance_epsilon_bps', 40),
            min_hold_days=self.config.get('min_hold_days', 3)
        )
        
        logger.info("Initialized Proper Expanded Backtest with original system parameters")
    
    def _load_config(self, config_path: str) -> dict:
        """Load configuration from YAML file."""
        with open(config_path, 'r') as f:
            return yaml.safe_load(f)
    
    def _create_screener_config(self) -> ScreenerConfig:
        """Create screener configuration with original parameters."""
        return ScreenerConfig(
            # Original signal generation parameters
            enable_advanced_indicators=True,
            enable_pattern_detection=True,
            enable_chart_patterns=True,
            enable_high_priority_patterns=True,
            enable_regime_analysis=True,
            enable_sector_analysis=True,
            
            # Original institutional-grade features
            enable_institutional_features=True,
            enable_trend_filter=True,
            enable_volume_filter=True,
            enable_volatility_filter=True,
            enable_momentum_filter=True,
            
            # Original VCP parameters
            enable_vcp_detection=True,
            vcp_min_contraction=0.3,
            vcp_max_contraction=0.7,
            
            # Original regime parameters
            regime_lookback=50,
            regime_threshold=0.6,
            
            # Original sector parameters
            enable_sector_rotation=True,
            sector_lookback=20,
            
            # Original institutional thresholds
            min_adx_trend=25.0,
            max_adx_ranging=15.0,
            min_volume_breakout=1.5,
            min_bb_width_squeeze=0.1,
            min_mfi_overbought=80.0,
            max_mfi_oversold=20.0
        )
    
    def load_expanded_universe_data(self) -> Dict[str, pd.DataFrame]:
        """Load data for expanded universe (NIFTY 200)."""
        logger.info("Loading expanded universe data...")
        
        data_dir = Path("data/historical")
        all_data = {}
        
        # Load all available historical data
        for file in data_dir.glob("*_historical.parquet"):
            symbol = file.stem.replace("_historical", "")
            try:
                df = pd.read_parquet(file)
                df.index = pd.to_datetime(df.index)
                all_data[symbol] = df
                logger.info(f"Loaded data for {symbol}: {len(df)} rows")
            except Exception as e:
                logger.warning(f"Failed to load {symbol}: {e}")
        
        logger.info(f"Loaded data for {len(all_data)} symbols")
        return all_data
    
    def generate_signals_with_original_params(self, all_data: Dict[str, pd.DataFrame], 
                                           start_date: str, end_date: str) -> Dict[str, List[dict]]:
        """Generate signals using original system parameters."""
        logger.info("Generating signals with original system parameters...")
        
        start_dt = pd.to_datetime(start_date).tz_localize('UTC')
        end_dt = pd.to_datetime(end_date).tz_localize('UTC')
        
        # Get all trading dates
        all_dates = set()
        for symbol, df in all_data.items():
            # Ensure timezone-aware index
            if df.index.tz is None:
                df.index = df.index.tz_localize('UTC')
            all_dates.update(df.index)
        all_dates = sorted([d for d in all_dates if start_dt <= d <= end_dt])
        
        daily_signals = {}
        
        for date in all_dates:
            logger.info(f"Processing signals for {date.strftime('%Y-%m-%d')}")
            day_signals = []
            
            for symbol in all_data.keys():
                if symbol not in all_data or date not in all_data[symbol].index:
                    continue
                
                try:
                    # Get symbol data up to current date
                    symbol_data = all_data[symbol].loc[:date].copy()
                    
                    if len(symbol_data) < 200:  # Need enough data for indicators
                        continue
                    
                    # Generate signal using original screener
                    signal_result = self.screener.analyze_stock(symbol, symbol_data)
                    
                    if signal_result and signal_result.get('recommendation') == 'BUY':
                        # Apply original thresholds
                        breakout_score = signal_result.get('breakout_up_score', 0)
                        volume_multiple = signal_result.get('volume_multiple', 0)
                        regime_strength = signal_result.get('regime_strength', 0)
                        
                        # Original system thresholds
                        if (breakout_score >= 0.40 and  # Original up_thr
                            volume_multiple >= 1.80 and  # Original vol_thr
                            regime_strength >= 0.60):    # Original regime_threshold
                            
                            day_signals.append({
                                'symbol': symbol,
                                'date': date,
                                'breakout_up_score': breakout_score,
                                'volume_multiple': volume_multiple,
                                'regime_strength': regime_strength,
                                'score': signal_result.get('score', 0),
                                'recommendation': signal_result.get('recommendation', 'HOLD'),
                                'risk_level': signal_result.get('risk_level', 'MEDIUM'),
                                'current_price': signal_result.get('current_price', 0)
                            })
                
                except Exception as e:
                    logger.warning(f"Error processing {symbol} on {date}: {e}")
                    continue
            
            if day_signals:
                # Sort by score and apply original top_k_cap
                day_signals.sort(key=lambda x: x['score'], reverse=True)
                daily_signals[date] = day_signals[:self.config.get('top_k_cap', 7)]
                
                logger.info(f"Generated {len(daily_signals[date])} signals for {date.strftime('%Y-%m-%d')}")
        
        return daily_signals
    
    def run_portfolio_simulation(self, daily_signals: Dict[str, List[dict]], 
                               all_data: Dict[str, pd.DataFrame]) -> pd.DataFrame:
        """Run portfolio simulation with original parameters."""
        logger.info("Running portfolio simulation with original parameters...")
        
        portfolio_history = []
        current_positions = {}
        position_entry_dates = {}
        
        # Get all trading dates
        all_dates = sorted(daily_signals.keys())
        
        for date in all_dates:
            logger.info(f"Processing portfolio for {date.strftime('%Y-%m-%d')}")
            
            # Get current portfolio value
            portfolio_value = 100000  # Starting value
            if portfolio_history:
                portfolio_value = portfolio_history[-1]['portfolio_value']
            
            # Update existing positions
            positions_to_remove = []
            for symbol, position in current_positions.items():
                if date in all_data[symbol].index:
                    current_price = all_data[symbol].loc[date, 'close']
                    position['current_value'] = position['shares'] * current_price
                    position['unrealized_pnl'] = position['current_value'] - position['cost_basis']
                    
                    # Check min_hold_days constraint
                    days_held = (date - position_entry_dates[symbol]).days
                    if days_held >= self.config.get('min_hold_days', 3):
                        # Check exit conditions (simplified)
                        if position['unrealized_pnl'] < -0.05 * position['cost_basis']:  # 5% stop loss
                            positions_to_remove.append(symbol)
                else:
                    positions_to_remove.append(symbol)
            
            # Remove positions
            for symbol in positions_to_remove:
                if symbol in current_positions:
                    del current_positions[symbol]
                    del position_entry_dates[symbol]
            
            # Add new positions from signals
            if date in daily_signals:
                signals = daily_signals[date]
                
                # Apply original portfolio construction
                for signal in signals:
                    symbol = signal['symbol']
                    
                    if symbol not in current_positions and len(current_positions) < self.config.get('top_k_cap', 7):
                        if date in all_data[symbol].index:
                            current_price = all_data[symbol].loc[date, 'close']
                            
                            # Calculate position size with original risk management
                            position_size = self.risk_manager.calculate_position_size(
                                symbol=symbol,
                                price=current_price,
                                portfolio_value=portfolio_value,
                                volatility=all_data[symbol].loc[:date, 'close'].pct_change().std() * np.sqrt(252)
                            )
                            
                            if position_size > 0:
                                shares = int(position_size / current_price)
                                if shares > 0:
                                    current_positions[symbol] = {
                                        'shares': shares,
                                        'entry_price': current_price,
                                        'cost_basis': shares * current_price,
                                        'current_value': shares * current_price,
                                        'unrealized_pnl': 0
                                    }
                                    position_entry_dates[symbol] = date
            
            # Calculate portfolio metrics
            total_value = sum(pos['current_value'] for pos in current_positions.values())
            total_cost = sum(pos['cost_basis'] for pos in current_positions.values())
            unrealized_pnl = total_value - total_cost
            
            # Calculate costs
            total_costs = 0
            for symbol, position in current_positions.items():
                if symbol in all_data and date in all_data[symbol].index:
                    current_price = all_data[symbol].loc[date, 'close']
                    turnover = abs(position['shares'] * current_price - position['cost_basis'])
                    costs = self.cost_model.calculate_costs(turnover, current_price)
                    total_costs += costs
            
            portfolio_history.append({
                'date': date,
                'portfolio_value': total_value,
                'unrealized_pnl': unrealized_pnl,
                'total_costs': total_costs,
                'num_positions': len(current_positions),
                'positions': list(current_positions.keys())
            })
        
        return pd.DataFrame(portfolio_history)
    
    def calculate_performance_metrics(self, portfolio_df: pd.DataFrame) -> dict:
        """Calculate performance metrics using original methodology."""
        logger.info("Calculating performance metrics...")
        
        if len(portfolio_df) < 2:
            return {"error": "Insufficient data for performance calculation"}
        
        # Calculate returns
        portfolio_df['returns'] = portfolio_df['portfolio_value'].pct_change()
        portfolio_df['cumulative_returns'] = (1 + portfolio_df['returns']).cumprod() - 1
        
        # Calculate metrics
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
        
        # Calculate costs
        total_costs = portfolio_df['total_costs'].sum()
        avg_daily_costs = portfolio_df['total_costs'].mean()
        
        return {
            'total_return': total_return,
            'annualized_return': annualized_return,
            'volatility': volatility,
            'sharpe_ratio': sharpe_ratio,
            'max_drawdown': max_drawdown,
            'win_rate': win_rate,
            'total_costs': total_costs,
            'avg_daily_costs': avg_daily_costs,
            'total_days': total_days,
            'positive_days': positive_days
        }
    
    def run_backtest(self, start_date: str = "2024-04-01", end_date: str = "2025-04-01") -> dict:
        """Run the complete backtest with original parameters."""
        logger.info(f"Starting proper expanded backtest from {start_date} to {end_date}")
        
        try:
            # Load data
            all_data = self.load_expanded_universe_data()
            if not all_data:
                return {"error": "No data loaded"}
            
            # Generate signals with original parameters
            daily_signals = self.generate_signals_with_original_params(all_data, start_date, end_date)
            if not daily_signals:
                return {"error": "No signals generated"}
            
            # Run portfolio simulation
            portfolio_df = self.run_portfolio_simulation(daily_signals, all_data)
            if portfolio_df.empty:
                return {"error": "Portfolio simulation failed"}
            
            # Calculate performance metrics
            metrics = self.calculate_performance_metrics(portfolio_df)
            
            # Save results
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            results_file = self.results_dir / f"proper_backtest_nifty_200_{timestamp}.csv"
            portfolio_df.to_csv(results_file, index=False)
            
            # Save metrics
            metrics_file = self.results_dir / f"proper_backtest_metrics_{timestamp}.json"
            import json
            with open(metrics_file, 'w') as f:
                json.dump(metrics, f, indent=2, default=str)
            
            logger.info(f"Backtest completed. Results saved to {results_file}")
            logger.info(f"Metrics saved to {metrics_file}")
            
            return {
                "status": "success",
                "metrics": metrics,
                "results_file": str(results_file),
                "metrics_file": str(metrics_file)
            }
            
        except Exception as e:
            logger.error(f"Backtest failed: {e}")
            return {"error": str(e)}

def main():
    """Main function to run the proper expanded backtest."""
    import argparse
    
    parser = argparse.ArgumentParser(description="Run proper expanded universe backtest with original parameters")
    parser.add_argument("--start-date", default="2024-04-01", help="Start date (YYYY-MM-DD)")
    parser.add_argument("--end-date", default="2025-04-01", help="End date (YYYY-MM-DD)")
    parser.add_argument("--config", default="config/baseline_nifty50.yaml", help="Configuration file")
    
    args = parser.parse_args()
    
    # Run backtest
    backtest = ProperExpandedBacktest(args.config)
    result = backtest.run_backtest(args.start_date, args.end_date)
    
    if "error" in result:
        print(f"Backtest failed: {result['error']}")
        return 1
    
    # Print results
    print("\n" + "="*80)
    print("PROPER EXPANDED UNIVERSE BACKTEST RESULTS")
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
    
    print(f"\nResults saved to: {result['results_file']}")
    print(f"Metrics saved to: {result['metrics_file']}")
    print("="*80)
    
    return 0

if __name__ == "__main__":
    exit(main())
