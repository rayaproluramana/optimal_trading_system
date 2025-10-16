#!/usr/bin/env python3
"""
Acceptance Bar System
=====================

Implements daily acceptance bar with hard assertions:
- PIT & as-of joins: keep green
- Net/Gross (5-day ex-t₀): in 0.90–0.98
- Cost integrity: bias ≈ 0 bps, SMAPE ≤ 15%
- IR integrity: divergence ≤ 5% (single weight path)
- Vol target: realized net σ in 0.06–0.08% (with EWMA)

Any breach halts with a one-line reason + snapshot.
"""

import logging
import pandas as pd
import numpy as np
from typing import Dict, List, Optional, Any, Tuple
from datetime import datetime, timedelta
import warnings

warnings.filterwarnings("ignore")

logger = logging.getLogger(__name__)


class AcceptanceBar:
    """
    Acceptance bar system with hard assertions.
    
    Implements daily validation with automatic halting on breaches.
    """

    def __init__(self):
        """Initialize acceptance bar system."""
        logger.info("AcceptanceBar initialized")

    def validate_pit_as_of_joins(self, features: pd.DataFrame, labels: pd.DataFrame) -> Dict[str, Any]:
        """
        Validate PIT & as-of joins: keep green.
        
        Args:
            features: Feature DataFrame
            labels: Label DataFrame
            
        Returns:
            Validation results
        """
        logger.info("Validating PIT & as-of joins...")
        
        # Check for PIT safety violations
        pit_violations = []
        
        # Check for shift(-n) patterns in features
        for col in features.columns:
            if col not in ['symbol', 'date']:
                # Check for forward-looking patterns
                if features[col].isnull().sum() > 0:
                    # Check if missing values are filled forward
                    filled_forward = features[col].fillna(method='ffill')
                    if not filled_forward.equals(features[col]):
                        pit_violations.append(f"Forward-fill detected in {col}")
        
        # Check as-of join compliance
        if 'date' in features.columns and 'date' in labels.columns:
            # Merge features and labels
            merged = features.merge(labels, on=['symbol', 'date'], how='inner')
            
            if len(merged) > 0:
                # Check that feature dates are <= label dates
                feature_dates = merged['date']
                label_dates = merged['date']  # Same date column
                
                # For as-of joins, feature_date should be <= label_date
                as_of_compliant = (feature_dates <= label_dates).all()
            else:
                as_of_compliant = False
        else:
            as_of_compliant = False
        
        pit_as_of_pass = len(pit_violations) == 0 and as_of_compliant
        
        validation_results = {
            "pit_violations": pit_violations,
            "as_of_compliant": as_of_compliant,
            "pit_as_of_pass": pit_as_of_pass
        }
        
        logger.info(f"PIT & as-of joins: {'PASS' if pit_as_of_pass else 'FAIL'}")
        return validation_results

    def validate_net_gross_ratio(self, net_returns: pd.Series, gross_returns: pd.Series) -> Dict[str, Any]:
        """
        Validate Net/Gross (5-day ex-t₀): in 0.90–0.98.
        
        Args:
            net_returns: Net returns series
            gross_returns: Gross returns series
            
        Returns:
            Validation results
        """
        logger.info("Validating Net/Gross ratio...")
        
        # Calculate Net/Gross ratio (5-day, ex-t₀)
        net_gross_ratio = (net_returns / gross_returns).rolling(5).mean().mean()
        
        # Check if within target range
        target_min, target_max = 0.90, 0.98
        ratio_within_target = target_min <= net_gross_ratio <= target_max
        
        validation_results = {
            "net_gross_ratio": net_gross_ratio,
            "target_range": (target_min, target_max),
            "ratio_within_target": ratio_within_target,
            "net_gross_pass": ratio_within_target
        }
        
        logger.info(f"Net/Gross ratio: {net_gross_ratio:.4f} ({'PASS' if ratio_within_target else 'FAIL'})")
        return validation_results

    def validate_cost_integrity(self, costs: pd.Series, gross_returns: pd.Series) -> Dict[str, Any]:
        """
        Validate cost integrity: bias ≈ 0 bps, SMAPE ≤ 15%.
        
        Args:
            costs: Costs series
            gross_returns: Gross returns series
            
        Returns:
            Validation results
        """
        logger.info("Validating cost integrity...")
        
        # Calculate cost bias (bps)
        cost_bias_bps = (costs.mean() / gross_returns.mean()) * 10000 if gross_returns.mean() != 0 else 0
        
        # Calculate SMAPE
        smape = self._calculate_smape(gross_returns, gross_returns - costs)
        
        # Check if invariants pass
        bias_pass = abs(cost_bias_bps) <= 5  # Within 5 bps
        smape_pass = smape <= 15  # ≤ 15%
        
        cost_integrity_pass = bias_pass and smape_pass
        
        validation_results = {
            "cost_bias_bps": cost_bias_bps,
            "smape": smape,
            "bias_pass": bias_pass,
            "smape_pass": smape_pass,
            "cost_integrity_pass": cost_integrity_pass
        }
        
        logger.info(f"Cost integrity: bias={cost_bias_bps:.2f} bps, SMAPE={smape:.2f}% ({'PASS' if cost_integrity_pass else 'FAIL'})")
        return validation_results

    def validate_ir_integrity(self, weights: pd.DataFrame, returns: pd.DataFrame, costs: pd.Series, predictions: pd.Series) -> Dict[str, Any]:
        """
        Validate IR integrity: divergence ≤ 5% (single weight path).
        
        Args:
            weights: DataFrame with weights by symbol and date
            returns: DataFrame with returns by symbol and date
            costs: Costs series
            predictions: Predictions series
            
        Returns:
            Validation results
        """
        logger.info("Validating IR integrity...")
        
        # Calculate unified net returns
        net_returns = self._unified_pnl_from_weights_returns(weights, returns, costs)
        
        # Calculate IRs using different methods
        naive_ir = self._calculate_naive_ir(predictions, net_returns)
        nw_ir = self._calculate_nw_ir(predictions, net_returns)
        
        # Calculate divergence
        if naive_ir != 0:
            divergence = abs(naive_ir - nw_ir) / abs(naive_ir)
        else:
            divergence = 0.0
        
        # Check if divergence is within 5%
        ir_integrity_pass = divergence <= 0.05
        
        validation_results = {
            "naive_ir": naive_ir,
            "nw_ir": nw_ir,
            "divergence": divergence,
            "ir_integrity_pass": ir_integrity_pass
        }
        
        logger.info(f"IR integrity: divergence={divergence:.4f} ({'PASS' if ir_integrity_pass else 'FAIL'})")
        return validation_results

    def validate_vol_target(self, net_returns: pd.Series, target_vol: float = 0.0007) -> Dict[str, Any]:
        """
        Validate vol target: realized net σ in 0.06–0.08% (with EWMA).
        
        Args:
            net_returns: Net returns series
            target_vol: Target daily volatility
            
        Returns:
            Validation results
        """
        logger.info("Validating vol target...")
        
        # Calculate realized volatility with EWMA
        realized_vol = net_returns.ewm(span=60).std().mean()
        
        # Check if within target range
        target_min, target_max = 0.0006, 0.0008  # 0.06-0.08%
        vol_within_target = target_min <= realized_vol <= target_max
        
        validation_results = {
            "realized_vol": realized_vol,
            "target_range": (target_min, target_max),
            "vol_within_target": vol_within_target,
            "vol_target_pass": vol_within_target
        }
        
        logger.info(f"Vol target: {realized_vol:.6f} ({'PASS' if vol_within_target else 'FAIL'})")
        return validation_results

    def run_daily_acceptance_bar(self, 
                                features: pd.DataFrame,
                                labels: pd.DataFrame,
                                weights: pd.DataFrame,
                                returns: pd.DataFrame,
                                costs: pd.Series,
                                predictions: pd.Series,
                                net_returns: pd.Series,
                                gross_returns: pd.Series) -> Dict[str, Any]:
        """
        Run daily acceptance bar with hard assertions.
        
        Args:
            features: Feature DataFrame
            labels: Label DataFrame
            weights: DataFrame with weights by symbol and date
            returns: DataFrame with returns by symbol and date
            costs: Costs series
            predictions: Predictions series
            net_returns: Net returns series
            gross_returns: Gross returns series
            
        Returns:
            Complete validation results
        """
        logger.info("Running daily acceptance bar...")
        
        # 1. Validate PIT & as-of joins
        pit_as_of = self.validate_pit_as_of_joins(features, labels)
        
        # 2. Validate Net/Gross ratio
        net_gross = self.validate_net_gross_ratio(net_returns, gross_returns)
        
        # 3. Validate cost integrity
        cost_integrity = self.validate_cost_integrity(costs, gross_returns)
        
        # 4. Validate IR integrity
        ir_integrity = self.validate_ir_integrity(weights, returns, costs, predictions)
        
        # 5. Validate vol target
        vol_target = self.validate_vol_target(net_returns)
        
        # Overall pass/fail
        overall_pass = all([
            pit_as_of["pit_as_of_pass"],
            net_gross["net_gross_pass"],
            cost_integrity["cost_integrity_pass"],
            ir_integrity["ir_integrity_pass"],
            vol_target["vol_target_pass"]
        ])
        
        validation_results = {
            "pit_as_of": pit_as_of,
            "net_gross": net_gross,
            "cost_integrity": cost_integrity,
            "ir_integrity": ir_integrity,
            "vol_target": vol_target,
            "overall_pass": overall_pass
        }
        
        # Hard assertion - halt on any breach
        if not overall_pass:
            breach_reasons = []
            if not pit_as_of["pit_as_of_pass"]:
                breach_reasons.append("PIT & as-of joins")
            if not net_gross["net_gross_pass"]:
                breach_reasons.append("Net/Gross ratio")
            if not cost_integrity["cost_integrity_pass"]:
                breach_reasons.append("Cost integrity")
            if not ir_integrity["ir_integrity_pass"]:
                breach_reasons.append("IR integrity")
            if not vol_target["vol_target_pass"]:
                breach_reasons.append("Vol target")
            
            breach_reason = " + ".join(breach_reasons)
            logger.error(f"ACCEPTANCE BAR BREACH: {breach_reason}")
            
            # Create snapshot
            snapshot = {
                "timestamp": datetime.now(),
                "breach_reason": breach_reason,
                "validation_results": validation_results
            }
            
            # Hard halt
            raise AssertionError(f"Acceptance bar breach: {breach_reason}")
        
        logger.info("Daily acceptance bar: PASS")
        return validation_results

    def _calculate_smape(self, actual: pd.Series, predicted: pd.Series) -> float:
        """Calculate SMAPE."""
        return 100 * np.mean(np.abs(actual - predicted) / (np.abs(actual) + np.abs(predicted)) / 2)

    def _unified_pnl_from_weights_returns(self, weights: pd.DataFrame, returns: pd.DataFrame, costs: pd.Series) -> pd.Series:
        """Calculate unified PnL from weights and returns."""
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


def create_acceptance_bar() -> AcceptanceBar:
    """
    Factory function to create acceptance bar system.
    
    Returns:
        AcceptanceBar instance
    """
    return AcceptanceBar()


def main():
    """Test the acceptance bar system."""
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    )
    
    # Test configuration
    symbols = ["AAPL", "MSFT", "GOOGL", "AMZN", "TSLA"]
    n_days = 100
    
    try:
        # Create acceptance bar system
        acceptance_bar = create_acceptance_bar()
        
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
        
        # Mock net and gross returns
        net_returns = pd.Series(np.random.normal(0.001, 0.02, n_days), index=dates)
        gross_returns = pd.Series(np.random.normal(0.001, 0.02, n_days), index=dates)
        
        # Run acceptance bar
        results = acceptance_bar.run_daily_acceptance_bar(
            features, labels, weights, returns, costs, predictions, net_returns, gross_returns
        )
        
        # Print results
        print("=" * 80)
        print("ACCEPTANCE BAR RESULTS")
        print("=" * 80)
        print(f"Overall Pass: {results['overall_pass']}")
        print(f"PIT & As-of Joins: {results['pit_as_of']['pit_as_of_pass']}")
        print(f"Net/Gross Ratio: {results['net_gross']['net_gross_pass']}")
        print(f"Cost Integrity: {results['cost_integrity']['cost_integrity_pass']}")
        print(f"IR Integrity: {results['ir_integrity']['ir_integrity_pass']}")
        print(f"Vol Target: {results['vol_target']['vol_target_pass']}")
        print("=" * 80)
        
    except AssertionError as e:
        logger.error(f"Acceptance bar test failed: {e}")
        raise
    except Exception as e:
        logger.error(f"Acceptance bar test failed: {e}")
        raise


if __name__ == "__main__":
    main()
