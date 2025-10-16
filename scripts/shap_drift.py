#!/usr/bin/env python3
"""
Feature-drift Triage using SHAP - Which factor is hurting?
Add SHAP-distribution drift to attribute the drift to specific features.
"""

import numpy as np
import pandas as pd
from typing import Dict, List, Any, Optional
from pathlib import Path
import warnings
warnings.filterwarnings('ignore')

def psi_calculation(ref_values: np.ndarray, cur_values: np.ndarray, bins: int = 10) -> float:
    """
    Calculate Population Stability Index (PSI) between two distributions
    
    Args:
        ref_values: Reference (baseline) values
        cur_values: Current values
        bins: Number of bins for histogram
        
    Returns:
        PSI value
    """
    # Create bins based on reference distribution
    bin_edges = np.percentile(ref_values, np.linspace(0, 100, bins + 1))
    bin_edges[0] = -np.inf
    bin_edges[-1] = np.inf
    
    # Calculate histograms
    ref_hist, _ = np.histogram(ref_values, bins=bin_edges)
    cur_hist, _ = np.histogram(cur_values, bins=bin_edges)
    
    # Convert to proportions
    ref_prop = ref_hist.astype(float) / (ref_hist.sum() + 1e-12)
    cur_prop = cur_hist.astype(float) / (cur_hist.sum() + 1e-12)
    
    # Add small epsilon to avoid log(0)
    ref_prop = np.maximum(ref_prop, 1e-12)
    cur_prop = np.maximum(cur_prop, 1e-12)
    
    # Calculate PSI
    psi = np.sum((cur_prop - ref_prop) * np.log(cur_prop / ref_prop))
    
    return float(psi)

def shap_psi(ref_shap: pd.DataFrame, cur_shap: pd.DataFrame, bins: int = 10) -> pd.Series:
    """
    Calculate PSI for SHAP values across features
    
    Args:
        ref_shap: Reference SHAP values (rows=samples, columns=features)
        cur_shap: Current SHAP values (same structure)
        bins: Number of bins for PSI calculation
        
    Returns:
        Series with PSI values per feature, sorted descending
    """
    psi_results = {}
    
    # Get common features
    common_features = set(ref_shap.columns) & set(cur_shap.columns)
    
    for feature in common_features:
        ref_values = ref_shap[feature].values
        cur_values = cur_shap[feature].values
        
        # Skip if not enough data
        if len(ref_values) < 10 or len(cur_values) < 10:
            continue
            
        psi_val = psi_calculation(ref_values, cur_values, bins)
        psi_results[feature] = psi_val
    
    return pd.Series(psi_results, name="psi").sort_values(ascending=False)

def feature_drift_analysis(ref_shap: pd.DataFrame, 
                          cur_shap: pd.DataFrame,
                          threshold_high: float = 0.25,
                          threshold_medium: float = 0.10) -> Dict[str, Any]:
    """
    Comprehensive feature drift analysis
    
    Args:
        ref_shap: Reference SHAP values
        cur_shap: Current SHAP values
        threshold_high: High drift threshold
        threshold_medium: Medium drift threshold
        
    Returns:
        Dictionary with drift analysis results
    """
    # Calculate PSI for each feature
    psi_series = shap_psi(ref_shap, cur_shap)
    
    if len(psi_series) == 0:
        return {"error": "No common features found"}
    
    # Categorize drift levels
    high_drift = psi_series[psi_series >= threshold_high]
    medium_drift = psi_series[(psi_series >= threshold_medium) & (psi_series < threshold_high)]
    low_drift = psi_series[psi_series < threshold_medium]
    
    # Get top drifting features
    top_3_drift = psi_series.head(3)
    
    # Calculate summary statistics
    summary = {
        "timestamp": pd.Timestamp.now().isoformat(),
        "total_features": len(psi_series),
        "high_drift_count": len(high_drift),
        "medium_drift_count": len(medium_drift),
        "low_drift_count": len(low_drift),
        "max_psi": float(psi_series.max()),
        "mean_psi": float(psi_series.mean()),
        "median_psi": float(psi_series.median()),
        "top_3_drifting": {
            "features": top_3_drift.index.tolist(),
            "psi_values": top_3_drift.values.tolist()
        },
        "high_drift_features": {
            "features": high_drift.index.tolist(),
            "psi_values": high_drift.values.tolist()
        },
        "drift_severity": "HIGH" if len(high_drift) > 0 else ("MEDIUM" if len(medium_drift) > 0 else "LOW"),
        "probation_candidates": high_drift.index.tolist()[:3]  # Top 3 for probation
    }
    
    # Add detailed PSI breakdown
    summary["psi_breakdown"] = psi_series.to_dict()
    
    return summary

def generate_drift_alerts(drift_analysis: Dict[str, Any]) -> List[Dict[str, str]]:
    """
    Generate alerts based on drift analysis
    
    Args:
        drift_analysis: Results from feature_drift_analysis
        
    Returns:
        List of alert dictionaries
    """
    alerts = []
    
    if "error" in drift_analysis:
        return [{"level": "ERROR", "message": drift_analysis["error"]}]
    
    severity = drift_analysis["drift_severity"]
    high_drift_count = drift_analysis["high_drift_count"]
    top_features = drift_analysis["top_3_drifting"]["features"]
    
    if severity == "HIGH":
        alerts.append({
            "level": "CRITICAL",
            "message": f"HIGH DRIFT DETECTED: {high_drift_count} features above threshold. "
                      f"Top drifting: {', '.join(top_features[:3])}"
        })
    elif severity == "MEDIUM":
        alerts.append({
            "level": "WARNING", 
            "message": f"MEDIUM DRIFT DETECTED in features: {', '.join(top_features[:3])}"
        })
    else:
        alerts.append({
            "level": "INFO",
            "message": f"LOW DRIFT: Feature distributions stable. Max PSI: {drift_analysis['max_psi']:.3f}"
        })
    
    # Add probation recommendations
    probation_candidates = drift_analysis["probation_candidates"]
    if probation_candidates:
        alerts.append({
            "level": "ACTION",
            "message": f"RECOMMEND PROBATION for features: {', '.join(probation_candidates)}"
        })
    
    return alerts

def save_drift_report(drift_analysis: Dict[str, Any], 
                     alerts: List[Dict[str, str]],
                     output_path: str = "outputs/feature_drift_report.json") -> None:
    """
    Save drift analysis report
    
    Args:
        drift_analysis: Drift analysis results
        alerts: Generated alerts
        output_path: Output file path
    """
    report = {
        "drift_analysis": drift_analysis,
        "alerts": alerts,
        "generated_at": pd.Timestamp.now().isoformat()
    }
    
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    
    with open(output_path, 'w') as f:
        import json
        json.dump(report, f, indent=2)

def load_shap_data(shap_file: str) -> Optional[pd.DataFrame]:
    """
    Load SHAP data from file
    
    Args:
        shap_file: Path to SHAP data file
        
    Returns:
        DataFrame with SHAP values or None if not found
    """
    try:
        if Path(shap_file).exists():
            if shap_file.endswith('.parquet'):
                return pd.read_parquet(shap_file)
            elif shap_file.endswith('.csv'):
                return pd.read_csv(shap_file, index_col=0)
            else:
                # Try parquet first, then CSV
                try:
                    return pd.read_parquet(shap_file)
                except:
                    return pd.read_csv(shap_file, index_col=0)
        else:
            print(f"SHAP file not found: {shap_file}")
            return None
    except Exception as e:
        print(f"Error loading SHAP data from {shap_file}: {e}")
        return None

def run_feature_drift_monitoring(ref_shap_file: str = "outputs/reference_shap.parquet",
                                cur_shap_file: str = "outputs/current_shap.parquet") -> Dict[str, Any]:
    """
    Run complete feature drift monitoring
    
    Args:
        ref_shap_file: Path to reference SHAP values
        cur_shap_file: Path to current SHAP values
        
    Returns:
        Complete drift monitoring results
    """
    # Load SHAP data
    ref_shap = load_shap_data(ref_shap_file)
    cur_shap = load_shap_data(cur_shap_file)
    
    if ref_shap is None or cur_shap is None:
        return {"error": "Could not load SHAP data"}
    
    # Run drift analysis
    drift_analysis = feature_drift_analysis(ref_shap, cur_shap)
    
    if "error" in drift_analysis:
        return drift_analysis
    
    # Generate alerts
    alerts = generate_drift_alerts(drift_analysis)
    
    # Save report
    save_drift_report(drift_analysis, alerts)
    
    return {
        "drift_analysis": drift_analysis,
        "alerts": alerts,
        "status": "completed"
    }

def demo_shap_drift():
    """Demonstrate SHAP drift monitoring"""
    print("=== SHAP Feature Drift Monitoring Demo ===")
    
    # Generate sample SHAP data
    np.random.seed(42)
    n_samples = 1000
    feature_names = ['momentum', 'mean_reversion', 'quality', 'volatility', 'size', 'profitability']
    
    # Reference SHAP values (baseline)
    ref_shap = pd.DataFrame(
        np.random.normal(0, 0.1, (n_samples, len(feature_names))),
        columns=feature_names
    )
    
    # Current SHAP values with some drift
    cur_shap = pd.DataFrame(
        np.random.normal([0.05, -0.02, 0.03, 0.1, 0.01, -0.01], 0.1, (n_samples, len(feature_names))),
        columns=feature_names
    )
    
    print(f"Reference SHAP shape: {ref_shap.shape}")
    print(f"Current SHAP shape: {cur_shap.shape}")
    
    # Calculate PSI
    psi_results = shap_psi(ref_shap, cur_shap)
    print(f"\nPSI Results (sorted by drift):")
    for feature, psi_val in psi_results.items():
        print(f"  {feature}: {psi_val:.4f}")
    
    # Run full drift analysis
    drift_analysis = feature_drift_analysis(ref_shap, cur_shap)
    print(f"\nDrift Analysis:")
    print(f"  Drift severity: {drift_analysis['drift_severity']}")
    print(f"  High drift features: {drift_analysis['high_drift_count']}")
    print(f"  Top 3 drifting: {', '.join(drift_analysis['top_3_drifting']['features'])}")
    
    # Generate alerts
    alerts = generate_drift_alerts(drift_analysis)
    print(f"\nAlerts:")
    for alert in alerts:
        print(f"  [{alert['level']}] {alert['message']}")
    
    print(f"\nProbation candidates: {', '.join(drift_analysis['probation_candidates'])}")
    print("Send top-3 PSI features to your probation logic or to a 'de-emphasis' overlay.")
    
    print("\nSHAP drift monitoring ready! ✓")

if __name__ == "__main__":
    demo_shap_drift()




