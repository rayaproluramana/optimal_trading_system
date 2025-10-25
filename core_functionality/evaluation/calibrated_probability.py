"""
Calibrated Probability Layer
============================

Implements isotonic regression and Platt scaling for score->probability mapping.
Optimizes Precision@K rather than raw Sharpe ratio.
"""

import pandas as pd
import numpy as np
import logging
from typing import Dict, List, Tuple, Optional, Union
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import precision_score, recall_score, f1_score
from sklearn.model_selection import cross_val_score
import warnings

logger = logging.getLogger(__name__)

class CalibratedProbabilityLayer:
    """Calibrated probability layer for score->probability mapping."""
    
    def __init__(self, method: str = "isotonic", cv_folds: int = 5):
        """
        Initialize calibrated probability layer.
        
        Args:
            method: Calibration method ("isotonic" or "platt")
            cv_folds: Cross-validation folds
        """
        self.method = method
        self.cv_folds = cv_folds
        self.calibrator = None
        self.is_fitted = False
        self.calibration_metrics = {}
        
    def fit(self, scores: np.ndarray, labels: np.ndarray) -> None:
        """
        Fit calibration model.
        
        Args:
            scores: Raw scores
            labels: Binary labels (0/1)
        """
        logger.info(f"Fitting {self.method} calibration model...")
        
        try:
            if self.method == "isotonic":
                self.calibrator = IsotonicRegression(out_of_bounds='clip')
                self.calibrator.fit(scores, labels)
                
            elif self.method == "platt":
                # Platt scaling using logistic regression
                self.calibrator = LogisticRegression()
                # Reshape scores for sklearn
                scores_reshaped = scores.reshape(-1, 1)
                self.calibrator.fit(scores_reshaped, labels)
                
            else:
                raise ValueError(f"Unknown calibration method: {self.method}")
            
            self.is_fitted = True
            
            # Calculate calibration metrics
            self._calculate_calibration_metrics(scores, labels)
            
            logger.info(f"Calibration model fitted successfully")
            
        except Exception as e:
            logger.error(f"Calibration fitting failed: {e}")
            raise
    
    def predict_proba(self, scores: np.ndarray) -> np.ndarray:
        """
        Predict calibrated probabilities.
        
        Args:
            scores: Raw scores
            
        Returns:
            Calibrated probabilities
        """
        if not self.is_fitted:
            raise ValueError("Calibration model not fitted")
        
        try:
            if self.method == "isotonic":
                probabilities = self.calibrator.transform(scores)
                
            elif self.method == "platt":
                scores_reshaped = scores.reshape(-1, 1)
                probabilities = self.calibrator.predict_proba(scores_reshaped)[:, 1]
            
            # Ensure probabilities are in [0, 1]
            probabilities = np.clip(probabilities, 0.0, 1.0)
            
            return probabilities
            
        except Exception as e:
            logger.error(f"Probability prediction failed: {e}")
            raise
    
    def _calculate_calibration_metrics(self, scores: np.ndarray, labels: np.ndarray) -> None:
        """Calculate calibration metrics."""
        try:
            # Get calibrated probabilities
            probabilities = self.predict_proba(scores)
            
            # Calculate calibration metrics
            self.calibration_metrics = {
                'brier_score': self._calculate_brier_score(labels, probabilities),
                'reliability_diagram': self._calculate_reliability_diagram(probabilities, labels),
                'ece': self._calculate_expected_calibration_error(probabilities, labels),
                'mce': self._calculate_maximum_calibration_error(probabilities, labels)
            }
            
        except Exception as e:
            logger.error(f"Calibration metrics calculation failed: {e}")
    
    def _calculate_brier_score(self, labels: np.ndarray, probabilities: np.ndarray) -> float:
        """Calculate Brier score."""
        try:
            brier_score = np.mean((probabilities - labels) ** 2)
            return float(brier_score)
        except Exception as e:
            logger.error(f"Brier score calculation failed: {e}")
            return 0.0
    
    def _calculate_reliability_diagram(self, probabilities: np.ndarray, labels: np.ndarray, 
                                     n_bins: int = 10) -> Dict:
        """Calculate reliability diagram."""
        try:
            # Create bins
            bin_edges = np.linspace(0, 1, n_bins + 1)
            bin_centers = (bin_edges[:-1] + bin_edges[1:]) / 2
            
            # Calculate bin statistics
            bin_stats = []
            for i in range(n_bins):
                mask = (probabilities >= bin_edges[i]) & (probabilities < bin_edges[i + 1])
                if i == n_bins - 1:  # Include right edge for last bin
                    mask = (probabilities >= bin_edges[i]) & (probabilities <= bin_edges[i + 1])
                
                if mask.sum() > 0:
                    bin_prob = probabilities[mask].mean()
                    bin_accuracy = labels[mask].mean()
                    bin_count = mask.sum()
                    bin_stats.append({
                        'bin_center': bin_centers[i],
                        'bin_prob': bin_prob,
                        'bin_accuracy': bin_accuracy,
                        'bin_count': bin_count
                    })
            
            return {
                'bin_stats': bin_stats,
                'n_bins': n_bins
            }
            
        except Exception as e:
            logger.error(f"Reliability diagram calculation failed: {e}")
            return {}
    
    def _calculate_expected_calibration_error(self, probabilities: np.ndarray, 
                                           labels: np.ndarray, n_bins: int = 10) -> float:
        """Calculate Expected Calibration Error (ECE)."""
        try:
            bin_edges = np.linspace(0, 1, n_bins + 1)
            ece = 0.0
            
            for i in range(n_bins):
                mask = (probabilities >= bin_edges[i]) & (probabilities < bin_edges[i + 1])
                if i == n_bins - 1:
                    mask = (probabilities >= bin_edges[i]) & (probabilities <= bin_edges[i + 1])
                
                if mask.sum() > 0:
                    bin_prob = probabilities[mask].mean()
                    bin_accuracy = labels[mask].mean()
                    bin_count = mask.sum()
                    
                    ece += (bin_count / len(probabilities)) * abs(bin_prob - bin_accuracy)
            
            return float(ece)
            
        except Exception as e:
            logger.error(f"ECE calculation failed: {e}")
            return 0.0
    
    def _calculate_maximum_calibration_error(self, probabilities: np.ndarray, 
                                          labels: np.ndarray, n_bins: int = 10) -> float:
        """Calculate Maximum Calibration Error (MCE)."""
        try:
            bin_edges = np.linspace(0, 1, n_bins + 1)
            mce = 0.0
            
            for i in range(n_bins):
                mask = (probabilities >= bin_edges[i]) & (probabilities < bin_edges[i + 1])
                if i == n_bins - 1:
                    mask = (probabilities >= bin_edges[i]) & (probabilities <= bin_edges[i + 1])
                
                if mask.sum() > 0:
                    bin_prob = probabilities[mask].mean()
                    bin_accuracy = labels[mask].mean()
                    
                    mce = max(mce, abs(bin_prob - bin_accuracy))
            
            return float(mce)
            
        except Exception as e:
            logger.error(f"MCE calculation failed: {e}")
            return 0.0

class PrecisionAtKOptimizer:
    """Optimizer for Precision@K metric."""
    
    def __init__(self, k_values: List[int] = [5, 10, 20, 50]):
        """
        Initialize Precision@K optimizer.
        
        Args:
            k_values: List of K values to optimize
        """
        self.k_values = k_values
        self.optimization_results = {}
        
    def optimize_thresholds(self, 
                           scores: np.ndarray, 
                           labels: np.ndarray,
                           probabilities: np.ndarray) -> Dict[int, float]:
        """
        Optimize thresholds for different K values.
        
        Args:
            scores: Raw scores
            labels: Binary labels
            probabilities: Calibrated probabilities
            
        Returns:
            Dictionary mapping K to optimal threshold
        """
        logger.info("Optimizing thresholds for Precision@K...")
        
        optimal_thresholds = {}
        
        for k in self.k_values:
            try:
                # Find optimal threshold for this K
                threshold = self._find_optimal_threshold(probabilities, labels, k)
                optimal_thresholds[k] = threshold
                
                # Calculate metrics at optimal threshold
                precision_k = self._calculate_precision_at_k(probabilities, labels, k, threshold)
                recall_k = self._calculate_recall_at_k(probabilities, labels, k, threshold)
                
                self.optimization_results[k] = {
                    'threshold': threshold,
                    'precision': precision_k,
                    'recall': recall_k,
                    'f1': 2 * precision_k * recall_k / (precision_k + recall_k) if (precision_k + recall_k) > 0 else 0
                }
                
            except Exception as e:
                logger.error(f"Optimization failed for K={k}: {e}")
                continue
        
        logger.info(f"Threshold optimization completed for {len(optimal_thresholds)} K values")
        
        return optimal_thresholds
    
    def _find_optimal_threshold(self, probabilities: np.ndarray, labels: np.ndarray, k: int) -> float:
        """Find optimal threshold for given K."""
        try:
            # Sort by probability (descending)
            sorted_indices = np.argsort(probabilities)[::-1]
            sorted_probabilities = probabilities[sorted_indices]
            sorted_labels = labels[sorted_indices]
            
            # Calculate precision for each possible threshold
            best_precision = 0.0
            best_threshold = 0.0
            
            for i in range(min(k, len(sorted_probabilities))):
                threshold = sorted_probabilities[i]
                
                # Calculate precision at this threshold
                precision = self._calculate_precision_at_k(probabilities, labels, k, threshold)
                
                if precision > best_precision:
                    best_precision = precision
                    best_threshold = threshold
            
            return best_threshold
            
        except Exception as e:
            logger.error(f"Optimal threshold finding failed for K={k}: {e}")
            return 0.5  # Default threshold
    
    def _calculate_precision_at_k(self, probabilities: np.ndarray, labels: np.ndarray, 
                                 k: int, threshold: float) -> float:
        """Calculate precision at K for given threshold."""
        try:
            # Get top K predictions
            top_k_indices = np.argsort(probabilities)[::-1][:k]
            top_k_labels = labels[top_k_indices]
            
            # Calculate precision
            precision = np.mean(top_k_labels)
            
            return float(precision)
            
        except Exception as e:
            logger.error(f"Precision@K calculation failed: {e}")
            return 0.0
    
    def _calculate_recall_at_k(self, probabilities: np.ndarray, labels: np.ndarray, 
                              k: int, threshold: float) -> float:
        """Calculate recall at K for given threshold."""
        try:
            # Get top K predictions
            top_k_indices = np.argsort(probabilities)[::-1][:k]
            top_k_labels = labels[top_k_indices]
            
            # Calculate recall
            total_positive = np.sum(labels)
            if total_positive == 0:
                return 0.0
            
            recall = np.sum(top_k_labels) / total_positive
            
            return float(recall)
            
        except Exception as e:
            logger.error(f"Recall@K calculation failed: {e}")
            return 0.0

class CalibratedSignalProcessor:
    """Main processor for calibrated signal processing."""
    
    def __init__(self, calibration_method: str = "isotonic", k_values: List[int] = [5, 10, 20, 50]):
        """
        Initialize calibrated signal processor.
        
        Args:
            calibration_method: Calibration method
            k_values: K values for Precision@K optimization
        """
        self.calibration_method = calibration_method
        self.k_values = k_values
        
        self.calibrator = CalibratedProbabilityLayer(calibration_method)
        self.optimizer = PrecisionAtKOptimizer(k_values)
        
        self.is_fitted = False
        self.optimal_thresholds = {}
        
    def fit(self, signals_df: pd.DataFrame, labels_df: pd.DataFrame) -> None:
        """
        Fit calibration model and optimize thresholds.
        
        Args:
            signals_df: DataFrame with signals and scores
            labels_df: DataFrame with labels
        """
        logger.info("Fitting calibrated signal processor...")
        
        try:
            # Extract scores and labels
            scores = signals_df['score'].values
            labels = labels_df['label'].values
            
            # Fit calibrator
            self.calibrator.fit(scores, labels)
            
            # Get calibrated probabilities
            probabilities = self.calibrator.predict_proba(scores)
            
            # Optimize thresholds
            self.optimal_thresholds = self.optimizer.optimize_thresholds(scores, labels, probabilities)
            
            self.is_fitted = True
            
            logger.info("Calibrated signal processor fitted successfully")
            
        except Exception as e:
            logger.error(f"Signal processor fitting failed: {e}")
            raise
    
    def process_signals(self, signals_df: pd.DataFrame, target_k: int = 10) -> pd.DataFrame:
        """
        Process signals with calibrated probabilities.
        
        Args:
            signals_df: DataFrame with signals
            target_k: Target K for Precision@K
            
        Returns:
            DataFrame with calibrated probabilities and rankings
        """
        if not self.is_fitted:
            raise ValueError("Signal processor not fitted")
        
        try:
            # Get scores
            scores = signals_df['score'].values
            
            # Get calibrated probabilities
            probabilities = self.calibrator.predict_proba(scores)
            
            # Get optimal threshold for target K
            threshold = self.optimal_thresholds.get(target_k, 0.5)
            
            # Create processed signals
            processed_signals = signals_df.copy()
            processed_signals['calibrated_probability'] = probabilities
            processed_signals['passes_threshold'] = probabilities >= threshold
            processed_signals['rank'] = np.argsort(probabilities)[::-1]
            
            # Add calibration metrics
            processed_signals['brier_score'] = self.calibrator.calibration_metrics.get('brier_score', 0.0)
            processed_signals['ece'] = self.calibrator.calibration_metrics.get('ece', 0.0)
            processed_signals['mce'] = self.calibrator.calibration_metrics.get('mce', 0.0)
            
            return processed_signals
            
        except Exception as e:
            logger.error(f"Signal processing failed: {e}")
            raise
    
    def get_calibration_report(self) -> Dict:
        """Get comprehensive calibration report."""
        try:
            report = {
                'calibration_method': self.calibration_method,
                'is_fitted': self.is_fitted,
                'calibration_metrics': self.calibrator.calibration_metrics,
                'optimal_thresholds': self.optimal_thresholds,
                'optimization_results': self.optimizer.optimization_results
            }
            
            return report
            
        except Exception as e:
            logger.error(f"Calibration report generation failed: {e}")
            return {}

def run_calibration_experiment(signals_df: pd.DataFrame, 
                              labels_df: pd.DataFrame,
                              calibration_method: str = "isotonic",
                              k_values: List[int] = [5, 10, 20, 50]) -> Dict:
    """
    Run calibration experiment.
    
    Args:
        signals_df: DataFrame with signals
        labels_df: DataFrame with labels
        calibration_method: Calibration method
        k_values: K values for optimization
        
    Returns:
        Dictionary with calibration results
    """
    logger.info("Starting calibration experiment...")
    
    # Initialize processor
    processor = CalibratedSignalProcessor(calibration_method, k_values)
    
    # Fit processor
    processor.fit(signals_df, labels_df)
    
    # Process signals
    processed_signals = processor.process_signals(signals_df, target_k=10)
    
    # Get calibration report
    calibration_report = processor.get_calibration_report()
    
    logger.info("Calibration experiment completed")
    
    return {
        'processed_signals': processed_signals,
        'calibration_report': calibration_report,
        'processor': processor
    }

if __name__ == "__main__":
    # Example usage
    # Create mock data
    n_signals = 1000
    signals_df = pd.DataFrame({
        'score': np.random.uniform(0, 100, n_signals),
        'symbol': [f'STOCK_{i}' for i in range(n_signals)],
        'date': pd.date_range('2025-01-01', periods=n_signals, freq='D')
    })
    
    labels_df = pd.DataFrame({
        'label': np.random.choice([0, 1], n_signals, p=[0.7, 0.3])
    })
    
    results = run_calibration_experiment(signals_df, labels_df)
    print("Calibration experiment completed!")
