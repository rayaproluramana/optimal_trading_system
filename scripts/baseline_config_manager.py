#!/usr/bin/env python3
"""
Baseline Configuration Manager
=============================

Manages frozen baseline configuration and ensures consistency
across all runners to prevent parameter drift.
"""

import yaml
import json
import logging
from pathlib import Path
from typing import Dict, Any, Optional
import sys

# Add the project root to the path
sys.path.append(str(Path(__file__).parent.parent))

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class BaselineConfigManager:
    """Manages frozen baseline configuration to prevent drift."""
    
    def __init__(self, config_path: str = "config/baseline_nifty50.yaml"):
        """Initialize the baseline configuration manager."""
        self.config_path = Path(config_path)
        self.config = self._load_config()
        self.lock_file = Path("config/baseline.lock")
        
        logger.info(f"Baseline configuration manager initialized")
        logger.info(f"Configuration file: {config_path}")
    
    def _load_config(self) -> Dict[str, Any]:
        """Load configuration from YAML file."""
        try:
            with open(self.config_path, 'r') as f:
                config = yaml.safe_load(f)
            logger.info("Baseline configuration loaded successfully")
            return config
        except Exception as e:
            logger.error(f"Failed to load baseline configuration: {e}")
            raise
    
    def freeze_config(self) -> Dict[str, Any]:
        """Freeze the current configuration and create lock file."""
        logger.info("Freezing baseline configuration")
        
        # Create frozen configuration with timestamp
        frozen_config = {
            "frozen_at": str(pd.Timestamp.now()),
            "config_path": str(self.config_path),
            "config": self.config,
            "checksum": self._calculate_checksum(self.config)
        }
        
        # Save lock file
        with open(self.lock_file, 'w') as f:
            json.dump(frozen_config, f, indent=2)
        
        logger.info(f"Configuration frozen and saved to: {self.lock_file}")
        return frozen_config
    
    def load_frozen_config(self) -> Dict[str, Any]:
        """Load frozen configuration from lock file."""
        try:
            with open(self.lock_file, 'r') as f:
                frozen_config = json.load(f)
            
            # Verify checksum
            if frozen_config["checksum"] != self._calculate_checksum(frozen_config["config"]):
                raise ValueError("Configuration checksum mismatch - possible tampering")
            
            logger.info(f"Frozen configuration loaded from: {self.lock_file}")
            logger.info(f"Frozen at: {frozen_config['frozen_at']}")
            
            return frozen_config["config"]
            
        except Exception as e:
            logger.error(f"Failed to load frozen configuration: {e}")
            raise
    
    def _calculate_checksum(self, config: Dict[str, Any]) -> str:
        """Calculate checksum for configuration integrity."""
        import hashlib
        
        config_str = json.dumps(config, sort_keys=True)
        return hashlib.md5(config_str.encode()).hexdigest()
    
    def validate_config(self, config: Dict[str, Any]) -> bool:
        """Validate configuration against baseline."""
        logger.info("Validating configuration against baseline")
        
        # Check critical parameters
        critical_params = [
            "breakout.up_thr",
            "breakout.vol_thr", 
            "breakout.ref_window",
            "top_k_cap",
            "breadth_floor",
            "market_trend_scaler",
            "risk_limits.name_cap",
            "risk_limits.sector_cap"
        ]
        
        violations = []
        for param in critical_params:
            keys = param.split(".")
            baseline_value = self._get_nested_value(self.config, keys)
            current_value = self._get_nested_value(config, keys)
            
            if baseline_value != current_value:
                violations.append({
                    "parameter": param,
                    "baseline": baseline_value,
                    "current": current_value
                })
        
        if violations:
            logger.error(f"Configuration validation failed - {len(violations)} violations:")
            for violation in violations:
                logger.error(f"  {violation['parameter']}: {violation['baseline']} != {violation['current']}")
            return False
        
        logger.info("Configuration validation passed")
        return True
    
    def _get_nested_value(self, config: Dict[str, Any], keys: List[str]) -> Any:
        """Get nested value from configuration dictionary."""
        value = config
        for key in keys:
            if isinstance(value, dict) and key in value:
                value = value[key]
            else:
                return None
        return value
    
    def generate_runner_config(self, runner_type: str) -> Dict[str, Any]:
        """Generate configuration for specific runner type."""
        logger.info(f"Generating configuration for {runner_type} runner")
        
        # Start with frozen baseline
        config = self.load_frozen_config()
        
        # Add runner-specific parameters
        if runner_type == "backtest":
            config["runner"] = {
                "type": "backtest",
                "output_dir": "results/backtest",
                "enable_diagnostics": True,
                "enable_attribution": True
            }
        elif runner_type == "paper":
            config["runner"] = {
                "type": "paper",
                "output_dir": "results/paper_trading",
                "enable_monitoring": True,
                "enable_killswitches": True,
                "daily_exports": True
            }
        elif runner_type == "live":
            config["runner"] = {
                "type": "live",
                "output_dir": "results/live_trading",
                "enable_monitoring": True,
                "enable_killswitches": True,
                "enable_alerts": True,
                "daily_exports": True
            }
        else:
            raise ValueError(f"Unknown runner type: {runner_type}")
        
        # Validate the generated configuration
        if not self.validate_config(config):
            raise ValueError("Generated configuration failed validation")
        
        logger.info(f"Configuration generated for {runner_type} runner")
        return config
    
    def export_config(self, output_path: str, runner_type: str = "backtest"):
        """Export configuration to file."""
        config = self.generate_runner_config(runner_type)
        
        output_file = Path(output_path)
        output_file.parent.mkdir(parents=True, exist_ok=True)
        
        if output_file.suffix == '.yaml' or output_file.suffix == '.yml':
            with open(output_file, 'w') as f:
                yaml.dump(config, f, default_flow_style=False, indent=2)
        elif output_file.suffix == '.json':
            with open(output_file, 'w') as f:
                json.dump(config, f, indent=2)
        else:
            raise ValueError(f"Unsupported file format: {output_file.suffix}")
        
        logger.info(f"Configuration exported to: {output_file}")
    
    def get_parameter_summary(self) -> Dict[str, Any]:
        """Get summary of key parameters."""
        config = self.load_frozen_config()
        
        return {
            "dates": config["dates"],
            "universe": config["universe"],
            "max_symbols": config["max_symbols"],
            "breakout": config["breakout"],
            "portfolio": {
                "top_k_cap": config["top_k_cap"],
                "breadth_floor": config["breadth_floor"],
                "rebalance": config["rebalance"],
                "min_hold_days": config["min_hold_days"]
            },
            "risk": {
                "vol_target_annual": config["vol_target_annual"],
                "drawdown_throttle": config["drawdown_throttle"],
                "name_cap": config["risk_limits"]["name_cap"],
                "sector_cap": config["risk_limits"]["sector_cap"]
            },
            "costs": config["costs"],
            "market_trend_scaler": config["market_trend_scaler"]
        }


def main():
    """Main function for baseline configuration manager."""
    import argparse
    import pandas as pd
    
    parser = argparse.ArgumentParser(description="Baseline Configuration Manager")
    parser.add_argument("--config", default="config/baseline_nifty50.yaml", help="Configuration file")
    parser.add_argument("--action", choices=["freeze", "validate", "export", "summary"], 
                       required=True, help="Action to perform")
    parser.add_argument("--runner-type", choices=["backtest", "paper", "live"], 
                       default="backtest", help="Runner type for export")
    parser.add_argument("--output", help="Output file path for export")
    
    args = parser.parse_args()
    
    try:
        # Initialize manager
        manager = BaselineConfigManager(args.config)
        
        if args.action == "freeze":
            frozen_config = manager.freeze_config()
            print(f"Configuration frozen at: {frozen_config['frozen_at']}")
            print(f"Lock file: {manager.lock_file}")
            
        elif args.action == "validate":
            # Load current config and validate
            current_config = manager._load_config()
            is_valid = manager.validate_config(current_config)
            print(f"Configuration validation: {'PASS' if is_valid else 'FAIL'}")
            
        elif args.action == "export":
            if not args.output:
                args.output = f"config/{args.runner_type}_config.yaml"
            manager.export_config(args.output, args.runner_type)
            print(f"Configuration exported to: {args.output}")
            
        elif args.action == "summary":
            summary = manager.get_parameter_summary()
            print("\n=== BASELINE CONFIGURATION SUMMARY ===")
            print(f"Dates: {summary['dates']['start']} to {summary['dates']['end']}")
            print(f"Universe: {summary['universe']}")
            print(f"Max symbols: {summary['max_symbols']}")
            print(f"Breakout thresholds: up={summary['breakout']['up_thr']}, vol={summary['breakout']['vol_thr']}")
            print(f"Portfolio: top_k={summary['portfolio']['top_k_cap']}, breadth_floor={summary['portfolio']['breadth_floor']}")
            print(f"Risk: vol_target={summary['risk']['vol_target_annual']}, name_cap={summary['risk']['name_cap']}")
            print(f"Market trend scaler: {summary['market_trend_scaler']}")
        
        print("Baseline configuration manager completed successfully")
        
    except Exception as e:
        logger.error(f"Baseline configuration manager failed: {e}")
        print(f"Error: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()

