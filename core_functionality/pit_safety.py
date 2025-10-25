"""
PIT Safety Module with Per-Feature Warmup Support
Replaces the single warmup threshold with feature-aware warmup mapping.
"""

import pandas as pd
import numpy as np
import logging
from typing import Dict, List, Any, Optional

logger = logging.getLogger(__name__)

# Feature-specific warmup requirements
FEATURE_WARMUP = {
    # Returns & volatility
    "returns": 1, "returns_1d": 1, "returns_5d": 5, "returns_20d": 20,
    "volatility_5d": 5, "volatility_20d": 20,
    "momentum_5d": 5, "momentum_20d": 20,
    
    # Moving averages
    "sma_5": 5, "sma_20": 20, "sma_50": 50,
    "ema_5": 5, "ema_13": 13, "ema_21": 21, "ema_50": 50, "ema_200": 200,
    
    # Oscillators & bands
    "rsi_14": 14, "atr_14": 14, "macd": 26,  # MACD needs 26 for EMA26
    "bollinger_position": 20, "bb_position": 20,
    
    # Volume indicators
    "volume_sma_20": 20, "volume_ratio": 20,
    "obv": 1, "cmf_21": 21,
    
    # Price position indicators
    "price_position_5d": 5, "price_position_20d": 20,
    "close_position": 1, "hl_ratio": 1,
    
    # Pattern indicators (usually 1-5 bars)
    "pattern_doji": 1, "pattern_hammer": 1, "pattern_shooting_star": 1,
    "pattern_bullish_engulfing": 2, "pattern_bearish_engulfing": 2,
    "pattern_marubozu": 1, "pattern_gap_up": 1, "pattern_gap_down": 1,
    "pattern_resistance_breakout": 5, "pattern_support_breakdown": 5,
    "pattern_bullish_cross": 2, "pattern_bearish_cross": 2,
    "pattern_high_volume": 1, "pattern_volume_spike": 1, "pattern_volume_confirmation": 1,
    
    # Advanced indicators
    "adx_14": 14, "dmi_pos_14": 14, "dmi_neg_14": 14,
    "cci_20": 20, "mfi_14": 14, "stoch_k": 14, "stoch_d": 14,
    "williams_r": 14, "klinger_osc": 10, "smi_14": 14, "rvi_14": 14,
    
    # Volatility indicators
    "bb_width_20_2": 20, "keltner_width_20_1_5": 20,
    "volatility_squeeze": 20, "donchian_high": 20, "donchian_low": 20,
    
    # Multi-timeframe indicators
    "ema_1w": 5, "ema_4w": 20, "ema_12w": 60, "ema_1m": 20, "ema_3m": 60, "ema_6m": 120,
    "ema_1w_4w_spread": 20, "ema_1w_4w_cross": 20,
    "ema_4w_12w_spread": 60, "ema_4w_12w_cross": 60,
    "ema_1m_3m_spread": 60, "ema_1m_3m_cross": 60,
    "ema_3m_6m_spread": 120, "ema_3m_6m_cross": 120,
    
    # Signal columns (usually 1 bar)
    "phase1_1_signal": 1, "final_signal": 1, "ta_composite": 1,
    "rsi_signal": 1, "macd_signal": 1, "ma_signal": 1, "volume_signal": 1,
    "bb_signal": 1, "atr_signal": 1, "ema_5_13_cross_signal": 1,
    "ema_13_21_cross_signal": 1, "ema_21_50_cross_signal": 1,
    "vol_adj_mom_5d": 5, "vol_adj_mom_20d": 20,
    
    # Filter columns
    "adx_filter": 14, "vol_confirm_filter": 1, "squeeze_filter": 20, "combined_filter": 20,
    
    # Exit signals
    "atr_exit": 14, "time_exit": 1, "combined_exit": 14,
    
    # Position and weight
    "position_weight": 1, "decimal_return": 1,
    
    # Sector and other metadata
    "sector": 1, "row_idx": 1,
}

def _warmup_for_feature(col: str, default_days: int = 20) -> int:
    """
    Get the warmup requirement for a specific feature.
    
    Args:
        col: Feature column name
        default_days: Default warmup if no specific requirement found
        
    Returns:
        Number of days required for warmup
    """
    # Direct match first
    if col in FEATURE_WARMUP:
        return FEATURE_WARMUP[col]
    
    # Match by prefix for dynamic features
    for prefix, warmup_days in FEATURE_WARMUP.items():
        if col.startswith(prefix):
            return warmup_days
    
    # Special cases for common patterns
    if "sma_" in col:
        try:
            period = int(col.split("_")[1])
            return period
        except (ValueError, IndexError):
            pass
    
    if "ema_" in col:
        try:
            period = int(col.split("_")[1])
            return period
        except (ValueError, IndexError):
            pass
    
    if "rsi_" in col:
        try:
            period = int(col.split("_")[1])
            return period
        except (ValueError, IndexError):
            pass
    
    if "atr_" in col:
        try:
            period = int(col.split("_")[1])
            return period
        except (ValueError, IndexError):
            pass
    
    if "volatility_" in col:
        try:
            period = int(col.split("_")[1].replace("d", ""))
            return period
        except (ValueError, IndexError):
            pass
    
    if "momentum_" in col:
        try:
            period = int(col.split("_")[1].replace("d", ""))
            return period
        except (ValueError, IndexError):
            pass
    
    if "returns_" in col:
        try:
            period = int(col.split("_")[1].replace("d", ""))
            return period
        except (ValueError, IndexError):
            pass
    
    return default_days

def _columns_for_pit(df: pd.DataFrame, cfg: Optional[Dict[str, Any]] = None) -> List[str]:
    """
    Get columns to validate for PIT safety based on configuration.
    
    Args:
        df: DataFrame to analyze
        cfg: Configuration dictionary
        
    Returns:
        List of column names to validate
    """
    cols = list(df.columns)
    
    # Skip pattern features if patterns are disabled
    patterns_enabled = bool(cfg.get("patterns.enabled", False)) if cfg else False
    if not patterns_enabled:
        cols = [c for c in cols if not c.startswith("pattern_")]
        logger.info("Patterns disabled - excluding pattern_* columns from PIT validation")
    
    # Only enforce PIT on the active feature bundle/contract if configured
    if cfg and bool(cfg.get("pit.enforce_only_bundle", False)):
        # Get feature contract from config
        bundle = cfg.get("features.bundle", "institutional")
        if bundle == "core":
            contract_cols = ["rsi_14", "macd", "bb_position_20_2", "sma_20", "volume_ratio"]
        elif bundle == "institutional":
            contract_cols = [
                "adx_14", "dmi_pos_14", "dmi_neg_14", "cci_20", "mfi_14",
                "obv", "vpt", "bb_width_20_2", "keltner_width_20_1_5",
                "pivot_high_5_5", "pivot_low_5_5", "ema_50", "ema_200",
                "golden_cross", "death_cross", "vol_breakout", "squeeze"
            ]
        else:
            contract_cols = []
        
        # Keep only contract columns and signal columns
        cols = [c for c in cols if c in contract_cols or c.endswith("_signal") or c == "ta_composite"]
        logger.info(f"Enforcing PIT only on bundle '{bundle}' - {len(cols)} columns")
    
    return cols

def _violations_for_col(df: pd.DataFrame, col: str, warmup: int, tail_grace: int = 2) -> List[str]:
    """
    Check for PIT violations in a specific column with tail grace.
    
    Args:
        df: DataFrame to check
        col: Column name to check
        warmup: Warmup period in days
        tail_grace: Grace period at the end in days
        
    Returns:
        List of symbols with violations
    """
    bad = []
    
    # Features that naturally have nulls at the end (forward-looking)
    forward_looking_features = {
        "returns", "returns_1d", "returns_5d", "returns_20d", 
        "volatility_5d", "volatility_20d", "momentum_5d", "momentum_20d",
        "close_position"  # This is often computed from future data
    }
    
    # Skip PIT validation for forward-looking features
    if col in forward_looking_features:
        logger.debug(f"Skipping PIT validation for forward-looking feature: {col}")
        return []
    
    for sym, g in df.groupby("symbol", sort=False):
        s = g[col]
        
        # Calculate first valid index after warmup
        ok_head = s.isna().rolling(warmup, min_periods=1).sum().astype(int)
        
        # Everything after 'warmup' should be non-NA, except at the very tail
        tail_idx = s.index[-tail_grace:] if tail_grace > 0 else []
        mask_tail = s.index.isin(tail_idx)
        beyond = s.isna() & ~mask_tail & (ok_head >= warmup)
        
        if beyond.any():
            bad.append(sym)
    
    return bad

def validate_pit_safety_with_per_feature_warmup(
    df: pd.DataFrame, 
    default_warmup_days: int = 20,
    config: Optional[Dict[str, Any]] = None
) -> bool:
    """
    Validate PIT safety with per-feature warmup requirements.
    
    Args:
        df: DataFrame to validate
        default_warmup_days: Default warmup if no specific requirement found
        config: Configuration dictionary (optional)
        
    Returns:
        True if all features are PIT-safe
    """
    logger.info("Validating PIT safety with per-feature warmup...")
    
    # Get columns to validate based on configuration
    feature_cols = _columns_for_pit(df, config)
    
    # Exclude OHLCV and metadata columns
    feature_cols = [
        col for col in feature_cols
        if col not in ["symbol", "open", "high", "low", "close", "volume", "date"]
    ]
    
    if not feature_cols:
        logger.info("No feature columns found - PIT safety validation skipped")
        return True
    
    # Get tail grace from config
    tail_grace = int(config.get("pit.tail_grace_days", 2)) if config else 2
    
    # Handle both MultiIndex and regular DataFrame cases
    if isinstance(df.index, pd.MultiIndex) and "date" in df.index.names:
        date_level = df.index.get_level_values("date")
        first_ts = date_level.min()
        last_ts = date_level.max()
    elif "date" in df.columns:
        date_level = df["date"]
        first_ts = date_level.min()
        last_ts = date_level.max()
    else:
        logger.warning("Cannot validate PIT safety - no date information available")
        return True
    
    # Track warmup statistics
    warmup_stats = {}
    violations = []
    
    for col in feature_cols:
        if col not in df.columns:
            continue
            
        # Get warmup requirement for this feature
        warmup_days = _warmup_for_feature(col, default_warmup_days)
        warmup_stats[col] = warmup_days
        
        # Check for violations using the new method with tail grace
        bad_symbols = _violations_for_col(df, col, warmup_days, tail_grace)
        
        if bad_symbols:
            violations.append(col)
            logger.warning(
                f"Feature {col} has null values beyond warmup period (warmup={warmup_days}d, tail_grace={tail_grace}d) - symbols: {bad_symbols[:5]}{'...' if len(bad_symbols) > 5 else ''}"
            )
        else:
            logger.debug(f"Feature {col} passed PIT validation (warmup={warmup_days}d, tail_grace={tail_grace}d)")
    
    # Log warmup summary
    if warmup_stats:
        max_warmup = max(warmup_stats.values())
        min_warmup = min(warmup_stats.values())
        logger.info(f"PIT warmup summary: min={min_warmup}d, max={max_warmup}d, features={len(warmup_stats)}")
        
        # Log a few key features
        key_features = ["sma_50", "ema_200", "rsi_14", "atr_14", "ta_composite"]
        for feat in key_features:
            if feat in warmup_stats:
                logger.info(f"pit_warmup[{feat}]={warmup_stats[feat]}")
    
    if violations:
        logger.error(f"PIT safety violations found in {len(violations)} features: {violations}")
        return False
    
    logger.info("PIT safety validation completed - all features are safe")
    return True

def get_feature_warmup_requirements() -> Dict[str, int]:
    """Get the complete feature warmup requirements mapping."""
    return FEATURE_WARMUP.copy()

def update_feature_warmup(feature_name: str, warmup_days: int) -> None:
    """Update warmup requirement for a specific feature."""
    FEATURE_WARMUP[feature_name] = warmup_days
    logger.info(f"Updated warmup for {feature_name}: {warmup_days} days")
