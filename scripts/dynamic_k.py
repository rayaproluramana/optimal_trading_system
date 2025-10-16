#!/usr/bin/env python3
"""
Dynamic K Selection by Expected Value - Choose K that maximizes EV net of costs
Optimize the number of top signals to trade based on expected value calculation.
"""

import numpy as np
import pandas as pd
from typing import Dict, Any, Tuple, Optional
import warnings
warnings.filterwarnings('ignore')

def choose_topk_by_ev(df: pd.DataFrame, 
                     p_col: str = "p_hat", 
                     exp_abs_pnl_col: str = "exp_abs_pnl", 
                     cost_bps: float = 5, 
                     k_min: int = 5, 
                     k_max: int = 60) -> Tuple[int, pd.DataFrame]:
    """
    Choose optimal K that maximizes expected value net of costs
    
    Args:
        df: DataFrame with predictions and expected PnL
        p_col: Column name for calibrated probabilities
        exp_abs_pnl_col: Column name for expected absolute PnL
        cost_bps: Transaction costs in basis points
        k_min: Minimum number of signals to consider
        k_max: Maximum number of signals to consider
        
    Returns:
        Tuple of (optimal_k, dataframe_with_selection)
    """
    
    if len(df) == 0:
        return 0, df.copy()
    
    # Sort by probability (descending)
    g = df.sort_values(p_col, ascending=False).reset_index(drop=True)
    
    # Extract arrays
    p = g[p_col].values
    m = g[exp_abs_pnl_col].values
    
    # EV per candidate = (2p-1)*|PnL| - cost
    ev_each = (2*p - 1)*m - cost_bps/1e4
    
    # Cumulative EV
    cume = np.cumsum(ev_each)
    
    # Candidate K values
    ks = np.arange(1, len(g)+1)
    
    # Apply constraints
    mask = (ks >= k_min) & (ks <= min(k_max, len(g)))
    
    if not mask.any():
        return k_min, g.assign(sel=0)
    
    # Find optimal K
    k_star = int(ks[mask][np.argmax(cume[mask])])
    
    # Mark selection
    g = g.copy()
    g["sel"] = 0
    g.loc[:k_star-1, "sel"] = 1
    
    return k_star, g

def dynamic_k_analysis(df: pd.DataFrame,
                      p_col: str = "p_hat",
                      exp_abs_pnl_col: str = "exp_abs_pnl",
                      cost_bps: float = 5,
                      k_min: int = 5,
                      k_max: int = 60) -> Dict[str, Any]:
    """
    Comprehensive dynamic K analysis
    
    Args:
        df: DataFrame with predictions
        p_col: Probability column name
        exp_abs_pnl_col: Expected PnL column name
        cost_bps: Transaction costs
        k_min: Minimum K
        k_max: Maximum K
        
    Returns:
        Analysis results
    """
    
    if len(df) == 0:
        return {"error": "Empty dataframe"}
    
    # Find optimal K
    k_star, df_selected = choose_topk_by_ev(df, p_col, exp_abs_pnl_col, cost_bps, k_min, k_max)
    
    # Calculate metrics
    selected_df = df_selected[df_selected["sel"] == 1]
    
    if len(selected_df) == 0:
        return {"error": "No signals selected"}
    
    # EV metrics
    ev_per_signal = (2*selected_df[p_col] - 1) * selected_df[exp_abs_pnl_col] - cost_bps/1e4
    total_ev = ev_per_signal.sum()
    avg_ev_per_signal = ev_per_signal.mean()
    
    # Selection metrics
    selection_rate = len(selected_df) / len(df)
    avg_probability = selected_df[p_col].mean()
    avg_expected_pnl = selected_df[exp_abs_pnl_col].mean()
    
    # Compare with static K
    static_k = min(k_max, len(df))
    static_selected = df_selected.iloc[:static_k]
    static_ev = ((2*static_selected[p_col] - 1) * static_selected[exp_abs_pnl_col] - cost_bps/1e4).sum()
    
    # Improvement
    ev_improvement = total_ev - static_ev
    improvement_pct = (ev_improvement / abs(static_ev)) * 100 if static_ev != 0 else 0
    
    return {
        "optimal_k": k_star,
        "total_ev": float(total_ev),
        "avg_ev_per_signal": float(avg_ev_per_signal),
        "selection_rate": float(selection_rate),
        "avg_probability": float(avg_probability),
        "avg_expected_pnl": float(avg_expected_pnl),
        "static_k_ev": float(static_ev),
        "ev_improvement": float(ev_improvement),
        "improvement_pct": float(improvement_pct),
        "cost_bps": cost_bps,
        "k_constraints": {"min": k_min, "max": k_max}
    }

def rolling_dynamic_k(df: pd.DataFrame,
                     date_col: str = "date",
                     p_col: str = "p_hat",
                     exp_abs_pnl_col: str = "exp_abs_pnl",
                     cost_bps: float = 5,
                     k_min: int = 5,
                     k_max: int = 60) -> pd.DataFrame:
    """
    Rolling dynamic K analysis over time
    
    Args:
        df: DataFrame with date and prediction data
        date_col: Date column name
        p_col: Probability column name
        exp_abs_pnl_col: Expected PnL column name
        cost_bps: Transaction costs
        k_min: Minimum K
        k_max: Maximum K
        
    Returns:
        DataFrame with rolling K analysis
    """
    
    results = []
    
    for date, group in df.groupby(date_col):
        analysis = dynamic_k_analysis(group, p_col, exp_abs_pnl_col, cost_bps, k_min, k_max)
        
        if "error" not in analysis:
            results.append({
                "date": date,
                "optimal_k": analysis["optimal_k"],
                "total_ev": analysis["total_ev"],
                "selection_rate": analysis["selection_rate"],
                "avg_probability": analysis["avg_probability"],
                "ev_improvement": analysis["ev_improvement"]
            })
    
    return pd.DataFrame(results).set_index("date")

def generate_dynamic_k_report(analysis: Dict[str, Any]) -> str:
    """
    Generate human-readable dynamic K report
    
    Args:
        analysis: Results from dynamic_k_analysis
        
    Returns:
        Formatted report string
    """
    
    if "error" in analysis:
        return f"Error: {analysis['error']}"
    
    report = f"""
# Dynamic K Selection Report

## Optimal Selection
- Optimal K: {analysis['optimal_k']}
- Selection Rate: {analysis['selection_rate']:.1%}
- Total EV: {analysis['total_ev']:.6f}

## Signal Quality
- Average Probability: {analysis['avg_probability']:.3f}
- Average Expected PnL: {analysis['avg_expected_pnl']:.6f}
- Average EV per Signal: {analysis['avg_ev_per_signal']:.6f}

## Performance vs Static
- Static K EV: {analysis['static_k_ev']:.6f}
- EV Improvement: {analysis['ev_improvement']:.6f}
- Improvement %: {analysis['improvement_pct']:.1f}%

## Configuration
- Cost (bps): {analysis['cost_bps']}
- K Range: {analysis['k_constraints']['min']}-{analysis['k_constraints']['max']}
"""
    
    return report

def demo_dynamic_k():
    """Demonstrate dynamic K selection"""
    print("=== Dynamic K Selection Demo ===")
    
    # Generate sample data
    np.random.seed(42)
    n_signals = 100
    
    # Generate predictions with varying quality
    probabilities = np.random.beta(2, 3, n_signals)  # Skewed toward lower probabilities
    expected_pnl = np.random.lognormal(-3, 0.5, n_signals)  # Small expected PnL
    
    # Add some high-quality signals
    probabilities[:10] = np.random.beta(3, 2, 10)  # Higher probability signals
    expected_pnl[:10] = np.random.lognormal(-2.5, 0.3, 10)  # Higher expected PnL
    
    df = pd.DataFrame({
        'signal_id': range(n_signals),
        'p_hat': probabilities,
        'exp_abs_pnl': expected_pnl
    })
    
    print(f"Generated {len(df)} signals")
    print(f"Probability range: {df['p_hat'].min():.3f} - {df['p_hat'].max():.3f}")
    print(f"Expected PnL range: {df['exp_abs_pnl'].min():.6f} - {df['exp_abs_pnl'].max():.6f}")
    
    # Run dynamic K analysis
    analysis = dynamic_k_analysis(df, cost_bps=5, k_min=5, k_max=60)
    
    if "error" in analysis:
        print(f"Error: {analysis['error']}")
        return
    
    print(f"\nDynamic K Results:")
    print(f"  Optimal K: {analysis['optimal_k']}")
    print(f"  Total EV: {analysis['total_ev']:.6f}")
    print(f"  Selection Rate: {analysis['selection_rate']:.1%}")
    print(f"  EV Improvement: {analysis['ev_improvement']:.6f} ({analysis['improvement_pct']:.1f}%)")
    
    # Generate report
    report = generate_dynamic_k_report(analysis)
    print(f"\nReport Generated:")
    print(report)
    
    print("Dynamic K selection ready! ✓")

if __name__ == "__main__":
    demo_dynamic_k()




