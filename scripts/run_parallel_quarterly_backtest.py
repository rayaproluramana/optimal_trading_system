#!/usr/bin/env python3
"""
Parallel Quarterly Backtesting Framework
=======================================

Runs backtests across 6 different quarters in parallel using only real market data.
Tests for consistency across different market regimes and time periods.
"""

import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pandas as pd
import numpy as np
import logging
from datetime import datetime, timedelta
from concurrent.futures import ProcessPoolExecutor, as_completed
import multiprocessing as mp
from typing import Dict, List, Tuple, Optional, Any
import warnings

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class ParallelQuarterlyBacktest:
    """Parallel quarterly backtesting framework."""
    
    def __init__(self, universe: str = "nifty_50", max_symbols: int = 10):
        """
        Initialize parallel backtesting.
        
        Args:
            universe: Universe to test
            max_symbols: Maximum symbols per quarter
        """
        self.universe = universe
        self.max_symbols = max_symbols
        self.quarters = self._define_quarters()
        self.results = {}
        
    def _define_quarters(self) -> List[Dict[str, str]]:
        """Define 6 quarters for testing."""
        quarters = [
            {
                'name': 'Q1_2024',
                'start': '2024-01-01',
                'end': '2024-03-31',
                'description': 'Q1 2024 (Jan-Mar)'
            },
            {
                'name': 'Q2_2024', 
                'start': '2024-04-01',
                'end': '2024-06-30',
                'description': 'Q2 2024 (Apr-Jun)'
            },
            {
                'name': 'Q3_2024',
                'start': '2024-07-01', 
                'end': '2024-09-30',
                'description': 'Q3 2024 (Jul-Sep)'
            },
            {
                'name': 'Q4_2024',
                'start': '2024-10-01',
                'end': '2024-12-31', 
                'description': 'Q4 2024 (Oct-Dec)'
            },
            {
                'name': 'Q1_2025',
                'start': '2025-01-01',
                'end': '2025-03-31',
                'description': 'Q1 2025 (Jan-Mar)'
            },
            {
                'name': 'Q2_2025',
                'start': '2025-04-01',
                'end': '2025-06-30',
                'description': 'Q2 2025 (Apr-Jun)'
            }
        ]
        return quarters
    
    def run_parallel_backtests(self, n_workers: int = 4) -> Dict[str, Dict]:
        """Run backtests across all quarters in parallel."""
        logger.info(f"🚀 Starting parallel backtests across {len(self.quarters)} quarters")
        logger.info(f"Using {n_workers} parallel workers")
        
        # Run backtests in parallel
        with ProcessPoolExecutor(max_workers=n_workers) as executor:
            # Submit all quarter backtests
            future_to_quarter = {
                executor.submit(self._run_single_quarter_backtest, quarter): quarter
                for quarter in self.quarters
            }
            
            # Collect results as they complete
            for future in as_completed(future_to_quarter):
                quarter = future_to_quarter[future]
                try:
                    result = future.result()
                    self.results[quarter['name']] = result
                    logger.info(f"✅ Completed {quarter['name']}: SR={result.get('sharpe_ratio', 0):.2f}")
                except Exception as e:
                    logger.error(f"❌ Failed {quarter['name']}: {e}")
                    self.results[quarter['name']] = {'error': str(e)}
        
        # Analyze consistency
        consistency_analysis = self._analyze_consistency()
        
        return {
            'quarterly_results': self.results,
            'consistency_analysis': consistency_analysis,
            'summary': self._generate_summary()
        }
    
    def _run_single_quarter_backtest(self, quarter: Dict[str, str]) -> Dict[str, Any]:
        """Run backtest for a single quarter."""
        try:
            logger.info(f"Running backtest for {quarter['description']}")
            
            # Import backtest components
            from core_functionality.evaluation.unified_eval import evaluate_signals
            from core_functionality.evaluation.portfolio_construction import calculate_portfolio_returns
            from core_functionality.evaluation.metrics import summarize_backtest
            from core_functionality.evaluation.bulletproof_metrics import calculate_risk_metrics
            
            # Get real market data for this quarter
            market_data = self._get_real_market_data(quarter)
            
            if not market_data:
                return {'error': 'No market data available'}
            
            # Generate signals for this quarter
            signals_df = self._generate_quarter_signals(quarter, market_data)
            
            if signals_df.empty:
                return {'error': 'No signals generated'}
            
            # Create evaluation config
            eval_config = self._create_eval_config()
            
            # Run evaluation
            eval_results = evaluate_signals(signals_df, market_data, eval_config)
            
            if eval_results.empty:
                return {'error': 'No evaluation results'}
            
            # Run portfolio construction
            portfolio_data = calculate_portfolio_returns(
                signals_df,
                market_data,
                cost_bps=5.0,
                vol_target_annual=0.12,
                vol_lookback_days=30,
                holding_days=1,
                carry_forward=False
            )
            
            # Calculate risk metrics
            portfolio_returns = portfolio_data['portfolio_returns']
            risk_metrics = calculate_risk_metrics(portfolio_returns)
            
            # Compile quarter result
            quarter_result = {
                'quarter_name': quarter['name'],
                'quarter_description': quarter['description'],
                'start_date': quarter['start'],
                'end_date': quarter['end'],
                'sharpe_ratio': risk_metrics.get('sharpe_ratio_nw', 0),
                'total_return': risk_metrics.get('total_return', 0),
                'max_drawdown': risk_metrics.get('max_drawdown', 0),
                'volatility': risk_metrics.get('volatility', 0),
                'psr': risk_metrics.get('psr', 0),
                'hit_rate': risk_metrics.get('hit_rate', 0),
                'win_loss_ratio': risk_metrics.get('win_loss_ratio', 0),
                'turnover': risk_metrics.get('turnover', 0),
                'n_signals': len(signals_df),
                'n_passers': signals_df['pass_quality_gates'].sum() if 'pass_quality_gates' in signals_df else 0,
                'n_symbols': len(market_data),
                'obs_days': len(portfolio_returns),
                'risk_metrics': risk_metrics,
                'portfolio_data': portfolio_data
            }
            
            return quarter_result
            
        except Exception as e:
            logger.error(f"Quarter backtest failed for {quarter['name']}: {e}")
            return {'error': str(e)}
    
    def _get_real_market_data(self, quarter: Dict[str, str]) -> Dict[str, pd.DataFrame]:
        """Get real market data for the quarter."""
        try:
            # Import data adapter
            from core_functionality.data_adapter import create_data_adapter
            
            # Create real data adapter
            config = {
                'data': {
                    'mode': 'real',
                    'no_mock_fallback': True
                }
            }
            
            adapter = create_data_adapter(config)
            
            # Get universe symbols
            symbols = self._get_universe_symbols()
            
            # Limit symbols for testing
            symbols = symbols[:self.max_symbols]
            
            market_data = {}
            
            for symbol in symbols:
                try:
                    # Fetch real data for the quarter
                    start_date = pd.to_datetime(quarter['start'])
                    end_date = pd.to_datetime(quarter['end'])
                    
                    # Get OHLCV data
                    ohlcv_data = adapter.get_ohlcv(symbol, start_date, end_date)
                    
                    if ohlcv_data is not None and len(ohlcv_data) > 20:
                        market_data[symbol] = ohlcv_data
                        logger.info(f"Fetched {len(ohlcv_data)} bars for {symbol}")
                    else:
                        logger.warning(f"Insufficient data for {symbol}")
                        
                except Exception as e:
                    logger.warning(f"Failed to fetch data for {symbol}: {e}")
                    continue
            
            logger.info(f"Retrieved market data for {len(market_data)} symbols")
            return market_data
            
        except Exception as e:
            logger.error(f"Failed to get market data: {e}")
            return {}
    
    def _get_universe_symbols(self) -> List[str]:
        """Get universe symbols."""
        if self.universe == "nifty_50":
            return [
                'RELIANCE.NS', 'TCS.NS', 'HDFCBANK.NS', 'INFY.NS', 'HINDUNILVR.NS',
                'ICICIBANK.NS', 'KOTAKBANK.NS', 'HDFC.NS', 'ITC.NS', 'BHARTIARTL.NS',
                'SBIN.NS', 'BAJFINANCE.NS', 'LICI.NS', 'LT.NS', 'AXISBANK.NS',
                'MARUTI.NS', 'SUNPHARMA.NS', 'TITAN.NS', 'ULTRACEMCO.NS', 'NESTLEIND.NS',
                'ASIANPAINT.NS', 'M&M.NS', 'POWERGRID.NS', 'NTPC.NS', 'TECHM.NS',
                'WIPRO.NS', 'ONGC.NS', 'COALINDIA.NS', 'JSWSTEEL.NS', 'TATAMOTORS.NS',
                'BAJAJFINSV.NS', 'GRASIM.NS', 'BRITANNIA.NS', 'TATASTEEL.NS', 'HCLTECH.NS',
                'INDUSINDBK.NS', 'DRREDDY.NS', 'EICHERMOT.NS', 'CIPLA.NS', 'APOLLOHOSP.NS',
                'ADANIGREEN.NS', 'ADANIPORTS.NS', 'ADANIENT.NS', 'ADANITRANS.NS', 'ADANIPOWER.NS',
                'BAJAJHLDNG.NS', 'BPCL.NS', 'HEROMOTOCO.NS', 'DIVISLAB.NS', 'SBILIFE.NS'
            ]
        else:
            return ['ADANIGREEN.NS']  # Fallback
    
    def _generate_quarter_signals(self, quarter: Dict[str, str], market_data: Dict[str, pd.DataFrame]) -> pd.DataFrame:
        """Generate signals for the quarter."""
        try:
            # Import signal generation
            from core_functionality.unified_screener import UnifiedTechnicalScreener
            from core_functionality.evaluation.quality_gates import apply_quality_gates_to_signals
            
            # Create screener
            screener_config = {
                'enable_regime_analysis': True,
                'enable_sector_analysis': True,
                'breakout': {
                    'lookback_high': 20,
                    'lookback_low': 20,
                    'eps_bps': 10,
                    'vol_roll': 20,
                    'min_hit_score': 0.55
                }
            }
            
            screener = UnifiedTechnicalScreener(screener_config)
            
            # Generate signals for each symbol
            all_signals = []
            
            for symbol, df in market_data.items():
                try:
                    # Analyze stock
                    analysis = screener.analyze_stock(symbol, df)
                    
                    if analysis and analysis.get('score', 0) > 0:
                        signal = {
                            'symbol': symbol,
                            'date': df['date'].iloc[-1] if 'date' in df.columns else df.index[-1],
                            'score': analysis['score'],
                            'rec': analysis['recommendation'],
                            'rec_type': analysis['recommendation'],
                            'risk_level': analysis['risk_level'],
                            'breakout_up_score': analysis['patterns'].get('breakout_up_score', 0),
                            'breakout_dn_score': analysis['patterns'].get('breakout_dn_score', 0),
                            'volume_multiple': analysis['patterns'].get('volume_multiple', 1.0),
                            'atr_pct': analysis['patterns'].get('atr_pct', 0.02),
                            'stdev20_pct': analysis['patterns'].get('stdev20_pct', 0.02),
                            'regime': analysis.get('market_regime', {}).get('regime', 'NEUTRAL'),
                            'regime_strength': analysis.get('market_regime', {}).get('strength', 0.5),
                            'risk': analysis['risk_level']
                        }
                        all_signals.append(signal)
                        
                except Exception as e:
                    logger.warning(f"Failed to analyze {symbol}: {e}")
                    continue
            
            if not all_signals:
                return pd.DataFrame()
            
            signals_df = pd.DataFrame(all_signals)
            
            # Apply quality gates
            quality_gate_config = {
                "breakout": {
                    "min_score": 0.55,
                    "volume_threshold": 1.2
                },
                "regime": {
                    "min_strength": 0.5
                },
                "liquidity": {
                    "min_volume": 100000,
                    "min_price": 10.0,
                    "max_atr_pct": 0.15
                }
            }
            
            signals_with_gates = apply_quality_gates_to_signals(signals_df, quality_gate_config, market_data)
            
            return signals_with_gates
            
        except Exception as e:
            logger.error(f"Signal generation failed: {e}")
            return pd.DataFrame()
    
    def _create_eval_config(self):
        """Create evaluation config."""
        class MockConfig:
            def __init__(self):
                self.breakout = type('obj', (object,), {
                    'lookback_high': 20,
                    'lookback_low': 20,
                    'eps_bps': 10,
                    'vol_roll': 20,
                    'vol_lo': 0.5,
                    'vol_hi': 2.0,
                    'vol_k': 2.0,
                    'min_hit_score': 0.55,
                    'min_hit_score_long': 0.8,
                    'price_col': 'close',
                    'vol_col': 'volume',
                    'allow_any_breakout': False
                })()
                self.eval = type('obj', (object,), {
                    'cost_bps': 5.0,
                    'horizon': 1
                })()
                self.debug_mode = True
        
        return MockConfig()
    
    def _analyze_consistency(self) -> Dict[str, Any]:
        """Analyze consistency across quarters."""
        try:
            # Extract Sharpe ratios
            sharpe_ratios = []
            returns = []
            drawdowns = []
            hit_rates = []
            
            for quarter_name, result in self.results.items():
                if 'error' not in result:
                    sharpe_ratios.append(result.get('sharpe_ratio', 0))
                    returns.append(result.get('total_return', 0))
                    drawdowns.append(result.get('max_drawdown', 0))
                    hit_rates.append(result.get('hit_rate', 0))
            
            if not sharpe_ratios:
                return {'error': 'No valid results to analyze'}
            
            # Calculate consistency metrics
            sharpe_mean = np.mean(sharpe_ratios)
            sharpe_std = np.std(sharpe_ratios)
            sharpe_cv = sharpe_std / abs(sharpe_mean) if sharpe_mean != 0 else float('inf')
            
            positive_quarters = sum(1 for sr in sharpe_ratios if sr > 0)
            positive_rate = positive_quarters / len(sharpe_ratios)
            
            # Regime analysis
            regime_performance = self._analyze_regime_performance()
            
            # Stability metrics
            stability_metrics = {
                'sharpe_mean': sharpe_mean,
                'sharpe_std': sharpe_std,
                'sharpe_cv': sharpe_cv,
                'positive_quarters': positive_quarters,
                'positive_rate': positive_rate,
                'min_sharpe': min(sharpe_ratios),
                'max_sharpe': max(sharpe_ratios),
                'return_mean': np.mean(returns),
                'return_std': np.std(returns),
                'dd_mean': np.mean(drawdowns),
                'dd_std': np.std(drawdowns),
                'hit_rate_mean': np.mean(hit_rates),
                'hit_rate_std': np.std(hit_rates)
            }
            
            return {
                'stability_metrics': stability_metrics,
                'regime_performance': regime_performance,
                'consistency_score': self._calculate_consistency_score(stability_metrics)
            }
            
        except Exception as e:
            logger.error(f"Consistency analysis failed: {e}")
            return {'error': str(e)}
    
    def _analyze_regime_performance(self) -> Dict[str, Any]:
        """Analyze performance by market regime."""
        try:
            regime_stats = {}
            
            for quarter_name, result in self.results.items():
                if 'error' not in result:
                    # Simple regime classification based on returns
                    total_return = result.get('total_return', 0)
                    if total_return > 0.05:  # 5%+ return
                        regime = 'BULL'
                    elif total_return < -0.05:  # -5%+ return
                        regime = 'BEAR'
                    else:
                        regime = 'SIDEWAYS'
                    
                    if regime not in regime_stats:
                        regime_stats[regime] = []
                    
                    regime_stats[regime].append({
                        'quarter': quarter_name,
                        'sharpe': result.get('sharpe_ratio', 0),
                        'return': total_return,
                        'dd': result.get('max_drawdown', 0)
                    })
            
            # Calculate regime averages
            regime_averages = {}
            for regime, data in regime_stats.items():
                if data:
                    regime_averages[regime] = {
                        'count': len(data),
                        'avg_sharpe': np.mean([d['sharpe'] for d in data]),
                        'avg_return': np.mean([d['return'] for d in data]),
                        'avg_dd': np.mean([d['dd'] for d in data])
                    }
            
            return regime_averages
            
        except Exception as e:
            logger.error(f"Regime analysis failed: {e}")
            return {}
    
    def _calculate_consistency_score(self, stability_metrics: Dict[str, float]) -> float:
        """Calculate overall consistency score."""
        try:
            # Factors that indicate consistency
            sharpe_cv = stability_metrics.get('sharpe_cv', 1.0)
            positive_rate = stability_metrics.get('positive_rate', 0.5)
            
            # Lower CV is better (more consistent)
            cv_score = max(0, 1 - sharpe_cv)
            
            # Higher positive rate is better
            positive_score = positive_rate
            
            # Overall consistency score
            consistency_score = 0.6 * cv_score + 0.4 * positive_score
            
            return min(1.0, max(0.0, consistency_score))
            
        except Exception as e:
            logger.error(f"Consistency score calculation failed: {e}")
            return 0.0
    
    def _generate_summary(self) -> Dict[str, Any]:
        """Generate overall summary."""
        try:
            valid_results = {k: v for k, v in self.results.items() if 'error' not in v}
            
            if not valid_results:
                return {'error': 'No valid results'}
            
            # Overall statistics
            sharpe_ratios = [r.get('sharpe_ratio', 0) for r in valid_results.values()]
            returns = [r.get('total_return', 0) for r in valid_results.values()]
            drawdowns = [r.get('max_drawdown', 0) for r in valid_results.values()]
            
            summary = {
                'total_quarters': len(self.results),
                'successful_quarters': len(valid_results),
                'success_rate': len(valid_results) / len(self.results),
                'avg_sharpe': np.mean(sharpe_ratios),
                'median_sharpe': np.median(sharpe_ratios),
                'std_sharpe': np.std(sharpe_ratios),
                'min_sharpe': min(sharpe_ratios),
                'max_sharpe': max(sharpe_ratios),
                'avg_return': np.mean(returns),
                'avg_drawdown': np.mean(drawdowns),
                'worst_drawdown': min(drawdowns),
                'positive_quarters': sum(1 for sr in sharpe_ratios if sr > 0),
                'recommendations': self._generate_recommendations(valid_results)
            }
            
            return summary
            
        except Exception as e:
            logger.error(f"Summary generation failed: {e}")
            return {'error': str(e)}
    
    def _generate_recommendations(self, valid_results: Dict[str, Dict]) -> List[str]:
        """Generate recommendations based on results."""
        recommendations = []
        
        try:
            sharpe_ratios = [r.get('sharpe_ratio', 0) for r in valid_results.values()]
            sharpe_std = np.std(sharpe_ratios)
            sharpe_mean = np.mean(sharpe_ratios)
            
            # Check consistency
            if sharpe_std / abs(sharpe_mean) > 0.5:
                recommendations.append("High Sharpe volatility - consider regime-aware adjustments")
            
            # Check positive quarters
            positive_rate = sum(1 for sr in sharpe_ratios if sr > 0) / len(sharpe_ratios)
            if positive_rate < 0.6:
                recommendations.append("Low positive quarter rate - review signal quality")
            
            # Check drawdowns
            drawdowns = [r.get('max_drawdown', 0) for r in valid_results.values()]
            if min(drawdowns) < -0.2:
                recommendations.append("High drawdowns detected - improve risk management")
            
        except Exception as e:
            logger.error(f"Recommendation generation failed: {e}")
        
        return recommendations

def run_parallel_quarterly_backtest(universe: str = "nifty_50", 
                                   max_symbols: int = 10,
                                   n_workers: int = 4) -> Dict[str, Any]:
    """
    Run parallel quarterly backtest.
    
    Args:
        universe: Universe to test
        max_symbols: Maximum symbols per quarter
        n_workers: Number of parallel workers
        
    Returns:
        Dictionary with results and analysis
    """
    logger.info("🚀 Starting parallel quarterly backtest...")
    
    # Initialize backtest framework
    backtest = ParallelQuarterlyBacktest(universe=universe, max_symbols=max_symbols)
    
    # Run parallel backtests
    results = backtest.run_parallel_backtests(n_workers=n_workers)
    
    # Print results
    print_quarterly_results(results)
    
    logger.info("✅ Parallel quarterly backtest completed")
    
    return results

def print_quarterly_results(results: Dict[str, Any]) -> None:
    """Print comprehensive quarterly results."""
    print("\n" + "="*80)
    print("📊 PARALLEL QUARTERLY BACKTEST RESULTS")
    print("="*80)
    
    quarterly_results = results.get('quarterly_results', {})
    consistency_analysis = results.get('consistency_analysis', {})
    summary = results.get('summary', {})
    
    # Individual quarter results
    print("\nQUARTERLY PERFORMANCE:")
    print("-" * 40)
    
    for quarter_name, result in quarterly_results.items():
        if 'error' in result:
            print(f"{quarter_name}: ❌ {result['error']}")
        else:
            sr = result.get('sharpe_ratio', 0)
            ret = result.get('total_return', 0)
            dd = result.get('max_drawdown', 0)
            n_signals = result.get('n_signals', 0)
            n_passers = result.get('n_passers', 0)
            
            print(f"{quarter_name}: SR={sr:.2f}, Return={ret:.1%}, DD={dd:.1%}, "
                  f"Signals={n_signals}, Passers={n_passers}")
    
    # Consistency analysis
    if 'stability_metrics' in consistency_analysis:
        stability = consistency_analysis['stability_metrics']
        print(f"\nCONSISTENCY ANALYSIS:")
        print("-" * 40)
        print(f"Average Sharpe: {stability.get('sharpe_mean', 0):.2f}")
        print(f"Sharpe Std Dev: {stability.get('sharpe_std', 0):.2f}")
        print(f"Coefficient of Variation: {stability.get('sharpe_cv', 0):.2f}")
        print(f"Positive Quarters: {stability.get('positive_quarters', 0)}/{len(quarterly_results)}")
        print(f"Consistency Score: {consistency_analysis.get('consistency_score', 0):.2f}")
    
    # Regime performance
    if 'regime_performance' in consistency_analysis:
        regime_perf = consistency_analysis['regime_performance']
        print(f"\nREGIME PERFORMANCE:")
        print("-" * 40)
        for regime, stats in regime_perf.items():
            print(f"{regime}: {stats['count']} quarters, "
                  f"Avg SR={stats['avg_sharpe']:.2f}, "
                  f"Avg Return={stats['avg_return']:.1%}")
    
    # Overall summary
    if 'avg_sharpe' in summary:
        print(f"\nOVERALL SUMMARY:")
        print("-" * 40)
        print(f"Success Rate: {summary.get('success_rate', 0):.1%}")
        print(f"Average Sharpe: {summary.get('avg_sharpe', 0):.2f}")
        print(f"Median Sharpe: {summary.get('median_sharpe', 0):.2f}")
        print(f"Best Quarter: {summary.get('max_sharpe', 0):.2f}")
        print(f"Worst Quarter: {summary.get('min_sharpe', 0):.2f}")
        print(f"Average Return: {summary.get('avg_return', 0):.1%}")
        print(f"Worst Drawdown: {summary.get('worst_drawdown', 0):.1%}")
    
    # Recommendations
    recommendations = summary.get('recommendations', [])
    if recommendations:
        print(f"\nRECOMMENDATIONS:")
        print("-" * 40)
        for rec in recommendations:
            print(f"  • {rec}")
    
    print("="*80)

if __name__ == "__main__":
    # Run parallel quarterly backtest
    results = run_parallel_quarterly_backtest(
        universe="nifty_50",
        max_symbols=10,
        n_workers=4
    )
    
    print("\n🎉 Parallel quarterly backtest completed!")
