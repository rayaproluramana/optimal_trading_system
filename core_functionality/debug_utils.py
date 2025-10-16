#!/usr/bin/env python3
"""
Debug Utilities
================

Consolidated debug functionality for troubleshooting backtesting issues.
Merged from various debug scripts in the scripts/ folder.
"""

import pandas as pd
import numpy as np
import sys
import logging
from pathlib import Path
from typing import Dict, List, Any, Optional, Tuple
import yaml
import json

logger = logging.getLogger(__name__)


class DebugUtilities:
    """Consolidated debug utilities."""

    def __init__(self):
        """Initialize debug utilities."""
        self.debug_logs = []

    def debug_get_scores(self, config_path: str, data_path: str) -> Dict[str, Any]:
        """
        Debug the _get_scores function step by step.

        Args:
            config_path: Path to configuration file
            data_path: Path to data file

        Returns:
            Debug results dictionary
        """
        logger.info("=== _GET_SCORES DEBUG ===")

        try:
            # Load configuration
            with open(config_path, "r") as f:
                config = yaml.safe_load(f)

            # Load data
            data = pd.read_parquet(data_path)

            debug_results = {
                "config_loaded": True,
                "data_shape": data.shape,
                "data_columns": data.columns.tolist(),
                "config_keys": list(config.keys()) if isinstance(config, dict) else "Not a dict",
            }

            # Check data quality
            debug_results.update(self._check_data_quality(data))

            # Check configuration validity
            debug_results.update(self._check_config_validity(config))

            logger.info("_get_scores debug completed successfully")
            return debug_results

        except Exception as e:
            logger.error(f"_get_scores debug failed: {e}")
            return {"error": str(e), "config_loaded": False}

    def debug_target_generation(self, data_path: str) -> Dict[str, Any]:
        """
        Debug target generation with actual backtest data.

        Args:
            data_path: Path to backtest data

        Returns:
            Debug results dictionary
        """
        logger.info("=== ACTUAL TARGET GENERATION DEBUG ===")

        try:
            # Load data
            data = pd.read_parquet(data_path)

            debug_results = {
                "data_shape": data.shape,
                "data_columns": data.columns.tolist(),
                "date_range": self._get_date_range(data),
                "symbols": self._get_symbols(data),
            }

            # Check for required columns
            required_cols = ["symbol", "date", "close"]
            missing_cols = [col for col in required_cols if col not in data.columns]
            debug_results["missing_columns"] = missing_cols

            # Check data types
            debug_results["data_types"] = data.dtypes.to_dict()

            # Check for null values
            debug_results["null_counts"] = data.isnull().sum().to_dict()

            logger.info("Target generation debug completed successfully")
            return debug_results

        except Exception as e:
            logger.error(f"Target generation debug failed: {e}")
            return {"error": str(e)}

    def debug_data_alignment(self, data_path: str) -> Dict[str, Any]:
        """
        Debug data alignment issues.

        Args:
            data_path: Path to data file

        Returns:
            Debug results dictionary
        """
        logger.info("=== DATA ALIGNMENT DEBUG ===")

        try:
            data = pd.read_parquet(data_path)

            debug_results = {
                "data_shape": data.shape,
                "index_type": str(type(data.index)),
                "has_multiindex": isinstance(data.index, pd.MultiIndex),
            }

            if isinstance(data.index, pd.MultiIndex):
                debug_results.update(
                    {
                        "index_levels": data.index.names,
                        "level_0_unique": data.index.get_level_values(0).nunique(),
                        "level_1_unique": data.index.get_level_values(1).nunique(),
                    }
                )

            # Check for duplicate indices
            debug_results["duplicate_indices"] = data.index.duplicated().sum()

            # Check for missing values in index
            debug_results["index_nulls"] = data.index.isnull().sum()

            logger.info("Data alignment debug completed successfully")
            return debug_results

        except Exception as e:
            logger.error(f"Data alignment debug failed: {e}")
            return {"error": str(e)}

    def debug_baseline_performance(self, results_path: str) -> Dict[str, Any]:
        """
        Debug baseline performance metrics.

        Args:
            results_path: Path to results file

        Returns:
            Debug results dictionary
        """
        logger.info("=== BASELINE PERFORMANCE DEBUG ===")

        try:
            # Load results
            if results_path.endswith(".json"):
                with open(results_path, "r") as f:
                    results = json.load(f)
            else:
                results = pd.read_parquet(results_path)

            debug_results = {
                "results_type": type(results).__name__,
                "results_keys": list(results.keys()) if isinstance(results, dict) else "Not a dict",
            }

            if isinstance(results, dict):
                # Check for expected metrics
                expected_metrics = ["sharpe", "max_drawdown", "total_return", "volatility"]
                debug_results["available_metrics"] = [k for k in expected_metrics if k in results]
                debug_results["missing_metrics"] = [k for k in expected_metrics if k not in results]

                # Check metric values
                for metric in expected_metrics:
                    if metric in results:
                        value = results[metric]
                        debug_results[f"{metric}_value"] = value
                        debug_results[f"{metric}_type"] = type(value).__name__
                        debug_results[f"{metric}_is_nan"] = (
                            np.isnan(value) if isinstance(value, (int, float)) else False
                        )

            logger.info("Baseline performance debug completed successfully")
            return debug_results

        except Exception as e:
            logger.error(f"Baseline performance debug failed: {e}")
            return {"error": str(e)}

    def debug_walkforward(self, config_path: str) -> Dict[str, Any]:
        """
        Debug walkforward backtesting issues.

        Args:
            config_path: Path to walkforward configuration

        Returns:
            Debug results dictionary
        """
        logger.info("=== WALKFORWARD DEBUG ===")

        try:
            # Load configuration
            with open(config_path, "r") as f:
                config = yaml.safe_load(f)

            debug_results = {
                "config_loaded": True,
                "config_keys": list(config.keys()) if isinstance(config, dict) else "Not a dict",
            }

            # Check walkforward specific settings
            if isinstance(config, dict):
                wf_keys = ["walkforward", "train_period", "test_period", "step_size"]
                debug_results["walkforward_settings"] = {k: config.get(k) for k in wf_keys}

                # Check date settings
                date_keys = ["start_date", "end_date", "train_start", "train_end"]
                debug_results["date_settings"] = {k: config.get(k) for k in date_keys}

            logger.info("Walkforward debug completed successfully")
            return debug_results

        except Exception as e:
            logger.error(f"Walkforward debug failed: {e}")
            return {"error": str(e)}

    def _check_data_quality(self, data: pd.DataFrame) -> Dict[str, Any]:
        """Check data quality metrics."""
        return {
            "total_rows": len(data),
            "total_columns": len(data.columns),
            "memory_usage_mb": data.memory_usage(deep=True).sum() / 1024 / 1024,
            "duplicate_rows": data.duplicated().sum(),
            "null_percentage": (data.isnull().sum().sum() / (len(data) * len(data.columns))) * 100,
        }

    def _check_config_validity(self, config: Dict[str, Any]) -> Dict[str, Any]:
        """Check configuration validity."""
        required_sections = ["universe", "portfolio", "execution"]
        return {
            "required_sections_present": [
                section for section in required_sections if section in config
            ],
            "missing_sections": [section for section in required_sections if section not in config],
            "config_depth": len(str(config)),
        }

    def _get_date_range(self, data: pd.DataFrame) -> Dict[str, Any]:
        """Get date range information."""
        if "date" in data.columns:
            dates = pd.to_datetime(data["date"])
            return {
                "min_date": dates.min(),
                "max_date": dates.max(),
                "date_range_days": (dates.max() - dates.min()).days,
                "unique_dates": dates.nunique(),
            }
        return {"error": "No 'date' column found"}

    def _get_symbols(self, data: pd.DataFrame) -> Dict[str, Any]:
        """Get symbol information."""
        if "symbol" in data.columns:
            symbols = data["symbol"].unique()
            return {
                "unique_symbols": len(symbols),
                "symbol_list": symbols.tolist()[:10],  # First 10 symbols
                "symbol_counts": data["symbol"].value_counts().to_dict(),
            }
        return {"error": "No 'symbol' column found"}

    def generate_debug_report(self, debug_results: List[Dict[str, Any]], output_path: str) -> str:
        """
        Generate comprehensive debug report.

        Args:
            debug_results: List of debug results
            output_path: Path to save report

        Returns:
            Path to saved report
        """
        report = {
            "debug_timestamp": pd.Timestamp.now().isoformat(),
            "total_debug_sessions": len(debug_results),
            "debug_results": debug_results,
            "summary": self._generate_debug_summary(debug_results),
        }

        output_file = Path(output_path)
        output_file.write_text(json.dumps(report, indent=2, default=str))

        logger.info(f"Debug report saved to {output_file}")
        return str(output_file)

    def _generate_debug_summary(self, debug_results: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Generate debug summary."""
        total_errors = sum(1 for result in debug_results if "error" in result)
        successful_debugs = len(debug_results) - total_errors

        return {
            "total_debug_sessions": len(debug_results),
            "successful_debugs": successful_debugs,
            "failed_debugs": total_errors,
            "success_rate": successful_debugs / len(debug_results) if debug_results else 0,
        }


def run_comprehensive_debug(
    config_path: str, data_path: str, results_path: str, output_dir: str = "reports/debug"
) -> str:
    """
    Run comprehensive debug analysis.

    Args:
        config_path: Path to configuration file
        data_path: Path to data file
        results_path: Path to results file
        output_dir: Output directory for debug reports

    Returns:
        Path to debug report
    """
    logger.info("Starting comprehensive debug analysis...")

    debug_utils = DebugUtilities()
    debug_results = []

    # Run various debug analyses
    debug_results.append(debug_utils.debug_get_scores(config_path, data_path))
    debug_results.append(debug_utils.debug_target_generation(data_path))
    debug_results.append(debug_utils.debug_data_alignment(data_path))
    debug_results.append(debug_utils.debug_baseline_performance(results_path))
    debug_results.append(debug_utils.debug_walkforward(config_path))

    # Generate report
    output_path = Path(output_dir) / "comprehensive_debug_report.json"
    output_path.parent.mkdir(parents=True, exist_ok=True)

    report_path = debug_utils.generate_debug_report(debug_results, str(output_path))

    logger.info(f"Comprehensive debug analysis completed. Report saved to {report_path}")
    return report_path


if __name__ == "__main__":
    # Test the debug utilities
    debug_utils = DebugUtilities()

    print("Testing debug utilities...")

    # Create sample data for testing
    sample_data = pd.DataFrame(
        {
            "symbol": ["AAPL", "MSFT", "GOOGL"] * 10,
            "date": pd.date_range("2023-01-01", periods=30),
            "close": np.random.uniform(100, 200, 30),
        }
    )

    # Test data quality check
    quality_results = debug_utils._check_data_quality(sample_data)
    print(f"Data quality results: {quality_results}")

    # Test date range
    date_results = debug_utils._get_date_range(sample_data)
    print(f"Date range results: {date_results}")

    # Test symbols
    symbol_results = debug_utils._get_symbols(sample_data)
    print(f"Symbol results: {symbol_results}")

    print("Debug utilities test completed successfully!")
