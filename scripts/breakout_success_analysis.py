#!/usr/bin/env python3
"""
Breakout Success Analysis Script
Analyzes actual breakout success rates by calculating forward returns.
"""

import pandas as pd
import numpy as np
from pathlib import Path
import logging
from datetime import datetime, timedelta
import yfinance as yf

# Setup logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class BreakoutSuccessAnalyzer:
    """Analyzes breakout success rates with forward returns."""
    
    def __init__(self, results_dir: Path = None):
        self.results_dir = results_dir or Path("results")
        
    def load_signal_data(self) -> pd.DataFrame:
        """Load signal trace data."""
        trace_file = self.results_dir / "comprehensive_signal_trace.csv"
        if not trace_file.exists():
            raise FileNotFoundError(f"Signal trace file not found: {trace_file}")
        
        df = pd.read_csv(trace_file)
        df['date'] = pd.to_datetime(df['date'])
        return df
    
    def get_forward_returns(self, symbols: list, start_date: str, end_date: str, 
                           horizons: list = [1, 3, 5, 7]) -> pd.DataFrame:
        """Get forward returns for symbols."""
        logger.info(f"Fetching forward returns for {len(symbols)} symbols...")
        
        try:
            # Download data for all symbols
            tickers = " ".join(symbols)
            data = yf.download(tickers, start=start_date, end=end_date, 
                             progress=False, group_by='ticker')
            
            forward_returns = {}
            
            for symbol in symbols:
                try:
                    if len(symbols) == 1:
                        symbol_data = data
                    else:
                        symbol_data = data[symbol]
                    
                    if symbol_data.empty:
                        logger.warning(f"No data for {symbol}")
                        continue
                    
                    # Calculate forward returns
                    close_prices = symbol_data['Close']
                    for horizon in horizons:
                        forward_return = close_prices.pct_change(horizon).shift(-horizon)
                        forward_returns[f"{symbol}_{horizon}d"] = forward_return
                        
                except Exception as e:
                    logger.warning(f"Error processing {symbol}: {e}")
                    continue
            
            return pd.DataFrame(forward_returns)
            
        except Exception as e:
            logger.error(f"Error fetching data: {e}")
            return pd.DataFrame()
    
    def analyze_breakout_success(self) -> dict:
        """Analyze breakout success rates."""
        logger.info("Analyzing breakout success rates...")
        
        # Load signal data
        df_signals = self.load_signal_data()
        
        # Filter for passed signals
        passed_signals = df_signals[df_signals['passed_gates'] == True].copy()
        logger.info(f"Total passed signals: {len(passed_signals)}")
        
        if len(passed_signals) == 0:
            return {"error": "No passed signals found"}
        
        # Get unique symbols and date range
        symbols = passed_signals['symbol'].unique().tolist()
        start_date = passed_signals['date'].min().strftime('%Y-%m-%d')
        end_date = (passed_signals['date'].max() + timedelta(days=10)).strftime('%Y-%m-%d')
        
        logger.info(f"Analyzing {len(symbols)} symbols from {start_date} to {end_date}")
        
        # Get forward returns
        forward_returns_df = self.get_forward_returns(symbols, start_date, end_date)
        
        if forward_returns_df.empty:
            return {"error": "Could not fetch forward returns data"}
        
        # Analyze success rates
        results = {
            "total_passed_signals": len(passed_signals),
            "symbols_analyzed": len(symbols),
            "date_range": f"{start_date} to {end_date}",
            "success_rates": {},
            "detailed_results": []
        }
        
        horizons = [1, 3, 5, 7]
        
        for horizon in horizons:
            successful_breakouts = 0
            total_with_returns = 0
            
            horizon_results = []
            
            for idx, signal in passed_signals.iterrows():
                symbol = signal['symbol']
                signal_date = signal['date']
                
                # Get forward return for this symbol and date
                col_name = f"{symbol}_{horizon}d"
                if col_name in forward_returns_df.columns:
                    try:
                        # Find the forward return for this specific date
                        forward_return = forward_returns_df.loc[signal_date, col_name]
                        
                        if not pd.isna(forward_return):
                            total_with_returns += 1
                            
                            # Consider positive return as successful breakout
                            is_successful = forward_return > 0
                            if is_successful:
                                successful_breakouts += 1
                            
                            horizon_results.append({
                                "symbol": symbol,
                                "date": signal_date,
                                "close_price": signal['close'],
                                "breakout_score": signal['breakout_up_score'],
                                f"forward_return_{horizon}d": forward_return,
                                "successful": is_successful
                            })
                            
                    except (KeyError, IndexError):
                        continue
            
            success_rate = successful_breakouts / total_with_returns if total_with_returns > 0 else 0
            
            results["success_rates"][f"{horizon}d"] = {
                "successful_breakouts": successful_breakouts,
                "total_with_returns": total_with_returns,
                "success_rate": success_rate
            }
            
            results["detailed_results"].append({
                "horizon": f"{horizon}d",
                "results": horizon_results
            })
        
        return results
    
    def print_analysis_summary(self, results: dict):
        """Print analysis summary."""
        if "error" in results:
            print(f"Error: {results['error']}")
            return
        
        print("\n" + "="*60)
        print("BREAKOUT SUCCESS ANALYSIS")
        print("="*60)
        print(f"Total Passed Signals: {results['total_passed_signals']}")
        print(f"Symbols Analyzed: {results['symbols_analyzed']}")
        print(f"Date Range: {results['date_range']}")
        
        print("\nSuccess Rates by Horizon:")
        for horizon, data in results['success_rates'].items():
            success_rate_pct = data['success_rate'] * 100
            print(f"  {horizon}: {data['successful_breakouts']}/{data['total_with_returns']} = {success_rate_pct:.1f}%")
        
        print("\nDetailed Results:")
        for horizon_data in results['detailed_results']:
            horizon = horizon_data['horizon']
            results_list = horizon_data['results']
            
            if results_list:
                print(f"\n{horizon} Forward Returns:")
                for result in results_list[:10]:  # Show first 10
                    success_indicator = "✓" if result['successful'] else "✗"
                    horizon_num = horizon.replace("d", "")
                    print(f"  {success_indicator} {result['symbol']} {result['date'].strftime('%Y-%m-%d')}: "
                          f"{result[f'forward_return_{horizon_num}']:.3f}")
                
                if len(results_list) > 10:
                    print(f"  ... and {len(results_list) - 10} more")
        
        print("="*60)

def main():
    analyzer = BreakoutSuccessAnalyzer()
    
    try:
        results = analyzer.analyze_breakout_success()
        analyzer.print_analysis_summary(results)
        
        # Save results
        import json
        results_file = analyzer.results_dir / f"breakout_success_analysis_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        
        # Convert numpy types for JSON serialization
        def convert_types(obj):
            if isinstance(obj, dict):
                return {k: convert_types(v) for k, v in obj.items()}
            elif isinstance(obj, list):
                return [convert_types(item) for item in obj]
            elif hasattr(obj, 'item'):  # numpy scalar
                return obj.item()
            elif isinstance(obj, (np.bool_, bool)):
                return bool(obj)
            elif isinstance(obj, (np.integer, int)):
                return int(obj)
            elif isinstance(obj, (np.floating, float)):
                return float(obj)
            elif isinstance(obj, pd.Timestamp):
                return obj.isoformat()
            else:
                return obj
        
        results_converted = convert_types(results)
        
        with open(results_file, 'w', encoding='utf-8') as f:
            json.dump(results_converted, f, indent=2, ensure_ascii=True)
        
        logger.info(f"Results saved to: {results_file}")
        
    except Exception as e:
        logger.error(f"Analysis failed: {e}")
        print(f"Error: {e}")

if __name__ == "__main__":
    main()
