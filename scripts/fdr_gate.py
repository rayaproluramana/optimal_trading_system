#!/usr/bin/env python3
"""
Benjamini-Hochberg FDR for Factor Gating - Control false discovery rate
Use FDR control to identify significant factors and gate out noise.
"""

import numpy as np
import pandas as pd
from typing import Dict, Any, Set, List, Optional
import warnings
warnings.filterwarnings('ignore')

def bh_fdr(pvals: pd.Series, q: float = 0.10) -> Set[str]:
    """
    Benjamini-Hochberg FDR control for factor gating
    
    Args:
        pvals: Series with index=factor name, values=p-value
        q: FDR control level (default 0.10 for 10% FDR)
        
    Returns:
        Set of factor names that pass FDR control
    """
    
    if len(pvals) == 0:
        return set()
    
    m = len(pvals)
    
    # Sort p-values
    order = pvals.sort_values().reset_index()
    order.columns = ["factor", "p"]
    
    # Calculate critical values
    crit = q * (np.arange(1, m+1) / m)
    
    # Find which hypotheses pass
    passed = order["p"].values <= crit
    
    # Find largest k such that p(k) <= q*k/m
    k = np.where(passed)[0].max() + 1 if passed.any() else 0
    
    # Return factors that pass
    keep = set(order["factor"].iloc[:k]) if k > 0 else set()
    
    return keep

def fdr_gate_analysis(factor_pvals: Dict[str, float], 
                     q: float = 0.10) -> Dict[str, Any]:
    """
    Comprehensive FDR gating analysis
    
    Args:
        factor_pvals: Dictionary of factor names to p-values
        q: FDR control level
        
    Returns:
        FDR analysis results
    """
    
    if not factor_pvals:
        return {"error": "No factor p-values provided"}
    
    # Convert to Series
    pvals_series = pd.Series(factor_pvals)
    
    # Apply FDR control
    significant_factors = bh_fdr(pvals_series, q)
    
    # Calculate metrics
    total_factors = len(pvals_series)
    significant_count = len(significant_factors)
    rejection_rate = significant_count / total_factors
    
    # Factor categories
    significant_pvals = pvals_series[significant_factors] if significant_factors else pd.Series(dtype=float)
    rejected_pvals = pvals_series[~pvals_series.index.isin(significant_factors)]
    
    # Summary statistics
    min_significant_pval = significant_pvals.min() if len(significant_pvals) > 0 else np.nan
    max_significant_pval = significant_pvals.max() if len(significant_pvals) > 0 else np.nan
    min_rejected_pval = rejected_pvals.min() if len(rejected_pvals) > 0 else np.nan
    max_rejected_pval = rejected_pvals.max() if len(rejected_pvals) > 0 else np.nan
    
    return {
        "fdr_level": q,
        "total_factors": total_factors,
        "significant_factors": list(significant_factors),
        "significant_count": significant_count,
        "rejection_rate": rejection_rate,
        "min_significant_pval": float(min_significant_pval) if not np.isnan(min_significant_pval) else None,
        "max_significant_pval": float(max_significant_pval) if not np.isnan(max_significant_pval) else None,
        "min_rejected_pval": float(min_rejected_pval) if not np.isnan(min_rejected_pval) else None,
        "max_rejected_pval": float(max_rejected_pval) if not np.isnan(max_rejected_pval) else None,
        "all_pvals": factor_pvals
    }

def rolling_fdr_analysis(factor_pvals_df: pd.DataFrame,
                        date_col: str = "date",
                        q: float = 0.10) -> pd.DataFrame:
    """
    Rolling FDR analysis over time
    
    Args:
        factor_pvals_df: DataFrame with date and factor p-values
        date_col: Date column name
        q: FDR control level
        
    Returns:
        DataFrame with rolling FDR results
    """
    
    results = []
    
    for date, group in factor_pvals_df.groupby(date_col):
        # Extract factor p-values for this date
        factor_cols = [col for col in group.columns if col != date_col]
        factor_pvals = group[factor_cols].iloc[0].to_dict()
        
        # Run FDR analysis
        analysis = fdr_gate_analysis(factor_pvals, q)
        
        if "error" not in analysis:
            results.append({
                "date": date,
                "significant_count": analysis["significant_count"],
                "rejection_rate": analysis["rejection_rate"],
                "significant_factors": ",".join(analysis["significant_factors"])
            })
    
    return pd.DataFrame(results).set_index("date")

def factor_gating_pipeline(factor_data: pd.DataFrame,
                          factor_names: List[str],
                          pval_col: str = "p_value",
                          q: float = 0.10) -> Dict[str, Any]:
    """
    Complete factor gating pipeline
    
    Args:
        factor_data: DataFrame with factor data and p-values
        factor_names: List of factor names to gate
        pval_col: Column name for p-values
        q: FDR control level
        
    Returns:
        Gating pipeline results
    """
    
    # Extract p-values for each factor
    factor_pvals = {}
    
    for factor in factor_names:
        if factor in factor_data.columns:
            # Use median p-value across observations
            factor_pvals[factor] = factor_data[factor].median()
        else:
            print(f"Warning: Factor {factor} not found in data")
    
    if not factor_pvals:
        return {"error": "No valid factors found"}
    
    # Run FDR analysis
    analysis = fdr_gate_analysis(factor_pvals, q)
    
    # Add factor-specific information
    if "error" not in analysis:
        analysis["factor_quality"] = {}
        
        for factor in factor_names:
            if factor in factor_data.columns:
                analysis["factor_quality"][factor] = {
                    "mean_pval": float(factor_data[factor].mean()),
                    "median_pval": float(factor_data[factor].median()),
                    "std_pval": float(factor_data[factor].std()),
                    "min_pval": float(factor_data[factor].min()),
                    "max_pval": float(factor_data[factor].max())
                }
    
    return analysis

def generate_fdr_report(analysis: Dict[str, Any]) -> str:
    """
    Generate human-readable FDR report
    
    Args:
        analysis: Results from fdr_gate_analysis
        
    Returns:
        Formatted report string
    """
    
    if "error" in analysis:
        return f"Error: {analysis['error']}"
    
    report = f"""
# FDR Factor Gating Report

## FDR Control Summary
- FDR Level: {analysis['fdr_level']:.1%}
- Total Factors: {analysis['total_factors']}
- Significant Factors: {analysis['significant_count']}
- Rejection Rate: {analysis['rejection_rate']:.1%}

## Significant Factors
{', '.join(analysis['significant_factors']) if analysis['significant_factors'] else 'None'}

## P-value Ranges
- Significant: {analysis['min_significant_pval']:.4f} - {analysis['max_significant_pval']:.4f}
- Rejected: {analysis['min_rejected_pval']:.4f} - {analysis['max_rejected_pval']:.4f}

## Factor Quality Metrics
"""
    
    if "factor_quality" in analysis:
        for factor, quality in analysis["factor_quality"].items():
            report += f"- {factor}: median pval = {quality['median_pval']:.4f}\n"
    
    report += f"""
## Recommendations
- {'Use significant factors for trading' if analysis['significant_count'] > 0 else 'Consider relaxing FDR threshold'}
- {'High rejection rate - good factor filtering' if analysis['rejection_rate'] > 0.5 else 'Low rejection rate - may need stricter criteria'}
"""
    
    return report

def demo_fdr_gate():
    """Demonstrate FDR gating functionality"""
    print("=== FDR Factor Gating Demo ===")
    
    # Generate sample factor p-values
    np.random.seed(42)
    
    # Create factors with varying significance
    factor_pvals = {
        "momentum": 0.02,      # Significant
        "mean_reversion": 0.15,  # Not significant
        "quality": 0.03,      # Significant
        "volatility": 0.25,   # Not significant
        "size": 0.08,         # Significant
        "profitability": 0.12, # Not significant
        "growth": 0.05,       # Significant
        "value": 0.18,        # Not significant
        "liquidity": 0.35,    # Not significant
        "leverage": 0.04      # Significant
    }
    
    print(f"Generated {len(factor_pvals)} factor p-values")
    print("Factor p-values:")
    for factor, pval in sorted(factor_pvals.items(), key=lambda x: x[1]):
        print(f"  {factor}: {pval:.3f}")
    
    # Run FDR analysis
    analysis = fdr_gate_analysis(factor_pvals, q=0.10)
    
    if "error" in analysis:
        print(f"Error: {analysis['error']}")
        return
    
    print(f"\nFDR Analysis Results:")
    print(f"  FDR Level: {analysis['fdr_level']:.1%}")
    print(f"  Total Factors: {analysis['total_factors']}")
    print(f"  Significant Factors: {analysis['significant_count']}")
    print(f"  Rejection Rate: {analysis['rejection_rate']:.1%}")
    
    print(f"\nSignificant Factors:")
    for factor in analysis['significant_factors']:
        print(f"  {factor}: {factor_pvals[factor]:.3f}")
    
    # Generate report
    report = generate_fdr_report(analysis)
    print(f"\nReport Generated:")
    print(report)
    
    print("FDR gating ready! ✓")

if __name__ == "__main__":
    demo_fdr_gate()




