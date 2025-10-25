# core/config.py
from dataclasses import dataclass
from typing import Optional
import yaml

@dataclass
class BacktestConfig:
    # execution & costs
    commission_bps: float = 30.0          # "fees/commissions" baseline
    adv_impact_k: float = 40.0            # impact intensity
    adv_impact_alpha: float = 1.3
    adv_impact_ref: float = 0.10          # ref participation (10%)
    impact_cap_bps: float = 80.0
    rebalance_epsilon_bps: float = 50.0
    min_hold_days: int = 5
    adv_cap: float = 0.10                 # 10% per-name cap

    # portfolio sizing
    top_k: int = 9
    name_cap: float = 0.10
    gross_cap: float = 0.60
    vol_target_annual: float = 0.13
    max_scale_up: float = 0.35
    max_scale_down: float = 0.20
    damping: float = 0.10

    # guardrails (parity mode)
    max_gap_atr: float = 0.60
    vol_band_low: float = 0.09
    vol_band_high: float = 0.17
    ir20d_debounce: bool = True

def load_config(path: str) -> BacktestConfig:
    """Load configuration from YAML file"""
    with open(path, "r", encoding="utf-8") as f:
        raw = yaml.safe_load(f) or {}
    
    # Extract only the fields that exist in BacktestConfig
    config_dict = {}
    for key, value in raw.items():
        if hasattr(BacktestConfig, key):
            config_dict[key] = value
    
    return BacktestConfig(**config_dict)

def impact_bps(participation: float, k: float = 40.0, alpha: float = 1.3, p_ref: float = 0.10, cap: float = 80.0) -> float:
    """Calculate ADV-aware impact cost in basis points"""
    if participation <= 0:
        return 0.0
    raw = k * (participation / p_ref) ** alpha
    return min(raw, cap)

def roundtrip_cost_bps(notional: float, adv_value: float, commission_bps: float, 
                      k: float, alpha: float, p_ref: float, cap: float) -> float:
    """Calculate total round-trip cost including commission and impact"""
    participation = 0.0 if adv_value <= 0 else notional / adv_value
    impact_cost = impact_bps(participation, k, alpha, p_ref, cap)
    return commission_bps + impact_cost

def apply_adv_cap(weight: float, price: float, shares_outstanding_adv_value: float, 
                 adv_cap: float, portfolio_nav: float) -> float:
    """Apply ADV cap to prevent excessive participation"""
    if shares_outstanding_adv_value <= 0:
        return 0.0
    max_weight = adv_cap * shares_outstanding_adv_value / portfolio_nav
    return min(weight, max_weight)


