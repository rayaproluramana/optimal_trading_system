#!/usr/bin/env python3
"""
Regime Gating (Hard/Soft)
Gate signals based on regime probabilities to trade only when edge > 0
"""

import numpy as np
import pandas as pd
from typing import Union
import warnings
warnings.filterwarnings('ignore')

def hard_gate(scores: pd.Series, 
              regime_prob: pd.Series, 
              thr: float = 0.55) -> pd.Series:
    """
    Hard gating: zero scores when regime probability is low
    
    Args:
        scores: Signal scores
        regime_prob: Regime probability (0-1)
        thr: Threshold for gating
        
    Returns:
        Gated scores
    """
    gated = scores.copy()
    gated[regime_prob < thr] = 0.0
    return gated

def soft_gate(scores: pd.Series, 
              regime_prob: pd.Series, 
              lo: float = 0.45, 
              hi: float = 0.65) -> pd.Series:
    """
    Soft gating: smoothly scale scores between lo..hi
    
    Args:
        scores: Signal scores
        regime_prob: Regime probability (0-1)
        lo: Lower threshold for soft gating
        hi: Upper threshold for soft gating
        
    Returns:
        Soft gated scores
    """
    # Smooth scaling between lo and hi
    scale = np.clip((regime_prob - lo) / max(hi - lo, 1e-6), 0, 1)
    return scores * scale

def adaptive_gate(scores: pd.Series, 
                  regime_prob: pd.Series,
                  regime_performance: pd.Series,
                  min_performance: float = 0.0) -> pd.Series:
    """
    Adaptive gating based on regime performance
    
    Args:
        scores: Signal scores
        regime_prob: Regime probability (0-1)
        regime_performance: Historical performance in current regime
        min_performance: Minimum performance threshold
        
    Returns:
        Adaptively gated scores
    """
    # Base gating on regime probability
    base_scale = np.clip(regime_prob, 0, 1)
    
    # Adjust based on regime performance
    performance_scale = np.clip(regime_performance / max(min_performance, 1e-6), 0, 2)
    
    # Combine scales
    final_scale = base_scale * performance_scale
    return scores * final_scale

def regime_aware_gate(scores: pd.Series,
                     regime_prob: pd.Series,
                     regime_type: str = "RISK_ON",
                     gate_type: str = "soft") -> pd.Series:
    """
    Regime-aware gating with different thresholds per regime
    
    Args:
        scores: Signal scores
        regime_prob: Regime probability (0-1)
        regime_type: Type of regime ("RISK_ON", "RISK_OFF", "NEUTRAL")
        gate_type: Type of gating ("hard", "soft", "adaptive")
        
    Returns:
        Regime-aware gated scores
    """
    # Define regime-specific thresholds
    thresholds = {
        "RISK_ON": {"hard": 0.6, "soft_lo": 0.5, "soft_hi": 0.8},
        "RISK_OFF": {"hard": 0.7, "soft_lo": 0.6, "soft_hi": 0.9},
        "NEUTRAL": {"hard": 0.55, "soft_lo": 0.45, "soft_hi": 0.65}
    }
    
    if regime_type not in thresholds:
        regime_type = "NEUTRAL"
    
    thresh = thresholds[regime_type]
    
    if gate_type == "hard":
        return hard_gate(scores, regime_prob, thresh["hard"])
    elif gate_type == "soft":
        return soft_gate(scores, regime_prob, thresh["soft_lo"], thresh["soft_hi"])
    else:
        return scores  # No gating

def analyze_gating_impact(original_scores: pd.Series,
                         gated_scores: pd.Series,
                         regime_prob: pd.Series) -> pd.DataFrame:
    """
    Analyze the impact of gating on signal quality
    
    Args:
        original_scores: Original signal scores
        gated_scores: Gated signal scores
        regime_prob: Regime probabilities
        
    Returns:
        DataFrame with gating impact analysis
    """
    analysis = {
        'metric': [
            'Signal Count',
            'Signal Mean',
            'Signal Std',
            'Signal Range',
            'Regime Correlation',
            'Gating Efficiency'
        ],
        'original': [
            len(original_scores[original_scores != 0]),
            original_scores.mean(),
            original_scores.std(),
            original_scores.max() - original_scores.min(),
            original_scores.corr(regime_prob),
            1.0
        ],
        'gated': [
            len(gated_scores[gated_scores != 0]),
            gated_scores.mean(),
            gated_scores.std(),
            gated_scores.max() - gated_scores.min(),
            gated_scores.corr(regime_prob),
            len(gated_scores[gated_scores != 0]) / max(len(original_scores[original_scores != 0]), 1)
        ]
    }
    
    df = pd.DataFrame(analysis)
    df['improvement'] = df['gated'] / df['original'] - 1
    
    return df

def demo_gating():
    """Demonstrate regime gating functionality"""
    print("=== Regime Gating Demo ===")
    
    # Generate test data
    np.random.seed(42)
    n_samples = 1000
    
    # Generate regime probabilities
    regime_prob = np.random.beta(2, 2, n_samples)  # Beta distribution for probabilities
    
    # Generate signal scores
    scores = np.random.normal(0, 1, n_samples)
    
    # Create DataFrame
    df = pd.DataFrame({
        'scores': scores,
        'regime_prob': regime_prob
    })
    
    print(f"Generated {n_samples} samples")
    print(f"Regime probability range: {regime_prob.min():.3f} - {regime_prob.max():.3f}")
    print(f"Signal score range: {scores.min():.3f} - {scores.max():.3f}")
    
    # Apply different gating methods
    hard_gated = hard_gate(df['scores'], df['regime_prob'], thr=0.55)
    soft_gated = soft_gate(df['scores'], df['regime_prob'], lo=0.45, hi=0.65)
    
    print(f"\nGating Results:")
    print(f"  Original signals: {len(df[df['scores'] != 0])}")
    print(f"  Hard gated signals: {len(hard_gated[hard_gated != 0])}")
    print(f"  Soft gated signals: {len(soft_gated[soft_gated != 0])}")
    
    # Analyze gating impact
    hard_analysis = analyze_gating_impact(df['scores'], hard_gated, df['regime_prob'])
    soft_analysis = analyze_gating_impact(df['scores'], soft_gated, df['regime_prob'])
    
    print(f"\nHard Gating Impact:")
    print(hard_analysis.to_string(index=False, float_format='%.4f'))
    
    print(f"\nSoft Gating Impact:")
    print(soft_analysis.to_string(index=False, float_format='%.4f'))
    
    # Test regime-aware gating
    regime_types = ["RISK_ON", "RISK_OFF", "NEUTRAL"]
    
    print(f"\nRegime-aware Gating:")
    for regime_type in regime_types:
        regime_aware_scores = regime_aware_gate(df['scores'], df['regime_prob'], 
                                              regime_type, "soft")
        active_signals = len(regime_aware_scores[regime_aware_scores != 0])
        print(f"  {regime_type}: {active_signals} active signals")
    
    # Show sample results
    print(f"\nSample Results:")
    sample_df = df.head(10).copy()
    sample_df['hard_gated'] = hard_gated.head(10)
    sample_df['soft_gated'] = soft_gated.head(10)
    print(sample_df.to_string(index=False, float_format='%.3f'))

if __name__ == "__main__":
    demo_gating()
