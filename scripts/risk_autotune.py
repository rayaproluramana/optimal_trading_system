#!/usr/bin/env python3
"""
Risk Budget Auto-tuner by Drawdown Regime
Scale risk with the square-root of remaining drawdown budget.
"""

import numpy as np
import pandas as pd
from typing import Dict, List, Any, Optional
from pathlib import Path
import warnings
warnings.filterwarnings('ignore')

def scale_by_dd(current_dd: float, max_allowed: float = -0.20) -> float:
    """
    Scale risk budget based on current drawdown
    
    Args:
        current_dd: Current drawdown (negative number, e.g., -0.06)
        max_allowed: Maximum allowed drawdown (negative number, e.g., -0.20)
        
    Returns:
        Risk scaling factor (0.0 to 1.0)
    """
    # Ensure both are negative
    current_dd = min(current_dd, 0.0)
    max_allowed = min(max_allowed, 0.0)
    
    # Calculate used fraction of drawdown budget
    if max_allowed == 0:
        return 0.0
    
    used = abs(current_dd) / abs(max_allowed)
    used = min(max(used, 0.0), 0.999)  # Clamp to avoid division by zero
    
    # Square-root scaling for smoother adjustment
    scaler = (1 - used) ** 0.5
    
    return float(scaler)

def calculate_current_drawdown(equity_curve: pd.Series) -> float:
    """
    Calculate current drawdown from equity curve
    
    Args:
        equity_curve: Series of portfolio values over time
        
    Returns:
        Current drawdown as negative fraction
    """
    if len(equity_curve) == 0:
        return 0.0
    
    # Calculate running maximum
    running_max = equity_curve.expanding().max()
    
    # Calculate drawdown
    drawdown = (equity_curve - running_max) / running_max
    
    # Return current (last) drawdown
    return float(drawdown.iloc[-1])

def adaptive_risk_scaling(equity_curve: pd.Series,
                         base_risk: float = 1.0,
                         max_dd: float = -0.20,
                         volatility_lookback: int = 20,
                         vol_target: float = 0.15) -> Dict[str, float]:
    """
    Calculate adaptive risk scaling based on multiple factors
    
    Args:
        equity_curve: Portfolio equity curve
        base_risk: Base risk budget
        max_dd: Maximum allowed drawdown
        volatility_lookback: Days for volatility calculation
        vol_target: Target volatility level
        
    Returns:
        Dictionary with risk scaling components
    """
    if len(equity_curve) < 2:
        return {
            "dd_scaler": 1.0,
            "vol_scaler": 1.0,
            "combined_scaler": 1.0,
            "final_risk": base_risk,
            "current_dd": 0.0,
            "current_vol": 0.0
        }
    
    # Calculate current drawdown
    current_dd = calculate_current_drawdown(equity_curve)
    
    # Calculate drawdown scaler
    dd_scaler = scale_by_dd(current_dd, max_dd)
    
    # Calculate volatility scaler
    returns = equity_curve.pct_change().dropna()
    if len(returns) >= volatility_lookback:
        recent_returns = returns.tail(volatility_lookback)
        current_vol = recent_returns.std() * np.sqrt(252)  # Annualized
        vol_scaler = min(vol_target / max(current_vol, 0.01), 2.0)  # Cap at 2x
    else:
        current_vol = 0.0
        vol_scaler = 1.0
    
    # Combine scalers (take minimum for conservative approach)
    combined_scaler = min(dd_scaler, vol_scaler)
    
    # Apply to base risk
    final_risk = base_risk * combined_scaler
    
    return {
        "dd_scaler": float(dd_scaler),
        "vol_scaler": float(vol_scaler),
        "combined_scaler": float(combined_scaler),
        "final_risk": float(final_risk),
        "current_dd": float(current_dd),
        "current_vol": float(current_vol),
        "base_risk": float(base_risk)
    }

def risk_regime_classification(current_dd: float, 
                             max_dd: float = -0.20) -> Dict[str, Any]:
    """
    Classify current risk regime based on drawdown
    
    Args:
        current_dd: Current drawdown
        max_dd: Maximum allowed drawdown
        
    Returns:
        Risk regime classification
    """
    dd_usage = abs(current_dd) / abs(max_dd) if max_dd != 0 else 0
    
    if dd_usage <= 0.25:
        regime = "LOW_RISK"
        description = "Minimal drawdown, normal risk allocation"
        color = "GREEN"
    elif dd_usage <= 0.50:
        regime = "MODERATE_RISK"
        description = "Moderate drawdown, scaled risk allocation"
        color = "YELLOW"
    elif dd_usage <= 0.75:
        regime = "HIGH_RISK"
        description = "High drawdown, reduced risk allocation"
        color = "ORANGE"
    else:
        regime = "CRITICAL_RISK"
        description = "Critical drawdown, minimal risk allocation"
        color = "RED"
    
    return {
        "regime": regime,
        "description": description,
        "color": color,
        "dd_usage": float(dd_usage),
        "alert_level": "CRITICAL" if dd_usage > 0.8 else ("HIGH" if dd_usage > 0.6 else "NORMAL")
    }

def generate_risk_scaling_report(equity_curve: pd.Series,
                               base_risk: float = 1.0,
                               max_dd: float = -0.20,
                               output_path: str = "outputs/risk_scaling_report.json") -> Dict[str, Any]:
    """
    Generate comprehensive risk scaling report
    
    Args:
        equity_curve: Portfolio equity curve
        base_risk: Base risk budget
        max_dd: Maximum allowed drawdown
        output_path: Output file path
        
    Returns:
        Risk scaling report
    """
    # Calculate adaptive scaling
    scaling_results = adaptive_risk_scaling(equity_curve, base_risk, max_dd)
    
    # Classify risk regime
    risk_regime = risk_regime_classification(scaling_results["current_dd"], max_dd)
    
    # Calculate additional metrics
    if len(equity_curve) > 1:
        total_return = (equity_curve.iloc[-1] / equity_curve.iloc[0] - 1)
        max_equity = equity_curve.max()
        max_dd_realized = calculate_current_drawdown(pd.Series([max_equity, equity_curve.iloc[-1]]))
    else:
        total_return = 0.0
        max_dd_realized = 0.0
    
    # Compile report
    report = {
        "timestamp": pd.Timestamp.now().isoformat(),
        "risk_scaling": scaling_results,
        "risk_regime": risk_regime,
        "performance_metrics": {
            "total_return": float(total_return),
            "max_dd_realized": float(max_dd_realized),
            "max_dd_allowed": float(max_dd),
            "equity_curve_length": len(equity_curve)
        },
        "recommendations": {
            "action": "REDUCE_RISK" if risk_regime["dd_usage"] > 0.6 else "MAINTAIN",
            "risk_budget": scaling_results["final_risk"],
            "urgency": risk_regime["alert_level"]
        }
    }
    
    # Save report
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    try:
        import json
        with open(output_path, 'w') as f:
            json.dump(report, f, indent=2)
    except Exception as e:
        print(f"Warning: Could not save report: {e}")
    
    return report

def load_equity_curve(file_path: str = "outputs/equity_curve.parquet") -> Optional[pd.Series]:
    """
    Load equity curve from file
    
    Args:
        file_path: Path to equity curve file
        
    Returns:
        Equity curve series or None if not found
    """
    try:
        if Path(file_path).exists():
            if file_path.endswith('.parquet'):
                df = pd.read_parquet(file_path)
                # Assume the equity curve is in a column named 'equity' or 'portfolio_value'
                if 'equity' in df.columns:
                    return df['equity']
                elif 'portfolio_value' in df.columns:
                    return df['portfolio_value']
                elif len(df.columns) == 1:
                    return df.iloc[:, 0]
                else:
                    print(f"Warning: Multiple columns found, using first: {df.columns[0]}")
                    return df.iloc[:, 0]
            elif file_path.endswith('.csv'):
                df = pd.read_csv(file_path, index_col=0)
                if len(df.columns) == 1:
                    return df.iloc[:, 0]
                else:
                    return df['equity'] if 'equity' in df.columns else df.iloc[:, 0]
        else:
            print(f"Equity curve file not found: {file_path}")
            return None
    except Exception as e:
        print(f"Error loading equity curve: {e}")
        return None

def run_risk_autotune(equity_file: str = "outputs/equity_curve.parquet",
                     base_risk: float = 1.0,
                     max_dd: float = -0.20) -> Dict[str, Any]:
    """
    Run complete risk auto-tuning
    
    Args:
        equity_file: Path to equity curve file
        base_risk: Base risk budget
        max_dd: Maximum allowed drawdown
        
    Returns:
        Risk auto-tuning results
    """
    # Load equity curve
    equity_curve = load_equity_curve(equity_file)
    
    if equity_curve is None:
        return {"error": "Could not load equity curve"}
    
    # Generate risk scaling report
    report = generate_risk_scaling_report(equity_curve, base_risk, max_dd)
    
    return report

def demo_risk_autotune():
    """Demonstrate risk auto-tuning"""
    print("=== Risk Budget Auto-tuner Demo ===")
    
    # Generate sample equity curve with drawdown
    np.random.seed(42)
    n_days = 252  # 1 year
    
    # Start with $100,000
    initial_value = 100000
    
    # Generate returns with some drawdown periods
    returns = np.random.normal(0.0005, 0.02, n_days)  # Slight positive drift, 2% daily vol
    
    # Add some drawdown periods
    returns[50:80] = np.random.normal(-0.002, 0.03, 30)  # Drawdown period
    returns[150:170] = np.random.normal(-0.001, 0.025, 20)  # Another drawdown
    
    # Create equity curve
    equity_values = [initial_value]
    for ret in returns:
        equity_values.append(equity_values[-1] * (1 + ret))
    
    equity_curve = pd.Series(equity_values)
    
    print(f"Generated equity curve: {len(equity_curve)} days")
    print(f"Initial value: ${initial_value:,.0f}")
    print(f"Final value: ${equity_curve.iloc[-1]:,.0f}")
    print(f"Total return: {(equity_curve.iloc[-1] / equity_curve.iloc[0] - 1):.1%}")
    
    # Calculate current drawdown
    current_dd = calculate_current_drawdown(equity_curve)
    print(f"Current drawdown: {current_dd:.1%}")
    
    # Test scaling function
    max_dd = -0.20
    dd_scaler = scale_by_dd(current_dd, max_dd)
    print(f"DD scaler: {dd_scaler:.3f}")
    
    # Test adaptive scaling
    scaling_results = adaptive_risk_scaling(equity_curve, base_risk=1.0, max_dd=max_dd)
    print(f"\nAdaptive Risk Scaling:")
    print(f"  DD scaler: {scaling_results['dd_scaler']:.3f}")
    print(f"  Vol scaler: {scaling_results['vol_scaler']:.3f}")
    print(f"  Combined scaler: {scaling_results['combined_scaler']:.3f}")
    print(f"  Final risk budget: {scaling_results['final_risk']:.3f}")
    
    # Test risk regime classification
    risk_regime = risk_regime_classification(current_dd, max_dd)
    print(f"\nRisk Regime:")
    print(f"  Regime: {risk_regime['regime']}")
    print(f"  Description: {risk_regime['description']}")
    print(f"  Alert level: {risk_regime['alert_level']}")
    
    # Generate full report
    report = generate_risk_scaling_report(equity_curve, base_risk=1.0, max_dd=max_dd)
    print(f"\nReport Generated:")
    print(f"  Risk budget: {report['risk_scaling']['final_risk']:.3f}")
    print(f"  Recommendation: {report['recommendations']['action']}")
    print(f"  Urgency: {report['recommendations']['urgency']}")
    
    print("\nMultiply your risk_budget_base by this scaler each day.")
    print("Risk auto-tuning ready! ✓")

if __name__ == "__main__":
    demo_risk_autotune()




