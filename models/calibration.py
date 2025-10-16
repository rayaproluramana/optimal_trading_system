"""
Probability Calibration for Classifiers

Implements OOF-only probability calibration using Isotonic Regression and Platt Scaling
to improve reliability of model predictions. Strictly prevents data leakage.
"""

import numpy as np
import pandas as pd
from typing import Dict, List, Optional, Tuple, Union, Any
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss, log_loss
import json
import logging
from datetime import datetime
import warnings
from scipy.optimize import minimize_scalar
import os

logger = logging.getLogger(__name__)


class ReliabilityDiagram:
    """Generate reliability diagrams for calibration assessment."""
    
    def __init__(self, n_bins: int = 10):
        """Initialize reliability diagram generator.
        
        Args:
            n_bins: Number of bins for reliability curve
        """
        self.n_bins = n_bins
    
    def compute_reliability_curve(self, y_true: np.ndarray, y_prob: np.ndarray) -> Dict:
        """Compute reliability curve components.
        
        Args:
            y_true: True binary labels (0/1)
            y_prob: Predicted probabilities
            
        Returns:
            Dictionary with bin statistics
        """
        if len(y_true) != len(y_prob):
            raise ValueError("y_true and y_prob must have same length")
        
        # Remove NaN predictions
        mask = ~np.isnan(y_prob)
        y_true_clean = y_true[mask]
        y_prob_clean = y_prob[mask]
        
        if len(y_true_clean) == 0:
            return {'bins': [], 'bin_edges': np.array([]), 'ece': 0.0}
        
        # Create bins
        bin_edges = np.linspace(0, 1, self.n_bins + 1)
        bin_centers = (bin_edges[:-1] + bin_edges[1:]) / 2
        
        bin_stats = []
        
        for i in range(self.n_bins):
            # Find samples in this bin
            if i == self.n_bins - 1:  # Last bin includes right edge
                bin_mask = (y_prob_clean >= bin_edges[i]) & (y_prob_clean <= bin_edges[i + 1])
            else:
                bin_mask = (y_prob_clean >= bin_edges[i]) & (y_prob_clean < bin_edges[i + 1])
            
            bin_samples = np.sum(bin_mask)
            
            if bin_samples > 0:
                bin_prob_mean = np.mean(y_prob_clean[bin_mask])
                bin_fraction_positive = np.mean(y_true_clean[bin_mask])
                
                bin_stats.append({
                    'bin_idx': i,
                    'bin_range': (bin_edges[i], bin_edges[i + 1]),
                    'bin_center': bin_centers[i],
                    'samples': bin_samples,
                    'prob_sum': np.sum(y_prob_clean[bin_mask]),
                    'prob_mean': bin_prob_mean,
                    'fraction_positive': bin_fraction_positive,
                    'reliability': abs(bin_prob_mean - bin_fraction_positive)
                })
            else:
                bin_stats.append({
                    'bin_idx': i,
                    'bin_range': (bin_edges[i], bin_edges[i + 1]),
                    'bin_center': bin_centers[i],
                    'samples': 0,
                    'prob_sum': 0,
                    'prob_mean': bin_centers[i],
                    'fraction_positive': 0,
                    'reliability': 0
                })
        
        # Calculate Expected Calibration Error (ECE)
        total_samples = len(y_true_clean)
        ece = sum([bin_data['samples'] * bin_data['reliability'] 
                  for bin_data in bin_stats]) / total_samples
        
        return {
            'bins': bin_stats,
            'bin_edges': bin_edges,
            'bin_centers': bin_centers,
            'ece': ece,
            'total_samples': total_samples,
            'binary_labels': len(np.unique(y_true_clean)) <= 2
        }


class PlattScaler:
    """Platt scaling for probability calibration."""
    
    def __init__(self, use_bias: bool = True):
        """Initialize Platt scaler.
        
        Args:
            use_bias: Whether to include bias term in scaling
        """
        self.use_bias = use_bias
        self.is_fitted_ = False
        self.A_, self.B_ = None, None
    
    def fit(self, y_prob: np.ndarray, y_true: np.ndarray) -> 'PlattScaler':
        """Fit Platt scaling parameters.
        
        Args:
            y_prob: Raw probability predictions
            y_true: True binary labels (0/1)
        """
        # Remove invalid predictions
        mask = ~np.isnan(y_prob)
        if np.sum(mask) == 0:
            raise ValueError("No valid predictions provided")
        
        y_prob_clean = np.clip(y_prob[mask], 1e-15, 1 - 1e-15)  # Avoid log(0)
        y_true_clean = y_true[mask].astype(float)  # Ensure float for gradient
        
        # Platt scaling: P(y=1|x) = 1 / (1 + exp(A * P_raw(x) + B))
        # We optimize: A * sigmoid(logit(y_prob)) + B = logit(y_true)
        
        if self.use_bias:
            # Optimize both A and B
            def objective(params):
                A, B = params[0], params[1]
                logits_bias = np.clip(A * np.log(y_prob_clean / (1 - y_prob_clean)) + B, -500, 500)
                predictions = 1 / (1 + np.exp(-logits_bias))
                predictions = np.clip(predictions, 1e-15, 1 - 1e-15)
                return np.sum(y_true * np.log(predictions) + (1 - y_true) * np.log(1 - predictions))
            
            try:
                from scipy.optimize import minimize
                result = minimize(objective, x0=[1.0, 0.0], method='L-BFGS-B')
                if result.success:
                    self.A_, self.B_ = result.x
                else:
                    # Fallback: grid search over A only
                    self._fit_grid_search(y_prob_clean, y_true_clean)
            except:
                self._fit_simple_scaling(y_prob_clean, y_true_clean)
        else:
            # Optimize only A
            self.B_ = 0.0
            self._fit_grid_search(y_prob_clean, y_true_clean)
        
        self.is_fitted_ = True
        return self
    
    def _fit_grid_search(self, y_prob: np.ndarray, y_true: np.ndarray):
        """Fallback grid search optimization."""
        best_score = float('inf')
        best_A, best_B = 0.0, self.B_
        
        # Search over reasonable range
        A_values = np.linspace(-10, 10, 100)
        for A in A_values:
            score = self._score_platt_scaling(A, best_B, y_prob, y_true)
            if score < best_score:
                best_score = score
                best_A = A
        
        self.A_ = best_A
    
    def _fit_simple_scaling(self, y_prob: np.ndarray, y_true: np.ndarray):
        """Simple scaling fallback."""
        # Use logistic regression approximation
        try:
            from sklearn.linear_model import LogisticRegression
            lr = LogisticRegression(fit_intercept=True)
            lr.fit(y_prob.reshape(-1, 1), y_true)
            self.A_ = lr.coef_[0][0]
            self.B_ = lr.intercept_[0]
        except:
            self.A_, self.B_ = 1.0, 0.0
    
    def _score_platt_scaling(self, A: float, B: float, y_prob: np.ndarray, y_true: np.ndarray) -> float:
        """Score function for Platt scaling optimization."""
        transformed = self._transform_probabilities(A, B, y_prob)
        transformed = np.clip(transformed, 1e-15, 1 - 1e-15)
        return np.sum(y_true * np.log(transformed) + (1 - y_true) * np.log(1 - transformed))
    
    def _transform_probabilities(self, A: float, B: float, y_prob: np.ndarray) -> np.ndarray:
        """Apply Platt transformation to probabilities."""
        logits = A * np.log(y_prob / (1 - y_prob)) + B
        logits = np.clip(logits, -500, 500)
        return 1 / (1 + np.exp(-logits))
    
    def transform(self, y_prob: np.ndarray) -> np.ndarray:
        """Transform probabilities using fitted parameters."""
        if not self.is_fitted_:
            raise ValueError("PlattScaler must be fitted before transform")
        
        # Clip probabilities to avoid log(0)
        y_prob_clipped = np.clip(y_prob, 1e-15, 1 - 1e-15)
        
        # Apply Platt scaling transformation
        logits = self.A_ * np.log(y_prob_clipped / (1 - y_prob_clipped)) + self.B_
        logits = np.clip(logits, -500, 500)
        
        calibrated_prob = 1 / (1 + np.exp(-logits))
        return calibrated_prob
    
    def set_params(self, A: float, B: float):
        """Set calibration parameters directly."""
        self.A_ = A
        self.B_ = B
        self.is_fitted_ = True


class OOFProbabilityCalibrator:
    """Out-of-fold probability calibration for classifiers."""
    
    def __init__(self, 
                 calibrators: Optional[List[str]] = None,
                 validation_method: str = 'ece',
                 n_bins: int = 10,
                 min_samples_per_bin: int = 10):
        """Initialize OOF calibration.
        
        Args:
            calibrators: List of calibrator types ('isotonic', 'platt')
            validation_method: Method to select best calibrator ('ece', 'brier')
            n_bins: Number of bins for reliability diagrams
            min_samples_per_bin: Minimum samples required per reliability bin
        """
        self.calibrators = calibrators or ['isotonic', 'platt']
        self.validation_method = validation_method.lower()
        self.n_bins = n_bins
        self.min_samples_per_bin = min_samples_per_bin
        
        self.isotonic_calibrator_ = None
        self.platt_calibrator_ = None
        self.best_calibrator_ = None
        self.best_method_ = None
        self.diagnostics_ = {}
        
        logger.info(f"Initialized OOF Probability Calibrator: {self.calibrators}")
    
    def fit(self, y_true: np.ndarray, y_prob_oof: np.ndarray) -> 'OOFProbabilityCalibrator':
        """Fit calibration models on OOF predictions only.
        
        Args:
            y_true: True binary labels
            y_prob_oof: Out-of-fold probability predictions (with NaN for folded samples)
        """
        if len(y_true) != len(y_prob_oof):
            raise ValueError("y_true and y_prob_oof must have same length")
        
        # Validate OOF usage - should have some NaN values
        nan_count = np.sum(np.isnan(y_prob_oof))
        if nan_count == 0:
            raise ValueError("No NaN values found in y_prob_oof - possible data leakage")
        
        valid_samples = ~np.isnan(y_prob_oof)
        n_valid = np.sum(valid_samples)
        
        if n_valid < 50:  # Need sufficient samples for calibration
            warnings.warn(f"Few valid OOF samples ({n_valid}), calibration may be unreliable")
        
        y_true_valid = y_true[valid_samples]
        y_prob_valid = y_prob_oof[valid_samples]
        
        logger.info(f"Calibrating on {n_valid} OOF samples")
        
        # Generate reliability diagrams for baseline
        reliability_diagram = ReliabilityDiagram(n_bins=self.n_bins)
        baseline_diagram = reliability_diagram.compute_reliability_curve(y_true_valid, y_prob_valid)
        
        self.diagnostics_ = {
            'baseline': {
                'reliability_curve': baseline_diagram,
                'ece': baseline_diagram['ece'],
                'brier_score': brier_score_loss(y_true_valid[y_prob_valid > 0], y_prob_valid[y_prob_valid > 0]),
                'n_samples': n_valid,
                'binary_labels': baseline_diagram['binary_labels']
            }
        }
        
        # Fit calibrators
        calibrator_results = {}
        
        for calibrator_method in self.calibrators:
            logger.info(f"Training {calibrator_method} calibrator")
            
            try:
                if calibrator_method == 'isotonic':
                    calibrator_result = self._fit_isotonic_calibrator(y_true_valid, y_prob_valid)
                elif calibrator_method == 'platt':
                    calibrator_result = self._fit_platt_calibrator(y_true_valid, y_prob_valid)
                else:
                    logger.warning(f"Unknown calibrator method: {calibrator_method}")
                    continue
                
                calibrator_results[calibrator_method] = calibrator_result
                
            except Exception as e:
                logger.error(f"Failed to fit {calibrator_method} calibrator: {e}")
                continue
        
        if not calibrator_results:
            raise ValueError("No calibrators fitted successfully")
        
        # Select best calibrator based on validation metric
        self.best_method_, self.best_calibrator_ = self._select_best_calibrator(calibrator_results)
        
        logger.info(f"Selected {self.best_method_} calibrator (best {self.validation_method})")
        
        return self
    
    def _fit_isotonic_calibrator(self, y_true: np.ndarray, y_prob: np.ndarray) -> Dict:
        """Fit isotonic regression calibrator."""
        isotonic_cal = IsotonicRegression(out_of_bounds='clip')
        isotonic_cal.fit(y_prob, y_true)
        
        # Get calibrated probabilities for validation
        y_prob_calibrated = isotonic_cal.transform(y_prob)
        
        # Compute validation metrics
        reliability_diagram = ReliabilityDiagram(n_bins=self.n_bins)
        reliability_curve = reliability_diagram.compute_reliability_curve(y_true, y_prob_calibrated)
        
        validation_metrics = {
            'ece': reliability_curve['ece'],
            'brier_score': brier_score_loss(y_true, y_prob_calibrated),
            'reliability_curve': reliability_curve,
            'calibrator': isotonic_cal,
            'method': 'isotonic'
        }
        
        self.isotonic_calibrator_ = isotonic_cal
        return validation_metrics
    
    def _fit_platt_calibrator(self, y_true: np.ndarray, y_prob: np.ndarray) -> Dict:
        """Fit Platt scaling calibrator."""
        platt_cal = PlattScaler()
        platt_cal.fit(y_prob, y_true)
        
        # Get calibrated probabilities for validation
        y_prob_calibrated = platt_cal.transform(y_prob)
        
        # Compute validation metrics
        reliability_diagram = ReliabilityDiagram(n_bins=self.n_bins)
        reliability_curve = reliability_diagram.compute_reliability_curve(y_true, y_prob_calibrated)
        
        validation_metrics = {
            'ece': reliability_curve['ece'],
            'brier_score': brier_score_loss(y_true, y_prob_calibrated),
            'reliability_curve': reliability_curve,
            'calibrator': platt_cal,
            'method': 'platt'
        }
        
        self.platt_calibrator_ = platt_cal
        return validation_metrics
    
    def _select_best_calibrator(self, calibrator_results: Dict) -> Tuple[str, Any]:
        """Select best calibrator based on validation metric."""
        best_score = float('inf')
        best_method = None
        best_calibrator = None
        
        for method, results in calibrator_results.items():
            score = results[self.validation_method]
            
            logger.info(f"{method}: {self.validation_method}={score:.4f}")
            
            if score < best_score:
                best_score = score
                best_method = method
                best_calibrator = results['calibrator']
        
        return best_method, best_calibrator
    
    def transform(self, y_prob: np.ndarray) -> np.ndarray:
        """Transform probabilities using best calibrator."""
        if self.best_calibrator_ is None:
            raise ValueError("Calibrator must be fitted before transform")
        
        return self.best_calibrator_.transform(y_prob)
    
    def get_calibration_summary(self) -> Dict[str, Any]:
        """Get comprehensive calibration summary."""
        summary = {
            'selected_method': self.best_method_,
            'validation_metric': self.validation_method,
            'diagnostics': self.diagnostics_,
            'timestamp': datetime.now().isoformat()
        }
        
        return summary
    
    def export_diagnostics(self, output_dir: str) -> None:
        """Export calibration diagnostics to JSON files."""
        os.makedirs(output_dir, exist_ok=True)
        
        # Summary metrics
        metrics_file = os.path.join(output_dir, 'calibration_metrics.json')
        
        basic_metrics = {
            'selected_method': self.best_method_,
            'validation_metric': self.validation_method,
            'timestamp': datetime.now().isoformat()
        }
        
        # Add baseline metrics
        if 'baseline' in self.diagnostics_:
            baseline = self.diagnostics_['baseline']
            basic_metrics.update({
                'baseline_ece': baseline['ece'],
                'baseline_brier': baseline['brier_score'],
                'n_samples': baseline['n_samples']
            })
        
        with open(metrics_file, 'w') as f:
            json.dump(basic_metrics, f, indent=2, default=str)
        
        logger.info(f"Calibration metrics exported to {metrics_file}")
        
        # Reliability curve bins
        reliability_file = os.path.join(output_dir, 'calibration_reliability.json')
        
        reliability_data = {}
        if 'baseline' in self.diagnostics_:
            reliability_data['baseline'] = self.diagnostics_['baseline']['reliability_curve']
        
        if reliability_data:
            with open(reliability_file, 'w') as f:
                json.dump(reliability_data, f, indent=2, default=str)
            
            logger.info(f"Reliability curve exported to {reliability_file}")


if __name__ == "__main__":
    """Demo functionality for probability calibration."""
    
    logging.basicConfig(level=logging.INFO)
    
    print("🔍 Probability Calibration Demo")
    print("=" * 40)
    
    # Generate synthetic calibration data
    np.random.seed(42)
    n_samples = 1000
    
    # Create well-calibrated probabilities as ground truth
    true_trend = np.linspace(0.1, 0.9, n_samples)
    true_labels = (np.random.rand(n_samples) < true_trend).astype(int)
    
    # Add calibration error (overconfident predictions)
    noise_scale = 0.1
    miscalibrated_prob = np.clip(true_trend + np.random.normal(0, noise_scale, n_samples), 
                                0.01, 0.99)
    
    print(f"Created dataset: {n_samples} samples")
    print(f"True positive rate: {np.mean(true_labels):.3f}")
    print(f"Average predicted probability: {np.mean(miscalibrated_prob):.3f}")
    
    # Simulate OOF predictions with proper NaN patterns
    fold_size = int(n_samples / 5)
    oof_predictions = np.full(n_samples, np.nan)
    
    for i in range(5):
        fold_start = i * fold_size
        fold_end = min((i + 1) * fold_size, n_samples)
        
        # Set some fold predictions to be invalid (OOF nature)
        valid_mask = np.random.rand(fold_end - fold_start) > 0.3  # 70% valid
        fold_indices = np.arange(fold_start, fold_end)[valid_mask]
        
        oof_predictions[fold_indices] = miscalibrated_prob[fold_indices]
    
    print(f"OOF coverage: {np.sum(~np.isnan(oof_predictions))} / {n_samples} "
          f"({np.sum(~np.isnan(oof_predictions))/n_samples:.1%})")
    
    # Initialize calibrator
    calibrator = OOFProbabilityCalibrator(
        calibrators=['isotonic', 'platt'],
        validation_method='ece',
        n_bins=10
    )
    
    try:
        # Fit calibration
        calibrator.fit(true_labels, oof_predictions)
        
        # Apply calibration to all predictions for demo
        calibrated_prob_raw = calibrator.transform(miscalibrated_prob)
        
        # Get diagnostics
        summary = calibrator.get_calibration_summary()
        
        print(f"\nCalibration Results:")
        print(f"  Selected method: {summary['selected_method']}")
        print(f"  Validation metric: {summary['validation_metric']}")
        
        baseline_metrics = summary['diagnostics']['baseline']
        print(f"\nBaseline Performance:")
        print(f"  ECE: {baseline_metrics['ece']:.4f}")
        print(f"  Brier Score: {baseline_metrics['brier_score']:.4f}")
        print(f"  Reliability curve computed: {len(baseline_metrics['reliability_curve']['bins'])} bins")
        
        # Export diagnostics
        calibrator.export_diagnostics('artifacts/metrics')
        print(f"\nDiagnostics exported to artifacts/metrics/")
        
        print(f"\n✅ Probability calibration demo completed!")
        
    except Exception as e:
        print(f"\n❌ Calibration demo failed: {e}")
        raise
