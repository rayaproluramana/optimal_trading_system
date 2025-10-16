#!/usr/bin/env python3
"""
Production Screener Sync Script
===============================

This script ensures the production screener uses the same configuration as the backtest.
It updates the production screener configuration to match the debug_1week backtest settings.
"""

import yaml
import logging
from pathlib import Path
from typing import Dict, Any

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


def save_config(config: Dict[str, Any], config_path: str) -> None:
    """Save configuration to YAML file."""
    try:
        with open(config_path, "w") as f:
            yaml.dump(config, f, default_flow_style=False, indent=2)
        logger.info(f"Configuration saved to {config_path}")
    except Exception as e:
        logger.error(f"Failed to save config to {config_path}: {e}")
        raise


def sync_production_screener_with_backtest():
    """Sync production screener configuration with backtest settings."""

    # Load the synced configuration we created
    synced_config_path = "configs/prod_screener_synced.yaml"
    if not Path(synced_config_path).exists():
        logger.error(f"Synced configuration not found at {synced_config_path}")
        return False

    synced_config = load_config(synced_config_path)

    # Update the main screener configuration
    screener_config_path = "configs/screener.yaml"
    if Path(screener_config_path).exists():
        screener_config = load_config(screener_config_path)

        # Merge the synced configuration with the existing screener config
        # This preserves existing screener-specific settings while adding backtest sync
        screener_config.update(
            {
                "universe": synced_config.get("universe", {}),
                "signals": synced_config.get("signals", {}),
                "sizing": synced_config.get("sizing", {}),
                "execution": synced_config.get("execution", {}),
                "risk_management": synced_config.get("risk_management", {}),
                "regime": synced_config.get("regime", {}),
                "regime_sizing": synced_config.get("regime_sizing", {}),
                "technical_analysis": synced_config.get("technical_analysis", {}),
                "data": synced_config.get("data", {}),
                "costs": synced_config.get("costs", {}),
                "output": synced_config.get("output", {}),
                "logging": synced_config.get("logging", {}),
                "monitoring": synced_config.get("monitoring", {}),
                "validation": synced_config.get("validation", {}),
            }
        )

        # Save the updated screener configuration
        save_config(screener_config, screener_config_path)
        logger.info("✅ Production screener configuration synced with backtest")

    # Update the production backtest configuration to ensure consistency
    prod_backtest_path = "configs/prod_backtest.yaml"
    if Path(prod_backtest_path).exists():
        prod_config = load_config(prod_backtest_path)

        # Update key settings to match debug_1week configuration
        prod_config.update(
            {
                "universe": {
                    "file": "configs/universe_nse_100.txt",
                    "fallback": [
                        "SBIN.NS",
                        "ICICIBANK.NS",
                        "RELIANCE.NS",
                        "HDFCBANK.NS",
                        "TCS.NS",
                        "INFY.NS",
                    ],
                    "policy": "static",
                    "max_symbols": 5,  # Match debug_1week
                    "universe_type": "nifty_50",  # Match debug_1week
                },
                "signals": synced_config.get("signals", {}),
                "sizing": synced_config.get("sizing", {}),
                "execution": synced_config.get("execution", {}),
                "regime": synced_config.get("regime", {}),
                "regime_sizing": synced_config.get("regime_sizing", {}),
                "costs": synced_config.get("costs", {}),
                "output": synced_config.get("output", {}),
            }
        )

        # Save the updated production backtest configuration
        save_config(prod_config, prod_backtest_path)
        logger.info("✅ Production backtest configuration synced with debug_1week")

    return True


def main():
    """Main function."""
    logger.info("🔄 Syncing production screener with backtest configuration...")

    try:
        success = sync_production_screener_with_backtest()

        if success:
            logger.info("✅ Production screener successfully synced with backtest!")
            logger.info("📋 Summary of changes:")
            logger.info("   - Updated screener.yaml with backtest settings")
            logger.info("   - Updated prod_backtest.yaml with debug_1week settings")
            logger.info("")
            logger.info("🚀 Production screener is now synced with backtest configuration")
        else:
            logger.error("❌ Failed to sync production screener with backtest")
            return 1

    except Exception as e:
        logger.error(f"❌ Error during sync: {e}")
        return 1

    return 0


if __name__ == "__main__":
    exit(main())
