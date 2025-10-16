#!/usr/bin/env python3
"""
Baseline Configuration for IC Ablation Testing
Minimal filters to establish baseline IC performance.
"""

from datetime import datetime, timedelta
from core_functionality.backtest_config import BacktestConfig, BacktestParameters, UniverseConfig


def create_baseline_config() -> BacktestConfig:
    """Create baseline configuration with minimal filters for IC ablation testing."""

    # Minimal parameters - only essential settings
    parameters = BacktestParameters(
        target_volatility=0.15,  # Reasonable target vol
        enable_vol_targeting=True,
        bps_cost=5.0,  # Low cost for research
        per_name_cap=0.05,  # Relaxed cap
        cluster_cap=0.25,  # Relaxed cluster cap
        max_symbols=100,  # Higher limit for better coverage
        min_trade_weight=0.001,  # Very low threshold
        rebalance_frequency=5,  # P0: Weekly rebalancing (5 days)
        lookback_days=252,  # Full year lookback
        min_liquidity_days=20,  # Basic liquidity requirement
        min_price=20.0,  # Basic price filter
        min_volume=1000,  # Basic volume filter
        enable_sector_neutralization=False,  # Start without neutralization
        enable_beta_neutralization=False,  # Start without beta neutralization
        enable_size_neutralization=False,  # Start without size neutralization
        winsorization_limits=(0.01, 0.99),  # Light winsorization
        selection_threshold=0.25,  # Top/bottom 25% selection
        enable_ta_pattern_filters=False,  # No TA pattern gates
        enable_magnitude_thresholds=False,  # No magnitude thresholds
        enable_quality_screens=False,  # No quality screens
    )

    # Large cap universe for better coverage
    universe = UniverseConfig(
        universe_type="large_cap",
        min_market_cap=1000,  # ₹1000cr minimum
        max_market_cap=float("inf"),
        sectors=[],  # All sectors
        exclude_sectors=[],  # No exclusions
        custom_symbols=[],  # Use universe definition
    )

    # Recent 3-month period for testing
    end_date = datetime.now()
    start_date = end_date - timedelta(days=90)
    eval_start_date = end_date - timedelta(days=60)

    config = BacktestConfig(
        config_name="baseline_ic_ablation",
        description="Baseline configuration for IC ablation testing - minimal filters",
        start_date=start_date,
        end_date=end_date,
        eval_start_date=eval_start_date,
        eval_end_date=end_date,
        universe=universe,
        parameters=parameters,
    )

    return config


def create_sector_relative_config() -> BacktestConfig:
    """Create configuration optimized for sector-relative IC."""

    # Same as baseline but with sector neutralization
    parameters = BacktestParameters(
        target_volatility=0.15,
        enable_vol_targeting=True,
        bps_cost=5.0,
        per_name_cap=0.05,
        cluster_cap=0.25,
        max_symbols=100,
        min_trade_weight=0.001,
        rebalance_frequency=5,  # Weekly rebalancing
        lookback_days=252,
        min_liquidity_days=20,
        min_price=20.0,
        min_volume=1000,
        enable_sector_neutralization=True,  # Enable sector neutralization
        enable_beta_neutralization=False,
        enable_size_neutralization=False,
        winsorization_limits=(0.01, 0.99),
        selection_threshold=0.25,
        enable_ta_pattern_filters=False,
        enable_magnitude_thresholds=False,
        enable_quality_screens=False,
    )

    universe = UniverseConfig(
        universe_type="large_cap",
        min_market_cap=1000,
        max_market_cap=float("inf"),
        sectors=[],
        exclude_sectors=[],
        custom_symbols=[],
    )

    end_date = datetime.now()
    start_date = end_date - timedelta(days=90)
    eval_start_date = end_date - timedelta(days=60)

    config = BacktestConfig(
        config_name="sector_relative_ic",
        description="Sector-relative IC optimized configuration",
        start_date=start_date,
        end_date=end_date,
        eval_start_date=eval_start_date,
        eval_end_date=end_date,
        universe=universe,
        parameters=parameters,
    )

    return config


def create_optimized_config_from_ablation(ablation_results: dict) -> BacktestConfig:
    """Create optimized configuration based on ablation results."""

    if not ablation_results or "summary" not in ablation_results:
        logger.warning("No ablation results available, using baseline config")
        return create_baseline_config()

    summary = ablation_results["summary"]
    best_config = summary.get("best_config", {})

    # Extract best settings
    neutralization = best_config.get("neutralization", "no_neutralization")
    selection = best_config.get("selection", "top_bottom_25%")
    winsorization = best_config.get("winsorization", "winsor_1%_99%")
    use_sector_relative = best_config.get("use_sector_relative", False)

    # Parse selection threshold
    selection_threshold = 0.25  # default
    if "top_bottom_10%" in selection:
        selection_threshold = 0.10
    elif "top_bottom_15%" in selection:
        selection_threshold = 0.15
    elif "top_bottom_25%" in selection:
        selection_threshold = 0.25

    # Parse winsorization limits
    winsor_limits = (0.01, 0.99)  # default
    if "winsor_5%_95%" in winsorization:
        winsor_limits = (0.05, 0.95)
    elif "winsor_0%_100%" in winsorization:
        winsor_limits = (0.0, 1.0)

    # Create optimized parameters
    parameters = BacktestParameters(
        target_volatility=0.15,
        enable_vol_targeting=True,
        bps_cost=5.0,
        per_name_cap=0.05,
        cluster_cap=0.25,
        max_symbols=100,
        min_trade_weight=0.001,
        rebalance_frequency=5,  # Weekly rebalancing
        lookback_days=252,
        min_liquidity_days=20,
        min_price=20.0,
        min_volume=1000,
        enable_sector_neutralization=("sector_neutral" in neutralization or use_sector_relative),
        enable_beta_neutralization=("beta_neutral" in neutralization),
        enable_size_neutralization=False,  # Usually not helpful
        winsorization_limits=winsor_limits,
        selection_threshold=selection_threshold,
        enable_ta_pattern_filters=False,  # Keep minimal
        enable_magnitude_thresholds=False,  # Keep minimal
        enable_quality_screens=False,  # Keep minimal
    )

    universe = UniverseConfig(
        universe_type="large_cap",
        min_market_cap=1000,
        max_market_cap=float("inf"),
        sectors=[],
        exclude_sectors=[],
        custom_symbols=[],
    )

    end_date = datetime.now()
    start_date = end_date - timedelta(days=90)
    eval_start_date = end_date - timedelta(days=60)

    config = BacktestConfig(
        config_name="optimized_from_ablation",
        description=f"Optimized configuration from IC ablation: {neutralization}, {selection}, {winsorization}",
        start_date=start_date,
        end_date=end_date,
        eval_start_date=eval_start_date,
        eval_end_date=end_date,
        universe=universe,
        parameters=parameters,
    )

    return config


if __name__ == "__main__":
    # Test configurations
    baseline = create_baseline_config()
    print(f"Baseline config: {baseline.config_name}")
    print(f"Description: {baseline.description}")
    print(f"Selection threshold: {baseline.parameters.selection_threshold}")
    print(f"Sector neutralization: {baseline.parameters.enable_sector_neutralization}")

    sector_relative = create_sector_relative_config()
    print(f"\nSector-relative config: {sector_relative.config_name}")
    print(f"Sector neutralization: {sector_relative.parameters.enable_sector_neutralization}")
