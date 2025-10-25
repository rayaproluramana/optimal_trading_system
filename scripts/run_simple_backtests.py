#!/usr/bin/env python3
"""
Simplified Backtest Runner for NIFTY 50 vs NIFTY 200
Uses existing components to run comparative backtests
"""

import argparse
import logging
import pandas as pd
import numpy as np
from pathlib import Path
import yaml
import sys
from datetime import datetime
import json
import warnings
warnings.filterwarnings('ignore')

# Add project root to path
sys.path.append(str(Path(__file__).parent.parent))

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class SimpleBacktestRunner:
    def __init__(self, config_path: str):
        self.config_path = Path(config_path)
        self.cfg = yaml.safe_load(open(self.config_path, 'r'))
        self.results_dir = Path("results/comparative_backtests")
        self.results_dir.mkdir(parents=True, exist_ok=True)
        
    def load_universe_data(self, universe: str) -> pd.DataFrame:
        """Load historical data for the specified universe."""
        universe_file = f"data/universes/{universe}.latest.csv"
        symbols_df = pd.read_csv(universe_file)
        symbols = symbols_df['symbol'].tolist()
        
        logger.info(f"Loading data for {len(symbols)} symbols in {universe}")
        
        # Load historical data for all symbols
        all_data = []
        data_dir = Path("data/historical")
        
        for symbol in symbols:
            historical_file = data_dir / f"{symbol}_historical.parquet"
            if historical_file.exists():
                df = pd.read_parquet(historical_file)
                # Reset index to make date a column
                df = df.reset_index()
                # Rename Date column to date if it exists
                if 'Date' in df.columns:
                    df = df.rename(columns={'Date': 'date'})
                df['symbol'] = symbol
                all_data.append(df)
            else:
                logger.warning(f"No historical data found for {symbol}")
        
        if not all_data:
            raise ValueError(f"No data found for universe {universe}")
        
        combined_df = pd.concat(all_data, ignore_index=True)
        # Handle timezone-aware dates
        if combined_df['date'].dt.tz is not None:
            combined_df['date'] = combined_df['date'].dt.tz_localize(None)
        else:
            combined_df['date'] = pd.to_datetime(combined_df['date'])
        combined_df = combined_df.sort_values(['symbol', 'date'])
        
        logger.info(f"Loaded {len(combined_df)} records for {combined_df['symbol'].nunique()} symbols")
        return combined_df
    
    def calculate_simple_signals(self, data: pd.DataFrame) -> pd.DataFrame:
        """Calculate simple breakout signals."""
        signals = []
        
        for symbol in data['symbol'].unique():
            symbol_data = data[data['symbol'] == symbol].copy()
            symbol_data = symbol_data.sort_values('date')
            
            # Simple breakout signal
            symbol_data['sma_20'] = symbol_data['close'].rolling(20).mean()
            symbol_data['volume_sma'] = symbol_data['volume'].rolling(20).mean()
            symbol_data['volume_ratio'] = symbol_data['volume'] / symbol_data['volume_sma']
            
            # Breakout condition
            symbol_data['breakout'] = (
                (symbol_data['close'] > symbol_data['sma_20']) &
                (symbol_data['volume_ratio'] > 1.5) &
                (symbol_data['close'] > symbol_data['close'].shift(1) * 1.02)
            )
            
            # Add signals
            breakout_dates = symbol_data[symbol_data['breakout']]['date'].tolist()
            for date in breakout_dates:
                signals.append({
                    'symbol': symbol,
                    'date': date,
                    'signal_type': 'breakout',
                    'price': symbol_data[symbol_data['date'] == date]['close'].iloc[0],
                    'volume_ratio': symbol_data[symbol_data['date'] == date]['volume_ratio'].iloc[0]
                })
        
        return pd.DataFrame(signals)
    
    def calculate_returns(self, signals_df: pd.DataFrame, data: pd.DataFrame) -> pd.DataFrame:
        """Calculate forward returns for signals."""
        returns_data = []
        
        for _, signal in signals_df.iterrows():
            symbol = signal['symbol']
            signal_date = signal['date']
            
            # Get future prices
            symbol_data = data[data['symbol'] == symbol].copy()
            symbol_data = symbol_data.sort_values('date')
            
            signal_idx = symbol_data[symbol_data['date'] == signal_date].index
            if len(signal_idx) == 0:
                continue
            
            signal_idx = signal_idx[0]
            
            # Calculate forward returns
            for days in [1, 3, 5, 10, 20]:
                future_idx = signal_idx + days
                if future_idx < len(symbol_data):
                    future_price = symbol_data.iloc[future_idx]['close']
                    signal_price = signal['price']
                    forward_return = (future_price - signal_price) / signal_price
                    
                    returns_data.append({
                        'symbol': symbol,
                        'signal_date': signal_date,
                        'signal_price': signal_price,
                        'forward_days': days,
                        'forward_return': forward_return,
                        'volume_ratio': signal['volume_ratio']
                    })
        
        return pd.DataFrame(returns_data)
    
    def calculate_performance_metrics(self, returns_df: pd.DataFrame) -> dict:
        """Calculate performance metrics."""
        if returns_df.empty:
            return {}
        
        # Focus on 5-day returns for main metrics
        returns_5d = returns_df[returns_df['forward_days'] == 5]['forward_return']
        
        if len(returns_5d) == 0:
            return {}
        
        metrics = {
            'total_signals': len(returns_df),
            'signals_5d': len(returns_5d),
            'mean_return_5d': returns_5d.mean(),
            'median_return_5d': returns_5d.median(),
            'std_return_5d': returns_5d.std(),
            'hit_rate_5d': (returns_5d > 0).mean(),
            'win_loss_ratio_5d': returns_5d[returns_5d > 0].mean() / abs(returns_5d[returns_5d < 0].mean()) if (returns_5d < 0).any() else float('inf'),
            'sharpe_ratio_5d': returns_5d.mean() / returns_5d.std() if returns_5d.std() > 0 else 0,
            'max_return_5d': returns_5d.max(),
            'min_return_5d': returns_5d.min()
        }
        
        return metrics
    
    def run_backtest_period(self, data: pd.DataFrame, period: dict, universe: str) -> dict:
        """Run backtest for a specific time period."""
        start_date = pd.to_datetime(period['start_date'])
        end_date = pd.to_datetime(period['end_date'])
        period_name = period['name']
        
        logger.info(f"Running backtest for {universe} - {period_name} ({start_date.date()} to {end_date.date()})")
        
        # Filter data for the period
        period_data = data[(data['date'] >= start_date) & (data['date'] <= end_date)].copy()
        
        if period_data.empty:
            logger.warning(f"No data found for period {period_name}")
            return None
        
        # Generate signals
        signals_df = self.calculate_simple_signals(period_data)
        
        if signals_df.empty:
            logger.warning(f"No signals generated for period {period_name}")
            return None
        
        # Calculate returns
        returns_df = self.calculate_returns(signals_df, period_data)
        
        # Calculate performance metrics
        perf_metrics = self.calculate_performance_metrics(returns_df)
        
        # Combine results
        results = {
            'universe': universe,
            'period': period_name,
            'start_date': start_date.isoformat(),
            'end_date': end_date.isoformat(),
            'trading_days': len(period_data['date'].unique()),
            'symbols_traded': signals_df['symbol'].nunique(),
            'total_signals': len(signals_df),
            'performance': perf_metrics,
            'data_quality': {
                'missing_data_pct': period_data.isnull().sum().sum() / (len(period_data) * len(period_data.columns)),
                'avg_volume': period_data['volume'].mean(),
                'price_range': {
                    'min': period_data['close'].min(),
                    'max': period_data['close'].max(),
                    'median': period_data['close'].median()
                }
            }
        }
        
        return results
    
    def run_all_periods(self, universe: str) -> list:
        """Run backtests for all configured periods."""
        logger.info(f"Starting comprehensive backtest for {universe}")
        
        # Load universe data
        data = self.load_universe_data(universe)
        
        # Run each period
        all_results = []
        for period in self.cfg['backtest_periods']:
            try:
                result = self.run_backtest_period(data, period, universe)
                if result:
                    all_results.append(result)
                    logger.info(f"Completed {universe} - {period['name']}")
                else:
                    logger.warning(f"Skipped {universe} - {period['name']} (no data/signals)")
            except Exception as e:
                logger.error(f"Error in {universe} - {period['name']}: {e}")
                continue
        
        return all_results
    
    def save_results(self, results: list, universe: str):
        """Save backtest results to files."""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        
        # Save detailed results
        results_file = self.results_dir / f"{universe}_backtest_results_{timestamp}.json"
        with open(results_file, 'w', encoding='utf-8') as f:
            json.dump(results, f, indent=2, ensure_ascii=True, default=str)
        
        # Create summary DataFrame
        summary_data = []
        for result in results:
            perf = result['performance']
            summary_data.append({
                'Universe': result['universe'],
                'Period': result['period'],
                'Start_Date': result['start_date'][:10],
                'End_Date': result['end_date'][:10],
                'Trading_Days': result['trading_days'],
                'Symbols_Traded': result['symbols_traded'],
                'Total_Signals': result['total_signals'],
                'Mean_Return_5D': perf.get('mean_return_5d', 0),
                'Hit_Rate_5D': perf.get('hit_rate_5d', 0),
                'Sharpe_Ratio_5D': perf.get('sharpe_ratio_5d', 0),
                'Win_Loss_Ratio_5D': perf.get('win_loss_ratio_5d', 0),
                'Max_Return_5D': perf.get('max_return_5d', 0),
                'Min_Return_5D': perf.get('min_return_5d', 0)
            })
        
        summary_df = pd.DataFrame(summary_data)
        summary_file = self.results_dir / f"{universe}_backtest_summary_{timestamp}.csv"
        summary_df.to_csv(summary_file, index=False, encoding='utf-8')
        
        logger.info(f"Results saved: {results_file}")
        logger.info(f"Summary saved: {summary_file}")
        
        return summary_df
    
    def run_comparative_analysis(self, nifty50_results: list, nifty200_results: list):
        """Generate comparative analysis between universes."""
        logger.info("Generating comparative analysis...")
        
        # Create comparison DataFrame
        comparison_data = []
        
        # Get common periods
        nifty50_periods = {r['period'] for r in nifty50_results}
        nifty200_periods = {r['period'] for r in nifty200_results}
        common_periods = nifty50_periods.intersection(nifty200_periods)
        
        for period in common_periods:
            nifty50_result = next(r for r in nifty50_results if r['period'] == period)
            nifty200_result = next(r for r in nifty200_results if r['period'] == period)
            
            nifty50_perf = nifty50_result['performance']
            nifty200_perf = nifty200_result['performance']
            
            comparison_data.append({
                'Period': period,
                'NIFTY50_Return': nifty50_perf.get('mean_return_5d', 0),
                'NIFTY200_Return': nifty200_perf.get('mean_return_5d', 0),
                'Return_Diff': nifty200_perf.get('mean_return_5d', 0) - nifty50_perf.get('mean_return_5d', 0),
                'NIFTY50_Sharpe': nifty50_perf.get('sharpe_ratio_5d', 0),
                'NIFTY200_Sharpe': nifty200_perf.get('sharpe_ratio_5d', 0),
                'Sharpe_Diff': nifty200_perf.get('sharpe_ratio_5d', 0) - nifty50_perf.get('sharpe_ratio_5d', 0),
                'NIFTY50_HitRate': nifty50_perf.get('hit_rate_5d', 0),
                'NIFTY200_HitRate': nifty200_perf.get('hit_rate_5d', 0),
                'HitRate_Diff': nifty200_perf.get('hit_rate_5d', 0) - nifty50_perf.get('hit_rate_5d', 0),
                'NIFTY50_Signals': nifty50_result['total_signals'],
                'NIFTY200_Signals': nifty200_result['total_signals']
            })
        
        comparison_df = pd.DataFrame(comparison_data)
        
        # Save comparison
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        comparison_file = self.results_dir / f"nifty50_vs_nifty200_comparison_{timestamp}.csv"
        comparison_df.to_csv(comparison_file, index=False, encoding='utf-8')
        
        # Generate summary statistics
        summary_stats = {
            'avg_return_diff': comparison_df['Return_Diff'].mean(),
            'avg_sharpe_diff': comparison_df['Sharpe_Diff'].mean(),
            'avg_hitrate_diff': comparison_df['HitRate_Diff'].mean(),
            'nifty50_wins': (comparison_df['Sharpe_Diff'] < 0).sum(),
            'nifty200_wins': (comparison_df['Sharpe_Diff'] > 0).sum(),
            'total_periods': len(comparison_df)
        }
        
        summary_file = self.results_dir / f"comparative_summary_{timestamp}.json"
        with open(summary_file, 'w', encoding='utf-8') as f:
            json.dump(summary_stats, f, indent=2, ensure_ascii=True)
        
        logger.info(f"Comparative analysis saved: {comparison_file}")
        logger.info(f"Summary statistics saved: {summary_file}")
        
        return comparison_df, summary_stats

def main():
    parser = argparse.ArgumentParser(description="Run comparative backtests for NIFTY 50 vs NIFTY 200")
    parser.add_argument("--universe", choices=["nifty50", "nifty200", "both"], default="both",
                        help="Which universe(s) to backtest")
    parser.add_argument("--nifty50-config", default="config/nifty50_backtest.yaml",
                        help="NIFTY 50 configuration file")
    parser.add_argument("--nifty200-config", default="config/nifty200_backtest.yaml",
                        help="NIFTY 200 configuration file")
    
    args = parser.parse_args()
    
    try:
        if args.universe in ["nifty50", "both"]:
            logger.info("="*60)
            logger.info("RUNNING NIFTY 50 BACKTESTS")
            logger.info("="*60)
            
            nifty50_runner = SimpleBacktestRunner(args.nifty50_config)
            nifty50_results = nifty50_runner.run_all_periods("nifty_50")
            nifty50_summary = nifty50_runner.save_results(nifty50_results, "nifty50")
            
            logger.info("NIFTY 50 Backtest Summary:")
            print(nifty50_summary.to_string(index=False))
        
        if args.universe in ["nifty200", "both"]:
            logger.info("="*60)
            logger.info("RUNNING NIFTY 200 BACKTESTS")
            logger.info("="*60)
            
            nifty200_runner = SimpleBacktestRunner(args.nifty200_config)
            nifty200_results = nifty200_runner.run_all_periods("nifty_200")
            nifty200_summary = nifty200_runner.save_results(nifty200_results, "nifty200")
            
            logger.info("NIFTY 200 Backtest Summary:")
            print(nifty200_summary.to_string(index=False))
        
        if args.universe == "both":
            logger.info("="*60)
            logger.info("GENERATING COMPARATIVE ANALYSIS")
            logger.info("="*60)
            
            comparison_df, summary_stats = nifty50_runner.run_comparative_analysis(
                nifty50_results, nifty200_results
            )
            
            logger.info("Comparative Analysis:")
            print(comparison_df.to_string(index=False))
            
            logger.info("\nSummary Statistics:")
            for key, value in summary_stats.items():
                logger.info(f"{key}: {value}")
        
        logger.info("="*60)
        logger.info("BACKTEST COMPLETED SUCCESSFULLY")
        logger.info("="*60)
        
    except Exception as e:
        logger.error(f"Backtest failed: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)

if __name__ == "__main__":
    main()
