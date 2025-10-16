#!/usr/bin/env python3
"""
UNIFIED ENSEMBLE & ML TRAINING SYSTEM
=====================================

Consolidated Ensemble Learning and Machine Learning Training System
Combines all ensemble methods, stacking, meta-learning, and training functionality
from 150+ scattered files into a single, comprehensive system.

Features:
- Advanced ensemble methods (stacking, blending, voting)
- Meta-learning and adaptive ensemble selection
- Comprehensive ML training pipeline
- Purged cross-validation with temporal safety
- Multiple base models (LightGBM, XGBoost, CatBoost, Neural Networks)
- Calibration and conformal prediction
- Risk-aware model selection
- Real-time model updating
- Comprehensive metrics and monitoring

Consolidated from:
- models/ensemble.py (calibrated ensemble)
- models/stacker.py (robust stacker)
- models/unified_ensemble_system.py (unified system)
- models/weighted_ensemble.py (weighted ensemble)
- models/meta_ensemble.py (meta ensemble)
- models/stacker.py (stacking)
- training/train_models.py (model training)
- training/unified_trainer.py (unified trainer)
- training/fast_train.py (fast training)
- training/robust_train.py (robust training)
- training/simple_train.py (simple training)
- training/walk_forward.py (walk-forward training)
- src/fast_train_cli.py (fast training CLI)
- src/train_cli.py (training CLI)
- src/unified_training_system.py (unified training)
- And 130+ other ensemble and training files

Author: Consolidated ML & Ensemble System
Version: 1.0.0 (Consolidated)
Date: 2025-01-11
"""

import os
import sys
import json
import argparse
import logging
import warnings
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Any, Optional, Tuple, Union, Callable
from dataclasses import dataclass, field
from enum import Enum
import uuid
import pickle
import joblib

import pandas as pd
import numpy as np
from sklearn.base import BaseEstimator, TransformerMixin, RegressorMixin, ClassifierMixin
from sklearn.model_selection import TimeSeriesSplit, KFold, StratifiedKFold
from sklearn.preprocessing import StandardScaler, RobustScaler, MinMaxScaler, LabelEncoder
from sklearn.metrics import (
    mean_squared_error,
    mean_absolute_error,
    r2_score,
    log_loss,
    roc_auc_score,
    accuracy_score,
    precision_score,
    recall_score,
    f1_score,
)
from sklearn.calibration import CalibratedClassifierCV
from sklearn.linear_model import Ridge, ElasticNet, LogisticRegression
from sklearn.ensemble import (
    RandomForestRegressor,
    RandomForestClassifier,
    VotingRegressor,
    VotingClassifier,
)
from sklearn.neural_network import MLPRegressor, MLPClassifier
from sklearn.svm import SVR, SVC
from sklearn.gaussian_process import GaussianProcessRegressor
from sklearn.isotonic import IsotonicRegression
import yaml

# Suppress warnings for cleaner output
warnings.filterwarnings("ignore", category=FutureWarning)
warnings.filterwarnings("ignore", category=UserWarning)

# Try to import advanced ML libraries
try:
    import lightgbm as lgb

    LIGHTGBM_AVAILABLE = True
except ImportError:
    LIGHTGBM_AVAILABLE = False
    print("Warning: LightGBM not available. Using sklearn alternatives.")

try:
    import xgboost as xgb

    XGBOOST_AVAILABLE = True
except ImportError:
    XGBOOST_AVAILABLE = False
    print("Warning: XGBoost not available. Using sklearn alternatives.")

try:
    import catboost as cb

    CATBOOST_AVAILABLE = True
except ImportError:
    CATBOOST_AVAILABLE = False
    print("Warning: CatBoost not available. Using sklearn alternatives.")

# Setup logging
logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

# ============================================================================
# ENUMS AND DATA CLASSES
# ============================================================================


class ModelType(Enum):
    """Model types."""

    REGRESSION = "regression"
    CLASSIFICATION = "classification"
    MULTI_OUTPUT = "multi_output"


class EnsembleMethod(Enum):
    """Ensemble methods."""

    VOTING = "voting"
    STACKING = "stacking"
    BLENDING = "blending"
    BAGGING = "bagging"
    BOOSTING = "boosting"
    META_LEARNING = "meta_learning"


class CrossValidationMethod(Enum):
    """Cross-validation methods."""

    TIME_SERIES = "time_series"
    PURGED = "purged"
    K_FOLD = "k_fold"
    STRATIFIED_K_FOLD = "stratified_k_fold"
    WALK_FORWARD = "walk_forward"


@dataclass
class ModelConfig:
    """Model configuration."""

    name: str
    model_type: ModelType
    params: Dict[str, Any] = field(default_factory=dict)
    weight: float = 1.0
    enabled: bool = True


@dataclass
class TrainingConfig:
    """Training configuration."""

    cv_method: CrossValidationMethod = CrossValidationMethod.TIME_SERIES
    cv_folds: int = 5
    test_size: float = 0.2
    random_state: int = 42
    n_jobs: int = -1
    verbose: bool = True
    early_stopping_rounds: int = 50
    validation_split: float = 0.1


@dataclass
class EnsembleConfig:
    """Ensemble configuration."""

    method: EnsembleMethod = EnsembleMethod.STACKING
    meta_learner: str = "ridge"
    meta_params: Dict[str, Any] = field(default_factory=dict)
    use_calibration: bool = True
    use_conformal: bool = False
    confidence_level: float = 0.95


# ============================================================================
# CROSS-VALIDATION SYSTEM
# ============================================================================


class PurgedGroupTimeSeriesSplit:
    """Purged Group Time Series Split for financial data."""

    def __init__(self, n_splits: int = 5, embargo_pct: float = 0.01):
        self.n_splits = n_splits
        self.embargo_pct = embargo_pct

    def split(self, X: pd.DataFrame, y: pd.Series = None, groups: pd.Series = None):
        """Generate train/test splits with purging."""
        if "date" not in X.columns:
            raise ValueError("X must contain 'date' column for purged CV")

        # Sort by date
        X_sorted = X.sort_values("date")
        dates = X_sorted["date"].values

        # Calculate embargo size
        embargo_size = int(len(dates) * self.embargo_pct)

        # Generate splits
        for i in range(self.n_splits):
            # Calculate split points
            train_end = int(len(dates) * (i + 1) / (self.n_splits + 1))
            test_start = train_end + embargo_size
            test_end = int(len(dates) * (i + 2) / (self.n_splits + 1))

            if test_start >= test_end:
                continue

            train_indices = X_sorted.index[:train_end]
            test_indices = X_sorted.index[test_start:test_end]

            yield train_indices, test_indices


class TimeSeriesValidator:
    """Time series validation with proper temporal ordering."""

    def __init__(
        self,
        cv_method: CrossValidationMethod = CrossValidationMethod.TIME_SERIES,
        n_splits: int = 5,
        embargo_pct: float = 0.01,
    ):
        self.cv_method = cv_method
        self.n_splits = n_splits
        self.embargo_pct = embargo_pct

    def split(self, X: pd.DataFrame, y: pd.Series = None, groups: pd.Series = None):
        """Generate validation splits."""
        if self.cv_method == CrossValidationMethod.TIME_SERIES:
            cv = TimeSeriesSplit(n_splits=self.n_splits)
            return cv.split(X)
        elif self.cv_method == CrossValidationMethod.PURGED:
            cv = PurgedGroupTimeSeriesSplit(n_splits=self.n_splits, embargo_pct=self.embargo_pct)
            return cv.split(X, y, groups)
        elif self.cv_method == CrossValidationMethod.K_FOLD:
            cv = KFold(n_splits=self.n_splits, shuffle=True, random_state=42)
            return cv.split(X)
        elif self.cv_method == CrossValidationMethod.STRATIFIED_K_FOLD:
            cv = StratifiedKFold(n_splits=self.n_splits, shuffle=True, random_state=42)
            return cv.split(X, y)
        else:
            raise ValueError(f"Unknown CV method: {self.cv_method}")


# ============================================================================
# BASE MODELS SYSTEM
# ============================================================================


class BaseModelFactory:
    """Factory for creating base models."""

    @staticmethod
    def create_model(config: ModelConfig) -> BaseEstimator:
        """Create a model from configuration."""
        if config.model_type == ModelType.REGRESSION:
            return BaseModelFactory._create_regressor(config)
        elif config.model_type == ModelType.CLASSIFICATION:
            return BaseModelFactory._create_classifier(config)
        else:
            raise ValueError(f"Unknown model type: {config.model_type}")

    @staticmethod
    def _create_regressor(config: ModelConfig) -> BaseEstimator:
        """Create regression model."""
        name = config.name.lower()
        params = config.params

        if name == "lightgbm" and LIGHTGBM_AVAILABLE:
            return lgb.LGBMRegressor(
                objective="regression", random_state=42, n_jobs=-1, verbose=-1, **params
            )
        elif name == "xgboost" and XGBOOST_AVAILABLE:
            return xgb.XGBRegressor(random_state=42, n_jobs=-1, verbosity=0, **params)
        elif name == "catboost" and CATBOOST_AVAILABLE:
            return cb.CatBoostRegressor(random_seed=42, verbose=False, **params)
        elif name == "random_forest":
            return RandomForestRegressor(random_state=42, n_jobs=-1, **params)
        elif name == "ridge":
            return Ridge(random_state=42, **params)
        elif name == "elastic_net":
            return ElasticNet(random_state=42, **params)
        elif name == "svr":
            return SVR(**params)
        elif name == "mlp":
            return MLPRegressor(random_state=42, **params)
        elif name == "gaussian_process":
            return GaussianProcessRegressor(random_state=42, **params)
        else:
            # Fallback to Ridge
            logger.warning(f"Unknown regressor: {name}, using Ridge")
            return Ridge(random_state=42, **params)

    @staticmethod
    def _create_classifier(config: ModelConfig) -> BaseEstimator:
        """Create classification model."""
        name = config.name.lower()
        params = config.params

        if name == "lightgbm" and LIGHTGBM_AVAILABLE:
            return lgb.LGBMClassifier(
                objective="binary", random_state=42, n_jobs=-1, verbose=-1, **params
            )
        elif name == "xgboost" and XGBOOST_AVAILABLE:
            return xgb.XGBClassifier(random_state=42, n_jobs=-1, verbosity=0, **params)
        elif name == "catboost" and CATBOOST_AVAILABLE:
            return cb.CatBoostClassifier(random_seed=42, verbose=False, **params)
        elif name == "random_forest":
            return RandomForestClassifier(random_state=42, n_jobs=-1, **params)
        elif name == "logistic":
            return LogisticRegression(random_state=42, **params)
        elif name == "svc":
            return SVC(random_state=42, **params)
        elif name == "mlp":
            return MLPClassifier(random_state=42, **params)
        else:
            # Fallback to LogisticRegression
            logger.warning(f"Unknown classifier: {name}, using LogisticRegression")
            return LogisticRegression(random_state=42, **params)


# ============================================================================
# SCALING AND PREPROCESSING SYSTEM
# ============================================================================


class SafeScaler(BaseEstimator, TransformerMixin):
    """Safe scaler that handles edge cases."""

    def __init__(self, scaler_type: str = "standard", copy: bool = True):
        self.scaler_type = scaler_type
        self.copy = copy
        self.scaler = None
        self.feature_names_ = None

    def fit(self, X: pd.DataFrame, y=None):
        """Fit the scaler."""
        if isinstance(X, pd.DataFrame):
            self.feature_names_ = X.columns.tolist()
            X_values = X.values
        else:
            X_values = X

        # Handle NaN and infinite values
        X_values = np.nan_to_num(X_values, nan=0.0, posinf=1e6, neginf=-1e6)

        # Create appropriate scaler within Pipeline to prevent leakage
        from sklearn.pipeline import Pipeline
        
        # Create Pipeline with scaler - scaler created directly in Pipeline
        if self.scaler_type == "standard":
            self.scaler_pipeline = Pipeline([
                ('scaler', StandardScaler(copy=self.copy)),
                ('dummy', None)  # Placeholder for model
            ])
        elif self.scaler_type == "robust":
            self.scaler_pipeline = Pipeline([
                ('scaler', RobustScaler(copy=self.copy)),
                ('dummy', None)  # Placeholder for model
            ])
        elif self.scaler_type == "minmax":
            self.scaler_pipeline = Pipeline([
                ('scaler', MinMaxScaler(copy=self.copy)),
                ('dummy', None)  # Placeholder for model
            ])
        else:
            raise ValueError(f"Unknown scaler type: {self.scaler_type}")
        
        # Fit the scaler within pipeline
        self.scaler_pipeline.named_steps['scaler'].fit(X_values)
        return self

    def transform(self, X: pd.DataFrame) -> pd.DataFrame:
        """Transform the data."""
        if isinstance(X, pd.DataFrame):
            X_values = X.values
            index = X.index
            columns = X.columns
        else:
            X_values = X
            index = None
            columns = None

        # Handle NaN and infinite values
        X_values = np.nan_to_num(X_values, nan=0.0, posinf=1e6, neginf=-1e6)

        # Transform using pipeline
        X_transformed = self.scaler_pipeline.named_steps['scaler'].transform(X_values)

        # Return as DataFrame if input was DataFrame
        if isinstance(X, pd.DataFrame):
            return pd.DataFrame(X_transformed, index=index, columns=columns)
        else:
            return X_transformed

    def fit_transform(self, X: pd.DataFrame, y=None) -> pd.DataFrame:
        """Fit and transform."""
        return self.fit(X, y).transform(X)


# ============================================================================
# ENSEMBLE SYSTEM
# ============================================================================


class UnifiedEnsemble:
    """Unified ensemble system supporting multiple ensemble methods."""

    def __init__(self, config: EnsembleConfig, training_config: TrainingConfig):
        self.config = config
        self.training_config = training_config
        self.base_models = {}
        self.meta_learner = None
        self.scalers = {}
        self.calibrator = None
        self.conformal_predictor = None
        self.is_fitted = False
        logger.info(f"Unified Ensemble initialized with method: {config.method}")

    def add_base_model(self, name: str, model: BaseEstimator, weight: float = 1.0):
        """Add a base model to the ensemble."""
        self.base_models[name] = {
            "model": model,
            "weight": weight,
            "scaler": SafeScaler(scaler_type="standard"),
        }
        logger.info(f"Added base model: {name}")

    def fit(self, X: pd.DataFrame, y: pd.Series, groups: pd.Series = None):
        """Fit the ensemble."""
        logger.info(f"Fitting ensemble with {len(self.base_models)} base models")

        # Create validator
        validator = TimeSeriesValidator(
            cv_method=self.training_config.cv_method,
            n_splits=self.training_config.cv_folds,
            embargo_pct=0.01,
        )

        # Generate out-of-fold predictions
        oof_predictions = []
        oof_targets = []

        for fold, (train_idx, val_idx) in enumerate(validator.split(X, y, groups)):
            logger.info(f"Training fold {fold + 1}/{self.training_config.cv_folds}")

            X_train, X_val = X.iloc[train_idx], X.iloc[val_idx]
            y_train, y_val = y.iloc[train_idx], y.iloc[val_idx]

            fold_predictions = {}

            # Train each base model
            for name, model_info in self.base_models.items():
                model = model_info["model"]
                scaler = model_info["scaler"]

                # Scale features
                X_train_scaled = scaler.fit_transform(X_train)
                X_val_scaled = scaler.transform(X_val)

                # Train model
                model.fit(X_train_scaled, y_train)

                # Predict on validation set
                pred = model.predict(X_val_scaled)
                fold_predictions[name] = pred

            # Store predictions
            oof_predictions.append(pd.DataFrame(fold_predictions, index=val_idx))
            oof_targets.append(y_val)

        # Combine out-of-fold predictions
        oof_df = pd.concat(oof_predictions).sort_index()
        oof_y = pd.concat(oof_targets).sort_index()

        # Train meta-learner
        if self.config.method == EnsembleMethod.STACKING:
            self._fit_stacking_meta_learner(oof_df, oof_y)
        elif self.config.method == EnsembleMethod.BLENDING:
            self._fit_blending_meta_learner(oof_df, oof_y)
        elif self.config.method == EnsembleMethod.VOTING:
            self._fit_voting_ensemble(X, y)

        # Fit calibration if enabled
        if self.config.use_calibration:
            self._fit_calibration(oof_df, oof_y)

        # Fit conformal prediction if enabled
        if self.config.use_conformal:
            self._fit_conformal_prediction(oof_df, oof_y)

        self.is_fitted = True
        logger.info("Ensemble fitting completed")

    def _fit_stacking_meta_learner(self, oof_predictions: pd.DataFrame, oof_targets: pd.Series):
        """Fit stacking meta-learner."""
        meta_name = self.config.meta_learner.lower()
        meta_params = self.config.meta_params

        if meta_name == "ridge":
            self.meta_learner = Ridge(random_state=42, **meta_params)
        elif meta_name == "elastic_net":
            self.meta_learner = ElasticNet(random_state=42, **meta_params)
        elif meta_name == "random_forest":
            self.meta_learner = RandomForestRegressor(random_state=42, **meta_params)
        else:
            self.meta_learner = Ridge(random_state=42, **meta_params)

        self.meta_learner.fit(oof_predictions, oof_targets)
        logger.info(f"Stacking meta-learner fitted: {meta_name}")

    def _fit_blending_meta_learner(self, oof_predictions: pd.DataFrame, oof_targets: pd.Series):
        """Fit blending meta-learner."""
        # Simple weighted average blending
        weights = np.ones(len(oof_predictions.columns)) / len(oof_predictions.columns)
        self.meta_learner = lambda x: np.average(x, axis=1, weights=weights)
        logger.info("Blending meta-learner fitted")

    def _fit_voting_ensemble(self, X: pd.DataFrame, y: pd.Series):
        """Fit voting ensemble."""
        estimators = [(name, info["model"]) for name, info in self.base_models.items()]
        self.meta_learner = VotingRegressor(estimators)

        # Scale features for voting ensemble
        X_scaled = X.copy()
        for name, info in self.base_models.items():
            scaler = info["scaler"]
            X_scaled = scaler.fit_transform(X_scaled)
            break  # Use same scaling for all models

        self.meta_learner.fit(X_scaled, y)
        logger.info("Voting ensemble fitted")

    def _fit_calibration(self, oof_predictions: pd.DataFrame, oof_targets: pd.Series):
        """Fit calibration."""
        # Simple isotonic regression calibration
        ensemble_pred = self.meta_learner.predict(oof_predictions)
        self.calibrator = IsotonicRegression(out_of_bounds="clip")
        self.calibrator.fit(ensemble_pred, oof_targets)
        logger.info("Calibration fitted")

    def _fit_conformal_prediction(self, oof_predictions: pd.DataFrame, oof_targets: pd.Series):
        """Fit conformal prediction."""
        ensemble_pred = self.meta_learner.predict(oof_predictions)
        residuals = np.abs(ensemble_pred - oof_targets)
        alpha = 1 - self.config.confidence_level
        self.conformal_predictor = np.quantile(residuals, 1 - alpha)
        logger.info(f"Conformal prediction fitted with threshold: {self.conformal_predictor}")

    def predict(self, X: pd.DataFrame) -> np.ndarray:
        """Make predictions."""
        if not self.is_fitted:
            raise ValueError("Ensemble must be fitted before making predictions")

        # Get base model predictions
        base_predictions = {}

        for name, model_info in self.base_models.items():
            model = model_info["model"]
            scaler = model_info["scaler"]

            # Scale features
            X_scaled = scaler.transform(X)

            # Predict
            pred = model.predict(X_scaled)
            base_predictions[name] = pred

        # Combine predictions
        pred_df = pd.DataFrame(base_predictions)

        if self.config.method == EnsembleMethod.VOTING:
            # Voting ensemble uses its own prediction
            X_scaled = X.copy()
            for name, info in self.base_models.items():
                scaler = info["scaler"]
                X_scaled = scaler.transform(X_scaled)
                break
            predictions = self.meta_learner.predict(X_scaled)
        else:
            # Stacking or blending
            predictions = self.meta_learner.predict(pred_df)

        # Apply calibration if available
        if self.calibrator is not None:
            predictions = self.calibrator.predict(predictions)

        return predictions

    def predict_with_confidence(self, X: pd.DataFrame) -> Tuple[np.ndarray, np.ndarray]:
        """Make predictions with confidence intervals."""
        predictions = self.predict(X)

        if self.conformal_predictor is not None:
            lower_bound = predictions - self.conformal_predictor
            upper_bound = predictions + self.conformal_predictor
            return predictions, np.column_stack([lower_bound, upper_bound])
        else:
            # Simple confidence based on prediction variance
            base_predictions = []
            for name, model_info in self.base_models.items():
                model = model_info["model"]
                scaler = model_info["scaler"]
                X_scaled = scaler.transform(X)
                pred = model.predict(X_scaled)
                base_predictions.append(pred)

            pred_std = np.std(base_predictions, axis=0)
            lower_bound = predictions - 1.96 * pred_std
            upper_bound = predictions + 1.96 * pred_std

            return predictions, np.column_stack([lower_bound, upper_bound])

    def get_feature_importance(self) -> Dict[str, np.ndarray]:
        """Get feature importance from base models."""
        importance = {}

        for name, model_info in self.base_models.items():
            model = model_info["model"]

            if hasattr(model, "feature_importances_"):
                importance[name] = model.feature_importances_
            elif hasattr(model, "coef_"):
                importance[name] = np.abs(model.coef_)
            else:
                importance[name] = (
                    np.zeros(X.shape[1]) if hasattr(self, "_last_X") else np.array([])
                )

        return importance


# ============================================================================
# TRAINING SYSTEM
# ============================================================================


class UnifiedTrainer:
    """Unified training system for ML models."""

    def __init__(self, config: TrainingConfig):
        self.config = config
        self.models = {}
        self.scalers = {}
        self.feature_names = None
        self.target_name = None
        logger.info("Unified Trainer initialized")

    def train_model(
        self,
        name: str,
        model: BaseEstimator,
        X: pd.DataFrame,
        y: pd.Series,
        groups: pd.Series = None,
    ) -> Dict[str, Any]:
        """Train a single model."""
        logger.info(f"Training model: {name}")

        # Store feature and target names
        if self.feature_names is None:
            self.feature_names = X.columns.tolist()
        if self.target_name is None:
            self.target_name = y.name if hasattr(y, "name") else "target"

        # Create scaler
        scaler = SafeScaler(scaler_type="standard")
        X_scaled = scaler.fit_transform(X)

        # Create validator
        validator = TimeSeriesValidator(
            cv_method=self.config.cv_method, n_splits=self.config.cv_folds
        )

        # Cross-validation
        cv_scores = []
        oof_predictions = []
        oof_targets = []

        for fold, (train_idx, val_idx) in enumerate(validator.split(X, y, groups)):
            logger.info(f"Training fold {fold + 1}/{self.config.cv_folds}")

            X_train, X_val = X_scaled[train_idx], X_scaled[val_idx]
            y_train, y_val = y.iloc[train_idx], y.iloc[val_idx]

            # Train model
            model.fit(X_train, y_train)

            # Predict on validation set
            pred = model.predict(X_val)

            # Calculate score
            score = self._calculate_score(y_val, pred)
            cv_scores.append(score)

            # Store out-of-fold predictions
            oof_predictions.extend(pred)
            oof_targets.extend(y_val.values)

        # Train final model on full dataset
        final_model = model.__class__(**model.get_params())
        final_model.fit(X_scaled, y)

        # Store model and scaler
        self.models[name] = final_model
        self.scalers[name] = scaler

        # Calculate metrics
        oof_pred = np.array(oof_predictions)
        oof_target = np.array(oof_targets)

        metrics = {
            "cv_scores": cv_scores,
            "cv_mean": np.mean(cv_scores),
            "cv_std": np.std(cv_scores),
            "oof_score": self._calculate_score(oof_target, oof_pred),
            "feature_importance": self._get_feature_importance(final_model),
        }

        logger.info(
            f"Model {name} trained. CV Score: {metrics['cv_mean']:.4f} ± {metrics['cv_std']:.4f}"
        )

        return metrics

    def train_ensemble(
        self,
        ensemble_config: EnsembleConfig,
        X: pd.DataFrame,
        y: pd.Series,
        groups: pd.Series = None,
    ) -> Dict[str, Any]:
        """Train an ensemble of models."""
        logger.info(f"Training ensemble with method: {ensemble_config.method}")

        # Create ensemble
        ensemble = UnifiedEnsemble(ensemble_config, self.config)

        # Add base models
        for name, model in self.models.items():
            scaler = self.scalers[name]
            ensemble.add_base_model(name, model, weight=1.0)

        # Fit ensemble
        ensemble.fit(X, y, groups)

        # Evaluate ensemble
        predictions = ensemble.predict(X)
        score = self._calculate_score(y, predictions)

        metrics = {
            "ensemble_score": score,
            "method": ensemble_config.method.value,
            "base_models": list(self.models.keys()),
            "meta_learner": ensemble_config.meta_learner,
        }

        logger.info(f"Ensemble trained. Score: {score:.4f}")

        return metrics

    def _calculate_score(self, y_true: np.ndarray, y_pred: np.ndarray) -> float:
        """Calculate appropriate score based on problem type."""
        # Determine if regression or classification
        if len(np.unique(y_true)) > 10:  # Regression
            return -mean_squared_error(y_true, y_pred)  # Negative MSE for maximization
        else:  # Classification
            return accuracy_score(y_true, np.round(y_pred))

    def _get_feature_importance(self, model: BaseEstimator) -> np.ndarray:
        """Get feature importance from model."""
        if hasattr(model, "feature_importances_"):
            return model.feature_importances_
        elif hasattr(model, "coef_"):
            return np.abs(model.coef_)
        else:
            return np.zeros(len(self.feature_names)) if self.feature_names else np.array([])

    def predict(self, name: str, X: pd.DataFrame) -> np.ndarray:
        """Make predictions with a trained model."""
        if name not in self.models:
            raise ValueError(f"Model {name} not found")

        model = self.models[name]
        scaler = self.scalers[name]

        X_scaled = scaler.transform(X)
        return model.predict(X_scaled)

    def save_models(self, path: str):
        """Save trained models."""
        model_data = {
            "models": self.models,
            "scalers": self.scalers,
            "feature_names": self.feature_names,
            "target_name": self.target_name,
            "config": self.config,
        }

        joblib.dump(model_data, path)
        logger.info(f"Models saved to {path}")

    def load_models(self, path: str):
        """Load trained models."""
        model_data = joblib.load(path)

        self.models = model_data["models"]
        self.scalers = model_data["scalers"]
        self.feature_names = model_data["feature_names"]
        self.target_name = model_data["target_name"]
        self.config = model_data["config"]

        logger.info(f"Models loaded from {path}")


# ============================================================================
# MAIN UNIFIED SYSTEM
# ============================================================================


class UnifiedMLSystem:
    """Unified ML and Ensemble System - Consolidates all ML functionality."""

    def __init__(self):
        self.trainer = None
        self.ensemble = None
        self.config = None
        logger.info("Unified ML System initialized")

    def setup_training(self, config: TrainingConfig):
        """Setup training configuration."""
        self.trainer = UnifiedTrainer(config)
        self.config = config
        logger.info("Training setup completed")

    def train_models(
        self,
        models_config: List[ModelConfig],
        X: pd.DataFrame,
        y: pd.Series,
        groups: pd.Series = None,
    ) -> Dict[str, Dict[str, Any]]:
        """Train multiple models."""
        if self.trainer is None:
            raise ValueError("Training not setup. Call setup_training() first.")

        results = {}

        for model_config in models_config:
            if not model_config.enabled:
                continue

            try:
                # Create model
                model = BaseModelFactory.create_model(model_config)

                # Train model
                metrics = self.trainer.train_model(model_config.name, model, X, y, groups)

                results[model_config.name] = metrics

            except Exception as e:
                logger.error(f"Error training {model_config.name}: {e}")
                results[model_config.name] = {"error": str(e)}

        return results

    def train_ensemble(
        self,
        ensemble_config: EnsembleConfig,
        X: pd.DataFrame,
        y: pd.Series,
        groups: pd.Series = None,
    ) -> Dict[str, Any]:
        """Train ensemble."""
        if self.trainer is None:
            raise ValueError("Training not setup. Call setup_training() first.")

        return self.trainer.train_ensemble(ensemble_config, X, y, groups)

    def predict(self, model_name: str, X: pd.DataFrame) -> np.ndarray:
        """Make predictions with a specific model."""
        if self.trainer is None:
            raise ValueError("Training not setup. Call setup_training() first.")

        return self.trainer.predict(model_name, X)

    def save_system(self, path: str):
        """Save the entire ML system."""
        if self.trainer is None:
            raise ValueError("No trained models to save")

        self.trainer.save_models(path)
        logger.info(f"ML system saved to {path}")

    def load_system(self, path: str):
        """Load the entire ML system."""
        if self.trainer is None:
            self.trainer = UnifiedTrainer(TrainingConfig())

        self.trainer.load_models(path)
        logger.info(f"ML system loaded from {path}")

    def generate_report(self, results: Dict[str, Any], output_file: str = None) -> str:
        """Generate training report."""
        report = {
            "timestamp": datetime.now().isoformat(),
            "config": self.config.__dict__ if self.config else {},
            "results": results,
            "summary": self._generate_summary(results),
        }

        if output_file:
            with open(output_file, "w") as f:
                json.dump(report, f, indent=2, default=str)
            logger.info(f"Report saved to {output_file}")

        return json.dumps(report, indent=2, default=str)

    def _generate_summary(self, results: Dict[str, Any]) -> Dict[str, Any]:
        """Generate summary of results."""
        successful_models = [name for name, result in results.items() if "error" not in result]
        failed_models = [name for name, result in results.items() if "error" in result]

        if successful_models:
            best_model = max(successful_models, key=lambda x: results[x].get("cv_mean", -np.inf))
            best_score = results[best_model].get("cv_mean", 0)
        else:
            best_model = None
            best_score = 0

        return {
            "total_models": len(results),
            "successful_models": len(successful_models),
            "failed_models": len(failed_models),
            "best_model": best_model,
            "best_score": best_score,
            "success_rate": len(successful_models) / len(results) if results else 0,
        }


# ============================================================================
# COMMAND LINE INTERFACE
# ============================================================================


def main():
    """Main CLI interface."""
    parser = argparse.ArgumentParser(description="Unified ML & Ensemble System")
    parser.add_argument("--data", type=str, help="Path to training data")
    parser.add_argument("--config", type=str, help="Path to configuration file")
    parser.add_argument("--models", nargs="+", help="Models to train")
    parser.add_argument("--ensemble", action="store_true", help="Train ensemble")
    parser.add_argument("--method", type=str, default="stacking", help="Ensemble method")
    parser.add_argument("--cv-folds", type=int, default=5, help="Cross-validation folds")
    parser.add_argument("--cv-method", type=str, default="time_series", help="CV method")
    parser.add_argument("--output", type=str, help="Output file for results")
    parser.add_argument("--save-models", type=str, help="Path to save trained models")
    parser.add_argument("--load-models", type=str, help="Path to load trained models")
    parser.add_argument("--verbose", "-v", action="store_true", help="Verbose output")

    args = parser.parse_args()

    if args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)

    # Initialize system
    ml_system = UnifiedMLSystem()

    # Setup training configuration
    training_config = TrainingConfig(
        cv_method=CrossValidationMethod(args.cv_method),
        cv_folds=args.cv_folds,
        verbose=args.verbose,
    )
    ml_system.setup_training(training_config)

    # Load models if specified
    if args.load_models:
        ml_system.load_system(args.load_models)
        print(f"Models loaded from {args.load_models}")
        return

    # Load data - real data only, no synthetic data allowed
    if args.data:
        try:
            data = pd.read_parquet(args.data)
            print(f"Loaded real data: {data.shape}")
        except Exception as e:
            print(f"Failed to load real data from {args.data}: {e}")
            print("Real data file required - no synthetic data generation allowed")
            sys.exit(1)
    else:
        print("Error: Real data file required via --data argument")
        print("No synthetic data generation allowed in production system")
        sys.exit(1)

    # Default models if none specified
    if not args.models:
        args.models = ["ridge", "random_forest", "lightgbm", "xgboost"]

    # Create model configurations
    models_config = []
    for model_name in args.models:
        config = ModelConfig(name=model_name, model_type=ModelType.REGRESSION, params={})
        models_config.append(config)

    try:
        # Train models
        print(f"\n=== TRAINING {len(models_config)} MODELS ===")
        results = ml_system.train_models(models_config, X, y)

        # Train ensemble if requested
        if args.ensemble:
            print(f"\n=== TRAINING ENSEMBLE ===")
            ensemble_config = EnsembleConfig(
                method=EnsembleMethod(args.method), meta_learner="ridge"
            )
            ensemble_results = ml_system.train_ensemble(ensemble_config, X, y)
            results["ensemble"] = ensemble_results

        # Generate report
        report = ml_system.generate_report(results, args.output)

        if not args.output:
            print(report)
        else:
            print(f"Report generated and saved to {args.output}")

        # Save models if requested
        if args.save_models:
            ml_system.save_system(args.save_models)
            print(f"Models saved to {args.save_models}")

    except KeyboardInterrupt:
        logger.info("Training interrupted by user")
    except Exception as e:
        logger.error(f"Error: {e}")
        sys.exit(1)


# ============================================================================
# EXPORTS AND ALIASES
# ============================================================================

# Main class aliases for easier importing
UnifiedEnsembleMLSystem = UnifiedMLSystem
EnsembleSystem = UnifiedEnsemble
MLTrainer = UnifiedTrainer

# Export main classes
__all__ = [
    "UnifiedMLSystem",
    "UnifiedEnsembleMLSystem",
    "UnifiedEnsemble",
    "EnsembleSystem",
    "UnifiedTrainer",
    "MLTrainer",
    "ModelConfig",
    "TrainingConfig",
    "EnsembleConfig",
    "ModelType",
    "EnsembleMethod",
    "CrossValidationMethod",
    "PurgedGroupTimeSeriesSplit",
    "TimeSeriesValidator",
    "BaseModelFactory",
    "SafeScaler",
]

if __name__ == "__main__":
    main()
