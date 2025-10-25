#!/usr/bin/env python3
"""
Comprehensive Data Management System
Handles complete data lifecycle from historical download to daily operations
"""

import sys
from pathlib import Path
import argparse
from datetime import datetime, timedelta
import logging
import subprocess
import json

# Add project root to path
sys.path.append(str(Path(__file__).parent.parent))

from scripts.download_historical_data import HistoricalDataDownloader

# Setup logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class DataManager:
    """Comprehensive data management system."""
    
    def __init__(self, data_dir: str = "data/historical"):
        self.data_dir = Path(data_dir)
        self.downloader = HistoricalDataDownloader(data_dir=data_dir)
        self.logs_dir = Path("logs")
        self.logs_dir.mkdir(exist_ok=True)
    
    def initial_setup(self, start_date: str = "2019-01-01") -> bool:
        """Perform initial historical data download."""
        logger.info("Starting initial data setup...")
        
        try:
            # Download all historical data
            results = self.downloader.download_all_data(
                start_date=start_date,
                end_date=datetime.now().strftime('%Y-%m-%d'),
                force_full=True
            )
            
            successful = sum(1 for success in results.values() if success)
            total = len(results)
            
            logger.info(f"Initial setup completed: {successful}/{total} symbols")
            
            # Create combined dataset
            combined_df = self.downloader.create_combined_dataset()
            
            # Generate initial daily data
            self._run_command(["python", "scripts/generate_daily_data.py"])
            
            return successful == total
            
        except Exception as e:
            logger.error(f"Initial setup failed: {e}")
            return False
    
    def daily_update(self) -> bool:
        """Perform daily incremental update."""
        logger.info("Starting daily update...")
        
        try:
            # Incremental data update
            self._run_command([
                "python", "scripts/incremental_data_update.py", 
                "--days-back", "3"
            ])
            
            # Generate today's data
            self._run_command(["python", "scripts/generate_daily_data.py"])
            
            # Run smoke test
            self._run_command([
                "python", "scripts/live_feed_smoke.py", 
                "--config", "config/production_config.yaml"
            ])
            
            # Ingest EOD data
            self._run_command(["python", "scripts/ingest_eod_live.py"])
            
            # Run daily operations
            self._run_command([
                "python", "scripts/live_daily_operations.py", 
                "--config", "config/production_config.yaml"
            ])
            
            logger.info("Daily update completed successfully")
            return True
            
        except Exception as e:
            logger.error(f"Daily update failed: {e}")
            return False
    
    def evening_update(self) -> bool:
        """Perform evening update and validation."""
        logger.info("Starting evening update...")
        
        try:
            # Evening incremental update
            self._run_command([
                "python", "scripts/incremental_data_update.py", 
                "--days-back", "1"
            ])
            
            # Generate tomorrow's test data
            tomorrow = (datetime.now() + timedelta(days=1)).strftime('%Y-%m-%d')
            self._run_command([
                "python", "scripts/generate_daily_data.py", 
                "--date", tomorrow
            ])
            
            # Run validation
            self._run_command([
                "python", "scripts/run_clean_backtest.py",
                "--start-date", tomorrow,
                "--end-date", tomorrow,
                "--universe", "nifty_50",
                "--top-k", "5"
            ])
            
            # Create summary report
            self._create_summary_report()
            
            logger.info("Evening update completed successfully")
            return True
            
        except Exception as e:
            logger.error(f"Evening update failed: {e}")
            return False
    
    def _run_command(self, cmd: list) -> bool:
        """Run a command and return success status."""
        try:
            logger.info(f"Running: {' '.join(cmd)}")
            result = subprocess.run(cmd, capture_output=True, text=True, check=True)
            logger.info("Command completed successfully")
            return True
        except subprocess.CalledProcessError as e:
            logger.error(f"Command failed: {e}")
            logger.error(f"Error output: {e.stderr}")
            return False
        except Exception as e:
            logger.error(f"Command execution error: {e}")
            return False
    
    def _create_summary_report(self):
        """Create a data summary report."""
        try:
            summary = self.downloader.get_data_summary()
            
            report_file = self.logs_dir / f"data_summary_{datetime.now().strftime('%Y%m%d')}.json"
            
            with open(report_file, 'w') as f:
                json.dump(summary, f, indent=2)
            
            logger.info(f"Summary report created: {report_file}")
            
        except Exception as e:
            logger.error(f"Failed to create summary report: {e}")
    
    def get_status(self) -> dict:
        """Get current system status."""
        summary = self.downloader.get_data_summary()
        
        status = {
            "timestamp": datetime.now().isoformat(),
            "data_status": summary,
            "system_health": "OK" if summary["downloaded_symbols"] == summary["total_symbols"] else "DEGRADED",
            "last_update": summary.get("last_update"),
            "missing_symbols": summary.get("missing_symbols", [])
        }
        
        return status

def main():
    parser = argparse.ArgumentParser(description="Comprehensive Data Management System")
    parser.add_argument("--mode", choices=["setup", "daily", "evening", "status"], 
                       required=True, help="Operation mode")
    parser.add_argument("--start-date", default="2019-01-01", help="Start date for initial setup")
    parser.add_argument("--data-dir", default="data/historical", help="Data directory")
    
    args = parser.parse_args()
    
    manager = DataManager(data_dir=args.data_dir)
    
    if args.mode == "setup":
        success = manager.initial_setup(start_date=args.start_date)
        sys.exit(0 if success else 1)
    
    elif args.mode == "daily":
        success = manager.daily_update()
        sys.exit(0 if success else 1)
    
    elif args.mode == "evening":
        success = manager.evening_update()
        sys.exit(0 if success else 1)
    
    elif args.mode == "status":
        status = manager.get_status()
        print(json.dumps(status, indent=2))
        sys.exit(0)

if __name__ == "__main__":
    main()

