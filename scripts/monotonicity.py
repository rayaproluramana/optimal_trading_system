#!/usr/bin/env python3
"""
Live Monotonicity Check - Sanity for key factors
Ensure core factors behave intuitively (e.g., higher trend score → higher forward returns).
"""

import pandas as pd
import numpy as np
from typing import Dict, List, Tuple, Any
from pathlib import Path
import warnings
warnings.filterwarnings('ignore')

def live_monotonicity(df: pd.DataFrame, 
                     factor: str, 
                     fwd_ret: str, 
                     q: int = 10) -> Tuple[float, pd.DataFrame]:
    """
    Check monotonicity of factor vs forward returns
    
    Args:
        df: DataFrame with factor and forward return data
        factor: Column name for factor scores
        fwd_ret: Column name for forward returns
        q: Number of quantiles for analysis
        
    Returns:
        Tuple of (kendall_tau, quantile_analysis_df)
    """
    if len(df) == 0 or factor not in df.columns or fwd_ret not in df.columns:
        return 0.0, pd.DataFrame()
    
    # Remove NaN values
    clean_df = df[[factor, fwd_ret]].dropna()
    
    if len(clean_df) < q:
        return 0.0, pd.DataFrame()
    
    # Create quantile bins
    try:
        bins = pd.qcut(clean_df[factor], q=q, duplicates='drop')
        quantile_analysis = clean_df.groupby(bins)[fwd_ret].agg([
            'mean', 'std', 'count'
        ]).reset_index()
        quantile_analysis.columns = ['quantile', 'mean_ret', 'std_ret', 'count']
        
        # Calculate Kendall's tau
        lift = clean_df.groupby(bins)[fwd_ret].mean()
        quantile_ranks = pd.Series(range(len(lift)))
        tau = lift.corr(quantile_ranks, method='kendall')
        
        return float(tau), quantile_analysis
        
    except Exception as e:
        print(f"Error in monotonicity calculation: {e}")
        return 0.0, pd.DataFrame()

def check_multiple_factors(df: pd.DataFrame, 
                          factors: List[str], 
                          fwd_ret: str = 'forward_return',
                          q: int = 10) -> Dict[str, Dict[str, Any]]:
    """
    Check monotonicity for multiple factors
    
    Args:
        df: DataFrame with factor and return data
        factors: List of factor column names
        fwd_ret: Forward return column name
        q: Number of quantiles
        
    Returns:
        Dictionary with results per factor
    """
    results = {}
    
    for factor in factors:
        if factor not in df.columns:
            results[factor] = {
                "error": f"Factor {factor} not found in data",
                "tau": 0.0,
                "status": "ERROR"
            }
            continue
        
        tau, quantile_df = live_monotonicity(df, factor, fwd_ret, q)
        
        # Determine status
        if abs(tau) < 0.05:
            status = "NO_RELATIONSHIP"
        elif tau < -0.1:
            status = "NEGATIVE_RELATIONSHIP"  # Alert if negative for several days
        elif tau > 0.1:
            status = "POSITIVE_RELATIONSHIP"
        else:
            status = "WEAK_RELATIONSHIP"
        
        results[factor] = {
            "tau": tau,
            "status": status,
            "quantile_analysis": quantile_df.to_dict('records') if not quantile_df.empty else [],
            "n_observations": len(df[df[factor].notna()])
        }
    
    return results

def detect_monotonicity_alerts(results: Dict[str, Dict[str, Any]], 
                              history: Dict[str, List[float]] = None,
                              alert_threshold_days: int = 3) -> List[Dict[str, str]]:
    """
    Detect monotonicity alerts based on recent history
    
    Args:
        results: Current monotonicity results
        history: Historical tau values per factor
        alert_threshold_days: Number of consecutive negative days to alert
        
    Returns:
        List of alert dictionaries
    """
    alerts = []
    
    if history is None:
        history = {}
    
    for factor, result in results.items():
        if "error" in result:
            alerts.append({
                "level": "ERROR",
                "factor": factor,
                "message": result["error"]
            })
            continue
        
        tau = result["tau"]
        status = result["status"]
        
        # Update history
        if factor not in history:
            history[factor] = []
        
        history[factor].append(tau)
        
        # Keep only recent history
        if len(history[factor]) > alert_threshold_days * 2:
            history[factor] = history[factor][-alert_threshold_days * 2:]
        
        # Check for concerning patterns
        if status == "NEGATIVE_RELATIONSHIP":
            alerts.append({
                "level": "CRITICAL",
                "factor": factor,
                "message": f"Factor {factor} has negative monotonicity (τ={tau:.3f})"
            })
        
        # Check for consecutive negative days
        if len(history[factor]) >= alert_threshold_days:
            recent_taus = history[factor][-alert_threshold_days:]
            if all(t < 0 for t in recent_taus):
                alerts.append({
                    "level": "WARNING",
                    "factor": factor,
                    "message": f"Factor {factor} has negative τ for {alert_threshold_days} consecutive days"
                })
        
        # Check for dramatic changes
        if len(history[factor]) >= 2:
            prev_tau = history[factor][-2]
            tau_change = abs(tau - prev_tau)
            if tau_change > 0.3:  # Large change in tau
                alerts.append({
                    "level": "WARNING",
                    "factor": factor,
                    "message": f"Factor {factor} τ changed dramatically: {prev_tau:.3f} → {tau:.3f}"
                })
    
    return alerts

def generate_monotonicity_report(df: pd.DataFrame,
                                factors: List[str],
                                fwd_ret: str = 'forward_return',
                                output_path: str = "outputs/monotonicity_report.json") -> Dict[str, Any]:
    """
    Generate comprehensive monotonicity report
    
    Args:
        df: DataFrame with factor and return data
        factors: List of factors to check
        fwd_ret: Forward return column
        output_path: Output file path
        
    Returns:
        Complete monotonicity report
    """
    # Run monotonicity checks
    results = check_multiple_factors(df, factors, fwd_ret)
    
    # Load historical data if available
    history_file = "outputs/monotonicity_history.json"
    history = {}
    if Path(history_file).exists():
        try:
            import json
            with open(history_file, 'r') as f:
                history = json.load(f)
        except:
            history = {}
    
    # Generate alerts
    alerts = detect_monotonicity_alerts(results, history)
    
    # Update history
    for factor, result in results.items():
        if "error" not in result:
            if factor not in history:
                history[factor] = []
            history[factor].append(result["tau"])
            # Keep last 30 days
            if len(history[factor]) > 30:
                history[factor] = history[factor][-30:]
    
    # Save updated history
    try:
        import json
        with open(history_file, 'w') as f:
            json.dump(history, f, indent=2)
    except Exception as e:
        print(f"Warning: Could not save history: {e}")
    
    # Generate summary
    summary = {
        "timestamp": pd.Timestamp.now().isoformat(),
        "total_factors": len(factors),
        "factors_checked": len([r for r in results.values() if "error" not in r]),
        "positive_relationships": len([r for r in results.values() if r.get("status") == "POSITIVE_RELATIONSHIP"]),
        "negative_relationships": len([r for r in results.values() if r.get("status") == "NEGATIVE_RELATIONSHIP"]),
        "weak_relationships": len([r for r in results.values() if r.get("status") == "WEAK_RELATIONSHIP"]),
        "no_relationships": len([r for r in results.values() if r.get("status") == "NO_RELATIONSHIP"]),
        "alerts_count": len(alerts),
        "critical_alerts": len([a for a in alerts if a["level"] == "CRITICAL"]),
        "warning_alerts": len([a for a in alerts if a["level"] == "WARNING"])
    }
    
    # Compile full report
    report = {
        "summary": summary,
        "factor_results": results,
        "alerts": alerts,
        "history": history
    }
    
    # Save report
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    try:
        import json
        with open(output_path, 'w') as f:
            json.dump(report, f, indent=2, default=str)
    except Exception as e:
        print(f"Warning: Could not save report: {e}")
    
    return report

def demo_monotonicity():
    """Demonstrate monotonicity checking"""
    print("=== Live Monotonicity Check Demo ===")
    
    # Generate sample data
    np.random.seed(42)
    n_samples = 1000
    
    # Create factors with different monotonicity patterns
    trend_factor = np.random.normal(0, 1, n_samples)
    momentum_factor = np.random.normal(0, 1, n_samples)
    mean_reversion_factor = np.random.normal(0, 1, n_samples)
    
    # Generate forward returns with varying relationships
    forward_return = (
        0.3 * trend_factor +           # Strong positive relationship
        0.1 * momentum_factor +        # Weak positive relationship  
        -0.2 * mean_reversion_factor + # Negative relationship
        np.random.normal(0, 0.5, n_samples)  # Noise
    )
    
    df = pd.DataFrame({
        'trend_factor': trend_factor,
        'momentum_factor': momentum_factor,
        'mean_reversion_factor': mean_reversion_factor,
        'forward_return': forward_return
    })
    
    print(f"Generated {len(df)} samples")
    
    # Check individual factor
    tau, quantile_df = live_monotonicity(df, 'trend_factor', 'forward_return')
    print(f"\nTrend Factor Analysis:")
    print(f"  Kendall's τ: {tau:.3f}")
    print(f"  Quantile analysis shape: {quantile_df.shape}")
    
    # Check multiple factors
    factors = ['trend_factor', 'momentum_factor', 'mean_reversion_factor']
    results = check_multiple_factors(df, factors, 'forward_return')
    
    print(f"\nMultiple Factor Analysis:")
    for factor, result in results.items():
        status = result.get("status", "UNKNOWN")
        tau = result.get("tau", 0.0)
        print(f"  {factor}: τ={tau:.3f}, status={status}")
    
    # Generate alerts
    alerts = detect_monotonicity_alerts(results)
    print(f"\nAlerts:")
    if alerts:
        for alert in alerts:
            level = alert["level"]
            factor = alert["factor"]
            message = alert["message"]
            print(f"  [{level}] {factor}: {message}")
    else:
        print("  No alerts generated")
    
    # Generate full report
    report = generate_monotonicity_report(df, factors)
    print(f"\nReport Summary:")
    print(f"  Positive relationships: {report['summary']['positive_relationships']}")
    print(f"  Negative relationships: {report['summary']['negative_relationships']}")
    print(f"  Total alerts: {report['summary']['alerts_count']}")
    
    print("\nAlert if Kendall's τ turns negative for several days in a row.")
    print("Live monotonicity checking ready! ✓")

if __name__ == "__main__":
    demo_monotonicity()




