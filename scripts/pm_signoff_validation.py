#!/usr/bin/env python3
"""
Config Drift Detection Script
=============================

Detects configuration drift between backtest and production configurations.
Ensures apples-to-apples comparison between backtest and production.
"""

import yaml
import json
import logging
from pathlib import Path
from typing import Dict, Any, List

# Configure logging
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)


def load_config(config_path: str) -> Dict[str, Any]:
    """Load configuration from YAML file."""
    try:
        with open(config_path, "r") as f:
            return yaml.safe_load(f)
    except Exception as e:
        logger.error(f"Failed to load config from {config_path}: {e}")
        raise


def detect_config_drift() -> bool:
    """Detect configuration drift between backtest and production."""

    # Load configurations
    try:
        screener_config = load_config("configs/screener.yaml")
        prod_backtest_config = load_config("configs/prod_backtest.yaml")
    except Exception as e:
        logger.error(f"Failed to load configurations: {e}")
        return False

    # Key configuration sections to compare
    keys_to_check = ["universe", "signals", "sizing", "execution", "costs"]

    # Check for drift
    drift_found = False
    drift_details = {}

    for key in keys_to_check:
        screener_value = screener_config.get(key, {})
        prod_value = prod_backtest_config.get(key, {})

        if screener_value != prod_value:
            drift_found = True
            drift_details[key] = {"screener": screener_value, "prod_backtest": prod_value}
            logger.warning(f"Config drift detected in '{key}' section")

    if drift_found:
        logger.error("Configuration drift detected!")
        logger.error(f"Drift details: {json.dumps(drift_details, indent=2)}")
        return False
    else:
        logger.info("✅ No configuration drift detected")
        return True


def validate_kelly_consistency() -> bool:
    """Validate Kelly fraction consistency across configurations."""

    try:
        screener_config = load_config("configs/screener.yaml")
        prod_backtest_config = load_config("configs/prod_backtest.yaml")
        debug_baseline_config = load_config("configs/debug_baseline.yaml")
    except Exception as e:
        logger.error(f"Failed to load configurations: {e}")
        return False

    # Extract Kelly fractions
    screener_kelly = screener_config.get("sizing", {}).get("kelly_fraction")
    prod_kelly = prod_backtest_config.get("sizing", {}).get("kelly_fraction")
    debug_kelly = debug_baseline_config.get("sizing", {}).get("kelly_fraction")

    logger.info(
        f"Kelly fractions - Screener: {screener_kelly}, Prod: {prod_kelly}, Debug: {debug_kelly}"
    )

    # Check consistency
    if screener_kelly != prod_kelly:
        logger.error(f"Kelly fraction drift: Screener={screener_kelly}, Prod={prod_kelly}")
        return False

    if debug_kelly != prod_kelly:
        logger.error(f"Kelly fraction drift: Debug={debug_kelly}, Prod={prod_kelly}")
        return False

    logger.info("✅ Kelly fraction consistency validated")
    return True


def validate_universe_consistency() -> bool:
    """Validate universe consistency."""

    try:
        # Import here to avoid module path issues
        import sys
        from pathlib import Path

        sys.path.append(str(Path(__file__).parent.parent))

        from core_functionality.universe_determinism import universe_manager

        # Check debug_1week universe
        debug_universe = universe_manager.get_universe("debug_1week")
        if not debug_universe:
            logger.error("Debug 1-week universe not found")
            return False

        symbols = debug_universe.get_symbols()
        logger.info(
            f"Debug 1-week universe: {len(symbols)} symbols, checksum: {debug_universe.checksum}"
        )
        logger.info(f"Symbols: {symbols}")

        # Validate symbol count
        if len(symbols) != 5:
            logger.error(f"Expected 5 symbols, got {len(symbols)}")
            return False

        logger.info("✅ Universe consistency validated")
        return True

    except Exception as e:
        logger.error(f"Universe validation failed: {e}")
        return False


def main():
    """Main function."""
    logger.info("🔍 Running PM Sign-off Configuration Validation...")

    all_passed = True

    # 1. Config drift detection
    logger.info("1. Checking for configuration drift...")
    if not detect_config_drift():
        all_passed = False

    # 2. Kelly fraction consistency
    logger.info("2. Validating Kelly fraction consistency...")
    if not validate_kelly_consistency():
        all_passed = False

    # 3. Universe consistency
    logger.info("3. Validating universe consistency...")
    if not validate_universe_consistency():
        all_passed = False

    # Summary
    if all_passed:
        logger.info("✅ All PM sign-off checks passed!")
        logger.info("🚀 System is ready for production deployment")
        return 0
    else:
        logger.error("❌ PM sign-off checks failed!")
        logger.error("🔧 Please fix configuration issues before deployment")
        return 1


if __name__ == "__main__":
    exit(main())
