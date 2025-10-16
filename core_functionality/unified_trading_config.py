#!/usr/bin/env python3
"""
UNIFIED TRADING SYSTEM CONFIGURATION
====================================

Configuration file that defines how all patentable features, technical screeners,
ensembling, and gating components are wired together in the unified trading system.

This configuration provides:
- Component wiring definitions
- Parameter settings for each layer
- Integration mappings between components
- Performance optimization settings
- Risk management parameters
- Live trading configurations

Usage:
------
# Load configuration
from core_functionality.unified_trading_config import load_system_config

config = load_system_config('production')
system = UnifiedTradingSystem(config)
"""

import json
import yaml
from pathlib import Path
from typing import Dict, Any, List, Optional
from dataclasses import dataclass, field

# ============================================================================
# CONFIGURATION DATA CLASSES
# ============================================================================


@dataclass
class PatentableFeaturesConfig:
    """Configuration for patentable features layer."""

    enable_alpha_dna: bool = True
    enable_meta_learning: bool = True
    enable_regime_detection: bool = True
    enable_shock_resilience: bool = True
    enable_sectoral_regime: bool = True
    enable_latent_blending: bool = True
    enable_portfolio_aware: bool = True

    # Alpha DNA parameters
    alpha_dna_lookback: int = 252
    alpha_dna_threshold: float = 0.1

    # Meta learning parameters
    meta_learning_window: int = 60
    meta_learning_confidence: float = 0.7

    # Regime detection parameters
    regime_lookback: int = 120
    regime_threshold: float = 0.6
    transition_threshold: float = 0.3

    # Shock resilience parameters
    shock_window: int = 30
    shock_threshold: float = 0.8


@dataclass
class TechnicalAnalysisConfig:
    """Configuration for technical analysis layer."""

    enable_screening: bool = True
    enable_indicators: bool = True
    enable_patterns: bool = True
    enable_signals: bool = True

    # Screening parameters
    min_price: float = 1.0
    max_price: float = 10000.0
    min_volume: int = 100000
    min_market_cap: float = 1000000000  # 1B

    # Indicator parameters
    rsi_period: int = 14
    macd_fast: int = 12
    macd_slow: int = 26
    macd_signal: int = 9
    bb_period: int = 20
    bb_std: float = 2.0

    # Pattern parameters
    pattern_confidence: float = 0.6
    pattern_lookback: int = 20

    # Signal parameters
    signal_threshold: float = 0.5
    signal_confirmation: int = 2


@dataclass
class EnsembleConfig:
    """Configuration for ensemble layer."""

    enable_meta_ensemble: bool = True
    enable_stacking: bool = True
    enable_blending: bool = True
    enable_voting: bool = True

    # Meta ensemble parameters
    meta_temperature: float = 2.0
    meta_min_weight: float = 0.0
    meta_max_weight: float = 0.35
    meta_correlation_penalty: float = 0.1

    # Stacking parameters
    stacking_cv_folds: int = 5
    stacking_meta_learner: str = "ridge"
    stacking_meta_params: Dict[str, Any] = field(default_factory=dict)

    # Blending parameters
    blending_method: str = "weighted_average"
    blending_weights: List[float] = field(default_factory=lambda: [0.3, 0.3, 0.4])

    # Voting parameters
    voting_method: str = "soft"
    voting_threshold: float = 0.5


@dataclass
class GatingConfig:
    """Configuration for gating layer."""

    enable_risk_gating: bool = True
    enable_position_sizing: bool = True
    enable_trade_filtering: bool = True
    enable_regime_gating: bool = True

    # Risk parameters
    max_position_size: float = 0.1  # 10%
    max_portfolio_risk: float = 0.05  # 5%
    max_drawdown: float = 0.15  # 15%

    # Position sizing parameters
    base_position_size: float = 0.05  # 5%
    volatility_scaling: bool = True
    volatility_lookback: int = 20

    # Trade filtering parameters
    min_confidence: float = 0.6
    min_strength: float = 0.5
    min_expected_return: float = 0.02  # 2%

    # Regime gating parameters
    bullish_threshold: float = 0.72
    sideways_threshold: float = 0.78
    bearish_threshold: float = 0.85


@dataclass
class ExecutionConfig:
    """Configuration for execution layer."""

    enable_live_trading: bool = False
    enable_paper_trading: bool = True
    enable_backtesting: bool = True

    # Order management
    order_type: str = "market"
    slippage: float = 0.001  # 0.1%
    commission: float = 0.0005  # 0.05%

    # Execution parameters
    max_order_size: float = 0.2  # 20%
    min_order_size: float = 0.001  # 0.1%
    execution_delay: float = 0.1  # 100ms

    # Risk controls
    max_daily_trades: int = 100
    max_daily_turnover: float = 0.5  # 50%
    circuit_breaker_threshold: float = 0.1  # 10%


@dataclass
class SystemConfig:
    """Complete system configuration."""

    patentable_features: PatentableFeaturesConfig = field(default_factory=PatentableFeaturesConfig)
    technical_analysis: TechnicalAnalysisConfig = field(default_factory=TechnicalAnalysisConfig)
    ensemble: EnsembleConfig = field(default_factory=EnsembleConfig)
    gating: GatingConfig = field(default_factory=GatingConfig)
    execution: ExecutionConfig = field(default_factory=ExecutionConfig)

    # System-wide parameters
    system_name: str = "UnifiedTradingSystem"
    version: str = "1.0.0"
    environment: str = "development"
    log_level: str = "INFO"

    # Data parameters
    data_frequency: str = "daily"
    data_lookback: int = 252
    data_validation: bool = True

    # Performance parameters
    enable_caching: bool = True
    cache_size: int = 1000
    enable_parallel_processing: bool = True
    max_workers: int = 4

    # Feature enablement flags
    enable_alpha_dna: bool = True
    enable_meta_learning: bool = True
    enable_regime_detection: bool = True
    enable_shock_resilience: bool = True
    enable_technical_screening: bool = True
    enable_meta_ensemble: bool = True


# ============================================================================
# PREDEFINED CONFIGURATIONS
# ============================================================================


def get_development_config() -> SystemConfig:
    """Get development configuration."""
    config = SystemConfig()
    config.environment = "development"
    config.log_level = "DEBUG"
    config.execution.enable_live_trading = False
    config.execution.enable_paper_trading = True
    config.execution.enable_backtesting = True

    # Relaxed parameters for development
    config.gating.min_confidence = 0.5
    config.gating.min_strength = 0.3
    config.gating.max_position_size = 0.05

    return config


def get_production_config() -> SystemConfig:
    """Get production configuration."""
    config = SystemConfig()
    config.environment = "production"
    config.log_level = "INFO"
    config.execution.enable_live_trading = True
    config.execution.enable_paper_trading = False
    config.execution.enable_backtesting = True

    # Strict parameters for production
    config.gating.min_confidence = 0.7
    config.gating.min_strength = 0.6
    config.gating.max_position_size = 0.08
    config.gating.max_portfolio_risk = 0.03

    return config


def get_backtest_config() -> SystemConfig:
    """Get backtest configuration."""
    config = SystemConfig()
    config.environment = "backtest"
    config.log_level = "INFO"
    config.execution.enable_live_trading = False
    config.execution.enable_paper_trading = False
    config.execution.enable_backtesting = True

    # Optimized for backtesting
    config.patentable_features.alpha_dna_lookback = 252
    config.technical_analysis.signal_threshold = 0.4
    config.ensemble.stacking_cv_folds = 3
    config.gating.min_confidence = 0.5

    return config


def get_research_config() -> SystemConfig:
    """Get research configuration."""
    config = SystemConfig()
    config.environment = "research"
    config.log_level = "DEBUG"
    config.execution.enable_live_trading = False
    config.execution.enable_paper_trading = True
    config.execution.enable_backtesting = True

    # Research-friendly parameters
    config.patentable_features.enable_alpha_dna = True
    config.patentable_features.enable_meta_learning = True
    config.technical_analysis.enable_patterns = True
    config.ensemble.enable_stacking = True
    config.gating.min_confidence = 0.4

    return config


# ============================================================================
# CONFIGURATION LOADING AND SAVING
# ============================================================================


def load_system_config(config_name: str = "development") -> SystemConfig:
    """Load system configuration by name."""
    config_map = {
        "development": get_development_config(),
        "production": get_production_config(),
        "backtest": get_backtest_config(),
        "research": get_research_config(),
    }

    if config_name not in config_map:
        raise ValueError(f"Unknown configuration: {config_name}")

    return config_map[config_name]


def load_config_from_file(file_path: str) -> SystemConfig:
    """Load configuration from JSON or YAML file."""
    path = Path(file_path)

    if not path.exists():
        raise FileNotFoundError(f"Configuration file not found: {file_path}")

    with open(path, "r") as f:
        if path.suffix.lower() == ".json":
            data = json.load(f)
        elif path.suffix.lower() in [".yml", ".yaml"]:
            data = yaml.safe_load(f)
        else:
            raise ValueError(f"Unsupported configuration file format: {path.suffix}")

    # Convert dict to SystemConfig
    return _dict_to_config(data)


def save_config_to_file(config: SystemConfig, file_path: str):
    """Save configuration to JSON or YAML file."""
    path = Path(file_path)

    # Convert config to dict
    data = _config_to_dict(config)

    with open(path, "w") as f:
        if path.suffix.lower() == ".json":
            json.dump(data, f, indent=2)
        elif path.suffix.lower() in [".yml", ".yaml"]:
            yaml.dump(data, f, default_flow_style=False)
        else:
            raise ValueError(f"Unsupported configuration file format: {path.suffix}")


def _config_to_dict(config: SystemConfig) -> Dict[str, Any]:
    """Convert SystemConfig to dictionary."""
    return {
        "patentable_features": {
            "enable_alpha_dna": config.patentable_features.enable_alpha_dna,
            "enable_meta_learning": config.patentable_features.enable_meta_learning,
            "enable_regime_detection": config.patentable_features.enable_regime_detection,
            "enable_shock_resilience": config.patentable_features.enable_shock_resilience,
            "alpha_dna_lookback": config.patentable_features.alpha_dna_lookback,
            "alpha_dna_threshold": config.patentable_features.alpha_dna_threshold,
            "meta_learning_window": config.patentable_features.meta_learning_window,
            "meta_learning_confidence": config.patentable_features.meta_learning_confidence,
            "regime_lookback": config.patentable_features.regime_lookback,
            "regime_threshold": config.patentable_features.regime_threshold,
            "shock_window": config.patentable_features.shock_window,
            "shock_threshold": config.patentable_features.shock_threshold,
        },
        "technical_analysis": {
            "enable_screening": config.technical_analysis.enable_screening,
            "enable_indicators": config.technical_analysis.enable_indicators,
            "enable_patterns": config.technical_analysis.enable_patterns,
            "min_price": config.technical_analysis.min_price,
            "max_price": config.technical_analysis.max_price,
            "min_volume": config.technical_analysis.min_volume,
            "rsi_period": config.technical_analysis.rsi_period,
            "macd_fast": config.technical_analysis.macd_fast,
            "macd_slow": config.technical_analysis.macd_slow,
            "signal_threshold": config.technical_analysis.signal_threshold,
        },
        "ensemble": {
            "enable_meta_ensemble": config.ensemble.enable_meta_ensemble,
            "enable_stacking": config.ensemble.enable_stacking,
            "enable_blending": config.ensemble.enable_blending,
            "meta_temperature": config.ensemble.meta_temperature,
            "meta_min_weight": config.ensemble.meta_min_weight,
            "meta_max_weight": config.ensemble.meta_max_weight,
            "stacking_cv_folds": config.ensemble.stacking_cv_folds,
            "stacking_meta_learner": config.ensemble.stacking_meta_learner,
        },
        "gating": {
            "enable_risk_gating": config.gating.enable_risk_gating,
            "enable_position_sizing": config.gating.enable_position_sizing,
            "enable_trade_filtering": config.gating.enable_trade_filtering,
            "max_position_size": config.gating.max_position_size,
            "max_portfolio_risk": config.gating.max_portfolio_risk,
            "min_confidence": config.gating.min_confidence,
            "min_strength": config.gating.min_strength,
            "min_expected_return": config.gating.min_expected_return,
        },
        "execution": {
            "enable_live_trading": config.execution.enable_live_trading,
            "enable_paper_trading": config.execution.enable_paper_trading,
            "enable_backtesting": config.execution.enable_backtesting,
            "order_type": config.execution.order_type,
            "slippage": config.execution.slippage,
            "commission": config.execution.commission,
            "max_order_size": config.execution.max_order_size,
        },
        "system": {
            "system_name": config.system_name,
            "version": config.version,
            "environment": config.environment,
            "log_level": config.log_level,
            "data_frequency": config.data_frequency,
            "data_lookback": config.data_lookback,
            "enable_caching": config.enable_caching,
            "enable_parallel_processing": config.enable_parallel_processing,
            "max_workers": config.max_workers,
        },
    }


def _dict_to_config(data: Dict[str, Any]) -> SystemConfig:
    """Convert dictionary to SystemConfig."""
    config = SystemConfig()

    # Patentable features
    if "patentable_features" in data:
        pf_data = data["patentable_features"]
        config.patentable_features.enable_alpha_dna = pf_data.get("enable_alpha_dna", True)
        config.patentable_features.enable_meta_learning = pf_data.get("enable_meta_learning", True)
        config.patentable_features.enable_regime_detection = pf_data.get(
            "enable_regime_detection", True
        )
        config.patentable_features.enable_shock_resilience = pf_data.get(
            "enable_shock_resilience", True
        )
        config.patentable_features.alpha_dna_lookback = pf_data.get("alpha_dna_lookback", 252)
        config.patentable_features.alpha_dna_threshold = pf_data.get("alpha_dna_threshold", 0.1)
        config.patentable_features.meta_learning_window = pf_data.get("meta_learning_window", 60)
        config.patentable_features.meta_learning_confidence = pf_data.get(
            "meta_learning_confidence", 0.7
        )
        config.patentable_features.regime_lookback = pf_data.get("regime_lookback", 120)
        config.patentable_features.regime_threshold = pf_data.get("regime_threshold", 0.6)
        config.patentable_features.shock_window = pf_data.get("shock_window", 30)
        config.patentable_features.shock_threshold = pf_data.get("shock_threshold", 0.8)

    # Technical analysis
    if "technical_analysis" in data:
        ta_data = data["technical_analysis"]
        config.technical_analysis.enable_screening = ta_data.get("enable_screening", True)
        config.technical_analysis.enable_indicators = ta_data.get("enable_indicators", True)
        config.technical_analysis.enable_patterns = ta_data.get("enable_patterns", True)
        config.technical_analysis.min_price = ta_data.get("min_price", 1.0)
        config.technical_analysis.max_price = ta_data.get("max_price", 10000.0)
        config.technical_analysis.min_volume = ta_data.get("min_volume", 100000)
        config.technical_analysis.rsi_period = ta_data.get("rsi_period", 14)
        config.technical_analysis.macd_fast = ta_data.get("macd_fast", 12)
        config.technical_analysis.macd_slow = ta_data.get("macd_slow", 26)
        config.technical_analysis.signal_threshold = ta_data.get("signal_threshold", 0.5)

    # Ensemble
    if "ensemble" in data:
        ens_data = data["ensemble"]
        config.ensemble.enable_meta_ensemble = ens_data.get("enable_meta_ensemble", True)
        config.ensemble.enable_stacking = ens_data.get("enable_stacking", True)
        config.ensemble.enable_blending = ens_data.get("enable_blending", True)
        config.ensemble.meta_temperature = ens_data.get("meta_temperature", 2.0)
        config.ensemble.meta_min_weight = ens_data.get("meta_min_weight", 0.0)
        config.ensemble.meta_max_weight = ens_data.get("meta_max_weight", 0.35)
        config.ensemble.stacking_cv_folds = ens_data.get("stacking_cv_folds", 5)
        config.ensemble.stacking_meta_learner = ens_data.get("stacking_meta_learner", "ridge")

    # Gating
    if "gating" in data:
        gate_data = data["gating"]
        config.gating.enable_risk_gating = gate_data.get("enable_risk_gating", True)
        config.gating.enable_position_sizing = gate_data.get("enable_position_sizing", True)
        config.gating.enable_trade_filtering = gate_data.get("enable_trade_filtering", True)
        config.gating.max_position_size = gate_data.get("max_position_size", 0.1)
        config.gating.max_portfolio_risk = gate_data.get("max_portfolio_risk", 0.05)
        config.gating.min_confidence = gate_data.get("min_confidence", 0.6)
        config.gating.min_strength = gate_data.get("min_strength", 0.5)
        config.gating.min_expected_return = gate_data.get("min_expected_return", 0.02)

    # Execution
    if "execution" in data:
        exec_data = data["execution"]
        config.execution.enable_live_trading = exec_data.get("enable_live_trading", False)
        config.execution.enable_paper_trading = exec_data.get("enable_paper_trading", True)
        config.execution.enable_backtesting = exec_data.get("enable_backtesting", True)
        config.execution.order_type = exec_data.get("order_type", "market")
        config.execution.slippage = exec_data.get("slippage", 0.001)
        config.execution.commission = exec_data.get("commission", 0.0005)
        config.execution.max_order_size = exec_data.get("max_order_size", 0.2)

    # System
    if "system" in data:
        sys_data = data["system"]
        config.system_name = sys_data.get("system_name", "UnifiedTradingSystem")
        config.version = sys_data.get("version", "1.0.0")
        config.environment = sys_data.get("environment", "development")
        config.log_level = sys_data.get("log_level", "INFO")
        config.data_frequency = sys_data.get("data_frequency", "daily")
        config.data_lookback = sys_data.get("data_lookback", 252)
        config.enable_caching = sys_data.get("enable_caching", True)
        config.enable_parallel_processing = sys_data.get("enable_parallel_processing", True)
        config.max_workers = sys_data.get("max_workers", 4)

    return config


# ============================================================================
# CONFIGURATION VALIDATION
# ============================================================================


def validate_config(config: SystemConfig) -> List[str]:
    """Validate configuration and return list of issues."""
    issues = []

    # Validate patentable features
    if config.patentable_features.alpha_dna_lookback < 30:
        issues.append("Alpha DNA lookback should be at least 30 days")

    if (
        config.patentable_features.meta_learning_confidence < 0.0
        or config.patentable_features.meta_learning_confidence > 1.0
    ):
        issues.append("Meta learning confidence must be between 0.0 and 1.0")

    # Validate technical analysis
    if config.technical_analysis.min_price >= config.technical_analysis.max_price:
        issues.append("Minimum price must be less than maximum price")

    if config.technical_analysis.rsi_period < 2:
        issues.append("RSI period must be at least 2")

    # Validate ensemble
    if config.ensemble.meta_temperature <= 0:
        issues.append("Meta ensemble temperature must be positive")

    if config.ensemble.meta_min_weight < 0 or config.ensemble.meta_min_weight > 1:
        issues.append("Meta ensemble minimum weight must be between 0 and 1")

    if config.ensemble.meta_max_weight < config.ensemble.meta_min_weight:
        issues.append("Meta ensemble maximum weight must be greater than minimum weight")

    # Validate gating
    if config.gating.max_position_size <= 0 or config.gating.max_position_size > 1:
        issues.append("Maximum position size must be between 0 and 1")

    if config.gating.max_portfolio_risk <= 0 or config.gating.max_portfolio_risk > 1:
        issues.append("Maximum portfolio risk must be between 0 and 1")

    if config.gating.min_confidence < 0 or config.gating.min_confidence > 1:
        issues.append("Minimum confidence must be between 0 and 1")

    # Validate execution
    if config.execution.slippage < 0:
        issues.append("Slippage must be non-negative")

    if config.execution.commission < 0:
        issues.append("Commission must be non-negative")

    if config.execution.max_order_size <= 0 or config.execution.max_order_size > 1:
        issues.append("Maximum order size must be between 0 and 1")

    return issues


# ============================================================================
# MAIN INTERFACE
# ============================================================================


def main():
    """Main interface for configuration management."""
    import argparse

    parser = argparse.ArgumentParser(description="Unified Trading System Configuration")
    parser.add_argument("--create", type=str, help="Create configuration file")
    parser.add_argument("--validate", type=str, help="Validate configuration file")
    parser.add_argument("--convert", type=str, help="Convert configuration format")

    args = parser.parse_args()

    if args.create:
        config = load_system_config(args.create)
        save_config_to_file(config, f"{args.create}_config.json")
        print(f"Created configuration file: {args.create}_config.json")

    elif args.validate:
        config = load_config_from_file(args.validate)
        issues = validate_config(config)
        if issues:
            print("Configuration validation issues:")
            for issue in issues:
                print(f"  - {issue}")
        else:
            print("Configuration is valid")

    elif args.convert:
        config = load_config_from_file(args.convert)
        base_name = Path(args.convert).stem
        save_config_to_file(config, f"{base_name}_converted.json")
        print(f"Converted configuration file: {base_name}_converted.json")

    else:
        print("Available configurations:")
        print("  - development")
        print("  - production")
        print("  - backtest")
        print("  - research")


# ============================================================================
# EXPORTS AND ALIASES
# ============================================================================

# Main class aliases for easier importing
TradingConfig = SystemConfig

# Export main classes
__all__ = [
    "SystemConfig",
    "TradingConfig",
    "PatentableFeaturesConfig",
    "TechnicalAnalysisConfig",
    "EnsembleConfig",
    "GatingConfig",
    "ExecutionConfig",
]

if __name__ == "__main__":
    main()
