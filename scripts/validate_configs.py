#!/usr/bin/env python3
"""
Validate Configs
================

Ensures pilot_config.yaml has all required keys (CI gate for missing config).

Usage:
    python scripts/validate_configs.py
"""

import argparse
import logging
import sys
from pathlib import Path
from typing import Any, Dict, List

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


class ConfigValidator:
    """Configuration validator."""
    
    def __init__(self):
        """Initialize config validator."""
        self.required_keys = {
            "pilot": ["name", "duration_days", "start_date", "end_date"],
            "calendars": ["primary_exchange", "trading_calendar", "timezone"],
            "data": ["symbols_list_path", "prices_path"],
            "model": ["cv_splits", "embargo_days", "random_state"],
            "risk": ["max_drawdown", "volatility_target", "max_position_size"],
            "execution": ["order_type", "execution_algorithm"],
            "costs": ["spread_bps", "commission_bps", "impact_model"],
            "monitoring": ["metrics_collection", "alerting", "logging"],
            "artifacts": ["base_path", "manifest_path", "metrics_path"],
            "kill_switch": ["enabled", "triggers", "response_time"],
            "slos": ["run_success_rate", "tripwires", "offset_variability"]
        }
        
        self.config_files = [
            "config/pilot_config.yaml",
            "config/canary_config.yaml",
            "config/fat_config.yaml"
        ]
    
    def validate_all_configs(self) -> bool:
        """Validate all configuration files."""
        logger.info("Starting configuration validation...")
        
        all_valid = True
        
        for config_file in self.config_files:
            logger.info(f"Validating {config_file}...")
            
            if not Path(config_file).exists():
                logger.error(f"❌ Configuration file not found: {config_file}")
                all_valid = False
                continue
            
            try:
                import yaml
                with open(config_file, 'r') as f:
                    config = yaml.safe_load(f)
                
                if config_file == "config/pilot_config.yaml":
                    valid = self._validate_pilot_config(config)
                elif config_file == "config/canary_config.yaml":
                    valid = self._validate_canary_config(config)
                elif config_file == "config/fat_config.yaml":
                    valid = self._validate_fat_config(config)
                else:
                    valid = True
                
                if valid:
                    logger.info(f"✅ {config_file} validation PASSED")
                else:
                    logger.error(f"❌ {config_file} validation FAILED")
                    all_valid = False
                    
            except Exception as e:
                logger.error(f"❌ {config_file} validation FAILED with exception: {e}")
                all_valid = False
        
        return all_valid
    
    def _validate_pilot_config(self, config: Dict[str, Any]) -> bool:
        """Validate pilot configuration."""
        logger.info("Validating pilot configuration...")
        
        missing_keys = []
        
        for section, keys in self.required_keys.items():
            if section not in config:
                missing_keys.append(f"Missing section: {section}")
                continue
            
            for key in keys:
                if key not in config[section]:
                    missing_keys.append(f"Missing key: {section}.{key}")
        
        if missing_keys:
            logger.error("Missing required keys:")
            for key in missing_keys:
                logger.error(f"  - {key}")
            return False
        
        # Validate specific values
        try:
            # Validate pilot duration
            duration = config["pilot"]["duration_days"]
            if not isinstance(duration, int) or duration <= 0:
                logger.error("Invalid pilot duration_days")
                return False
            
            # Validate risk limits
            max_drawdown = config["risk"]["max_drawdown"]
            if not isinstance(max_drawdown, (int, float)) or max_drawdown <= 0 or max_drawdown >= 1:
                logger.error("Invalid max_drawdown")
                return False
            
            # Validate SLO targets
            run_success_rate = config["slos"]["run_success_rate"]["target"]
            if not isinstance(run_success_rate, (int, float)) or run_success_rate <= 0 or run_success_rate > 1:
                logger.error("Invalid run_success_rate target")
                return False
            
            logger.info("✅ Pilot configuration validation PASSED")
            return True
            
        except Exception as e:
            logger.error(f"Configuration validation error: {e}")
            return False
    
    def _validate_canary_config(self, config: Dict[str, Any]) -> bool:
        """Validate canary configuration."""
        logger.info("Validating canary configuration...")
        
        required_phases = ["shadow", "tiny_capital", "gradual_ramp"]
        
        if "phases" not in config:
            logger.error("Missing phases section")
            return False
        
        for phase in required_phases:
            if phase not in config["phases"]:
                logger.error(f"Missing phase: {phase}")
                return False
        
        logger.info("✅ Canary configuration validation PASSED")
        return True
    
    def _validate_fat_config(self, config: Dict[str, Any]) -> bool:
        """Validate FAT configuration."""
        logger.info("Validating FAT configuration...")
        
        required_tests = [
            "cv_enforcement", "tripwire_validation", "offset_variability",
            "cost_monotonicity", "capacity_curve", "holdout_honesty",
            "pit_join_audit", "determinism"
        ]
        
        if "tests" not in config:
            logger.error("Missing tests section")
            return False
        
        for test in required_tests:
            if test not in config["tests"]:
                logger.error(f"Missing test: {test}")
                return False
        
        logger.info("✅ FAT configuration validation PASSED")
        return True


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(description="Validate Configuration Files")
    parser.add_argument("--config", help="Specific config file to validate")
    
    args = parser.parse_args()
    
    try:
        validator = ConfigValidator()
        
        if args.config:
            # Validate specific config file
            if not Path(args.config).exists():
                logger.error(f"Configuration file not found: {args.config}")
                sys.exit(1)
            
            import yaml
            with open(args.config, 'r') as f:
                config = yaml.safe_load(f)
            
            if args.config == "config/pilot_config.yaml":
                success = validator._validate_pilot_config(config)
            elif args.config == "config/canary_config.yaml":
                success = validator._validate_canary_config(config)
            elif args.config == "config/fat_config.yaml":
                success = validator._validate_fat_config(config)
            else:
                logger.error(f"Unknown config file: {args.config}")
                sys.exit(1)
        else:
            # Validate all config files
            success = validator.validate_all_configs()
        
        if success:
            logger.info("🎉 All configuration validation PASSED")
            sys.exit(0)
        else:
            logger.error("❌ Configuration validation FAILED")
            sys.exit(1)
            
    except Exception as e:
        logger.error(f"Configuration validation failed: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
