#!/usr/bin/env python3
"""
Relaxed Backtest Runner
Runs backtests with relaxed parameters to compare with strict configuration
"""

import sys
import logging
from pathlib import Path
from datetime import datetime, timezone
import pandas as pd
from concurrent.futures import ThreadPoolExecutor, as_completed
import threading

# Add project root to path
sys.path.append(str(Path(__file__).parent.parent))

from core_functionality.backtest_config import BacktestConfigManager
from core_functionality.ta_only_backtest import create_ta_backtest

# Setup logging
logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


def run_relaxed_backtest(quarter_name, start_date_str, end_date_str):
    """Run backtest for a specific quarter with relaxed parameters."""
    thread_id = threading.current_thread().name
    logger.info(f"[{thread_id}] Running RELAXED backtest for {quarter_name}...")

    try:
        # Load relaxed configuration
        config_manager = BacktestConfigManager()
        config = config_manager.get_config("debug_relaxed")

        if not config:
            raise ValueError("Failed to load debug_relaxed configuration")

        # Get symbols from config
        symbols = config.get_symbols()

        # Override dates for this quarter
        start_date = datetime.fromisoformat(start_date_str)
        end_date = datetime.fromisoformat(end_date_str)

        # Check if dates are in the future
        now = datetime.now(timezone.utc)
        if start_date > now:
            logger.warning(f"[{thread_id}] {quarter_name} dates are in the future, skipping...")
            return {
                "quarter": quarter_name,
                "config": "debug_relaxed",
                "error": "Future dates",
                "success": False,
            }

        # Create and run backtest
        logger.info(f"[{thread_id}] Creating TA backtest for {quarter_name}...")
        backtest = create_ta_backtest(
            symbols=symbols,
            start_date=start_date,
            end_date=end_date,
        )

        logger.info(f"[{thread_id}] Running backtest for {quarter_name}...")
        results = backtest.run_ta_backtest()

        # Extract key metrics
        portfolio_df = results.get("portfolio_df")
        if portfolio_df is None or portfolio_df.empty:
            raise ValueError("No portfolio data generated")

        # Calculate metrics
        total_return = results.get("total_return", 0.0)
        sharpe_ratio = results.get("sharpe_ratio", 0.0)
        max_drawdown = results.get("max_drawdown", 0.0)
        composite_ic = results.get("composite_ic", 0.0)
        win_rate = results.get("win_rate", 0.0)
        avg_turnover = results.get("avg_turnover", 0.0)
        cost_bias = results.get("cost_bias", 0.0)

        logger.info(f"[{thread_id}] {quarter_name} RELAXED backtest completed successfully")
        logger.info(f"  Total Return: {total_return:.2%}")
        logger.info(f"  Sharpe Ratio: {sharpe_ratio:.3f}")
        logger.info(f"  Max Drawdown: {max_drawdown:.2%}")
        logger.info(f"  Composite IC: {composite_ic:.4f}")

        return {
            "quarter": quarter_name,
            "config": "debug_relaxed",
            "success": True,
            "total_return": total_return,
            "sharpe_ratio": sharpe_ratio,
            "max_drawdown": max_drawdown,
            "composite_ic": composite_ic,
            "win_rate": win_rate,
            "avg_turnover": avg_turnover,
            "cost_bias": cost_bias,
            "num_trades": len(portfolio_df),
        }

    except Exception as e:
        logger.error(f"[{thread_id}] RELAXED backtest failed for {quarter_name}: {e}")
        return {
            "quarter": quarter_name,
            "config": "debug_relaxed",
            "error": str(e),
            "success": False,
        }


def print_relaxed_summary(results):
    """Print summary of relaxed backtest results."""
    print("\n" + "=" * 80)
    print("RELAXED BACKTEST RESULTS SUMMARY")
    print("=" * 80)

    successful_results = [r for r in results if r["success"]]
    failed_results = [r for r in results if not r["success"]]

    if successful_results:
        print(f"\n✅ SUCCESSFUL QUARTERS: {len(successful_results)}")
        print("-" * 60)

        for result in successful_results:
            print(
                f"{result['quarter']:<20} | "
                f"Return: {result['total_return']:>8.2%} | "
                f"Sharpe: {result['sharpe_ratio']:>6.3f} | "
                f"DD: {result['max_drawdown']:>6.2%} | "
                f"IC: {result['composite_ic']:>7.4f}"
            )

        # Calculate aggregate metrics
        avg_return = sum(r["total_return"] for r in successful_results) / len(successful_results)
        avg_sharpe = sum(r["sharpe_ratio"] for r in successful_results) / len(successful_results)
        avg_drawdown = sum(r["max_drawdown"] for r in successful_results) / len(successful_results)
        avg_ic = sum(r["composite_ic"] for r in successful_results) / len(successful_results)

        print("-" * 60)
        print(
            f"{'AVERAGE':<20} | "
            f"Return: {avg_return:>8.2%} | "
            f"Sharpe: {avg_sharpe:>6.3f} | "
            f"DD: {avg_drawdown:>6.2%} | "
            f"IC: {avg_ic:>7.4f}"
        )

        # Count positive quarters
        positive_quarters = sum(1 for r in successful_results if r["total_return"] > 0)
        print(
            f"\n📊 POSITIVE QUARTERS: {positive_quarters}/{len(successful_results)} ({positive_quarters / len(successful_results):.1%})"
        )

    if failed_results:
        print(f"\n❌ FAILED QUARTERS: {len(failed_results)}")
        print("-" * 60)
        for result in failed_results:
            print(f"{result['quarter']:<20} | ERROR: {result['error']}")

    print("=" * 80)


def main():
    """Run relaxed backtests for all quarters."""
    logger.info("Starting RELAXED Quarterly Backtest Analysis...")

    # Define quarters to test (Q3 & Q4 2024, plus Q1-Q3 2025)
    quarters = [
        ("Q3 2024 (Jul-Sep)", "2024-07-01T00:00:00+00:00", "2024-09-30T23:59:59+00:00"),
        ("Q4 2024 (Oct-Dec)", "2024-10-01T00:00:00+00:00", "2024-12-31T23:59:59+00:00"),
        ("Q1 2025 (Jan-Mar)", "2025-01-01T00:00:00+00:00", "2025-03-31T23:59:59+00:00"),
        ("Q2 2025 (Apr-Jun)", "2025-04-01T00:00:00+00:00", "2025-06-30T23:59:59+00:00"),
        ("Q3 2025 (Jul-Sep)", "2025-07-01T00:00:00+00:00", "2025-09-30T23:59:59+00:00"),
    ]

    results = []

    # Run backtests in parallel
    logger.info("Running RELAXED backtests in parallel...")
    with ThreadPoolExecutor(max_workers=4) as executor:
        # Submit all backtests
        future_to_quarter = {
            executor.submit(run_relaxed_backtest, quarter_name, start_date, end_date): quarter_name
            for quarter_name, start_date, end_date in quarters
        }

        # Collect results as they complete
        for future in as_completed(future_to_quarter):
            quarter_name = future_to_quarter[future]
            try:
                result = future.result()
                results.append(result)

                if result["success"]:
                    logger.info(f"[SUCCESS] {quarter_name} RELAXED backtest completed")
                    logger.info(f"  Total Return: {result['total_return']:.2%}")
                    logger.info(f"  Sharpe Ratio: {result['sharpe_ratio']:.3f}")
                    logger.info(f"  Max Drawdown: {result['max_drawdown']:.2%}")
                    logger.info(f"  Composite IC: {result['composite_ic']:.4f}")
                else:
                    logger.error(f"[FAILED] {quarter_name}: {result['error']}")

                logger.info("-" * 60)
            except Exception as e:
                logger.error(f"Exception in {quarter_name}: {e}")
                results.append(
                    {
                        "quarter": quarter_name,
                        "config": "debug_relaxed",
                        "error": str(e),
                        "success": False,
                    }
                )

    # Print summary
    print_relaxed_summary(results)

    logger.info("RELAXED backtest analysis completed!")


if __name__ == "__main__":
    main()
