#!/usr/bin/env python3
"""
Probability Calibration + Diagnostics
Calibrates model predictions and provides reliability diagnostics
"""

import numpy as np
import pandas as pd
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss, log_loss
from typing import Callable, Tuple, Dict
import warnings
warnings.filterwarnings('ignore')

def fit_calibrator(y_prob: np.ndarray, 
                  y_true: np.ndarray, 
                  method: str = "isotonic") -> Callable[[np.ndarray], np.ndarray]:
    """
    Fit probability calibrator
    
    Args:
        y_prob: Predicted probabilities
        y_true: True binary labels
        method: Calibration method ("isotonic" or "platt")
        
    Returns:
        Calibrated probability function
    """
    if method == "isotonic":
        ir = IsotonicRegression(out_of_bounds='clip').fit(y_prob, y_true)
        return lambda p: ir.predict(p)
    
    elif method == "platt":
        lr = LogisticRegression().fit(y_prob.reshape(-1, 1), y_true)
        return lambda p: lr.predict_proba(p.reshape(-1, 1))[:, 1]
    
    else:
        raise ValueError(f"Unknown calibration method: {method}")

def reliability_bins(y_prob: np.ndarray, 
                   y_true: np.ndarray, 
                   n_bins: int = 10) -> Tuple[pd.DataFrame, float]:
    """
    Calculate reliability bins and Brier score
    
    Args:
        y_prob: Predicted probabilities
        y_true: True binary labels
        n_bins: Number of reliability bins
        
    Returns:
        Tuple of (reliability_df, brier_score)
    """
    df = pd.DataFrame({"p": y_prob, "y": y_true})
    df["bin"] = pd.qcut(df.p, q=n_bins, duplicates='drop')
    
    agg = df.groupby("bin").agg(
        p_mean=("p", "mean"),
        y_rate=("y", "mean"),
        n=("y", "size")
    ).reset_index(drop=True)
    
    brier_score = brier_score_loss(y_true, y_prob)
    
    return agg, brier_score

def expected_calibration_error(y_prob: np.ndarray, 
                             y_true: np.ndarray, 
                             n_bins: int = 10) -> float:
    """
    Calculate Expected Calibration Error (ECE)
    
    Args:
        y_prob: Predicted probabilities
        y_true: True binary labels
        n_bins: Number of bins
        
    Returns:
        ECE value
    """
    df = pd.DataFrame({"p": y_prob, "y": y_true})
    df["bin"] = pd.qcut(df.p, q=n_bins, duplicates='drop')
    
    ece = 0
    for _, group in df.groupby("bin"):
        n = len(group)
        if n > 0:
            avg_confidence = group["p"].mean()
            accuracy = group["y"].mean()
            ece += abs(avg_confidence - accuracy) * n
    
    return ece / len(df)

def calibration_diagnostics(y_prob: np.ndarray, 
                          y_true: np.ndarray,
                          calibrator: Callable = None) -> Dict:
    """
    Comprehensive calibration diagnostics
    
    Args:
        y_prob: Predicted probabilities
        y_true: True binary labels
        calibrator: Optional calibrator function
        
    Returns:
        Dictionary with calibration metrics
    """
    # Original metrics
    brier_orig = brier_score_loss(y_true, y_prob)
    ece_orig = expected_calibration_error(y_prob, y_true)
    log_loss_orig = log_loss(y_true, y_prob)
    
    # Reliability bins
    rel_bins, _ = reliability_bins(y_prob, y_true)
    
    results = {
        "original": {
            "brier_score": brier_orig,
            "ece": ece_orig,
            "log_loss": log_loss_orig,
            "reliability_bins": rel_bins
        }
    }
    
    # Calibrated metrics if calibrator provided
    if calibrator is not None:
        y_prob_cal = calibrator(y_prob)
        brier_cal = brier_score_loss(y_true, y_prob_cal)
        ece_cal = expected_calibration_error(y_prob_cal, y_true)
        log_loss_cal = log_loss(y_true, y_prob_cal)
        
        rel_bins_cal, _ = reliability_bins(y_prob_cal, y_true)
        
        results["calibrated"] = {
            "brier_score": brier_cal,
            "ece": ece_cal,
            "log_loss": log_loss_cal,
            "reliability_bins": rel_bins_cal,
            "improvement": {
                "brier_improvement": brier_orig - brier_cal,
                "ece_improvement": ece_orig - ece_cal,
                "log_loss_improvement": log_loss_orig - log_loss_cal
            }
        }
    
    return results

def demo_calibration():
    """Demonstrate probability calibration"""
    print("=== Probability Calibration Demo ===")
    
    # Generate synthetic data
    np.random.seed(42)
    n_samples = 1000
    
    # Create miscalibrated predictions
    y_true = np.random.binomial(1, 0.3, n_samples)
    
    # Simulate overconfident predictions
    y_prob_raw = np.random.beta(2, 5, n_samples)  # Biased towards lower probabilities
    y_prob_raw = np.clip(y_prob_raw, 0.01, 0.99)
    
    print(f"Samples: {n_samples}")
    print(f"True positive rate: {y_true.mean():.3f}")
    print(f"Mean predicted probability: {y_prob_raw.mean():.3f}")
    
    # Fit calibrators
    isotonic_cal = fit_calibrator(y_prob_raw, y_true, method="isotonic")
    platt_cal = fit_calibrator(y_prob_raw, y_true, method="platt")
    
    # Get calibrated probabilities
    y_prob_iso = isotonic_cal(y_prob_raw)
    y_prob_platt = platt_cal(y_prob_raw)
    
    # Diagnostics
    print("\n=== Calibration Diagnostics ===")
    
    # Original
    orig_diag = calibration_diagnostics(y_prob_raw, y_true)
    print(f"Original Brier Score: {orig_diag['original']['brier_score']:.4f}")
    print(f"Original ECE: {orig_diag['original']['ece']:.4f}")
    
    # Isotonic
    iso_diag = calibration_diagnostics(y_prob_raw, y_true, isotonic_cal)
    print(f"Isotonic Brier Score: {iso_diag['calibrated']['brier_score']:.4f}")
    print(f"Isotonic ECE: {iso_diag['calibrated']['ece']:.4f}")
    print(f"Brier Improvement: {iso_diag['calibrated']['improvement']['brier_improvement']:.4f}")
    
    # Platt
    platt_diag = calibration_diagnostics(y_prob_raw, y_true, platt_cal)
    print(f"Platt Brier Score: {platt_diag['calibrated']['brier_score']:.4f}")
    print(f"Platt ECE: {platt_diag['calibrated']['ece']:.4f}")
    print(f"Brier Improvement: {platt_diag['calibrated']['improvement']['brier_improvement']:.4f}")
    
    # Reliability bins
    print("\n=== Reliability Bins (Isotonic) ===")
    rel_bins = iso_diag['calibrated']['reliability_bins']
    print(rel_bins.to_string(index=False, float_format='%.3f'))

if __name__ == "__main__":
    demo_calibration()




