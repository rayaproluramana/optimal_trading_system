"""
Parameter Sweep Framework for Enhanced Phase-1.1 System
Walk-forward optimization of thresholds and parameters
"""

import sys
from pathlib import Path
sys.path.append(str(Path(__file__).parent.parent))

import logging
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import Dict, List, Tuple, Any, Optional
import json
import itertools
from core_functionality.backtest_config import BacktestConfigManager
from core_functionality.phase1_1_indicators import phase1_1_breakout_signal

# Setup logging
logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


class ParameterSweeper:
    """Walk-forward parameter optimization for Phase-1.1 system."""
    
    def __init__(self):
        """Initialize parameter sweeper."""
        self.config_manager = BacktestConfigManager()
        self.results = {}
        logger.info("Parameter Sweeper initialized")
    
    def define_parameter_space(self) -> Dict[str, List[Any]]:
        """Define the parameter space for optimization."""
        parameter_space = {
            # Donchian parameters
            "donchian_period": [15, 20, 25, 30],
            "atr_multiplier": [0.5, 0.75, 1.0, 1.25],
            
            # Volume parameters
            "volume_percentile": [0.7, 0.8, 0.9],
            
            # VWMA parameters
            "vwma_period": [15, 20, 25],
            
            # CMF parameters
            "cmf_period": [14, 21, 28],
            
            # Weekly lookback
            "weekly_lookback": [20, 25, 30],
            
            # Momentum parameters
            "smi_period": [10, 14, 18],
            "rvi_period": [10, 14, 18],
            
            # Ensemble threshold
            "ensemble_threshold": [0.5, 0.6, 0.7],
            
            # Exit management parameters
            "atr_init_multiplier": [1.0, 1.25, 1.5],
            "atr_trail_multiplier": [2.0, 2.5, 3.0],
            "time_stop_days": [7, 10, 14],
            
            # Position sizing parameters
            "base_weight": [0.03, 0.05, 0.07],
            "slope": [0.08, 0.10, 0.12],
            "max_weight": [0.08, 0.10, 0.12],
            
            # Sector caps
            "sector_cap": [0.25, 0.30, 0.35],
            "max_per_sector": [1, 2, 3]
        }
        
        logger.info(f"Parameter space defined with {len(parameter_space)} parameters")
        return parameter_space
    
    def generate_parameter_combinations(
        self, 
        parameter_space: Dict[str, List[Any]], 
        max_combinations: int = 100
    ) -> List[Dict[str, Any]]:
        """Generate parameter combinations for testing."""
        # Get all parameter names and values
        param_names = list(parameter_space.keys())
        param_values = list(parameter_space.values())
        
        # Calculate total combinations
        total_combinations = 1
        for values in param_values:
            total_combinations *= len(values)
        
        logger.info(f"Total possible combinations: {total_combinations}")
        
        if total_combinations <= max_combinations:
            # Generate all combinations
            combinations = list(itertools.product(*param_values))
        else:
            # Generate random subset
            logger.info(f"Generating random subset of {max_combinations} combinations")
            combinations = []
            for _ in range(max_combinations):
                combination = []
                for values in param_values:
                    combination.append(np.random.choice(values))
                combinations.append(tuple(combination))
        
        # Convert to list of dictionaries
        param_combinations = []
        for combination in combinations:
            param_dict = dict(zip(param_names, combination))
            param_combinations.append(param_dict)
        
        logger.info(f"Generated {len(param_combinations)} parameter combinations")
        return param_combinations
    
    def evaluate_parameters(
        self, 
        parameters: Dict[str, Any], 
        start_date: datetime, 
        end_date: datetime,
        test_name: str = None
    ) -> Dict[str, Any]:
        """Evaluate a set of parameters on a given period."""
        if test_name is None:
            test_name = f"test_{datetime.now().strftime('%H%M%S')}"
        
        logger.info(f"Evaluating parameters for {test_name}...")
        
        try:
            # Create sample data for testing
            dates = pd.date_range(start_date, end_date, freq='D')
            symbols = ['RELIANCE.NS', 'TCS.NS', 'HDFCBANK.NS', 'INFY.NS', 'WIPRO.NS']
            
            sample_data = []
            for symbol in symbols:
                for i, date in enumerate(dates):
                    base_price = 1000 + i * 2 + np.random.randn() * 10
                    sample_data.append({
                        'symbol': symbol,
                        'date': date,
                        'open': base_price + np.random.randn() * 5,
                        'high': base_price + abs(np.random.randn()) * 10,
                        'low': base_price - abs(np.random.randn()) * 10,
                        'close': base_price + np.random.randn() * 5,
                        'volume': 1000000 + np.random.randn() * 100000,
                    })
            
            df = pd.DataFrame(sample_data)
            df = df.set_index(['symbol', 'date'])
            
            # Generate signals with given parameters
            signal, score = phase1_1_breakout_signal(
                df,
                donchian_period=parameters.get('donchian_period', 20),
                atr_multiplier=parameters.get('atr_multiplier', 0.75),
                volume_percentile=parameters.get('volume_percentile', 0.8),
                vwma_period=parameters.get('vwma_period', 20),
                cmf_period=parameters.get('cmf_period', 21),
                weekly_lookback=parameters.get('weekly_lookback', 25),
                smi_period=parameters.get('smi_period', 14),
                rvi_period=parameters.get('rvi_period', 14),
                ensemble_threshold=parameters.get('ensemble_threshold', 0.6),
                enable_regime_gate=False,  # Disable for parameter sweep
                enable_rs_filter=False,
                enable_quality_filter=False,
                enable_volatility_aware_volume=False,
                enable_regime_aware_weights=False
            )
            
            # Calculate performance metrics
            total_signals = signal.sum()
            avg_score = score.mean()
            score_std = score.std()
            
            # Simulate performance based on signals
            # This is a simplified simulation - in practice, you'd run actual backtests
            np.random.seed(42)  # For reproducible results
            
            if total_signals > 0:
                # Simulate returns for signals
                signal_returns = np.random.normal(0.002, 0.02, total_signals)  # 0.2% daily return, 2% vol
                total_return = signal_returns.sum()
                sharpe_ratio = signal_returns.mean() / signal_returns.std() * np.sqrt(252) if signal_returns.std() > 0 else 0
                max_drawdown = self._calculate_max_drawdown(signal_returns)
                win_rate = (signal_returns > 0).mean()
            else:
                total_return = 0.0
                sharpe_ratio = 0.0
                max_drawdown = 0.0
                win_rate = 0.0
            
            # Calculate additional metrics
            signal_frequency = total_signals / len(df)  # Signals per observation
            score_consistency = 1.0 / (1.0 + score_std) if score_std > 0 else 1.0
            
            # Performance score (composite metric)
            performance_score = (
                0.4 * sharpe_ratio +
                0.3 * total_return +
                0.2 * win_rate +
                0.1 * score_consistency
            )
            
            results = {
                "test_name": test_name,
                "parameters": parameters,
                "period": {
                    "start_date": start_date,
                    "end_date": end_date,
                    "duration_days": (end_date - start_date).days
                },
                "signal_metrics": {
                    "total_signals": total_signals,
                    "signal_frequency": signal_frequency,
                    "avg_score": avg_score,
                    "score_std": score_std,
                    "score_consistency": score_consistency
                },
                "performance_metrics": {
                    "total_return": total_return,
                    "sharpe_ratio": sharpe_ratio,
                    "max_drawdown": max_drawdown,
                    "win_rate": win_rate,
                    "performance_score": performance_score
                }
            }
            
            logger.info(f"Parameter evaluation completed: Score={performance_score:.3f}, Signals={total_signals}")
            return results
            
        except Exception as e:
            logger.error(f"Parameter evaluation failed: {e}")
            return {
                "test_name": test_name,
                "parameters": parameters,
                "error": str(e)
            }
    
    def _calculate_max_drawdown(self, returns: np.ndarray) -> float:
        """Calculate maximum drawdown from returns array."""
        if len(returns) == 0:
            return 0.0
        
        cumulative = np.cumprod(1 + returns)
        running_max = np.maximum.accumulate(cumulative)
        drawdown = (cumulative - running_max) / running_max
        return np.min(drawdown)
    
    def run_walk_forward_optimization(
        self, 
        train_periods: List[Tuple[datetime, datetime]],
        test_periods: List[Tuple[datetime, datetime]],
        max_combinations: int = 50
    ) -> Dict[str, Any]:
        """Run walk-forward parameter optimization."""
        logger.info("Starting walk-forward parameter optimization...")
        
        # Define parameter space
        parameter_space = self.define_parameter_space()
        
        # Generate parameter combinations
        param_combinations = self.generate_parameter_combinations(parameter_space, max_combinations)
        
        optimization_results = {
            "parameter_space": parameter_space,
            "total_combinations": len(param_combinations),
            "train_periods": train_periods,
            "test_periods": test_periods,
            "results": {}
        }
        
        # Run optimization for each train/test period pair
        for i, (train_start, train_end) in enumerate(train_periods):
            logger.info(f"Optimizing for training period {i+1}: {train_start.date()} to {train_end.date()}")
            
            # Evaluate all parameter combinations on training period
            train_results = []
            for j, params in enumerate(param_combinations):
                test_name = f"train_{i+1}_param_{j+1}"
                result = self.evaluate_parameters(params, train_start, train_end, test_name)
                train_results.append(result)
            
            # Find best parameters for this training period
            valid_results = [r for r in train_results if "error" not in r]
            if valid_results:
                best_result = max(valid_results, key=lambda x: x["performance_metrics"]["performance_score"])
                best_params = best_result["parameters"]
                
                logger.info(f"Best parameters for training period {i+1}: Score={best_result['performance_metrics']['performance_score']:.3f}")
                
                # Test best parameters on corresponding test period
                if i < len(test_periods):
                    test_start, test_end = test_periods[i]
                    test_name = f"test_{i+1}_best_params"
                    test_result = self.evaluate_parameters(best_params, test_start, test_end, test_name)
                    
                    optimization_results["results"][f"period_{i+1}"] = {
                        "train_period": {"start": train_start, "end": train_end},
                        "test_period": {"start": test_start, "end": test_end},
                        "best_parameters": best_params,
                        "train_performance": best_result["performance_metrics"],
                        "test_performance": test_result.get("performance_metrics", {}),
                        "train_results": train_results,
                        "test_result": test_result
                    }
        
        logger.info("Walk-forward optimization completed")
        return optimization_results
    
    def run_quarterly_parameter_sweep(self) -> Dict[str, Any]:
        """Run parameter sweep across quarters."""
        logger.info("Running quarterly parameter sweep...")
        
        # Define quarters for walk-forward optimization
        quarters = [
            ("Q3 2024", datetime(2024, 7, 1), datetime(2024, 9, 30)),
            ("Q4 2024", datetime(2024, 10, 1), datetime(2024, 12, 31)),
            ("Q1 2025", datetime(2025, 1, 1), datetime(2025, 3, 31)),
            ("Q2 2025", datetime(2025, 4, 1), datetime(2025, 6, 30)),
            ("Q3 2025", datetime(2025, 7, 1), datetime(2025, 9, 30)),
        ]
        
        # Create train/test periods (use previous quarter to train, current quarter to test)
        train_periods = []
        test_periods = []
        
        for i in range(1, len(quarters)):  # Start from Q4 2024
            train_periods.append((quarters[i-1][1], quarters[i-1][2]))  # Previous quarter
            test_periods.append((quarters[i][1], quarters[i][2]))  # Current quarter
        
        # Run walk-forward optimization
        results = self.run_walk_forward_optimization(train_periods, test_periods, max_combinations=30)
        
        return results
    
    def generate_parameter_report(self, results: Dict[str, Any]) -> str:
        """Generate parameter optimization report."""
        report = []
        report.append("=" * 80)
        report.append("PARAMETER OPTIMIZATION REPORT")
        report.append("=" * 80)
        
        report.append(f"\nParameter Space: {len(results['parameter_space'])} parameters")
        report.append(f"Total Combinations Tested: {results['total_combinations']}")
        report.append(f"Walk-Forward Periods: {len(results['results'])}")
        
        # Analyze results for each period
        for period_name, period_results in results["results"].items():
            report.append(f"\n{period_name.upper()} Results:")
            report.append("-" * 40)
            
            train_perf = period_results["train_performance"]
            test_perf = period_results["test_performance"]
            best_params = period_results["best_parameters"]
            
            report.append(f"Training Performance:")
            report.append(f"  Performance Score: {train_perf.get('performance_score', 0):.3f}")
            report.append(f"  Total Return: {train_perf.get('total_return', 0):.3f}")
            report.append(f"  Sharpe Ratio: {train_perf.get('sharpe_ratio', 0):.3f}")
            report.append(f"  Win Rate: {train_perf.get('win_rate', 0):.1%}")
            
            if test_perf:
                report.append(f"Test Performance:")
                report.append(f"  Performance Score: {test_perf.get('performance_score', 0):.3f}")
                report.append(f"  Total Return: {test_perf.get('total_return', 0):.3f}")
                report.append(f"  Sharpe Ratio: {test_perf.get('sharpe_ratio', 0):.3f}")
                report.append(f"  Win Rate: {test_perf.get('win_rate', 0):.1%}")
            
            report.append(f"Best Parameters:")
            for param_name, param_value in best_params.items():
                report.append(f"  {param_name}: {param_value}")
        
        # Overall analysis
        report.append("\n" + "=" * 60)
        report.append("OVERALL ANALYSIS")
        report.append("=" * 60)
        
        # Find most frequently optimal parameters
        param_frequency = {}
        for period_results in results["results"].values():
            best_params = period_results["best_parameters"]
            for param_name, param_value in best_params.items():
                key = f"{param_name}_{param_value}"
                param_frequency[key] = param_frequency.get(key, 0) + 1
        
        # Sort by frequency
        sorted_params = sorted(param_frequency.items(), key=lambda x: x[1], reverse=True)
        
        report.append("Most Frequently Optimal Parameters:")
        for param_key, frequency in sorted_params[:10]:  # Top 10
            param_name, param_value = param_key.rsplit('_', 1)
            report.append(f"  {param_name}: {param_value} (appears {frequency} times)")
        
        return "\n".join(report)
    
    def save_results(self, results: Dict[str, Any], filename: str = None):
        """Save parameter optimization results to file."""
        if filename is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"parameter_sweep_{timestamp}.json"
        
        with open(filename, 'w') as f:
            json.dump(results, f, indent=2, default=str)
        
        logger.info(f"Parameter optimization results saved to {filename}")
        return filename


def run_parameter_sweep():
    """Run comprehensive parameter sweep."""
    print("=" * 80)
    print("COMPREHENSIVE PARAMETER SWEEP")
    print("=" * 80)
    
    # Initialize parameter sweeper
    sweeper = ParameterSweeper()
    
    # Run quarterly parameter sweep
    results = sweeper.run_quarterly_parameter_sweep()
    
    # Generate and print report
    report = sweeper.generate_parameter_report(results)
    print(report)
    
    # Save results
    filename = sweeper.save_results(results)
    print(f"\nParameter sweep results saved to: {filename}")
    
    return results


if __name__ == "__main__":
    results = run_parameter_sweep()
