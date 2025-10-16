#!/usr/bin/env python3
"""
Real-time EV Guardrail - Halts trading when edge flips
Compute expected value from calibrated probabilities and current costs.
Down-risk when EV < 0.
"""

import numpy as np
import pandas as pd
from typing import Tuple, Dict, Any
import warnings
warnings.filterwarnings('ignore')

def ev_now(p: np.ndarray, exp_abs_pnl: np.ndarray, cost_bps: float) -> np.ndarray:
    """
    Calculate expected value for each trade
    
    Args:
        p: Calibrated win probability (0..1)
        exp_abs_pnl: Per-trade absolute PnL forecast (fraction)
        cost_bps: Transaction costs in basis points
        
    Returns:
        Array of expected values
    """
    return (2*p - 1) * exp_abs_pnl - cost_bps/1e4

def ev_guard(scores_df: pd.DataFrame, 
             p_col: str = "p_hat", 
             pnl_col: str = "exp_abs_pnl", 
             cost_bps: float = 5, 
             quorum: float = 0.6) -> Tuple[bool, float, float]:
    """
    EV guardrail check - returns OK status and EV statistics
    
    Args:
        scores_df: DataFrame with prediction scores
        p_col: Column name for calibrated probabilities
        pnl_col: Column name for expected absolute PnL
        cost_bps: Transaction costs in basis points
        quorum: Fraction of trades that must have positive EV
        
    Returns:
        Tuple of (ok_status, mean_ev, median_ev)
    """
    if len(scores_df) == 0:
        return False, 0.0, 0.0
    
    # Calculate EV for each potential trade
    ev = ev_now(
        scores_df[p_col].values, 
        scores_df[pnl_col].values, 
        cost_bps
    )
    
    # Check if enough trades have positive EV
    positive_ev_fraction = (ev > 0).mean()
    ok = positive_ev_fraction >= quorum
    
    return bool(ok), float(np.mean(ev)), float(np.median(ev))

def risk_adjustment_recommendation(mean_ev: float, 
                                 median_ev: float, 
                                 current_risk: float = 1.0) -> Dict[str, Any]:
    """
    Recommend risk adjustment based on EV metrics
    
    Args:
        mean_ev: Mean expected value
        median_ev: Median expected value
        current_risk: Current risk scaling factor
        
    Returns:
        Dictionary with risk adjustment recommendations
    """
    if mean_ev <= 0 and median_ev <= 0:
        # Both negative - major risk reduction
        new_risk = current_risk * 0.25
        action = "MAJOR_REDUCTION"
        reason = "Both mean and median EV negative"
    elif mean_ev <= 0 or median_ev <= 0:
        # One negative - moderate risk reduction
        new_risk = current_risk * 0.5
        action = "MODERATE_REDUCTION"
        reason = "Either mean or median EV negative"
    elif mean_ev < 0.001 or median_ev < 0.001:
        # Very low positive EV - minor risk reduction
        new_risk = current_risk * 0.75
        action = "MINOR_REDUCTION"
        reason = "Very low positive EV"
    else:
        # Healthy EV - maintain or increase risk
        new_risk = min(current_risk * 1.1, 1.0)
        action = "MAINTAIN_OR_INCREASE"
        reason = "Healthy positive EV"
    
    return {
        "current_risk": current_risk,
        "recommended_risk": new_risk,
        "action": action,
        "reason": reason,
        "risk_change": new_risk / current_risk - 1
    }

def threshold_adjustment_recommendation(mean_ev: float, 
                                      median_ev: float,
                                      current_threshold: float = 0.55) -> Dict[str, Any]:
    """
    Recommend threshold adjustment based on EV metrics
    
    Args:
        mean_ev: Mean expected value
        median_ev: Median expected value
        current_threshold: Current confidence threshold
        
    Returns:
        Dictionary with threshold adjustment recommendations
    """
    if mean_ev <= 0:
        # Raise threshold significantly
        new_threshold = min(current_threshold + 0.1, 0.8)
        action = "RAISE_THRESHOLD"
        reason = "Negative mean EV"
    elif median_ev <= 0:
        # Raise threshold moderately
        new_threshold = min(current_threshold + 0.05, 0.75)
        action = "MODERATE_RAISE"
        reason = "Negative median EV"
    elif mean_ev < 0.001:
        # Raise threshold slightly
        new_threshold = min(current_threshold + 0.02, 0.7)
        action = "SLIGHT_RAISE"
        reason = "Low positive EV"
    else:
        # Maintain or lower threshold
        new_threshold = max(current_threshold - 0.01, 0.45)
        action = "MAINTAIN_OR_LOWER"
        reason = "Healthy EV"
    
    return {
        "current_threshold": current_threshold,
        "recommended_threshold": new_threshold,
        "action": action,
        "reason": reason,
        "threshold_change": new_threshold - current_threshold
    }

def run_ev_guardrail(scores_df: pd.DataFrame,
                    cost_bps: float = 5,
                    quorum: float = 0.6,
                    current_risk: float = 1.0,
                    current_threshold: float = 0.55) -> Dict[str, Any]:
    """
    Run complete EV guardrail check with recommendations
    
    Args:
        scores_df: DataFrame with prediction scores
        cost_bps: Transaction costs in basis points
        quorum: Fraction of trades that must have positive EV
        current_risk: Current risk scaling factor
        current_threshold: Current confidence threshold
        
    Returns:
        Dictionary with guardrail results and recommendations
    """
    # Run EV guard
    ok_status, mean_ev, median_ev = ev_guard(
        scores_df, 
        cost_bps=cost_bps, 
        quorum=quorum
    )
    
    # Get recommendations
    risk_rec = risk_adjustment_recommendation(mean_ev, median_ev, current_risk)
    threshold_rec = threshold_adjustment_recommendation(mean_ev, median_ev, current_threshold)
    
    # Calculate additional metrics
    if len(scores_df) > 0:
        positive_ev_count = (ev_now(
            scores_df.get("p_hat", pd.Series([0.5]*len(scores_df))).values,
            scores_df.get("exp_abs_pnl", pd.Series([0.01]*len(scores_df))).values,
            cost_bps
        ) > 0).sum()
        
        quorum_met = positive_ev_count / len(scores_df) >= quorum
    else:
        positive_ev_count = 0
        quorum_met = False
    
    result = {
        "timestamp": pd.Timestamp.now().isoformat(),
        "ev_guard_status": {
            "ok": ok_status,
            "mean_ev": mean_ev,
            "median_ev": median_ev,
            "quorum_required": quorum,
            "quorum_met": quorum_met,
            "positive_ev_count": int(positive_ev_count),
            "total_signals": len(scores_df)
        },
        "risk_adjustment": risk_rec,
        "threshold_adjustment": threshold_rec,
        "overall_recommendation": "PROCEED" if ok_status else "HALT_OR_REDUCE_RISK"
    }
    
    return result

def demo_ev_guard():
    """Demonstrate EV guardrail functionality"""
    print("=== Real-time EV Guardrail Demo ===")
    
    # Generate sample prediction data
    np.random.seed(42)
    n_signals = 100
    
    # Scenario 1: Healthy EV
    print("\nScenario 1: Healthy EV")
    scores_healthy = pd.DataFrame({
        'p_hat': np.random.beta(3, 2, n_signals),  # Skewed toward higher probabilities
        'exp_abs_pnl': np.random.lognormal(-3, 0.5, n_signals)  # Small PnL expectations
    })
    
    result = run_ev_guardrail(scores_healthy, cost_bps=5, quorum=0.6)
    print(f"Status: {result['ev_guard_status']['ok']}")
    print(f"Mean EV: {result['ev_guard_status']['mean_ev']:.6f}")
    print(f"Median EV: {result['ev_guard_status']['median_ev']:.6f}")
    print(f"Recommendation: {result['overall_recommendation']}")
    print(f"Risk adjustment: {result['risk_adjustment']['action']}")
    
    # Scenario 2: Poor EV
    print("\nScenario 2: Poor EV")
    scores_poor = pd.DataFrame({
        'p_hat': np.random.beta(2, 3, n_signals),  # Skewed toward lower probabilities
        'exp_abs_pnl': np.random.lognormal(-4, 0.3, n_signals)  # Very small PnL expectations
    })
    
    result = run_ev_guardrail(scores_poor, cost_bps=8, quorum=0.6)
    print(f"Status: {result['ev_guard_status']['ok']}")
    print(f"Mean EV: {result['ev_guard_status']['mean_ev']:.6f}")
    print(f"Median EV: {result['ev_guard_status']['median_ev']:.6f}")
    print(f"Recommendation: {result['overall_recommendation']}")
    print(f"Risk adjustment: {result['risk_adjustment']['action']}")
    print(f"Threshold adjustment: {result['threshold_adjustment']['action']}")
    
    print("\nEV guardrail implementation complete!")
    print("Wire this ahead of order generation; if ok == False, auto-reduce risk and raise thresholds.")

if __name__ == "__main__":
    demo_ev_guard()




