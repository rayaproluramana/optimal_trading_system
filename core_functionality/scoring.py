"""
Regime-Aware Scoring System

Cross-sectional normalization and regime-based scoring adjustments for stable,
conservative recommendations across different market conditions.
"""

import numpy as np
import pandas as pd


def cross_sectional_scale(raw_scores: list[float]) -> list[float]:
    """
    Min-max to [0,100]; stable even when range is tight.
    
    Args:
        raw_scores: List of raw composite scores
        
    Returns:
        List of scaled scores [0, 100]
    """
    s = pd.Series(raw_scores, dtype=float)
    mn, mx = s.min(), s.max()
    if np.isfinite(mn) and np.isfinite(mx) and mx > mn:
        return ((s - mn) / (mx - mn) * 100.0).tolist()
    # degenerate: all equal -> center at 50
    return [50.0] * len(s)


def regime_multiplier(regime: str) -> float:
    """
    Get regime-based multiplier for scoring.
    
    Args:
        regime: Market regime ("bull", "neutral", "bear")
        
    Returns:
        Multiplier for regime-based adjustment
    """
    return {"bull": 1.00, "neutral": 0.85, "bear": 0.70}.get(regime.lower(), 0.85)


def regime_aware_scores(raw_scores: list[float], regime: str) -> list[float]:
    """
    Apply cross-sectional scaling and regime multiplier.
    
    Args:
        raw_scores: List of raw composite scores
        regime: Market regime
        
    Returns:
        List of regime-adjusted scores
    """
    base = cross_sectional_scale(raw_scores)
    mult = regime_multiplier(regime)
    return [x * mult for x in base]


def recommendation(score: float, regime: str, risk_flag: str = None) -> str:
    """
    Generate recommendation based on score, regime, and risk.
    
    Args:
        score: Regime-adjusted score
        regime: Market regime
        risk_flag: Risk level flag
        
    Returns:
        Recommendation: "BUY", "HOLD", "SELL", or "AVOID"
    """
    # Adjusted thresholds based on actual score distribution (48-58 range)
    thresholds = {"bull": 55, "neutral": 52, "bear": 54}
    thr = thresholds.get(regime.lower(), 52)
    
    # Strong buy signals (top performers)
    if score >= thr and risk_flag != "HIGH":
        return "BUY"
    
    # Moderate buy/hold signals (middle performers)
    if score >= 50:
        return "HOLD"
    
    # Sell signals for poor performers (bottom 20% of range)
    if score <= 49:
        return "SELL"
    
    # Avoid for very poor performers
    return "AVOID"


def risk_level(score: float, regime: str) -> str:
    """
    Determine risk level based on score and regime.
    
    Args:
        score: Regime-adjusted score
        regime: Market regime
        
    Returns:
        Risk level: "LOW", "MEDIUM", or "HIGH"
    """
    if regime.lower() == "bear":
        return "HIGH"
    
    if score >= 60:
        return "LOW"
    elif score >= 40:
        return "MEDIUM"
    else:
        return "HIGH"


def regime_adjust(base: float, regime: str) -> float:
    """
    Adjust base score based on market regime.
    
    Args:
        base: Base score
        regime: Market regime ('bull', 'neutral', 'bear')
        
    Returns:
        Adjusted score
    """
    # Tune as you like; neutral should not kill the signal.
    weights = {"bull": 1.00, "neutral": 0.75, "bear": 0.50}
    w = weights.get(regime.lower(), 0.75)
    return max(0.0, round(base * w, 1))


def classify_recommendation(score: float, regime: str, risk_flag: str = None) -> str:
    """
    Classify recommendation based on adjusted score and regime.
    
    Args:
        score: Adjusted score
        regime: Market regime
        risk_flag: Risk level flag
        
    Returns:
        Recommendation string
    """
    # Adjusted thresholds based on actual score distribution (48-58 range)
    thr = {"bull": 55, "neutral": 52, "bear": 54}[regime.lower()]
    
    # Strong buy signals (top performers)
    if score >= thr and risk_flag != "HIGH":
        return "BUY"
    
    # Moderate buy/hold signals (middle performers)
    if score >= 50:
        return "HOLD"
    
    # Sell signals for poor performers (bottom 20% of range)
    if score <= 49:
        return "SELL"
    
    # Avoid for very poor performers
    return "AVOID"
