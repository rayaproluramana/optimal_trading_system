#!/usr/bin/env python3
"""
Factor Neutrality Switch - Reduce unintended factor exposures
Hedge portfolio weights against factor exposures using optimization.
"""

import numpy as np
import pandas as pd
from typing import Dict, Any, Optional, Tuple, List
import warnings
warnings.filterwarnings('ignore')

def hedge_weights_simple(w: np.ndarray, X: np.ndarray) -> np.ndarray:
    """
    Simple factor hedging without optimization solver
    
    Args:
        w: Base weights (n,)
        X: Exposures matrix (n x k) [market, SMB, HML, MOM...]
        
    Returns:
        Hedged weights
    """
    if X.shape[1] == 0:
        return w
    
    # Simple orthogonalization approach
    # Project weights onto orthogonal complement of factor space
    
    # Calculate factor exposures
    factor_exposures = X.T @ w
    
    # Calculate hedging weights
    hedge_weights = X @ factor_exposures
    
    # Apply hedge
    hedged_w = w - hedge_weights
    
    # Ensure non-negative and normalized
    hedged_w = np.maximum(hedged_w, 0)
    if hedged_w.sum() > 0:
        hedged_w = hedged_w / hedged_w.sum() * w.sum()
    
    return hedged_w

def hedge_weights_cvxpy(w: np.ndarray, X: np.ndarray) -> np.ndarray:
    """
    Factor hedging using CVXPY optimization (if available)
    
    Args:
        w: Base weights (n,)
        X: Exposures matrix (n x k)
        
    Returns:
        Hedged weights
    """
    try:
        import cvxpy as cp
        
        n = len(w)
        k = X.shape[1]
        
        # Variables
        v = cp.Variable(n)
        
        # Objective: minimize ||w - v||_2
        objective = cp.Minimize(cp.norm(w - v))
        
        # Constraints
        constraints = [
            X.T @ v == 0,  # Factor neutrality
            v >= 0,        # Non-negative weights
            cp.sum(v) == cp.sum(w)  # Preserve total weight
        ]
        
        # Solve
        problem = cp.Problem(objective, constraints)
        problem.solve(solver=cp.OSQP)
        
        if problem.status == "optimal":
            return np.array(v.value)
        else:
            print(f"CVXPY optimization failed: {problem.status}")
            return hedge_weights_simple(w, X)
            
    except ImportError:
        print("CVXPY not available, using simple hedging")
        return hedge_weights_simple(w, X)

def hedge_weights(w: np.ndarray, X: np.ndarray, method: str = "auto") -> np.ndarray:
    """
    Factor hedging with method selection
    
    Args:
        w: Base weights (n,)
        X: Exposures matrix (n x k)
        method: "auto", "simple", or "cvxpy"
        
    Returns:
        Hedged weights
    """
    if method == "cvxpy":
        return hedge_weights_cvxpy(w, X)
    elif method == "simple":
        return hedge_weights_simple(w, X)
    else:  # auto
        try:
            import cvxpy
            return hedge_weights_cvxpy(w, X)
        except ImportError:
            return hedge_weights_simple(w, X)

def factor_exposure_analysis(weights: np.ndarray, 
                           exposures: np.ndarray,
                           factor_names: List[str]) -> Dict[str, Any]:
    """
    Analyze factor exposures before and after hedging
    
    Args:
        weights: Portfolio weights
        exposures: Factor exposure matrix (n x k)
        factor_names: Names of factors
        
    Returns:
        Factor exposure analysis
    """
    
    # Calculate current exposures
    current_exposures = exposures.T @ weights
    
    # Hedge weights
    hedged_weights = hedge_weights(weights, exposures)
    
    # Calculate hedged exposures
    hedged_exposures = exposures.T @ hedged_weights
    
    # Calculate changes
    exposure_changes = hedged_exposures - current_exposures
    
    # Create analysis
    analysis = {
        "factor_names": factor_names,
        "current_exposures": dict(zip(factor_names, current_exposures)),
        "hedged_exposures": dict(zip(factor_names, hedged_exposures)),
        "exposure_changes": dict(zip(factor_names, exposure_changes)),
        "total_exposure_reduction": np.sum(np.abs(exposure_changes)),
        "max_exposure_change": np.max(np.abs(exposure_changes)),
        "hedging_effectiveness": 1 - np.sum(np.abs(hedged_exposures)) / np.sum(np.abs(current_exposures)) if np.sum(np.abs(current_exposures)) > 0 else 1.0
    }
    
    return analysis

def portfolio_factor_hedging(weights_df: pd.DataFrame,
                           exposures_df: pd.DataFrame,
                           factor_names: List[str],
                           method: str = "auto") -> Dict[str, Any]:
    """
    Complete portfolio factor hedging analysis
    
    Args:
        weights_df: DataFrame with portfolio weights
        exposures_df: DataFrame with factor exposures
        factor_names: List of factor names to hedge
        method: Hedging method
        
    Returns:
        Complete hedging analysis
    """
    
    # Align data
    common_symbols = set(weights_df.index) & set(exposures_df.index)
    
    if len(common_symbols) == 0:
        return {"error": "No common symbols between weights and exposures"}
    
    weights_aligned = weights_df.loc[common_symbols]
    exposures_aligned = exposures_df.loc[common_symbols, factor_names]
    
    # Convert to numpy arrays
    weights = weights_aligned.values.flatten()
    exposures = exposures_aligned.values
    
    # Run factor exposure analysis
    analysis = factor_exposure_analysis(weights, exposures, factor_names)
    
    # Calculate portfolio metrics
    original_weight_sum = weights.sum()
    hedged_weights = hedge_weights(weights, exposures, method)
    hedged_weight_sum = hedged_weights.sum()
    
    # Weight changes
    weight_changes = hedged_weights - weights
    max_weight_change = np.max(np.abs(weight_changes))
    total_weight_change = np.sum(np.abs(weight_changes))
    
    # Add portfolio metrics to analysis
    analysis.update({
        "original_weight_sum": original_weight_sum,
        "hedged_weight_sum": hedged_weight_sum,
        "max_weight_change": max_weight_change,
        "total_weight_change": total_weight_change,
        "weight_stability": 1 - total_weight_change / (2 * original_weight_sum) if original_weight_sum > 0 else 1.0,
        "hedging_method": method,
        "symbols_hedged": len(common_symbols)
    })
    
    return analysis

def generate_hedging_report(analysis: Dict[str, Any]) -> str:
    """
    Generate human-readable hedging report
    
    Args:
        analysis: Results from portfolio_factor_hedging
        
    Returns:
        Formatted report string
    """
    
    if "error" in analysis:
        return f"Error: {analysis['error']}"
    
    report = f"""
# Factor Hedging Report

## Hedging Summary
- Method: {analysis['hedging_method'].upper()}
- Symbols Hedged: {analysis['symbols_hedged']}
- Hedging Effectiveness: {analysis['hedging_effectiveness']:.1%}

## Factor Exposure Changes
"""
    
    for factor in analysis['factor_names']:
        current = analysis['current_exposures'][factor]
        hedged = analysis['hedged_exposures'][factor]
        change = analysis['exposure_changes'][factor]
        
        report += f"- {factor}: {current:.3f}  {hedged:.3f} (Δ{change:+.3f})\n"
    
    report += f"""
## Portfolio Impact
- Max Weight Change: {analysis['max_weight_change']:.3f}
- Total Weight Change: {analysis['total_weight_change']:.3f}
- Weight Stability: {analysis['weight_stability']:.1%}

## Recommendations
- {'Factor hedging successful' if analysis['hedging_effectiveness'] > 0.8 else 'Consider stronger hedging'}
- {'Portfolio stable' if analysis['weight_stability'] > 0.9 else 'Significant weight changes'}
"""
    
    return report

def demo_factor_hedging():
    """Demonstrate factor hedging functionality"""
    print("=== Factor Hedging Demo ===")
    
    # Generate sample data
    np.random.seed(42)
    n_stocks = 50
    n_factors = 4
    
    # Stock symbols
    symbols = [f"STOCK_{i:02d}" for i in range(n_stocks)]
    
    # Portfolio weights (random)
    weights = np.random.exponential(0.02, n_stocks)
    weights = weights / weights.sum()  # Normalize
    
    weights_df = pd.DataFrame({'weight': weights}, index=symbols)
    
    # Factor exposures (random)
    exposures = np.random.normal(0, 0.5, (n_stocks, n_factors))
    factor_names = ['market', 'smb', 'hml', 'mom']
    
    exposures_df = pd.DataFrame(exposures, index=symbols, columns=factor_names)
    
    print(f"Generated sample data: {n_stocks} stocks, {n_factors} factors")
    print(f"Portfolio weight sum: {weights.sum():.3f}")
    
    # Run hedging analysis
    analysis = portfolio_factor_hedging(
        weights_df, 
        exposures_df, 
        factor_names,
        method="auto"
    )
    
    if "error" in analysis:
        print(f"Error: {analysis['error']}")
        return
    
    print(f"\nFactor Hedging Results:")
    print(f"  Hedging Effectiveness: {analysis['hedging_effectiveness']:.1%}")
    print(f"  Max Weight Change: {analysis['max_weight_change']:.3f}")
    print(f"  Weight Stability: {analysis['weight_stability']:.1%}")
    
    print(f"\nFactor Exposure Changes:")
    for factor in factor_names:
        current = analysis['current_exposures'][factor]
        hedged = analysis['hedged_exposures'][factor]
        change = analysis['exposure_changes'][factor]
        print(f"  {factor}: {current:.3f}  {hedged:.3f} (Δ{change:+.3f})")
    
    # Generate report
    report = generate_hedging_report(analysis)
    print(f"\nReport Generated:")
    print(report)
    
    print("Factor hedging ready! ")

if __name__ == "__main__":
    demo_factor_hedging()
