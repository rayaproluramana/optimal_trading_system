# config/prod_config.py
# Production configuration loader with immutability

import os
from typing import Dict, Any
from dataclasses import dataclass
import logging

logger = logging.getLogger(__name__)

@dataclass(frozen=True)
class ProductionConfig:
    """Immutable production configuration."""
    
    # Mode and Versioning
    mode: str = "prod"
    engine_version: str = "1.0.0"
    feature_schema_version: str = "1.0.0"
    
    # Walk-forward Configuration
    embargo_days: int = 1
    lookback_days: int = 252
    label_horizon_days: int = 1
    
    # Trading Configuration
    top_k: int = 5
    min_universe: int = 20
    
    # Cost Configuration
    tx_cost_bps: int = 5
    slippage_bps: int = 2
    
    # Monitoring Thresholds
    placebo_abs_sharpe_max: float = 0.5
    delay_drop_min: float = 0.30
    turnover_max: float = 2.0
    model_share_max: float = 0.95
    
    # Data Quality Thresholds
    stale_data_max_days: int = 1
    min_feature_count: int = 10
    max_missing_feature_pct: float = 0.1
    
    # Exchange Configuration
    exchange_timezone: str = "UTC"
    trading_hours_start: str = "09:30"
    trading_hours_end: str = "16:00"
    
    # Risk Limits
    max_position_size: float = 0.1
    max_sector_exposure: float = 0.3
    max_turnover_daily: float = 2.0
    
    # Monitoring Configuration
    canary_traffic_pct: float = 0.05
    shadow_period_weeks: int = 2
    promotion_min_weeks: int = 4
    promotion_min_improvement: float = 0.10

def load_prod_config(env_file: str = ".prod.env") -> ProductionConfig:
    """Load production configuration from environment file."""
    logger.info("="*80)
    logger.info("LOADING PRODUCTION CONFIGURATION")
    logger.info("="*80)
    
    config_dict = {}
    
    # Load from environment file if it exists
    if os.path.exists(env_file):
        logger.info(f"Loading configuration from {env_file}")
        with open(env_file, 'r') as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith('#') and '=' in line:
                    key, value = line.split('=', 1)
                    config_dict[key.lower()] = value
        
        logger.info(f"Loaded {len(config_dict)} configuration parameters")
    else:
        logger.warning(f"Environment file {env_file} not found, using defaults")
    
    # Override with environment variables (for CI/CD)
    for key in config_dict.keys():
        env_value = os.getenv(key.upper())
        if env_value is not None:
            config_dict[key] = env_value
            logger.info(f"Overriding {key} from environment: {env_value}")
    
    # Convert types and create config
    try:
        config = ProductionConfig(
            mode=config_dict.get('mode', 'prod'),
            engine_version=config_dict.get('engine_version', '1.0.0'),
            feature_schema_version=config_dict.get('feature_schema_version', '1.0.0'),
            embargo_days=int(config_dict.get('embargo_days', '1')),
            lookback_days=int(config_dict.get('lookback_days', '252')),
            label_horizon_days=int(config_dict.get('label_horizon_days', '1')),
            top_k=int(config_dict.get('top_k', '5')),
            min_universe=int(config_dict.get('min_universe', '20')),
            tx_cost_bps=int(config_dict.get('tx_cost_bps', '5')),
            slippage_bps=int(config_dict.get('slippage_bps', '2')),
            placebo_abs_sharpe_max=float(config_dict.get('placebo_abs_sharpe_max', '0.5')),
            delay_drop_min=float(config_dict.get('delay_drop_min', '0.30')),
            turnover_max=float(config_dict.get('turnover_max', '2.0')),
            model_share_max=float(config_dict.get('model_share_max', '0.95')),
            stale_data_max_days=int(config_dict.get('stale_data_max_days', '1')),
            min_feature_count=int(config_dict.get('min_feature_count', '10')),
            max_missing_feature_pct=float(config_dict.get('max_missing_feature_pct', '0.1')),
            exchange_timezone=config_dict.get('exchange_timezone', 'UTC'),
            trading_hours_start=config_dict.get('trading_hours_start', '09:30'),
            trading_hours_end=config_dict.get('trading_hours_end', '16:00'),
            max_position_size=float(config_dict.get('max_position_size', '0.1')),
            max_sector_exposure=float(config_dict.get('max_sector_exposure', '0.3')),
            max_turnover_daily=float(config_dict.get('max_turnover_daily', '2.0')),
            canary_traffic_pct=float(config_dict.get('canary_traffic_pct', '0.05')),
            shadow_period_weeks=int(config_dict.get('shadow_period_weeks', '2')),
            promotion_min_weeks=int(config_dict.get('promotion_min_weeks', '4')),
            promotion_min_improvement=float(config_dict.get('promotion_min_improvement', '0.10'))
        )
        
        logger.info("[PASS] Production configuration loaded successfully")
        logger.info(f"  Mode: {config.mode}")
        logger.info(f"  Engine Version: {config.engine_version}")
        logger.info(f"  Feature Schema Version: {config.feature_schema_version}")
        logger.info(f"  Embargo Days: {config.embargo_days}")
        logger.info(f"  Lookback Days: {config.lookback_days}")
        
        return config
        
    except (ValueError, TypeError) as e:
        logger.error(f"[FAIL] Configuration loading failed: {e}")
        raise

def validate_prod_config(config: ProductionConfig) -> bool:
    """Validate production configuration."""
    logger.info("="*80)
    logger.info("VALIDATING PRODUCTION CONFIGURATION")
    logger.info("="*80)
    
    validation_passed = True
    
    # Check critical parameters
    if config.mode != "prod":
        logger.error(f"[FAIL] Mode must be 'prod', got '{config.mode}'")
        validation_passed = False
    
    if config.embargo_days < config.label_horizon_days:
        logger.error(f"[FAIL] Embargo days ({config.embargo_days}) < label horizon ({config.label_horizon_days})")
        validation_passed = False
    
    if config.top_k <= 0:
        logger.error(f"[FAIL] Top K must be positive, got {config.top_k}")
        validation_passed = False
    
    if config.min_universe < config.top_k:
        logger.error(f"[FAIL] Min universe ({config.min_universe}) < top K ({config.top_k})")
        validation_passed = False
    
    if config.tx_cost_bps < 0 or config.slippage_bps < 0:
        logger.error(f"[FAIL] Costs must be non-negative: tx={config.tx_cost_bps}, slippage={config.slippage_bps}")
        validation_passed = False
    
    if config.placebo_abs_sharpe_max <= 0 or config.delay_drop_min <= 0:
        logger.error(f"[FAIL] Monitoring thresholds must be positive")
        validation_passed = False
    
    if validation_passed:
        logger.info("[PASS] Production configuration validation passed")
    else:
        logger.error("[FAIL] Production configuration validation failed")
    
    return validation_passed

def main():
    """Test production configuration loading."""
    try:
        config = load_prod_config()
        validation_passed = validate_prod_config(config)
        
        print("\n" + "="*80)
        print("PRODUCTION CONFIGURATION TEST")
        print("="*80)
        print(f"Configuration loaded: {config is not None}")
        print(f"Validation passed: {validation_passed}")
        print(f"Mode: {config.mode}")
        print(f"Engine Version: {config.engine_version}")
        
    except Exception as e:
        print(f"Configuration test failed: {e}")

if __name__ == "__main__":
    main()

