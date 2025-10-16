#!/usr/bin/env python3
"""
Beta Overlay Sizing - Index Beta Overlay Management
Calculate and manage index beta overlay positions for RISK-ON mode.
"""

import pandas as pd
import numpy as np
from typing import Dict, Any, Optional, Tuple
import warnings
warnings.filterwarnings('ignore')

def overlay_notional(target_beta: float, 
                    portfolio_value: float, 
                    beta_per_contract: float, 
                    contract_notional: float) -> float:
    """
    Calculate overlay notional for target beta
    
    Args:
        target_beta: Desired portfolio beta to index (e.g., 0.5)
        portfolio_value: Total portfolio equity
        beta_per_contract: Beta contributed by 1 futures/ETF unit per unit of portfolio
        contract_notional: Notional value per contract/unit
        
    Returns:
        Contracts needed (signed: positive = long, negative = short)
    """
    if abs(beta_per_contract) < 1e-9:
        return 0.0
    
    needed_beta = target_beta
    # contracts = (needed_beta * portfolio_value) / (beta_per_contract * contract_notional)
    contracts = (needed_beta * portfolio_value) / (beta_per_contract * contract_notional)
    
    return float(contracts)

def estimate_beta_per_contract(portfolio_returns: pd.Series,
                              index_returns: pd.Series,
                              overlay_changes: pd.Series,
                              window: int = 252) -> float:
    """
    Estimate beta per contract empirically via rolling regression
    
    Args:
        portfolio_returns: Portfolio daily returns
        index_returns: Index daily returns
        overlay_changes: Daily changes in overlay exposure
        window: Rolling window for regression
        
    Returns:
        Estimated beta per contract
    """
    if len(portfolio_returns) < window:
        return 0.1  # Default estimate
    
    # Align data
    aligned_data = pd.DataFrame({
        'portfolio': portfolio_returns,
        'index': index_returns,
        'overlay_change': overlay_changes
    }).dropna()
    
    if len(aligned_data) < window:
        return 0.1
    
    # Rolling regression: portfolio_return ~ overlay_change
    betas = []
    
    for i in range(window, len(aligned_data)):
        window_data = aligned_data.iloc[i-window:i]
        
        if window_data['overlay_change'].std() < 1e-9:
            continue
        
        # Simple regression: portfolio_return = beta * overlay_change + alpha
        cov = np.cov(window_data['portfolio'], window_data['overlay_change'])[0, 1]
        var = np.var(window_data['overlay_change'])
        
        if var > 1e-9:
            beta = cov / var
            betas.append(beta)
    
    if betas:
        return float(np.median(betas))
    else:
        return 0.1  # Default estimate

def calculate_overlay_position(target_beta: float,
                             portfolio_value: float,
                             current_beta: float,
                             beta_per_contract: float,
                             contract_notional: float,
                             max_overlay_weight: float = 0.3) -> Dict[str, Any]:
    """
    Calculate overlay position with constraints
    
    Args:
        target_beta: Target portfolio beta
        portfolio_value: Portfolio value
        current_beta: Current portfolio beta
        beta_per_contract: Beta per contract
        contract_notional: Contract notional
        max_overlay_weight: Maximum overlay weight
        
    Returns:
        Overlay position details
    """
    
    # Calculate required overlay
    beta_gap = target_beta - current_beta
    contracts_needed = overlay_notional(beta_gap, portfolio_value, beta_per_contract, contract_notional)
    
    # Apply constraints
    max_contracts = (max_overlay_weight * portfolio_value) / contract_notional
    contracts_final = np.clip(contracts_needed, -max_contracts, max_contracts)
    
    # Calculate metrics
    overlay_notional_value = contracts_final * contract_notional
    overlay_weight = overlay_notional_value / portfolio_value
    realized_beta_change = (contracts_final * beta_per_contract * contract_notional) / portfolio_value
    new_beta = current_beta + realized_beta_change
    
    return {
        "contracts": float(contracts_final),
        "notional_value": float(overlay_notional_value),
        "overlay_weight": float(overlay_weight),
        "beta_change": float(realized_beta_change),
        "new_beta": float(new_beta),
        "beta_gap": float(beta_gap),
        "constrained": abs(contracts_final) < abs(contracts_needed)
    }

def overlay_rebalancing_signal(current_beta: float,
                              target_beta: float,
                              drift_threshold: float = 0.1) -> bool:
    """
    Determine if overlay needs rebalancing
    
    Args:
        current_beta: Current portfolio beta
        target_beta: Target portfolio beta
        drift_threshold: Beta drift threshold
        
    Returns:
        True if rebalancing needed
    """
    beta_drift = abs(current_beta - target_beta)
    return beta_drift > drift_threshold

def overlay_risk_metrics(overlay_position: Dict[str, Any],
                        portfolio_value: float,
                        index_volatility: float = 0.20) -> Dict[str, Any]:
    """
    Calculate overlay risk metrics
    
    Args:
        overlay_position: Overlay position details
        portfolio_value: Portfolio value
        index_volatility: Index volatility (annualized)
        
    Returns:
        Risk metrics
    """
    
    overlay_weight = overlay_position["overlay_weight"]
    beta_exposure = overlay_position["new_beta"]
    
    # Risk metrics
    overlay_var = (overlay_weight * index_volatility) ** 2
    portfolio_var_contribution = overlay_var / (portfolio_value ** 2)
    
    # Stress test scenarios
    stress_scenarios = {
        "index_down_5pct": overlay_weight * -0.05,
        "index_down_10pct": overlay_weight * -0.10,
        "index_up_5pct": overlay_weight * 0.05,
        "index_up_10pct": overlay_weight * 0.10
    }
    
    return {
        "overlay_var": float(overlay_var),
        "portfolio_var_contribution": float(portfolio_var_contribution),
        "beta_exposure": float(beta_exposure),
        "stress_scenarios": stress_scenarios,
        "overlay_weight": float(overlay_weight)
    }

def overlay_performance_attribution(portfolio_returns: pd.Series,
                                  index_returns: pd.Series,
                                  overlay_weights: pd.Series) -> Dict[str, Any]:
    """
    Calculate overlay performance attribution
    
    Args:
        portfolio_returns: Portfolio returns
        index_returns: Index returns
        overlay_weights: Overlay weights over time
        
    Returns:
        Performance attribution
    """
    
    # Align data
    aligned_data = pd.DataFrame({
        'portfolio': portfolio_returns,
        'index': index_returns,
        'overlay_weight': overlay_weights
    }).dropna()
    
    if len(aligned_data) == 0:
        return {"error": "No aligned data"}
    
    # Calculate overlay contribution
    overlay_contribution = aligned_data['overlay_weight'] * aligned_data['index']
    core_returns = aligned_data['portfolio'] - overlay_contribution
    
    # Performance metrics
    total_return = aligned_data['portfolio'].sum()
    overlay_return = overlay_contribution.sum()
    core_return = core_returns.sum()
    
    # Risk metrics
    total_vol = aligned_data['portfolio'].std() * np.sqrt(252)
    overlay_vol = overlay_contribution.std() * np.sqrt(252)
    core_vol = core_returns.std() * np.sqrt(252)
    
    return {
        "total_return": float(total_return),
        "overlay_return": float(overlay_return),
        "core_return": float(core_return),
        "overlay_contribution_pct": float(overlay_return / total_return * 100) if total_return != 0 else 0,
        "total_vol": float(total_vol),
        "overlay_vol": float(overlay_vol),
        "core_vol": float(core_vol),
        "correlation": float(aligned_data['portfolio'].corr(aligned_data['index']))
    }

def demo_overlay_beta():
    """Demonstrate beta overlay functionality"""
    print("=== Beta Overlay Sizing Demo ===")
    
    # Example parameters
    portfolio_value = 10_000_000  # ₹10cr
    contract_notional = 7_500_000  # ₹75L per NIFTY futures
    beta_per_contract = 0.1  # Estimated beta per contract
    
    print(f"Portfolio Value: ₹{portfolio_value:,}")
    print(f"Contract Notional: ₹{contract_notional:,}")
    print(f"Beta per Contract: {beta_per_contract}")
    
    # Scenario 1: Target beta 0.5
    print(f"\n--- Scenario 1: Target Beta 0.5 ---")
    target_beta = 0.5
    current_beta = 0.0
    
    position = calculate_overlay_position(
        target_beta, portfolio_value, current_beta, 
        beta_per_contract, contract_notional
    )
    
    print(f"Contracts Needed: {position['contracts']:.1f}")
    print(f"Overlay Notional: ₹{position['notional_value']:,}")
    print(f"Overlay Weight: {position['overlay_weight']:.1%}")
    print(f"Beta Change: {position['beta_change']:.3f}")
    print(f"New Beta: {position['new_beta']:.3f}")
    
    # Risk metrics
    risk_metrics = overlay_risk_metrics(position, portfolio_value)
    print(f"\nRisk Metrics:")
    print(f"Overlay Weight: {risk_metrics['overlay_weight']:.1%}")
    print(f"Beta Exposure: {risk_metrics['beta_exposure']:.3f}")
    print(f"Stress Test (Index -10%): {risk_metrics['stress_scenarios']['index_down_10pct']:.1%}")
    
    # Scenario 2: Target beta 1.0 (full market exposure)
    print(f"\n--- Scenario 2: Target Beta 1.0 ---")
    target_beta = 1.0
    
    position2 = calculate_overlay_position(
        target_beta, portfolio_value, current_beta,
        beta_per_contract, contract_notional
    )
    
    print(f"Contracts Needed: {position2['contracts']:.1f}")
    print(f"Overlay Weight: {position2['overlay_weight']:.1%}")
    print(f"New Beta: {position2['new_beta']:.3f}")
    
    # Rebalancing signal
    print(f"\n--- Rebalancing Check ---")
    needs_rebalancing = overlay_rebalancing_signal(0.0, 0.5, drift_threshold=0.1)
    print(f"Needs Rebalancing: {needs_rebalancing}")
    
    # Performance attribution example
    print(f"\n--- Performance Attribution Example ---")
    np.random.seed(42)
    n_days = 252
    
    # Generate sample data
    index_returns = pd.Series(np.random.normal(0.0005, 0.015, n_days))
    overlay_weights = pd.Series([0.3] * n_days)  # 30% overlay
    portfolio_returns = index_returns * 0.3 + np.random.normal(0.0008, 0.02, n_days) * 0.7
    
    attribution = overlay_performance_attribution(portfolio_returns, index_returns, overlay_weights)
    
    if "error" not in attribution:
        print(f"Total Return: {attribution['total_return']:.1%}")
        print(f"Overlay Contribution: {attribution['overlay_contribution_pct']:.1f}%")
        print(f"Core Return: {attribution['core_return']:.1%}")
        print(f"Correlation with Index: {attribution['correlation']:.3f}")
    
    print("\nBeta overlay sizing ready! ✓")

if __name__ == "__main__":
    demo_overlay_beta()




