"""
Unified hit/miss decision logic for BUY/HOLD/AVOID recommendations.

This module consolidates all the asymmetric evaluation logic we've developed
and provides a single source of truth for recommendation evaluation.
"""

import numpy as np
import logging
from typing import Tuple, Literal
from core_functionality.evaluation.eval_config import RecType
from core_functionality.evaluation.soft_volume import horizon_noise_band
from core_functionality.market_regime import MarketRegimeDetector

logger = logging.getLogger(__name__)

def judge_recommendation(ret_h: float, atr_pct: float, horizon: int, 
                        rec_type: RecType, regime_name: str, regime_strength: float,
                        breakout_up_score: float = 0.0, breakout_dn_score: float = 0.0,
                        min_hit_score: float = 0.95, min_hit_score_long: float = 0.80,
                        min_hold_upside_frac: float = 0.25,
                        allow_any_breakout: bool = False) -> Tuple[bool, str]:
    """
    Judge whether a recommendation is a HIT or MISS based on asymmetric rules.
    
    Args:
        ret_h: Realized return over horizon (decimal, e.g. 0.0547 for +5.47%)
        atr_pct: ATR as percentage
        horizon: Horizon in days
        rec_type: Recommendation type ("BUY", "HOLD", "AVOID")
        regime_name: Market regime ("BULL", "BEAR", "NEUTRAL")
        regime_strength: Regime strength (0.0 to 1.0)
        breakout_up_score: Upside breakout score
        breakout_dn_score: Downside breakdown score
        min_hit_score: Minimum hit score for short horizons
        min_hit_score_long: Minimum hit score for long horizons
        min_hold_upside_frac: Minimum upside fraction for HOLD in lean-bull regimes
        allow_any_breakout: Whether any breakout counts as HIT regardless of rec_type
    
    Returns:
        Tuple of (is_hit: bool, reason: str)
    """
    # Sanity checks
    if horizon == 1 and abs(ret_h) > 0.20:
        logger.warning(f"[SANITY] T+{horizon} ret={ret_h:.4%} looks suspicious (splits/scaling?).")
    
    if 1.0 < ret_h < 100.0:
        logger.warning(f"[SANITY] ret={ret_h:.4%} looks like percent; dividing by 100")
        ret_h /= 100.0
    
    # Determine minimum hit score based on horizon
    min_score = min_hit_score if horizon <= 2 else min_hit_score_long
    
    # Check for breakout triggers first
    breakout_hit, breakout_reason = check_breakout_triggers(
        rec_type, breakout_up_score, breakout_dn_score, min_score, allow_any_breakout
    )
    
    if breakout_hit:
        return True, breakout_reason
    
    # Fall back to return-based evaluation
    return evaluate_by_return(ret_h, atr_pct, horizon, rec_type, regime_name, 
                             regime_strength, min_hold_upside_frac)

def check_breakout_triggers(rec_type: RecType, breakout_up_score: float, 
                           breakout_dn_score: float, min_score: float,
                           allow_any_breakout: bool) -> Tuple[bool, str]:
    """Check if breakout/breakdown triggers are met."""
    
    if allow_any_breakout:
        # Any upside breakout counts as HIT regardless of rec_type
        if breakout_up_score >= min_score:
            return True, f"ANY_BREAKOUT_UP(score={breakout_up_score:.3f})"
    
    # Directional breakout logic
    if rec_type in ("BUY", "HOLD"):
        if breakout_up_score >= min_score:
            return True, f"BREAKOUT_UP(score={breakout_up_score:.3f})"
    
    if rec_type == "AVOID":
        if breakout_dn_score >= min_score:
            return True, f"BREAKDOWN_DN(score={breakout_dn_score:.3f})"
    
    return False, ""

def evaluate_by_return(ret_h: float, atr_pct: float, horizon: int,
                      rec_type: RecType, regime_name: str, regime_strength: float,
                      min_hold_upside_frac: float) -> Tuple[bool, str]:
    """Evaluate recommendation based on return and noise bands."""
    
    band = horizon_noise_band(atr_pct, horizon)
    
    if rec_type == "BUY":
        return evaluate_buy(ret_h, band)
    elif rec_type == "HOLD":
        return evaluate_hold(ret_h, band, horizon, regime_name, regime_strength, 
                            min_hold_upside_frac)
    elif rec_type == "AVOID":
        return evaluate_avoid(ret_h, band)
    else:
        return False, f"UNKNOWN_REC_TYPE({rec_type})"

def fmt_bps(x: float) -> str:
    """Format decimal as basis points."""
    return f"{x*1e4:.1f}bps"

def evaluate_buy(ret_h: float, band: float) -> Tuple[bool, str]:
    """Evaluate BUY recommendation."""
    # BUY should have positive returns above minimum threshold
    min_upside = 0.5 * band  # Minimum 50% of noise band
    hit = ret_h >= min_upside
    
    if hit:
        reason = f"BUY_hit: ret={ret_h:.4%} >= min_up={min_upside:.4%} ({fmt_bps(ret_h)} >= {fmt_bps(min_upside)})"
    else:
        reason = f"BUY_miss: ret={ret_h:.4%} < min_up={min_upside:.4%} ({fmt_bps(ret_h)} < {fmt_bps(min_upside)})"
    
    return hit, reason

def evaluate_hold(ret_h: float, band: float, horizon: int, regime_name: str, 
                 regime_strength: float, min_hold_upside_frac: float) -> Tuple[bool, str]:
    """Evaluate HOLD recommendation with asymmetric logic."""
    
    rs = max(0.0, min(1.0, float(regime_strength)))
    
    # Lean-bull regimes (BULL or NEUTRAL with sufficient strength)
    if regime_name == "BULL" or (regime_name == "NEUTRAL" and rs >= 0.5):
        min_upside = min_hold_upside_frac * band
        hit = ret_h >= min_upside
        reason = f"HOLD_hit: ret={ret_h:.4%} >= min_up={min_upside:.4%} ({fmt_bps(ret_h)} >= {fmt_bps(min_upside)})" if hit else f"HOLD_miss: ret={ret_h:.4%} < min_up={min_upside:.4%} ({fmt_bps(ret_h)} < {fmt_bps(min_upside)})"
    
    # Lean-bear regimes (BEAR or NEUTRAL with low strength)
    elif regime_name == "BEAR" or (regime_name == "NEUTRAL" and rs <= 0.3):
        hit = ret_h <= band
        reason = f"HOLD_hit: ret={ret_h:.4%} <= band={band:.4%} ({fmt_bps(ret_h)} <= {fmt_bps(band)})" if hit else f"HOLD_miss: ret={ret_h:.4%} > band={band:.4%} ({fmt_bps(ret_h)} > {fmt_bps(band)})"
    
    # Truly neutral: symmetric with minimum threshold
    else:
        min_threshold = 0.1 * band
        hit = abs(ret_h) >= min_threshold and abs(ret_h) <= band
        reason = f"HOLD_hit: |ret|={abs(ret_h):.4%} in range [{min_threshold:.4%}, {band:.4%}] ({fmt_bps(abs(ret_h))} in [{fmt_bps(min_threshold)}, {fmt_bps(band)}])" if hit else f"HOLD_miss: |ret|={abs(ret_h):.4%} outside range [{min_threshold:.4%}, {band:.4%}] ({fmt_bps(abs(ret_h))} outside [{fmt_bps(min_threshold)}, {fmt_bps(band)}])"
    
    return hit, reason

def evaluate_avoid(ret_h: float, band: float) -> Tuple[bool, str]:
    """Evaluate AVOID recommendation."""
    
    if ret_h <= -band:
        # Significant downside - AVOID was correct
        hit = True
        reason = f"AVOID_hit: ret={ret_h:.4%} <= -band={-band:.4%} ({fmt_bps(ret_h)} <= {fmt_bps(-band)})"
    elif ret_h >= band * 2.0:
        # Strong upside invalidates AVOID
        hit = False
        reason = f"AVOID_miss: ret={ret_h:.4%} >= 2*band={2*band:.4%} ({fmt_bps(ret_h)} >= {fmt_bps(2*band)})"
    else:
        # Within noise band - AVOID was neutral/correct
        hit = True
        reason = f"AVOID_hit: ret={ret_h:.4%} in range [{-band:.4%}, {2*band:.4%}] ({fmt_bps(ret_h)} in [{fmt_bps(-band)}, {fmt_bps(2*band)}])"
    
    return hit, reason

def is_lean_bull(regime_name: str, regime_strength: float, min_threshold: float = 0.5) -> bool:
    """Check if regime is lean-bull."""
    return regime_name == "BULL" or (regime_name == "NEUTRAL" and regime_strength >= min_threshold)

def is_lean_bear(regime_name: str, regime_strength: float, max_threshold: float = 0.3) -> bool:
    """Check if regime is lean-bear."""
    return regime_name == "BEAR" or (regime_name == "NEUTRAL" and regime_strength <= max_threshold)
