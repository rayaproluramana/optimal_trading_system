#!/usr/bin/env python3
"""
Alert Rules and Monitoring Framework for Paper Trading System
============================================================

Implements comprehensive alerting rules for production monitoring.
"""

import pandas as pd
import numpy as np
import logging
import os
import json
import subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path
import sys

# Set up logging
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

def log_to_windows_event_log(message, event_type="WARNING", event_id=200):
    """Log message to Windows Event Log."""
    try:
        subprocess.run([
            "eventcreate", "/T", event_type, "/ID", str(event_id), 
            "/SO", "PTS", "/D", message
        ], check=False, capture_output=True)
        logger.info(f"Logged to Windows Event Log: {message}")
    except Exception as e:
        logger.warning(f"Failed to write to Windows Event Log: {e}")

def check_freshness_breach(manifest_file):
    """Check for freshness breach and alert."""
    logger.info("Checking for freshness breach")
    
    try:
        with open(manifest_file, 'r') as f:
            manifest = json.load(f)
        
        data_fresh = manifest.get("data_fresh", False)
        coverage_symbol = manifest.get("coverage_symbol", 0)
        
        if not data_fresh or coverage_symbol < 0.95:
            alert_message = f"FRESHNESS_BREACH: data_fresh={data_fresh}, coverage={coverage_symbol:.2f}"
            logger.error(alert_message)
            log_to_windows_event_log(alert_message, "WARNING", 201)
            
            # Action: allow scheduler retry
            logger.info("Action: Allowing scheduler retry")
            return True
        
        logger.info("✅ Freshness check passed")
        return False
        
    except Exception as e:
        logger.error(f"Failed to check freshness breach: {e}")
        return False

def check_file_integrity_breach(manifest_file, orders_file):
    """Check for file integrity breach and alert."""
    logger.info("Checking for file integrity breach")
    
    try:
        # Read manifest
        with open(manifest_file, 'r') as f:
            manifest = json.load(f)
        
        # Calculate orders file hash
        with open(orders_file, 'rb') as f:
            orders_content = f.read()
        calculated_hash = hashlib.md5(orders_content).hexdigest()
        
        # Compare with manifest hash
        manifest_hash = manifest.get("orders_hash")
        
        if calculated_hash != manifest_hash:
            alert_message = f"FILE_INTEGRITY_BREACH: calculated={calculated_hash}, manifest={manifest_hash}"
            logger.error(alert_message)
            log_to_windows_event_log(alert_message, "ERROR", 202)
            
            # Action: stop promotion, re-run job
            logger.error("Action: Stopping promotion, re-run job required")
            return True
        
        logger.info("✅ File integrity check passed")
        return False
        
    except Exception as e:
        logger.error(f"Failed to check file integrity: {e}")
        return False

def check_ca_burst(manifest_file, orders_file):
    """Check for corporate action burst and alert."""
    logger.info("Checking for corporate action burst")
    
    try:
        with open(manifest_file, 'r') as f:
            manifest = json.load(f)
        
        ca_blocked_count = manifest.get("ca_blocked_count", 0)
        n_orders = manifest.get("n_orders", 0)
        
        if n_orders > 0:
            ca_ratio = ca_blocked_count / n_orders
            if ca_ratio > 0.05:  # 5% threshold
                alert_message = f"CA_BURST: {ca_blocked_count}/{n_orders} ({ca_ratio:.1%}) > 5%"
                logger.warning(alert_message)
                log_to_windows_event_log(alert_message, "WARNING", 203)
                
                # Action: eyeball CA list
                logger.info("Action: Review corporate action list")
                return True
        
        logger.info("✅ CA burst check passed")
        return False
        
    except Exception as e:
        logger.error(f"Failed to check CA burst: {e}")
        return False

def check_false_fresh_days(manifest_file):
    """Check for false fresh days (vendor timestamp vs content mismatch)."""
    logger.info("Checking for false fresh days")
    
    try:
        with open(manifest_file, 'r') as f:
            manifest = json.load(f)
        
        data_fresh = manifest.get("data_fresh", False)
        row_fresh_rate = manifest.get("row_fresh_rate", 0)
        coverage_symbol = manifest.get("coverage_symbol", 0)
        
        # If data_fresh=True but row_fresh_rate is low, it's suspicious
        if data_fresh and row_fresh_rate < 0.95:
            alert_message = f"FALSE_FRESH_SUSPECTED: data_fresh=True but row_fresh_rate={row_fresh_rate:.2f}"
            logger.warning(alert_message)
            log_to_windows_event_log(alert_message, "WARNING", 204)
            return True
        
        # If coverage is high but row_fresh_rate is low, also suspicious
        if coverage_symbol >= 0.95 and row_fresh_rate < 0.95:
            alert_message = f"COVERAGE_ROW_MISMATCH: coverage={coverage_symbol:.2f} but row_fresh_rate={row_fresh_rate:.2f}"
            logger.warning(alert_message)
            log_to_windows_event_log(alert_message, "WARNING", 205)
            return True
        
        logger.info("✅ False fresh check passed")
        return False
        
    except Exception as e:
        logger.error(f"Failed to check false fresh days: {e}")
        return False

def check_duplicate_symbol_artifacts(orders_file):
    """Check for unexpected duplicate symbol artifacts."""
    logger.info("Checking for duplicate symbol artifacts")
    
    try:
        orders_df = pd.read_csv(orders_file)
        
        # Check for duplicate symbols in orders
        symbol_counts = orders_df["symbol"].value_counts()
        duplicates = symbol_counts[symbol_counts > 1]
        
        if len(duplicates) > 0:
            alert_message = f"DUPLICATE_SYMBOLS: {len(duplicates)} symbols appear multiple times"
            logger.warning(alert_message)
            log_to_windows_event_log(alert_message, "WARNING", 206)
            
            # Log the duplicate symbols
            for symbol, count in duplicates.items():
                logger.warning(f"  {symbol}: {count} occurrences")
            
            return True
        
        logger.info("✅ Duplicate symbol check passed")
        return False
        
    except Exception as e:
        logger.error(f"Failed to check duplicate symbols: {e}")
        return False

def check_sharpe_gating_optics(summary_file):
    """Check Sharpe gating optics (ensure NaN is preserved, not coerced to 0.0)."""
    logger.info("Checking Sharpe gating optics")
    
    try:
        with open(summary_file, 'r') as f:
            summary = json.load(f)
        
        sharpe_ratio = summary.get("sharpe_ratio")
        
        # Check if Sharpe ratio is properly handled as NaN
        if sharpe_ratio is None or (isinstance(sharpe_ratio, float) and np.isnan(sharpe_ratio)):
            logger.info("✅ Sharpe ratio properly gated as NaN")
            return False
        elif sharpe_ratio == 0.0:
            # This might be a coercion issue
            alert_message = f"SHARPE_COERCION_SUSPECTED: sharpe_ratio=0.0 (might be coerced NaN)"
            logger.warning(alert_message)
            log_to_windows_event_log(alert_message, "WARNING", 207)
            return True
        else:
            logger.info(f"✅ Sharpe ratio: {sharpe_ratio}")
            return False
        
    except Exception as e:
        logger.error(f"Failed to check Sharpe gating: {e}")
        return False

def run_week1_operational_cadence(output_dir, expected_date):
    """Run week-1 operational cadence checks."""
    logger.info("Running week-1 operational cadence checks")
    
    manifest_file = output_dir / f"manifest_{expected_date}.json"
    orders_file = output_dir / f"orders_{expected_date}.csv"
    summary_file = output_dir / f"summary_{expected_date}.json"
    
    if not all(f.exists() for f in [manifest_file, orders_file, summary_file]):
        logger.error("❌ Required files missing for operational cadence check")
        return False
    
    # Run all alert checks
    alert_checks = [
        ("Freshness Breach", lambda: check_freshness_breach(manifest_file)),
        ("File Integrity Breach", lambda: check_file_integrity_breach(manifest_file, orders_file)),
        ("CA Burst", lambda: check_ca_burst(manifest_file, orders_file)),
        ("False Fresh Days", lambda: check_false_fresh_days(manifest_file)),
        ("Duplicate Symbol Artifacts", lambda: check_duplicate_symbol_artifacts(orders_file)),
        ("Sharpe Gating Optics", lambda: check_sharpe_gating_optics(summary_file)),
    ]
    
    alerts_triggered = []
    for check_name, check_func in alert_checks:
        try:
            if check_func():
                alerts_triggered.append(check_name)
        except Exception as e:
            logger.error(f"Failed to run {check_name}: {e}")
            alerts_triggered.append(f"{check_name} (ERROR)")
    
    if alerts_triggered:
        logger.warning(f"⚠️ {len(alerts_triggered)} alerts triggered: {', '.join(alerts_triggered)}")
        return False
    else:
        logger.info("✅ All operational cadence checks passed")
        return True

def main():
    """Main alert monitoring function."""
    logger.info("🚨 Starting Alert Rules and Monitoring Framework")
    logger.info("=" * 60)
    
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
    
    # Run operational cadence checks
    success = run_week1_operational_cadence(output_dir, expected_date)
    
    logger.info("=" * 60)
    if success:
        logger.info("✅ All monitoring checks passed")
    else:
        logger.warning("⚠️ Some monitoring checks failed - review alerts")
    
    return success

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
