#!/usr/bin/env python3
"""
TRULY Proper Expanded Universe Backtest with EXACT Original System Methods
Using the same build_portfolio function and evaluation system as the original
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
from core_functionality.evaluation.portfolio_construction import build_portfolio, PortfolioOutputs
from core_functionality.evaluation.metrics import summarize_backtest

# Setup logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class TrulyProperExpandedBacktest:
    """Truly proper backtest using EXACT original system methods."""
    
    def __init__(self, config_path: str = "config/baseline_nifty50.yaml"):
        """Initialize with original system configuration."""
        self.config = self._load_config(config_path)
        self.results_dir = Path("results")
        self.results_dir.mkdir(parents=True, exist_ok=True)
        
        # Initialize screener with original parameters
        self.screener_config = self._create_screener_config()
        self.screener = UnifiedTechnicalScreener(self.screener_config)
        
        logger.info("Initialized Truly Proper Expanded Backtest with EXACT original system methods")
    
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
                # Ensure timezone-aware index
                if df.index.tz is None:
                    df.index = df.index.tz_localize('UTC')
                all_data[symbol] = df
                logger.info(f"Loaded data for {symbol}: {len(df)} rows")
            except Exception as e:
                logger.warning(f"Failed to load {symbol}: {e}")
        
        logger.info(f"Loaded data for {len(all_data)} symbols")
        return all_data
    
    def generate_signals_with_original_params(self, all_data: Dict[str, pd.DataFrame], 
                                           start_date: str, end_date: str) -> pd.DataFrame:
        """Generate signals using original system parameters and return in original format."""
        logger.info("Generating signals with original system parameters...")
        
        start_dt = pd.to_datetime(start_date).tz_localize('UTC')
        end_dt = pd.to_datetime(end_date).tz_localize('UTC')
        
        # Get all trading dates
        all_dates = set()
        for symbol, df in all_data.items():
            all_dates.update(df.index)
        all_dates = sorted([d for d in all_dates if start_dt <= d <= end_dt])
        
        signals_data = []
        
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
                            
                            # Create signal in original format
                            signal_row = {
                                'date': date,
                                'symbol': symbol,
                                'rec_type': 'BUY',
                                'score': signal_result.get('score', 0),
                                'passed_gates': True,
                                'breakout_up_score': breakout_score,
                                'volume_multiple': volume_multiple,
                                'regime_strength': regime_strength,
                                'risk_level': signal_result.get('risk_level', 'MEDIUM'),
                                'current_price': signal_result.get('current_price', 0)
                            }
                            signals_data.append(signal_row)
                
                except Exception as e:
                    logger.warning(f"Error processing {symbol} on {date}: {e}")
                    continue
        
        # Convert to DataFrame in original format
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
    
    def run_backtest_with_original_methods(self, start_date: str = "2024-04-01", 
                                         end_date: str = "2025-04-01") -> dict:
        """Run the complete backtest using EXACT original system methods."""
        logger.info(f"Starting truly proper expanded backtest from {start_date} to {end_date}")
        
        try:
            # Load data
            all_data = self.load_expanded_universe_data()
            if not all_data:
                return {"error": "No data loaded"}
            
            # Generate signals with original parameters
            signals_df = self.generate_signals_with_original_params(all_data, start_date, end_date)
            if signals_df.empty:
                return {"error": "No signals generated"}
            
            # Create price panel
            price_panel = self.create_price_panel(all_data, signals_df)
            
            # Use EXACT original build_portfolio function with original parameters
            logger.info("Building portfolio using EXACT original system methods...")
            
            portfolio_outputs: PortfolioOutputs = build_portfolio(
                signals_df=signals_df,
                price_panel=price_panel,
                cost_bps=self.config.get('costs', {}).get('base_bps', 7.5) + 
                         self.config.get('costs', {}).get('spread_bps', 2.5),  # Total 10 bps
                vol_target_annual=self.config.get('vol_target_annual', 0.12),
                vol_lookback_days=self.config.get('vol_lookback_days', 30),
                holding_days=self.config.get('min_hold_days', 3),
                carry_forward=False,
                max_names_per_day=self.config.get('top_k_cap', 7),
                adv_participation_cap=self.config.get('costs', {}).get('adv_cap', 0.10),
                use_impact_cost=self.config.get('costs', {}).get('impact_on', False),
                breadth_floor=self.config.get('breadth_floor', 1),
                run_sanity_baselines=True,
                weighting=self.config.get('weighting', 'ew_passers'),
                top_k=self.config.get('top_k_cap', 7),
                timing_neutralization=self.config.get('timing_neutralization', True),
                drawdown_throttle=self.config.get('drawdown_throttle', 1.8),
                sector_neutralization=True
            )
            
            # Use EXACT original summarize_backtest function
            logger.info("Summarizing backtest using EXACT original system methods...")
            
            # Convert portfolio outputs to evaluation format
            eval_results = pd.DataFrame({
                'date': portfolio_outputs.gross.index,
                'symbol': 'PORTFOLIO',
                'ret_dec': portfolio_outputs.gross.values,
                'score': 0.0,
                'passed_gates': True
            })
            
            summary = summarize_backtest(
                eval_results=eval_results,
                cost_bps=self.config.get('costs', {}).get('base_bps', 7.5) + 
                         self.config.get('costs', {}).get('spread_bps', 2.5),
                vol_target_annual=self.config.get('vol_target_annual', 0.12),
                vol_lookback_days=self.config.get('vol_lookback_days', 30),
                drawdown_throttle=self.config.get('drawdown_throttle', 1.8),
                timing_neutralization=self.config.get('timing_neutralization', True),
                weighting=self.config.get('weighting', 'ew_passers'),
                top_k=self.config.get('top_k_cap', 7),
                price_panel=price_panel,
                rebalance_dates=portfolio_outputs.rebalance_dates
            )
            
            # Save results
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            
            # Save portfolio outputs
            portfolio_file = self.results_dir / f"truly_proper_portfolio_{timestamp}.csv"
            portfolio_df = pd.DataFrame({
                'date': portfolio_outputs.gross.index,
                'gross_return': portfolio_outputs.gross.values,
                'net_return': portfolio_outputs.net.values,
                'turnover': portfolio_outputs.turnover.values,
                'costs': portfolio_outputs.costs.values
            })
            portfolio_df.to_csv(portfolio_file, index=False)
            
            # Save signals
            signals_file = self.results_dir / f"truly_proper_signals_{timestamp}.csv"
            signals_df.to_csv(signals_file, index=False)
            
            # Save summary
            summary_file = self.results_dir / f"truly_proper_summary_{timestamp}.json"
            import json
            with open(summary_file, 'w') as f:
                json.dump(summary, f, indent=2, default=str)
            
            logger.info(f"Truly proper backtest completed. Results saved:")
            logger.info(f"  Portfolio: {portfolio_file}")
            logger.info(f"  Signals: {signals_file}")
            logger.info(f"  Summary: {summary_file}")
            
            return {
                "status": "success",
                "summary": summary,
                "portfolio_file": str(portfolio_file),
                "signals_file": str(signals_file),
                "summary_file": str(summary_file),
                "num_signals": len(signals_df),
                "portfolio_outputs": portfolio_outputs
            }
            
        except Exception as e:
            logger.error(f"Truly proper backtest failed: {e}")
            import traceback
            traceback.print_exc()
            return {"error": str(e)}

def main():
    """Main function to run the truly proper expanded backtest."""
    import argparse
    
    parser = argparse.ArgumentParser(description="Run truly proper expanded universe backtest with EXACT original methods")
    parser.add_argument("--start-date", default="2024-04-01", help="Start date (YYYY-MM-DD)")
    parser.add_argument("--end-date", default="2025-04-01", help="End date (YYYY-MM-DD)")
    parser.add_argument("--config", default="config/baseline_nifty50.yaml", help="Configuration file")
    
    args = parser.parse_args()
    
    # Run backtest
    backtest = TrulyProperExpandedBacktest(args.config)
    result = backtest.run_backtest_with_original_methods(args.start_date, args.end_date)
    
    if "error" in result:
        print(f"Backtest failed: {result['error']}")
        return 1
    
    # Print results
    print("\n" + "="*80)
    print("TRULY PROPER EXPANDED UNIVERSE BACKTEST RESULTS")
    print("Using EXACT Original System Methods")
    print("="*80)
    print(f"Period: {args.start_date} to {args.end_date}")
    print(f"Configuration: {args.config}")
    print(f"Signals Generated: {result['num_signals']}")
    print("\nPerformance Summary:")
    print("-" * 40)
    
    summary = result['summary']
    if 'performance_metrics' in summary:
        perf = summary['performance_metrics']
        print(f"Total Return: {perf.get('total_return', 'N/A')}")
        print(f"Annualized Return: {perf.get('annualized_return', 'N/A')}")
        print(f"Volatility: {perf.get('volatility', 'N/A')}")
        print(f"Sharpe Ratio: {perf.get('sharpe_ratio', 'N/A')}")
        print(f"Max Drawdown: {perf.get('max_drawdown', 'N/A')}")
        print(f"Win Rate: {perf.get('win_rate', 'N/A')}")
    
    print(f"\nFiles saved:")
    print(f"  Portfolio: {result['portfolio_file']}")
    print(f"  Signals: {result['signals_file']}")
    print(f"  Summary: {result['summary_file']}")
    print("="*80)
    
    return 0

if __name__ == "__main__":
    exit(main())


