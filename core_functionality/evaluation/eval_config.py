"""
Unified evaluation configuration extending existing backtest config.

This module provides evaluation-specific parameters while reusing
the existing BacktestConfig infrastructure.
"""

from dataclasses import dataclass, field
from typing import List, Literal, Optional
from core_functionality.backtest_config import BacktestConfig

RecType = Literal["BUY", "HOLD", "AVOID"]

@dataclass
class BreakoutParams:
    """Parameters for breakout detection and scoring."""
    lookback_high: int = 20
    lookback_low: int = 20
    eps_bps: float = 10.0
    vol_roll: int = 20
    vol_lo: float = 0.75
    vol_hi: float = 1.30
    vol_k: float = 3.0
    min_hit_score: float = 0.95
    min_hit_score_long: float = 0.80
    allow_any_breakout: bool = False
    price_col: str = "close"
    vol_col: str = "volume"

@dataclass
class EvalParams:
    """Parameters for evaluation logic and thresholds."""
    horizons: List[int] = field(default_factory=lambda: [1, 2, 3, 5])
    min_hold_upside_frac: float = 0.25  # extra upside needed in NEUTRAL
    cost_bps: float = 5.0  # per side transaction cost
    use_excess_vs_benchmark: bool = True
    benchmark_symbol: str = "NIFTY_50"

@dataclass
class RegimeParams:
    """Parameters for regime detection and handling."""
    use_breadth: bool = True
    freeze_at_signal: bool = True
    min_strength_threshold: float = 0.5  # threshold for lean-bull/lean-bear

@dataclass
class NoiseBandParams:
    """Parameters for dynamic noise band calculation."""
    floor_bps: float = 50.0
    cap_bps: float = 250.0
    k_atr: float = 0.35
    k_stdev: float = 1.0
    atr_period: int = 14

@dataclass
class LiquidityGateCfg:
    """Parameters for liquidity quality gate."""
    min_volume: float = 100000
    min_price: float = 10.0
    max_atr_pct: float = 0.15

@dataclass
class BreakoutGateCfg:
    """Parameters for breakout quality gate."""
    min_score: float = 0.95
    volume_threshold: float = 1.2
    debug_allow_near: bool = False
    near_pct: float = 0.01  # within 1% of ref high when debug

@dataclass
class RegimeGateCfg:
    """Parameters for regime quality gate."""
    min_strength_threshold: float = 0.5

@dataclass
class EvaluationConfig:
    """Complete configuration for evaluation system."""
    breakout: BreakoutParams = field(default_factory=BreakoutParams)
    eval: EvalParams = field(default_factory=EvalParams)
    regime: RegimeParams = field(default_factory=RegimeParams)
    noise_band: NoiseBandParams = field(default_factory=NoiseBandParams)
    debug_mode: bool = False  # Enable debug mode for selftest
    
    # ---- Backward-compatibility shims for quality gates ----
    @property
    def liquidity(self) -> LiquidityGateCfg:
        """Backward-compatibility property for liquidity gate config."""
        return LiquidityGateCfg()
    
    @property
    def breakout_gate(self) -> BreakoutGateCfg:
        """Backward-compatibility property for breakout gate config."""
        return BreakoutGateCfg(min_score=self.breakout.min_hit_score)
    
    @property
    def regime_gate(self) -> RegimeGateCfg:
        """Backward-compatibility property for regime gate config."""
        return RegimeGateCfg(min_strength_threshold=self.regime.min_strength_threshold)

def parse_horizons(horizons_str: str) -> List[int]:
    """Parse horizons string like '1,2,5' into list of integers."""
    try:
        return [int(h.strip()) for h in horizons_str.split(',')]
    except ValueError:
        return [1, 2, 3, 5]  # default

def create_eval_config_from_args(args) -> EvaluationConfig:
    """Create EvaluationConfig from command line arguments."""
    return EvaluationConfig(
        breakout=BreakoutParams(
            lookback_high=getattr(args, 'breakout_lookback_high', 20),
            lookback_low=getattr(args, 'breakout_lookback_low', 20),
            eps_bps=getattr(args, 'breakout_eps_bps', 10.0),
            vol_roll=getattr(args, 'breakout_vol_roll', 20),
            vol_lo=getattr(args, 'breakout_vol_lo', 0.75),
            vol_hi=getattr(args, 'breakout_vol_hi', 1.30),
            vol_k=getattr(args, 'breakout_vol_k', 3.0),
            min_hit_score=getattr(args, 'breakout_min_score', 0.90),  # Lowered from 0.95 to 0.90 for higher pass rate
            min_hit_score_long=getattr(args, 'breakout_min_score_long', 0.80),
            allow_any_breakout=getattr(args, 'eval_allow_any_breakout', False)
        ),
        eval=EvalParams(
            horizons=parse_horizons(getattr(args, 'horizons', '1,2,3,5')),
            min_hold_upside_frac=getattr(args, 'min_hold_upside_frac', 0.25),
            cost_bps=getattr(args, 'cost_bps', 5.0),
            use_excess_vs_benchmark=not getattr(args, 'no_benchmark', False),
            benchmark_symbol=getattr(args, 'benchmark_symbol', 'NIFTY_50')
        ),
        regime=RegimeParams(
            use_breadth=getattr(args, 'use_breadth', True),
            freeze_at_signal=getattr(args, 'freeze_regime', True),
            min_strength_threshold=getattr(args, 'min_strength_threshold', 0.5)
        ),
        noise_band=NoiseBandParams(
            floor_bps=getattr(args, 'noise_floor_bps', 50.0),
            cap_bps=getattr(args, 'noise_cap_bps', 250.0),
            k_atr=getattr(args, 'noise_k_atr', 0.35),
            k_stdev=getattr(args, 'noise_k_stdev', 1.0),
            atr_period=getattr(args, 'noise_atr_period', 14)
        ),
        debug_mode=getattr(args, 'command', '') == 'selftest'  # Enable debug mode for selftest
    )
