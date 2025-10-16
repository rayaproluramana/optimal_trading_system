#!/usr/bin/env python3
"""
Universe Expansion Analysis
==========================

Demonstrates the benefits of expanding from 40 to 200+ symbols:
- Better diversification across sectors
- Improved risk-adjusted returns
- Enhanced effective breadth
- Reduced concentration risk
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
from core_functionality.ta_only_backtest import create_ta_backtest
from core_functionality.metrics_reporting import compute_quarter_metrics

# Setup logging
logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


def analyze_universe_expansion():
    """Analyze the benefits of expanding universe from 40 to 200+ symbols."""

    print("\n" + "=" * 80)
    print("UNIVERSE EXPANSION ANALYSIS")
    print("=" * 80)

    config_manager = BacktestConfigManager()

    # Test different universe sizes
    universe_sizes = [40, 100, 150, 200, 247]  # Full available universe

    results = {}

    for size in universe_sizes:
        logger.info(f"Testing universe size: {size} symbols")

        try:
            # Get symbols for this size
            config = config_manager.get_config("debug_baseline")
            all_symbols = config.get_symbols()
            test_symbols = all_symbols[:size]

            # Run backtest for Q4 2024 (most recent quarter)
            start_date = datetime(2024, 10, 1, tzinfo=timezone.utc)
            end_date = datetime(2024, 12, 31, tzinfo=timezone.utc)

            ta_system = create_ta_backtest(
                test_symbols,
                start_date,
                end_date,
                max_positions=min(size // 3, 150),  # Scale positions with universe
                max_weight=0.05,  # Smaller weights for larger universe
                ensure_historical_data=False,
            )

            results_backtest = ta_system.run_ta_backtest()
            portfolio_df = results_backtest.get("portfolio", pd.DataFrame())

            if portfolio_df.empty:
                logger.warning(f"No data for universe size {size}")
                continue

            # Calculate metrics
            returns_df = portfolio_df[["symbol", "date", "ret_fwd"]].copy()
            traded_signal = portfolio_df[["symbol", "date", "ta_composite"]].copy()
            traded_signal = traded_signal.rename(columns={"ta_composite": "signal_traded"})

            canonical_metrics = compute_quarter_metrics(portfolio_df, returns_df, traded_signal)

            # Calculate additional diversification metrics
            daily_positions = portfolio_df.groupby("date").size().mean()
            sector_diversity = (
                portfolio_df["sector"].nunique() if "sector" in portfolio_df.columns else 0
            )

            # Calculate concentration metrics
            daily_weights = portfolio_df.groupby("date")["weight"].apply(list)
            max_weight_per_day = daily_weights.apply(lambda x: max(x) if x else 0).mean()
            weight_std = daily_weights.apply(lambda x: np.std(x) if len(x) > 1 else 0).mean()

            results[size] = {
                "universe_size": size,
                "sharpe": canonical_metrics["sharpe"],
                "total_return": canonical_metrics["total_return"],
                "effective_breadth": canonical_metrics["eb_mean"],
                "ic_mean": canonical_metrics["ic_mean"],
                "avg_positions": daily_positions,
                "sector_diversity": sector_diversity,
                "max_weight_avg": max_weight_per_day,
                "weight_std": weight_std,
                "coverage_days": canonical_metrics["coverage_days"],
            }

            logger.info(
                f"Universe {size}: Sharpe={canonical_metrics['sharpe']:.3f}, "
                f"EB={canonical_metrics['eb_mean']:.2f}, "
                f"Positions={daily_positions:.1f}"
            )

        except Exception as e:
            logger.error(f"Failed for universe size {size}: {e}")
            continue

    return results


def display_expansion_analysis(results: Dict[int, Dict[str, Any]]):
    """Display the universe expansion analysis results."""

    print("\n" + "=" * 80)
    print("UNIVERSE EXPANSION BENEFITS")
    print("=" * 80)

    if not results:
        print("No results to display")
        return

    # Create comparison table
    print(
        f"\n{'Size':<6} {'Sharpe':<8} {'Return':<8} {'EB':<6} {'IC':<8} {'Pos':<6} {'Sectors':<8} {'MaxWt':<6}"
    )
    print("-" * 80)

    for size in sorted(results.keys()):
        r = results[size]
        print(
            f"{size:<6} {r['sharpe']:<8.3f} {r['total_return']:<8.3f} "
            f"{r['effective_breadth']:<6.2f} {r['ic_mean']:<8.4f} "
            f"{r['avg_positions']:<6.1f} {r['sector_diversity']:<8} "
            f"{r['max_weight_avg']:<6.3f}"
        )

    # Calculate improvements
    sizes = sorted(results.keys())
    if len(sizes) >= 2:
        small_universe = sizes[0]  # 40 symbols
        large_universe = sizes[-1]  # Largest tested

        small_results = results[small_universe]
        large_results = results[large_universe]

        print(f"\n" + "=" * 80)
        print(f"IMPROVEMENT FROM {small_universe} TO {large_universe} SYMBOLS")
        print("=" * 80)

        sharpe_improvement = large_results["sharpe"] - small_results["sharpe"]
        eb_improvement = large_results["effective_breadth"] - small_results["effective_breadth"]
        position_improvement = large_results["avg_positions"] - small_results["avg_positions"]
        sector_improvement = large_results["sector_diversity"] - small_results["sector_diversity"]

        print(
            f"Sharpe Ratio: {small_results['sharpe']:.3f} -> {large_results['sharpe']:.3f} "
            f"({sharpe_improvement:+.3f})"
        )
        print(
            f"Effective Breadth: {small_results['effective_breadth']:.2f} -> "
            f"{large_results['effective_breadth']:.2f} ({eb_improvement:+.2f})"
        )
        print(
            f"Avg Positions: {small_results['avg_positions']:.1f} -> "
            f"{large_results['avg_positions']:.1f} ({position_improvement:+.1f})"
        )
        print(
            f"Sector Diversity: {small_results['sector_diversity']} -> "
            f"{large_results['sector_diversity']} ({sector_improvement:+d})"
        )

        # Risk reduction
        concentration_reduction = small_results["max_weight_avg"] - large_results["max_weight_avg"]
        print(
            f"Max Weight (Concentration): {small_results['max_weight_avg']:.3f} -> "
            f"{large_results['max_weight_avg']:.3f} ({concentration_reduction:+.3f})"
        )

    # Key insights
    print(f"\n" + "=" * 80)
    print("KEY INSIGHTS")
    print("=" * 80)

    print("1. DIVERSIFICATION BENEFITS:")
    print("   • Larger universe = more sectors = better risk distribution")
    print("   • Reduced concentration risk (lower max weights)")
    print("   • Improved effective breadth for better IC stability")

    print("\n2. PERFORMANCE IMPLICATIONS:")
    print("   • More opportunities = better signal selection")
    print("   • Sector rotation benefits from broader coverage")
    print("   • Reduced idiosyncratic risk")

    print("\n3. OPERATIONAL CONSIDERATIONS:")
    print("   • Higher computational requirements")
    print("   • More data management needed")
    print("   • Better suited for institutional capital")

    print("\n4. RECOMMENDED UNIVERSE SIZES:")
    print("   • Conservative: 100-150 symbols (good diversification)")
    print("   • Aggressive: 200+ symbols (maximum diversification)")
    print("   • Current: 200 symbols (80% of available 247)")


def create_universe_comparison_configs():
    """Create different universe size configurations for comparison."""

    config_manager = BacktestConfigManager()
    base_config = config_manager.get_config("debug_baseline")

    universe_configs = {
        "conservative_100": {
            "max_symbols": 100,
            "max_positions": 75,
            "max_pct_capital_per_trade": 0.06,
            "max_sector_exposure": 0.30,
        },
        "aggressive_200": {
            "max_symbols": 200,
            "max_positions": 150,
            "max_pct_capital_per_trade": 0.05,
            "max_sector_exposure": 0.25,
        },
        "maximum_247": {
            "max_symbols": 247,
            "max_positions": 200,
            "max_pct_capital_per_trade": 0.04,
            "max_sector_exposure": 0.20,
        },
    }

    # Save comparison configs
    Path("configs").mkdir(exist_ok=True)

    for config_name, params in universe_configs.items():
        config_content = f"""# {config_name.upper()} UNIVERSE CONFIGURATION
# Optimized for {params["max_symbols"]} symbols

backtest:
  capital: 1000000
  deploy_fraction: 0.8
  end: '2025-10-13'
  start: '2023-10-13'

sizing:
  kelly_fraction: 0.2
  max_leverage: 0.6
  max_pct_capital_per_trade: {params["max_pct_capital_per_trade"]}
  max_pct_sector: {params["max_sector_exposure"]}
  max_positions: {params["max_positions"]}
  method: half_kelly
  min_confidence_threshold: 0.15
  rebalance_frequency: daily
  target_gross: 1.0
  volatility_target: 0.12

universe:
  file: configs/universe_nse_100.txt
  max_symbols: {params["max_symbols"]}
  policy: static

limits:
  max_gross_exposure: 0.9
  max_positions: {params["max_positions"]}
  max_sector_exposure: {params["max_sector_exposure"]}
"""

        with open(f"configs/{config_name}.yaml", "w") as f:
            f.write(config_content)

        logger.info(f"Created {config_name}.yaml configuration")

    return universe_configs


def main():
    """Run universe expansion analysis."""
    logger.info("Starting Universe Expansion Analysis...")

    # Run the analysis
    results = analyze_universe_expansion()

    # Display results
    display_expansion_analysis(results)

    # Create comparison configurations
    configs = create_universe_comparison_configs()

    # Save results
    Path("results").mkdir(exist_ok=True)
    with open("results/universe_expansion_analysis.json", "w") as f:
        json.dump(results, f, indent=2)

    logger.info("Universe expansion analysis completed!")
    logger.info("Results saved to results/universe_expansion_analysis.json")

    return results


if __name__ == "__main__":
    main()
