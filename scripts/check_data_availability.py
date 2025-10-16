#!/usr/bin/env python3
"""
Data Availability Checker
=========================

Verifies that we have data available from January 2023 onwards for all symbols.
Checks data freshness and completeness for the expanded universe.
"""

import sys
import logging
import pandas as pd
import numpy as np
from pathlib import Path
from datetime import datetime, timezone, timedelta
from typing import Dict, Any, List
import json

# Add project root to path
sys.path.append(str(Path(__file__).parent.parent))

from core_functionality.backtest_config import BacktestConfigManager
from core_functionality.data_pipeline import create_data_pipeline, DataConfig

# Setup logging
logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


def check_data_availability():
    """Check data availability from January 2023 onwards."""

    print("\n" + "=" * 80)
    print("DATA AVAILABILITY CHECK - FROM JANUARY 2023 ONWARDS")
    print("=" * 80)

    config_manager = BacktestConfigManager()
    config = config_manager.get_config("debug_baseline")

    # Get symbols and dates
    symbols = config.get_symbols()
    dates = config.calculate_dates()
    start_date = dates["start_date"]
    end_date = dates["end_date"]

    print(f"Universe: {len(symbols)} symbols")
    print(f"Date Range: {start_date.strftime('%Y-%m-%d')} to {end_date.strftime('%Y-%m-%d')}")
    print(f"Total Days: {(end_date - start_date).days} days")

    # Check data availability for a sample of symbols
    sample_symbols = symbols[:20]  # Check first 20 symbols
    print(f"\nChecking data availability for {len(sample_symbols)} sample symbols...")

    data_results = {}

    for symbol in sample_symbols:
        try:
            logger.info(f"Checking data for {symbol}...")

            # Create data pipeline for this symbol (disable cache to avoid corruption)
            data_config = DataConfig(
                symbols=[symbol],
                start_date=start_date,
                end_date=end_date,
                data_source="yfinance",
                cache_enabled=False,  # Disable cache to avoid parquet corruption
                ta_only_mode=True,
                ensure_historical_data=True,
            )

            pipeline = create_data_pipeline(
                symbols=[symbol],
                start_date=start_date,
                end_date=end_date,
                ta_only_mode=True,
                ensure_historical_data=True,
            )

            # Load data
            df = pipeline.load_ohlcv_data()

            if df.empty:
                logger.warning(f"No data available for {symbol}")
                data_results[symbol] = {
                    "status": "no_data",
                    "rows": 0,
                    "start_date": None,
                    "end_date": None,
                    "missing_days": None,
                }
                continue

            # Handle MultiIndex DataFrame - extract dates from index
            if isinstance(df.index, pd.MultiIndex) and "date" in df.index.names:
                # Get unique dates from MultiIndex using numpy
                date_values = df.index.get_level_values("date").date
                df_dates = np.unique(date_values)
            elif "date" in df.columns:
                # Get unique dates from date column
                df_dates = df["date"].dt.date.unique()
            else:
                logger.warning(f"No date information found for {symbol}")
                data_results[symbol] = {
                    "status": "no_data",
                    "rows": len(df),
                    "start_date": None,
                    "end_date": None,
                    "missing_days": None,
                }
                continue

            # Convert numpy array to list and sort
            df_dates = sorted(list(df_dates))

            actual_start = df_dates[0] if df_dates else None
            actual_end = df_dates[-1] if df_dates else None

            # Calculate missing days
            expected_days = pd.date_range(start=start_date, end=end_date, freq="D")
            expected_days = [d.date() for d in expected_days]
            missing_days = len(set(expected_days) - set(df_dates))

            data_results[symbol] = {
                "status": "available",
                "rows": len(df),
                "start_date": actual_start.isoformat() if actual_start else None,
                "end_date": actual_end.isoformat() if actual_end else None,
                "missing_days": missing_days,
                "coverage_pct": ((len(expected_days) - missing_days) / len(expected_days) * 100)
                if expected_days
                else 0,
            }

            logger.info(
                f"{symbol}: {len(df)} rows, {actual_start} to {actual_end}, {missing_days} missing days"
            )

        except Exception as e:
            logger.error(f"Failed to check data for {symbol}: {e}")
            data_results[symbol] = {
                "status": "error",
                "error": str(e),
                "rows": 0,
                "start_date": None,
                "end_date": None,
                "missing_days": None,
            }

    return data_results


def display_data_summary(data_results: Dict[str, Dict[str, Any]]):
    """Display data availability summary."""

    print("\n" + "=" * 80)
    print("DATA AVAILABILITY SUMMARY")
    print("=" * 80)

    if not data_results:
        print("No data results to display")
        return

    # Calculate summary statistics
    total_symbols = len(data_results)
    available_symbols = sum(1 for r in data_results.values() if r["status"] == "available")
    no_data_symbols = sum(1 for r in data_results.values() if r["status"] == "no_data")
    error_symbols = sum(1 for r in data_results.values() if r["status"] == "error")

    print(f"Total Symbols Checked: {total_symbols}")
    print(f"Available: {available_symbols} ({available_symbols / total_symbols * 100:.1f}%)")
    print(f"No Data: {no_data_symbols} ({no_data_symbols / total_symbols * 100:.1f}%)")
    print(f"Errors: {error_symbols} ({error_symbols / total_symbols * 100:.1f}%)")

    # Display detailed results
    print(
        f"\n{'Symbol':<15} {'Status':<10} {'Rows':<8} {'Start Date':<12} {'End Date':<12} {'Missing':<8} {'Coverage':<10}"
    )
    print("-" * 80)

    for symbol, result in data_results.items():
        status = result["status"]
        rows = result["rows"]
        start_date = result["start_date"][:10] if result["start_date"] else "N/A"
        end_date = result["end_date"][:10] if result["end_date"] else "N/A"
        missing = result["missing_days"] if result["missing_days"] is not None else "N/A"
        coverage = (
            f"{result['coverage_pct']:.1f}%" if result.get("coverage_pct") is not None else "N/A"
        )

        print(
            f"{symbol:<15} {status:<10} {rows:<8} {start_date:<12} {end_date:<12} {missing:<8} {coverage:<10}"
        )

    # Key insights
    print(f"\n" + "=" * 80)
    print("KEY INSIGHTS")
    print("=" * 80)

    if available_symbols > 0:
        avg_coverage = np.mean(
            [
                r["coverage_pct"]
                for r in data_results.values()
                if r["status"] == "available" and r.get("coverage_pct") is not None
            ]
        )
        print(f"Average Data Coverage: {avg_coverage:.1f}%")

        symbols_with_good_coverage = sum(
            1
            for r in data_results.values()
            if r["status"] == "available" and r.get("coverage_pct", 0) >= 90
        )
        print(f"Symbols with >=90% Coverage: {symbols_with_good_coverage}/{available_symbols}")

    print(f"\nData Status:")
    if available_symbols == total_symbols:
        print("SUCCESS: All symbols have data available")
    elif available_symbols >= total_symbols * 0.8:
        print("WARNING: Most symbols have data (≥80%)")
    else:
        print("ERROR: Many symbols missing data (<80%)")

    print(f"\nRecommendations:")
    if available_symbols < total_symbols:
        print("• Consider fetching missing data for symbols with no data")
        print("• Check data source availability for error symbols")

    if available_symbols > 0:
        print("• Data is ready for backtesting from January 2023 onwards")
        print("• Consider running full universe backtest with available symbols")


def create_data_readiness_report(data_results: Dict[str, Dict[str, Any]]):
    """Create a data readiness report."""

    report = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "data_range": {
            "start_date": "2023-01-01",
            "end_date": "2025-10-13",
            "total_days": 1016,
        },
        "universe": {
            "total_symbols": len(data_results),
            "available_symbols": sum(
                1 for r in data_results.values() if r["status"] == "available"
            ),
            "no_data_symbols": sum(1 for r in data_results.values() if r["status"] == "no_data"),
            "error_symbols": sum(1 for r in data_results.values() if r["status"] == "error"),
        },
        "symbol_details": data_results,
    }

    # Calculate summary metrics
    available_results = [r for r in data_results.values() if r["status"] == "available"]
    if available_results:
        report["summary"] = {
            "avg_coverage_pct": np.mean(
                [r["coverage_pct"] for r in available_results if r.get("coverage_pct") is not None]
            ),
            "avg_rows_per_symbol": np.mean([r["rows"] for r in available_results]),
            "symbols_with_good_coverage": sum(
                1 for r in available_results if r.get("coverage_pct", 0) >= 90
            ),
        }

    # Save report
    Path("results").mkdir(exist_ok=True)
    with open("results/data_readiness_report.json", "w") as f:
        json.dump(report, f, indent=2)

    logger.info("Data readiness report saved to results/data_readiness_report.json")

    return report


def main():
    """Run data availability check."""
    logger.info("Starting Data Availability Check...")

    # Check data availability
    data_results = check_data_availability()

    # Display summary
    display_data_summary(data_results)

    # Create report
    report = create_data_readiness_report(data_results)

    logger.info("Data availability check completed!")

    return data_results


if __name__ == "__main__":
    main()
