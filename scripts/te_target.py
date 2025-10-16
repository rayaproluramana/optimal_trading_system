#!/usr/bin/env python3
"""
Active Tracking Error (TE) Targeter - Simple, robust TE control
Scale portfolio weights to maintain target tracking error.
"""

import numpy as np
import pandas as pd
from typing import Dict, Any, Optional, Tuple
import warnings
warnings.filterwarnings('ignore')

def scale_to_te(active_returns: pd.Series, te_target_ann: float, ann: int = 252) -> float:
    """
    Calculate scaling factor to achieve target tracking error
    
    Args:
        active_returns: Daily active returns (post-beta hedge)
        te_target_ann: Target annualized tracking error
        ann: Annualization factor
        
    Returns:
        Scaling factor to multiply portfolio weights
    """
    te_now = active_returns.std(ddof=1) * (ann ** 0.5)
    if te_now <= 1e-9:
        return 1.0
    return float(te_target_ann / te_now)

def calculate_active_returns(portfolio_returns: pd.Series, 
                            benchmark_returns: pd.Series,
                            beta: float = 0.0) -> pd.Series:
    """
    Calculate active returns after beta hedge
    
    Args:
        portfolio_returns: Portfolio daily returns
        benchmark_returns: Benchmark daily returns
        beta: Beta hedge ratio (0 = no hedge)
        
    Returns:
        Active returns series
    """
    return portfolio_returns - beta * benchmark_returns

def te_targeting_analysis(portfolio_returns: pd.Series,
                         benchmark_returns: pd.Series,
                         te_target_ann: float = 0.15,
                         beta: float = 0.0,
                         ann: int = 252) -> Dict[str, Any]:
    """
    Comprehensive TE targeting analysis
    
    Args:
        portfolio_returns: Portfolio daily returns
        benchmark_returns: Benchmark daily returns
        te_target_ann: Target annualized tracking error
        beta: Beta hedge ratio
        ann: Annualization factor
        
    Returns:
        TE analysis results
    """
    
    # Calculate active returns
    active_returns = calculate_active_returns(portfolio_returns, benchmark_returns, beta)
    
    # Current TE
    te_current = active_returns.std(ddof=1) * (ann ** 0.5)
    
    # Scaling factor
    scale_factor = scale_to_te(active_returns, te_target_ann, ann)
    
    # Adjusted active returns
    active_returns_scaled = active_returns * scale_factor
    te_adjusted = active_returns_scaled.std(ddof=1) * (ann ** 0.5)
    
    # Performance impact
    alpha_current = active_returns.mean() * ann
    alpha_adjusted = active_returns_scaled.mean() * ann
    
    # Risk metrics
    sharpe_current = alpha_current / te_current if te_current > 0 else 0
    sharpe_adjusted = alpha_adjusted / te_adjusted if te_adjusted > 0 else 0
    
    return {
        "current_te": te_current,
        "target_te": te_target_ann,
        "scale_factor": scale_factor,
        "adjusted_te": te_adjusted,
        "alpha_current": alpha_current,
        "alpha_adjusted": alpha_adjusted,
        "alpha_impact": alpha_adjusted - alpha_current,
        "sharpe_current": sharpe_current,
        "sharpe_adjusted": sharpe_adjusted,
        "te_reduction": te_current - te_adjusted,
        "recommendation": "scale_down" if scale_factor < 1.0 else "scale_up"
    }

def demo_te_targeting():
    """Demonstrate TE targeting functionality"""
    print("=== Active TE Targeting Demo ===")
    
    # Generate sample data
    np.random.seed(42)
    n_days = 252
    
    # Portfolio returns (higher volatility)
    portfolio_returns = pd.Series(
        np.random.normal(0.0008, 0.025, n_days),  # 2.5% daily vol
        index=pd.date_range('2023-01-01', periods=n_days)
    )
    
    # Benchmark returns (lower volatility)
    benchmark_returns = pd.Series(
        np.random.normal(0.0005, 0.015, n_days),  # 1.5% daily vol
        index=pd.date_range('2023-01-01', periods=n_days)
    )
    
    print(f"Generated sample data: {n_days} days")
    print(f"Portfolio vol: {portfolio_returns.std() * (252**0.5):.1%}")
    print(f"Benchmark vol: {benchmark_returns.std() * (252**0.5):.1%}")
    
    # Run TE targeting analysis
    analysis = te_targeting_analysis(
        portfolio_returns, 
        benchmark_returns, 
        te_target_ann=0.15,  # 15% target TE
        beta=0.0
    )
    
    print(f"\nTE Targeting Results:")
    print(f"  Current TE: {analysis['current_te']:.2%}")
    print(f"  Target TE: {analysis['target_te']:.2%}")
    print(f"  Scale Factor: {analysis['scale_factor']:.3f}")
    print(f"  Adjusted TE: {analysis['adjusted_te']:.2%}")
    print(f"  Alpha Impact: {analysis['alpha_impact']:.2%}")
    print(f"  Sharpe Impact: {analysis['sharpe_adjusted'] - analysis['sharpe_current']:.2f}")
    
    print("TE targeting ready! ")

if __name__ == "__main__":
    demo_te_targeting()
