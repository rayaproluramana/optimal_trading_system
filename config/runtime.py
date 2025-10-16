#!/usr/bin/env python3
"""
Runtime configuration for ML enforcement and feature view validation.
"""

from typing import Set, Dict, Any
from dataclasses import dataclass
import logging

logger = logging.getLogger(__name__)


@dataclass
class RuntimeConfig:
    """Runtime configuration for ML enforcement and validation."""
    
    # ML Enforcement
    require_ml: bool = True
    feature_view_hash_whitelist: Set[str] = None
    
    # Feature View Validation
    enable_feature_view_validation: bool = True
    feature_view_hash_cache: Dict[str, str] = None
    
    # TA Fallback Control
    allow_ta_fallback: bool = False
    ta_fallback_threshold: float = 0.3
    
    # Logging Configuration
    log_ml_path: bool = True
    log_feature_view: bool = True
    log_guard_actions: bool = True
    
    def __post_init__(self):
        """Initialize default values."""
        if self.feature_view_hash_whitelist is None:
            self.feature_view_hash_whitelist = set()
        if self.feature_view_hash_cache is None:
            self.feature_view_hash_cache = {}
    
    def add_whitelisted_hash(self, hash_value: str) -> None:
        """Add a feature view hash to the whitelist."""
        self.feature_view_hash_whitelist.add(hash_value)
        logger.info(f"[FEATURE_VIEW] Added hash to whitelist: {hash_value[:16]}...")
    
    def is_hash_whitelisted(self, hash_value: str) -> bool:
        """Check if a feature view hash is whitelisted."""
        return hash_value in self.feature_view_hash_whitelist
    
    def validate_ml_requirements(self, active_learners: list, feature_view_hash: str) -> None:
        """Validate ML requirements and feature view hash."""
        if self.require_ml:
            if not active_learners:
                raise RuntimeError("[GUARD] No ML learners while require_ml=True")
            
            if self.enable_feature_view_validation and not self.is_hash_whitelisted(feature_view_hash):
                raise RuntimeError(f"[GUARD] Feature view hash not whitelisted: {feature_view_hash[:16]}...")
        
        if self.log_ml_path:
            logger.info(f"[ML_PATH] learners={active_learners}")
        
        if self.log_feature_view:
            logger.info(f"[FEATURE_VIEW] hash={feature_view_hash[:16]}...")
    
    def check_ta_fallback_allowed(self) -> None:
        """Check if TA fallback is allowed."""
        if self.require_ml and not self.allow_ta_fallback:
            raise RuntimeError("[GUARD] TA fallback blocked (require_ml=True)")


# Global runtime configuration instance
runtime_config = RuntimeConfig()


def get_runtime_config() -> RuntimeConfig:
    """Get the global runtime configuration."""
    return runtime_config


def update_runtime_config(**kwargs) -> None:
    """Update runtime configuration parameters."""
    global runtime_config
    for key, value in kwargs.items():
        if hasattr(runtime_config, key):
            setattr(runtime_config, key, value)
            logger.info(f"[RUNTIME] Updated {key}={value}")
        else:
            logger.warning(f"[RUNTIME] Unknown config parameter: {key}")


def reset_runtime_config() -> None:
    """Reset runtime configuration to defaults."""
    global runtime_config
    runtime_config = RuntimeConfig()
    logger.info("[RUNTIME] Configuration reset to defaults")
