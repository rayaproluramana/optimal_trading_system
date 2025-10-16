#!/usr/bin/env python3
"""
Turnover-aware, Capacity-aware Weight Optimization
Advanced portfolio optimization with turnover constraints and capacity limits
"""

import cvxpy as cp
import numpy as np
import pandas as pd
from typing import Optional, Dict, Any
import warnings
warnings.filterwarnings('ignore')

def optimize_weights(alpha: np.ndarray,
                    cov: np.ndarray,
                    w_prev: Optional[np.ndarray] = None,
                    lam_var: float = 5.0,
                    lam_turn: float = 1.0,
                    max_pos: float = 0.05,
                    sector: Optional[np.ndarray] = None,
                    sector_cap: float = 0.20,
                    adv: Optional[np.ndarray] = None,
                    notional_cap_pctadv: float = 0.10,
                    budget: float = 1.0) -> np.ndarray:
    """
    Optimize portfolio weights with turnover and capacity constraints
    
    Args:
        alpha: Expected returns (n,)
        cov: Covariance matrix (n,n)
        w_prev: Previous weights (n,) for turnover calculation
        lam_var: Risk aversion parameter
        lam_turn: Turnover aversion parameter
        max_pos: Maximum position size
        sector: Sector labels (n,)
        sector_cap: Maximum sector weight
        adv: Average daily volume (n,)
        notional_cap_pctadv: Maximum notional as % of ADV
        budget: Total budget constraint
        
    Returns:
        Optimized weights (n,)
    """
    n = len(alpha)
    w = cp.Variable(n)
    
    # Previous weights (default to zero if not provided)
    if w_prev is None:
        w_prev = np.zeros(n)
    else:
        w_prev = np.array(w_prev)
    
    # Objective: maximize expected return - risk penalty - turnover penalty
    expected_return = alpha @ w
    risk_penalty = lam_var * cp.quad_form(w, cov)
    turnover_penalty = lam_turn * cp.norm1(w - w_prev)
    
    objective = cp.Maximize(expected_return - risk_penalty - turnover_penalty)
    
    # Constraints
    constraints = [
        w >= 0,  # Long-only
        cp.sum(w) == budget,  # Budget constraint
        w <= max_pos  # Position size constraint
    ]
    
    # Sector constraints
    if sector is not None:
        unique_sectors = np.unique(sector)
        for s in unique_sectors:
            sector_mask = (sector == s)
            constraints.append(cp.sum(w[sector_mask]) <= sector_cap)
    
    # ADV constraints
    if adv is not None:
        adv_normalized = adv / (adv.sum() + 1e-9)
        constraints.append(w <= notional_cap_pctadv * adv_normalized)
    
    # Solve optimization problem
    problem = cp.Problem(objective, constraints)
    
    try:
        problem.solve(solver=cp.OSQP, verbose=False)
        if problem.status == cp.OPTIMAL:
            return np.clip(w.value, 0, None)
        else:
            print(f"Optimization failed with status: {problem.status}")
            return np.zeros(n)
    except Exception as e:
        print(f"Optimization error: {e}")
        return np.zeros(n)

def calculate_turnover(w_new: np.ndarray, w_old: np.ndarray) -> float:
    """
    Calculate portfolio turnover
    
    Args:
        w_new: New weights
        w_old: Old weights
        
    Returns:
        Turnover as fraction of portfolio
    """
    return np.sum(np.abs(w_new - w_old)) / 2

def calculate_capacity_utilization(w: np.ndarray, adv: np.ndarray) -> Dict[str, float]:
    """
    Calculate capacity utilization metrics
    
    Args:
        w: Portfolio weights
        adv: Average daily volume
        
    Returns:
        Dictionary with capacity metrics
    """
    notional = w * adv.sum()  # Approximate notional
    adv_participation = notional / adv
    
    return {
        "max_adv_participation": np.max(adv_participation),
        "mean_adv_participation": np.mean(adv_participation),
        "total_notional": np.sum(notional),
        "capacity_constrained_positions": np.sum(adv_participation > 0.1)
    }

def optimize_with_iterative_refinement(alpha: np.ndarray,
                                     cov: np.ndarray,
                                     w_prev: Optional[np.ndarray] = None,
                                     max_iterations: int = 3,
                                     **kwargs) -> Dict[str, Any]:
    """
    Optimize weights with iterative refinement
    
    Args:
        alpha: Expected returns
        cov: Covariance matrix
        w_prev: Previous weights
        max_iterations: Maximum refinement iterations
        **kwargs: Additional optimization parameters
        
    Returns:
        Dictionary with optimization results
    """
    results = {
        "weights": None,
        "turnover": 0.0,
        "capacity_metrics": {},
        "iterations": 0,
        "converged": False
    }
    
    w_current = w_prev.copy() if w_prev is not None else np.zeros(len(alpha))
    
    for iteration in range(max_iterations):
        # Optimize weights
        w_new = optimize_weights(alpha, cov, w_current, **kwargs)
        
        # Calculate turnover
        turnover = calculate_turnover(w_new, w_current)
        
        # Check convergence
        if np.allclose(w_new, w_current, atol=1e-6):
            results["converged"] = True
            break
        
        w_current = w_new
        results["iterations"] = iteration + 1
    
    results["weights"] = w_current
    results["turnover"] = calculate_turnover(w_current, w_prev) if w_prev is not None else 0.0
    
    # Calculate capacity metrics if ADV provided
    if "adv" in kwargs and kwargs["adv"] is not None:
        results["capacity_metrics"] = calculate_capacity_utilization(w_current, kwargs["adv"])
    
    return results

def demo_optimization():
    """Demonstrate turnover-aware optimization"""
    print("=== Turnover-Aware Optimization Demo ===")
    
    # Generate synthetic data
    np.random.seed(42)
    n_assets = 20
    
    # Expected returns
    alpha = np.random.normal(0.001, 0.005, n_assets)
    
    # Covariance matrix
    corr = np.random.uniform(0.1, 0.4, (n_assets, n_assets))
    corr = (corr + corr.T) / 2  # Make symmetric
    np.fill_diagonal(corr, 1.0)
    
    vol = np.random.uniform(0.15, 0.35, n_assets)
    cov = np.outer(vol, vol) * corr
    
    # Previous weights
    w_prev = np.random.dirichlet(np.ones(n_assets))
    
    # Sector labels
    sectors = np.random.choice(['Tech', 'Finance', 'Healthcare', 'Energy'], n_assets)
    
    # ADV data
    adv = np.random.uniform(1e6, 1e8, n_assets)
    
    print(f"Assets: {n_assets}")
    print(f"Previous portfolio turnover: {calculate_turnover(w_prev, np.zeros(n_assets)):.3f}")
    
    # Optimize with different turnover penalties
    turnover_penalties = [0.0, 0.5, 1.0, 2.0]
    
    print("\n=== Optimization Results ===")
    print("Turnover Penalty | Turnover | Max Position | Sector Constraint")
    print("-" * 65)
    
    for lam_turn in turnover_penalties:
        result = optimize_with_iterative_refinement(
            alpha, cov, w_prev,
            lam_turn=lam_turn,
            max_pos=0.05,
            sector=sectors,
            sector_cap=0.25,
            adv=adv,
            notional_cap_pctadv=0.15
        )
        
        w_opt = result["weights"]
        turnover = result["turnover"]
        max_pos = np.max(w_opt)
        
        # Check sector constraints
        sector_violations = 0
        for sector in np.unique(sectors):
            sector_weight = np.sum(w_opt[sectors == sector])
            if sector_weight > 0.25:
                sector_violations += 1
        
        print(f"{lam_turn:15.1f} | {turnover:8.3f} | {max_pos:12.3f} | {sector_violations:15d}")
    
    # Capacity analysis
    print("\n=== Capacity Analysis ===")
    final_result = optimize_with_iterative_refinement(
        alpha, cov, w_prev,
        lam_turn=1.0,
        max_pos=0.05,
        sector=sectors,
        sector_cap=0.25,
        adv=adv,
        notional_cap_pctadv=0.15
    )
    
    capacity_metrics = final_result["capacity_metrics"]
    print(f"Max ADV Participation: {capacity_metrics['max_adv_participation']:.3f}")
    print(f"Mean ADV Participation: {capacity_metrics['mean_adv_participation']:.3f}")
    print(f"Total Notional: ${capacity_metrics['total_notional']:,.0f}")
    print(f"Capacity Constrained Positions: {capacity_metrics['capacity_constrained_positions']}")

if __name__ == "__main__":
    demo_optimization()




