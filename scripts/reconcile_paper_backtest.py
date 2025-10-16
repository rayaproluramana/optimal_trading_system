#!/usr/bin/env python3
"""
Paper vs Backtest Reconciliation Script
=======================================

Quick reconciliation between PaperTrader results and backtest results.
Checks for calendar/fees/slippage assumption differences.
"""

import argparse
import logging
import sys
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, Tuple
import pandas as pd
import json
import numpy as np

# Add project root to path
sys.path.append(str(Path(__file__).parent.parent))

from core_functionality.paper_trader import PaperTrader
from core_functionality.backtest_config import BacktestConfigManager
from core_functionality.ta_only_backtest import create_ta_backtest

# Setup logging
logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


class ReconciliationManager:
    """Manages reconciliation between paper trading and backtest results."""

    def __init__(self, config_path: str):
        """Initialize reconciliation manager."""
        self.config_path = config_path

        # Load configuration
        self.config_manager = BacktestConfigManager()
        self.config = self.config_manager.get_config("debug_baseline")

        logger.info(f"ReconciliationManager initialized with config: {config_path}")

    def reconcile_period(
        self,
        start_date: datetime,
        end_date: datetime,
        fee_bps: float = 5.0,
        slip_bps: float = 10.0,
        rebal_freq_days: int = 5,
    ) -> Dict[str, Any]:
        """
        Reconcile paper trading vs backtest for a given period.

        Args:
            start_date: Start date for reconciliation
            end_date: End date for reconciliation
            fee_bps: Fee in basis points for paper trading
            slip_bps: Slippage in basis points for paper trading
            rebal_freq_days: Rebalancing frequency in days

        Returns:
            Dictionary with reconciliation results
        """
        logger.info(
            f"Starting reconciliation: {start_date.strftime('%Y-%m-%d')} to {end_date.strftime('%Y-%m-%d')}"
        )

        # Run backtest
        logger.info("Running Phase-1.1 backtest...")
        backtest_results = self._run_backtest(start_date, end_date)

        if "error" in backtest_results:
            logger.error(f"Backtest failed: {backtest_results['error']}")
            return {"error": "Backtest failed"}

        # Run paper trading
        logger.info("Running paper trading simulation...")
        paper_results = self._run_paper_trading(
            start_date,
            end_date,
            fee_bps,
            slip_bps,
            rebal_freq_days,
            backtest_results["portfolio_df"],
        )

        if "error" in paper_results:
            logger.error(f"Paper trading failed: {paper_results['error']}")
            return {"error": "Paper trading failed"}

        # Perform reconciliation
        logger.info("Performing reconciliation analysis...")
        reconciliation = self._perform_reconciliation(backtest_results, paper_results)

        # Print reconciliation summary
        self._print_reconciliation_summary(reconciliation)

        return reconciliation

    def _run_backtest(self, start_date: datetime, end_date: datetime) -> Dict[str, Any]:
        """Run Phase-1.1 backtest."""
        try:
            symbols = self.config.get_symbols()[:30]  # Use subset for speed

            ta_system = create_ta_backtest(
                symbols,
                start_date,
                end_date,
                max_positions=8,
                max_weight=0.15,
                ensure_historical_data=self.config.dates.ensure_historical_data,
            )

            # Disable cache for fresh data
            if hasattr(ta_system, "data_pipeline") and hasattr(ta_system.data_pipeline, "config"):
                ta_system.data_pipeline.config.cache_enabled = False

            # Run backtest
            results = ta_system.run_ta_backtest()

            portfolio_df = results.get("portfolio", pd.DataFrame())

            if portfolio_df.empty:
                return {"error": "No portfolio data from backtest"}

            # Calculate backtest metrics
            backtest_metrics = self._calculate_backtest_metrics(portfolio_df)

            return {"portfolio_df": portfolio_df, "metrics": backtest_metrics, "success": True}

        except Exception as e:
            logger.error(f"Backtest failed: {e}")
            return {"error": str(e)}

    def _run_paper_trading(
        self,
        start_date: datetime,
        end_date: datetime,
        fee_bps: float,
        slip_bps: float,
        rebal_freq_days: int,
        portfolio_df: pd.DataFrame,
    ) -> Dict[str, Any]:
        """Run paper trading simulation."""
        try:
            # Prepare data for paper trader
            weights_df = portfolio_df[["symbol", "date", "weight"]].copy()
            returns_df = portfolio_df[["symbol", "date", "ret_fwd"]].copy()
            prices_df = portfolio_df[["symbol", "date", "close"]].copy()

            # Run paper trader
            paper_trader = PaperTrader()

            summary_stats = paper_trader.run(
                start_date=start_date,
                end_date=end_date,
                config_path=self.config_path,
                weights_df=weights_df,
                returns_df=returns_df,
                prices_df=prices_df,
                out_dir="reconciliation_output",
                fee_bps=fee_bps,
                slip_bps=slip_bps,
                rebal_freq_days=rebal_freq_days,
                carry_decay=0.50,
                use_post_kelly=True,
            )

            return {"summary_stats": summary_stats, "success": True}

        except Exception as e:
            logger.error(f"Paper trading failed: {e}")
            return {"error": str(e)}

    def _calculate_backtest_metrics(self, portfolio_df: pd.DataFrame) -> Dict[str, Any]:
        """Calculate backtest metrics."""
        try:
            # Calculate daily P&L
            daily_pnl = (
                portfolio_df.groupby("date")
                .apply(lambda x: (x["weight"] * x["ret_fwd"]).sum())
                .reset_index()
            )
            daily_pnl.columns = ["date", "pnl"]

            # Basic metrics
            total_return = daily_pnl["pnl"].sum()
            volatility = daily_pnl["pnl"].std() * np.sqrt(252)
            sharpe_ratio = (daily_pnl["pnl"].mean() * 252) / volatility if volatility > 0 else 0

            # Drawdown
            cumulative_returns = (1 + daily_pnl["pnl"]).cumprod()
            running_max = cumulative_returns.expanding().max()
            drawdown = (cumulative_returns - running_max) / running_max
            max_drawdown = drawdown.min()

            # Win rate
            win_rate = (daily_pnl["pnl"] > 0).mean()

            # Turnover (simplified)
            daily_turnover = []
            dates = sorted(portfolio_df["date"].unique())

            for i in range(1, len(dates)):
                prev_date = dates[i - 1]
                curr_date = dates[i]

                prev_weights = (
                    portfolio_df[portfolio_df["date"] == prev_date]
                    .set_index("symbol")["weight"]
                    .fillna(0)
                )
                curr_weights = (
                    portfolio_df[portfolio_df["date"] == curr_date]
                    .set_index("symbol")["weight"]
                    .fillna(0)
                )

                # Align weights
                all_symbols = set(prev_weights.index) | set(curr_weights.index)
                prev_aligned = prev_weights.reindex(all_symbols).fillna(0)
                curr_aligned = curr_weights.reindex(all_symbols).fillna(0)

                turnover = 0.5 * (curr_aligned - prev_aligned).abs().sum()
                daily_turnover.append(turnover)

            avg_turnover = np.mean(daily_turnover) if daily_turnover else 0.0

            return {
                "total_return": float(total_return),
                "annualized_sharpe": float(sharpe_ratio),
                "max_drawdown": float(max_drawdown),
                "win_rate": float(win_rate),
                "avg_turnover": float(avg_turnover),
                "volatility": float(volatility),
                "trading_days": len(daily_pnl),
            }

        except Exception as e:
            logger.error(f"Failed to calculate backtest metrics: {e}")
            return {"error": str(e)}

    def _perform_reconciliation(
        self, backtest_results: Dict[str, Any], paper_results: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Perform reconciliation analysis."""

        backtest_metrics = backtest_results["metrics"]
        paper_metrics = paper_results["summary_stats"]

        # Calculate differences
        tr_diff = abs(paper_metrics["total_return_arithmetic"] - backtest_metrics["total_return"])
        sharpe_diff = abs(
            paper_metrics["annualized_sharpe"] - backtest_metrics["annualized_sharpe"]
        )
        turnover_diff = abs(paper_metrics["avg_turnover"] - backtest_metrics["avg_turnover"])

        # Check thresholds
        tr_threshold = 0.001  # 10 bps
        sharpe_threshold = 0.1
        turnover_threshold = 0.01  # 1%

        reconciliation = {
            "period": {
                "start": backtest_results["portfolio_df"]["date"].min().strftime("%Y-%m-%d"),
                "end": backtest_results["portfolio_df"]["date"].max().strftime("%Y-%m-%d"),
            },
            "backtest_metrics": backtest_metrics,
            "paper_metrics": paper_metrics,
            "differences": {
                "total_return_diff": tr_diff,
                "sharpe_diff": sharpe_diff,
                "turnover_diff": turnover_diff,
            },
            "thresholds": {
                "total_return_threshold": tr_threshold,
                "sharpe_threshold": sharpe_threshold,
                "turnover_threshold": turnover_threshold,
            },
            "checks": {
                "total_return_ok": tr_diff <= tr_threshold,
                "sharpe_ok": sharpe_diff <= sharpe_threshold,
                "turnover_ok": turnover_diff <= turnover_threshold,
            },
            "overall_status": "PASS"
            if all(
                [
                    tr_diff <= tr_threshold,
                    sharpe_diff <= sharpe_threshold,
                    turnover_diff <= turnover_threshold,
                ]
            )
            else "FAIL",
        }

        return reconciliation

    def _print_reconciliation_summary(self, reconciliation: Dict[str, Any]) -> None:
        """Print reconciliation summary."""

        logger.info("=" * 80)
        logger.info("PAPER vs BACKTEST RECONCILIATION SUMMARY")
        logger.info("=" * 80)

        period = reconciliation["period"]
        logger.info(f"Period: {period['start']} to {period['end']}")
        logger.info(f"Overall Status: {reconciliation['overall_status']}")
        logger.info("")

        # Backtest metrics
        bt = reconciliation["backtest_metrics"]
        logger.info("BACKTEST METRICS:")
        logger.info(f"  Total Return:     {bt['total_return']:.4f}")
        logger.info(f"  Annualized Sharpe: {bt['annualized_sharpe']:.3f}")
        logger.info(f"  Max Drawdown:      {bt['max_drawdown']:.4f}")
        logger.info(f"  Win Rate:          {bt['win_rate']:.2%}")
        logger.info(f"  Avg Turnover:      {bt['avg_turnover']:.2%}")
        logger.info("")

        # Paper metrics
        paper = reconciliation["paper_metrics"]
        logger.info("PAPER TRADING METRICS:")
        logger.info(f"  Total Return:     {paper['total_return_arithmetic']:.4f}")
        logger.info(f"  Annualized Sharpe: {paper['annualized_sharpe']:.3f}")
        logger.info(f"  Max Drawdown:      {paper['max_drawdown']:.4f}")
        logger.info(f"  Win Rate:          {paper['win_rate']:.2%}")
        logger.info(f"  Avg Turnover:      {paper['avg_turnover']:.2%}")
        logger.info("")

        # Differences
        diff = reconciliation["differences"]
        checks = reconciliation["checks"]
        logger.info("DIFFERENCES & CHECKS:")
        logger.info(
            f"  Total Return Diff: {diff['total_return_diff']:.4f} {'✓' if checks['total_return_ok'] else '✗'}"
        )
        logger.info(
            f"  Sharpe Diff:       {diff['sharpe_diff']:.3f} {'✓' if checks['sharpe_ok'] else '✗'}"
        )
        logger.info(
            f"  Turnover Diff:     {diff['turnover_diff']:.2%} {'✓' if checks['turnover_ok'] else '✗'}"
        )
        logger.info("")

        # Thresholds
        thresh = reconciliation["thresholds"]
        logger.info("THRESHOLDS:")
        logger.info(f"  Total Return: ≤ {thresh['total_return_threshold']:.4f}")
        logger.info(f"  Sharpe:       ≤ {thresh['sharpe_threshold']:.3f}")
        logger.info(f"  Turnover:     ≤ {thresh['turnover_threshold']:.2%}")
        logger.info("=" * 80)


def main():
    """Main CLI function."""

    parser = argparse.ArgumentParser(description="Reconcile paper trading vs backtest results")

    # Required arguments
    parser.add_argument("--config", required=True, help="Path to configuration file")
    parser.add_argument("--start", required=True, help="Start date (YYYY-MM-DD)")
    parser.add_argument("--end", required=True, help="End date (YYYY-MM-DD)")

    # Optional arguments
    parser.add_argument("--fee-bps", type=float, default=5.0, help="Fee in basis points")
    parser.add_argument("--slip-bps", type=float, default=10.0, help="Slippage in basis points")
    parser.add_argument(
        "--rebal-freq-days", type=int, default=5, help="Rebalancing frequency in days"
    )

    args = parser.parse_args()

    try:
        # Parse dates
        start_date = datetime.strptime(args.start, "%Y-%m-%d")
        end_date = datetime.strptime(args.end, "%Y-%m-%d")

        # Initialize reconciliation manager
        recon_manager = ReconciliationManager(args.config)

        # Run reconciliation
        results = recon_manager.reconcile_period(
            start_date=start_date,
            end_date=end_date,
            fee_bps=args.fee_bps,
            slip_bps=args.slip_bps,
            rebal_freq_days=args.rebal_freq_days,
        )

        if "error" in results:
            logger.error(f"Reconciliation failed: {results['error']}")
            return 1

        return 0

    except Exception as e:
        logger.error(f"Reconciliation failed: {e}")
        import traceback

        traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main())
