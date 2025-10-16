#!/usr/bin/env python3
"""
Clean ML System - Single Responsibility Component
================================================

This module takes the clean feature matrix and trains a model to produce
a single, unified prediction score. No hard-coded logic, no fallbacks,
no lookahead bias.

Architecture:
- Single responsibility: ML training and prediction only
- PIT-safe: No future data usage
- Deterministic: No random or fallback logic
- Unified output: Single prediction score per symbol/date
"""

import logging
import pandas as pd
import numpy as np
from typing import Dict, List, Optional, Any, Tuple
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import Ridge
from sklearn.model_selection import TimeSeriesSplit
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import mean_squared_error, r2_score
import warnings

# Suppress warnings for cleaner output
warnings.filterwarnings("ignore")

logger = logging.getLogger(__name__)


class CleanMLSystem:
    """
    Clean ML system that produces unified prediction scores.

    No hard-coded logic, no fallbacks, no lookahead bias.
    Uses proper time series validation and produces single scores.
    """

    def __init__(self, model_type: str = "ridge"):
        """
        Initialize clean ML system.

        Args:
            model_type: Type of model to use ("ridge", "random_forest")
        """
        self.model_type = model_type
        self.model = None
        # Use Pipeline to prevent scaler leakage
        from sklearn.pipeline import Pipeline
        self.scaler_pipeline = Pipeline([
            ('scaler', StandardScaler()),
            ('model', None)  # Will be set during training
        ])
        self.is_trained = False

        logger.info(f"CleanMLSystem initialized with {model_type} model")

    def train(self, X: pd.DataFrame, y: pd.Series, validation_split: float = 0.2) -> Dict[str, Any]:
        """
        Train the ML model with proper time series validation.

        Args:
            X: Feature matrix
            y: Target variable (returns)
            validation_split: Fraction of data to use for validation

        Returns:
            Dictionary with training metrics
        """
        logger.info("Training clean ML model...")

        # Validate inputs
        if X.empty or y.empty:
            raise ValueError("Feature matrix and target variable cannot be empty")

        if len(X) != len(y):
            raise ValueError("Feature matrix and target variable must have same length")

        # Remove any remaining NaN values
        X_clean = X.fillna(0)
        y_clean = y.fillna(0)

        # Time series split for validation
        n_samples = len(X_clean)
        split_idx = int(n_samples * (1 - validation_split))

        X_train = X_clean.iloc[:split_idx]
        X_val = X_clean.iloc[split_idx:]
        y_train = y_clean.iloc[:split_idx]
        y_val = y_clean.iloc[split_idx:]

        # Scale features using Pipeline
        # Set the model in the pipeline
        if self.model_type == "ridge":
            from sklearn.linear_model import Ridge
            self.scaler_pipeline.named_steps['model'] = Ridge(alpha=1.0, random_state=42)
        elif self.model_type == "random_forest":
            from sklearn.ensemble import RandomForestRegressor
            self.scaler_pipeline.named_steps['model'] = RandomForestRegressor(n_estimators=100, random_state=42, max_depth=10)
        else:
            raise ValueError(f"Unknown model type: {self.model_type}")
        
        # Train the pipeline
        self.scaler_pipeline.fit(X_train, y_train)
        
        # Get predictions
        y_pred_train = self.scaler_pipeline.predict(X_train)
        y_pred_val = self.scaler_pipeline.predict(X_val)

        # Calculate metrics
        train_mse = mean_squared_error(y_train, y_pred_train)
        val_mse = mean_squared_error(y_val, y_pred_val)
        train_r2 = r2_score(y_train, y_pred_train)
        val_r2 = r2_score(y_val, y_pred_val)

        self.is_trained = True

        metrics = {
            "train_mse": train_mse,
            "val_mse": val_mse,
            "train_r2": train_r2,
            "val_r2": val_r2,
            "n_features": X_clean.shape[1],
            "n_train_samples": len(X_train),
            "n_val_samples": len(X_val),
        }

        logger.info(f"✅ Model trained successfully")
        logger.info(f"   - Train R²: {train_r2:.4f}")
        logger.info(f"   - Val R²: {val_r2:.4f}")
        logger.info(f"   - Val MSE: {val_mse:.6f}")

        # Store model reference for compatibility
        self.model = self.scaler_pipeline.named_steps['model']
        self.is_trained = True

        return metrics

    def predict(self, X: pd.DataFrame) -> pd.Series:
        """
        Generate predictions using trained model.

        Args:
            X: Feature matrix

        Returns:
            Series with predictions
        """
        if not self.is_trained:
            raise ValueError("Model must be trained before making predictions")

        # Clean features and generate predictions using pipeline
        X_clean = X.fillna(0)
        predictions = self.scaler_pipeline.predict(X_clean)

        return pd.Series(predictions, index=X.index, name="ml_score")

    def get_feature_importance(self) -> pd.Series:
        """
        Get feature importance scores.

        Returns:
            Series with feature importance
        """
        if not self.is_trained:
            raise ValueError("Model must be trained before getting feature importance")

        if hasattr(self.model, "feature_importances_"):
            return pd.Series(self.model.feature_importances_, name="importance")
        elif hasattr(self.model, "coef_"):
            return pd.Series(np.abs(self.model.coef_), name="importance")
        else:
            logger.warning("Model does not support feature importance")
            return pd.Series()


def create_clean_ml_system(model_type: str = "ridge") -> CleanMLSystem:
    """
    Factory function to create clean ML system.

    Args:
        model_type: Type of model to use

    Returns:
        CleanMLSystem instance
    """
    return CleanMLSystem(model_type)


def test_clean_ml_system():
    """Test the clean ML system."""
    logger.info("Testing Clean ML System...")

    # Create test data
    np.random.seed(42)
    n_samples = 1000
    n_features = 20

    # Generate synthetic features
    X = pd.DataFrame(
        np.random.randn(n_samples, n_features), columns=[f"feature_{i}" for i in range(n_features)]
    )

    # Generate synthetic target (returns) with some signal
    y = pd.Series(
        0.1 * X.iloc[:, 0]
        + 0.05 * X.iloc[:, 1]
        + 0.02 * X.iloc[:, 2]
        + np.random.randn(n_samples) * 0.1,
        name="returns",
    )

    try:
        # Create and train ML system
        ml_system = create_clean_ml_system("ridge")

        # Train model
        metrics = ml_system.train(X, y)

        # Validate training metrics
        assert metrics["train_r2"] > 0, "Training R² should be positive"
        assert metrics["val_r2"] > 0, "Validation R² should be positive"
        assert metrics["n_features"] == n_features, "Should have correct number of features"

        # Generate predictions
        predictions = ml_system.predict(X)

        # Validate predictions
        assert len(predictions) == len(X), "Predictions should match input length"
        assert not predictions.isnull().any(), "Predictions should not have NaN values"

        # Get feature importance
        importance = ml_system.get_feature_importance()
        assert len(importance) == n_features, "Importance should match number of features"

        logger.info("✅ Clean ML System test PASSED!")
        logger.info(f"   - Model type: {ml_system.model_type}")
        logger.info(f"   - Training R²: {metrics['train_r2']:.4f}")
        logger.info(f"   - Validation R²: {metrics['val_r2']:.4f}")
        logger.info(f"   - Number of features: {metrics['n_features']}")

        return True

    except Exception as e:
        logger.error(f"❌ Clean ML System test FAILED: {e}")
        import traceback

        traceback.print_exc()
        return False


if __name__ == "__main__":
    # Setup logging
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    )

    # Test the ML system
    success = test_clean_ml_system()

    if success:
        logger.info("🎉 Clean ML System implementation successful!")
    else:
        logger.error("💥 Clean ML System implementation failed!")
        exit(1)
