#!/usr/bin/env python3
"""
Quarterly Backtest Runner
Runs backtests for Q1, Q2, and Q3 of 2025 and compares results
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

# NaN-friendly formatter
import numpy as np


def _fmt(x, nd=5):
    try:
        import pandas as pd

        if (
            x is None
            or (isinstance(x, float) and np.isnan(x))
            or (hasattr(pd, "isna") and pd.isna(x))
        ):
            return "nan"
    except Exception:
        pass
    try:
        return f"{float(x):.{nd}f}"
    except Exception:
        return str(x)


from core_functionality.ta_only_backtest import create_ta_backtest

# Setup logging
logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


def fmt_metric(x, decimals=4):
    """Format metric with proper handling of NaN values."""
    if pd.isna(x):
        return "nan"
    return f"{x:.{decimals}f}"


def _format_exc(e: BaseException) -> str:
    """Format exception with full traceback."""
    return "".join(traceback.format_exception(type(e), e, e.__traceback__))


def run_quarterly_backtest(quarter_name, start_date_str, end_date_str, use_relaxed=False):
    """Run backtest for a specific quarter."""
    thread_id = threading.current_thread().name
    config_name = "debug_relaxed" if use_relaxed else "debug_baseline"
    logger.info(f"[{thread_id}] Running backtest for {quarter_name} using {config_name}...")

    try:
        # Load base configuration
        config_manager = BacktestConfigManager()
        config = config_manager.get_config(config_name)

        if not config:
            raise ValueError(f"Failed to load {config_name} configuration")

        # Get symbols from config
        symbols = config.get_symbols()

        # Override dates for this quarter
        from datetime import datetime

        start_date = datetime.fromisoformat(start_date_str)
        end_date = datetime.fromisoformat(end_date_str)

        # Check if dates are in the future
        now = datetime.now(timezone.utc)
        if start_date > now:
            logger.warning(f"[{thread_id}] {quarter_name} dates are in the future, skipping...")
            return {
                "quarter": quarter_name,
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
        readiness_report = readiness_checker.generate_report()

        logger.info(f"[{thread_id}] Readiness Status: {readiness_report['overall_status']}")
        logger.info(f"[{thread_id}] Pass Rate: {readiness_report['summary']['pass_rate']:.1%}")

        # Extract legacy metrics for compatibility
        metrics = results["metrics"]
        signal_analysis = results["signal_analysis"]

        logger.info(f"[{thread_id}] {quarter_name} completed successfully")
        # Coverage message (if available in canonical metrics)
        coverage = canonical_metrics.get("coverage", None)
        coverage_msg = (
            f" (skipped: coverage={coverage:.1%} < 50%)"
            if isinstance(coverage, (int, float)) and coverage < 0.50
            else ""
        )
        logger.info(
            f"[{thread_id}] Canonical metrics: Sharpe={_fmt(canonical_metrics['sharpe'], 5)}{coverage_msg}, IC={_fmt(canonical_metrics['ic_mean'], 4)}, EB={_fmt(canonical_metrics['eb_mean'], 2)}"
        )

        # Return results with canonicalized metrics
        return {
            "quarter": quarter_name,
            "config": "debug_baseline",
            "symbols_count": len(symbols),
            "date_range": f"{start_date.strftime('%Y-%m-%d')} to {end_date.strftime('%Y-%m-%d')}",
            "total_return": canonical_metrics["total_return"],
            "sharpe_ratio": canonical_metrics["sharpe"],
            "max_drawdown": canonical_metrics["max_drawdown"],  # Now using robust calculation
            "win_rate": metrics.get("win_rate", 0),  # Keep legacy for now
            "avg_daily_return": metrics.get("avg_daily_return", "N/A"),
            "volatility": metrics.get("volatility", "N/A"),
            "avg_positions": metrics.get("avg_positions", "N/A"),
            "avg_weight": metrics.get("avg_weight", "N/A"),
            "avg_turnover": metrics.get("avg_turnover", "N/A"),
            "avg_cost": metrics.get("avg_cost", "N/A"),
            "net_gross_ratio": metrics.get("net_gross_ratio", "N/A"),
            "cost_bias": metrics.get("cost_bias", "N/A"),
            "composite_ic": canonical_metrics["ic_mean"],
            "signal_stability": signal_analysis.get("signal_stability", 0),
            "observations": signal_analysis.get("observations", 0),
            "exposure_active_pct": metrics.get("exposure_active_pct", "N/A"),
            "median_k": metrics.get("median_k", "N/A"),
            "days_with_exposure": metrics.get("days_with_exposure", "N/A"),
            "effective_breadth": canonical_metrics["eb_mean"],
            "coverage_days": canonical_metrics["coverage_days"],
            "nonzero_days": canonical_metrics["nonzero_days"],
            "coverage_aligned": canonical_metrics.get("coverage_aligned", "N/A"),
            "median_gross": canonical_metrics.get("median_gross", "N/A"),
            "nonzero_pnl_days": canonical_metrics.get("nonzero_pnl_days", "N/A"),
            "fallback_reason": canonical_metrics.get("fallback_reason", "N/A"),
            "readiness_status": readiness_report["overall_status"],
            "readiness_pass_rate": readiness_report["summary"]["pass_rate"],
            "success": True,
        }

    except Exception as e:
        tb = _format_exc(e)
        logger.error(f"[{thread_id}] Backtest failed for {quarter_name}: {e}\n{tb}")
        return {
            "quarter": quarter_name,
            "config": "debug_baseline",
            "error": str(e),
            "success": False,
        }


def main():
    """Run backtests for all quarters and compare results."""
    logger.info("Starting Quarterly Backtest Analysis...")

    # Define quarters to test (Q1-Q4 2024 - historical data only)
    quarters = [
        ("Q1 2024 (Jan-Mar)", "2024-01-01T00:00:00+00:00", "2024-03-31T23:59:59+00:00"),
        ("Q2 2024 (Apr-Jun)", "2024-04-01T00:00:00+00:00", "2024-06-30T23:59:59+00:00"),
        ("Q3 2024 (Jul-Sep)", "2024-07-01T00:00:00+00:00", "2024-09-30T23:59:59+00:00"),
        ("Q4 2024 (Oct-Dec)", "2024-10-14T00:00:00+00:00", "2024-12-31T23:59:59+00:00"),
    ]

    results = []

    # Run backtests in parallel
    logger.info("Running backtests in parallel...")
    with ThreadPoolExecutor(max_workers=4) as executor:
        # Submit all backtests
        future_to_quarter = {
            executor.submit(
                run_quarterly_backtest, quarter_name, start_date, end_date
            ): quarter_name
            for quarter_name, start_date, end_date in quarters
        }

        # Collect results as they complete
        for future in as_completed(future_to_quarter):
            quarter_name = future_to_quarter[future]
            try:
                result = future.result()
                results.append(result)

                if result["success"]:
                    logger.info(f"[SUCCESS] {quarter_name} completed")
                    logger.info(f"  Total Return: {result['total_return']:.2%}")
                    logger.info(f"  Sharpe Ratio: {fmt_metric(result['sharpe_ratio'], 5)}")
                    logger.info(f"  Max Drawdown: {result['max_drawdown']:.2%}")
                    logger.info(f"  Composite IC: {fmt_metric(result['composite_ic'], 4)}")
                else:
                    logger.error(f"[FAILED] {quarter_name}: {result['error']}")

                logger.info("-" * 60)
            except Exception as e:
                tb = _format_exc(e)
                logger.error(f"[FAILED] {quarter_name}: {e}\n{tb}")
                results.append(
                    {
                        "quarter": quarter_name,
                        "config": "debug_baseline",
                        "error": str(e),
                        "success": False,
                    }
                )

    # Create summary DataFrame
    successful_results = [r for r in results if r["success"]]

    if successful_results:
        df = pd.DataFrame(successful_results)

        # Display summary
        logger.info("QUARTERLY BACKTEST SUMMARY")
        logger.info("=" * 80)

        for _, row in df.iterrows():
            logger.info(f"{row['quarter']}:")
            logger.info(f"  Date Range: {row['date_range']}")
            logger.info(f"  Symbols: {row['symbols_count']}")
            logger.info(f"  Total Return: {row['total_return']:.2%}")
            logger.info(f"  Sharpe Ratio: {fmt_metric(row['sharpe_ratio'], 5)}")
            logger.info(f"  Max Drawdown: {row['max_drawdown']:.2%}")
            logger.info(f"  Win Rate: {row['win_rate']:.2%}")
            logger.info(f"  Composite IC: {fmt_metric(row['composite_ic'], 4)}")
            logger.info(f"  Signal Stability: {fmt_metric(row['signal_stability'], 4)}")
            logger.info(f"  Effective Breadth: {fmt_metric(row['effective_breadth'], 2)}")
            logger.info(f"  Coverage Aligned: {fmt_metric(row['coverage_aligned'], 3)}")
            logger.info(f"  Median Gross: {fmt_metric(row['median_gross'], 3)}")
            logger.info(f"  Nonzero PnL Days: {fmt_metric(row['nonzero_pnl_days'], 3)}")
            logger.info(f"  Fallback Reason: {row['fallback_reason']}")
            logger.info(f"  Readiness Status: {row['readiness_status']}")
            logger.info(f"  Readiness Pass Rate: {row['readiness_pass_rate']:.1%}")
            logger.info("")

        # Calculate averages
        avg_return = df["total_return"].mean()
        avg_sharpe = df["sharpe_ratio"].mean()
        avg_drawdown = df["max_drawdown"].mean()
        avg_ic = df["composite_ic"].mean()

        logger.info("AVERAGE PERFORMANCE ACROSS QUARTERS:")
        logger.info(f"  Average Total Return: {avg_return:.2%}")
        logger.info(f"  Average Sharpe Ratio: {fmt_metric(avg_sharpe, 5)}")
        logger.info(f"  Average Max Drawdown: {avg_drawdown:.2%}")
        logger.info(f"  Average Composite IC: {fmt_metric(avg_ic, 4)}")

        # Save results to CSV
        output_file = Path("results/quarterly_backtest_results.csv")
        output_file.parent.mkdir(exist_ok=True)
        df.to_csv(output_file, index=False, na_rep="nan")
        logger.info(f"\n[SUCCESS] Results saved to {output_file}")

    else:
        logger.error("No successful backtests completed!")

    logger.info("Quarterly Backtest Analysis completed!")


if __name__ == "__main__":
    main()
