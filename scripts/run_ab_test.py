"""
A/B Testing Framework for Enhanced Phase-1.1 System
Compares baseline Phase-1.1 vs enhanced Phase-1.1 with regime-aware filtering
"""

import sys
from pathlib import Path

sys.path.append(str(Path(__file__).parent.parent))

import logging
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import Dict, List, Tuple, Any
import json
from core_functionality.backtest_config import BacktestConfigManager
from core_functionality.ta_only_backtest import TAOnlyBacktest
from core_functionality.phase1_1_indicators import add_phase1_1_features
from core_functionality.market_data_fetcher import MarketDataFetcher

# Setup logging
logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


class ABTestFramework:
    """A/B Testing framework for comparing Phase-1.1 variants."""

    def __init__(self):
        """Initialize A/B testing framework."""
        self.config_manager = BacktestConfigManager()
        self.results = {}
        logger.info("A/B Testing Framework initialized")

    def run_baseline_test(
        self, start_date: datetime, end_date: datetime, symbols: List[str] = None
    ) -> Dict[str, Any]:
        """
        Run baseline Phase-1.1 test (without enhanced features).

        Args:
            start_date: Start date for test
            end_date: End date for test
            symbols: List of symbols to test

        Returns:
            Dictionary with baseline test results
        """
        logger.info("Running baseline Phase-1.1 test...")

        try:
            # Load baseline configuration
            config = self.config_manager.get_config("debug_baseline")
            if not config:
                raise ValueError("Failed to load debug_baseline configuration")

            # Override dates
            config.dates.start = start_date
            config.dates.end = end_date

            # Override symbols if provided
            if symbols:
                config.universe.max_symbols = len(symbols)
                config.universe.fallback = symbols[:10]  # Use first 10 as fallback

            # Create baseline backtest
            backtest = TAOnlyBacktest(config, start_date, end_date)

            # Run backtest
            results = backtest.run_real_ta_backtest()

            # Extract key metrics
            baseline_results = {
                "total_return": results.get("total_return", 0.0),
                "sharpe_ratio": results.get("sharpe_ratio", 0.0),
                "max_drawdown": results.get("max_drawdown", 0.0),
                "win_rate": results.get("win_rate", 0.0),
                "avg_turnover": results.get("avg_turnover", 0.0),
                "effective_breadth": results.get("effective_breadth", 0.0),
                "direction_correlation": results.get("direction_correlation", 0.0),
                "ic20": results.get("ic20", 0.0),
                "neutrality_violations": results.get("neutrality_violations", 0),
                "total_trading_days": results.get("total_trading_days", 0),
                "config": "baseline",
                "start_date": start_date,
                "end_date": end_date,
                "symbols_count": len(symbols) if symbols else config.universe.max_symbols,
            }

            logger.info(
                f"Baseline test completed: TR={baseline_results['total_return']:.3f}, Sharpe={baseline_results['sharpe_ratio']:.3f}"
            )

            return baseline_results

        except Exception as e:
            logger.error(f"Baseline test failed: {e}")
            return {"error": str(e), "config": "baseline"}

    def run_enhanced_test(
        self, start_date: datetime, end_date: datetime, symbols: List[str] = None
    ) -> Dict[str, Any]:
        """
        Run enhanced Phase-1.1 test (with regime-aware filtering and exit management).

        Args:
            start_date: Start date for test
            end_date: End date for test
            symbols: List of symbols to test

        Returns:
            Dictionary with enhanced test results
        """
        logger.info("Running enhanced Phase-1.1 test...")

        try:
            # Load enhanced configuration
            config = self.config_manager.get_config("phase1_1_plus")
            if not config:
                # Fallback to phase1_1_patches if phase1_1_plus not available
                config = self.config_manager.get_config("phase1_1_patches")
                if not config:
                    raise ValueError(
                        "Failed to load phase1_1_plus or phase1_1_patches configuration"
                    )

            # Override dates
            config.dates.start = start_date
            config.dates.end = end_date

            # Override symbols if provided
            if symbols:
                config.universe.max_symbols = len(symbols)
                config.universe.fallback = symbols[:10]  # Use first 10 as fallback

            # Create enhanced backtest
            backtest = TAOnlyBacktest(config, start_date, end_date)

            # Run backtest
            results = backtest.run_real_ta_backtest()

            # Extract key metrics
            enhanced_results = {
                "total_return": results.get("total_return", 0.0),
                "sharpe_ratio": results.get("sharpe_ratio", 0.0),
                "max_drawdown": results.get("max_drawdown", 0.0),
                "win_rate": results.get("win_rate", 0.0),
                "avg_turnover": results.get("avg_turnover", 0.0),
                "effective_breadth": results.get("effective_breadth", 0.0),
                "direction_correlation": results.get("direction_correlation", 0.0),
                "ic20": results.get("ic20", 0.0),
                "neutrality_violations": results.get("neutrality_violations", 0),
                "total_trading_days": results.get("total_trading_days", 0),
                "config": "enhanced",
                "start_date": start_date,
                "end_date": end_date,
                "symbols_count": len(symbols) if symbols else config.universe.max_symbols,
            }

            logger.info(
                f"Enhanced test completed: TR={enhanced_results['total_return']:.3f}, Sharpe={enhanced_results['sharpe_ratio']:.3f}"
            )

            return enhanced_results

        except Exception as e:
            logger.error(f"Enhanced test failed: {e}")
            return {"error": str(e), "config": "enhanced"}

    def run_ab_test(
        self, start_date: datetime, end_date: datetime, symbols: List[str] = None
    ) -> Dict[str, Any]:
        """
        Run A/B test comparing baseline vs enhanced Phase-1.1.

        Args:
            start_date: Start date for test
            end_date: End date for test
            symbols: List of symbols to test

        Returns:
            Dictionary with A/B test results
        """
        logger.info(f"Running A/B test from {start_date.date()} to {end_date.date()}")

        # Run both tests
        baseline_results = self.run_baseline_test(start_date, end_date, symbols)
        enhanced_results = self.run_enhanced_test(start_date, end_date, symbols)

        # Calculate differences
        ab_results = {
            "baseline": baseline_results,
            "enhanced": enhanced_results,
            "comparison": self._calculate_differences(baseline_results, enhanced_results),
            "test_period": {
                "start_date": start_date,
                "end_date": end_date,
                "duration_days": (end_date - start_date).days,
            },
        }

        # Store results
        self.results[f"{start_date.date()}_{end_date.date()}"] = ab_results

        logger.info("A/B test completed successfully")
        return ab_results

    def _calculate_differences(self, baseline: Dict, enhanced: Dict) -> Dict[str, Any]:
        """Calculate differences between baseline and enhanced results."""
        if "error" in baseline or "error" in enhanced:
            return {"error": "One or both tests failed"}

        comparison = {}

        # Key metrics to compare
        metrics = [
            "total_return",
            "sharpe_ratio",
            "max_drawdown",
            "win_rate",
            "avg_turnover",
            "effective_breadth",
            "direction_correlation",
            "ic20",
        ]

        for metric in metrics:
            baseline_val = baseline.get(metric, 0.0)
            enhanced_val = enhanced.get(metric, 0.0)

            if baseline_val != 0:
                pct_change = ((enhanced_val - baseline_val) / abs(baseline_val)) * 100
            else:
                pct_change = 0.0 if enhanced_val == 0 else float("inf")

            comparison[f"{metric}_baseline"] = baseline_val
            comparison[f"{metric}_enhanced"] = enhanced_val
            comparison[f"{metric}_difference"] = enhanced_val - baseline_val
            comparison[f"{metric}_pct_change"] = pct_change

        # Overall assessment
        improvement_count = 0
        total_metrics = len(metrics)

        for metric in metrics:
            if metric in ["max_drawdown", "avg_turnover", "neutrality_violations"]:
                # Lower is better for these metrics
                if comparison[f"{metric}_difference"] < 0:
                    improvement_count += 1
            else:
                # Higher is better for these metrics
                if comparison[f"{metric}_difference"] > 0:
                    improvement_count += 1

        comparison["overall_improvement_score"] = improvement_count / total_metrics
        comparison["winner"] = (
            "enhanced" if comparison["overall_improvement_score"] > 0.5 else "baseline"
        )

        return comparison

    def run_quarterly_ab_tests(self) -> Dict[str, Any]:
        """Run A/B tests for all quarters."""
        logger.info("Running quarterly A/B tests...")

        # Define quarters
        quarters = [
            ("Q3 2024", datetime(2024, 7, 1), datetime(2024, 9, 30)),
            ("Q4 2024", datetime(2024, 10, 1), datetime(2024, 12, 31)),
            ("Q1 2025", datetime(2025, 1, 1), datetime(2025, 3, 31)),
            ("Q2 2025", datetime(2025, 4, 1), datetime(2025, 6, 30)),
            ("Q3 2025", datetime(2025, 7, 1), datetime(2025, 9, 30)),
        ]

        quarterly_results = {}

        for quarter_name, start_date, end_date in quarters:
            logger.info(f"Testing {quarter_name}...")

            try:
                # Get symbols for this quarter
                config = self.config_manager.get_config("debug_baseline")
                symbols = config.get_symbols()[:50]  # Use top 50 symbols for faster testing

                # Run A/B test
                quarter_results = self.run_ab_test(start_date, end_date, symbols)
                quarterly_results[quarter_name] = quarter_results

                logger.info(f"{quarter_name} A/B test completed")

            except Exception as e:
                logger.error(f"{quarter_name} A/B test failed: {e}")
                quarterly_results[quarter_name] = {"error": str(e)}

        return quarterly_results

    def generate_ab_report(self, results: Dict[str, Any]) -> str:
        """Generate a comprehensive A/B test report."""
        report = []
        report.append("=" * 80)
        report.append("A/B TEST REPORT: BASELINE vs ENHANCED PHASE-1.1")
        report.append("=" * 80)

        if "comparison" in results:
            comparison = results["comparison"]

            report.append(
                f"\nTest Period: {results['test_period']['start_date'].date()} to {results['test_period']['end_date'].date()}"
            )
            report.append(f"Duration: {results['test_period']['duration_days']} days")

            report.append(f"\nOVERALL WINNER: {comparison.get('winner', 'Unknown').upper()}")
            report.append(
                f"Improvement Score: {comparison.get('overall_improvement_score', 0):.1%}"
            )

            report.append("\n" + "-" * 60)
            report.append("METRIC COMPARISON")
            report.append("-" * 60)

            metrics = [
                ("Total Return", "total_return"),
                ("Sharpe Ratio", "sharpe_ratio"),
                ("Max Drawdown", "max_drawdown"),
                ("Win Rate", "win_rate"),
                ("Avg Turnover", "avg_turnover"),
                ("Effective Breadth", "effective_breadth"),
                ("Direction Correlation", "direction_correlation"),
                ("IC20", "ic20"),
            ]

            for metric_name, metric_key in metrics:
                baseline_val = comparison.get(f"{metric_key}_baseline", 0)
                enhanced_val = comparison.get(f"{metric_key}_enhanced", 0)
                difference = comparison.get(f"{metric_key}_difference", 0)
                pct_change = comparison.get(f"{metric_key}_pct_change", 0)

                report.append(
                    f"{metric_name:20s}: {baseline_val:8.3f} -> {enhanced_val:8.3f} ({difference:+8.3f}, {pct_change:+6.1f}%)"
                )

        return "\n".join(report)

    def save_results(self, filename: str = None):
        """Save A/B test results to file."""
        if filename is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"ab_test_results_{timestamp}.json"

        with open(filename, "w") as f:
            json.dump(self.results, f, indent=2, default=str)

        logger.info(f"A/B test results saved to {filename}")
        return filename


def run_comprehensive_ab_test():
    """Run comprehensive A/B testing across multiple quarters."""
    print("=" * 80)
    print("COMPREHENSIVE A/B TESTING: BASELINE vs ENHANCED PHASE-1.1")
    print("=" * 80)

    # Initialize A/B testing framework
    ab_framework = ABTestFramework()

    # Run quarterly A/B tests
    quarterly_results = ab_framework.run_quarterly_ab_tests()

    # Generate reports for each quarter
    for quarter_name, results in quarterly_results.items():
        if "error" not in results:
            print(f"\n{quarter_name} Results:")
            print("-" * 40)
            report = ab_framework.generate_ab_report(results)
            print(report)
        else:
            print(f"\n{quarter_name}: ERROR - {results['error']}")

    # Save all results
    filename = ab_framework.save_results()
    print(f"\nAll results saved to: {filename}")

    # Summary statistics
    print("\n" + "=" * 80)
    print("SUMMARY STATISTICS")
    print("=" * 80)

    enhanced_wins = 0
    baseline_wins = 0
    total_tests = 0

    for quarter_name, results in quarterly_results.items():
        if "error" not in results and "comparison" in results:
            total_tests += 1
            winner = results["comparison"].get("winner", "unknown")
            if winner == "enhanced":
                enhanced_wins += 1
            elif winner == "baseline":
                baseline_wins += 1

    if total_tests > 0:
        print(f"Total Tests: {total_tests}")
        print(f"Enhanced Wins: {enhanced_wins} ({enhanced_wins / total_tests:.1%})")
        print(f"Baseline Wins: {baseline_wins} ({baseline_wins / total_tests:.1%})")

        if enhanced_wins > baseline_wins:
            print("\nENHANCED PHASE-1.1 WINS OVERALL!")
        elif baseline_wins > enhanced_wins:
            print("\nBASELINE PHASE-1.1 WINS OVERALL")
        else:
            print("\nTIE - Both systems perform equally")

    return quarterly_results


if __name__ == "__main__":
    results = run_comprehensive_ab_test()
