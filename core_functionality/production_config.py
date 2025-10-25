"""
PRODUCTION CONFIGURATION SYSTEM
Comprehensive config management for institutional-grade trading system.
"""

import yaml
import json
import logging
from typing import Dict, Any, List, Optional, Union
from pathlib import Path
import os

logger = logging.getLogger(__name__)


class ProductionConfig:
    """
    Production configuration system with:
    - Feature contracts and coverage gates
    - No-leakage guarantees
    - Config-first toggles
    - Health checks and monitoring
    """
    
    def __init__(self, config_path: Optional[str] = None):
        self.config_path = config_path
        self.config = self._load_default_config()
        
        if config_path:
            self.load_config_file(config_path)
        
        # Apply environment variable overrides
        self._apply_env_overrides()
        
        logger.info("ProductionConfig initialized")
    
    def _load_default_config(self) -> Dict[str, Any]:
        """Load default production configuration."""
        return {
            # Feature contract and coverage gates
            "features": {
                "bundle": "institutional",  # {core, institutional, custom}
                "selected": [],  # Optional explicit allowlist overrides bundle
                "normalize": "zscore_rolling",  # {zscore_rolling, rank_cs}
                "winsorize": {"p_low": 0.01, "p_high": 0.99},
                "drop_high_corr": 0.95,  # Remove one of a pair if |ρ|>0.95
                "min_coverage_pct": 95.0  # Drop features below this coverage
            },
            
            # Filter configuration
            "filters": {
                "adx_min": 20,  # 0 disables ADX filtering
                "vol_confirm": True,  # Require OBV/MFI agreement on longs/shorts
                "squeeze_only": False  # Restrict trades to squeeze breakout context
            },
            
            # Pattern configuration with no-leakage guarantees
            "patterns": {
                "confirm_bars": 2,  # Leak-proof confirmation delay
                "min_quality": "strict"  # {loose, normal, strict}
            },
            
            # Composite signal configuration
            "composite": {
                "method": "equal_weight",  # {equal_weight, ic_weight, rank_ic_weight}
                "include_patterns": True,
                "include_volume": True,
                "ic_lookback": 252,  # 1 year for IC calculation
                "shrinkage_factor": 0.1  # Minimum weight for IC methods
            },
            
            # Selection configuration (dual-sided by default)
            "selection": {
                "mode": "dual_sided_topk",  # {dual_sided_topk, top_k, threshold}
                "top_k_per_side": 5,
                "min_names_per_day": 3,
                "threshold": 0.0
            },
            
            # Filter floor configuration
            "filter": {
                "floor": "none"  # {none, q05, q10, q20, q30}
            },
            
            # Alpha source configuration
            "alpha": {
                "source": "ta_composite"  # {ta_composite, final_signal, phase1_1_signal}
            },
            
            # Returns configuration
            "returns": {
                "source": "from_prices",  # {from_prices, from_parquet}
                "parquet_path": "data/returns.parquet",
                "forward_h": 1
            },
            
            # Risk management
            "risk": {
                "allow_zero_exposure": False,
                "max_weight_per_name": 0.01,
                "sector_cap": 0.20
            },
            
            # Monitoring and health checks
            "monitoring": {
                "overlap_warn_threshold": 0,
                "overlap_error_days": 3,
                "coverage_warn_threshold": 90.0,
                "outlier_warn_threshold": 0.5,
                "date_earliest_allowed": "2010-01-01",
                "leakage_tripwire": True,
                "correlation_cluster_threshold": 0.9,
                "sparsity_min_hits": 0.5,
                "sparsity_max_hits": 10.0,
                "composite_scale_min": 0.2,
                "composite_scale_max": 2.0
            },
            
            # Performance optimization
            "performance": {
                "use_float32": True,
                "cache_indicators": True,
                "log_timings": True,
                "vectorized_calculations": True
            },
            
            # Data paths
            "data_paths": {
                "prices": "data/prices.parquet",
                "returns": "data/returns.parquet",
                "fundamentals": "data/fundamentals.parquet",
                "benchmarks": "data/benchmarks.parquet"
            }
        }
    
    def _read_text(self, path: str) -> str:
        """Read text file with proper encoding handling for Windows."""
        for encoding in ("utf-8-sig", "utf-8"):
            try:
                with open(path, "r", encoding=encoding) as f:
                    return f.read()
            except UnicodeDecodeError:
                continue
        
        # Fallback with error replacement
        with open(path, "rb") as f:
            return f.read().decode("utf-8", errors="replace")
    
    def load_config_file(self, config_path: str) -> None:
        """Load configuration from file."""
        config_file = Path(config_path)
        
        if not config_file.exists():
            logger.warning(f"Config file {config_path} not found, using defaults")
            return
        
        try:
            if config_file.suffix.lower() in ['.yaml', '.yml']:
                text = self._read_text(config_file)
                file_config = yaml.safe_load(text)
            elif config_file.suffix.lower() == '.json':
                text = self._read_text(config_file)
                file_config = json.loads(text)
            else:
                logger.warning(f"Unsupported config file format: {config_file.suffix}")
                return
            
            # Deep merge with defaults
            self.config = self._deep_merge(self.config, file_config)
            logger.info(f"Loaded config from {config_path}")
            
        except Exception as e:
            logger.error(f"Failed to load config file {config_path}: {e}")
    
    def _deep_merge(self, base: Dict[str, Any], override: Dict[str, Any]) -> Dict[str, Any]:
        """Deep merge two dictionaries."""
        result = base.copy()
        
        for key, value in override.items():
            if key in result and isinstance(result[key], dict) and isinstance(value, dict):
                result[key] = self._deep_merge(result[key], value)
            else:
                result[key] = value
        
        return result
    
    def _apply_env_overrides(self) -> None:
        """Apply environment variable overrides."""
        env_mappings = {
            "FEATURES_BUNDLE": "features.bundle",
            "FEATURES_NORMALIZE": "features.normalize",
            "FEATURES_MIN_COVERAGE": "features.min_coverage_pct",
            "FILTERS_ADX_MIN": "filters.adx_min",
            "FILTERS_VOL_CONFIRM": "filters.vol_confirm",
            "FILTERS_SQUEEZE_ONLY": "filters.squeeze_only",
            "PATTERNS_CONFIRM_BARS": "patterns.confirm_bars",
            "COMPOSITE_METHOD": "composite.method",
            "COMPOSITE_INCLUDE_PATTERNS": "composite.include_patterns",
            "COMPOSITE_INCLUDE_VOLUME": "composite.include_volume",
            "SELECTION_MODE": "selection.mode",
            "SELECTION_TOP_K_PER_SIDE": "selection.top_k_per_side",
            "SELECTION_MIN_NAMES_PER_DAY": "selection.min_names_per_day",
            "ALPHA_SOURCE": "alpha.source",
            "RETURNS_SOURCE": "returns.source",
            "RETURNS_FORWARD_H": "returns.forward_h",
            "RISK_ALLOW_ZERO_EXPOSURE": "risk.allow_zero_exposure",
            "RISK_MAX_WEIGHT_PER_NAME": "risk.max_weight_per_name",
            "RISK_SECTOR_CAP": "risk.sector_cap"
        }
        
        for env_var, config_path in env_mappings.items():
            env_value = os.getenv(env_var)
            if env_value is not None:
                self._set_nested_value(config_path, env_value)
                logger.info(f"Applied env override: {env_var}={env_value}")
    
    def _set_nested_value(self, path: str, value: Any) -> None:
        """Set a nested configuration value."""
        keys = path.split('.')
        current = self.config
        
        for key in keys[:-1]:
            if key not in current:
                current[key] = {}
            current = current[key]
        
        # Convert value type based on existing value
        if keys[-1] in current:
            existing_value = current[keys[-1]]
            if isinstance(existing_value, bool):
                value = value.lower() in ['true', '1', 'yes', 'on']
            elif isinstance(existing_value, int):
                value = int(value)
            elif isinstance(existing_value, float):
                value = float(value)
        
        current[keys[-1]] = value
    
    def get(self, path: str, default: Any = None) -> Any:
        """Get a configuration value using dot notation."""
        keys = path.split('.')
        current = self.config
        
        for key in keys:
            if isinstance(current, dict) and key in current:
                current = current[key]
            else:
                return default
        
        return current
    
    def validate_config(self) -> List[str]:
        """Validate configuration and return list of issues."""
        issues = []
        
        # Validate feature bundle
        bundle = self.get("features.bundle")
        if bundle not in ["core", "institutional", "custom"]:
            issues.append(f"Invalid features.bundle: {bundle}")
        
        # Validate normalization method
        normalize = self.get("features.normalize")
        if normalize not in ["zscore_rolling", "rank_cs"]:
            issues.append(f"Invalid features.normalize: {normalize}")
        
        # Validate coverage percentage
        coverage = self.get("features.min_coverage_pct")
        if not isinstance(coverage, (int, float)) or coverage < 0 or coverage > 100:
            issues.append(f"Invalid features.min_coverage_pct: {coverage}")
        
        # Validate ADX minimum
        adx_min = self.get("filters.adx_min")
        if not isinstance(adx_min, (int, float)) or adx_min < 0 or adx_min > 100:
            issues.append(f"Invalid filters.adx_min: {adx_min}")
        
        # Validate confirmation bars
        confirm_bars = self.get("patterns.confirm_bars")
        if not isinstance(confirm_bars, int) or confirm_bars < 0:
            issues.append(f"Invalid patterns.confirm_bars: {confirm_bars}")
        
        # Validate composite method
        composite_method = self.get("composite.method")
        if composite_method not in ["equal_weight", "ic_weight", "rank_ic_weight"]:
            issues.append(f"Invalid composite.method: {composite_method}")
        
        # Validate selection mode
        selection_mode = self.get("selection.mode")
        if selection_mode not in ["dual_sided_topk", "top_k", "threshold"]:
            issues.append(f"Invalid selection.mode: {selection_mode}")
        
        # Validate top k per side
        top_k = self.get("selection.top_k_per_side")
        if not isinstance(top_k, int) or top_k < 1:
            issues.append(f"Invalid selection.top_k_per_side: {top_k}")
        
        # Validate min names per day
        min_names = self.get("selection.min_names_per_day")
        if not isinstance(min_names, int) or min_names < 0:
            issues.append(f"Invalid selection.min_names_per_day: {min_names}")
        
        # Validate alpha source
        alpha_source = self.get("alpha.source")
        if alpha_source not in ["ta_composite", "final_signal", "phase1_1_signal"]:
            issues.append(f"Invalid alpha.source: {alpha_source}")
        
        # Validate returns source
        returns_source = self.get("returns.source")
        if returns_source not in ["from_prices", "from_parquet"]:
            issues.append(f"Invalid returns.source: {returns_source}")
        
        # Validate forward horizon
        forward_h = self.get("returns.forward_h")
        if not isinstance(forward_h, int) or forward_h not in [1, 5, 20]:
            issues.append(f"Invalid returns.forward_h: {forward_h}")
        
        # Validate risk parameters
        max_weight = self.get("risk.max_weight_per_name")
        if not isinstance(max_weight, (int, float)) or max_weight <= 0 or max_weight > 0.1:
            issues.append(f"Invalid risk.max_weight_per_name: {max_weight}")
        
        sector_cap = self.get("risk.sector_cap")
        if not isinstance(sector_cap, (int, float)) or sector_cap <= 0 or sector_cap > 0.5:
            issues.append(f"Invalid risk.sector_cap: {sector_cap}")
        
        return issues
    
    def save_config(self, output_path: str) -> None:
        """Save current configuration to file."""
        output_file = Path(output_path)
        
        try:
            if output_file.suffix.lower() in ['.yaml', '.yml']:
                with open(output_file, 'w') as f:
                    yaml.dump(self.config, f, default_flow_style=False, indent=2)
            elif output_file.suffix.lower() == '.json':
                with open(output_file, 'w') as f:
                    json.dump(self.config, f, indent=2)
            else:
                logger.warning(f"Unsupported output format: {output_file.suffix}")
                return
            
            logger.info(f"Saved config to {output_path}")
            
        except Exception as e:
            logger.error(f"Failed to save config to {output_path}: {e}")
    
    def get_feature_contract(self) -> List[str]:
        """Get the feature contract based on current configuration."""
        bundle = self.get("features.bundle", "institutional")
        selected = self.get("features.selected", [])
        
        if selected:
            return selected
        
        feature_contracts = {
            "core": [
                "rsi_14", "macd", "bb_position_20_2", "sma_20", "volume_ratio"
            ],
            "institutional": [
                "adx_14", "dmi_pos_14", "dmi_neg_14", "cci_20", "mfi_14",
                "obv", "vpt", "bb_width_20_2", "keltner_width_20_1_5",
                "pivot_high_5_5", "pivot_low_5_5", "ema_50", "ema_200",
                "golden_cross", "death_cross", "vol_breakout", "squeeze"
            ]
        }
        
        return feature_contracts.get(bundle, feature_contracts["institutional"])
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert configuration to dictionary."""
        return self.config.copy()
