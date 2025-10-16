"""
Configuration management with immutability and auditability.

Loads all tunables from a single YAML and echoes resolved config in logs.
"""

import yaml
import json
import hashlib
import os
from pathlib import Path
from typing import Dict, Any, Optional
import logging

logger = logging.getLogger(__name__)

class ImmutableConfig:
    """Immutable configuration manager."""
    
    def __init__(self, config_path: Optional[str] = None):
        self._config = {}
        self._config_hash = None
        self._config_path = config_path or self._get_default_config_path()
        self._load_config()
    
    def _get_default_config_path(self) -> str:
        """Get default config path."""
        return str(Path(__file__).parent.parent / "config" / "trading_config.yaml")
    
    def _load_config(self):
        """Load configuration from YAML file."""
        if not os.path.exists(self._config_path):
            logger.warning(f"Config file not found: {self._config_path}, using defaults")
            self._config = self._get_default_config()
        else:
            with open(self._config_path, 'r') as f:
                self._config = yaml.safe_load(f) or {}
            
            # Merge with defaults for missing keys
            defaults = self._get_default_config()
            self._config = {**defaults, **self._config}
        
        # Generate config hash for auditability
        self._config_hash = self._generate_config_hash()
        
        # Log resolved config
        self._log_resolved_config()
    
    def _get_default_config(self) -> Dict[str, Any]:
        """Get default configuration."""
        return {
            # Risk & Execution Guardrails
            "risk": {
                "max_position_pct_adv": 0.05,      # 5% of ADV
                "max_single_name_notional": 1000000, # 1M per name
                "max_daily_turnover": 0.8,          # 80% max turnover
                "circuit_breaker_dd_multiplier": 3.0, # 3σ DD threshold
                "circuit_breaker_slippage_bps": 50,   # 50bps slippage threshold
                "min_price": 1.0,                    # Min price filter
                "min_adv": 1000000,                  # Min ADV filter
            },
            
            # Sharpe Calculation
            "sharpe": {
                "winsor_p_low": 0.01,               # 1% winsorization
                "winsor_p_high": 0.99,               # 99% winsorization
                "newey_west_lag_factor": 0.25,       # len(returns)**0.25
                "high_variance_threshold": 20,       # <20 obs = high variance
                "min_obs": 20,                       # Min observations
            },
            
            # Cost Model
            "costs": {
                "base_bps": 42,                      # Base cost 42bps
                "sensitivity_range": [10, 20],       # ±10/±20 bps sensitivity
                "cost_model_version": "v1.0",        # Cost model version
            },
            
            # Precision & Routes
            "precision": {
                "fallback_enabled": True,             # Enable precision fallback
                "min_k_for_macro": 1,                # Min k for macro precision
            },
            
            "routes": {
                "sanity_threshold_pct": 10,           # 10% day-over-day change threshold
                "example_trades_per_route": 3,        # 3 example trades per route
            },
            
            # Monitoring & SLOs
            "monitoring": {
                "precision_drift_window": 7,          # 7-day rolling window
                "precision_drift_reference": 90,      # 90-day reference
                "sharpe_gap_threshold": 0.2,         # 0.2 Sharpe gap threshold
                "turnover_spike_threshold": 0.5,     # 50% turnover spike
                "slippage_inflation_threshold": 0.1, # 10% slippage inflation
            },
            
            # Determinism
            "determinism": {
                "default_seed": 42,                  # Default seed
                "enable_by_default": False,           # Deterministic mode off by default
            },
            
            # Operational
            "operational": {
                "save_artifacts": True,              # Save all artifacts
                "include_git_sha": True,             # Include git SHA in results
                "run_summary_json": True,            # Output run summary JSON
            }
        }
    
    def _generate_config_hash(self) -> str:
        """Generate hash of current configuration."""
        config_str = json.dumps(self._config, sort_keys=True)
        return hashlib.md5(config_str.encode()).hexdigest()[:8]
    
    def _log_resolved_config(self):
        """Log resolved configuration for auditability."""
        logger.info("=" * 80)
        logger.info("CONFIGURATION RESOLVED")
        logger.info("=" * 80)
        logger.info(f"Config file: {self._config_path}")
        logger.info(f"Config hash: {self._config_hash}")
        logger.info(f"Git SHA: {self._get_git_sha()}")
        logger.info("")
        
        # Log key settings
        logger.info("Key Settings:")
        logger.info(f"  Risk - Max position %ADV: {self._config['risk']['max_position_pct_adv']}")
        logger.info(f"  Risk - Max daily turnover: {self._config['risk']['max_daily_turnover']}")
        logger.info(f"  Sharpe - Winsor bounds: [{self._config['sharpe']['winsor_p_low']}, {self._config['sharpe']['winsor_p_high']}]")
        logger.info(f"  Sharpe - High variance threshold: {self._config['sharpe']['high_variance_threshold']}")
        logger.info(f"  Costs - Base bps: {self._config['costs']['base_bps']}")
        logger.info(f"  Costs - Sensitivity range: ±{self._config['costs']['sensitivity_range']}")
        logger.info(f"  Routes - Sanity threshold: {self._config['routes']['sanity_threshold_pct']}%")
        logger.info(f"  Determinism - Default seed: {self._config['determinism']['default_seed']}")
        logger.info("=" * 80)
    
    def _get_git_sha(self) -> str:
        """Get git SHA for reproducibility."""
        try:
            import subprocess
            result = subprocess.run(
                ['git', 'rev-parse', 'HEAD'], 
                capture_output=True, 
                text=True,
                cwd=Path(__file__).parent.parent
            )
            if result.returncode == 0:
                return result.stdout.strip()[:8]
        except:
            pass
        return os.environ.get('GITHUB_SHA', 'local')[:8]
    
    def get(self, key: str, default: Any = None) -> Any:
        """Get configuration value."""
        keys = key.split('.')
        value = self._config
        
        for k in keys:
            if isinstance(value, dict) and k in value:
                value = value[k]
            else:
                return default
        
        return value
    
    def get_config_hash(self) -> str:
        """Get configuration hash."""
        return self._config_hash
    
    def get_full_config(self) -> Dict[str, Any]:
        """Get full configuration (read-only)."""
        return self._config.copy()
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "config": self._config,
            "config_hash": self._config_hash,
            "git_sha": self._get_git_sha(),
            "config_path": self._config_path
        }

# Global config instance
_config_instance: Optional[ImmutableConfig] = None

def get_config() -> ImmutableConfig:
    """Get global configuration instance."""
    global _config_instance
    if _config_instance is None:
        _config_instance = ImmutableConfig()
    return _config_instance

def init_config(config_path: Optional[str] = None) -> ImmutableConfig:
    """Initialize global configuration."""
    global _config_instance
    _config_instance = ImmutableConfig(config_path)
    return _config_instance

# Example usage
if __name__ == "__main__":
    # Initialize config
    config = init_config()
    
    # Access configuration
    print(f"Config hash: {config.get_config_hash()}")
    print(f"Max position %ADV: {config.get('risk.max_position_pct_adv')}")
    print(f"Base cost bps: {config.get('costs.base_bps')}")
    print(f"Sharpe winsor bounds: {config.get('sharpe.winsor_p_low')} - {config.get('sharpe.winsor_p_high')}")
    
    # Get full config for results
    config_dict = config.to_dict()
    print(f"Full config keys: {list(config_dict.keys())}")




