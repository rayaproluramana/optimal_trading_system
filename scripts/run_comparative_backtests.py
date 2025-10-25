#!/usr/bin/env python3
"""
Comprehensive Backtest Runner for NIFTY 50 vs NIFTY 200
Runs comparative backtests across multiple time periods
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

from core_functionality.unified_screener import UnifiedScreener
from core_functionality.evaluation.metrics import PerformanceMetrics
from core_functionality.evaluation.regimes import RegimeDetector

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class ComparativeBacktestRunner:
    def __init__(self, config_path: str):
        self.config_path = Path(config_path)
        self.cfg = yaml.safe_load(open(self.config_path, 'r'))
        self.results_dir = Path("results/comparative_backtests")
        self.results_dir.mkdir(parents=True, exist_ok=True)
        
        # Initialize components
        self.screener = UnifiedScreener(config_path=str(self.config_path))
        self.metrics = PerformanceMetrics()
        self.regime_detector = RegimeDetector()
        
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
            ohlcv_file = data_dir / f"{symbol}_ohlcv.parquet"
            if ohlcv_file.exists():
                df = pd.read_parquet(ohlcv_file)
                df['symbol'] = symbol
                all_data.append(df)
            else:
                logger.warning(f"No OHLCV data found for {symbol}")
        
        if not all_data:
            raise ValueError(f"No data found for universe {universe}")
        
        combined_df = pd.concat(all_data, ignore_index=True)
        combined_df['date'] = pd.to_datetime(combined_df['date'])
        combined_df = combined_df.sort_values(['symbol', 'date'])
        
        logger.info(f"Loaded {len(combined_df)} records for {combined_df['symbol'].nunique()} symbols")
        return combined_df
    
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
        signals_df = self.screener.generate_signals(period_data)
        
        if signals_df.empty:
            logger.warning(f"No signals generated for period {period_name}")
            return None
        
        # Calculate performance metrics
        returns_df = self.screener.calculate_returns(signals_df)
        
        # Calculate regime metrics
        regime_metrics = self.regime_detector.analyze_period(period_data)
        
        # Calculate performance metrics
        perf_metrics = self.metrics.calculate_all_metrics(returns_df)
        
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
            'regime_metrics': regime_metrics,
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
                'Total_Return': perf.get('total_return', 0),
                'Annualized_Return': perf.get('annualized_return', 0),
                'Volatility': perf.get('volatility', 0),
                'Sharpe_Ratio': perf.get('sharpe_ratio', 0),
                'Max_Drawdown': perf.get('max_drawdown', 0),
                'Hit_Rate': perf.get('hit_rate', 0),
                'Win_Loss_Ratio': perf.get('win_loss_ratio', 0),
                'Calmar_Ratio': perf.get('calmar_ratio', 0)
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
                'NIFTY50_Return': nifty50_perf.get('total_return', 0),
                'NIFTY200_Return': nifty200_perf.get('total_return', 0),
                'Return_Diff': nifty200_perf.get('total_return', 0) - nifty50_perf.get('total_return', 0),
                'NIFTY50_Sharpe': nifty50_perf.get('sharpe_ratio', 0),
                'NIFTY200_Sharpe': nifty200_perf.get('sharpe_ratio', 0),
                'Sharpe_Diff': nifty200_perf.get('sharpe_ratio', 0) - nifty50_perf.get('sharpe_ratio', 0),
                'NIFTY50_MaxDD': nifty50_perf.get('max_drawdown', 0),
                'NIFTY200_MaxDD': nifty200_perf.get('max_drawdown', 0),
                'MaxDD_Diff': nifty200_perf.get('max_drawdown', 0) - nifty50_perf.get('max_drawdown', 0),
                'NIFTY50_HitRate': nifty50_perf.get('hit_rate', 0),
                'NIFTY200_HitRate': nifty200_perf.get('hit_rate', 0),
                'HitRate_Diff': nifty200_perf.get('hit_rate', 0) - nifty50_perf.get('hit_rate', 0)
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
            'avg_maxdd_diff': comparison_df['MaxDD_Diff'].mean(),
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
    parser.add_argument("--period", help="Specific period to test (optional)")
    
    args = parser.parse_args()
    
    try:
        if args.universe in ["nifty50", "both"]:
            logger.info("="*60)
            logger.info("RUNNING NIFTY 50 BACKTESTS")
            logger.info("="*60)
            
            nifty50_runner = ComparativeBacktestRunner(args.nifty50_config)
            nifty50_results = nifty50_runner.run_all_periods("nifty_50")
            nifty50_summary = nifty50_runner.save_results(nifty50_results, "nifty50")
            
            logger.info("NIFTY 50 Backtest Summary:")
            print(nifty50_summary.to_string(index=False))
        
        if args.universe in ["nifty200", "both"]:
            logger.info("="*60)
            logger.info("RUNNING NIFTY 200 BACKTESTS")
            logger.info("="*60)
            
            nifty200_runner = ComparativeBacktestRunner(args.nifty200_config)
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
        sys.exit(1)

if __name__ == "__main__":
    main()
