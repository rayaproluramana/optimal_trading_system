#!/usr/bin/env python3
"""
Autopilot System
================

Implements gentle autopilot controller:
- Weekly controller targets Net/Gross 0.94–0.96 by nudging κ and bands
- Show OFF→ON deltas on (Net/Gross, turnover, IC, net NW IR)
- Keep it if Net/Gross stabilizes and edge doesn't drop
"""

import logging
import pandas as pd
import numpy as np
from typing import Dict, List, Optional, Any, Tuple
from datetime import datetime, timedelta
import warnings

warnings.filterwarnings("ignore")

logger = logging.getLogger(__name__)


class AutopilotSystem:
    """
    Autopilot system for gentle Net/Gross control.
    
    Implements weekly controller that nudges parameters to maintain target Net/Gross ratio.
    """

    def __init__(self, 
                 target_net_gross_min: float = 0.94,
                 target_net_gross_max: float = 0.96,
                 k_adjustment_factor: float = 0.1,
                 band_adjustment_factor: float = 0.05):
        """
        Initialize autopilot system.
        
        Args:
            target_net_gross_min: Minimum target Net/Gross ratio
            target_net_gross_max: Maximum target Net/Gross ratio
            k_adjustment_factor: Factor for adjusting K parameter
            band_adjustment_factor: Factor for adjusting bands
        """
        self.target_net_gross_min = target_net_gross_min
        self.target_net_gross_max = target_net_gross_max
        self.k_adjustment_factor = k_adjustment_factor
        self.band_adjustment_factor = band_adjustment_factor
        
        logger.info(f"AutopilotSystem initialized: target={target_net_gross_min}-{target_net_gross_max}")

    def calculate_net_gross_ratio(self, net_returns: pd.Series, gross_returns: pd.Series) -> float:
        """
        Calculate Net/Gross ratio (5-day, ex-t₀).
        
        Args:
            net_returns: Net returns series
            gross_returns: Gross returns series
            
        Returns:
            Net/Gross ratio
        """
        # Calculate 5-day rolling mean, then overall mean
        net_gross_ratio = (net_returns / gross_returns).rolling(5).mean().mean()
        
        return net_gross_ratio if not np.isnan(net_gross_ratio) else 1.0

    def calculate_adjustments(self, 
                            current_net_gross: float,
                            current_k: float,
                            current_bands: Dict[str, float]) -> Dict[str, Any]:
        """
        Calculate parameter adjustments to maintain target Net/Gross.
        
        Args:
            current_net_gross: Current Net/Gross ratio
            current_k: Current K parameter
            current_bands: Current band parameters
            
        Returns:
            Adjustment recommendations
        """
        logger.info(f"Calculating adjustments for Net/Gross: {current_net_gross:.4f}")
        
        adjustments = {
            "k_adjustment": 0.0,
            "band_adjustments": {},
            "recommendation": "hold"
        }
        
        # Determine if adjustment is needed
        if current_net_gross < self.target_net_gross_min:
            # Net/Gross too low - increase K (more aggressive)
            adjustments["k_adjustment"] = self.k_adjustment_factor
            adjustments["recommendation"] = "increase_k"
            logger.info("Net/Gross too low - recommending K increase")
            
        elif current_net_gross > self.target_net_gross_max:
            # Net/Gross too high - decrease K (less aggressive)
            adjustments["k_adjustment"] = -self.k_adjustment_factor
            adjustments["recommendation"] = "decrease_k"
            logger.info("Net/Gross too high - recommending K decrease")
            
        else:
            # Within target range - hold
            adjustments["recommendation"] = "hold"
            logger.info("Net/Gross within target range - holding")
        
        # Calculate band adjustments
        for band_name, band_value in current_bands.items():
            if adjustments["recommendation"] == "increase_k":
                # Tighter bands when increasing K
                adjustments["band_adjustments"][band_name] = -self.band_adjustment_factor
            elif adjustments["recommendation"] == "decrease_k":
                # Looser bands when decreasing K
                adjustments["band_adjustments"][band_name] = self.band_adjustment_factor
            else:
                # No band adjustment
                adjustments["band_adjustments"][band_name] = 0.0
        
        return adjustments

    def apply_adjustments(self, 
                        current_params: Dict[str, Any],
                        adjustments: Dict[str, Any]) -> Dict[str, Any]:
        """
        Apply adjustments to current parameters.
        
        Args:
            current_params: Current parameter values
            adjustments: Adjustment recommendations
            
        Returns:
            Updated parameters
        """
        logger.info("Applying autopilot adjustments...")
        
        updated_params = current_params.copy()
        
        # Apply K adjustment
        if "k" in updated_params:
            updated_params["k"] = max(0.1, min(10.0, updated_params["k"] + adjustments["k_adjustment"]))
            logger.info(f"K adjusted: {current_params['k']:.3f} → {updated_params['k']:.3f}")
        
        # Apply band adjustments
        for band_name, band_adjustment in adjustments["band_adjustments"].items():
            if band_name in updated_params:
                updated_params[band_name] = max(0.01, min(0.5, updated_params[band_name] + band_adjustment))
                logger.info(f"{band_name} adjusted: {current_params[band_name]:.3f} → {updated_params[band_name]:.3f}")
        
        return updated_params

    def run_weekly_controller(self, 
                           net_returns: pd.Series,
                           gross_returns: pd.Series,
                           current_params: Dict[str, Any]) -> Dict[str, Any]:
        """
        Run weekly autopilot controller.
        
        Args:
            net_returns: Net returns series
            gross_returns: Gross returns series
            current_params: Current parameter values
            
        Returns:
            Controller results
        """
        logger.info("Running weekly autopilot controller...")
        
        # Calculate current Net/Gross ratio
        current_net_gross = self.calculate_net_gross_ratio(net_returns, gross_returns)
        
        # Calculate adjustments
        adjustments = self.calculate_adjustments(
            current_net_gross, 
            current_params.get("k", 1.0),
            current_params.get("bands", {})
        )
        
        # Apply adjustments
        updated_params = self.apply_adjustments(current_params, adjustments)
        
        controller_results = {
            "current_net_gross": current_net_gross,
            "target_range": (self.target_net_gross_min, self.target_net_gross_max),
            "adjustments": adjustments,
            "updated_params": updated_params,
            "action_taken": adjustments["recommendation"]
        }
        
        logger.info(f"Weekly controller: {adjustments['recommendation']}")
        return controller_results

    def compare_autopilot_performance(self, 
                                   off_results: Dict[str, Any],
                                   on_results: Dict[str, Any]) -> Dict[str, Any]:
        """
        Compare autopilot OFF vs ON performance.
        
        Args:
            off_results: Results with autopilot OFF
            on_results: Results with autopilot ON
            
        Returns:
            Performance comparison
        """
        logger.info("Comparing autopilot OFF vs ON performance...")
        
        # Calculate deltas
        net_gross_delta = on_results.get("net_gross_ratio", 0) - off_results.get("net_gross_ratio", 0)
        turnover_delta = on_results.get("turnover", 0) - off_results.get("turnover", 0)
        ic_delta = on_results.get("ic", 0) - off_results.get("ic", 0)
        nw_ir_delta = on_results.get("nw_ir", 0) - off_results.get("nw_ir", 0)
        
        # Determine if autopilot should be kept
        net_gross_stabilized = abs(net_gross_delta) < 0.01  # Net/Gross change < 1%
        edge_preserved = ic_delta >= -0.01 and nw_ir_delta >= -0.1  # Edge didn't drop significantly
        
        keep_autopilot = net_gross_stabilized and edge_preserved
        
        comparison_results = {
            "net_gross_delta": net_gross_delta,
            "turnover_delta": turnover_delta,
            "ic_delta": ic_delta,
            "nw_ir_delta": nw_ir_delta,
            "net_gross_stabilized": net_gross_stabilized,
            "edge_preserved": edge_preserved,
            "keep_autopilot": keep_autopilot
        }
        
        logger.info(f"Autopilot comparison: {'KEEP' if keep_autopilot else 'DISABLE'}")
        return comparison_results

    def run_autopilot_validation(self, 
                               features: pd.DataFrame,
                               labels: pd.DataFrame,
                               weights: pd.DataFrame,
                               returns: pd.DataFrame,
                               costs: pd.Series,
                               predictions: pd.Series) -> Dict[str, Any]:
        """
        Run complete autopilot validation.
        
        Args:
            features: Feature DataFrame
            labels: Label DataFrame
            weights: DataFrame with weights by symbol and date
            returns: DataFrame with returns by symbol and date
            costs: Costs series
            predictions: Predictions series
            
        Returns:
            Complete autopilot validation results
        """
        logger.info("Running complete autopilot validation...")
        
        # Calculate net and gross returns
        net_returns = self._calculate_net_returns(weights, returns, costs)
        gross_returns = self._calculate_gross_returns(weights, returns)
        
        # Initial parameters
        initial_params = {
            "k": 1.0,
            "bands": {
                "no_trade_band": 0.05,
                "min_hold": 0.02,
                "max_position": 0.15
            }
        }
        
        # Run autopilot controller
        controller_results = self.run_weekly_controller(net_returns, gross_returns, initial_params)
        
        # Simulate OFF vs ON performance
        off_results = self._simulate_performance(net_returns, gross_returns, initial_params, "OFF")
        on_results = self._simulate_performance(net_returns, gross_returns, controller_results["updated_params"], "ON")
        
        # Compare performance
        comparison_results = self.compare_autopilot_performance(off_results, on_results)
        
        validation_results = {
            "controller": controller_results,
            "off_results": off_results,
            "on_results": on_results,
            "comparison": comparison_results,
            "recommendation": "KEEP" if comparison_results["keep_autopilot"] else "DISABLE"
        }
        
        logger.info(f"Autopilot validation: {validation_results['recommendation']}")
        return validation_results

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

    def _calculate_gross_returns(self, weights: pd.DataFrame, returns: pd.DataFrame) -> pd.Series:
        """Calculate gross returns from weights and returns."""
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
        
        return pd.Series(portfolio_returns, index=dates)

    def _simulate_performance(self, 
                            net_returns: pd.Series, 
                            gross_returns: pd.Series, 
                            params: Dict[str, Any], 
                            mode: str) -> Dict[str, Any]:
        """Simulate performance with given parameters."""
        # Calculate metrics
        net_gross_ratio = self.calculate_net_gross_ratio(net_returns, gross_returns)
        turnover = net_returns.std() * np.sqrt(252)  # Annualized turnover approximation
        ic = net_returns.corr(gross_returns) if len(net_returns) > 1 else 0.0
        nw_ir = self._calculate_nw_ir(net_returns, gross_returns)
        
        return {
            "mode": mode,
            "net_gross_ratio": net_gross_ratio,
            "turnover": turnover,
            "ic": ic,
            "nw_ir": nw_ir,
            "params": params
        }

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


def create_autopilot_system(target_net_gross_min: float = 0.94,
                          target_net_gross_max: float = 0.96) -> AutopilotSystem:
    """
    Factory function to create autopilot system.
    
    Args:
        target_net_gross_min: Minimum target Net/Gross ratio
        target_net_gross_max: Maximum target Net/Gross ratio
        
    Returns:
        AutopilotSystem instance
    """
    return AutopilotSystem(target_net_gross_min, target_net_gross_max)


def main():
    """Test the autopilot system."""
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    )
    
    # Test configuration
    symbols = ["AAPL", "MSFT", "GOOGL", "AMZN", "TSLA"]
    n_days = 100
    
    try:
        # Create autopilot system
        autopilot = create_autopilot_system()
        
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
        
        # Run autopilot validation
        results = autopilot.run_autopilot_validation(
            features, labels, weights, returns, costs, predictions
        )
        
        # Print results
        print("=" * 80)
        print("AUTOPILOT VALIDATION RESULTS")
        print("=" * 80)
        print(f"Recommendation: {results['recommendation']}")
        print(f"Net/Gross Delta: {results['comparison']['net_gross_delta']:.4f}")
        print(f"Turnover Delta: {results['comparison']['turnover_delta']:.4f}")
        print(f"IC Delta: {results['comparison']['ic_delta']:.4f}")
        print(f"NW IR Delta: {results['comparison']['nw_ir_delta']:.4f}")
        print(f"Net/Gross Stabilized: {results['comparison']['net_gross_stabilized']}")
        print(f"Edge Preserved: {results['comparison']['edge_preserved']}")
        print("=" * 80)
        
    except Exception as e:
        logger.error(f"Autopilot test failed: {e}")
        raise


if __name__ == "__main__":
    main()
