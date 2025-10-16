#!/usr/bin/env python3
"""
Parameter Sweep Harness for Performance Optimization
====================================================

Phase 2: Exposure & stability sweeps with comprehensive tracking.
Tests different parameter combinations to find optimal settings.
"""

import itertools
import pandas as pd
import numpy as np
import logging
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, List, Tuple
import json

logger = logging.getLogger(__name__)


class ParameterSweepHarness:
    """Comprehensive parameter sweep system for performance optimization."""

    def __init__(self, base_config: Dict[str, Any] = None):
        """
        Initialize parameter sweep harness.

        Args:
            base_config: Base configuration to use for all runs
        """
        self.base_config = base_config or {}

        # Phase 2: Exposure & stability parameter grids
        self.parameter_grids = {
            "soft_floor": [0.10, 0.20, 0.30, 0.40],
            "decay": [0.85, 0.90, 0.95, 0.98],
            "smoothing_strength": [0.2, 0.4, 0.6],  # weight EMA blending
            "K_target_per_day": [4, 8, 12],  # adaptive selector target
            "per_name_cap": [0.05, 0.08, 0.10, 0.12],
            "per_sector_cap": [0.20, 0.30, 0.40],
            "daily_gross_band": [(0.25, 0.45), (0.30, 0.50), (0.35, 0.55)],  # gentle scaling
            "cost_bps_side": [5, 7, 10],  # cost model variations
        }

        # Metrics to track for each run
        self.metrics_to_track = [
            "return_net",
            "return_gross",
            "maxDD",
            "Sharpe",
            "coverage_aligned",
            "median_gross",
            "turnover",
            "EB",
            "IC",
            "fallback_reason",
        ]

        self.results = []

    def generate_parameter_combinations(self, max_combinations: int = 1000) -> List[Dict[str, Any]]:
        """
        Generate parameter combinations for testing.

        Args:
            max_combinations: Maximum number of combinations to generate

        Returns:
            List of parameter dictionaries
        """
        # Generate all combinations
        param_names = list(self.parameter_grids.keys())
        param_values = list(self.parameter_grids.values())

        all_combinations = list(itertools.product(*param_values))

        # Limit combinations if too many
        if len(all_combinations) > max_combinations:
            logger.warning(
                f"Limiting combinations from {len(all_combinations)} to {max_combinations}"
            )
            # Use systematic sampling to get good coverage
            step = len(all_combinations) // max_combinations
            all_combinations = all_combinations[::step][:max_combinations]

        # Convert to dictionaries
        combinations = []
        for combo in all_combinations:
            param_dict = dict(zip(param_names, combo))
            # Merge with base config
            full_config = {**self.base_config, **param_dict}
            combinations.append(full_config)

        logger.info(f"Generated {len(combinations)} parameter combinations")
        return combinations

    def run_single_backtest(
        self, params: Dict[str, Any], quarter: str = "Q4_2024"
    ) -> Dict[str, Any]:
        """
        Run a single backtest with given parameters.

        Args:
            params: Parameter dictionary
            quarter: Quarter to test

        Returns:
            Results dictionary with metrics
        """
        try:
            # Import here to avoid circular imports
            from scripts.run_quarterly_backtests import run_quarterly_backtest

            # Run the backtest
            result = run_quarterly_backtest(quarter, params)

            if result.get("success", False):
                # Extract metrics
                metrics = {
                    "return_net": result.get("total_return", np.nan),
                    "return_gross": result.get(
                        "total_return", np.nan
                    ),  # Will be updated with gross
                    "maxDD": result.get("max_drawdown", np.nan),
                    "Sharpe": result.get("sharpe_ratio", np.nan),
                    "coverage_aligned": result.get("coverage_aligned", np.nan),
                    "median_gross": result.get("median_gross", np.nan),
                    "turnover": result.get("avg_turnover", np.nan),
                    "EB": result.get("effective_breadth", np.nan),
                    "IC": result.get("composite_ic", np.nan),
                    "fallback_reason": result.get("fallback_reason", "N/A"),
                }

                # Add parameter values
                result_dict = {**params, **metrics}
                result_dict["success"] = True
                result_dict["quarter"] = quarter
                result_dict["timestamp"] = datetime.now().isoformat()

                return result_dict
            else:
                # Failed run
                return {
                    **params,
                    "success": False,
                    "quarter": quarter,
                    "error": result.get("error", "Unknown error"),
                    "timestamp": datetime.now().isoformat(),
                }

        except Exception as e:
            logger.error(f"Backtest failed for params {params}: {e}")
            return {
                **params,
                "success": False,
                "quarter": quarter,
                "error": str(e),
                "timestamp": datetime.now().isoformat(),
            }

    def run_sweep(self, quarters: List[str] = None, max_combinations: int = 1000) -> pd.DataFrame:
        """
        Run the full parameter sweep.

        Args:
            quarters: List of quarters to test
            max_combinations: Maximum number of parameter combinations

        Returns:
            DataFrame with all results
        """
        if quarters is None:
            quarters = ["Q4_2024"]

        logger.info(f"Starting parameter sweep for quarters: {quarters}")
        logger.info(f"Parameter grids: {self.parameter_grids}")

        # Generate parameter combinations
        combinations = self.generate_parameter_combinations(max_combinations)

        all_results = []

        for i, params in enumerate(combinations):
            logger.info(f"Running combination {i + 1}/{len(combinations)}: {params}")

            for quarter in quarters:
                result = self.run_single_backtest(params, quarter)
                all_results.append(result)

                # Log progress
                if result.get("success", False):
                    sharpe = result.get("Sharpe", np.nan)
                    logger.info(
                        f"  {quarter}: Sharpe={sharpe:.3f}, Return={result.get('return_net', 0):.2%}"
                    )
                else:
                    logger.warning(f"  {quarter}: FAILED - {result.get('error', 'Unknown')}")

        # Convert to DataFrame
        results_df = pd.DataFrame(all_results)

        # Save results
        self.save_results(results_df)

        return results_df

    def save_results(self, results_df: pd.DataFrame, filename: str = None):
        """
        Save results to CSV and JSON.

        Args:
            results_df: Results DataFrame
            filename: Optional custom filename
        """
        if filename is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"parameter_sweep_results_{timestamp}"

        # Ensure results directory exists
        results_dir = Path("results")
        results_dir.mkdir(exist_ok=True)

        # Save CSV
        csv_path = results_dir / f"{filename}.csv"
        results_df.to_csv(csv_path, index=False)
        logger.info(f"Results saved to {csv_path}")

        # Save JSON for easy loading
        json_path = results_dir / f"{filename}.json"
        results_df.to_json(json_path, orient="records", indent=2)
        logger.info(f"Results saved to {json_path}")

        # Save summary statistics
        self.save_summary_stats(results_df, filename)

    def save_summary_stats(self, results_df: pd.DataFrame, filename: str):
        """
        Save summary statistics of the parameter sweep.

        Args:
            results_df: Results DataFrame
            filename: Base filename for output
        """
        results_dir = Path("results")

        # Filter successful runs
        successful_runs = results_df[results_df["success"] == True]

        if len(successful_runs) == 0:
            logger.warning("No successful runs to summarize")
            return

        # Calculate summary statistics
        summary_stats = {
            "total_combinations": len(results_df),
            "successful_runs": len(successful_runs),
            "success_rate": len(successful_runs) / len(results_df),
            "best_sharpe": successful_runs["Sharpe"].max(),
            "best_return": successful_runs["return_net"].max(),
            "worst_drawdown": successful_runs["maxDD"].min(),
            "avg_coverage": successful_runs["coverage_aligned"].mean(),
            "avg_turnover": successful_runs["turnover"].mean(),
        }

        # Find best performing combinations
        best_sharpe_idx = successful_runs["Sharpe"].idxmax()
        best_return_idx = successful_runs["return_net"].idxmax()

        summary_stats["best_sharpe_params"] = successful_runs.loc[best_sharpe_idx].to_dict()
        summary_stats["best_return_params"] = successful_runs.loc[best_return_idx].to_dict()

        # Save summary
        summary_path = results_dir / f"{filename}_summary.json"
        with open(summary_path, "w") as f:
            json.dump(summary_stats, f, indent=2, default=str)

        logger.info(f"Summary statistics saved to {summary_path}")

        # Print top 5 combinations
        logger.info("\n=== TOP 5 COMBINATIONS BY SHARPE ===")
        top_5 = successful_runs.nlargest(5, "Sharpe")[
            [
                "soft_floor",
                "decay",
                "smoothing_strength",
                "K_target_per_day",
                "Sharpe",
                "return_net",
                "maxDD",
                "coverage_aligned",
            ]
        ]
        logger.info(f"\n{top_5.to_string(index=False)}")

    def analyze_results(self, results_df: pd.DataFrame) -> Dict[str, Any]:
        """
        Analyze parameter sweep results to find patterns.

        Args:
            results_df: Results DataFrame

        Returns:
            Analysis results dictionary
        """
        successful_runs = results_df[results_df["success"] == True]

        if len(successful_runs) == 0:
            return {"error": "No successful runs to analyze"}

        analysis = {}

        # Parameter sensitivity analysis
        for param in self.parameter_grids.keys():
            if param in successful_runs.columns:
                param_stats = (
                    successful_runs.groupby(param)["Sharpe"]
                    .agg(["mean", "std", "count", "min", "max"])
                    .round(4)
                )
                analysis[f"{param}_sensitivity"] = param_stats.to_dict()

        # Correlation analysis
        numeric_cols = successful_runs.select_dtypes(include=[np.number]).columns
        correlation_matrix = successful_runs[numeric_cols].corr()
        analysis["correlations"] = correlation_matrix.to_dict()

        return analysis


def main():
    """Run parameter sweep example."""
    # Initialize harness
    harness = ParameterSweepHarness()

    # Run sweep
    results_df = harness.run_sweep(
        quarters=["Q4_2024"],
        max_combinations=100,  # Start small for testing
    )

    # Analyze results
    analysis = harness.analyze_results(results_df)

    logger.info("Parameter sweep completed!")
    logger.info(f"Total combinations tested: {len(results_df)}")
    logger.info(f"Successful runs: {len(results_df[results_df['success'] == True])}")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    main()
