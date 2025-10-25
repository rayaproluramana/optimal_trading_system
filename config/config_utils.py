#!/usr/bin/env python3
"""
Configuration utilities for trading system.
Provides environment variable bridge for config knobs.
"""

import os
from typing import Dict, Any, Union


def _get_env(name: str, default: Any = None) -> str:
    """Get environment variable with default."""
    v = os.getenv(name, None)
    return default if v is None or v == "" else v


def _get_bool(name: str, default: bool = False) -> bool:
    """Get boolean environment variable."""
    v = _get_env(name)
    return default if v is None else v.lower() in ("1", "true", "t", "yes", "y")


def _get_int(name: str, default: int) -> int:
    """Get integer environment variable."""
    v = _get_env(name)
    return default if v is None else int(v)


def _get_float(name: str, default: float) -> float:
    """Get float environment variable."""
    v = _get_env(name)
    return default if v is None else float(v)


def inject_knobs(cfg: Dict[str, Any]) -> Dict[str, Any]:
    """
    Inject trading system knobs from environment variables into config.
    
    Args:
        cfg: Base configuration dictionary
        
    Returns:
        Updated configuration with environment overrides
    """
    cfg = dict(cfg)  # copy
    
    # Selection knobs
    cfg["selection.mode"] = _get_env("SELECTION_MODE", cfg.get("selection.mode", "dual_sided_topk"))
    cfg["top_k_per_side"] = _get_int("TOP_K_PER_SIDE", cfg.get("top_k_per_side", 5))
    cfg["min_names_per_day"] = _get_int("MIN_NAMES_PER_DAY", cfg.get("min_names_per_day", 3))
    cfg["filter.floor"] = _get_env("FILTER_FLOOR", cfg.get("filter.floor", "none"))
    
    # Alpha and returns knobs
    cfg["alpha.source"] = _get_env("ALPHA_SOURCE", cfg.get("alpha.source", "ta_composite"))
    cfg["returns.forward_h"] = _get_int("RETURNS_FORWARD_H", cfg.get("returns.forward_h", 1))
    
    # Safeguards
    cfg["allow_zero_exposure"] = _get_bool("ALLOW_ZERO_EXPOSURE", cfg.get("allow_zero_exposure", False))
    cfg["max_weight_per_name"] = _get_float("MAX_WEIGHT_PER_NAME", cfg.get("max_weight_per_name", 0.01))
    cfg["sector_cap"] = _get_float("SECTOR_CAP", cfg.get("sector_cap", 0.20))
    
    return cfg


def get_default_config() -> Dict[str, Any]:
    """
    Get default configuration with all trading system knobs.
    
    Returns:
        Default configuration dictionary
    """
    return {
        # Selection
        "selection.mode": "dual_sided_topk",
        "top_k_per_side": 5,
        "min_names_per_day": 3,
        "filter.floor": "none",  # "none" | "q10" | "q20" | ...
        
        # Alpha + returns
        "alpha.source": "ta_composite",  # or "final_signal"
        "returns.forward_h": 1,
        
        # Safeguards
        "allow_zero_exposure": False,
        "max_weight_per_name": 0.01,
        "sector_cap": 0.20,
    }


def coerce_config_types(cfg: Dict[str, Any]) -> Dict[str, Any]:
    """
    Coerce config values to proper types to avoid string parsing downstream.
    
    Args:
        cfg: Configuration dictionary
        
    Returns:
        Configuration with coerced types
    """
    cfg = dict(cfg)  # copy
    
    # Coerce numeric types
    if "top_k_per_side" in cfg:
        cfg["top_k_per_side"] = int(cfg["top_k_per_side"])
    if "min_names_per_day" in cfg:
        cfg["min_names_per_day"] = int(cfg["min_names_per_day"])
    if "returns.forward_h" in cfg:
        cfg["returns.forward_h"] = int(cfg["returns.forward_h"])
    if "max_weight_per_name" in cfg:
        cfg["max_weight_per_name"] = float(cfg["max_weight_per_name"])
    if "sector_cap" in cfg:
        cfg["sector_cap"] = float(cfg["sector_cap"])
    
    # Coerce boolean types
    if "allow_zero_exposure" in cfg:
        if isinstance(cfg["allow_zero_exposure"], str):
            cfg["allow_zero_exposure"] = cfg["allow_zero_exposure"].lower() in ("1", "true", "t", "yes", "y")
        else:
            cfg["allow_zero_exposure"] = bool(cfg["allow_zero_exposure"])
    
    # Handle filter.floor special case
    if "filter.floor" in cfg and cfg["filter.floor"] == "none":
        cfg["filter.floor"] = None
    
    return cfg



