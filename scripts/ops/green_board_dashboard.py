#!/usr/bin/env python3
"""
Daily Green Board SLOs Dashboard for Paper Trading System
========================================================

Displays the 6 key SLOs at the top of each run's log or summary.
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

def display_green_board_slos(manifest_file, summary_file):
    """Display daily green board SLOs."""
    logger.info("=" * 80)
    logger.info("📊 DAILY GREEN BOARD SLOs")
    logger.info("=" * 80)
    
    try:
        with open(manifest_file, 'r') as f:
            manifest = json.load(f)
        
        with open(summary_file, 'r') as f:
            summary = json.load(f)
        
        # SLO 1: Data Freshness
        data_fresh = manifest.get("data_fresh", False)
        price_asof_date = manifest.get("price_asof_date")
        expected_trade_date = manifest.get("expected_trade_date")
        
        freshness_status = "✅ FRESH" if data_fresh and (price_asof_date == expected_trade_date) else "❌ STALE"
        logger.info(f"1. Data Freshness: {freshness_status}")
        logger.info(f"   Expected: {expected_trade_date}, As-Of: {price_asof_date}")
        
        # SLO 2: Coverage (symbols)
        coverage = manifest.get("coverage_symbol", 0)
        coverage_status = "✅ PASS" if coverage >= 0.95 else "❌ FAIL"
        logger.info(f"2. Coverage (symbols): {coverage_status} ({coverage:.1%} >= 95%)")
        
        # SLO 3: Row Fresh Rate
        row_fresh_rate = manifest.get("row_fresh_rate", 0)
        row_fresh_status = "✅ PASS" if row_fresh_rate >= 0.98 else "⚠️ WARN"
        logger.info(f"3. Row Fresh Rate: {row_fresh_status} ({row_fresh_rate:.1%} >= 98%)")
        
        # SLO 4: CA Blocks
        ca_blocks = manifest.get("ca_blocked_count", 0)
        logger.info(f"4. CA Blocks: {ca_blocks} (informational)")
        
        # SLO 5: Fallback Use
        slippage_model = manifest.get("slippage_model_used", "")
        fallback_used = "ltp" in slippage_model.lower() or "vwap" in slippage_model.lower()
        fallback_status = "⚠️ WARN" if fallback_used else "✅ NONE"
        logger.info(f"5. Fallback Use: {fallback_status} ({slippage_model})")
        
        # SLO 6: Runtime & Exit
        generation_time = manifest.get("generation_time")
        if generation_time:
            gen_dt = datetime.fromisoformat(generation_time.replace('Z', '+00:00'))
            runtime = (datetime.now() - gen_dt.replace(tzinfo=None)).total_seconds()
            runtime_status = "✅ PASS" if runtime < 180 else "❌ FAIL"
            logger.info(f"6. Runtime: {runtime_status} ({runtime:.1f}s < 180s)")
        
        # Overall Status
        all_passed = all([
            data_fresh and (price_asof_date == expected_trade_date),
            coverage >= 0.95,
            not fallback_used,
            runtime < 180 if generation_time else True
        ])
        
        overall_status = "✅ ALL SLOs PASSED" if all_passed else "⚠️ SOME SLOs FAILED"
        logger.info("=" * 80)
        logger.info(f"📊 OVERALL STATUS: {overall_status}")
        logger.info("=" * 80)
        
        return all_passed
        
    except Exception as e:
        logger.error(f"Failed to display green board SLOs: {e}")
        return False

def generate_operational_summary(output_dir, expected_date):
    """Generate comprehensive operational summary."""
    logger.info("📋 Generating Operational Summary")
    
    manifest_file = output_dir / f"manifest_{expected_date}.json"
    summary_file = output_dir / f"summary_{expected_date}.json"
    orders_file = output_dir / f"orders_{expected_date}.csv"
    
    if not all(f.exists() for f in [manifest_file, summary_file, orders_file]):
        logger.error("❌ Required files missing for operational summary")
        return False
    
    try:
        # Load data
        with open(manifest_file, 'r') as f:
            manifest = json.load(f)
        
        with open(summary_file, 'r') as f:
            summary = json.load(f)
        
        orders_df = pd.read_csv(orders_file)
        
        # Generate summary
        operational_summary = {
            "date": expected_date.isoformat(),
            "generation_time": manifest.get("generation_time"),
            "slo_status": {
                "data_freshness": manifest.get("data_fresh", False),
                "coverage_symbol": manifest.get("coverage_symbol", 0),
                "row_fresh_rate": manifest.get("row_fresh_rate", 0),
                "ca_blocked_count": manifest.get("ca_blocked_count", 0),
                "fallback_used": "ltp" in manifest.get("slippage_model_used", "").lower() or "vwap" in manifest.get("slippage_model_used", "").lower(),
                "slippage_model": manifest.get("slippage_model_used", ""),
            },
            "trading_metrics": {
                "n_orders": len(orders_df),
                "total_notional": orders_df["notional"].sum() if len(orders_df) > 0 else 0,
                "total_weight": orders_df["target_weight"].sum() if len(orders_df) > 0 else 0,
                "buy_orders": len(orders_df[orders_df["side"] == "BUY"]) if len(orders_df) > 0 else 0,
                "sell_orders": len(orders_df[orders_df["side"] == "SELL"]) if len(orders_df) > 0 else 0,
                "avg_slippage_bps": orders_df["slippage_bps"].mean() if len(orders_df) > 0 else 0,
            },
            "data_quality": {
                "price_asof_date": manifest.get("price_asof_date"),
                "expected_trade_date": manifest.get("expected_trade_date"),
                "orders_hash": manifest.get("orders_hash"),
                "file_integrity": "verified" if manifest.get("orders_hash") else "unknown",
            },
            "alerts": {
                "freshness_breach": not manifest.get("data_fresh", False) or manifest.get("coverage_symbol", 0) < 0.95,
                "ca_burst": manifest.get("ca_blocked_count", 0) > 0,
                "fallback_used": "ltp" in manifest.get("slippage_model_used", "").lower() or "vwap" in manifest.get("slippage_model_used", "").lower(),
            }
        }
        
        # Save operational summary
        ops_summary_file = output_dir / f"operational_summary_{expected_date}.json"
        with open(ops_summary_file, 'w') as f:
            json.dump(operational_summary, f, indent=2, default=str)
        
        logger.info(f"✅ Operational summary saved to: {ops_summary_file}")
        return True
        
    except Exception as e:
        logger.error(f"Failed to generate operational summary: {e}")
        return False

def main():
    """Main dashboard function."""
    logger.info("📊 Starting Daily Green Board SLOs Dashboard")
    
    # Get expected trade date
    import sys
    sys.path.append('.')
    from enhanced_real_data_paper_trading import expected_trade_date
    expected_date = expected_trade_date()
    logger.info(f"Expected trade date: {expected_date}")
    
    # Check output directory
    output_dir = Path("outputs/paper")
    if not output_dir.exists():
        logger.error("❌ Output directory does not exist")
        return False
    
    manifest_file = output_dir / f"manifest_{expected_date}.json"
    summary_file = output_dir / f"summary_{expected_date}.json"
    
    if not manifest_file.exists() or not summary_file.exists():
        logger.error("❌ Required files missing - run paper trading script first")
        return False
    
    # Display green board SLOs
    slos_passed = display_green_board_slos(manifest_file, summary_file)
    
    # Generate operational summary
    summary_generated = generate_operational_summary(output_dir, expected_date)
    
    return slos_passed and summary_generated

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
