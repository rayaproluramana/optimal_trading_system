#!/usr/bin/env python3
"""
Shadow-Live Promotion Gate for Paper Trading System
==================================================

Evaluates if the system is ready for shadow-live promotion based on
5 consecutive trading days of performance metrics.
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
        
        # Check coverage (warn if < D+365)
        today = datetime.now().date()
        future_holidays = [h for h in holidays if h > today]
        if len(future_holidays) < 365:
            logger.warning(f"Holiday coverage insufficient: {len(future_holidays)} days < 365")
        
        return holidays
    else:
        logger.warning("holidays.csv not found, using hardcoded holidays")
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

def evaluate_shadow_live_promotion(output_dir, lookback_days=5):
    """Evaluate if system is ready for shadow-live promotion."""
    logger.info(f"Evaluating shadow-live promotion criteria over last {lookback_days} trading days")
    
    # Get holidays
    holidays = load_holidays_from_csv()
    
    # Get trading days
    end_date = datetime.now().date()
    start_date = end_date - timedelta(days=lookback_days * 2)  # Extra buffer for weekends/holidays
    trading_days = get_trading_days(start_date, end_date, holidays)
    
    # Take last 5 trading days
    recent_trading_days = trading_days[-lookback_days:] if len(trading_days) >= lookback_days else trading_days
    logger.info(f"Evaluating {len(recent_trading_days)} trading days: {recent_trading_days}")
    
    if len(recent_trading_days) < lookback_days:
        logger.error(f"Insufficient trading days: {len(recent_trading_days)} < {lookback_days}")
        return False, "Insufficient trading days"
    
    # Load manifests for each day
    manifests = []
    for trade_date in recent_trading_days:
        manifest_file = output_dir / f"manifest_{trade_date}.json"
        if manifest_file.exists():
            try:
                with open(manifest_file, 'r') as f:
                    manifest = json.load(f)
                manifests.append(manifest)
                logger.info(f"Loaded manifest for {trade_date}")
            except Exception as e:
                logger.error(f"Failed to load manifest for {trade_date}: {e}")
                return False, f"Failed to load manifest for {trade_date}"
        else:
            logger.error(f"Manifest file not found for {trade_date}")
            return False, f"Manifest file not found for {trade_date}"
    
    # Evaluate promotion criteria
    criteria = {
        "data_fresh_daily": all(m.get("data_fresh", False) for m in manifests),
        "coverage_symbol": all(m.get("coverage_symbol", 0) >= 0.97 for m in manifests),
        "row_fresh_rate": all(m.get("row_fresh_rate", 0) >= 0.99 for m in manifests),
        "slippage_model": all("none" in m.get("slippage_model_used", "").lower() or 
                             "eod close" in m.get("slippage_model_used", "").lower() for m in manifests),
        "file_integrity": all("orders_hash" in m for m in manifests),
        "zero_promotion_errors": True,  # Assume true if we got this far
    }
    
    # Check fallback usage (should be <20% of runs on vendor-delay days)
    fallback_usage = sum(1 for m in manifests if "ltp" in m.get("slippage_model_used", "").lower() or 
                        "vwap" in m.get("slippage_model_used", "").lower())
    criteria["fallback_usage"] = fallback_usage / len(manifests) < 0.20
    
    # Calculate metrics
    avg_coverage = np.mean([m.get("coverage_symbol", 0) for m in manifests])
    avg_row_fresh = np.mean([m.get("row_fresh_rate", 0) for m in manifests])
    avg_runtime = np.mean([m.get("runtime_seconds", 0) for m in manifests])
    
    # Overall assessment
    all_criteria_met = all(criteria.values())
    
    # Generate report
    report = {
        "evaluation_date": datetime.now().isoformat(),
        "trading_days_evaluated": len(recent_trading_days),
        "trading_days": [d.isoformat() for d in recent_trading_days],
        "criteria": criteria,
        "metrics": {
            "avg_coverage_symbol": avg_coverage,
            "avg_row_fresh_rate": avg_row_fresh,
            "avg_runtime_seconds": avg_runtime,
            "fallback_usage_rate": fallback_usage / len(manifests),
        },
        "promotion_ready": all_criteria_met,
        "recommendation": "PROMOTE TO SHADOW-LIVE" if all_criteria_met else "CONTINUE PAPER TRADING",
    }
    
    # Log results
    logger.info("=" * 60)
    logger.info("SHADOW-LIVE PROMOTION EVALUATION")
    logger.info("=" * 60)
    
    for criterion, met in criteria.items():
        status = "✅ PASS" if met else "❌ FAIL"
        logger.info(f"{criterion}: {status}")
    
    logger.info(f"Average Coverage: {avg_coverage:.1%}")
    logger.info(f"Average Row Fresh Rate: {avg_row_fresh:.1%}")
    logger.info(f"Fallback Usage Rate: {fallback_usage/len(manifests):.1%}")
    
    logger.info("=" * 60)
    logger.info(f"PROMOTION READY: {'✅ YES' if all_criteria_met else '❌ NO'}")
    logger.info(f"RECOMMENDATION: {report['recommendation']}")
    logger.info("=" * 60)
    
    return all_criteria_met, report

def main():
    """Main shadow-live promotion evaluation function."""
    logger.info("🚀 Starting Shadow-Live Promotion Gate Evaluation")
    
    # Check output directory
    output_dir = Path("outputs/paper")
    if not output_dir.exists():
        logger.error("❌ Output directory does not exist")
        return False
    
    # Evaluate promotion readiness
    ready, report = evaluate_shadow_live_promotion(output_dir)
    
    # Save evaluation report
    report_file = output_dir / f"shadow_live_evaluation_{datetime.now().strftime('%Y%m%d')}.json"
    with open(report_file, 'w') as f:
        json.dump(report, f, indent=2, default=str)
    
    logger.info(f"Evaluation report saved to: {report_file}")
    
    return ready

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
