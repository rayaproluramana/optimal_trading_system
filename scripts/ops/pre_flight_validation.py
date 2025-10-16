#!/usr/bin/env python3
"""
Pre-Flight Validation Script for Paper Trading System
====================================================

One-time pre-flight validation to ensure production readiness.
Run this before deploying to production.
"""

import pandas as pd
import numpy as np
import logging
import os
import json
import hashlib
import subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path
import sys

# Set up logging
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

def check_manifest_integrity(manifest_file):
    """Check manifest file has all required fields."""
    logger.info(f"Checking manifest integrity: {manifest_file}")
    
    required_fields = [
        "expected_trade_date", "price_asof_date", "data_fresh", 
        "row_fresh_rate", "coverage_symbol", "slippage_model_used", "orders_hash"
    ]
    
    try:
        with open(manifest_file, 'r') as f:
            manifest = json.load(f)
        
        missing_fields = [field for field in required_fields if field not in manifest]
        if missing_fields:
            logger.error(f"❌ Missing required fields: {missing_fields}")
            return False
        
        logger.info("✅ All required manifest fields present")
        
        # Check data types and ranges
        if not isinstance(manifest["data_fresh"], bool):
            logger.error("❌ data_fresh should be boolean")
            return False
        
        if not 0 <= manifest["coverage_symbol"] <= 1:
            logger.error("❌ coverage_symbol should be between 0 and 1")
            return False
        
        if not 0 <= manifest["row_fresh_rate"] <= 1:
            logger.error("❌ row_fresh_rate should be between 0 and 1")
            return False
        
        logger.info("✅ Manifest data types and ranges valid")
        return True
        
    except Exception as e:
        logger.error(f"❌ Failed to read manifest: {e}")
        return False

def check_file_naming_convention(output_dir, expected_date):
    """Check that files use IST expected date naming."""
    logger.info(f"Checking file naming convention for {expected_date}")
    
    expected_files = [
        f"orders_{expected_date}.csv",
        f"signals_{expected_date}.csv", 
        f"manifest_{expected_date}.json",
        f"summary_{expected_date}.json"
    ]
    
    all_present = True
    for filename in expected_files:
        filepath = Path(output_dir) / filename
        if filepath.exists():
            logger.info(f"✅ Found: {filename}")
        else:
            logger.error(f"❌ Missing: {filename}")
            all_present = False
    
    return all_present

def check_pending_to_final_rename(output_dir, expected_date):
    """Check that .pending files were properly renamed to final."""
    logger.info("Checking pending to final rename pattern")
    
    pending_file = Path(output_dir) / f"orders_{expected_date}.pending.csv"
    final_file = Path(output_dir) / f"orders_{expected_date}.csv"
    
    if pending_file.exists() and not final_file.exists():
        logger.warning("⚠️ Orders remain in pending state (data not fresh)")
        return True  # This is expected for stale data
    
    if not pending_file.exists() and final_file.exists():
        logger.info("✅ Orders promoted from pending to final")
        return True
    
    if pending_file.exists() and final_file.exists():
        logger.error("❌ Both pending and final files exist - rename failed")
        return False
    
    logger.error("❌ Neither pending nor final files exist")
    return False

def check_windows_event_log():
    """Check Windows Event Log for PTS entries."""
    logger.info("Checking Windows Event Log for PTS entries")
    
    try:
        # Query Windows Event Log for PTS source
        result = subprocess.run([
            "wevtutil", "qe", "Application", "/c:10", "/rd:true", 
            "/f:text", "/q:*[System[Provider[@Name='PTS']]]"
        ], capture_output=True, text=True, check=False)
        
        if result.returncode == 0 and "PTS" in result.stdout:
            logger.info("✅ Found PTS entries in Windows Event Log")
            logger.info(f"Recent entries: {result.stdout[:200]}...")
            return True
        else:
            logger.warning("⚠️ No PTS entries found in Windows Event Log")
            return False
            
    except Exception as e:
        logger.warning(f"⚠️ Could not check Windows Event Log: {e}")
        return False

def test_stale_data_recovery():
    """Test stale data recovery with fallback policy."""
    logger.info("Testing stale data recovery mechanism")
    
    # Set fallback policy to skip
    original_policy = os.environ.get("PRICING_FALLBACK_POLICY")
    os.environ["PRICING_FALLBACK_POLICY"] = "skip"
    
    try:
        # Run the enhanced script (should exit with code 20)
        result = subprocess.run([
            sys.executable, "enhanced_real_data_paper_trading.py"
        ], capture_output=True, text=True, cwd=".")
        
        if result.returncode == 20:
            logger.info("✅ Stale data correctly triggers exit code 20")
            return True
        else:
            logger.error(f"❌ Expected exit code 20, got {result.returncode}")
            logger.error(f"Output: {result.stdout}")
            logger.error(f"Error: {result.stderr}")
            return False
            
    except Exception as e:
        logger.error(f"❌ Failed to test stale data recovery: {e}")
        return False
    finally:
        # Restore original policy
        if original_policy:
            os.environ["PRICING_FALLBACK_POLICY"] = original_policy
        else:
            os.environ.pop("PRICING_FALLBACK_POLICY", None)

def check_file_integrity(output_dir, expected_date):
    """Check file integrity using MD5 hashes."""
    logger.info("Checking file integrity with MD5 hashes")
    
    manifest_file = Path(output_dir) / f"manifest_{expected_date}.json"
    orders_file = Path(output_dir) / f"orders_{expected_date}.csv"
    
    if not manifest_file.exists() or not orders_file.exists():
        logger.warning("⚠️ Cannot check integrity - files missing")
        return True
    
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
        
        if calculated_hash == manifest_hash:
            logger.info("✅ File integrity check passed")
            return True
        else:
            logger.error(f"❌ Hash mismatch: calculated={calculated_hash}, manifest={manifest_hash}")
            return False
            
    except Exception as e:
        logger.error(f"❌ Failed to check file integrity: {e}")
        return False

def run_green_board_slos(output_dir, expected_date):
    """Run daily green board SLOs check."""
    logger.info("Running daily green board SLOs check")
    
    manifest_file = Path(output_dir) / f"manifest_{expected_date}.json"
    summary_file = Path(output_dir) / f"summary_{expected_date}.json"
    
    if not manifest_file.exists():
        logger.error("❌ Manifest file not found")
        return False
    
    try:
        with open(manifest_file, 'r') as f:
            manifest = json.load(f)
        
        with open(summary_file, 'r') as f:
            summary = json.load(f)
        
        # SLO 1: Data Freshness
        data_fresh = manifest.get("data_fresh", False)
        price_asof_date = manifest.get("price_asof_date")
        expected_trade_date = manifest.get("expected_trade_date")
        
        freshness_ok = data_fresh and (price_asof_date == expected_trade_date)
        logger.info(f"📊 Data Freshness: {'✅ PASS' if freshness_ok else '❌ FAIL'} (fresh={data_fresh}, asof={price_asof_date}, expected={expected_trade_date})")
        
        # SLO 2: Coverage (symbols)
        coverage = manifest.get("coverage_symbol", 0)
        coverage_ok = coverage >= 0.95
        logger.info(f"📊 Coverage (symbols): {'✅ PASS' if coverage_ok else '❌ FAIL'} ({coverage:.1%} >= 95%)")
        
        # SLO 3: Row Fresh Rate
        row_fresh_rate = manifest.get("row_fresh_rate", 0)
        row_fresh_ok = row_fresh_rate >= 0.98
        logger.info(f"📊 Row Fresh Rate: {'✅ PASS' if row_fresh_ok else '⚠️ WARN'} ({row_fresh_rate:.1%} >= 98%)")
        
        # SLO 4: CA Blocks
        ca_blocks = manifest.get("ca_blocked_count", 0)
        logger.info(f"📊 CA Blocks: {ca_blocks} (informational)")
        
        # SLO 5: Fallback Use
        slippage_model = manifest.get("slippage_model_used", "")
        fallback_used = "ltp" in slippage_model.lower() or "vwap" in slippage_model.lower()
        logger.info(f"📊 Fallback Use: {'⚠️ WARN' if fallback_used else '✅ NONE'} ({slippage_model})")
        
        # SLO 6: Runtime & Exit
        generation_time = manifest.get("generation_time")
        if generation_time:
            gen_dt = datetime.fromisoformat(generation_time.replace('Z', '+00:00'))
            runtime = (datetime.now() - gen_dt.replace(tzinfo=None)).total_seconds()
            runtime_ok = runtime < 180  # 3 minutes
            logger.info(f"📊 Runtime: {'✅ PASS' if runtime_ok else '❌ FAIL'} ({runtime:.1f}s < 180s)")
        
        return all([freshness_ok, coverage_ok, not fallback_used])
        
    except Exception as e:
        logger.error(f"❌ Failed to run green board SLOs: {e}")
        return False

def main():
    """Main pre-flight validation function."""
    logger.info("🚀 Starting Pre-Flight Validation for Paper Trading System")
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
        logger.error("❌ Output directory does not exist - run the paper trading script first")
        return False
    
    # Run all validation checks
    checks = [
        ("Manifest Integrity", lambda: check_manifest_integrity(output_dir / f"manifest_{expected_date}.json")),
        ("File Naming Convention", lambda: check_file_naming_convention(output_dir, expected_date)),
        ("Pending to Final Rename", lambda: check_pending_to_final_rename(output_dir, expected_date)),
        ("Windows Event Log", lambda: check_windows_event_log()),
        ("Stale Data Recovery", lambda: test_stale_data_recovery()),
        ("File Integrity", lambda: check_file_integrity(output_dir, expected_date)),
        ("Green Board SLOs", lambda: run_green_board_slos(output_dir, expected_date)),
    ]
    
    results = []
    for check_name, check_func in checks:
        logger.info(f"\n🔍 Running: {check_name}")
        try:
            result = check_func()
            results.append((check_name, result))
            if result:
                logger.info(f"✅ {check_name}: PASSED")
            else:
                logger.error(f"❌ {check_name}: FAILED")
        except Exception as e:
            logger.error(f"❌ {check_name}: ERROR - {e}")
            results.append((check_name, False))
    
    # Summary
    logger.info("\n" + "=" * 60)
    logger.info("📋 PRE-FLIGHT VALIDATION SUMMARY")
    logger.info("=" * 60)
    
    passed = sum(1 for _, result in results if result)
    total = len(results)
    
    for check_name, result in results:
        status = "✅ PASS" if result else "❌ FAIL"
        logger.info(f"{status} {check_name}")
    
    logger.info(f"\nOverall: {passed}/{total} checks passed")
    
    if passed == total:
        logger.info("🎉 ALL CHECKS PASSED - SYSTEM READY FOR PRODUCTION!")
        return True
    else:
        logger.error("⚠️ SOME CHECKS FAILED - REVIEW BEFORE PRODUCTION DEPLOYMENT")
        return False

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
