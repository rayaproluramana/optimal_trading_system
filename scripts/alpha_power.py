#!/usr/bin/env python3
"""
Alpha Power Analysis - Statistical Power and IR Requirements
Calculate how much time needed for significance or IR required for target t-stat.
"""

import numpy as np
import pandas as pd
from typing import Dict, Any, Optional
import warnings
warnings.filterwarnings('ignore')

def years_needed(ir: float, target_t: float = 1.65, fudge: float = 1.0) -> float:
    """
    Calculate years needed to achieve target t-statistic given current IR
    
    Args:
        ir: Current Information Ratio
        target_t: Target t-statistic (default 1.65 for 90% confidence)
        fudge: Conservative factor >1 for HAC/effective sample size
        
    Returns:
        Years needed to achieve target significance
    """
    return (target_t * fudge / max(ir, 1e-9)) ** 2

def ir_needed(years: float, target_t: float = 1.65, fudge: float = 1.0) -> float:
    """
    Calculate IR needed to achieve target t-statistic in given years
    
    Args:
        years: Available time horizon
        target_t: Target t-statistic (default 1.65 for 90% confidence)
        fudge: Conservative factor >1 for HAC/effective sample size
        
    Returns:
        Required Information Ratio
    """
    return (target_t * fudge) / (years ** 0.5)

def alpha_power_analysis(current_ir: float, 
                        current_alpha_ann: float,
                        current_t_stat: float,
                        target_t: float = 1.65,
                        fudge: float = 1.0) -> Dict[str, Any]:
    """
    Comprehensive alpha power analysis
    
    Args:
        current_ir: Current Information Ratio
        current_alpha_ann: Current annualized alpha
        current_t_stat: Current t-statistic
        target_t: Target t-statistic
        fudge: Conservative factor
        
    Returns:
        Power analysis results
    """
    
    # Calculate time requirements
    years_to_significance = years_needed(current_ir, target_t, fudge)
    
    # Calculate IR requirements for different time horizons
    ir_1_year = ir_needed(1.0, target_t, fudge)
    ir_2_years = ir_needed(2.0, target_t, fudge)
    ir_3_years = ir_needed(3.0, target_t, fudge)
    ir_5_years = ir_needed(5.0, target_t, fudge)
    
    # Calculate improvement needed
    ir_improvement_needed = ir_1_year - current_ir
    ir_improvement_2y = ir_2_years - current_ir
    ir_improvement_3y = ir_3_years - current_ir
    
    # Assess feasibility
    feasible_1y = ir_improvement_needed <= 0.5  # Reasonable improvement
    feasible_2y = ir_improvement_2y <= 0.3
    feasible_3y = ir_improvement_3y <= 0.2
    
    # Current status assessment
    current_significance = current_t_stat >= target_t
    current_ir_adequate = current_ir >= 0.8
    
    return {
        "current_metrics": {
            "ir": current_ir,
            "alpha_ann": current_alpha_ann,
            "t_stat": current_t_stat,
            "significance_achieved": current_significance,
            "ir_adequate": current_ir_adequate
        },
        "time_requirements": {
            "years_to_significance": years_to_significance,
            "feasible_timeframe": years_to_significance <= 5.0
        },
        "ir_requirements": {
            "ir_1_year": ir_1_year,
            "ir_2_years": ir_2_years,
            "ir_3_years": ir_3_years,
            "ir_5_years": ir_5_years
        },
        "improvement_needed": {
            "ir_improvement_1y": ir_improvement_needed,
            "ir_improvement_2y": ir_improvement_2y,
            "ir_improvement_3y": ir_improvement_3y
        },
        "feasibility": {
            "feasible_1y": feasible_1y,
            "feasible_2y": feasible_2y,
            "feasible_3y": feasible_3y,
            "recommended_timeframe": "1Y" if feasible_1y else ("2Y" if feasible_2y else ("3Y" if feasible_3y else "5Y+"))
        },
        "recommendations": {
            "primary_action": "improve_ir" if not current_significance else "maintain_performance",
            "target_ir": ir_2_years if feasible_2y else ir_3_years,
            "urgency": "high" if years_to_significance > 3 else "medium" if years_to_significance > 1 else "low"
        }
    }

def generate_ir_improvement_plan(current_ir: float, target_ir: float) -> Dict[str, Any]:
    """
    Generate plan to improve Information Ratio
    
    Args:
        current_ir: Current Information Ratio
        target_ir: Target Information Ratio
        
    Returns:
        Improvement plan with specific actions
    """
    
    ir_gap = target_ir - current_ir
    
    # Calculate required improvements
    alpha_improvement_needed = ir_gap * 0.15  # Assume 15% tracking error
    te_reduction_needed = current_ir * 0.15 * (ir_gap / current_ir) if current_ir > 0 else 0.05
    
    # Generate action plan
    actions = []
    
    if ir_gap > 0.3:
        actions.append({
            "action": "major_alpha_enhancement",
            "description": "Significant alpha improvement needed",
            "priority": "critical",
            "target": f"Increase alpha by {alpha_improvement_needed:.2%}",
            "methods": ["enhance_signal_quality", "improve_model_selection", "add_alpha_factors"]
        })
    
    if ir_gap > 0.2:
        actions.append({
            "action": "te_reduction",
            "description": "Reduce tracking error",
            "priority": "high",
            "target": f"Reduce TE by {te_reduction_needed:.2%}",
            "methods": ["factor_hedging", "volatility_targeting", "position_sizing"]
        })
    
    if ir_gap > 0.1:
        actions.append({
            "action": "signal_filtering",
            "description": "Improve signal quality",
            "priority": "medium",
            "target": "Raise confidence thresholds",
            "methods": ["higher_min_confidence", "top_k_selection", "regime_gating"]
        })
    
    actions.append({
        "action": "cost_optimization",
        "description": "Reduce transaction costs",
        "priority": "medium",
        "target": "Minimize slippage and fees",
        "methods": ["better_execution", "reduced_turnover", "liquidity_filtering"]
    })
    
    return {
        "ir_gap": ir_gap,
        "alpha_improvement_needed": alpha_improvement_needed,
        "te_reduction_needed": te_reduction_needed,
        "actions": actions,
        "estimated_timeline": "3-6 months" if ir_gap > 0.3 else ("1-3 months" if ir_gap > 0.1 else "immediate")
    }

def demo_alpha_power():
    """Demonstrate alpha power analysis"""
    print("=== Alpha Power Analysis Demo ===")
    
    # Example: Current performance from alpha report
    current_ir = 0.53  # From our alpha analysis
    current_alpha_ann = 0.1562  # 15.62% CAPM alpha
    current_t_stat = 0.67  # Current t-statistic
    
    print(f"Current Performance:")
    print(f"  IR: {current_ir:.2f}")
    print(f"  Alpha (ann): {current_alpha_ann:.2%}")
    print(f"  t-stat: {current_t_stat:.2f}")
    print()
    
    # Run power analysis
    analysis = alpha_power_analysis(current_ir, current_alpha_ann, current_t_stat)
    
    print("Power Analysis Results:")
    print(f"  Years to significance: {analysis['time_requirements']['years_to_significance']:.1f}")
    print(f"  Feasible timeframe: {analysis['feasibility']['recommended_timeframe']}")
    print()
    
    print("IR Requirements:")
    print(f"  1 year: {analysis['ir_requirements']['ir_1_year']:.2f}")
    print(f"  2 years: {analysis['ir_requirements']['ir_2_years']:.2f}")
    print(f"  3 years: {analysis['ir_requirements']['ir_3_years']:.2f}")
    print()
    
    print("Improvement Needed:")
    print(f"  1 year: +{analysis['improvement_needed']['ir_improvement_1y']:.2f}")
    print(f"  2 years: +{analysis['improvement_needed']['ir_improvement_2y']:.2f}")
    print(f"  3 years: +{analysis['improvement_needed']['ir_improvement_3y']:.2f}")
    print()
    
    # Generate improvement plan
    target_ir = analysis['recommendations']['target_ir']
    plan = generate_ir_improvement_plan(current_ir, target_ir)
    
    print("Improvement Plan:")
    print(f"  Target IR: {target_ir:.2f}")
    print(f"  IR Gap: {plan['ir_gap']:.2f}")
    print(f"  Timeline: {plan['estimated_timeline']}")
    print()
    
    print("Recommended Actions:")
    for action in plan['actions']:
        priority = action['priority'].upper()
        print(f"  [{priority}] {action['description']}")
        print(f"      Target: {action['target']}")
        print(f"      Methods: {', '.join(action['methods'])}")
        print()
    
    print("Examples:")
    print(f"  years_needed(0.53, target_t=1.65) -> {years_needed(0.53, target_t=1.65):.1f} years")
    print(f"  ir_needed(3.0, target_t=1.65) -> {ir_needed(3.0, target_t=1.65):.2f}")
    print()
    print("Alpha power analysis ready! ✓")

if __name__ == "__main__":
    demo_alpha_power()




