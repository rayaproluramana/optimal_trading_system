#!/usr/bin/env python3
"""
Cost Units Fix
==============

Implements proper cost calculation and units conversion:
- Units: cost_bps lives in bps; convert once: cost_dec = cost_bps / 1e4
- Turnover: TO_t = Σ_i |w_t(i) − w_{t−1}(i)|
- Cost: C_t = TO_t × cost_dec_t
- Align costs to rebalancing day where Δw happens
- Telemetry invariants: mu_hat_p99_bps ≤ 100, cost_p99_bps ≤ 100, etc.
"""

import logging
import pandas as pd
import numpy as np
from typing import Dict, List, Optional, Any, Tuple
from datetime import datetime, timedelta
import warnings

warnings.filterwarnings("ignore")

logger = logging.getLogger(__name__)


class CostUnitsFix:
    """
    Cost units fix system.

    Implements proper cost calculation with correct units and rebalancing math.
    """

    def __init__(self):
        """Initialize cost units fix system."""
        logger.info("CostUnitsFix initialized")

    def calculate_turnover(self, weights: pd.DataFrame, weight_col: str = "weight") -> pd.Series:
        """
        Calculate turnover: TO_t = Σ_i |w_t(i) − w_{t−1}(i)|

        Args:
            weights: DataFrame with weights by symbol and date
            weight_col: Name of weight column

        Returns:
            Turnover series by date
        """
        logger.info("Calculating turnover...")

        if "date" not in weights.columns or "symbol" not in weights.columns:
            raise ValueError("Missing date or symbol columns")

        # Sort by date and symbol
        weights_sorted = weights.sort_values(["date", "symbol"])

        # Calculate turnover by date
        turnover_by_date = []
        dates = []

        for date in weights_sorted["date"].unique():
            date_weights = weights_sorted[weights_sorted["date"] == date]

            if len(date_weights) > 0:
                # Get previous date weights
                prev_date = date_weights["date"].iloc[0] - pd.Timedelta(days=1)
                prev_weights = weights_sorted[weights_sorted["date"] == prev_date]

                if len(prev_weights) > 0:
                    # Merge current and previous weights
                    merged = date_weights.merge(
                        prev_weights, on="symbol", how="outer", suffixes=("_curr", "_prev")
                    )

                    # Fill missing values with 0
                    merged[f"{weight_col}_curr"] = merged[f"{weight_col}_curr"].fillna(0)
                    merged[f"{weight_col}_prev"] = merged[f"{weight_col}_prev"].fillna(0)

                    # Calculate turnover: Σ_i |w_t(i) − w_{t−1}(i)|
                    turnover = (
                        (merged[f"{weight_col}_curr"] - merged[f"{weight_col}_prev"]).abs().sum()
                    )
                else:
                    # First day: turnover = sum of absolute weights
                    turnover = date_weights[weight_col].abs().sum()
            else:
                turnover = 0

            turnover_by_date.append(turnover)
            dates.append(date)

        return pd.Series(turnover_by_date, index=dates)

    def calculate_costs(self, turnover: pd.Series, cost_bps: float = 5.0) -> pd.Series:
        """
        Calculate costs: C_t = TO_t × cost_dec_t

        Args:
            turnover: Turnover series
            cost_bps: Cost in basis points

        Returns:
            Cost series
        """
        logger.info("Calculating costs...")

        # Convert bps to decimal: cost_dec = cost_bps / 1e4
        cost_dec = cost_bps / 1e4

        # Calculate costs: C_t = TO_t × cost_dec_t
        costs = turnover * cost_dec

        return costs

    def calculate_portfolio_returns(
        self, weights: pd.DataFrame, returns: pd.DataFrame, weight_col: str = "weight"
    ) -> pd.Series:
        """
        Calculate portfolio returns with proper alignment.

        Args:
            weights: DataFrame with weights by symbol and date
            returns: DataFrame with returns by symbol and date
            weight_col: Name of weight column

        Returns:
            Portfolio returns series
        """
        logger.info("Calculating portfolio returns...")

        # Merge weights with returns
        merged = weights.merge(returns, on=["symbol", "date"], how="inner")

        if merged.empty:
            return pd.Series([0.0])

        # Calculate portfolio returns by date
        portfolio_returns = []
        dates = []

        for date in merged["date"].unique():
            date_data = merged[merged["date"] == date]

            if len(date_data) > 0:
                # Portfolio return = Σ_i w_t(i) × r_t(i)
                portfolio_return = (date_data[weight_col] * date_data["returns"]).sum()
                portfolio_returns.append(portfolio_return)
                dates.append(date)

        return pd.Series(portfolio_returns, index=dates)

    def calculate_net_returns(self, gross_returns: pd.Series, costs: pd.Series) -> pd.Series:
        """
        Calculate net returns: Net_t = Gross_t - Cost_t

        Args:
            gross_returns: Gross returns series
            costs: Costs series

        Returns:
            Net returns series
        """
        logger.info("Calculating net returns...")

        # Align series by index
        aligned_data = pd.DataFrame({"gross": gross_returns, "costs": costs}).dropna()

        if aligned_data.empty:
            return pd.Series([0.0])

        # Net returns = Gross - Costs
        net_returns = aligned_data["gross"] - aligned_data["costs"]

        return net_returns

    def validate_telemetry_invariants(
        self, mu_hat: pd.Series, costs: pd.Series, gross_returns: pd.Series, net_returns: pd.Series
    ) -> Dict[str, Any]:
        """
        Validate telemetry invariants.

        Args:
            mu_hat: Predicted returns series
            costs: Costs series
            gross_returns: Gross returns series
            net_returns: Net returns series

        Returns:
            Validation results
        """
        logger.info("Validating telemetry invariants...")

        # Convert to bps for validation
        mu_hat_bps = mu_hat * 1e4
        costs_bps = costs * 1e4

        # Check invariants
        mu_hat_p99_bps = mu_hat_bps.quantile(0.99)
        cost_p99_bps = costs_bps.quantile(0.99)
        median_margin_bps = (gross_returns - net_returns).median() * 1e4

        # Cost-gross correlation should be ~ 0
        cost_gross_corr = costs.corr(gross_returns)

        # Net/Gross ratio (5-day, ex-t0)
        net_gross_ratio = (net_returns / gross_returns).rolling(5).mean().mean()

        # Check if invariants pass
        mu_hat_pass = mu_hat_p99_bps <= 100
        cost_pass = cost_p99_bps <= 100
        margin_pass = 1 <= median_margin_bps <= 10
        corr_pass = abs(cost_gross_corr) <= 0.1
        ratio_pass = 0.90 <= net_gross_ratio <= 0.98

        overall_pass = all([mu_hat_pass, cost_pass, margin_pass, corr_pass, ratio_pass])

        validation_results = {
            "mu_hat_p99_bps": mu_hat_p99_bps,
            "mu_hat_pass": mu_hat_pass,
            "cost_p99_bps": cost_p99_bps,
            "cost_pass": cost_pass,
            "median_margin_bps": median_margin_bps,
            "margin_pass": margin_pass,
            "cost_gross_corr": cost_gross_corr,
            "corr_pass": corr_pass,
            "net_gross_ratio": net_gross_ratio,
            "ratio_pass": ratio_pass,
            "overall_pass": overall_pass,
        }

        logger.info(f"Telemetry invariants: {'PASS' if overall_pass else 'FAIL'}")
        return validation_results

    def run_complete_cost_validation(
        self, weights: pd.DataFrame, returns: pd.DataFrame, mu_hat: pd.Series, cost_bps: float = 5.0
    ) -> Dict[str, Any]:
        """
        Run complete cost validation.

        Args:
            weights: DataFrame with weights by symbol and date
            returns: DataFrame with returns by symbol and date
            mu_hat: Predicted returns series
            cost_bps: Cost in basis points

        Returns:
            Complete validation results
        """
        logger.info("Running complete cost validation...")

        # 1. Calculate turnover
        turnover = self.calculate_turnover(weights)

        # 2. Calculate costs
        costs = self.calculate_costs(turnover, cost_bps)

        # 3. Calculate portfolio returns
        gross_returns = self.calculate_portfolio_returns(weights, returns)

        # 4. Calculate net returns
        net_returns = self.calculate_net_returns(gross_returns, costs)

        # 5. Validate telemetry invariants
        invariants = self.validate_telemetry_invariants(mu_hat, costs, gross_returns, net_returns)

        validation_results = {
            "turnover": turnover,
            "costs": costs,
            "gross_returns": gross_returns,
            "net_returns": net_returns,
            "invariants": invariants,
            "overall_pass": invariants["overall_pass"],
        }

        logger.info(f"Complete cost validation: {'PASS' if invariants['overall_pass'] else 'FAIL'}")
        return validation_results


def create_cost_units_fix() -> CostUnitsFix:
    """
    Factory function to create cost units fix system.

    Returns:
        CostUnitsFix instance
    """
    return CostUnitsFix()


def main():
    """Test the cost units fix system."""
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    )

    # Test configuration
    symbols = ["AAPL", "MSFT", "GOOGL", "AMZN", "TSLA"]
    n_days = 100

    try:
        # Create cost units fix system
        cost_fix = create_cost_units_fix()

        # Mock data for testing
        dates = pd.date_range(datetime.now() - timedelta(days=n_days), periods=n_days)

        # Mock weights
        weights = pd.DataFrame(
            {
                "date": dates.repeat(len(symbols)),
                "symbol": symbols * n_days,
                "weight": np.random.uniform(0, 0.2, n_days * len(symbols)),
            }
        )

        # Mock returns
        returns = pd.DataFrame(
            {
                "date": dates.repeat(len(symbols)),
                "symbol": symbols * n_days,
                "returns": np.random.normal(0.001, 0.02, n_days * len(symbols)),
            }
        )

        # Mock mu_hat
        mu_hat = pd.Series(np.random.normal(0.0005, 0.01, n_days), index=dates)

        # Run validation
        results = cost_fix.run_complete_cost_validation(weights, returns, mu_hat)

        # Print results
        print("=" * 80)
        print("COST UNITS VALIDATION RESULTS")
        print("=" * 80)
        print(f"Overall Pass: {results['overall_pass']}")
        print(f"Mu Hat P99: {results['invariants']['mu_hat_p99_bps']:.2f} bps")
        print(f"Cost P99: {results['invariants']['cost_p99_bps']:.2f} bps")
        print(f"Median Margin: {results['invariants']['median_margin_bps']:.2f} bps")
        print(f"Cost-Gross Corr: {results['invariants']['cost_gross_corr']:.4f}")
        print(f"Net/Gross Ratio: {results['invariants']['net_gross_ratio']:.4f}")
        print("=" * 80)

    except Exception as e:
        logger.error(f"Cost units fix test failed: {e}")
        raise


if __name__ == "__main__":
    main()
