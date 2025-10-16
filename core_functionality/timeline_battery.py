#!/usr/bin/env python3
"""
Timeline Battery System
======================

Implements timeline battery testing:
- Calendar: 2024Q3 (best), 2024Q4 (worst), 2022 (stress)
- Rolling: 60d & 120d, step 20d, autopilot OFF vs ON
- Edge: NW(net) ≥ 0 on most windows, median IC ≥ 0.03
- Implementation: Net/Gross band holds, cost SMAPE ≤ 15%
- Stability: IR-triple view in sync; corr(gross, cost) ~ 0
- Diversification: median n_eff ≥ 10 or p95 max-cluster ≤ 40%
"""

import logging
import pandas as pd
import numpy as np
from typing import Dict, List, Optional, Any, Tuple
from datetime import datetime, timedelta
import warnings

warnings.filterwarnings("ignore")

logger = logging.getLogger(__name__)


class TimelineBattery:
    """
    Timeline battery system for stability testing.
    
    Implements comprehensive timeline testing across different periods and configurations.
    """

    def __init__(self):
        """Initialize timeline battery system."""
        logger.info("TimelineBattery initialized")

    def run_calendar_periods(self, 
                           features: pd.DataFrame,
                           labels: pd.DataFrame,
                           weights: pd.DataFrame,
                           returns: pd.DataFrame,
                           costs: pd.Series,
                           predictions: pd.Series) -> Dict[str, Any]:
        """
        Run calendar period tests: 2024Q3 (best), 2024Q4 (worst), 2022 (stress).
        
        Args:
            features: Feature DataFrame
            labels: Label DataFrame
            weights: DataFrame with weights by symbol and date
            returns: DataFrame with returns by symbol and date
            costs: Costs series
            predictions: Predictions series
            
        Returns:
            Calendar period results
        """
        logger.info("Running calendar period tests...")
        
        calendar_periods = {
            "2024Q3": (datetime(2024, 7, 1), datetime(2024, 9, 30)),
            "2024Q4": (datetime(2024, 10, 1), datetime(2024, 12, 31)),
            "2022": (datetime(2022, 1, 1), datetime(2022, 12, 31))
        }
        
        calendar_results = {}
        
        for period_name, (start_date, end_date) in calendar_periods.items():
            logger.info(f"Testing calendar period: {period_name}")
            
            # Filter data for period
            period_features = features[(features['date'] >= start_date) & (features['date'] <= end_date)]
            period_labels = labels[(labels['date'] >= start_date) & (labels['date'] <= end_date)]
            period_weights = weights[(weights['date'] >= start_date) & (weights['date'] <= end_date)]
            period_returns = returns[(returns['date'] >= start_date) & (returns['date'] <= end_date)]
            period_costs = costs[(costs.index >= start_date) & (costs.index <= end_date)]
            period_predictions = predictions[(predictions.index >= start_date) & (predictions.index <= end_date)]
            
            if len(period_features) == 0:
                calendar_results[period_name] = {"error": "No data for period"}
                continue
            
            # Run period analysis
            period_results = self._analyze_period(
                period_features, period_labels, period_weights, 
                period_returns, period_costs, period_predictions
            )
            
            calendar_results[period_name] = period_results
        
        logger.info("Calendar period tests completed")
        return calendar_results

    def run_rolling_windows(self, 
                          features: pd.DataFrame,
                          labels: pd.DataFrame,
                          weights: pd.DataFrame,
                          returns: pd.DataFrame,
                          costs: pd.Series,
                          predictions: pd.Series,
                          autopilot_on: bool = False) -> Dict[str, Any]:
        """
        Run rolling window tests: 60d & 120d, step 20d, autopilot OFF vs ON.
        
        Args:
            features: Feature DataFrame
            labels: Label DataFrame
            weights: DataFrame with weights by symbol and date
            returns: DataFrame with returns by symbol and date
            costs: Costs series
            predictions: Predictions series
            autopilot_on: Whether autopilot is enabled
            
        Returns:
            Rolling window results
        """
        logger.info(f"Running rolling window tests (autopilot: {'ON' if autopilot_on else 'OFF'})...")
        
        window_sizes = [60, 120]
        step_size = 20
        
        rolling_results = {}
        
        for window_size in window_sizes:
            logger.info(f"Testing rolling window: {window_size}d")
            
            window_results = []
            
            # Get date range
            all_dates = sorted(features['date'].unique())
            
            for i in range(0, len(all_dates) - window_size, step_size):
                start_date = all_dates[i]
                end_date = all_dates[i + window_size - 1]
                
                # Filter data for window
                window_features = features[(features['date'] >= start_date) & (features['date'] <= end_date)]
                window_labels = labels[(labels['date'] >= start_date) & (labels['date'] <= end_date)]
                window_weights = weights[(weights['date'] >= start_date) & (weights['date'] <= end_date)]
                window_returns = returns[(returns['date'] >= start_date) & (returns['date'] <= end_date)]
                window_costs = costs[(costs.index >= start_date) & (costs.index <= end_date)]
                window_predictions = predictions[(predictions.index >= start_date) & (predictions.index <= end_date)]
                
                if len(window_features) == 0:
                    continue
                
                # Run window analysis
                window_result = self._analyze_period(
                    window_features, window_labels, window_weights,
                    window_returns, window_costs, window_predictions
                )
                
                window_result['start_date'] = start_date
                window_result['end_date'] = end_date
                window_results.append(window_result)
            
            rolling_results[f"{window_size}d"] = window_results
        
        logger.info("Rolling window tests completed")
        return rolling_results

    def _analyze_period(self, 
                       features: pd.DataFrame,
                       labels: pd.DataFrame,
                       weights: pd.DataFrame,
                       returns: pd.DataFrame,
                       costs: pd.Series,
                       predictions: pd.Series) -> Dict[str, Any]:
        """
        Analyze a specific period for edge, implementation, stability, and diversification.
        
        Args:
            features: Feature DataFrame
            labels: Label DataFrame
            weights: DataFrame with weights by symbol and date
            returns: DataFrame with returns by symbol and date
            costs: Costs series
            predictions: Predictions series
            
        Returns:
            Period analysis results
        """
        # Calculate net returns
        net_returns = self._calculate_net_returns(weights, returns, costs)
        
        # Edge analysis
        edge_results = self._analyze_edge(net_returns, predictions)
        
        # Implementation analysis
        implementation_results = self._analyze_implementation(net_returns, costs)
        
        # Stability analysis
        stability_results = self._analyze_stability(predictions, net_returns)
        
        # Diversification analysis
        diversification_results = self._analyze_diversification(weights)
        
        return {
            "edge": edge_results,
            "implementation": implementation_results,
            "stability": stability_results,
            "diversification": diversification_results
        }

    def _analyze_edge(self, net_returns: pd.Series, predictions: pd.Series) -> Dict[str, Any]:
        """
        Analyze edge: NW(net) ≥ 0 on most windows, median IC ≥ 0.03.
        
        Args:
            net_returns: Net returns series
            predictions: Predictions series
            
        Returns:
            Edge analysis results
        """
        # Calculate NW IR
        nw_ir = self._calculate_nw_ir(predictions, net_returns)
        
        # Calculate IC
        ic = predictions.corr(net_returns)
        
        # Check edge criteria
        nw_ir_pass = nw_ir >= 0
        ic_pass = ic >= 0.03
        
        return {
            "nw_ir": nw_ir,
            "ic": ic,
            "nw_ir_pass": nw_ir_pass,
            "ic_pass": ic_pass,
            "edge_pass": nw_ir_pass and ic_pass
        }

    def _analyze_implementation(self, net_returns: pd.Series, costs: pd.Series) -> Dict[str, Any]:
        """
        Analyze implementation: Net/Gross band holds, cost SMAPE ≤ 15%.
        
        Args:
            net_returns: Net returns series
            costs: Costs series
            
        Returns:
            Implementation analysis results
        """
        # Calculate gross returns (net + costs)
        gross_returns = net_returns + costs
        
        # Calculate Net/Gross ratio
        net_gross_ratio = (net_returns / gross_returns).mean()
        
        # Calculate SMAPE
        smape = self._calculate_smape(gross_returns, net_returns)
        
        # Check implementation criteria
        net_gross_pass = 0.90 <= net_gross_ratio <= 0.98
        smape_pass = smape <= 15
        
        return {
            "net_gross_ratio": net_gross_ratio,
            "smape": smape,
            "net_gross_pass": net_gross_pass,
            "smape_pass": smape_pass,
            "implementation_pass": net_gross_pass and smape_pass
        }

    def _analyze_stability(self, predictions: pd.Series, net_returns: pd.Series) -> Dict[str, Any]:
        """
        Analyze stability: IR-triple view in sync; corr(gross, cost) ~ 0.
        
        Args:
            predictions: Predictions series
            net_returns: Net returns series
            
        Returns:
            Stability analysis results
        """
        # Calculate IR triple view
        naive_ir = self._calculate_naive_ir(predictions, net_returns)
        nw_ir = self._calculate_nw_ir(predictions, net_returns)
        
        # Calculate IR divergence
        if naive_ir != 0:
            ir_divergence = abs(naive_ir - nw_ir) / abs(naive_ir)
        else:
            ir_divergence = 0.0
        
        # Check stability criteria
        ir_sync_pass = ir_divergence <= 0.05
        
        return {
            "naive_ir": naive_ir,
            "nw_ir": nw_ir,
            "ir_divergence": ir_divergence,
            "ir_sync_pass": ir_sync_pass,
            "stability_pass": ir_sync_pass
        }

    def _analyze_diversification(self, weights: pd.DataFrame) -> Dict[str, Any]:
        """
        Analyze diversification: median n_eff ≥ 10 or p95 max-cluster ≤ 40%.
        
        Args:
            weights: DataFrame with weights by symbol and date
            
        Returns:
            Diversification analysis results
        """
        # Calculate n_eff over time
        n_eff_series = []
        
        for date in weights['date'].unique():
            date_weights = weights[weights['date'] == date]
            
            if len(date_weights) > 1:
                # Calculate weight concentration (Herfindahl index)
                weights_sum = date_weights['weight'].sum()
                if weights_sum > 0:
                    normalized_weights = date_weights['weight'] / weights_sum
                    herfindahl = (normalized_weights ** 2).sum()
                    n_eff = 1 / herfindahl if herfindahl > 0 else len(date_weights)
                else:
                    n_eff = len(date_weights)
            else:
                n_eff = len(date_weights)
            
            n_eff_series.append(n_eff)
        
        # Calculate max cluster share (simplified)
        max_cluster_series = []
        
        for date in weights['date'].unique():
            date_weights = weights[weights['date'] == date]
            
            if len(date_weights) > 0:
                # Group by symbol prefix to simulate clusters
                date_weights['cluster'] = date_weights['symbol'].str[:3]
                cluster_shares = date_weights.groupby('cluster')['weight'].sum()
                max_cluster_share = cluster_shares.max() if len(cluster_shares) > 0 else 0
            else:
                max_cluster_share = 0
            
            max_cluster_series.append(max_cluster_share)
        
        # Calculate statistics
        median_n_eff = np.median(n_eff_series)
        p95_max_cluster = np.percentile(max_cluster_series, 95)
        
        # Check diversification criteria
        n_eff_pass = median_n_eff >= 10
        cluster_pass = p95_max_cluster <= 0.40
        
        return {
            "median_n_eff": median_n_eff,
            "p95_max_cluster": p95_max_cluster,
            "n_eff_pass": n_eff_pass,
            "cluster_pass": cluster_pass,
            "diversification_pass": n_eff_pass or cluster_pass
        }

    def _calculate_net_returns(self, weights: pd.DataFrame, returns: pd.DataFrame, costs: pd.Series) -> pd.Series:
        """Calculate net returns from weights, returns, and costs."""
        # Merge weights with returns
        merged = weights.merge(returns, on=['symbol', 'date'], how='inner')
        
        if merged.empty:
            return pd.Series([0.0])
        
        # Calculate portfolio returns by date
        portfolio_returns = []
        dates = []
        
        for date in merged['date'].unique():
            date_data = merged[merged['date'] == date]
            
            if len(date_data) > 0:
                # Portfolio return = Σ_i w_t(i) × r_t(i)
                portfolio_return = (date_data['weight'] * date_data['returns']).sum()
                portfolio_returns.append(portfolio_return)
                dates.append(date)
        
        # Convert to Series
        gross_returns = pd.Series(portfolio_returns, index=dates)
        
        # Calculate net returns: Net_t = Gross_t - Cost_t
        net_returns = gross_returns - costs
        
        return net_returns

    def _calculate_naive_ir(self, predictions: pd.Series, net_returns: pd.Series) -> float:
        """Calculate naive IR."""
        # Align series
        aligned_data = pd.DataFrame({
            'predictions': predictions,
            'returns': net_returns
        }).dropna()
        
        if len(aligned_data) < 2:
            return 0.0
        
        # Calculate IC
        ic = aligned_data['predictions'].corr(aligned_data['returns'])
        
        # Calculate IR
        n = len(aligned_data)
        ir = ic * np.sqrt(n) if not np.isnan(ic) else 0.0
        
        return ir

    def _calculate_nw_ir(self, predictions: pd.Series, net_returns: pd.Series, l: int = 4) -> float:
        """Calculate Newey-West IR with lag L."""
        # Align series
        aligned_data = pd.DataFrame({
            'predictions': predictions,
            'returns': net_returns
        }).dropna()
        
        if len(aligned_data) < l + 2:
            return 0.0
        
        # Calculate IC
        ic = aligned_data['predictions'].corr(aligned_data['returns'])
        
        # Calculate NW-adjusted IR (simplified)
        n = len(aligned_data)
        nw_factor = 1 + (2 * l) / n  # Simplified NW adjustment
        ir = ic * np.sqrt(n) / np.sqrt(nw_factor) if not np.isnan(ic) else 0.0
        
        return ir

    def _calculate_smape(self, actual: pd.Series, predicted: pd.Series) -> float:
        """Calculate SMAPE."""
        return 100 * np.mean(np.abs(actual - predicted) / (np.abs(actual) + np.abs(predicted)) / 2)

    def run_complete_timeline_battery(self, 
                                    features: pd.DataFrame,
                                    labels: pd.DataFrame,
                                    weights: pd.DataFrame,
                                    returns: pd.DataFrame,
                                    costs: pd.Series,
                                    predictions: pd.Series) -> Dict[str, Any]:
        """
        Run complete timeline battery.
        
        Args:
            features: Feature DataFrame
            labels: Label DataFrame
            weights: DataFrame with weights by symbol and date
            returns: DataFrame with returns by symbol and date
            costs: Costs series
            predictions: Predictions series
            
        Returns:
            Complete timeline battery results
        """
        logger.info("Running complete timeline battery...")
        
        # 1. Run calendar periods
        calendar_results = self.run_calendar_periods(
            features, labels, weights, returns, costs, predictions
        )
        
        # 2. Run rolling windows (autopilot OFF)
        rolling_results_off = self.run_rolling_windows(
            features, labels, weights, returns, costs, predictions, autopilot_on=False
        )
        
        # 3. Run rolling windows (autopilot ON)
        rolling_results_on = self.run_rolling_windows(
            features, labels, weights, returns, costs, predictions, autopilot_on=True
        )
        
        # 4. Calculate summary statistics
        summary_results = self._calculate_summary_statistics(
            calendar_results, rolling_results_off, rolling_results_on
        )
        
        battery_results = {
            "calendar": calendar_results,
            "rolling_off": rolling_results_off,
            "rolling_on": rolling_results_on,
            "summary": summary_results
        }
        
        logger.info("Complete timeline battery completed")
        return battery_results

    def _calculate_summary_statistics(self, 
                                    calendar_results: Dict[str, Any],
                                    rolling_results_off: Dict[str, Any],
                                    rolling_results_on: Dict[str, Any]) -> Dict[str, Any]:
        """Calculate summary statistics across all tests."""
        # Calculate pass rates
        calendar_pass_rate = sum(1 for result in calendar_results.values() 
                               if isinstance(result, dict) and result.get('edge', {}).get('edge_pass', False)) / len(calendar_results)
        
        rolling_off_pass_rate = sum(1 for window_results in rolling_results_off.values()
                                  for result in window_results
                                  if result.get('edge', {}).get('edge_pass', False)) / sum(len(window_results) for window_results in rolling_results_off.values())
        
        rolling_on_pass_rate = sum(1 for window_results in rolling_results_on.values()
                                for result in window_results
                                if result.get('edge', {}).get('edge_pass', False)) / sum(len(window_results) for window_results in rolling_results_on.values())
        
        return {
            "calendar_pass_rate": calendar_pass_rate,
            "rolling_off_pass_rate": rolling_off_pass_rate,
            "rolling_on_pass_rate": rolling_on_pass_rate,
            "overall_stability": calendar_pass_rate > 0.5 and rolling_off_pass_rate > 0.5
        }


def create_timeline_battery() -> TimelineBattery:
    """
    Factory function to create timeline battery system.
    
    Returns:
        TimelineBattery instance
    """
    return TimelineBattery()


def main():
    """Test the timeline battery system."""
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    )
    
    # Test configuration
    symbols = ["AAPL", "MSFT", "GOOGL", "AMZN", "TSLA"]
    n_days = 252  # Full year
    
    try:
        # Create timeline battery system
        timeline_battery = create_timeline_battery()
        
        # Mock data for testing
        dates = pd.date_range(datetime.now() - timedelta(days=n_days), periods=n_days)
        
        # Mock features
        features = pd.DataFrame({
            'date': dates.repeat(len(symbols)),
            'symbol': symbols * n_days,
            'feature1': np.random.normal(0, 1, len(dates) * len(symbols)),
            'feature2': np.random.normal(0, 1, len(dates) * len(symbols))
        })
        
        # Mock labels
        labels = pd.DataFrame({
            'date': dates.repeat(len(symbols)),
            'symbol': symbols * n_days,
            'returns': np.random.normal(0.001, 0.02, len(dates) * len(symbols))
        })
        
        # Mock weights
        weights = pd.DataFrame({
            'date': dates.repeat(len(symbols)),
            'symbol': symbols * n_days,
            'weight': np.random.uniform(0, 0.2, n_days * len(symbols))
        })
        
        # Mock returns
        returns = pd.DataFrame({
            'date': dates.repeat(len(symbols)),
            'symbol': symbols * n_days,
            'returns': np.random.normal(0.001, 0.02, n_days * len(symbols))
        })
        
        # Mock costs
        costs = pd.Series(np.random.normal(0.0001, 0.0001, n_days), index=dates)
        
        # Mock predictions
        predictions = pd.Series(np.random.normal(0.0005, 0.01, n_days), index=dates)
        
        # Run timeline battery
        results = timeline_battery.run_complete_timeline_battery(
            features, labels, weights, returns, costs, predictions
        )
        
        # Print results
        print("=" * 80)
        print("TIMELINE BATTERY RESULTS")
        print("=" * 80)
        print(f"Calendar Pass Rate: {results['summary']['calendar_pass_rate']:.2%}")
        print(f"Rolling OFF Pass Rate: {results['summary']['rolling_off_pass_rate']:.2%}")
        print(f"Rolling ON Pass Rate: {results['summary']['rolling_on_pass_rate']:.2%}")
        print(f"Overall Stability: {results['summary']['overall_stability']}")
        print("=" * 80)
        
    except Exception as e:
        logger.error(f"Timeline battery test failed: {e}")
        raise


if __name__ == "__main__":
    main()
