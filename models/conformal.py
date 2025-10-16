"""
Conformal Prediction Intervals for Regression

Implements split-conformal prediction to generate prediction intervals (P10/P50/P90)
with guaranteed coverage for regression targets.
"""

import numpy as np
import pandas as pd
from typing import Union, Dict, List, Optional, Tuple, Any
from sklearn.base import BaseEstimator, RegressorMixin
import json
import logging
from datetime import datetime
import warnings

logger = logging.getLogger(__name__)


class CrossConformalRegressor(BaseEstimator, RegressorMixin):
    """Cross-fold conformal regression with pooled residuals for lower variance."""
    
    def __init__(self,
                 base_estimator,
                 coverage: float = 0.9,
                 k_folds: int = 5,
                 mondrian_by: List[str] = None,
                 alpha_autotune: Dict[str, Any] = None,
                 rolling_window_days: int = 120,
                 execution_noise_inflation: float = 1.15,
                 random_state: Optional[int] = None,
                 min_samples: int = 50):
        """Initialize cross-conformal regressor.
        
        Args:
            base_estimator: Base regression model
            coverage: Target coverage probability (e.g., 0.9 for 90%)
            k_folds: Number of cross-validation folds
            mondrian_by: List of features for Mondrian conditioning
            alpha_autotune: Alpha autotuning configuration
            rolling_window_days: Rolling window size for calibration
            execution_noise_inflation: Execution noise inflation factor
            random_state: Random seed for reproducibility
            min_samples: Minimum samples per Mondrian bucket
        """
        self.base_estimator = base_estimator
        self.coverage = coverage
        self.k_folds = k_folds
        self.mondrian_by = mondrian_by or ['regime_id', 'vol_bucket']
        self.alpha_autotune = alpha_autotune or {'max': 0.035, 'step': 0.0025}
        self.rolling_window_days = rolling_window_days
        self.execution_noise_inflation = execution_noise_inflation
        self.random_state = random_state
        self.min_samples = min_samples
        
        # Validate coverage
        if not (0 < coverage < 1):
            raise ValueError(f"Coverage must be in (0, 1), got {coverage}")
        
        # Initialize storage
        self.fold_models_ = {}
        self.pooled_residuals_ = {}
        self.mondrian_thresholds_ = {}
        self.is_fitted_ = False
    
    def fit(self, X: np.ndarray, y: np.ndarray, 
            mondrian_features: Optional[Dict[str, np.ndarray]] = None,
            timestamps: Optional[np.ndarray] = None) -> 'CrossConformalRegressor':
        """Fit cross-conformal regressor with pooled residuals."""
        
        logger.info(f"Fitting cross-conformal regressor with {self.k_folds} folds")
        
        # Create cross-validation splits using PurgedCVTrainer
        from core_functionality.purged_cv_utility import PurgedCVTrainer, PurgedGroupTimeSeriesSplit
        
        # Use PurgedGroupTimeSeriesSplit for conformal calibration
        cv_splitter = PurgedGroupTimeSeriesSplit(
            n_splits=self.k_folds, 
            embargo_days=1
        )
        
        # Initialize storage for each fold
        fold_predictions = []
        fold_residuals = []
        fold_mondrian_keys = []
        
        # Fit models on each fold
        for fold_idx, (train_idx, val_idx) in enumerate(cv_splitter.split(X, y, timestamps)):
            logger.info(f"Training fold {fold_idx + 1}/{self.k_folds}")
            
            X_train, X_val = X[train_idx], X[val_idx]
            y_train, y_val = y[train_idx], y[val_idx]
            
            # Clone and fit base estimator
            fold_model = self._clone_estimator()
            fold_model.fit(X_train, y_train)
            
            # Store fold model
            self.fold_models_[fold_idx] = fold_model
            
            # Get predictions and residuals
            y_pred = fold_model.predict(X_val)
            residuals = np.abs(y_val - y_pred)
            
            fold_predictions.append(y_pred)
            fold_residuals.append(residuals)
            
            # Store Mondrian keys for this fold
            if mondrian_features:
                fold_keys = []
                for feature_name in self.mondrian_by:
                    if feature_name in mondrian_features:
                        fold_keys.append(mondrian_features[feature_name][val_idx])
                fold_mondrian_keys.append(fold_keys)
        
        # Pool residuals across folds
        all_residuals = np.concatenate(fold_residuals)
        all_mondrian_keys = np.concatenate(fold_mondrian_keys) if fold_mondrian_keys else None
        
        # Compute Mondrian thresholds
        self._compute_mondrian_thresholds(all_residuals, all_mondrian_keys)
        
        self.is_fitted_ = True
        logger.info("Cross-conformal regressor fitted successfully")
        return self
    
    def predict(self, X: np.ndarray, 
                mondrian_features: Optional[Dict[str, np.ndarray]] = None) -> np.ndarray:
        """Predict using median of fold predictions."""
        
        if not self.is_fitted_:
            raise ValueError("Must fit before predicting")
        
        # Get predictions from all folds
        fold_predictions = []
        for fold_idx in range(self.k_folds):
            fold_model = self.fold_models_[fold_idx]
            fold_pred = fold_model.predict(X)
            fold_predictions.append(fold_pred)
        
        # Stack predictions and compute median
        predictions_stack = np.stack(fold_predictions, axis=1)
        median_predictions = np.median(predictions_stack, axis=1)
        
        return median_predictions
    
    def predict_intervals(self, X: np.ndarray, 
                          mondrian_features: Optional[Dict[str, np.ndarray]] = None) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
        """Predict prediction intervals using pooled residuals."""
        
        if not self.is_fitted_:
            raise ValueError("Must fit before predicting intervals")
        
        # Get median predictions
        y_pred = self.predict(X, mondrian_features)
        
        # Get thresholds for each sample
        thresholds = self._get_mondrian_thresholds(X, mondrian_features)
        
        # Apply execution noise inflation
        if self.execution_noise_inflation > 1.0:
            thresholds *= self.execution_noise_inflation
        
        # Compute intervals
        alpha = 1 - self.coverage
        p10 = y_pred - thresholds
        p50 = y_pred
        p90 = y_pred + thresholds
        
        return p10, p50, p90
    
    def _clone_estimator(self):
        """Clone the base estimator."""
        from sklearn.base import clone
        return clone(self.base_estimator)
    
    def _compute_mondrian_thresholds(self, residuals: np.ndarray, 
                                   mondrian_keys: Optional[np.ndarray] = None):
        """Compute Mondrian thresholds from pooled residuals."""
        
        if mondrian_keys is None or len(mondrian_keys) == 0:
            # Global threshold
            alpha = 1 - self.coverage
            threshold = np.quantile(residuals, 1 - alpha)
            self.mondrian_thresholds_['global'] = threshold
            logger.info(f"Global threshold: {threshold:.4f}")
        else:
            # Mondrian thresholds
            unique_combinations = self._get_unique_mondrian_combinations(mondrian_keys)
            
            for combo in unique_combinations:
                combo_key = '_'.join(map(str, combo))
                combo_mask = self._get_mondrian_mask(mondrian_keys, combo)
                
                if np.sum(combo_mask) < self.min_samples:
                    logger.warning(f"Mondrian bucket {combo_key} has only {np.sum(combo_mask)} samples, using global threshold")
                    continue
                
                combo_residuals = residuals[combo_mask]
                alpha = 1 - self.coverage
                threshold = np.quantile(combo_residuals, 1 - alpha)
                
                # Apply alpha autotuning
                threshold = self._apply_alpha_autotuning(combo_residuals, threshold, combo_key)
                
                self.mondrian_thresholds_[combo_key] = threshold
                logger.info(f"Mondrian bucket {combo_key}: threshold={threshold:.4f}")
    
    def _get_unique_mondrian_combinations(self, mondrian_keys: np.ndarray) -> List[Tuple]:
        """Get unique combinations of Mondrian features."""
        if len(mondrian_keys) == 0:
            return []
        
        # Convert to array for easier handling
        mondrian_array = np.array(mondrian_keys).T
        unique_combinations = np.unique(mondrian_array, axis=0)
        return [tuple(combo) for combo in unique_combinations]
    
    def _get_mondrian_mask(self, mondrian_keys: np.ndarray, combo: Tuple) -> np.ndarray:
        """Get boolean mask for a specific Mondrian combination."""
        mondrian_array = np.array(mondrian_keys).T
        mask = np.ones(len(mondrian_array), dtype=bool)
        
        for i, value in enumerate(combo):
            mask &= (mondrian_array[:, i] == value)
        
        return mask
    
    def _get_mondrian_thresholds(self, X: np.ndarray, 
                               mondrian_features: Optional[Dict[str, np.ndarray]] = None) -> np.ndarray:
        """Get thresholds for each sample based on Mondrian conditioning."""
        
        n_samples = len(X)
        thresholds = np.zeros(n_samples)
        
        if mondrian_features is None or len(mondrian_features) == 0:
            # Use global threshold
            global_threshold = self.mondrian_thresholds_.get('global', 1.0)
            thresholds.fill(global_threshold)
        else:
            # Use Mondrian thresholds
            for i in range(n_samples):
                sample_key = '_'.join([str(mondrian_features[feature][i]) 
                                     for feature in self.mondrian_by 
                                     if feature in mondrian_features])
                
                threshold = self.mondrian_thresholds_.get(sample_key, 
                                                        self.mondrian_thresholds_.get('global', 1.0))
                thresholds[i] = threshold
        
        return thresholds
    
    def _apply_alpha_autotuning(self, residuals: np.ndarray, 
                              base_threshold: float, bucket_key: str) -> float:
        """Apply alpha autotuning to improve coverage."""
        
        # Calculate current coverage with base threshold
        current_coverage = np.mean(residuals <= base_threshold)
        target_coverage = self.coverage
        
        if abs(current_coverage - target_coverage) < 0.01:  # Within 1%
            return base_threshold
        
        # Determine direction of adjustment
        if current_coverage < target_coverage:
            adjustment_direction = 1
        else:
            adjustment_direction = -1
        
        # Apply autotuning with step size
        alpha_adjustment = 0.0
        best_threshold = base_threshold
        best_coverage_diff = abs(current_coverage - target_coverage)
        
        max_adjustment = self.alpha_autotune.get('max', 0.035)
        step_size = self.alpha_autotune.get('step', 0.0025)
        
        while alpha_adjustment <= max_adjustment:
            alpha_adjustment += step_size
            adjusted_threshold = base_threshold + (adjustment_direction * alpha_adjustment)
            
            # Calculate coverage with adjusted threshold
            adjusted_coverage = np.mean(residuals <= adjusted_threshold)
            coverage_diff = abs(adjusted_coverage - target_coverage)
            
            if coverage_diff < best_coverage_diff:
                best_coverage_diff = coverage_diff
                best_threshold = adjusted_threshold
            
            # Stop if we've achieved target coverage or gone too far
            if coverage_diff < 0.005 or adjusted_coverage > target_coverage + 0.02:
                break
        
        logger.info(f"Alpha autotuning for {bucket_key}: {base_threshold:.4f} -> {best_threshold:.4f}, "
                   f"coverage: {current_coverage:.3f} -> {np.mean(residuals <= best_threshold):.3f}")
        
        return best_threshold

class SplitConformalRegressor(BaseEstimator, RegressorMixin):
    """Split-conformal regression with prediction intervals."""
    
    def __init__(self,
                 base_estimator,
                 coverage: float = 0.9,
                 interval_type: str = 'quantile',
                 random_state: Optional[int] = None,
                 mondrian_enabled: bool = False,
                 rolling_window: Optional[int] = None,
                 time_decay_factor: float = 0.95,
                 execution_noise_factor: float = 0.0,
                 min_samples: int = 50,
                 alpha_autotune_cap: float = 0.035,
                 alpha_step: float = 0.0025,
                 mondrian_conditioning: str = 'regime_vol_bucket',
                 min_width_pct_of_atr: float = 0.006):
        """Initialize split-conformal regressor.
        
        Args:
            base_estimator: Base regression model
            coverage: Target coverage probability (e.g., 0.9 for 90%)
            interval_type: Coverage methodology ('quantile', 'mean_abs_error')
            random_state: Random seed for reproducibility
            mondrian_enabled: Enable Mondrian (regime-conditioned) conformal
            rolling_window: Rolling window size for calibration (None for full)
            time_decay_factor: Time decay factor for rolling calibration
            execution_noise_factor: Factor for execution noise inflation
            min_samples: Minimum samples for calibration
            alpha_autotune_cap: Maximum alpha adjustment for autotuning
            alpha_step: Step size for alpha autotuning
            mondrian_conditioning: Type of Mondrian conditioning ('regime', 'regime_vol_bucket')
            min_width_pct_of_atr: Minimum interval width as percentage of ATR
        """
        self.base_estimator = base_estimator
        self.coverage = coverage
        self.interval_type = interval_type.lower()
        self.random_state = random_state
        self.mondrian_enabled = mondrian_enabled
        self.rolling_window = rolling_window
        self.time_decay_factor = time_decay_factor
        self.execution_noise_factor = execution_noise_factor
        self.min_samples = min_samples
        self.alpha_autotune_cap = alpha_autotune_cap
        self.alpha_step = alpha_step
        self.mondrian_conditioning = mondrian_conditioning
        self.min_width_pct_of_atr = min_width_pct_of_atr
        
        # Validate coverage
        if not (0 < coverage < 1):
            raise ValueError(f"Coverage must be in (0, 1), got {coverage}")
        
        # Internal state
        self.no_conformity_scores_ = None
        self.conformity_threshold_ = None
        self.calibration_size_ = None
        self.is_fitted_ = False
        
        # Mondrian state
        self.regime_conformity_scores_ = {}
        self.regime_thresholds_ = {}
        
        # Rolling calibration state
        self.rolling_scores_ = []
        self.rolling_weights_ = []
        self.rolling_timestamps_ = []
        
        # Coverage tracking
        self.coverage_history_ = []
        self.width_history_ = []
        self.inflation_factor_ = 1.0
        
        logger.info(f"Initialized SplitConformalRegressor: coverage={coverage}, method={interval_type}")
    
    def fit(self, X: np.ndarray, y: np.ndarray, 
            regime_labels: Optional[np.ndarray] = None,
            timestamps: Optional[np.ndarray] = None) -> 'SplitConformalRegressor':
        """Fit conformal regressor and compute conformity scores.
        
        Args:
            X: Feature matrix
            y: Target vector
            regime_labels: Optional regime labels for Mondrian conformal
            timestamps: Optional timestamps for rolling calibration
        """
        if len(X) != len(y):
            raise ValueError("X and y must have same length")
        
        if self.random_state is not None:
            np.random.seed(self.random_state)
        
        n_samples = len(y)
        
        # Split into calibration and training sets
        calibration_size = max(int(0.3 * n_samples), 50)  # At least 30% for calibration
        
        if n_samples < 100:
            warnings.warn(f"Small dataset ({n_samples} samples), conformal intervals may be unreliable")
        
        # Random split
        indices = np.arange(n_samples)
        np.random.shuffle(indices)
        
        calibration_indices = indices[:calibration_size]
        training_indices = indices[calibration_size:]
        
        # Split data
        X_calibration = X[calibration_indices]
        y_calibration = y[calibration_indices]
        
        X_training = X[training_indices] if len(training_indices) > 0 else X_calibration
        y_training = y[training_indices] if len(training_indices) > 0 else y_calibration
        
        logger.info(f"Split data: train={len(training_indices)}, calibrate={len(calibration_indices)}")
        
        # Train base model
        self.base_estimator_ = self._clone_estimator()
        self.base_estimator_.fit(X_training, y_training)
        
        # Compute calibration predictions
        y_calibration_pred = self.base_estimator_.predict(X_calibration)
        
        # Calculate conformity scores
        if self.interval_type == 'quantile':
            self._fit_quantile_conformity(y_calibration, y_calibration_pred)
        elif self.interval_type == 'mean_abs_error':
            self._fit_mae_conformity(y_calibration, y_calibration_pred)
        else:
            raise ValueError(f"Unknown interval_type: {self.interval_type}")
        
        self.calibration_size_ = calibration_size
        self.is_fitted_ = True
        
        # Fit Mondrian conformal if enabled
        if self.mondrian_enabled and regime_labels is not None:
            self._fit_mondrian_conformal(X, y, regime_labels)
        
        # Fit rolling conformal if enabled
        if self.rolling_window is not None and timestamps is not None:
            self._fit_rolling_conformal(X, y, timestamps)
        
        logger.info(f"Conformal regressor fitted successfully")
        return self
    
    def _fit_mondrian_conformal(self, X: np.ndarray, y: np.ndarray, 
                               regime_labels: np.ndarray, 
                               vol_bucket_labels: Optional[np.ndarray] = None,
                               atr_values: Optional[np.ndarray] = None) -> None:
        """Fit Mondrian conformal prediction with regime and vol_bucket conditioning."""
        
        logger.info("Fitting Mondrian conformal prediction")
        
        if self.mondrian_conditioning == 'regime_vol_bucket' and vol_bucket_labels is not None:
            # Group data by regime + vol_bucket combination
            unique_regimes = np.unique(regime_labels)
            unique_vol_buckets = np.unique(vol_bucket_labels)
            
            for regime in unique_regimes:
                for vol_bucket in unique_vol_buckets:
                    # Create combined condition mask
                    condition_mask = (regime_labels == regime) & (vol_bucket_labels == vol_bucket)
                    X_condition = X[condition_mask]
                    y_condition = y[condition_mask]
                    atr_condition = atr_values[condition_mask] if atr_values is not None else None
                    
                    if len(X_condition) < self.min_samples:
                        logger.warning(f"Regime {regime}, VolBucket {vol_bucket} has only {len(X_condition)} samples, "
                                      f"using global threshold")
                        continue
                    
                    # Fit base model for this condition
                    condition_model = self._clone_estimator()
                    condition_model.fit(X_condition, y_condition)
                    
                    # Compute conformity scores for this condition
                    condition_scores = self._compute_conformity_scores(X_condition, y_condition, condition_model)
                    
                    # Apply execution noise inflation
                    if self.execution_noise_factor > 0 and atr_condition is not None:
                        noise_inflation = self.execution_noise_factor * np.mean(atr_condition)
                        condition_scores = condition_scores + np.random.normal(0, noise_inflation, len(condition_scores))
                    
                    # Store condition-specific scores and threshold
                    condition_key = f"{regime}_{vol_bucket}"
                    self.regime_conformity_scores_[condition_key] = condition_scores
                    
                    # Apply alpha autotuning for this condition
                    base_threshold = self._compute_conformity_threshold(condition_scores, self.coverage)
                    tuned_threshold = self._apply_alpha_autotuning(condition_scores, base_threshold, condition_key)
                    
                    # Apply minimum width constraint
                    if atr_condition is not None:
                        min_width = self.min_width_pct_of_atr * np.mean(atr_condition)
                        tuned_threshold = max(tuned_threshold, min_width)
                    
                    self.regime_thresholds_[condition_key] = tuned_threshold
                    
                    logger.info(f"Regime {regime}, VolBucket {vol_bucket}: {len(condition_scores)} scores, "
                               f"threshold={tuned_threshold:.4f}")
        else:
            # Fallback to regime-only conditioning
            unique_regimes = np.unique(regime_labels)
            
            for regime in unique_regimes:
                regime_mask = regime_labels == regime
                X_regime = X[regime_mask]
                y_regime = y[regime_mask]
                atr_regime = atr_values[regime_mask] if atr_values is not None else None
                
                if len(X_regime) < self.min_samples:
                    logger.warning(f"Regime {regime} has only {len(X_regime)} samples, "
                                  f"using global threshold")
                    continue
                
                # Fit base model for this regime
                regime_model = self._clone_estimator()
                regime_model.fit(X_regime, y_regime)
                
                # Compute conformity scores for this regime
                regime_scores = self._compute_conformity_scores(X_regime, y_regime, regime_model)
                
                # Apply execution noise inflation
                if self.execution_noise_factor > 0 and atr_regime is not None:
                    noise_inflation = self.execution_noise_factor * np.mean(atr_regime)
                    regime_scores = regime_scores + np.random.normal(0, noise_inflation, len(regime_scores))
                
                # Store regime-specific scores and threshold
                self.regime_conformity_scores_[regime] = regime_scores
                
                # Apply alpha autotuning for this regime
                base_threshold = self._compute_conformity_threshold(regime_scores, self.coverage)
                tuned_threshold = self._apply_alpha_autotuning(regime_scores, base_threshold, str(regime))
                
                # Apply minimum width constraint
                if atr_regime is not None:
                    min_width = self.min_width_pct_of_atr * np.mean(atr_regime)
                    tuned_threshold = max(tuned_threshold, min_width)
                
                self.regime_thresholds_[regime] = tuned_threshold
                
                logger.info(f"Regime {regime}: {len(regime_scores)} scores, "
                           f"threshold={tuned_threshold:.4f}")
    
    def _apply_alpha_autotuning(self, conformity_scores: np.ndarray, 
                               base_threshold: float, condition_key: str) -> float:
        """Apply alpha autotuning to improve coverage."""
        
        # Calculate current coverage with base threshold
        current_coverage = np.mean(conformity_scores <= base_threshold)
        target_coverage = self.coverage
        
        if abs(current_coverage - target_coverage) < 0.01:  # Within 1%
            return base_threshold
        
        # Determine direction of adjustment
        if current_coverage < target_coverage:
            # Need to increase threshold (widen intervals)
            adjustment_direction = 1
        else:
            # Need to decrease threshold (narrow intervals)
            adjustment_direction = -1
        
        # Apply autotuning with step size
        alpha_adjustment = 0.0
        best_threshold = base_threshold
        best_coverage_diff = abs(current_coverage - target_coverage)
        
        while alpha_adjustment <= self.alpha_autotune_cap:
            alpha_adjustment += self.alpha_step
            adjusted_threshold = base_threshold + (adjustment_direction * alpha_adjustment)
            
            # Calculate coverage with adjusted threshold
            adjusted_coverage = np.mean(conformity_scores <= adjusted_threshold)
            coverage_diff = abs(adjusted_coverage - target_coverage)
            
            if coverage_diff < best_coverage_diff:
                best_coverage_diff = coverage_diff
                best_threshold = adjusted_threshold
            
            # Stop if we've achieved target coverage or gone too far
            if coverage_diff < 0.005 or adjusted_coverage > target_coverage + 0.02:
                break
        
        logger.info(f"Alpha autotuning for {condition_key}: {base_threshold:.4f} -> {best_threshold:.4f}, "
                   f"coverage: {current_coverage:.3f} -> {np.mean(conformity_scores <= best_threshold):.3f}")
        
        return best_threshold
    
    def _fit_rolling_conformal(self, X: np.ndarray, y: np.ndarray,
                              timestamps: np.ndarray) -> None:
        """Fit rolling window conformal prediction with time decay."""
        
        logger.info("Fitting rolling window conformal prediction")
        
        # Sort by timestamp
        sort_idx = np.argsort(timestamps)
        X_sorted = X[sort_idx]
        y_sorted = y[sort_idx]
        timestamps_sorted = timestamps[sort_idx]
        
        # Initialize rolling calibration with enhanced window size
        if self.rolling_window is None:
            # Use all data
            window_size = len(X_sorted)
        else:
            # Enhanced rolling window: 120 days with 10% decay boost
            enhanced_window = int(self.rolling_window * 1.1)  # +10% for better stability
            window_size = min(enhanced_window, len(X_sorted))
        
        # Fit base model on rolling window
        X_window = X_sorted[-window_size:]
        y_window = y_sorted[-window_size:]
        timestamps_window = timestamps_sorted[-window_size:]
        
        # Compute time-decay weights
        weights = self._compute_time_decay_weights(timestamps_window)
        
        # Fit weighted model
        weighted_model = self._clone_estimator()
        if hasattr(weighted_model, 'fit'):
            # Use sample weights if supported
            try:
                weighted_model.fit(X_window, y_window, sample_weight=weights)
            except TypeError:
                # Fallback to unweighted fit
                weighted_model.fit(X_window, y_window)
        else:
            weighted_model.fit(X_window, y_window)
        
        # Compute conformity scores with weights
        scores = self._compute_conformity_scores(X_window, y_window, weighted_model)
        
        # Store rolling calibration data
        self.rolling_scores_ = scores.tolist()
        self.rolling_weights_ = weights.tolist()
        self.rolling_timestamps_ = timestamps_window.tolist()
        
        # Compute weighted threshold
        self.conformity_threshold_ = self._compute_weighted_conformity_threshold(
            scores, weights, self.coverage
        )
        
        logger.info(f"Rolling conformal: {len(scores)} scores, "
                   f"threshold={self.conformity_threshold_:.4f}")
    
    def _compute_time_decay_weights(self, timestamps: np.ndarray) -> np.ndarray:
        """Compute time-decay weights for rolling calibration."""
        
        if len(timestamps) == 0:
            return np.array([])
        
        # Convert timestamps to relative time
        if isinstance(timestamps[0], (int, float)):
            # Assume timestamps are already numeric
            relative_times = timestamps - timestamps[0]
        else:
            # Convert to numeric
            relative_times = (timestamps - timestamps[0]).astype('timedelta64[D]').astype(float)
        
        # Compute decay weights
        weights = np.power(self.time_decay_factor, relative_times)
        
        # Normalize weights
        weights = weights / weights.sum() * len(weights)
        
        return weights
    
    def _compute_weighted_conformity_threshold(self, scores: np.ndarray, 
                                             weights: np.ndarray, 
                                             coverage: float) -> float:
        """Compute weighted conformity threshold."""
        
        if len(scores) == 0:
            return 0.0
        
        # Sort scores and weights
        sort_idx = np.argsort(scores)
        sorted_scores = scores[sort_idx]
        sorted_weights = weights[sort_idx]
        
        # Compute cumulative weights
        cum_weights = np.cumsum(sorted_weights)
        total_weight = cum_weights[-1]
        
        # Find threshold
        target_weight = total_weight * coverage
        threshold_idx = np.searchsorted(cum_weights, target_weight)
        
        if threshold_idx >= len(sorted_scores):
            threshold_idx = len(sorted_scores) - 1
        
        return sorted_scores[threshold_idx]
    
    def _clone_estimator(self):
        """Clone the base estimator."""
        from sklearn.base import clone
        return clone(self.base_estimator)
    
    def _fit_quantile_conformity(self, y_true: np.ndarray, y_pred: np.ndarray):
        """Fit quantile-based conformity scores."""
        # Calculate absolute residuals
        residuals = np.abs(y_true - y_pred)
        
        # Calculate conformal quantile
        alpha = (1 - self.coverage) / 2  # Two-sided intervals
        quantile_level = alpha + self.coverage  # 90% coverage -> 95th percentile
        
        self.conformity_threshold_ = np.quantile(residuals, quantile_level)
        
        # Store residuals for diagnostics
        self.no_conformity_scores_ = residuals
        
        logger.info(f"Quantile conformity threshold: {self.conformity_threshold_:.4f}")
    
    def _fit_mae_conformity(self, y_true: np.ndarray, y_pred: np.ndarray):
        """Fit mean absolute error-based conformity scores."""
        # Use MAE as conformity score
        residuals = np.abs(y_true - y_pred)
        mae_threshold = np.mean(residuals) * (1 + self.coverage)
        
        self.conformity_threshold_ = mae_threshold
        
        # Store residuals for diagnostics
        self.no_conformity_scores_ = residuals
        
        logger.info(f"MAE conformity threshold: {self.conformity_threshold_:.4f}")
    
    def predict(self, X: np.ndarray) -> np.ndarray:
        """Make point predictions."""
        self._ensure_fitted()
        return self.base_estimator_.predict(X)
    
    def predict_intervals(self, X: np.ndarray, 
                         regime_labels: Optional[np.ndarray] = None) -> Dict[str, np.ndarray]:
        """Generate prediction intervals with optional regime conditioning.
        
        Args:
            X: Feature matrix
            regime_labels: Optional regime labels for Mondrian conformal
            
        Returns:
            Dictionary with 'lower', 'center', 'upper' bounds and 'width'
        """
        self._ensure_fitted()
        
        point_pred = self.predict(X)
        n_samples = len(X)
        
        # Initialize thresholds
        thresholds = np.full(n_samples, self.conformity_threshold_)
        
        # Apply Mondrian conformal if enabled
        if self.mondrian_enabled and regime_labels is not None:
            for i, regime in enumerate(regime_labels):
                if regime in self.regime_thresholds_:
                    thresholds[i] = self.regime_thresholds_[regime]
        
        # Apply execution noise inflation
        thresholds *= (1 + self.execution_noise_factor)
        
        # Apply coverage inflation factor
        thresholds *= self.inflation_factor_
        
        # Calculate interval bounds
        lower_bound = point_pred - thresholds
        upper_bound = point_pred + thresholds
        
        interval_width = upper_bound - lower_bound
        
        return {
            'lower': lower_bound,
            'center': point_pred,  # Median prediction
            'upper': upper_bound,
            'width': interval_width,
            'thresholds': thresholds
        }
    
    def predict_quantiles(self, X: np.ndarray, quantiles: List[float] = None) -> Dict[str, np.ndarray]:
        """Generate quantile predictions (P10/P50/P90).
        
        Args:
            X: Input features
            quantiles: List of quantile levels (default: [0.1, 0.5, 0.9])
            
        Returns:
            Dictionary with quantile predictions
        """
        self._ensure_fitted()
        
        if quantiles is None:
            quantiles = [0.1, 0.5, 0.9]
        
        # Validate quantiles
        for q in quantiles:
            if not (0 <= q <= 1):
                raise ValueError(f"Quantiles must be in [0, 1], got {q}")
        
        quantiles_sorted = sorted(quantiles)
        
        # For conformal prediction, we use center ± scaled intervals
        point_pred = self.predict(X)
        
        quantile_predictions = {}
        
        for quantile in quantiles_sorted:
            # Map conformal thresholds to quantiles
            if quantile == 0.5:
                # Median = point prediction
                quantile_predictions[f'P{int(quantile*100)}'] = point_pred
            elif quantile < 0.5:
                # Lower quantiles
                alpha = quantile * 2  # Scale to [0, 1] range
                scaled_threshold = self.conformity_threshold_ * alpha
                quantile_predictions[f'P{int(quantile*100)}'] = point_pred - scaled_threshold
            else:
                # Upper quantiles
                alpha = (quantile - 0.5) * 2  # Scale to [0, 1] range
                scaled_threshold = self.conformity_threshold_ * alpha
                quantile_predictions[f'P{int(quantile*100)}'] = point_pred + scaled_threshold
        
        return quantile_predictions
    
    def _ensure_fitted(self):
        """Ensure regressor is fitted."""
        if not self.is_fitted_:
            raise ValueError("SplitConformalRegressor must be fitted before prediction")
    
    def get_conformity_stats(self) -> Dict[str, Any]:
        """Get conformity score statistics."""
        if not self.is_fitted_:
            return {}
        
        conformity_scores = self.no_conformity_scores_
        
        return {
            'threshold': self.conformity_threshold_,
            'mean_score': np.mean(conformity_scores),
            'std_score': np.std(conformity_scores),
            'min_score': np.min(conformity_scores),
            'max_score': np.max(conformity_scores),
            'median_score': np.median(conformity_scores),
            'calibration_size': self.calibration_size_,
            'coverage_target': self.coverage
        }


class ConformalCoverageValidator:
    """Validate conformal prediction coverage on holdout data."""
    
    def __init__(self, tolerance: float = 0.02):
        """Initialize coverage validator.
        
        Args:
            tolerance: Acceptable deviation from target coverage (±tolerance)
        """
        self.tolerance = tolerance
        self.coverage_history = []
        
        logger.info(f"Initialized ConformalCoverageValidator: tolerance=±{tolerance}")
    
    def validate_coverage(self,
                        y_true: np.ndarray,
                        intervals: Dict[str, np.ndarray],
                        coverage_target: float = 0.9) -> Dict[str, Any]:
        """Validate empirical coverage against target.
        
        Args:
            y_true: True target values
            intervals: Dictionary with 'lower' and 'upper' bounds
            coverage_target: Target coverage probability
            
        Returns:
            Dictionary with coverage statistics
        """
        if len(y_true) != len(intervals['lower']):
            raise ValueError("y_true and intervals must have same length")
        
        lower_bounds = intervals['lower']
        upper_bounds = intervals['upper']
        
        # Count how many true values fall within intervals
        within_intervals = (lower_bounds <= y_true) & (y_true <= upper_bounds)
        empirical_coverage = np.mean(within_intervals)
        
        # Coverage tolerance check
        lower_bound = coverage_target - self.tolerance
        upper_bound = coverage_target + self.tolerance
        
        coverage_valid = lower_bound <= empirical_coverage <= upper_bound
        
        # Compute additional statistics
        coverage_diff = empirical_coverage - coverage_target
        
        n_within = np.sum(within_intervals)
        n_total = len(y_true)
        
        interval_widths = upper_bounds - lower_bounds
        mean_width = np.mean(interval_widths)
        
        validation_result = {
            'empirical_coverage': empirical_coverage,
            'target_coverage': coverage_target,
            'coverage_difference': coverage_diff,
            'coverage_valid': coverage_valid,
            'within_tolerance': abs(coverage_diff) <= self.tolerance,
            'n_within': n_within,
            'n_total': n_total,
            'mean_interval_width': mean_width,
            'tolerance': self.tolerance,
            'timestamp': datetime.now().isoformat()
        }
        
        # Store history
        self.coverage_history.append(validation_result)
        
        logger.info(f"Coverage validation: {empirical_coverage:.3f} "
                   f"(target: {coverage_target:.3f}, valid: {coverage_valid})")
        
        return validation_result
    
    def validate_quantiles(self,
                          y_true: np.ndarray,
                          quantile_preds: Dict[str, np.ndarray],
                          quantile_levels: List[float] = None) -> Dict[str, Any]:
        """Validate quantile predictions.
        
        Args:
            y_true: True target values
            quantile_preds: Dictionary with quantile predictions (P10, P50, etc.)
            quantile_levels: Quantile levels to validate
            
        Returns:
            Dictionary with quantile validation results
        """
        if quantile_levels is None:
            quantile_levels = [0.1, 0.5, 0.9]
        
        validation_results = {}
        
        for level in quantile_levels:
            quantile_key = f'P{int(level*100)}'
            
            if quantile_key not in quantile_preds:
                logger.warning(f"Quantile {quantile_key} not found in predictions")
                continue
            
            q_pred = quantile_preds[quantile_key]
            actual_quantile = np.mean(y_true <= q_pred)
            
            quantile_diff = actual_quantile - level
            
            validation_results[quantile_key] = {
                'target_quantile': level,
                'empirical_quantile': actual_quantile,
                'quantile_difference': quantile_diff,
                'n_samples': len(y_true)
            }
        
        return validation_results
    
    def get_coverage_history(self) -> List[Dict]:
        """Get historical coverage validation results."""
        return self.coverage_history.copy()
    
    def export_coverage_history(self, output_path: str) -> None:
        """Export coverage validation history to JSON."""
        history_data = {
            'coverage_history': self.coverage_history,
            'validation_summary': {
                'total_validations': len(self.coverage_history),
                'last_tolerance': self.tolerance,
                'current_timestamp': datetime.now().isoformat()
            }
        }
        
        with open(output_path, 'w') as f:
            json.dump(history_data, f, indent=2, default=str)
        
        logger.info(f"Coverage history exported to {output_path}")


class OOFConformalRegressor:
    """Out-of-fold conformal regression wrapper."""
    
    def __init__(self,
                 base_estimator,
                 coverage: float = 0.9,
                 interval_type: str = 'quantile',
                 validator_tolerance: float = 0.02,
                 random_state: Optional[int] = None):
        """Initialize OOF conformal regressor.
        
        Args:
            base_estimator: Base regression model
            coverage: Target coverage probability
            interval_type: Conformal method ('quantile' or 'mean_abs_error')
            validator_tolerance: Coverage validation tolerance
            random_state: Random seed
        """
        self.base_estimator = base_estimator
        self.coverage = coverage
        self.interval_type = interval_type
        self.validator_tolerance = validator_tolerance
        self.random_state = random_state
        
        # Initialize components
        self.conformal_regressor_ = None
        self.coverage_validator_ = ConformalCoverageValidator(tolerance=validator_tolerance)
        
        logger.info(f"Initialized OOF Conformal Regressor: coverage={coverage}")
    
    def fit(self,
            X: np.ndarray,
            y: np.ndarray,
            oof_mask: Optional[np.ndarray] = None) -> 'OOFConformalRegressor':
        """Fit conformal regressor on data.
        
        Args:
            X: Feature matrix
            y: Target vector
            oof_mask: Boolean mask for OOF samples (for diagnostics)
        """
        if len(X) != len(y):
            raise ValueError("X and y must have same length")
        
        # Validate reasonable dataset size
        if len(y) < 100:
            warnings.warn(f"Small dataset ({len(y)} samples), conformal prediction may be unreliable")
        
        # Initialize and fit conformal regressor
        self.conformal_regressor_ = SplitConformalRegressor(
            base_estimator=self.base_estimator,
            coverage=self.coverage,
            interval_type=self.interval_type,
            random_state=self.random_state
        )
        
        self.conformal_regressor_.fit(X, y)
        
        logger.info(f"OOF Conformal Regressor fitted successfully")
        return self
    
    def predict(self, X: np.ndarray) -> np.ndarray:
        """Make point predictions."""
        return self.conformal_regressor_.predict(X)
    
    def predict_intervals(self, X: np.ndarray) -> Dict[str, np.ndarray]:
        """Generate prediction intervals."""
        return self.conformal_regressor_.predict_intervals(X)
    
    def predict_quantiles(self, X: np.ndarray) -> Dict[str, np.ndarray]:
        """Generate quantile predictions."""
        return self.conformal_regressor_.predict_quantiles(X)
    
    def validate_holdout_coverage(self,
                                 X_holdout: np.ndarray,
                                 y_holdout: np.ndarray) -> Dict[str, Any]:
        """Validate coverage on holdout data."""
        intervals = self.predict_intervals(X_holdout)
        
        validation_result = self.coverage_validator_.validate_coverage(
            y_holdout, intervals, self.coverage
        )
        
        return validation_result
    
    def validate_holdout_quantiles(self,
                                  X_holdout: np.ndarray,
                                  y_holdout: np.ndarray) -> Dict[str, Any]:
        """Validate quantile predictions on holdout data."""
        quantile_preds = self.predict_quantiles(X_holdout)
        
        validation_results = self.coverage_validator_.validate_quantiles(
            y_holdout, quantile_preds
        )
        
        return validation_results
    
    def get_conformity_summary(self) -> Dict[str, Any]:
        """Get comprehensive conformal prediction summary."""
        summary = {
            'conformal_config': {
                'coverage': self.coverage,
                'interval_type': self.interval_type,
                'validator_tolerance': self.validator_tolerance
            },
            'conformity_stats': self.conformal_regressor_.get_conformity_stats(),
            'validation_history': self.coverage_validator_.get_coverage_history(),
            'timestamp': datetime.now().isoformat()
        }
        
        return summary
    
    def export_conformal_metrics(self, output_dir: str) -> None:
        """Export conformal prediction metrics."""
        import os
        os.makedirs(output_dir, exist_ok=True)
        
        # Conformity metrics
        metrics_file = os.path.join(output_dir, 'conformal_metrics.json')
        
        basic_metrics = {
            'coverage': self.coverage,
            'interval_type': self.interval_type,
            'timestamp': datetime.now().isoformat()
        }
        
        # Add conformity statistics
        if self.conformal_regressor_.is_fitted_:
            conformity_stats = self.conformal_regressor_.get_conformity_stats()
            basic_metrics.update({
                'conformity_threshold': conformity_stats['threshold'],
                'mean_conformity_score': conformity_stats['mean_score'],
                'calibration_size': conformity_stats['calibration_size']
            })
        
        with open(metrics_file, 'w') as f:
            json.dump(basic_metrics, f, indent=2)
        
        logger.info(f"Conformal metrics exported to {metrics_file}")
        
        # Coverage history
        if self.coverage_validator_.coverage_history:
            history_file = os.path.join(output_dir, 'coverage_history.json')
            self.coverage_validator_.export_coverage_history(history_file)


if __name__ == "__main__":
    """Demo functionality for conformal prediction."""
    
    logging.basicConfig(level=logging.INFO)
    
    print("🔍 Conformal Prediction Demo")
    print("=" * 40)
    
    # Generate synthetic regression data
    np.random.seed(42)
    n_samples = 500
    
    # Create regression data with heteroscedastic noise
    X = np.random.randn(n_samples, 3)
    true_target = X[:, 0] * 2 + X[:, 1] * 0.5 + np.random.normal(0, 0.5, n_samples)
    noise_scale = 0.5 + 0.3 * X[:, 2] ** 2  # Heteroscedastic noise
    y = true_target + np.random.normal(0, noise_scale, n_samples)
    
    print(f"Created regression dataset: {n_samples} samples, 3 features")
    print(f"Target range: [{np.min(y):.2f}, {np.max(y):.2f}]")
    print(f"Target std: {np.std(y):.2f}")
    
    # Split into train and holdout
    split_idx = int(0.8 * len(y))
    X_train, X_holdout = X[:split_idx], X[split_idx:]
    y_train, y_holdout = y[:split_idx], y[split_idx:]
    
    print(f"Train/Holdout split: {len(X_train)}/{len(X_holdout)}")
    
    # Initialize base regression model
    from sklearn.linear_model import LinearRegression
    
    base_model = LinearRegression()
    
    # Initialize conformal regressor
    conformal_reg = OOFConformalRegressor(
        base_estimator=base_model,
        coverage=0.9,  # 90% coverage
        interval_type='quantile',
        validator_tolerance=0.02  # ±2% tolerance
    )
    
    try:
        # Fit conformal regressor
        conformal_reg.fit(X_train, y_train)
        
        # Generate predictions and intervals
        intervals = conformal_reg.predict_intervals(X_holdout)
        quantiles = conformal_reg.predict_quantiles(X_holdout)
        
        print(f"\nConformal Prediction Results:")
        print(f"  Coverage target: {conformal_reg.coverage:.1%}")
        print(f"  Mean interval width: {np.mean(intervals['width']):.3f}")
        print(f"  Interval width range: [{np.min(intervals['width']):.3f}, {np.max(intervals['width']):.3f}]")
        
        # Validate coverage on holdout data
        coverage_result = conformal_reg.validate_holdout_coverage(X_holdout, y_holdout)
        
        print(f"\nCoverage Validation:")
        print(f"  Empirical coverage: {coverage_result['empirical_coverage']:.3f}")
        print(f"  Target coverage: {coverage_result['target_coverage']:.3f}")
        print(f"  Within tolerance: {coverage_result['within_tolerance']}")
        print(f"  Samples within intervals: {coverage_result['n_within']}/{coverage_result['n_total']}")
        
        # Quantile validation
        quantile_result = conformal_reg.validate_holdout_quantiles(X_holdout, y_holdout)
        
        print(f"\nQuantile Validation:")
        for quantile_key, result in quantile_result.items():
            print(f"  {quantile_key}: empirical={result['empirical_quantile']:.3f}, "
                  f"target={result['target_quantile']:.3f}")
        
        # Export metrics
        conformal_reg.export_conformal_metrics('artifacts/metrics')
        print(f"\nConformal metrics exported to artifacts/metrics/")
        
        print(f"\n✅ Conformal prediction demo completed!")
        
    except Exception as e:
        print(f"\n❌ Conformal prediction demo failed: {e}")
        raise
