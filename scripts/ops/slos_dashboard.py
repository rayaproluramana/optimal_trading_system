#!/usr/bin/env python3
"""
SLOs Tracking Dashboard for Paper Trading System
===============================================

Tracks key SLOs at a glance for production monitoring.
"""

import pandas as pd
import numpy as np
import logging
import os
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
import sys

# Set up logging
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

def load_holidays_from_csv():
    """Load holidays from CSV file with fallback to hardcoded list."""
    holidays_file = Path("data/holidays.csv")
    if holidays_file.exists():
        holidays_df = pd.read_csv(holidays_file)
        holidays = set(pd.to_datetime(holidays_df["date"]).dt.date)
        return holidays
    else:
        # Fallback to hardcoded holidays
        return set(pd.to_datetime([
            "2024-01-26", "2024-03-08", "2024-03-29", "2024-04-11", "2024-04-17",
            "2024-05-01", "2024-06-17", "2024-08-15", "2024-08-26", "2024-10-02",
            "2024-10-12", "2024-10-31", "2024-11-01", "2024-11-15", "2024-12-25",
            "2025-01-26", "2025-03-14", "2025-04-18", "2025-04-21", "2025-05-01",
            "2025-06-06", "2025-08-15", "2025-09-07", "2025-10-02", "2025-10-20",
            "2025-10-21", "2025-11-05", "2025-12-25",
        ]).date)

def get_trading_days(start_date, end_date, holidays):
    """Get list of trading days between start and end dates."""
    trading_days = []
    current_date = start_date
    
    while current_date <= end_date:
        if current_date.weekday() < 5 and current_date not in holidays:  # Monday=0, Friday=4
            trading_days.append(current_date)
        current_date += timedelta(days=1)
    
    return trading_days

def calculate_slos(output_dir, lookback_days=30):
    """Calculate SLOs over the specified lookback period."""
    logger.info(f"Calculating SLOs over last {lookback_days} trading days")
    
    # Get holidays and trading days
    holidays = load_holidays_from_csv()
    end_date = datetime.now().date()
    start_date = end_date - timedelta(days=lookback_days * 2)  # Extra buffer
    trading_days = get_trading_days(start_date, end_date, holidays)
    
    # Take last N trading days
    recent_trading_days = trading_days[-lookback_days:] if len(trading_days) >= lookback_days else trading_days
    logger.info(f"Evaluating {len(recent_trading_days)} trading days")
    
    if len(recent_trading_days) < 5:
        logger.error(f"Insufficient trading days: {len(recent_trading_days)} < 5")
        return None
    
    # Load manifests for each day
    manifests = []
    for trade_date in recent_trading_days:
        manifest_file = output_dir / f"manifest_{trade_date}.json"
        if manifest_file.exists():
            try:
                with open(manifest_file, 'r') as f:
                    manifest = json.load(f)
                manifests.append(manifest)
            except Exception as e:
                logger.warning(f"Failed to load manifest for {trade_date}: {e}")
    
    if len(manifests) == 0:
        logger.error("No manifests found")
        return None
    
    # Calculate SLOs
    slos = {
        # SLO 1: Run success rate ≥ 99%
        "run_success_rate": len([m for m in manifests if m.get("data_fresh", False)]) / len(manifests),
        
        # SLO 2: Freshness hit rate (data_fresh=True) ≥ 97%
        "freshness_hit_rate": len([m for m in manifests if m.get("data_fresh", False)]) / len(manifests),
        
        # SLO 3: Coverage_symbol ≥ 0.97 and row_fresh_rate ≥ 0.99
        "coverage_symbol_ok": len([m for m in manifests if m.get("coverage_symbol", 0) >= 0.97]) / len(manifests),
        "row_fresh_rate_ok": len([m for m in manifests if m.get("row_fresh_rate", 0) >= 0.99]) / len(manifests),
        
        # SLO 4: Retry rate ≤ 10% (watch vendor drift)
        "retry_rate": len([m for m in manifests if not m.get("data_fresh", False)]) / len(manifests),
        
        # SLO 5: Promotion integrity errors = 0
        "promotion_integrity_errors": len([m for m in manifests if "orders_hash" not in m]),
        
        # Additional metrics
        "avg_coverage_symbol": np.mean([m.get("coverage_symbol", 0) for m in manifests]),
        "avg_row_fresh_rate": np.mean([m.get("row_fresh_rate", 0) for m in manifests]),
        "avg_runtime_seconds": np.mean([m.get("runtime_seconds", 0) for m in manifests]),
        "total_runs": len(manifests),
        "fresh_runs": len([m for m in manifests if m.get("data_fresh", False)]),
        "stale_runs": len([m for m in manifests if not m.get("data_fresh", False)]),
    }
    
    return slos

def display_slos_dashboard(slos):
    """Display SLOs dashboard."""
    logger.info("=" * 80)
    logger.info("📊 SLOs TRACKING DASHBOARD")
    logger.info("=" * 80)
    
    # SLO 1: Run success rate ≥ 99%
    success_rate = slos["run_success_rate"]
    success_status = "✅ PASS" if success_rate >= 0.99 else "❌ FAIL"
    logger.info(f"1. Run Success Rate: {success_status} ({success_rate:.1%} >= 99%)")
    
    # SLO 2: Freshness hit rate ≥ 97%
    freshness_rate = slos["freshness_hit_rate"]
    freshness_status = "✅ PASS" if freshness_rate >= 0.97 else "❌ FAIL"
    logger.info(f"2. Freshness Hit Rate: {freshness_status} ({freshness_rate:.1%} >= 97%)")
    
    # SLO 3: Coverage and Row Fresh Rate
    coverage_ok = slos["coverage_symbol_ok"]
    row_fresh_ok = slos["row_fresh_rate_ok"]
    coverage_status = "✅ PASS" if coverage_ok >= 0.97 else "❌ FAIL"
    row_fresh_status = "✅ PASS" if row_fresh_ok >= 0.99 else "❌ FAIL"
    logger.info(f"3. Coverage Symbol OK: {coverage_status} ({coverage_ok:.1%} >= 97%)")
    logger.info(f"   Row Fresh Rate OK: {row_fresh_status} ({row_fresh_ok:.1%} >= 99%)")
    
    # SLO 4: Retry rate ≤ 10%
    retry_rate = slos["retry_rate"]
    retry_status = "✅ PASS" if retry_rate <= 0.10 else "❌ FAIL"
    logger.info(f"4. Retry Rate: {retry_status} ({retry_rate:.1%} <= 10%)")
    
    # SLO 5: Promotion integrity errors = 0
    integrity_errors = slos["promotion_integrity_errors"]
    integrity_status = "✅ PASS" if integrity_errors == 0 else "❌ FAIL"
    logger.info(f"5. Promotion Integrity Errors: {integrity_status} ({integrity_errors} = 0)")
    
    # Additional metrics
    logger.info("=" * 80)
    logger.info("📈 ADDITIONAL METRICS")
    logger.info("=" * 80)
    logger.info(f"Average Coverage Symbol: {slos['avg_coverage_symbol']:.1%}")
    logger.info(f"Average Row Fresh Rate: {slos['avg_row_fresh_rate']:.1%}")
    logger.info(f"Average Runtime: {slos['avg_runtime_seconds']:.1f}s")
    logger.info(f"Total Runs: {slos['total_runs']}")
    logger.info(f"Fresh Runs: {slos['fresh_runs']}")
    logger.info(f"Stale Runs: {slos['stale_runs']}")
    
    # Overall SLO status
    all_slos_passed = all([
        success_rate >= 0.99,
        freshness_rate >= 0.97,
        coverage_ok >= 0.97,
        row_fresh_ok >= 0.99,
        retry_rate <= 0.10,
        integrity_errors == 0
    ])
    
    overall_status = "✅ ALL SLOs PASSED" if all_slos_passed else "⚠️ SOME SLOs FAILED"
    logger.info("=" * 80)
    logger.info(f"📊 OVERALL SLO STATUS: {overall_status}")
    logger.info("=" * 80)
    
    return all_slos_passed

def main():
    """Main SLOs tracking function."""
    logger.info("📊 Starting SLOs Tracking Dashboard")
    
    # Check output directory
    output_dir = Path("outputs/paper")
    if not output_dir.exists():
        logger.error("❌ Output directory does not exist")
        return False
    
    # Calculate SLOs
    slos = calculate_slos(output_dir)
    
    if slos is None:
        logger.error("❌ Failed to calculate SLOs")
        return False
    
    # Display dashboard
    all_passed = display_slos_dashboard(slos)
    
    # Save SLOs report
    report_file = output_dir / f"slos_report_{datetime.now().strftime('%Y%m%d')}.json"
    with open(report_file, 'w') as f:
        json.dump(slos, f, indent=2, default=str)
    
    logger.info(f"SLOs report saved to: {report_file}")
    
    return all_passed

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
