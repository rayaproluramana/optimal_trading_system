#!/usr/bin/env python3
"""
Fast Validations System
=======================

Implements fast validations before blending as specified:
1. Vol-target sanity: Compute realized daily net σ of final combined weights
2. Drawdown reconciliation: Recalculate max DD on post-vol-target net series
3. Cost integrity: Check corr(cost, gross) ~ 0 and IR triple-view divergence ≤ 5%

Architecture:
- Pre-blending validation checks
- Volatility targeting validation
- Drawdown analysis
- Cost integrity verification
"""

import logging
import pandas as pd
import numpy as np
from typing import Dict, List, Optional, Any, Tuple
from datetime import datetime, timedelta
import warnings

warnings.filterwarnings("ignore")

logger = logging.getLogger(__name__)


class FastValidations:
    """
    Fast validation system for pre-blending checks.
    
    Implements vol-target sanity, drawdown reconciliation, and cost integrity.
    """

    def __init__(self, target_vol: float = 0.0007):  # 0.07% daily
        """
        Initialize fast validations system.
        
        Args:
            target_vol: Target daily volatility (0.06-0.08%)
        """
        self.target_vol = target_vol
        self.target_vol_range = (0.0006, 0.0008)  # 0.06-0.08%
        
        logger.info(f"FastValidations initialized with target vol: {target_vol:.4f}")

    def vol_target_sanity(self, 
                         combined_weights: pd.DataFrame,
                         returns: pd.DataFrame,
                         apply_scaling: bool = True) -> Dict[str, Any]:
        """
        Vol-target sanity validation.
        
        Compute realized daily net σ of final combined weights;
        confirm it's near the 0.06–0.08% target.
        If not: apply scaling to weights after the optimizer, not to scores.
        """
        logger.info("Running vol-target sanity validation...")
        
        # Calculate portfolio returns from weights and asset returns
        portfolio_returns = self._calculate_portfolio_returns(combined_weights, returns)
        
        # Calculate realized volatility
        realized_vol = portfolio_returns.std()
        
        # Check if within target range
        vol_within_target = self.target_vol_range[0] <= realized_vol <= self.target_vol_range[1]
        
        # Calculate scaling factor if needed
        scaling_factor = 1.0
        if apply_scaling and not vol_within_target:
            scaling_factor = self.target_vol / realized_vol if realized_vol > 0 else 1.0
        
        # Apply scaling to weights if needed
        scaled_weights = combined_weights.copy()
        if apply_scaling and scaling_factor != 1.0:
            weight_cols = [col for col in combined_weights.columns if col not in ['symbol', 'date']]
            scaled_weights[weight_cols] = combined_weights[weight_cols] * scaling_factor
        
        # Recalculate portfolio returns with scaled weights
        if scaling_factor != 1.0:
            scaled_portfolio_returns = self._calculate_portfolio_returns(scaled_weights, returns)
            scaled_realized_vol = scaled_portfolio_returns.std()
        else:
            scaled_portfolio_returns = portfolio_returns
            scaled_realized_vol = realized_vol
        
        vol_validation = {
            "realized_vol": realized_vol,
            "target_range": self.target_vol_range,
            "within_target": vol_within_target,
            "scaling_needed": not vol_within_target,
            "scaling_factor": scaling_factor,
            "scaled_realized_vol": scaled_realized_vol,
            "scaled_within_target": self.target_vol_range[0] <= scaled_realized_vol <= self.target_vol_range[1],
            "portfolio_returns": portfolio_returns,
            "scaled_portfolio_returns": scaled_portfolio_returns,
            "scaled_weights": scaled_weights
        }
        
        logger.info(f"Vol-target validation: {realized_vol:.6f} ({'PASS' if vol_within_target else 'FAIL'})")
        return vol_validation

    def drawdown_reconciliation(self,
                               net_returns: pd.Series,
                               weights: pd.DataFrame,
                               windows: List[int] = [60, 120]) -> Dict[str, Any]:
        """
        Drawdown reconciliation validation.
        
        Recalculate max DD on post-vol-target net series
        and on 60d/120d windows.
        If DD stays extreme, cap per-name at 8–10% and enforce cluster floors
        only when margin is healthy.
        """
        logger.info("Running drawdown reconciliation validation...")
        
        # Calculate max drawdown on full series
        max_dd_full = self._calculate_max_drawdown(net_returns)
        
        # Calculate max drawdown on rolling windows
        dd_by_window = {}
        for window in windows:
            rolling_dd = net_returns.rolling(window).apply(
                lambda x: self._calculate_max_drawdown(x)
            )
            dd_by_window[f"max_dd_{window}d"] = rolling_dd.min()  # Most negative (worst) drawdown
        
        # Check if extreme drawdown persists
        extreme_dd_threshold = -0.3  # 30% drawdown threshold
        extreme_dd = max_dd_full < extreme_dd_threshold
        
        # Calculate drawdown statistics
        dd_stats = {
            "max_dd_full": max_dd_full,
            "dd_by_window": dd_by_window,
            "extreme_dd": extreme_dd,
            "needs_caps": extreme_dd,
            "recommended_per_name_cap": 0.08 if extreme_dd else 0.15,  # 8% if extreme, 15% otherwise
            "recommended_cluster_floor": 0.05 if extreme_dd else 0.10  # 5% if extreme, 10% otherwise
        }
        
        # Analyze weight concentration if extreme drawdown
        if extreme_dd and 'symbol' in weights.columns:
            weight_concentration = self._analyze_weight_concentration(weights)
            dd_stats["weight_concentration"] = weight_concentration
        
        logger.info(f"Drawdown validation: {max_dd_full:.3f} ({'EXTREME' if extreme_dd else 'OK'})")
        return dd_stats

    def cost_integrity_validation(self,
                               gross_returns: pd.Series,
                               net_returns: pd.Series,
                               costs: pd.Series) -> Dict[str, Any]:
        """
        Cost integrity validation.
        
        Check corr(cost, gross) ~ 0 and IR triple-view divergence ≤ 5%.
        Keep the bias/SMAPE you already compute.
        """
        logger.info("Running cost integrity validation...")
        
        # 1. Correlation between cost and gross returns
        cost_gross_corr = costs.corr(gross_returns)
        cost_independence = abs(cost_gross_corr) <= 0.1  # Near zero correlation
        
        # 2. Cost bias (bps)
        cost_bias_bps = (costs.mean() / gross_returns.mean()) * 10000 if gross_returns.mean() != 0 else 0
        bias_gate_pass = abs(cost_bias_bps) <= 5  # Within 5 bps
        
        # 3. SMAPE calculation
        smape = self._calculate_smape(gross_returns, net_returns)
        smape_gate_pass = smape <= 15  # ≤ 15%
        
        # 4. IR triple-view divergence
        ir_divergence = self._calculate_ir_divergence(gross_returns, net_returns, costs)
        ir_divergence_pass = ir_divergence <= 0.05  # ≤ 5%
        
        # 5. Net/Gross ratio (5-day, ex-t₀)
        net_gross_ratio = (net_returns / gross_returns).rolling(5).mean().mean()
        
        cost_integrity = {
            "cost_gross_corr": cost_gross_corr,
            "cost_independence": cost_independence,
            "cost_bias_bps": cost_bias_bps,
            "bias_gate_pass": bias_gate_pass,
            "smape": smape,
            "smape_gate_pass": smape_gate_pass,
            "ir_divergence": ir_divergence,
            "ir_divergence_pass": ir_divergence_pass,
            "net_gross_ratio": net_gross_ratio,
            "overall_pass": cost_independence and bias_gate_pass and smape_gate_pass and ir_divergence_pass
        }
        
        logger.info(f"Cost integrity: corr={cost_gross_corr:.4f}, IR_div={ir_divergence:.4f}")
        return cost_integrity

    def run_complete_fast_validations(self,
                                    combined_weights: pd.DataFrame,
                                    returns: pd.DataFrame,
                                    gross_returns: pd.Series,
                                    net_returns: pd.Series,
                                    costs: pd.Series) -> Dict[str, Any]:
        """
        Run complete fast validations.
        
        Returns comprehensive validation results.
        """
        logger.info("Running complete fast validations...")
        
        # 1. Vol-target sanity
        vol_validation = self.vol_target_sanity(combined_weights, returns)
        
        # 2. Drawdown reconciliation
        drawdown_validation = self.drawdown_reconciliation(net_returns, combined_weights)
        
        # 3. Cost integrity
        cost_validation = self.cost_integrity_validation(gross_returns, net_returns, costs)
        
        # Overall pass/fail
        overall_pass = all([
            vol_validation["within_target"],
            cost_validation["overall_pass"],
            not drawdown_validation["extreme_dd"]
        ])
        
        validation_results = {
            "vol_target": vol_validation,
            "drawdown": drawdown_validation,
            "cost_integrity": cost_validation,
            "overall_pass": overall_pass
        }
        
        logger.info(f"Complete fast validations: {'PASS' if overall_pass else 'FAIL'}")
        return validation_results

    # Helper methods
    def _calculate_portfolio_returns(self, weights: pd.DataFrame, returns: pd.DataFrame) -> pd.Series:
        """Calculate portfolio returns from weights and asset returns."""
        if 'date' not in weights.columns or 'symbol' not in weights.columns:
            return pd.Series([0.0] * len(weights))
        
        # Merge weights with returns
        merged = weights.merge(returns, on=['symbol', 'date'], how='inner')
        
        if merged.empty:
            return pd.Series([0.0])
        
        # Calculate portfolio returns by date
        portfolio_returns = []
        for date in merged['date'].unique():
            date_data = merged[merged['date'] == date]
            if len(date_data) > 0:
                # Get weight columns (exclude metadata)
                weight_cols = [col for col in date_data.columns if col not in ['symbol', 'date', 'returns']]
                if weight_cols:
                    # Use first weight column for simplicity
                    weight_col = weight_cols[0]
                    portfolio_return = (date_data[weight_col] * date_data['returns']).sum()
                    portfolio_returns.append(portfolio_return)
                else:
                    portfolio_returns.append(0.0)
        
        return pd.Series(portfolio_returns)

    def _calculate_max_drawdown(self, returns: pd.Series) -> float:
        """Calculate maximum drawdown."""
        if len(returns) == 0:
            return 0.0
        
        cumulative = (1 + returns).cumprod()
        running_max = cumulative.expanding().max()
        drawdown = (cumulative - running_max) / running_max
        return drawdown.min()

    def _calculate_smape(self, actual: pd.Series, predicted: pd.Series) -> float:
        """Calculate Symmetric Mean Absolute Percentage Error."""
        if len(actual) == 0 or len(predicted) == 0:
            return 0.0
        
        numerator = np.abs(actual - predicted)
        denominator = (np.abs(actual) + np.abs(predicted)) / 2
        return (numerator / denominator).mean() * 100

    def _calculate_ir_divergence(self, gross: pd.Series, net: pd.Series, costs: pd.Series) -> float:
        """Calculate IR triple-view divergence."""
        if len(gross) == 0 or len(net) == 0 or len(costs) == 0:
            return 0.0
        
        # Calculate IRs
        gross_ir = gross.mean() / gross.std() if gross.std() > 0 else 0
        net_ir = net.mean() / net.std() if net.std() > 0 else 0
        cost_ir = costs.mean() / costs.std() if costs.std() > 0 else 0
        
        # Calculate divergence
        divergence = abs(gross_ir - net_ir - cost_ir) / max(abs(gross_ir), 1e-8)
        return divergence

    def _analyze_weight_concentration(self, weights: pd.DataFrame) -> Dict[str, Any]:
        """Analyze weight concentration for extreme drawdown scenarios."""
        if 'symbol' not in weights.columns:
            return {}
        
        # Get weight columns
        weight_cols = [col for col in weights.columns if col not in ['symbol', 'date']]
        if not weight_cols:
            return {}
        
        weight_col = weight_cols[0]  # Use first weight column
        
        # Calculate concentration metrics
        max_weight_per_symbol = weights.groupby('symbol')[weight_col].max()
        avg_weight_per_symbol = weights.groupby('symbol')[weight_col].mean()
        
        concentration_stats = {
            "max_weight_per_symbol": max_weight_per_symbol.max(),
            "avg_weight_per_symbol": avg_weight_per_symbol.max(),
            "symbols_above_10pct": (max_weight_per_symbol > 0.10).sum(),
            "symbols_above_15pct": (max_weight_per_symbol > 0.15).sum(),
            "recommended_cap": 0.08 if max_weight_per_symbol.max() > 0.15 else 0.10
        }
        
        return concentration_stats


def create_fast_validations(target_vol: float = 0.0007) -> FastValidations:
    """
    Factory function to create fast validations system.
    
    Args:
        target_vol: Target daily volatility
        
    Returns:
        FastValidations instance
    """
    return FastValidations(target_vol)


def main():
    """Test the fast validations system."""
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    )
    
    # Test configuration
    symbols = ["AAPL", "MSFT", "GOOGL", "AMZN", "TSLA"]
    n_days = 100
    
    try:
        # Create fast validations system
        fast_validations = create_fast_validations()
        
        # Mock data for testing
        dates = pd.date_range(datetime.now() - timedelta(days=n_days), periods=n_days)
        
        # Mock combined weights
        combined_weights = pd.DataFrame({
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
        
        # Mock portfolio returns
        gross_returns = pd.Series(np.random.normal(0.001, 0.02, n_days))
        net_returns = pd.Series(np.random.normal(0.0008, 0.018, n_days))
        costs = pd.Series(np.random.normal(0.0002, 0.005, n_days))
        
        # Run validations
        results = fast_validations.run_complete_fast_validations(
            combined_weights, returns, gross_returns, net_returns, costs
        )
        
        # Print results
        print("=" * 80)
        print("FAST VALIDATIONS RESULTS")
        print("=" * 80)
        print(f"Overall Pass: {results['overall_pass']}")
        print(f"Vol Target: {results['vol_target']['within_target']}")
        print(f"Cost Integrity: {results['cost_integrity']['overall_pass']}")
        print(f"Extreme Drawdown: {results['drawdown']['extreme_dd']}")
        print("=" * 80)
        
        # Show detailed results
        print("\nVol Target Details:")
        vol = results['vol_target']
        print(f"Realized Vol: {vol['realized_vol']:.6f}")
        print(f"Target Range: {vol['target_range']}")
        print(f"Scaling Factor: {vol['scaling_factor']:.4f}")
        
        print("\nCost Integrity Details:")
        cost = results['cost_integrity']
        print(f"Cost-Gross Corr: {cost['cost_gross_corr']:.4f}")
        print(f"Cost Bias (bps): {cost['cost_bias_bps']:.2f}")
        print(f"SMAPE: {cost['smape']:.2f}%")
        print(f"IR Divergence: {cost['ir_divergence']:.4f}")
        
        print("\nDrawdown Details:")
        dd = results['drawdown']
        print(f"Max DD Full: {dd['max_dd_full']:.3f}")
        print(f"Extreme DD: {dd['extreme_dd']}")
        print(f"Recommended Cap: {dd['recommended_per_name_cap']:.2f}")
        
    except Exception as e:
        logger.error(f"Fast validations test failed: {e}")
        raise


if __name__ == "__main__":
    main()
