# scripts/ops/run_fy_batch.py
"""
Batch runner for financial year backtests to ensure proper sample sizes.
"""

from __future__ import annotations
import argparse
import json
import logging
import subprocess
import sys
from pathlib import Path
from typing import Dict, Any, List
import pandas as pd

logger = logging.getLogger(__name__)

# Predefined financial year periods (April to March)
FINANCIAL_YEARS = {
    "FY2020": ("2019-04-01", "2020-03-31"),
    "FY2021": ("2020-04-01", "2021-03-31"),
    "FY2022": ("2021-04-01", "2022-03-31"),
    "FY2023": ("2022-04-01", "2023-03-31"),
    "FY2024": ("2023-04-01", "2024-03-31"),
    "FY2025": ("2024-04-01", "2025-03-31"),
}

# Additional test periods for shorter windows
TEST_PERIODS = {
    "Q1_2024": ("2024-01-01", "2024-03-31"),
    "Q2_2024": ("2024-04-01", "2024-06-30"),
    "Q3_2024": ("2024-07-01", "2024-09-30"),
    "Q4_2024": ("2024-10-01", "2024-12-31"),
    "H1_2024": ("2024-01-01", "2024-06-30"),
    "H2_2024": ("2024-07-01", "2024-12-31"),
}


def run_fy_backtest(
    fy_name: str,
    start_date: str,
    end_date: str,
    config_path: str,
    data_path: str,
    output_dir: str,
    dry_run: bool = False,
) -> Dict[str, Any]:
    """
    Run a single financial year backtest.

    Args:
        fy_name: Financial year name (e.g., "FY2024")
        start_date: Start date in YYYY-MM-DD format
        end_date: End date in YYYY-MM-DD format
        config_path: Path to configuration file
        data_path: Path to data file
        output_dir: Output directory
        dry_run: If True, don't actually run the backtest

    Returns:
        Result dictionary with status and metadata
    """
    result = {
        "fy_name": fy_name,
        "start_date": start_date,
        "end_date": end_date,
        "status": "pending",
        "output_dir": "",
        "report_path": "",
        "lineage_path": "",
        "error": None,
        "metadata": {},
    }

    if dry_run:
        result["status"] = "dry_run"
        return result

    try:
        # Create output directory for this FY
        fy_output_dir = Path(output_dir) / fy_name
        fy_output_dir.mkdir(parents=True, exist_ok=True)

        # Build command
        cmd = [
            sys.executable,
            "-m",
            "cli.run_wf",
            "wf",
            "--config",
            config_path,
            "--set",
            f"data.start={start_date}",
            "--set",
            f"data.end={end_date}",
            "--set",
            f"outputs.dir={fy_output_dir}",
        ]

        logger.info(f"Running {fy_name}: {start_date} to {end_date}")
        logger.info(f"Command: {' '.join(cmd)}")

        # Run the backtest
        process = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=3600,  # 1 hour timeout
        )

        if process.returncode == 0:
            result["status"] = "success"
            result["output_dir"] = str(fy_output_dir)

            # Find report and lineage files
            report_path = fy_output_dir / "latest" / "report.json"
            if report_path.exists():
                result["report_path"] = str(report_path)

                # Load report to extract metadata
                try:
                    with open(report_path, "r") as f:
                        report = json.load(f)

                    result["metadata"] = {
                        "n_days": report.get("pnl", {}).get("n_days", 0),
                        "net_ir": report.get("pnl", {}).get("net_ir", 0.0),
                        "gross_ir": report.get("pnl", {}).get("gross_ir", 0.0),
                        "costs_applied": report.get("meta", {}).get("costs_applied", False),
                        "slippage_sufficient": report.get("gates", {})
                        .get("costs", {})
                        .get("slippage_data_sufficient", False),
                        "data_source": report.get("sections", {})
                        .get("ops", {})
                        .get("data_source", {})
                        .get("data_source", "unknown"),
                    }
                except Exception as e:
                    logger.warning(f"Failed to parse report for {fy_name}: {e}")

            lineage_path = fy_output_dir / "latest" / "lineage.json"
            if lineage_path.exists():
                result["lineage_path"] = str(lineage_path)

        else:
            result["status"] = "failed"
            result["error"] = f"Command failed with return code {process.returncode}"
            if process.stderr:
                result["error"] += f"\nStderr: {process.stderr}"
            if process.stdout:
                result["error"] += f"\nStdout: {process.stdout}"

    except subprocess.TimeoutExpired:
        result["status"] = "timeout"
        result["error"] = "Backtest timed out after 1 hour"
    except Exception as e:
        result["status"] = "error"
        result["error"] = str(e)
        logger.error(f"Error running {fy_name}: {e}")

    return result


def run_batch(
    periods: List[str],
    config_path: str,
    data_path: str,
    output_dir: str,
    dry_run: bool = False,
    parallel: bool = False,
) -> Dict[str, Any]:
    """
    Run batch of financial year backtests.

    Args:
        periods: List of period names to run
        config_path: Path to configuration file
        data_path: Path to data file
        output_dir: Output directory
        dry_run: If True, don't actually run the backtests
        parallel: If True, run backtests in parallel (not implemented)

    Returns:
        Batch results dictionary
    """
    batch_results = {
        "total_periods": len(periods),
        "successful": 0,
        "failed": 0,
        "timeout": 0,
        "results": {},
        "summary": {},
    }

    logger.info(f"Starting batch run for {len(periods)} periods")

    for period in periods:
        if period in FINANCIAL_YEARS:
            start_date, end_date = FINANCIAL_YEARS[period]
        elif period in TEST_PERIODS:
            start_date, end_date = TEST_PERIODS[period]
        else:
            logger.error(f"Unknown period: {period}")
            batch_results["results"][period] = {
                "status": "error",
                "error": f"Unknown period: {period}",
            }
            batch_results["failed"] += 1
            continue

        result = run_fy_backtest(
            period, start_date, end_date, config_path, data_path, output_dir, dry_run
        )

        batch_results["results"][period] = result

        # Update counters
        if result["status"] == "success":
            batch_results["successful"] += 1
        elif result["status"] == "timeout":
            batch_results["timeout"] += 1
        else:
            batch_results["failed"] += 1

    # Generate summary
    batch_results["summary"] = {
        "success_rate": batch_results["successful"] / batch_results["total_periods"]
        if batch_results["total_periods"] > 0
        else 0.0,
        "avg_n_days": 0.0,
        "avg_net_ir": 0.0,
        "costs_applied_count": 0,
        "slippage_sufficient_count": 0,
    }

    # Calculate averages from successful runs
    successful_results = [r for r in batch_results["results"].values() if r["status"] == "success"]
    if successful_results:
        n_days = [r["metadata"].get("n_days", 0) for r in successful_results]
        net_irs = [r["metadata"].get("net_ir", 0.0) for r in successful_results]

        batch_results["summary"]["avg_n_days"] = sum(n_days) / len(n_days)
        batch_results["summary"]["avg_net_ir"] = sum(net_irs) / len(net_irs)
        batch_results["summary"]["costs_applied_count"] = sum(
            1 for r in successful_results if r["metadata"].get("costs_applied", False)
        )
        batch_results["summary"]["slippage_sufficient_count"] = sum(
            1 for r in successful_results if r["metadata"].get("slippage_sufficient", False)
        )

    return batch_results


def main():
    """Main entry point for the batch runner."""
    parser = argparse.ArgumentParser(description="Run batch financial year backtests")
    parser.add_argument(
        "--periods",
        nargs="+",
        default=list(FINANCIAL_YEARS.keys()),
        help="Periods to run (default: all financial years)",
    )
    parser.add_argument(
        "--config", default="overrides/best_nse.yaml", help="Configuration file path"
    )
    parser.add_argument("--data", default="data/latest.parquet", help="Data file path")
    parser.add_argument("--output", default="outputs/fy_batch", help="Output directory")
    parser.add_argument("--dry-run", action="store_true", help="Don't actually run backtests")
    parser.add_argument(
        "--parallel", action="store_true", help="Run backtests in parallel (not implemented)"
    )
    parser.add_argument("--verbose", "-v", action="store_true", help="Enable verbose logging")

    args = parser.parse_args()

    # Setup logging
    log_level = logging.DEBUG if args.verbose else logging.INFO
    logging.basicConfig(
        level=log_level, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    )

    # Run batch
    results = run_batch(
        periods=args.periods,
        config_path=args.config,
        data_path=args.data,
        output_dir=args.output,
        dry_run=args.dry_run,
        parallel=args.parallel,
    )

    # Save batch results
    output_path = Path(args.output)
    output_path.mkdir(parents=True, exist_ok=True)

    results_file = output_path / "batch_results.json"
    with open(results_file, "w") as f:
        json.dump(results, f, indent=2, default=str)

    # Print summary
    print(f"\nBatch Results Summary:")
    print(f"Total periods: {results['total_periods']}")
    print(f"Successful: {results['successful']}")
    print(f"Failed: {results['failed']}")
    print(f"Timeout: {results['timeout']}")
    print(f"Success rate: {results['summary']['success_rate']:.1%}")

    if results["successful"] > 0:
        print(f"Average days: {results['summary']['avg_n_days']:.0f}")
        print(f"Average Net IR: {results['summary']['avg_net_ir']:.2f}")
        print(f"Costs applied: {results['summary']['costs_applied_count']}/{results['successful']}")
        print(
            f"Slippage sufficient: {results['summary']['slippage_sufficient_count']}/{results['successful']}"
        )

    print(f"\nResults saved to: {results_file}")

    # Exit with error code if any failed
    if results["failed"] > 0 or results["timeout"] > 0:
        sys.exit(1)


if __name__ == "__main__":
    main()
