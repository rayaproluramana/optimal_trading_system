# config/loader.py
from dataclasses import dataclass
from typing import Optional, Dict, Any
import yaml, hashlib, json
import logging

logger = logging.getLogger(__name__)

@dataclass(frozen=True)
class SampleSizePolicy:
    min_equity_days: int = 20
    min_trades_total: int = 100
    min_days_with_trades: int = 10

@dataclass(frozen=True)
class BacktestConfig:
    start_date: str
    end_date: str
    horizon: str = "3d"
    base_bps: int = 42
    p_low: float = 0.01
    p_high: float = 0.99
    nw_lag: Optional[int] = None
    k_top: int = 0
    sample_size_policy: SampleSizePolicy = SampleSizePolicy()
    # ... add all tunables you use

    @property
    def hash(self) -> str:
        payload = json.dumps(self.__dict__, sort_keys=True)
        return hashlib.sha1(payload.encode()).hexdigest()[:10]

def load_config(path="config/trading_config.yaml") -> BacktestConfig:
    """Load configuration from YAML file with proper sample size policy handling"""
    with open(path, "r") as f:
        cfg = yaml.safe_load(f) or {}
    
    # Handle sample size policy
    sample_policy_cfg = cfg.get("sample_size_policy", {})
    sample_policy = SampleSizePolicy(**sample_policy_cfg)
    
    # Remove sample_size_policy from main config to avoid duplication
    cfg.pop("sample_size_policy", None)
    cfg["sample_size_policy"] = sample_policy
    
    # Log sample policy for visibility
    logger.info(
        f"[SAMPLE_POLICY] days>={sample_policy.min_equity_days}, "
        f"trades>={sample_policy.min_trades_total}, "
        f"active_days>={sample_policy.min_days_with_trades}"
    )
    
    conf = BacktestConfig(**cfg)
    logger.info(f"[CONFIG] Loaded config (hash={conf.hash})")
    return conf
