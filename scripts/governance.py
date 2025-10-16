#!/usr/bin/env python3
"""
Champion-Challenger Promotion Gate
Governance system for model promotion with strict validation criteria
"""

import numpy as np
import pandas as pd
from typing import Dict, Tuple, List
import warnings
warnings.filterwarnings('ignore')

def promotion_gate(metrics: Dict[str, float]) -> Tuple[bool, Dict[str, bool]]:
    """
    Champion-Challenger promotion gate with strict validation criteria
    
    Args:
        metrics: Dictionary with validation metrics
            - dsharpe: Deflated Sharpe ratio
            - spa_p: SPA test p-value
            - white_p: White's Reality Check p-value
            - oot_pnl: Out-of-time PnL
            - maxdd: Maximum drawdown
            - psi_drift: PSI drift metric
            - turnover: Daily turnover rate
            - brier: Brier score for calibration
            
    Returns:
        Tuple of (promotion_approved, individual_test_results)
    """
    tests = {
        "deflated_sharpe": metrics["dsharpe"] > 0.10,
        "spa_white": (metrics["spa_p"] < 0.10) and (metrics["white_p"] < 0.10),
        "oot_profit": metrics["oot_pnl"] > 0,
        "risk_bounds": metrics["maxdd"] > -0.20,
        "stability": metrics["psi_drift"] < 0.25,
        "capacity": metrics["turnover"] <= 0.05,
        "calibration": metrics["brier"] <= 0.20,
    }
    
    promotion_approved = all(tests.values())
    return promotion_approved, tests

def generate_promotion_report(champion_metrics: Dict[str, float],
                            challenger_metrics: Dict[str, float],
                            comparison_period: str = "30d") -> Dict:
    """
    Generate comprehensive promotion report comparing champion vs challenger
    
    Args:
        champion_metrics: Current champion model metrics
        challenger_metrics: Challenger model metrics
        comparison_period: Period for comparison
        
    Returns:
        Dictionary with promotion analysis
    """
    # Evaluate both models
    champ_approved, champ_tests = promotion_gate(champion_metrics)
    chall_approved, chall_tests = promotion_gate(challenger_metrics)
    
    # Calculate improvements
    improvements = {}
    for metric in champion_metrics.keys():
        if metric in challenger_metrics:
            improvements[metric] = challenger_metrics[metric] - champion_metrics[metric]
    
    # Determine promotion decision
    promotion_decision = "PROMOTE" if (chall_approved and not champ_approved) else "MAINTAIN"
    if chall_approved and champ_approved:
        # Both pass - compare performance
        if challenger_metrics.get("dsharpe", 0) > champion_metrics.get("dsharpe", 0):
            promotion_decision = "PROMOTE"
        else:
            promotion_decision = "MAINTAIN"
    
    return {
        "promotion_decision": promotion_decision,
        "champion_approved": champ_approved,
        "challenger_approved": chall_approved,
        "champion_tests": champ_tests,
        "challenger_tests": chall_tests,
        "improvements": improvements,
        "comparison_period": comparison_period,
        "timestamp": pd.Timestamp.now().isoformat()
    }

def validate_model_lineage(model_version: str,
                         data_version: str,
                         git_commit: str,
                         config_hash: str) -> Dict[str, str]:
    """
    Validate model lineage and versioning
    
    Args:
        model_version: Model version identifier
        data_version: Data version identifier
        git_commit: Git commit hash
        config_hash: Configuration hash
        
    Returns:
        Dictionary with lineage validation
    """
    return {
        "model_version": model_version,
        "data_version": data_version,
        "git_commit": git_commit,
        "config_hash": config_hash,
        "lineage_valid": "PASS" if all([model_version, data_version, git_commit, config_hash]) else "FAIL",
        "timestamp": pd.Timestamp.now().isoformat()
    }

def create_rollback_plan(champion_version: str,
                        challenger_version: str,
                        rollback_triggers: List[str]) -> Dict:
    """
    Create rollback plan for model promotion
    
    Args:
        champion_version: Current champion version
        challenger_version: New challenger version
        rollback_triggers: List of conditions that trigger rollback
        
    Returns:
        Dictionary with rollback plan
    """
    return {
        "rollback_plan": {
            "from_version": challenger_version,
            "to_version": champion_version,
            "triggers": rollback_triggers,
            "procedures": [
                "1. Halt new orders immediately",
                "2. Close existing positions within 2 hours",
                "3. Revert to champion model configuration",
                "4. Validate champion model performance",
                "5. Resume trading with champion model"
            ],
            "approval_required": True,
            "estimated_downtime": "2-4 hours"
        },
        "timestamp": pd.Timestamp.now().isoformat()
    }

def demo_promotion_gate():
    """Demonstrate promotion gate functionality"""
    print("=== Champion-Challenger Promotion Gate Demo ===")
    
    # Simulate champion metrics (current model)
    champion_metrics = {
        "dsharpe": 0.15,
        "spa_p": 0.08,
        "white_p": 0.12,
        "oot_pnl": 0.02,
        "maxdd": -0.15,
        "psi_drift": 0.20,
        "turnover": 0.04,
        "brier": 0.18
    }
    
    # Simulate challenger metrics (new model)
    challenger_metrics = {
        "dsharpe": 0.22,
        "spa_p": 0.05,
        "white_p": 0.07,
        "oot_pnl": 0.035,
        "maxdd": -0.12,
        "psi_drift": 0.18,
        "turnover": 0.03,
        "brier": 0.16
    }
    
    print("\nChampion Model Metrics:")
    for metric, value in champion_metrics.items():
        print(f"  {metric}: {value}")
    
    print("\nChallenger Model Metrics:")
    for metric, value in challenger_metrics.items():
        print(f"  {metric}: {value}")
    
    # Evaluate promotion
    champ_approved, champ_tests = promotion_gate(champion_metrics)
    chall_approved, chall_tests = promotion_gate(challenger_metrics)
    
    print(f"\nChampion Approval: {champ_approved}")
    print("Champion Test Results:")
    for test, passed in champ_tests.items():
        status = "✓ PASS" if passed else "✗ FAIL"
        print(f"  {test}: {status}")
    
    print(f"\nChallenger Approval: {chall_approved}")
    print("Challenger Test Results:")
    for test, passed in chall_tests.items():
        status = "✓ PASS" if passed else "✗ FAIL"
        print(f"  {test}: {status}")
    
    # Generate promotion report
    promotion_report = generate_promotion_report(champion_metrics, challenger_metrics)
    
    print(f"\nPromotion Decision: {promotion_report['promotion_decision']}")
    print("\nImprovements:")
    for metric, improvement in promotion_report['improvements'].items():
        direction = "↑" if improvement > 0 else "↓" if improvement < 0 else "="
        print(f"  {metric}: {improvement:+.3f} {direction}")
    
    # Create rollback plan
    rollback_plan = create_rollback_plan("v1.2.0", "v1.3.0", [
        "Max drawdown > -20%",
        "PSI drift > 0.25",
        "Deflated Sharpe < 0.10",
        "Out-of-time PnL < 0"
    ])
    
    print(f"\nRollback Plan Created:")
    print(f"  From: {rollback_plan['rollback_plan']['from_version']}")
    print(f"  To: {rollback_plan['rollback_plan']['to_version']}")
    print(f"  Estimated Downtime: {rollback_plan['rollback_plan']['estimated_downtime']}")

if __name__ == "__main__":
    demo_promotion_gate()




