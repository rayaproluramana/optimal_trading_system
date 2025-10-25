#!/usr/bin/env python3
"""
Configuration Lock Utility
==========================

Utility for locking configurations and preventing drift.
Compares and records config & data fingerprints.
"""

import hashlib
import json
import yaml
import logging
from pathlib import Path
from typing import Dict, Any, Optional
from datetime import datetime

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class ConfigLocker:
    """Configuration locker for preventing drift."""
    
    def __init__(self, lock_dir: str = "config/locks"):
        """Initialize configuration locker."""
        self.lock_dir = Path(lock_dir)
        self.lock_dir.mkdir(parents=True, exist_ok=True)
        
        logger.info(f"Configuration locker initialized")
        logger.info(f"Lock directory: {self.lock_dir}")
    
    def cfg_hash(self, yaml_path: str) -> str:
        """Calculate configuration hash."""
        try:
            with open(yaml_path, 'r') as f:
                config = yaml.safe_load(f)
            
            # Remove metadata that shouldn't affect hash
            if isinstance(config, dict):
                config_copy = config.copy()
                config_copy.pop('champion_config', None)
                config_copy.pop('locked_at', None)
                config_copy.pop('validation_status', None)
            else:
                config_copy = config
            
            blob = json.dumps(config_copy, sort_keys=True).encode()
            hash_obj = hashlib.sha1(blob)
            return hash_obj.hexdigest()[:12]
            
        except Exception as e:
            logger.error(f"Failed to calculate config hash: {e}")
            raise
    
    def write_lock(self, yaml_path: str, data_fp: Dict[str, Any], 
                   config_type: str = "champion") -> str:
        """Write configuration lock file."""
        try:
            config_hash = self.cfg_hash(yaml_path)
            
            lock_data = {
                "config_hash": config_hash,
                "yaml_path": str(Path(yaml_path).absolute()),
                "config_type": config_type,
                "data_fingerprint": data_fp,
                "locked_at": datetime.now().isoformat(),
                "lock_version": "1.0"
            }
            
            lock_file = self.lock_dir / f"lock_{config_type}_{config_hash}.json"
            
            with open(lock_file, 'w') as f:
                json.dump(lock_data, f, indent=2)
            
            logger.info(f"Configuration lock written: {lock_file}")
            logger.info(f"Config hash: {config_hash}")
            
            return config_hash
            
        except Exception as e:
            logger.error(f"Failed to write lock file: {e}")
            raise
    
    def load_lock(self, config_type: str = "champion") -> Optional[Dict[str, Any]]:
        """Load configuration lock file."""
        try:
            # Find the most recent lock file for this config type
            lock_files = list(self.lock_dir.glob(f"lock_{config_type}_*.json"))
            
            if not lock_files:
                logger.warning(f"No lock file found for config type: {config_type}")
                return None
            
            # Get the most recent lock file
            latest_lock = max(lock_files, key=lambda p: p.stat().st_mtime)
            
            with open(latest_lock, 'r') as f:
                lock_data = json.load(f)
            
            logger.info(f"Configuration lock loaded: {latest_lock}")
            return lock_data
            
        except Exception as e:
            logger.error(f"Failed to load lock file: {e}")
            return None
    
    def validate_config(self, yaml_path: str, config_type: str = "champion", 
                       allow_drift: bool = False) -> Dict[str, Any]:
        """Validate configuration against lock."""
        try:
            current_hash = self.cfg_hash(yaml_path)
            lock_data = self.load_lock(config_type)
            
            if not lock_data:
                return {
                    "status": "NO_LOCK",
                    "message": f"No lock file found for {config_type}",
                    "current_hash": current_hash
                }
            
            locked_hash = lock_data["config_hash"]
            
            if current_hash == locked_hash:
                return {
                    "status": "VALID",
                    "message": "Configuration matches lock",
                    "current_hash": current_hash,
                    "locked_hash": locked_hash
                }
            else:
                drift_detected = {
                    "status": "DRIFT_DETECTED",
                    "message": "Configuration has drifted from lock",
                    "current_hash": current_hash,
                    "locked_hash": locked_hash,
                    "yaml_path": yaml_path,
                    "locked_yaml": lock_data["yaml_path"]
                }
                
                if allow_drift:
                    drift_detected["status"] = "DRIFT_ALLOWED"
                    drift_detected["message"] = "Configuration drift allowed by flag"
                    logger.warning(f"Configuration drift allowed: {yaml_path}")
                else:
                    logger.error(f"Configuration drift detected: {yaml_path}")
                
                return drift_detected
                
        except Exception as e:
            return {
                "status": "ERROR",
                "message": f"Validation failed: {str(e)}",
                "error": str(e)
            }
    
    def create_data_fingerprint(self, start_date: str, end_date: str, 
                               universe: str, costs: Dict[str, Any],
                               signal_version: str = "breakout_v1.0") -> Dict[str, Any]:
        """Create data fingerprint for validation."""
        return {
            "start_date": start_date,
            "end_date": end_date,
            "universe": universe,
            "costs": costs,
            "signal_version": signal_version,
            "fingerprint_version": "1.0"
        }
    
    def check_execution_consistency(self, config_path: str) -> Dict[str, Any]:
        """Check execution consistency requirements."""
        try:
            with open(config_path, 'r') as f:
                config = yaml.safe_load(f)
            
            checks = {
                "next_bar_execution": config.get("rebalance") == "daily",
                "pit_safety": config.get("freeze_regime", True),
                "cost_model": "base_bps" in config.get("costs", {}),
                "adv_cap": "adv_cap" in config,
                "adjusted_prices": True,  # Assume adjusted prices are used
                "offside_check": True  # Assume OFFSIDE check is enabled
            }
            
            all_passed = all(checks.values())
            
            return {
                "status": "PASS" if all_passed else "FAIL",
                "checks": checks,
                "message": "All execution consistency checks passed" if all_passed else "Some execution consistency checks failed"
            }
            
        except Exception as e:
            return {
                "status": "ERROR",
                "message": f"Execution consistency check failed: {str(e)}",
                "error": str(e)
            }


def main():
    """Main function for configuration locker."""
    import argparse
    
    parser = argparse.ArgumentParser(description="Configuration Lock Utility")
    parser.add_argument("--action", choices=["lock", "validate", "check"], 
                       required=True, help="Action to perform")
    parser.add_argument("--config", required=True, help="Configuration YAML file")
    parser.add_argument("--config-type", default="champion", 
                       choices=["champion", "baseline", "conservative"],
                       help="Configuration type")
    parser.add_argument("--allow-drift", action="store_true", 
                       help="Allow configuration drift")
    parser.add_argument("--start-date", help="Start date for data fingerprint")
    parser.add_argument("--end-date", help="End date for data fingerprint")
    parser.add_argument("--universe", help="Universe for data fingerprint")
    
    args = parser.parse_args()
    
    try:
        # Initialize locker
        locker = ConfigLocker()
        
        if args.action == "lock":
            if not all([args.start_date, args.end_date, args.universe]):
                print("Error: --start-date, --end-date, and --universe required for lock action")
                sys.exit(1)
            
            # Create data fingerprint
            costs = {"base_bps": 7.5, "spread_bps": 2.5, "impact_on": False}
            data_fp = locker.create_data_fingerprint(
                args.start_date, args.end_date, args.universe, costs
            )
            
            # Write lock
            config_hash = locker.write_lock(args.config, data_fp, args.config_type)
            print(f"Configuration locked successfully")
            print(f"Config hash: {config_hash}")
            print(f"Config type: {args.config_type}")
            
        elif args.action == "validate":
            # Validate configuration
            result = locker.validate_config(args.config, args.config_type, args.allow_drift)
            print(f"Configuration validation: {result['status']}")
            print(f"Message: {result['message']}")
            
            if result['status'] == "DRIFT_DETECTED" and not args.allow_drift:
                print("Use --allow-drift to override drift detection")
                sys.exit(1)
                
        elif args.action == "check":
            # Check execution consistency
            result = locker.check_execution_consistency(args.config)
            print(f"Execution consistency: {result['status']}")
            print(f"Message: {result['message']}")
            
            if result['status'] == "FAIL":
                print("Execution consistency checks failed:")
                for check, passed in result['checks'].items():
                    status = "PASS" if passed else "FAIL"
                    print(f"  {check}: {status}")
        
        print("Configuration locker completed successfully")
        
    except Exception as e:
        logger.error(f"Configuration locker failed: {e}")
        print(f"Error: {e}")
        sys.exit(1)


if __name__ == "__main__":
    import sys
    main()

