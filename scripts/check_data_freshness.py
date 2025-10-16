#!/usr/bin/env python3
"""
Check Data Freshness
====================

Fails if any data path is older than specified age (Data Freshness gate).

Usage:
    python scripts/check_data_freshness.py --paths data/prices data/corporate_actions --max-age-h 24
"""

import argparse
import logging
import sys
import time
from pathlib import Path
from typing import List

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


class DataFreshnessChecker:
    """Data freshness checker."""
    
    def __init__(self, paths: List[str], max_age_hours: int):
        """Initialize data freshness checker."""
        self.paths = paths
        self.max_age_hours = max_age_hours
        self.max_age_seconds = max_age_hours * 3600
        
        logger.info(f"Data freshness checker initialized")
        logger.info(f"Paths to check: {self.paths}")
        logger.info(f"Max age: {max_age_hours} hours")
    
    def check_freshness(self) -> bool:
        """Check data freshness for all paths."""
        logger.info("Starting data freshness check...")
        
        all_fresh = True
        current_time = time.time()
        
        for path in self.paths:
            logger.info(f"Checking freshness for: {path}")
            
            if not Path(path).exists():
                logger.error(f"❌ Path does not exist: {path}")
                all_fresh = False
                continue
            
            try:
                if Path(path).is_file():
                    # Check single file
                    file_age = current_time - Path(path).stat().st_mtime
                    age_hours = file_age / 3600
                    
                    if file_age > self.max_age_seconds:
                        logger.error(f"❌ File is stale: {path} (age: {age_hours:.1f}h > {self.max_age_hours}h)")
                        all_fresh = False
                    else:
                        logger.info(f"✅ File is fresh: {path} (age: {age_hours:.1f}h)")
                
                elif Path(path).is_dir():
                    # Check directory (find most recent file)
                    files = list(Path(path).rglob("*"))
                    if not files:
                        logger.warning(f"⚠️ Directory is empty: {path}")
                        continue
                    
                    most_recent_file = max(files, key=lambda f: f.stat().st_mtime if f.is_file() else 0)
                    if most_recent_file.is_file():
                        file_age = current_time - most_recent_file.stat().st_mtime
                        age_hours = file_age / 3600
                        
                        if file_age > self.max_age_seconds:
                            logger.error(f"❌ Directory has stale files: {path} (most recent: {most_recent_file.name}, age: {age_hours:.1f}h > {self.max_age_hours}h)")
                            all_fresh = False
                        else:
                            logger.info(f"✅ Directory is fresh: {path} (most recent: {most_recent_file.name}, age: {age_hours:.1f}h)")
                    else:
                        logger.warning(f"⚠️ No files found in directory: {path}")
                
                else:
                    logger.error(f"❌ Path is neither file nor directory: {path}")
                    all_fresh = False
                    
            except Exception as e:
                logger.error(f"❌ Error checking {path}: {e}")
                all_fresh = False
        
        if all_fresh:
            logger.info("🎉 All data paths are fresh")
        else:
            logger.error("❌ Some data paths are stale")
        
        return all_fresh
    
    def get_freshness_summary(self) -> dict:
        """Get freshness summary."""
        current_time = time.time()
        summary = {
            "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
            "max_age_hours": self.max_age_hours,
            "paths": {}
        }
        
        for path in self.paths:
            if not Path(path).exists():
                summary["paths"][path] = {"status": "not_found", "age_hours": None}
                continue
            
            try:
                if Path(path).is_file():
                    file_age = current_time - Path(path).stat().st_mtime
                    age_hours = file_age / 3600
                    summary["paths"][path] = {
                        "status": "fresh" if file_age <= self.max_age_seconds else "stale",
                        "age_hours": age_hours,
                        "type": "file"
                    }
                
                elif Path(path).is_dir():
                    files = list(Path(path).rglob("*"))
                    if files:
                        most_recent_file = max(files, key=lambda f: f.stat().st_mtime if f.is_file() else 0)
                        if most_recent_file.is_file():
                            file_age = current_time - most_recent_file.stat().st_mtime
                            age_hours = file_age / 3600
                            summary["paths"][path] = {
                                "status": "fresh" if file_age <= self.max_age_seconds else "stale",
                                "age_hours": age_hours,
                                "type": "directory",
                                "most_recent_file": str(most_recent_file)
                            }
                        else:
                            summary["paths"][path] = {"status": "empty", "age_hours": None, "type": "directory"}
                    else:
                        summary["paths"][path] = {"status": "empty", "age_hours": None, "type": "directory"}
                
            except Exception as e:
                summary["paths"][path] = {"status": "error", "error": str(e)}
        
        return summary


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(description="Check Data Freshness")
    parser.add_argument("--paths", nargs="+", required=True, help="Paths to check")
    parser.add_argument("--max-age-h", type=int, default=24, help="Maximum age in hours")
    parser.add_argument("--summary", action="store_true", help="Print freshness summary")
    
    args = parser.parse_args()
    
    try:
        checker = DataFreshnessChecker(args.paths, args.max_age_h)
        
        if args.summary:
            summary = checker.get_freshness_summary()
            print("\n" + "="*60)
            print("DATA FRESHNESS SUMMARY")
            print("="*60)
            print(f"Timestamp: {summary['timestamp']}")
            print(f"Max Age: {summary['max_age_hours']} hours")
            print("\nPath Status:")
            for path, info in summary["paths"].items():
                status = info["status"]
                age = info.get("age_hours")
                if age is not None:
                    print(f"  {path}: {status} (age: {age:.1f}h)")
                else:
                    print(f"  {path}: {status}")
        
        success = checker.check_freshness()
        
        if success:
            logger.info("✅ Data freshness check PASSED")
            sys.exit(0)
        else:
            logger.error("❌ Data freshness check FAILED")
            sys.exit(1)
            
    except Exception as e:
        logger.error(f"Data freshness check failed: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
