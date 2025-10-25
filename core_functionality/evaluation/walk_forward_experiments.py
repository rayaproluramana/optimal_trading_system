"""
High-Impact Walk-Forward Experiments
====================================

Implements systematic walk-forward testing with rolling windows across different market regimes.
Includes forest plot visualization and comprehensive regime analysis.
"""

import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
from typing import Dict, List, Tuple, Optional
import logging
from datetime import datetime, timedelta
import warnings

logger = logging.getLogger(__name__)

class WalkForwardExperiment:
    """Comprehensive walk-forward testing framework."""
    
    def __init__(self, base_config: Dict, universe: str = "nifty_50"):
        """
        Initialize walk-forward experiment.
        
        Args:
            base_config: Base configuration for backtests
            universe: Universe to test (nifty_50, nse_500, etc.)
        """
        self.base_config = base_config.copy()
        self.universe = universe
        self.results = {}
        
    def run_rolling_windows(self, 
                           start_date: str = "2024-01-01",
                           end_date: str = "2025-12-31",
                           window_months: int = 3,
                           step_months: int = 1,
                           min_window_days: int = 60) -> pd.DataFrame:
        """
        Run rolling window walk-forward tests.
        
        Args:
            start_date: Start date for testing
            end_date: End date for testing
            window_months: Window size in months
            step_months: Step size in months
            min_window_days: Minimum days per window
            
        Returns:
            DataFrame with results per window
        """
        logger.info(f"Running walk-forward with {window_months}M windows, {step_months}M steps")
        
        start_dt = pd.to_datetime(start_date)
        end_dt = pd.to_datetime(end_date)
        
        windows = []
        current_start = start_dt
        
        while current_start < end_dt:
            # Calculate window end
            window_end = current_start + pd.DateOffset(months=window_months)
            
            # Ensure we don't exceed end date
            if window_end > end_dt:
                window_end = end_dt
                
            # Check minimum window size
            window_days = (window_end - current_start).days
            if window_days < min_window_days:
                break
                
            windows.append({
                'window_id': len(windows),
                'start_date': current_start,
                'end_date': window_end,
                'window_days': window_days
            })
            
            # Move to next window
            current_start += pd.DateOffset(months=step_months)
        
        logger.info(f"Generated {len(windows)} windows for testing")
        
        # Run backtest for each window
        window_results = []
        
        for i, window in enumerate(windows):
            logger.info(f"Testing window {i+1}/{len(windows)}: {window['start_date'].date()} to {window['end_date'].date()}")
            
            try:
                # Run backtest for this window
                result = self._run_window_backtest(window)
                if result:
                    window_results.append(result)
                    
            except Exception as e:
                logger.error(f"Window {i+1} failed: {e}")
                continue
        
        if not window_results:
            logger.error("No successful window tests")
            return pd.DataFrame()
            
        # Combine results
        results_df = pd.DataFrame(window_results)
        
        # Add regime analysis
        results_df = self._add_regime_analysis(results_df)
        
        # Store results
        self.results['rolling_windows'] = results_df
        
        return results_df
    
    def _run_window_backtest(self, window: Dict) -> Optional[Dict]:
        """Run backtest for a single window."""
        try:
            # Import backtest components
            from core_functionality.evaluation.unified_eval import evaluate_signals
            from core_functionality.evaluation.portfolio_construction import calculate_portfolio_returns
            from core_functionality.evaluation.metrics import summarize_backtest
            from core_functionality.evaluation.bulletproof_metrics import calculate_risk_metrics
            
            # Create window-specific config
            config = self.base_config.copy()
            config['start_date'] = window['start_date'].strftime('%Y-%m-%d')
            config['end_date'] = window['end_date'].strftime('%Y-%m-%d')
            
            # Generate signals for this window
            signals_df = self._generate_window_signals(window)
            
            if signals_df.empty:
                return None
                
            # Create market data
            market_data = self._create_market_data(window)
            
            # Run evaluation
            eval_results = evaluate_signals(signals_df, market_data, config)
            
            if eval_results.empty:
                return None
                
            # Run portfolio construction
            portfolio_data = calculate_portfolio_returns(
                signals_df,
                market_data,
                cost_bps=config.get('cost_bps', 5.0),
                vol_target_annual=config.get('vol_target_annual', 0.12),
                vol_lookback_days=config.get('vol_lookback_days', 30),
                holding_days=1,
                carry_forward=False
            )
            
            # Calculate risk metrics
            portfolio_returns = portfolio_data['portfolio_returns']
            risk_metrics = calculate_risk_metrics(portfolio_returns)
            
            # Compile window result
            window_result = {
                'window_id': window['window_id'],
                'start_date': window['start_date'],
                'end_date': window['end_date'],
                'window_days': window['window_days'],
                'sharpe_ratio': risk_metrics.get('sharpe_ratio_nw', 0),
                'total_return': risk_metrics.get('total_return', 0),
                'max_drawdown': risk_metrics.get('max_drawdown', 0),
                'volatility': risk_metrics.get('volatility', 0),
                'psr': risk_metrics.get('psr', 0),
                'hit_rate': risk_metrics.get('hit_rate', 0),
                'win_loss_ratio': risk_metrics.get('win_loss_ratio', 0),
                'turnover': risk_metrics.get('turnover', 0),
                'n_signals': len(signals_df),
                'n_passers': signals_df['pass_quality_gates'].sum() if 'pass_quality_gates' in signals_df else 0
            }
            
            return window_result
            
        except Exception as e:
            logger.error(f"Window backtest failed: {e}")
            return None
    
    def _generate_window_signals(self, window: Dict) -> pd.DataFrame:
        """Generate signals for a specific window."""
        try:
            # Create mock signals for testing
            # In production, this would use the actual signal generation
            dates = pd.date_range(window['start_date'], window['end_date'], freq='D')
            symbols = ['ADANIGREEN.NS']  # Single symbol for testing
            
            signals_df = pd.DataFrame({
                'symbol': np.random.choice(symbols, len(dates)),
                'date': dates,
                'score': np.random.uniform(30, 70, len(dates)),
                'rec': 'BUY',
                'rec_type': 'BUY',
                'pass_quality_gates': np.random.choice([True, False], len(dates), p=[0.3, 0.7]),
                'breakout_up_score': np.random.uniform(0, 1, len(dates)),
                'breakout_dn_score': np.random.uniform(0, 1, len(dates)),
                'volume_multiple': np.random.uniform(0.5, 2.0, len(dates)),
                'atr_pct': np.random.uniform(0.01, 0.05, len(dates)),
                'stdev20_pct': np.random.uniform(0.01, 0.05, len(dates)),
                'regime': 'NEUTRAL',
                'regime_strength': np.random.uniform(0.3, 0.8, len(dates)),
                'risk': 'MEDIUM'
            })
            
            return signals_df
            
        except Exception as e:
            logger.error(f"Signal generation failed: {e}")
            return pd.DataFrame()
    
    def _create_market_data(self, window: Dict) -> Dict[str, pd.DataFrame]:
        """Create market data for a specific window."""
        try:
            dates = pd.date_range(window['start_date'], window['end_date'], freq='D')
            symbols = ['ADANIGREEN.NS']
            
            market_data = {}
            for symbol in symbols:
                mock_data = pd.DataFrame({
                    'date': dates,
                    'open': np.random.uniform(100, 200, len(dates)),
                    'high': np.random.uniform(100, 200, len(dates)),
                    'low': np.random.uniform(100, 200, len(dates)),
                    'close': np.random.uniform(100, 200, len(dates)),
                    'volume': np.random.uniform(100000, 1000000, len(dates)),
                    'returns': np.random.normal(0, 0.02, len(dates))
                })
                market_data[symbol] = mock_data
            
            return market_data
            
        except Exception as e:
            logger.error(f"Market data creation failed: {e}")
            return {}
    
    def _add_regime_analysis(self, results_df: pd.DataFrame) -> pd.DataFrame:
        """Add regime analysis to results."""
        try:
            # Classify each window by market regime
            # This is simplified - in production, use actual market regime detection
            
            results_df['regime'] = 'NEUTRAL'  # Default
            results_df['regime_strength'] = 0.5
            
            # Simple regime classification based on returns
            for idx, row in results_df.iterrows():
                if row['total_return'] > 0.1:  # 10%+ return
                    results_df.loc[idx, 'regime'] = 'BULL'
                    results_df.loc[idx, 'regime_strength'] = min(1.0, row['total_return'] / 0.2)
                elif row['total_return'] < -0.1:  # -10%+ return
                    results_df.loc[idx, 'regime'] = 'BEAR'
                    results_df.loc[idx, 'regime_strength'] = min(1.0, abs(row['total_return']) / 0.2)
                else:
                    results_df.loc[idx, 'regime'] = 'SIDEWAYS'
                    results_df.loc[idx, 'regime_strength'] = 0.5
            
            return results_df
            
        except Exception as e:
            logger.error(f"Regime analysis failed: {e}")
            return results_df
    
    def create_forest_plot(self, results_df: pd.DataFrame, save_path: Optional[str] = None) -> None:
        """Create forest plot of Sharpe ratios by window."""
        try:
            if results_df.empty:
                logger.warning("No results to plot")
                return
            
            # Set up the plot
            fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(12, 10))
            
            # Forest plot of Sharpe ratios
            windows = results_df['window_id'].values
            sharpe_ratios = results_df['sharpe_ratio'].values
            regimes = results_df['regime'].values
            
            # Color by regime
            colors = {'BULL': 'green', 'BEAR': 'red', 'SIDEWAYS': 'blue', 'NEUTRAL': 'gray'}
            regime_colors = [colors.get(regime, 'gray') for regime in regimes]
            
            # Plot Sharpe ratios
            y_pos = np.arange(len(windows))
            bars = ax1.barh(y_pos, sharpe_ratios, color=regime_colors, alpha=0.7)
            
            # Add value labels
            for i, (bar, sr) in enumerate(zip(bars, sharpe_ratios)):
                ax1.text(bar.get_width() + 0.01, bar.get_y() + bar.get_height()/2, 
                        f'{sr:.2f}', va='center', ha='left')
            
            ax1.set_yticks(y_pos)
            ax1.set_yticklabels([f'Window {w}' for w in windows])
            ax1.set_xlabel('Sharpe Ratio')
            ax1.set_title('Walk-Forward Sharpe Ratios by Window')
            ax1.axvline(x=0, color='black', linestyle='--', alpha=0.5)
            ax1.grid(True, alpha=0.3)
            
            # Add legend
            legend_elements = [plt.Rectangle((0,0),1,1, color=color, alpha=0.7, label=regime) 
                             for regime, color in colors.items()]
            ax1.legend(handles=legend_elements, loc='lower right')
            
            # Plot max drawdowns
            max_dds = results_df['max_drawdown'].values
            bars2 = ax2.barh(y_pos, max_dds, color=regime_colors, alpha=0.7)
            
            # Add value labels
            for i, (bar, dd) in enumerate(zip(bars2, max_dds)):
                ax2.text(bar.get_width() - 0.01, bar.get_y() + bar.get_height()/2, 
                        f'{dd:.1%}', va='center', ha='right')
            
            ax2.set_yticks(y_pos)
            ax2.set_yticklabels([f'Window {w}' for w in windows])
            ax2.set_xlabel('Max Drawdown')
            ax2.set_title('Walk-Forward Max Drawdowns by Window')
            ax2.grid(True, alpha=0.3)
            
            plt.tight_layout()
            
            if save_path:
                plt.savefig(save_path, dpi=300, bbox_inches='tight')
                logger.info(f"Forest plot saved to {save_path}")
            
            plt.show()
            
        except Exception as e:
            logger.error(f"Forest plot creation failed: {e}")
    
    def generate_summary_report(self, results_df: pd.DataFrame) -> Dict:
        """Generate comprehensive summary report."""
        try:
            if results_df.empty:
                return {}
            
            # Overall statistics
            overall_stats = {
                'total_windows': len(results_df),
                'avg_sharpe': results_df['sharpe_ratio'].mean(),
                'median_sharpe': results_df['sharpe_ratio'].median(),
                'std_sharpe': results_df['sharpe_ratio'].std(),
                'min_sharpe': results_df['sharpe_ratio'].min(),
                'max_sharpe': results_df['sharpe_ratio'].max(),
                'avg_max_dd': results_df['max_drawdown'].mean(),
                'worst_dd': results_df['max_drawdown'].min(),
                'avg_return': results_df['total_return'].mean(),
                'hit_rate': results_df['hit_rate'].mean(),
                'avg_turnover': results_df['turnover'].mean()
            }
            
            # Regime breakdown
            regime_stats = {}
            for regime in results_df['regime'].unique():
                regime_data = results_df[results_df['regime'] == regime]
                regime_stats[regime] = {
                    'count': len(regime_data),
                    'avg_sharpe': regime_data['sharpe_ratio'].mean(),
                    'avg_return': regime_data['total_return'].mean(),
                    'avg_max_dd': regime_data['max_drawdown'].mean(),
                    'hit_rate': regime_data['hit_rate'].mean()
                }
            
            # Stability metrics
            stability_metrics = {
                'sharpe_stability': 1 - (results_df['sharpe_ratio'].std() / abs(results_df['sharpe_ratio'].mean())) if results_df['sharpe_ratio'].mean() != 0 else 0,
                'positive_windows': (results_df['sharpe_ratio'] > 0).sum(),
                'positive_pct': (results_df['sharpe_ratio'] > 0).mean(),
                'consistent_performance': (results_df['sharpe_ratio'] > 0.5).sum(),
                'consistent_pct': (results_df['sharpe_ratio'] > 0.5).mean()
            }
            
            summary = {
                'overall_stats': overall_stats,
                'regime_stats': regime_stats,
                'stability_metrics': stability_metrics,
                'recommendations': self._generate_recommendations(results_df)
            }
            
            return summary
            
        except Exception as e:
            logger.error(f"Summary report generation failed: {e}")
            return {}
    
    def _generate_recommendations(self, results_df: pd.DataFrame) -> List[str]:
        """Generate recommendations based on results."""
        recommendations = []
        
        try:
            # Check Sharpe stability
            sharpe_std = results_df['sharpe_ratio'].std()
            sharpe_mean = results_df['sharpe_ratio'].mean()
            
            if sharpe_std / abs(sharpe_mean) > 0.5:
                recommendations.append("High Sharpe volatility - consider regime-aware adjustments")
            
            # Check regime performance
            regime_performance = results_df.groupby('regime')['sharpe_ratio'].mean()
            worst_regime = regime_performance.idxmin()
            if regime_performance[worst_regime] < 0:
                recommendations.append(f"Poor performance in {worst_regime} regime - add regime filters")
            
            # Check drawdown consistency
            max_dd_std = results_df['max_drawdown'].std()
            if max_dd_std > 0.1:
                recommendations.append("High drawdown variability - improve risk management")
            
            # Check hit rate consistency
            hit_rate_std = results_df['hit_rate'].std()
            if hit_rate_std > 0.2:
                recommendations.append("Inconsistent hit rates - review signal quality")
            
            # Check turnover
            avg_turnover = results_df['turnover'].mean()
            if avg_turnover > 2.0:
                recommendations.append("High turnover - consider longer holding periods")
            
        except Exception as e:
            logger.error(f"Recommendation generation failed: {e}")
        
        return recommendations

def run_walk_forward_experiment(config: Dict, 
                               start_date: str = "2024-01-01",
                               end_date: str = "2025-12-31",
                               window_months: int = 3,
                               step_months: int = 1) -> Dict:
    """
    Run comprehensive walk-forward experiment.
    
    Args:
        config: Base configuration
        start_date: Start date for testing
        end_date: End date for testing
        window_months: Window size in months
        step_months: Step size in months
        
    Returns:
        Dictionary with results and analysis
    """
    logger.info("Starting walk-forward experiment...")
    
    # Initialize experiment
    experiment = WalkForwardExperiment(config)
    
    # Run rolling windows
    results_df = experiment.run_rolling_windows(
        start_date=start_date,
        end_date=end_date,
        window_months=window_months,
        step_months=step_months
    )
    
    if results_df.empty:
        logger.error("No successful window tests")
        return {}
    
    # Create forest plot
    experiment.create_forest_plot(results_df, save_path="results/walk_forward_forest_plot.png")
    
    # Generate summary report
    summary = experiment.generate_summary_report(results_df)
    
    # Save results
    results_df.to_csv("results/walk_forward_results.csv", index=False)
    
    logger.info("Walk-forward experiment completed")
    
    return {
        'results_df': results_df,
        'summary': summary,
        'experiment': experiment
    }

if __name__ == "__main__":
    # Example usage
    base_config = {
        'cost_bps': 5.0,
        'vol_target_annual': 0.12,
        'vol_lookback_days': 30,
        'top_k': 10,
        'weighting': 'ew_passers',
        'rank_buffer': 0
    }
    
    results = run_walk_forward_experiment(base_config)
    print("Walk-forward experiment completed!")

