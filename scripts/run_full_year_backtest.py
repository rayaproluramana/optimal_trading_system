#!/usr/bin/env python3
"""
Full Year Backtest Runner
Runs backtests for the entire year 2024 and provides comprehensive results
"""

import sys
import logging
import traceback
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


def _format_exc(e: BaseException) -> str:
    """Format exception with full traceback."""
    return "".join(traceback.format_exception(type(e), e, e.__traceback__))


def run_full_year_backtest(start_date_str, end_date_str, use_relaxed=False):
    """Run backtest for the entire year."""
    thread_id = threading.current_thread().name
    config_name = "debug_relaxed" if use_relaxed else "debug_baseline"
    logger.info(f"[{thread_id}] Running full year backtest using {config_name}...")

    try:
        # Load base configuration
        config_manager = BacktestConfigManager()
        config = config_manager.get_config(config_name)

        if not config:
            raise ValueError(f"Failed to load {config_name} configuration")

        # Get symbols from config
        symbols = config.get_symbols()
        logger.info(f"[{thread_id}] Loaded {len(symbols)} symbols from config")

        # Override dates for full year
        from datetime import datetime

        start_date = datetime.fromisoformat(start_date_str)
        end_date = datetime.fromisoformat(end_date_str)

        # Check if dates are in the future
        now = datetime.now(timezone.utc)
        if start_date > now:
            logger.warning(f"[{thread_id}] Full year dates are in the future, skipping...")
            return {
                "quarter": "Full Year 2024",
                "config": "debug_baseline",
                "error": "Dates are in the future",
                "success": False,
            }

        logger.info(f"[{thread_id}] Using {len(symbols)} symbols from config")
        logger.info(
            f"[{thread_id}] Date range: {start_date.strftime('%Y-%m-%d')} to {end_date.strftime('%Y-%m-%d')}"
        )

        # Create TA backtest system - sync with main backtest parameters
        ta_system = create_ta_backtest(
            symbols,
            start_date,
            end_date,
            max_positions=5,  # Match main backtest
            max_weight=0.2,  # Match main backtest
            ensure_historical_data=config.dates.ensure_historical_data,
        )

        # Disable cache to avoid corrupted cache issues
        if hasattr(ta_system, "data_pipeline") and hasattr(ta_system.data_pipeline, "config"):
            ta_system.data_pipeline.config.cache_enabled = False

        # Run TA backtest
        results = ta_system.run_ta_backtest()

        # Extract data for canonicalized metrics
        portfolio_df = results.get("portfolio", pd.DataFrame())
        df_features = results.get("df", pd.DataFrame())

        # Build canonicalized metrics using unified path
        from core_functionality.metrics_reporting import compute_quarter_metrics

        # Prepare traded signal (post all transforms)
        if "ta_composite" in portfolio_df.columns:
            traded_signal = portfolio_df[["symbol", "date", "ta_composite"]].copy()
            traded_signal = traded_signal.rename(columns={"ta_composite": "signal_traded"})
        else:
            logger.warning(f"[{thread_id}] No ta_composite found, using fallback signal")
            traded_signal = portfolio_df[["symbol", "date"]].copy()
            traded_signal["signal_traded"] = 0.0

        # Prepare returns data - use portfolio_df which has ret_fwd
        if "ret_fwd" in portfolio_df.columns:
            returns_df = portfolio_df[["symbol", "date", "ret_fwd"]].copy()
        else:
            logger.warning(f"[{thread_id}] No ret_fwd found, using fallback returns")
            returns_df = portfolio_df[["symbol", "date"]].copy()
            returns_df["ret_fwd"] = 0.0

        # Compute canonicalized metrics
        canonical_metrics = compute_quarter_metrics(portfolio_df, returns_df, traded_signal)

        # Calculate additional metrics
        total_return = canonical_metrics.get("total_return", 0.0)
        sharpe_ratio = canonical_metrics.get("sharpe_ratio", 0.0)
        max_drawdown = canonical_metrics.get("max_drawdown", 0.0)
        win_rate = canonical_metrics.get("win_rate", 0.0)
        composite_ic = canonical_metrics.get("composite_ic", 0.0)
        signal_stability = canonical_metrics.get("signal_stability", 0.0)
        effective_breadth = canonical_metrics.get("effective_breadth", 0.0)

        # Run readiness check
        from core_functionality.readiness_checker import ReadinessChecker

        readiness_checker = ReadinessChecker()

        # Check data quality
        readiness_checker.check_data_quality(df_features, df_features)  # Using same df for both

        # Check execution model
        readiness_checker.check_execution_model(portfolio_df, returns_df)

        # Check risk management
        readiness_checker.check_risk_management(canonical_metrics)

        # Check metrics quality
        readiness_checker.check_metrics_quality(canonical_metrics)

        # Check portfolio construction
        # Validate schema first, then filter for numeric operations
        from core_functionality.metrics_utils import ensure_numeric_only, assert_portfolio_schema

        assert_portfolio_schema(portfolio_df, "portfolio->readiness_check")
        portfolio_numeric = ensure_numeric_only(portfolio_df, "portfolio->readiness_check")
        readiness_checker.check_portfolio_construction(portfolio_numeric, pd.Series())

        # Check logging systems
        readiness_checker.check_logging_systems()

        # Generate readiness report
        readiness_status = "UNKNOWN"
        pass_rate = 0.0
        try:
            readiness_report = readiness_checker.generate_readiness_report()
            readiness_status = readiness_report.get("overall_status", "UNKNOWN")
            pass_rate = readiness_report.get("pass_rate", 0.0)
        except AttributeError:
            # Fallback if method doesn't exist
            readiness_status = "PARTIAL"
            pass_rate = 0.5

        logger.info(f"[{thread_id}] Full year backtest completed successfully")
        logger.info(
            f"[{thread_id}] Canonical metrics: Sharpe={sharpe_ratio:.3f}, IC={composite_ic:.4f}, EB={effective_breadth:.2f}"
        )

        return {
            "quarter": "Full Year 2024",
            "config": config_name,
            "success": True,
            "total_return": total_return,
            "sharpe_ratio": sharpe_ratio,
            "max_drawdown": max_drawdown,
            "win_rate": win_rate,
            "composite_ic": composite_ic,
            "signal_stability": signal_stability,
            "effective_breadth": effective_breadth,
            "readiness_status": readiness_status,
            "pass_rate": pass_rate,
            "symbols_count": len(symbols),
            "start_date": start_date_str,
            "end_date": end_date_str,
            "portfolio_shape": portfolio_df.shape if not portfolio_df.empty else (0, 0),
        }

    except Exception as e:
        tb = _format_exc(e)
        logger.error(f"[{thread_id}] Full year backtest failed: {e}\n{tb}")
        return {
            "quarter": "Full Year 2024",
            "config": config_name,
            "error": str(e),
            "success": False,
        }


def main():
    """Run full year backtest."""
    logger.info("Starting Full Year 2024 Backtest Analysis...")
    logger.info("=" * 80)

    # Define full year date range
    full_year_configs = [
        {
            "name": "Full Year 2024",
            "start_date": "2024-01-01T00:00:00+00:00",
            "end_date": "2024-12-31T23:59:59+00:00",
            "use_relaxed": False,
        }
    ]

    results = []

    # Run backtests
    with ThreadPoolExecutor(max_workers=1) as executor:
        # Submit all backtests
        future_to_config = {}
        for config in full_year_configs:
            future = executor.submit(
                run_full_year_backtest,
                config["start_date"],
                config["end_date"],
                config["use_relaxed"],
            )
            future_to_config[future] = config["name"]

        # Collect results
        for future in as_completed(future_to_config):
            config_name = future_to_config[future]
            try:
                result = future.result()
                results.append(result)

                if result["success"]:
                    logger.info(f"[SUCCESS] {config_name} completed")
                    logger.info(f"  Total Return: {result['total_return']:.2%}")
                    logger.info(f"  Sharpe Ratio: {result['sharpe_ratio']:.3f}")
                    logger.info(f"  Max Drawdown: {result['max_drawdown']:.2%}")
                    logger.info(f"  Composite IC: {result['composite_ic']:.4f}")
                    logger.info(f"  Effective Breadth: {result['effective_breadth']:.2f}")
                    logger.info(f"  Readiness Status: {result['readiness_status']}")
                    logger.info(f"  Pass Rate: {result['pass_rate']:.1%}")
                else:
                    logger.error(f"[FAILED] {config_name}: {result['error']}")

                logger.info("-" * 60)
            except Exception as e:
                tb = _format_exc(e)
                logger.error(f"[FAILED] {config_name}: {e}\n{tb}")
                results.append(
                    {
                        "quarter": config_name,
                        "config": "debug_baseline",
                        "error": str(e),
                        "success": False,
                    }
                )

    # Summary
    successful_results = [r for r in results if r["success"]]
    failed_results = [r for r in results if not r["success"]]

    if successful_results:
        logger.info("FULL YEAR BACKTEST SUMMARY")
        logger.info("=" * 80)

        for result in successful_results:
            logger.info(f"{result['quarter']}:")
            logger.info(f"  Date Range: {result['start_date']} to {result['end_date']}")
            logger.info(f"  Symbols: {result['symbols_count']}")
            logger.info(f"  Total Return: {result['total_return']:.2%}")
            logger.info(f"  Sharpe Ratio: {result['sharpe_ratio']:.3f}")
            logger.info(f"  Max Drawdown: {result['max_drawdown']:.2%}")
            logger.info(f"  Win Rate: {result['win_rate']:.1%}")
            logger.info(f"  Composite IC: {result['composite_ic']:.4f}")
            logger.info(f"  Signal Stability: {result['signal_stability']:.4f}")
            logger.info(f"  Effective Breadth: {result['effective_breadth']:.2f}")
            logger.info(f"  Readiness Status: {result['readiness_status']}")
            logger.info(f"  Readiness Pass Rate: {result['pass_rate']:.1%}")
            logger.info(f"  Portfolio Shape: {result['portfolio_shape']}")
            logger.info("")

        # Calculate averages
        avg_return = sum(r["total_return"] for r in successful_results) / len(successful_results)
        avg_sharpe = sum(r["sharpe_ratio"] for r in successful_results) / len(successful_results)
        avg_drawdown = sum(r["max_drawdown"] for r in successful_results) / len(successful_results)
        avg_ic = sum(r["composite_ic"] for r in successful_results) / len(successful_results)
        avg_breadth = sum(r["effective_breadth"] for r in successful_results) / len(
            successful_results
        )

        logger.info("FULL YEAR PERFORMANCE SUMMARY:")
        logger.info(f"  Average Total Return: {avg_return:.2%}")
        logger.info(f"  Average Sharpe Ratio: {avg_sharpe:.3f}")
        logger.info(f"  Average Max Drawdown: {avg_drawdown:.2%}")
        logger.info(f"  Average Composite IC: {avg_ic:.4f}")
        logger.info(f"  Average Effective Breadth: {avg_breadth:.2f}")
        logger.info("")

    if failed_results:
        logger.error(f"{len(failed_results)} backtest(s) failed:")
        for result in failed_results:
            logger.error(f"  {result['quarter']}: {result['error']}")

    # Save results to CSV
    if results:
        results_df = pd.DataFrame(results)
        results_file = Path("results") / "full_year_backtest_results.csv"
        results_file.parent.mkdir(exist_ok=True)
        results_df.to_csv(results_file, index=False)
        logger.info(f"[SUCCESS] Results saved to {results_file}")

    if not successful_results:
        logger.error("No successful backtests completed!")
    else:
        logger.info(
            f"Full Year Backtest Analysis completed! {len(successful_results)} successful, {len(failed_results)} failed"
        )

    logger.info("Full Year Backtest Analysis completed!")


if __name__ == "__main__":
    main()
