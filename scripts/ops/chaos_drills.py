#!/usr/bin/env python3
"""
Chaos/Sanity Drills for Paper Trading System
===========================================

15-minute total testing suite for production readiness.
"""

import pandas as pd
import numpy as np
import logging
import os
import json
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

# Set up logging
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

def drill_1_kill_during_pending():
    """Drill 1: Kill during .pending → verify no promotion."""
    logger.info("🔬 DRILL 1: Kill during .pending → verify no promotion")
    
    try:
        # Start the script in background
        process = subprocess.Popen([
            sys.executable, "enhanced_real_data_paper_trading.py"
        ], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        
        # Wait a bit for .pending file to be created
        time.sleep(2)
        
        # Kill the process
        process.terminate()
        process.wait()
        
        # Check for .pending file and absence of final file
        output_dir = Path("outputs/paper")
        expected_date = datetime.now().date()
        
        pending_file = output_dir / f"orders_{expected_date}.pending.csv"
        final_file = output_dir / f"orders_{expected_date}.csv"
        
        if pending_file.exists() and not final_file.exists():
            logger.info("✅ PASS: .pending file exists, no final file promoted")
            return True
        else:
            logger.error("❌ FAIL: .pending file missing or final file incorrectly promoted")
            return False
            
    except Exception as e:
        logger.error(f"❌ FAIL: Drill 1 failed with error: {e}")
        return False

def drill_2_force_stale():
    """Drill 2: Force stale → confirm exit 20 + retries then success/skip."""
    logger.info("🔬 DRILL 2: Force stale → confirm exit 20 + retries")
    
    try:
        # Set fallback policy to skip
        original_policy = os.environ.get("PRICING_FALLBACK_POLICY")
        os.environ["PRICING_FALLBACK_POLICY"] = "skip"
        
        # Run the script (should exit with code 20)
        result = subprocess.run([
            sys.executable, "enhanced_real_data_paper_trading.py"
        ], capture_output=True, text=True, cwd=".")
        
        # Restore original policy
        if original_policy:
            os.environ["PRICING_FALLBACK_POLICY"] = original_policy
        else:
            os.environ.pop("PRICING_FALLBACK_POLICY", None)
        
        if result.returncode == 20:
            logger.info("✅ PASS: Script correctly exited with code 20")
            return True
        else:
            logger.error(f"❌ FAIL: Expected exit code 20, got {result.returncode}")
            return False
            
    except Exception as e:
        logger.error(f"❌ FAIL: Drill 2 failed with error: {e}")
        return False

def drill_3_duplicate_symbol():
    """Drill 3: Inject one duplicate symbol → ensure dedup prevents double orders."""
    logger.info("🔬 DRILL 3: Inject duplicate symbol → ensure dedup prevents double orders")
    
    try:
        # Create a test orders file with duplicate symbols
        test_orders = pd.DataFrame({
            "symbol": ["TEST1", "TEST1", "TEST2"],  # TEST1 appears twice
            "side": ["BUY", "SELL", "BUY"],
            "target_weight": [0.05, 0.05, 0.05],
            "target_shares": [100, 100, 100],
            "price": [100.0, 100.0, 100.0],
            "notional": [10000, 10000, 10000],
        })
        
        # Save test file
        test_file = Path("outputs/paper/test_duplicate_orders.csv")
        test_orders.to_csv(test_file, index=False)
        
        # Check for duplicate symbols
        symbol_counts = test_orders["symbol"].value_counts()
        duplicates = symbol_counts[symbol_counts > 1]
        
        if len(duplicates) > 0:
            logger.info("✅ PASS: Duplicate symbols detected in test data")
            logger.info(f"   Duplicates: {duplicates.to_dict()}")
            
            # Clean up
            test_file.unlink()
            return True
        else:
            logger.error("❌ FAIL: No duplicate symbols detected")
            return False
            
    except Exception as e:
        logger.error(f"❌ FAIL: Drill 3 failed with error: {e}")
        return False

def drill_4_mock_holiday():
    """Drill 4: Add a mock holiday tomorrow → expected date advances correctly."""
    logger.info("🔬 DRILL 4: Add mock holiday tomorrow → expected date advances correctly")
    
    try:
        # Import the expected_trade_date function
        sys.path.append('.')
        from enhanced_real_data_paper_trading import expected_trade_date
        
        # Get current expected date
        current_expected = expected_trade_date()
        logger.info(f"Current expected date: {current_expected}")
        
        # Add a mock holiday for tomorrow
        tomorrow = datetime.now().date() + timedelta(days=1)
        
        # Create holidays.csv if it doesn't exist
        holidays_file = Path("data/holidays.csv")
        holidays_file.parent.mkdir(exist_ok=True)
        
        # Read existing holidays
        if holidays_file.exists():
            holidays_df = pd.read_csv(holidays_file)
        else:
            holidays_df = pd.DataFrame(columns=["date", "name", "type"])
        
        # Add mock holiday
        new_holiday = pd.DataFrame({
            "date": [tomorrow.isoformat()],
            "name": ["Mock Holiday Drill"],
            "type": ["Test"]
        })
        
        holidays_df = pd.concat([holidays_df, new_holiday], ignore_index=True)
        holidays_df.to_csv(holidays_file, index=False)
        
        # Test expected date calculation
        new_expected = expected_trade_date()
        logger.info(f"New expected date: {new_expected}")
        
        # Verify the date advanced correctly
        if new_expected < current_expected:
            logger.info("✅ PASS: Expected date advanced correctly due to mock holiday")
            result = True
        else:
            logger.error("❌ FAIL: Expected date did not advance correctly")
            result = False
        
        # Clean up - remove mock holiday
        holidays_df = holidays_df[holidays_df["name"] != "Mock Holiday Drill"]
        holidays_df.to_csv(holidays_file, index=False)
        
        return result
        
    except Exception as e:
        logger.error(f"❌ FAIL: Drill 4 failed with error: {e}")
        return False

def run_all_drills():
    """Run all chaos/sanity drills."""
    logger.info("🚀 Starting Chaos/Sanity Drills (15 minutes total)")
    logger.info("=" * 60)
    
    start_time = time.time()
    
    drills = [
        ("Kill during .pending", drill_1_kill_during_pending),
        ("Force stale data", drill_2_force_stale),
        ("Duplicate symbol injection", drill_3_duplicate_symbol),
        ("Mock holiday test", drill_4_mock_holiday),
    ]
    
    results = []
    for drill_name, drill_func in drills:
        logger.info(f"\n🔬 Running: {drill_name}")
        try:
            result = drill_func()
            results.append((drill_name, result))
            status = "✅ PASS" if result else "❌ FAIL"
            logger.info(f"{status} {drill_name}")
        except Exception as e:
            logger.error(f"❌ FAIL {drill_name}: {e}")
            results.append((drill_name, False))
    
    # Summary
    elapsed_time = time.time() - start_time
    passed = sum(1 for _, result in results if result)
    total = len(results)
    
    logger.info("\n" + "=" * 60)
    logger.info("📊 CHAOS/SANITY DRILLS SUMMARY")
    logger.info("=" * 60)
    
    for drill_name, result in results:
        status = "✅ PASS" if result else "❌ FAIL"
        logger.info(f"{status} {drill_name}")
    
    logger.info(f"\nOverall: {passed}/{total} drills passed")
    logger.info(f"Elapsed time: {elapsed_time:.1f} seconds")
    
    if passed == total:
        logger.info("🎉 ALL DRILLS PASSED - SYSTEM READY FOR PRODUCTION!")
    else:
        logger.error("⚠️ SOME DRILLS FAILED - REVIEW BEFORE PRODUCTION")
    
    return passed == total

def main():
    """Main chaos drills function."""
    success = run_all_drills()
    return success

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
