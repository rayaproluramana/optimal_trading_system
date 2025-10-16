#!/usr/bin/env python3
"""
Weekly Net/Gross Autopilot Controller

This script runs every Friday EOD (IST) to adjust runtime knobs
to keep Net/Gross ratio centered around 0.94-0.96.

Usage:
    python scripts/autopilot_netgross.py
"""

import json
import numpy as np
import pandas as pd
import pathlib as P
import logging
from datetime import datetime

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

TARGET = 0.94  # Net/Gross target
GAIN_KAPPA = 0.5  # Gentle gain for kappa adjustment
GAIN_BAND = 0.4  # Gentle gain for band adjustment


def five_day_ratio_ex_t0(net, gross):
    """Calculate 5-day Net/Gross ratio excluding first 5-day block (ramp artifacts)."""
    try:
        # Convert to pandas Series if not already
        net_series = pd.Series(net) if not isinstance(net, pd.Series) else net
        gross_series = pd.Series(gross) if not isinstance(gross, pd.Series) else gross

        # Calculate rolling 5-day standard deviations
        net_std = net_series.rolling(5).std().dropna()
        gross_std = gross_series.rolling(5).std().dropna()

        # Calculate ratio and exclude first 5-day block
        if len(net_std) > 5 and len(gross_std) > 5:
            ngr = (net_std / gross_std).iloc[5:].mean()
            return float(ngr)
        else:
            logger.warning("Insufficient data for 5-day ratio calculation")
            return 1.0

    except Exception as e:
        logger.error(f"Error calculating 5-day ratio: {e}")
        return 1.0


def load_pnl_series(series_path: str) -> pd.DataFrame:
    """Load PnL series from parquet file."""
    try:
        series_path = P.Path(series_path)
        if series_path.exists():
            series = pd.read_parquet(series_path)
            logger.info(f"Loaded PnL series: {len(series)} rows")
            return series
        else:
            logger.warning(f"PnL series file not found: {series_path}")
            return pd.DataFrame()
    except Exception as e:
        logger.error(f"Error loading PnL series: {e}")
        return pd.DataFrame()


def update_runtime_knobs(cfg_path: str, ngr_5d: float) -> dict:
    """Update runtime knobs based on Net/Gross ratio."""
    try:
        cfg_path = P.Path(cfg_path)

        # Load current knobs
        if cfg_path.exists():
            knobs = json.loads(cfg_path.read_text())
        else:
            logger.warning("Runtime knobs file not found, creating default")
            knobs = {
                "kappa": 3.0,
                "band_drift": 0.0040,
                "band_full": 0.0035,
                "target_smoothing": 0.20,
                "lambda_corr": 0.18,
                "per_name_cap": 0.05,
                "per_cluster_cap": 0.30,
                "min_hold_days": 4,
                "min_hold_tiny_threshold": 0.02,
                "quiet_day_threshold": 3.0,
                "thin_edge_threshold": 1.0,
                "autopilot_target": 0.94,
                "autopilot_gain": 0.5,
                "version": "v1.3.9",
            }

        # Calculate error
        error = ngr_5d - TARGET

        # Update kappa (L1 trade penalty)
        kappa_current = knobs.get("kappa", 3.0)
        kappa_new = np.clip(kappa_current * (1 + GAIN_KAPPA * error), 2.4, 3.2)

        # Update band_drift (T/Th no-trade band)
        band_drift_current = knobs.get("band_drift", 0.0040)
        band_drift_new = np.clip(band_drift_current * (1 + GAIN_BAND * error), 0.0025, 0.0045)

        # Update knobs
        knobs.update(
            {
                "kappa": float(kappa_new),
                "band_drift": float(band_drift_new),
                "last_updated": datetime.now().isoformat(),
                "last_ngr_5d": float(ngr_5d),
                "last_error": float(error),
            }
        )

        # Save updated knobs
        cfg_path.parent.mkdir(parents=True, exist_ok=True)
        cfg_path.write_text(json.dumps(knobs, indent=2))

        logger.info(f"Updated runtime knobs:")
        logger.info(f"  NGR_5d: {ngr_5d:.3f}")
        logger.info(f"  Error: {error:.3f}")
        logger.info(f"  κ: {kappa_current:.1f} → {kappa_new:.1f}")
        logger.info(f"  band_drift: {band_drift_current:.4f} → {band_drift_new:.4f}")

        return knobs

    except Exception as e:
        logger.error(f"Error updating runtime knobs: {e}")
        return {}


def main():
    """Main autopilot function."""
    logger.info("=== WEEKLY NET/GROSS AUTOPILOT STARTING ===")

    # Paths
    cfg_path = "manifests/runtime_knobs.json"
    series_path = "runs/metrics/pnl_series.parquet"

    # Load PnL series
    series = load_pnl_series(series_path)
    if series.empty:
        logger.error("No PnL series data available")
        return 1

    # Check required columns
    required_cols = ["date", "gross", "net"]
    missing_cols = [col for col in required_cols if col not in series.columns]
    if missing_cols:
        logger.error(f"Missing required columns: {missing_cols}")
        return 1

    # Calculate 5-day Net/Gross ratio
    ngr_5d = five_day_ratio_ex_t0(series["net"], series["gross"])
    logger.info(f"5-day Net/Gross ratio: {ngr_5d:.3f}")

    # Update runtime knobs
    knobs = update_runtime_knobs(cfg_path, ngr_5d)
    if not knobs:
        logger.error("Failed to update runtime knobs")
        return 1

    # Print summary
    print(
        json.dumps(
            {
                "ngr_5d": round(ngr_5d, 3),
                "target": TARGET,
                "error": round(ngr_5d - TARGET, 3),
                "kappa": round(knobs.get("kappa", 3.0), 1),
                "band_drift": round(knobs.get("band_drift", 0.0040), 4),
                "timestamp": datetime.now().isoformat(),
            },
            indent=2,
        )
    )

    logger.info("=== WEEKLY NET/GROSS AUTOPILOT COMPLETED ===")
    return 0


if __name__ == "__main__":
    exit(main())

