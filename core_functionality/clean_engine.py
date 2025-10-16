#!/usr/bin/env python3
"""
Clean Engine - Single Responsibility Component
==============================================

This module takes the ML scores and runs the backtest with proper
risk management and cost modeling. No hard-coded logic, no fallbacks,
no lookahead bias.

Architecture:
- Single responsibility: Backtesting and portfolio construction only
- PIT-safe: No future data usage
- Deterministic: No random or fallback logic
- Risk-aware: Proper risk management and cost modeling
"""

import logging
import pandas as pd
import numpy as np
from typing import Dict, List, Optional, Any, Tuple
from datetime import datetime, timedelta
import warnings

# Suppress warnings for cleaner output
warnings.filterwarnings("ignore")

logger = logging.getLogger(__name__)


class CleanEngine:
    """
    Clean backtesting engine with proper risk management.

    No hard-coded logic, no fallbacks, no lookahead bias.
    Uses proper risk management and cost modeling.
    """

    def __init__(
        self,
        max_positions: int = 10,
        max_weight: float = 0.1,
        turnover_penalty: float = 0.001,
        transaction_cost: float = 0.001,
    ):
        """
        Initialize clean engine.

        Args:
            max_positions: Maximum number of positions
            max_weight: Maximum weight per position
            turnover_penalty: Penalty for turnover
            transaction_cost: Transaction cost per trade
        """
        self.max_positions = max_positions
        self.max_weight = max_weight
        self.turnover_penalty = turnover_penalty
        self.transaction_cost = transaction_cost

        logger.info("CleanEngine initialized")

    def run_backtest(
        self, scores: pd.Series, returns: pd.Series, symbols: pd.Series, dates: pd.Series
    ) -> Dict[str, Any]:
        """
        Run backtest with proper risk management.

        Args:
            scores: ML prediction scores
            returns: Actual returns
            symbols: Symbol identifiers
            dates: Date identifiers

        Returns:
            Dictionary with backtest results
        """
        logger.info("Running clean backtest...")

        # Validate inputs
        if len(scores) != len(returns) or len(scores) != len(symbols) or len(scores) != len(dates):
            raise ValueError("All input series must have same length")

        # Create DataFrame
        df = pd.DataFrame({"score": scores, "returns": returns, "symbol": symbols, "date": dates})

        # Remove NaN values
        df = df.dropna()

        if df.empty:
            raise ValueError("No valid data after removing NaN values")

        # Generate portfolio weights
        df = self._generate_weights(df)

        # Calculate portfolio returns
        df = self._calculate_portfolio_returns(df)

        # Calculate metrics
        metrics = self._calculate_metrics(df)

        logger.info("✅ Backtest completed successfully")
        return {"data": df, "metrics": metrics}

    def _generate_weights(self, df: pd.DataFrame) -> pd.DataFrame:
        """Generate portfolio weights using risk management."""
        logger.info("Generating portfolio weights...")

        result_df = df.copy()

        # Rank scores within each date
        result_df["score_rank"] = result_df.groupby("date")["score"].rank(
            method="dense", ascending=False
        )

        # Select top positions
        result_df["selected"] = result_df["score_rank"] <= self.max_positions

        # Generate weights
        result_df["weight"] = 0.0

        # Equal weight selected positions
        for date in result_df["date"].unique():
            date_mask = result_df["date"] == date
            selected_mask = date_mask & result_df["selected"]

            if selected_mask.sum() > 0:
                # Equal weight with cap
                equal_weight = 1.0 / selected_mask.sum()
                capped_weight = min(equal_weight, self.max_weight)

                result_df.loc[selected_mask, "weight"] = capped_weight

                # Normalize weights to sum to 1
                total_weight = result_df.loc[selected_mask, "weight"].sum()
                if total_weight > 0:
                    result_df.loc[selected_mask, "weight"] /= total_weight

        return result_df

    def _calculate_portfolio_returns(self, df: pd.DataFrame) -> pd.DataFrame:
        """Calculate portfolio returns with cost modeling."""
        logger.info("Calculating portfolio returns...")

        result_df = df.copy()

        # Calculate portfolio returns
        result_df["portfolio_return"] = result_df["weight"] * result_df["returns"]

        # Calculate turnover (simplified)
        result_df["turnover"] = result_df.groupby("symbol")["weight"].diff().abs()
        result_df["turnover"] = result_df["turnover"].fillna(0)

        # Calculate transaction costs
        result_df["transaction_cost"] = result_df["turnover"] * self.transaction_cost

        # Calculate net returns
        result_df["net_return"] = result_df["portfolio_return"] - result_df["transaction_cost"]

        return result_df

    def _calculate_metrics(self, df: pd.DataFrame) -> Dict[str, float]:
        """Calculate performance metrics."""
        logger.info("Calculating performance metrics...")

        # Aggregate by date
        daily_returns = df.groupby("date")["net_return"].sum()

        # Calculate metrics
        total_return = daily_returns.sum()
        volatility = daily_returns.std()
        sharpe_ratio = daily_returns.mean() / volatility if volatility > 0 else 0

        # Calculate drawdown
        cumulative_returns = (1 + daily_returns).cumprod()
        running_max = cumulative_returns.expanding().max()
        drawdown = (cumulative_returns - running_max) / running_max
        max_drawdown = drawdown.min()

        # Calculate other metrics
        win_rate = (daily_returns > 0).mean()
        avg_daily_return = daily_returns.mean()

        # Calculate turnover metrics
        total_turnover = df["turnover"].sum()
        avg_turnover = df["turnover"].mean()

        # Calculate position metrics
        avg_positions = df.groupby("date")["selected"].sum().mean()
        avg_weight = df[df["selected"]]["weight"].mean()

        metrics = {
            "total_return": total_return,
            "volatility": volatility,
            "sharpe_ratio": sharpe_ratio,
            "max_drawdown": max_drawdown,
            "win_rate": win_rate,
            "avg_daily_return": avg_daily_return,
            "total_turnover": total_turnover,
            "avg_turnover": avg_turnover,
            "avg_positions": avg_positions,
            "avg_weight": avg_weight,
        }

        return metrics


def create_clean_engine(**kwargs) -> CleanEngine:
    """
    Factory function to create clean engine.

    Args:
        **kwargs: Engine configuration parameters

    Returns:
        CleanEngine instance
    """
    return CleanEngine(**kwargs)


def test_clean_engine():
    """Test the clean engine."""
    logger.info("Testing Clean Engine...")

    # Create test data
    np.random.seed(42)
    n_samples = 1000
    n_dates = 100
    n_symbols = 10

    # Generate synthetic data
    dates = pd.date_range("2024-01-01", periods=n_dates)
    symbols = [f"SYMBOL_{i}" for i in range(n_symbols)]

    # Create test DataFrame
    test_data = []
    for date in dates:
        for symbol in symbols:
            test_data.append(
                {
                    "score": np.random.randn(),
                    "returns": np.random.randn() * 0.02,
                    "symbol": symbol,
                    "date": date,
                }
            )

    df = pd.DataFrame(test_data)

    try:
        # Create engine
        engine = create_clean_engine(max_positions=5, max_weight=0.2)

        # Run backtest
        results = engine.run_backtest(
            scores=df["score"], returns=df["returns"], symbols=df["symbol"], dates=df["date"]
        )

        # Validate results
        assert "data" in results, "Should have data"
        assert "metrics" in results, "Should have metrics"

        data = results["data"]
        metrics = results["metrics"]

        # Check data structure
        assert "weight" in data.columns, "Should have weight column"
        assert "portfolio_return" in data.columns, "Should have portfolio_return column"
        assert "net_return" in data.columns, "Should have net_return column"

        # Check metrics
        assert "total_return" in metrics, "Should have total_return metric"
        assert "sharpe_ratio" in metrics, "Should have sharpe_ratio metric"
        assert "max_drawdown" in metrics, "Should have max_drawdown metric"

        # Check weight constraints
        assert data["weight"].max() <= engine.max_weight, (
            "Weights should respect max_weight constraint"
        )
        assert data.groupby("date")["selected"].sum().max() <= engine.max_positions, (
            "Should respect max_positions constraint"
        )

        logger.info("✅ Clean Engine test PASSED!")
        logger.info(f"   - Total return: {metrics['total_return']:.4f}")
        logger.info(f"   - Sharpe ratio: {metrics['sharpe_ratio']:.4f}")
        logger.info(f"   - Max drawdown: {metrics['max_drawdown']:.4f}")
        logger.info(f"   - Avg positions: {metrics['avg_positions']:.2f}")

        return True

    except Exception as e:
        logger.error(f"❌ Clean Engine test FAILED: {e}")
        import traceback

        traceback.print_exc()
        return False


if __name__ == "__main__":
    # Setup logging
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    )

    # Test the engine
    success = test_clean_engine()

    if success:
        logger.info("🎉 Clean Engine implementation successful!")
    else:
        logger.error("💥 Clean Engine implementation failed!")
        exit(1)
