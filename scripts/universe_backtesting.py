#!/usr/bin/env python3
"""
Universe Backtesting System
===========================

Comprehensive backtesting system for both NIFTY 50 (stable) and NIFTY 200 (experimental) universes
using full historical data from 2019 onwards.
"""

import pandas as pd
import numpy as np
from pathlib import Path
import sys
from datetime import datetime, timedelta
import logging
import argparse
from typing import Dict, List, Optional

# Add project root to path
sys.path.append(str(Path(__file__).parent.parent))

from core_functionality.unified_screener import UnifiedTechnicalScreener
from core_functionality.universe_registry import load_universe

# Setup logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class UniverseBacktester:
    """Comprehensive backtesting system for different universes."""
    
    def __init__(self, universe: str = "nifty_50", start_date: str = "2019-01-01", end_date: str = None):
        self.universe = universe
        self.start_date = start_date
        self.end_date = end_date or datetime.now().strftime('%Y-%m-%d')
        self.data_dir = Path("data/historical")
        self.results_dir = Path("results")
        self.results_dir.mkdir(exist_ok=True)
        
        # Load universe symbols
        self.symbols = load_universe(universe)
        logger.info(f"Loaded {len(self.symbols)} symbols from {universe} universe")
        
        # Initialize screener
        self.screener = UnifiedTechnicalScreener()
        
        # Results storage
        self.signals_history = []
        self.performance_metrics = {}
        
    def load_historical_data(self, min_records: int = 50) -> Dict[str, pd.DataFrame]:
        """Load historical data for all symbols with minimum record requirement."""
        logger.info(f"Loading historical data from {self.start_date} to {self.end_date}")
        
        market_data = {}
        loaded_count = 0
        
        for symbol in self.symbols:
            file_path = self.data_dir / f"{symbol}_historical.parquet"
            if file_path.exists():
                try:
                    df = pd.read_parquet(file_path)
                    
                    # Handle different index formats and ensure 'date' column exists
                    if hasattr(df.index, 'strftime'):
                        df.index = pd.to_datetime(df.index)
                        df['date'] = df.index
                    elif 'date' in df.columns:
                        df = df.set_index('date')
                        df.index = pd.to_datetime(df.index)
                        df['date'] = df.index
                    else:
                        df['date'] = df.index
                    
                    # Filter by date range
                    df = df[(df.index >= self.start_date) & (df.index <= self.end_date)]
                    
                    # Only include symbols with sufficient data
                    if len(df) >= min_records:
                        market_data[symbol] = df
                        loaded_count += 1
                        logger.debug(f"Loaded {symbol}: {len(df)} records")
                    else:
                        logger.warning(f"Insufficient data for {symbol}: {len(df)} records (min: {min_records})")
                        
                except Exception as e:
                    logger.error(f"Failed to load {symbol}: {e}")
            else:
                logger.warning(f"No data file found for {symbol}")
        
        logger.info(f"Successfully loaded {loaded_count}/{len(self.symbols)} symbols with sufficient data")
        return market_data
    
    def generate_signals_for_period(self, market_data: Dict[str, pd.DataFrame], 
                                   start_date: str, end_date: str) -> List[Dict]:
        """Generate signals for a specific period."""
        logger.info(f"Generating signals for period {start_date} to {end_date}")
        
        signals = []
        
        for symbol, data in market_data.items():
            try:
                # Filter data for the specific period
                period_data = data[(data.index >= start_date) & (data.index <= end_date)]
                
                if len(period_data) < 20:  # Need minimum data for technical analysis
                    continue
                
                # Generate signals using the screener
                result = self.screener.analyze_stock(symbol, period_data)
                
                if result:
                    # Extract signal information from the result
                    signal_info = {
                        'symbol': symbol,
                        'date': end_date,
                        'period_start': start_date,
                        'period_end': end_date,
                        'data_points': len(period_data),
                        'universe': self.universe
                    }
                    
                    # Extract key metrics from the result
                    if 'patterns' in result:
                        patterns = result['patterns']
                        signal_info['breakout_up_score'] = patterns.get('breakout_up_score', 0)
                        signal_info['breakout_dn_score'] = patterns.get('breakout_dn_score', 0)
                    
                    if 'score' in result:
                        signal_info['score'] = result['score']
                    if 'recommendation' in result:
                        signal_info['recommendation'] = result['recommendation']
                    if 'risk_level' in result:
                        signal_info['risk_level'] = result['risk_level']
                    if 'price' in result:
                        signal_info['current_price'] = result['price']
                    if 'market_regime' in result:
                        signal_info['market_regime'] = result['market_regime']
                    # Extract volume_multiple and regime_strength from the main result
                    if 'volume_multiple' in result:
                        signal_info['volume_multiple'] = result['volume_multiple']
                    if 'regime_strength' in result:
                        signal_info['regime_strength'] = result['regime_strength']
                    
                    if 'indicators' in result:
                        # Add key technical indicators
                        indicators = result['indicators']
                        signal_info['rsi'] = indicators.get('rsi_14', 0)
                        signal_info['macd'] = indicators.get('macd', 0)
                        signal_info['bb_position'] = indicators.get('bb_position', 0)
                    
                    # Only add signals with meaningful breakout scores
                    if signal_info.get('breakout_up_score', 0) > 0 or signal_info.get('breakout_dn_score', 0) > 0:
                        signals.append(signal_info)
                        
            except Exception as e:
                logger.error(f"Error generating signals for {symbol}: {e}")
                continue
        
        logger.info(f"Generated {len(signals)} signals for period {start_date} to {end_date}")
        return signals
    
    def run_rolling_backtest(self, window_days: int = 252, step_days: int = 21) -> pd.DataFrame:
        """Run rolling window backtest."""
        logger.info(f"Starting rolling backtest: window={window_days} days, step={step_days} days")
        
        # Load all historical data
        market_data = self.load_historical_data(min_records=window_days + 50)
        
        if not market_data:
            logger.error("No market data available for backtesting")
            return pd.DataFrame()
        
        # Generate date range for rolling windows
        start_date = pd.to_datetime(self.start_date)
        end_date = pd.to_datetime(self.end_date)
        
        all_signals = []
        
        current_date = start_date + timedelta(days=window_days)
        
        while current_date <= end_date:
            window_start = current_date - timedelta(days=window_days)
            window_end = current_date
            
            logger.info(f"Processing window: {window_start.strftime('%Y-%m-%d')} to {window_end.strftime('%Y-%m-%d')}")
            
            # Generate signals for this window
            window_signals = self.generate_signals_for_period(
                market_data, 
                window_start.strftime('%Y-%m-%d'), 
                window_end.strftime('%Y-%m-%d')
            )
            
            all_signals.extend(window_signals)
            
            # Move to next window
            current_date += timedelta(days=step_days)
        
        # Convert to DataFrame
        if all_signals:
            signals_df = pd.DataFrame(all_signals)
            logger.info(f"Backtest completed: {len(signals_df)} total signals generated")
            return signals_df
        else:
            logger.warning("No signals generated during backtest")
            return pd.DataFrame()
    
    def run_single_period_backtest(self, target_date: str = None, lookback_days: int = 100) -> pd.DataFrame:
        """Run backtest for a single period (e.g., latest available data)."""
        if target_date is None:
            target_date = self.end_date
        
        logger.info(f"Running single period backtest for {target_date}")
        
        # Load historical data
        market_data = self.load_historical_data(min_records=lookback_days)
        
        if not market_data:
            logger.error("No market data available for backtesting")
            return pd.DataFrame()
        
        # Calculate lookback period for better signal generation
        target_dt = pd.to_datetime(target_date)
        lookback_start = target_dt - timedelta(days=lookback_days)
        
        # Generate signals for the target date using lookback period
        signals = self.generate_signals_for_period(
            market_data, 
            lookback_start.strftime('%Y-%m-%d'), 
            target_date
        )
        
        if signals:
            signals_df = pd.DataFrame(signals)
            logger.info(f"Single period backtest completed: {len(signals_df)} signals generated")
            return signals_df
        else:
            logger.warning("No signals generated for single period")
            return pd.DataFrame()
    
    def save_results(self, signals_df: pd.DataFrame, filename: str = None) -> str:
        """Save backtest results to file."""
        if filename is None:
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            filename = f"backtest_{self.universe}_{timestamp}.csv"
        
        output_file = self.results_dir / filename
        signals_df.to_csv(output_file, index=False)
        
        logger.info(f"Results saved to {output_file}")
        return str(output_file)
    
    def generate_summary_report(self, signals_df: pd.DataFrame) -> Dict:
        """Generate summary report of backtest results."""
        if signals_df.empty:
            return {"error": "No signals to analyze"}
        
        summary = {
            "universe": self.universe,
            "total_signals": len(signals_df),
            "unique_symbols": signals_df['symbol'].nunique(),
            "date_range": {
                "start": signals_df['date'].min(),
                "end": signals_df['date'].max()
            },
            "signal_distribution": signals_df['symbol'].value_counts().to_dict(),
            "top_signals": signals_df.nlargest(10, 'score')[['symbol', 'score', 'date']].to_dict('records') if 'score' in signals_df.columns else []
        }
        
        return summary

def main():
    parser = argparse.ArgumentParser(description="Universe Backtesting System")
    parser.add_argument("--universe", choices=["nifty_50", "nifty_200"], default="nifty_50",
                       help="Universe to backtest")
    parser.add_argument("--start-date", default="2019-01-01", help="Start date for backtest")
    parser.add_argument("--end-date", help="End date for backtest (default: today)")
    parser.add_argument("--mode", choices=["rolling", "single"], default="single",
                       help="Backtest mode: rolling window or single period")
    parser.add_argument("--window-days", type=int, default=252,
                       help="Window size for rolling backtest (days)")
    parser.add_argument("--step-days", type=int, default=21,
                       help="Step size for rolling backtest (days)")
    parser.add_argument("--target-date", help="Target date for single period backtest")
    parser.add_argument("--output", help="Output filename")
    
    args = parser.parse_args()
    
    # Initialize backtester
    backtester = UniverseBacktester(
        universe=args.universe,
        start_date=args.start_date,
        end_date=args.end_date
    )
    
    # Run backtest based on mode
    if args.mode == "rolling":
        signals_df = backtester.run_rolling_backtest(
            window_days=args.window_days,
            step_days=args.step_days
        )
    else:
        signals_df = backtester.run_single_period_backtest(
            target_date=args.target_date
        )
    
    if not signals_df.empty:
        # Save results
        output_file = backtester.save_results(signals_df, args.output)
        
        # Generate summary
        summary = backtester.generate_summary_report(signals_df)
        
        # Display results
        print("\n" + "="*80)
        print(f"UNIVERSE BACKTEST RESULTS - {args.universe.upper()}")
        print("="*80)
        print(f"Universe: {summary['universe']}")
        print(f"Total signals: {summary['total_signals']}")
        print(f"Unique symbols: {summary['unique_symbols']}")
        print(f"Date range: {summary['date_range']['start']} to {summary['date_range']['end']}")
        print(f"Results saved to: {output_file}")
        
        if summary['top_signals']:
            print("\nTop 10 Signals:")
            print("-" * 80)
            for i, signal in enumerate(summary['top_signals'], 1):
                print(f"{i:2d}. {signal['symbol']:<15} Score: {signal['score']:.4f} Date: {signal['date']}")
        
        print("\n" + "="*80)
    else:
        print("No signals generated. Check data availability and parameters.")

if __name__ == "__main__":
    main()
