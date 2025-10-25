#!/usr/bin/env python3
"""
Baseline Configuration - Locked Defaults
========================================

Recommended baseline defaults for the next evaluation round.
These settings have been validated through surgical fixes and diagnostics.
"""

from dataclasses import dataclass, field
from typing import Dict, Any, Optional
import logging

logger = logging.getLogger(__name__)


@dataclass
class BreakoutConfig:
    """Breakout scorer configuration - locked defaults."""
    ref_window: int = 15
    eps_atr: float = 0.10
    up_thr: float = 0.40
    vol_thr: float = 1.10
    quantile_trickle: float = 0.30
    top_k_cap: int = 5


@dataclass
class MarketTrendConfig:
    """Market/trend configuration - locked defaults."""
    enabled: bool = True
    scaler: float = 0.7
    use_index_trend: bool = True
    breadth_threshold: float = 0.60
    fallback_to_breadth: bool = True


@dataclass
class PortfolioConfig:
    """Portfolio construction configuration - locked defaults."""
    dynamic_breadth_floor: bool = True
    min_breadth: int = 1
    top_k_cap: int = 5
    min_hold_days: int = 3
    rebalance_epsilon: float = 0.004  # 40 bps
    sector_neutralization: bool = True


@dataclass
class RiskConfig:
    """Risk management configuration - locked defaults."""
    vol_target: float = 0.11  # 11% annualized
    vol_floor: float = 0.05  # 5% floor
    per_name_cap: float = 0.10  # 10%
    sector_cap: float = 0.30  # 30%
    drawdown_throttle: bool = True
    max_drawdown: float = 0.15  # 15%


@dataclass
class CostConfig:
    """Cost management configuration - locked defaults."""
    base_cost_bps: float = 7.5  # 7.5 bps on each side
    spread_cost_bps: float = 2.5  # 2.5 bps spread
    impact_model: bool = False  # Keep off for now
    adv_cap: float = 0.10  # 10% of ADV


@dataclass
class BaselineConfig:
    """Complete baseline configuration - locked defaults."""
    breakout: BreakoutConfig = field(default_factory=BreakoutConfig)
    market_trend: MarketTrendConfig = field(default_factory=MarketTrendConfig)
    portfolio: PortfolioConfig = field(default_factory=PortfolioConfig)
    risk: RiskConfig = field(default_factory=RiskConfig)
    cost: CostConfig = field(default_factory=CostConfig)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for easy integration."""
        return {
            "breakout": {
                "ref_window": self.breakout.ref_window,
                "eps_atr": self.breakout.eps_atr,
                "up_thr": self.breakout.up_thr,
                "vol_thr": self.breakout.vol_thr,
                "quantile_trickle": self.breakout.quantile_trickle,
                "top_k_cap": self.breakout.top_k_cap
            },
            "market_trend": {
                "enabled": self.market_trend.enabled,
                "scaler": self.market_trend.scaler,
                "use_index_trend": self.market_trend.use_index_trend,
                "breadth_threshold": self.market_trend.breadth_threshold,
                "fallback_to_breadth": self.market_trend.fallback_to_breadth
            },
            "portfolio": {
                "dynamic_breadth_floor": self.portfolio.dynamic_breadth_floor,
                "min_breadth": self.portfolio.min_breadth,
                "top_k_cap": self.portfolio.top_k_cap,
                "min_hold_days": self.portfolio.min_hold_days,
                "rebalance_epsilon": self.portfolio.rebalance_epsilon,
                "sector_neutralization": self.portfolio.sector_neutralization
            },
            "risk": {
                "vol_target": self.risk.vol_target,
                "vol_floor": self.risk.vol_floor,
                "per_name_cap": self.risk.per_name_cap,
                "sector_cap": self.risk.sector_cap,
                "drawdown_throttle": self.risk.drawdown_throttle,
                "max_drawdown": self.risk.max_drawdown
            },
            "cost": {
                "base_cost_bps": self.cost.base_cost_bps,
                "spread_cost_bps": self.cost.spread_cost_bps,
                "impact_model": self.cost.impact_model,
                "adv_cap": self.cost.adv_cap
            }
        }


def get_baseline_config() -> BaselineConfig:
    """
    Get the locked baseline configuration.
    
    Returns:
        BaselineConfig: Locked baseline defaults
    """
    logger.info("Loading baseline configuration - locked defaults")
    return BaselineConfig()


def validate_baseline_config(config: BaselineConfig) -> bool:
    """
    Validate baseline configuration parameters.
    
    Args:
        config: Baseline configuration to validate
        
    Returns:
        bool: True if valid, False otherwise
    """
    logger.info("Validating baseline configuration")
    
    try:
        # Validate breakout config
        assert 10 <= config.breakout.ref_window <= 25, "ref_window should be 10-25"
        assert 0.05 <= config.breakout.eps_atr <= 0.20, "eps_atr should be 0.05-0.20"
        assert 0.30 <= config.breakout.up_thr <= 0.60, "up_thr should be 0.30-0.60"
        assert 1.00 <= config.breakout.vol_thr <= 1.50, "vol_thr should be 1.00-1.50"
        assert 0.20 <= config.breakout.quantile_trickle <= 0.50, "quantile_trickle should be 0.20-0.50"
        assert 3 <= config.breakout.top_k_cap <= 10, "top_k_cap should be 3-10"
        
        # Validate market trend config
        assert 0.5 <= config.market_trend.scaler <= 1.0, "scaler should be 0.5-1.0"
        assert 0.50 <= config.market_trend.breadth_threshold <= 0.80, "breadth_threshold should be 0.50-0.80"
        
        # Validate portfolio config
        assert 1 <= config.portfolio.min_breadth <= 5, "min_breadth should be 1-5"
        assert 3 <= config.portfolio.top_k_cap <= 10, "top_k_cap should be 3-10"
        assert 1 <= config.portfolio.min_hold_days <= 7, "min_hold_days should be 1-7"
        assert 0.002 <= config.portfolio.rebalance_epsilon <= 0.010, "rebalance_epsilon should be 0.002-0.010"
        
        # Validate risk config
        assert 0.08 <= config.risk.vol_target <= 0.20, "vol_target should be 8%-20%"
        assert 0.03 <= config.risk.vol_floor <= 0.10, "vol_floor should be 3%-10%"
        assert 0.05 <= config.risk.per_name_cap <= 0.20, "per_name_cap should be 5%-20%"
        assert 0.20 <= config.risk.sector_cap <= 0.50, "sector_cap should be 20%-50%"
        assert 0.10 <= config.risk.max_drawdown <= 0.25, "max_drawdown should be 10%-25%"
        
        # Validate cost config
        assert 3.0 <= config.cost.base_cost_bps <= 15.0, "base_cost_bps should be 3-15 bps"
        assert 1.0 <= config.cost.spread_cost_bps <= 5.0, "spread_cost_bps should be 1-5 bps"
        assert 0.05 <= config.cost.adv_cap <= 0.20, "adv_cap should be 5%-20%"
        
        logger.info("Baseline configuration validation passed")
        return True
        
    except AssertionError as e:
        logger.error(f"Baseline configuration validation failed: {e}")
        return False
    except Exception as e:
        logger.error(f"Error validating baseline configuration: {e}")
        return False


if __name__ == "__main__":
    # Test the baseline configuration
    print("Testing baseline configuration...")
    
    config = get_baseline_config()
    print(f"Breakout config: ref_window={config.breakout.ref_window}, eps_atr={config.breakout.eps_atr}")
    print(f"Market trend config: scaler={config.market_trend.scaler}, breadth_threshold={config.market_trend.breadth_threshold}")
    print(f"Portfolio config: top_k_cap={config.portfolio.top_k_cap}, min_hold_days={config.portfolio.min_hold_days}")
    print(f"Risk config: vol_target={config.risk.vol_target}, per_name_cap={config.risk.per_name_cap}")
    print(f"Cost config: base_cost_bps={config.cost.base_cost_bps}, adv_cap={config.cost.adv_cap}")
    
    # Validate configuration
    is_valid = validate_baseline_config(config)
    print(f"Configuration validation: {'PASSED' if is_valid else 'FAILED'}")
    
    # Convert to dict
    config_dict = config.to_dict()
    print(f"Configuration dictionary keys: {list(config_dict.keys())}")
    
    print("Baseline configuration test completed!")
