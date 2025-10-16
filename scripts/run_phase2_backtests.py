#!/usr/bin/env python3
"""
Phase-2 Backtest Runner
======================

Runs backtests with Phase-2 Safe and Extreme configurations to compare:
1. Phase-2 Relaxed Safe (with hysteresis and guardrails)
2. Phase-2 Relaxed Extreme (A/B testing variant)

Key improvements:
- Hysteresis: enter at 0.50, exit at 0.40 (prevents flip-flop)
- Sizing biases: regime/RS as multipliers, not hard gates
- Gradual breadth expansion: 16 stocks (Safe) vs 20 stocks (Extreme)
- Enhanced risk management with conditional time stops
"""

import logging
import threading
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Dict, List, Tuple, Any

# Configure logging
logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


def run_phase2_backtest(
    quarter_name: str, start_date_str: str, end_date_str: str, config_name: str
) -> Dict[str, Any]:
    """Run Phase-2 backtest for a specific quarter and configuration."""
    thread_id = threading.current_thread().name
    logger.info(f"[{thread_id}] Running Phase-2 {config_name} backtest for {quarter_name}...")

    try:
        # Import here to avoid circular imports
        import sys
        import os

        sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

        from core_functionality.backtest_config import BacktestConfigManager
        from core_functionality.ta_only_backtest import create_ta_backtest

        # Load configuration
        config_manager = BacktestConfigManager()
        config = config_manager.get_config(config_name)

        if not config:
            raise ValueError(f"Failed to load {config_name} configuration")

        # Get symbols from config
        symbols = config.get_symbols()

        # Override dates for this quarter
        start_date = datetime.fromisoformat(start_date_str)
        end_date = datetime.fromisoformat(end_date_str)

        logger.info(
            f"[{thread_id}] Testing {len(symbols)} symbols from {start_date.date()} to {end_date.date()}"
        )

        # Create and run backtest
        backtest = create_ta_backtest(symbols=symbols, start_date=start_date, end_date=end_date)

        results = backtest.run_ta_backtest()

        # Extract key metrics
        metrics = {
            "quarter": quarter_name,
            "config": config_name,
            "total_return": results.get("total_return", 0.0),
            "sharpe_ratio": results.get("sharpe_ratio", 0.0),
            "max_drawdown": results.get("max_drawdown", 0.0),
            "composite_ic": results.get("composite_ic", 0.0),
            "win_rate": results.get("win_rate", 0.0),
            "avg_turnover": results.get("avg_turnover", 0.0),
            "cost_bias": results.get("cost_bias", 0.0),
            "effective_breadth": results.get("effective_breadth", 0.0),
            "direction_correlation": results.get("direction_correlation", 0.0),
            "num_signals": results.get("num_signals", 0),
            "num_trades": results.get("num_trades", 0),
        }

        logger.info(f"[{thread_id}] {quarter_name} ({config_name}) completed successfully")
        logger.info(
            f"[{thread_id}] Total Return: {metrics['total_return']:.2%}, Sharpe: {metrics['sharpe_ratio']:.2f}"
        )

        return metrics

    except Exception as e:
        logger.error(f"[{thread_id}] {quarter_name} ({config_name}) failed: {e}")
        return {
            "quarter": quarter_name,
            "config": config_name,
            "error": str(e),
            "total_return": 0.0,
            "sharpe_ratio": 0.0,
            "max_drawdown": 0.0,
            "composite_ic": 0.0,
            "win_rate": 0.0,
            "avg_turnover": 0.0,
            "cost_bias": 0.0,
            "effective_breadth": 0.0,
            "direction_correlation": 0.0,
            "num_signals": 0,
            "num_trades": 0,
        }


def compare_configurations(results: List[Dict[str, Any]]) -> None:
    """Compare Phase-2 Safe vs Extreme configurations."""
    logger.info("\n" + "=" * 80)
    logger.info("PHASE-2 CONFIGURATION COMPARISON")
    logger.info("=" * 80)

    # Group results by configuration
    safe_results = [r for r in results if r["config"] == "phase2_relaxed_safe"]
    extreme_results = [r for r in results if r["config"] == "phase2_relaxed_extreme"]

    if not safe_results or not extreme_results:
        logger.error("Missing results for comparison")
        return

    # Calculate aggregate metrics
    def aggregate_metrics(config_results: List[Dict[str, Any]]) -> Dict[str, float]:
        if not config_results:
            return {}

        return {
            "avg_total_return": sum(r["total_return"] for r in config_results)
            / len(config_results),
            "avg_sharpe": sum(r["sharpe_ratio"] for r in config_results) / len(config_results),
            "avg_max_dd": sum(r["max_drawdown"] for r in config_results) / len(config_results),
            "avg_ic": sum(r["composite_ic"] for r in config_results) / len(config_results),
            "avg_win_rate": sum(r["win_rate"] for r in config_results) / len(config_results),
            "avg_turnover": sum(r["avg_turnover"] for r in config_results) / len(config_results),
            "avg_cost_bias": sum(r["cost_bias"] for r in config_results) / len(config_results),
            "avg_breadth": sum(r["effective_breadth"] for r in config_results)
            / len(config_results),
            "avg_direction_corr": sum(r["direction_correlation"] for r in config_results)
            / len(config_results),
            "total_signals": sum(r["num_signals"] for r in config_results),
            "total_trades": sum(r["num_trades"] for r in config_results),
        }

    safe_metrics = aggregate_metrics(safe_results)
    extreme_metrics = aggregate_metrics(extreme_results)

    # Print comparison table
    logger.info(f"{'Metric':<25} {'Safe':<15} {'Extreme':<15} {'Delta':<15}")
    logger.info("-" * 70)

    metrics_to_compare = [
        ("Total Return", "avg_total_return", "percentage"),
        ("Sharpe Ratio", "avg_sharpe", "decimal"),
        ("Max Drawdown", "avg_max_dd", "percentage"),
        ("Composite IC", "avg_ic", "decimal"),
        ("Win Rate", "avg_win_rate", "percentage"),
        ("Turnover", "avg_turnover", "percentage"),
        ("Cost Bias (bps)", "avg_cost_bias", "bps"),
        ("Effective Breadth", "avg_breadth", "decimal"),
        ("Direction Corr", "avg_direction_corr", "decimal"),
        ("Total Signals", "total_signals", "integer"),
        ("Total Trades", "total_trades", "integer"),
    ]

    for metric_name, key, format_type in metrics_to_compare:
        safe_val = safe_metrics.get(key, 0.0)
        extreme_val = extreme_metrics.get(key, 0.0)
        delta = extreme_val - safe_val

        if format_type == "percentage":
            safe_str = f"{safe_val:.2%}"
            extreme_str = f"{extreme_val:.2%}"
            delta_str = f"{delta:+.2%}"
        elif format_type == "decimal":
            safe_str = f"{safe_val:.3f}"
            extreme_str = f"{extreme_val:.3f}"
            delta_str = f"{delta:+.3f}"
        elif format_type == "bps":
            safe_str = f"{safe_val:.1f}"
            extreme_str = f"{extreme_val:.1f}"
            delta_str = f"{delta:+.1f}"
        else:  # integer
            safe_str = f"{safe_val:.0f}"
            extreme_str = f"{extreme_val:.0f}"
            delta_str = f"{delta:+.0f}"

        logger.info(f"{metric_name:<25} {safe_str:<15} {extreme_str:<15} {delta_str:<15}")

    # Analysis and recommendations
    logger.info("\n" + "=" * 80)
    logger.info("ANALYSIS & RECOMMENDATIONS")
    logger.info("=" * 80)

    # Check key performance indicators
    safe_better_return = safe_metrics["avg_total_return"] > extreme_metrics["avg_total_return"]
    safe_better_sharpe = safe_metrics["avg_sharpe"] > extreme_metrics["avg_sharpe"]
    safe_lower_dd = safe_metrics["avg_max_dd"] < extreme_metrics["avg_max_dd"]
    safe_lower_turnover = safe_metrics["avg_turnover"] < extreme_metrics["avg_turnover"]
    safe_lower_cost = safe_metrics["avg_cost_bias"] < extreme_metrics["avg_cost_bias"]

    logger.info("Key Findings:")
    logger.info(f"• Return: {'Safe' if safe_better_return else 'Extreme'} performs better")
    logger.info(f"• Risk-Adjusted: {'Safe' if safe_better_sharpe else 'Extreme'} has better Sharpe")
    logger.info(f"• Drawdown: {'Safe' if safe_lower_dd else 'Extreme'} has lower max DD")
    logger.info(f"• Turnover: {'Safe' if safe_lower_turnover else 'Extreme'} has lower turnover")
    logger.info(f"• Costs: {'Safe' if safe_lower_cost else 'Extreme'} has lower cost bias")

    # Recommendations
    logger.info("\nRecommendations:")

    if safe_better_return and safe_better_sharpe and safe_lower_dd:
        logger.info("✅ RECOMMENDATION: Use Phase-2 Safe configuration")
        logger.info("   - Better risk-adjusted returns")
        logger.info("   - Lower drawdown and turnover")
        logger.info("   - More sustainable for live trading")
    elif extreme_metrics["avg_total_return"] > safe_metrics["avg_total_return"] * 1.5:
        logger.info("⚠️  RECOMMENDATION: Consider Phase-2 Extreme with monitoring")
        logger.info("   - Significantly higher returns")
        logger.info("   - Monitor turnover and costs closely")
        logger.info("   - Implement stricter risk controls")
    else:
        logger.info("🔄 RECOMMENDATION: Further parameter tuning needed")
        logger.info("   - Neither configuration shows clear advantage")
        logger.info("   - Consider intermediate parameter values")
        logger.info("   - Focus on regime-specific optimization")

    # Guardrail analysis
    logger.info("\nGuardrail Analysis:")

    safe_turnover_ok = 0.05 <= safe_metrics["avg_turnover"] <= 0.18
    extreme_turnover_ok = 0.05 <= extreme_metrics["avg_turnover"] <= 0.20

    safe_cost_ok = safe_metrics["avg_cost_bias"] < 0.5
    extreme_cost_ok = extreme_metrics["avg_cost_bias"] < 0.7

    logger.info(f"• Safe Turnover Guardrail: {'✅ PASS' if safe_turnover_ok else '❌ FAIL'}")
    logger.info(f"• Extreme Turnover Guardrail: {'✅ PASS' if extreme_turnover_ok else '❌ FAIL'}")
    logger.info(f"• Safe Cost Guardrail: {'✅ PASS' if safe_cost_ok else '❌ FAIL'}")
    logger.info(f"• Extreme Cost Guardrail: {'✅ PASS' if extreme_cost_ok else '❌ FAIL'}")


def main():
    """Run Phase-2 backtests and compare configurations."""
    logger.info("Starting Phase-2 Backtest Analysis...")

    # Define quarters to test
    quarters = [
        ("Q3 2024 (Jul-Sep)", "2024-07-01T00:00:00+00:00", "2024-09-30T23:59:59+00:00"),
        ("Q4 2024 (Oct-Dec)", "2024-10-01T00:00:00+00:00", "2024-12-31T23:59:59+00:00"),
        ("Q1 2025 (Jan-Mar)", "2025-01-01T00:00:00+00:00", "2025-03-31T23:59:59+00:00"),
        ("Q2 2025 (Apr-Jun)", "2025-04-01T00:00:00+00:00", "2025-06-30T23:59:59+00:00"),
        ("Q3 2025 (Jul-Sep)", "2025-07-01T00:00:00+00:00", "2025-09-30T23:59:59+00:00"),
    ]

    # Define configurations to test
    configurations = ["phase2_relaxed_safe", "phase2_relaxed_extreme"]

    # Run backtests in parallel
    all_results = []

    with ThreadPoolExecutor(max_workers=4) as executor:
        # Submit all tasks
        futures = []
        for quarter_name, start_date, end_date in quarters:
            for config_name in configurations:
                future = executor.submit(
                    run_phase2_backtest, quarter_name, start_date, end_date, config_name
                )
                futures.append(future)

        # Collect results
        for future in as_completed(futures):
            try:
                result = future.result()
                all_results.append(result)
            except Exception as e:
                logger.error(f"Task failed: {e}")

    # Sort results by quarter and configuration
    all_results.sort(key=lambda x: (x["quarter"], x["config"]))

    # Print detailed results
    logger.info("\n" + "=" * 80)
    logger.info("DETAILED QUARTERLY RESULTS")
    logger.info("=" * 80)

    for quarter in quarters:
        quarter_name = quarter[0]
        quarter_results = [r for r in all_results if r["quarter"] == quarter_name]

        if quarter_results:
            logger.info(f"\n{quarter_name}:")
            logger.info(
                f"{'Config':<20} {'Return':<10} {'Sharpe':<8} {'MaxDD':<8} {'IC':<8} {'Turnover':<10}"
            )
            logger.info("-" * 70)

            for result in quarter_results:
                config_name = result["config"].replace("phase2_relaxed_", "").upper()
                logger.info(
                    f"{config_name:<20} {result['total_return']:>8.2%} {result['sharpe_ratio']:>7.2f} "
                    f"{result['max_drawdown']:>7.2%} {result['composite_ic']:>7.3f} {result['avg_turnover']:>9.2%}"
                )

    # Compare configurations
    compare_configurations(all_results)

    logger.info("\nPhase-2 Backtest Analysis completed!")


if __name__ == "__main__":
    main()
