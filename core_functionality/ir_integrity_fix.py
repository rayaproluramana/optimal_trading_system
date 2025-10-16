#!/usr/bin/env python3
"""
IR Integrity Fix
=================

Implements unified IR calculation with one weight path:
- Compute one NET_t via unified _pnl_from_weights_returns
- Feed same vector to: Naive IR, NW IR(L=4), trade-replay, rolling backtest
- Fail if any pairwise divergence > 5%
"""

import logging
import pandas as pd
import numpy as np
from typing import Dict, List, Optional, Any, Tuple
from datetime import datetime, timedelta
import warnings

warnings.filterwarnings("ignore")

logger = logging.getLogger(__name__)


class IRIntegrityFix:
    """
    IR integrity fix system.

    Implements unified IR calculation with one weight path.
    """

    def __init__(self):
        """Initialize IR integrity fix system."""
        logger.info("IRIntegrityFix initialized")

    def unified_pnl_from_weights_returns(
        self,
        weights: pd.DataFrame,
        returns: pd.DataFrame,
        costs: pd.Series,
        weight_col: str = "weight",
    ) -> pd.Series:
        """
        Unified PnL calculation from weights and returns.

        Args:
            weights: DataFrame with weights by symbol and date
            returns: DataFrame with returns by symbol and date
            costs: Costs series
            weight_col: Name of weight column

        Returns:
            Unified net returns series
        """
        logger.info("Calculating unified PnL from weights and returns...")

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

        # Convert to Series
        gross_returns = pd.Series(portfolio_returns, index=dates)

        # Calculate net returns: Net_t = Gross_t - Cost_t
        net_returns = gross_returns - costs

        return net_returns

    def calculate_naive_ir(self, predictions: pd.Series, net_returns: pd.Series) -> float:
        """
        Calculate naive IR.

        Args:
            predictions: Predictions series
            net_returns: Net returns series

        Returns:
            Naive IR
        """
        # Align series
        aligned_data = pd.DataFrame({"predictions": predictions, "returns": net_returns}).dropna()

        if len(aligned_data) < 2:
            return 0.0

        # Calculate IC
        ic = aligned_data["predictions"].corr(aligned_data["returns"])

        # Calculate IR
        n = len(aligned_data)
        ir = ic * np.sqrt(n) if not np.isnan(ic) else 0.0

        return ir

    def calculate_nw_ir(self, predictions: pd.Series, net_returns: pd.Series, l: int = 4) -> float:
        """
        Calculate Newey-West IR with lag L.

        Args:
            predictions: Predictions series
            net_returns: Net returns series
            l: Lag parameter

        Returns:
            NW IR
        """
        # Align series
        aligned_data = pd.DataFrame({"predictions": predictions, "returns": net_returns}).dropna()

        if len(aligned_data) < l + 2:
            return 0.0

        # Calculate IC
        ic = aligned_data["predictions"].corr(aligned_data["returns"])

        # Calculate NW-adjusted IR (simplified)
        n = len(aligned_data)
        nw_factor = 1 + (2 * l) / n  # Simplified NW adjustment
        ir = ic * np.sqrt(n) / np.sqrt(nw_factor) if not np.isnan(ic) else 0.0

        return ir

    def calculate_trade_replay_ir(
        self, weights: pd.DataFrame, returns: pd.DataFrame, costs: pd.Series
    ) -> float:
        """
        Calculate trade-replay IR.

        Args:
            weights: DataFrame with weights by symbol and date
            returns: DataFrame with returns by symbol and date
            costs: Costs series

        Returns:
            Trade-replay IR
        """
        # Use unified PnL calculation
        net_returns = self.unified_pnl_from_weights_returns(weights, returns, costs)

        # Create predictions from weights (simplified)
        predictions = weights.groupby("date")["weight"].sum()

        # Calculate IR
        ir = self.calculate_naive_ir(predictions, net_returns)

        return ir

    def calculate_rolling_backtest_ir(
        self, weights: pd.DataFrame, returns: pd.DataFrame, costs: pd.Series, window: int = 60
    ) -> float:
        """
        Calculate rolling backtest IR.

        Args:
            weights: DataFrame with weights by symbol and date
            returns: DataFrame with returns by symbol and date
            costs: Costs series
            window: Rolling window size

        Returns:
            Rolling backtest IR
        """
        # Use unified PnL calculation
        net_returns = self.unified_pnl_from_weights_returns(weights, returns, costs)

        # Calculate rolling IR
        rolling_irs = []
        for i in range(window, len(net_returns)):
            window_returns = net_returns.iloc[i - window : i]
            if len(window_returns) > 1:
                # Simplified rolling IR calculation
                rolling_ir = (
                    window_returns.mean() / window_returns.std() if window_returns.std() > 0 else 0
                )
                rolling_irs.append(rolling_ir)

        # Return average rolling IR
        return np.mean(rolling_irs) if rolling_irs else 0.0

    def validate_ir_integrity(
        self, weights: pd.DataFrame, returns: pd.DataFrame, costs: pd.Series, predictions: pd.Series
    ) -> Dict[str, Any]:
        """
        Validate IR integrity across different calculation methods.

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
        net_returns = self.unified_pnl_from_weights_returns(weights, returns, costs)

        # Calculate IRs using different methods
        naive_ir = self.calculate_naive_ir(predictions, net_returns)
        nw_ir = self.calculate_nw_ir(predictions, net_returns)
        trade_replay_ir = self.calculate_trade_replay_ir(weights, returns, costs)
        rolling_ir = self.calculate_rolling_backtest_ir(weights, returns, costs)

        # Calculate pairwise divergences
        irs = [naive_ir, nw_ir, trade_replay_ir, rolling_ir]
        ir_names = ["naive", "nw", "trade_replay", "rolling"]

        divergences = {}
        max_divergence = 0.0

        for i in range(len(irs)):
            for j in range(i + 1, len(irs)):
                if irs[i] != 0:
                    divergence = abs(irs[i] - irs[j]) / abs(irs[i])
                    divergences[f"{ir_names[i]}_vs_{ir_names[j]}"] = divergence
                    max_divergence = max(max_divergence, divergence)

        # Check if all divergences are within 5%
        integrity_pass = max_divergence <= 0.05

        validation_results = {
            "naive_ir": naive_ir,
            "nw_ir": nw_ir,
            "trade_replay_ir": trade_replay_ir,
            "rolling_ir": rolling_ir,
            "divergences": divergences,
            "max_divergence": max_divergence,
            "integrity_pass": integrity_pass,
        }

        logger.info(f"IR integrity: {'PASS' if integrity_pass else 'FAIL'}")
        return validation_results

    def run_complete_ir_validation(
        self, weights: pd.DataFrame, returns: pd.DataFrame, costs: pd.Series, predictions: pd.Series
    ) -> Dict[str, Any]:
        """
        Run complete IR validation.

        Args:
            weights: DataFrame with weights by symbol and date
            returns: DataFrame with returns by symbol and date
            costs: Costs series
            predictions: Predictions series

        Returns:
            Complete validation results
        """
        logger.info("Running complete IR validation...")

        # Validate IR integrity
        integrity_results = self.validate_ir_integrity(weights, returns, costs, predictions)

        # Calculate unified net returns for reference
        net_returns = self.unified_pnl_from_weights_returns(weights, returns, costs)

        validation_results = {
            "integrity": integrity_results,
            "unified_net_returns": net_returns,
            "overall_pass": integrity_results["integrity_pass"],
        }

        logger.info(
            f"Complete IR validation: {'PASS' if integrity_results['integrity_pass'] else 'FAIL'}"
        )
        return validation_results


def create_ir_integrity_fix() -> IRIntegrityFix:
    """
    Factory function to create IR integrity fix system.

    Returns:
        IRIntegrityFix instance
    """
    return IRIntegrityFix()


def main():
    """Test the IR integrity fix system."""
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    )

    # Test configuration
    symbols = ["AAPL", "MSFT", "GOOGL", "AMZN", "TSLA"]
    n_days = 100

    try:
        # Create IR integrity fix system
        ir_fix = create_ir_integrity_fix()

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

        # Mock costs
        costs = pd.Series(np.random.normal(0.0001, 0.0001, n_days), index=dates)

        # Mock predictions
        predictions = pd.Series(np.random.normal(0.0005, 0.01, n_days), index=dates)

        # Run validation
        results = ir_fix.run_complete_ir_validation(weights, returns, costs, predictions)

        # Print results
        print("=" * 80)
        print("IR INTEGRITY VALIDATION RESULTS")
        print("=" * 80)
        print(f"Overall Pass: {results['overall_pass']}")
        print(f"Naive IR: {results['integrity']['naive_ir']:.4f}")
        print(f"NW IR: {results['integrity']['nw_ir']:.4f}")
        print(f"Trade Replay IR: {results['integrity']['trade_replay_ir']:.4f}")
        print(f"Rolling IR: {results['integrity']['rolling_ir']:.4f}")
        print(f"Max Divergence: {results['integrity']['max_divergence']:.4f}")
        print("=" * 80)

    except Exception as e:
        logger.error(f"IR integrity fix test failed: {e}")
        raise


if __name__ == "__main__":
    main()
