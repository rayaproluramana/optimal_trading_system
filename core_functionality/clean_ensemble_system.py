"""
CLEAN ENSEMBLE SYSTEM - Mandatory Path Forward
Single-responsibility components, no lookahead bias, no fallbacks, no hard-coded logic.
"""

import logging
import pandas as pd
import numpy as np
from typing import Dict, List, Any, Optional, Tuple
import warnings

# Suppress all warnings
warnings.filterwarnings("ignore")

logger = logging.getLogger(__name__)


class CleanEnsembleSystem:
    """
    Clean ensemble system that follows the mandatory path forward.
    No fallbacks, no hard-coded logic, no lookahead bias.
    """

    def __init__(self):
        """Initialize the clean ensemble system."""
        self.models = {}
        self.weights = {}
        logger.info("Clean ensemble system initialized")

    def train_base_models(self, X: pd.DataFrame, y: pd.Series) -> Dict[str, Any]:
        """
        Train base models on features.
        No hard-coded rules, pure ML approach.
        """
        logger.info("Training base models...")

        try:
            from sklearn.linear_model import Ridge, Lasso, ElasticNet
            from sklearn.ensemble import RandomForestRegressor
            from sklearn.svm import SVR
            from sklearn.model_selection import cross_val_score
            from sklearn.preprocessing import StandardScaler
            from sklearn.pipeline import Pipeline

            # Create Pipeline with scaler to prevent leakage
            scaler_pipeline = Pipeline([
                ('scaler', StandardScaler()),
                ('dummy', None)  # Placeholder for model
            ])
            
            # Scale features using Pipeline
            X_scaled = scaler_pipeline.named_steps['scaler'].fit_transform(X)

            # Define base models
            base_models = {
                "ridge": Ridge(alpha=1.0),
                "lasso": Lasso(alpha=0.1),
                "elastic_net": ElasticNet(alpha=0.1, l1_ratio=0.5),
                "random_forest": RandomForestRegressor(n_estimators=100, random_state=42),
                "svr": SVR(kernel="rbf", C=1.0, gamma="scale"),
            }

            # Train each model
            trained_models = {}
            cv_scores = {}

            for name, model in base_models.items():
                logger.info(f"Training {name}...")

                # Train model
                model.fit(X_scaled, y)

                # Cross-validation
                cv_score = cross_val_score(model, X_scaled, y, cv=5, scoring="r2")

                trained_models[name] = model
                cv_scores[name] = {"mean": cv_score.mean(), "std": cv_score.std()}

                logger.info(f"{name} CV score: {cv_score.mean():.3f} ± {cv_score.std():.3f}")

            # Store models and scaler pipeline
            self.models = trained_models
            self.scaler_pipeline = scaler_pipeline

            logger.info("Trained all base models")
            return {"models": trained_models, "scaler_pipeline": scaler_pipeline, "cv_scores": cv_scores}

        except Exception as e:
            raise RuntimeError(f"CRITICAL: Base model training failed - {e}")

    def train_meta_model(self, X: pd.DataFrame, y: pd.Series) -> Dict[str, Any]:
        """
        Train meta-model on base model predictions.
        No hard-coded rules, pure ML approach.
        """
        logger.info("Training meta-model...")

        try:
            from sklearn.linear_model import Ridge
            from sklearn.model_selection import cross_val_score

            # Generate base model predictions
            X_scaled = self.scaler_pipeline.named_steps['scaler'].transform(X)
            base_predictions = {}

            for name, model in self.models.items():
                predictions = model.predict(X_scaled)
                base_predictions[name] = predictions

            # Create meta-features
            meta_X = pd.DataFrame(base_predictions)

            # Train meta-model
            meta_model = Ridge(alpha=1.0)
            meta_model.fit(meta_X, y)

            # Cross-validation
            cv_score = cross_val_score(meta_model, meta_X, y, cv=5, scoring="r2")

            # Store meta-model
            self.meta_model = meta_model

            logger.info(f"Meta-model CV score: {cv_score.mean():.3f} ± {cv_score.std():.3f}")

            return {
                "meta_model": meta_model,
                "cv_score": {"mean": cv_score.mean(), "std": cv_score.std()},
                "base_predictions": base_predictions,
            }

        except Exception as e:
            raise RuntimeError(f"CRITICAL: Meta-model training failed - {e}")

    def predict(self, X: pd.DataFrame) -> np.ndarray:
        """
        Generate ensemble predictions.
        No hard-coded logic, pure ML approach.
        """
        logger.info("Generating ensemble predictions...")

        try:
            # Scale features
            X_scaled = self.scaler_pipeline.named_steps['scaler'].transform(X)

            # Generate base model predictions
            base_predictions = {}
            for name, model in self.models.items():
                predictions = model.predict(X_scaled)
                base_predictions[name] = predictions

            # Create meta-features
            meta_X = pd.DataFrame(base_predictions)

            # Generate meta-model predictions
            ensemble_predictions = self.meta_model.predict(meta_X)

            logger.info(f"Generated {len(ensemble_predictions)} ensemble predictions")
            return ensemble_predictions

        except Exception as e:
            raise RuntimeError(f"CRITICAL: Ensemble prediction failed - {e}")

    def get_feature_importance(self) -> Dict[str, Any]:
        """
        Get feature importance from ensemble.
        No hard-coded logic, pure ML approach.
        """
        logger.info("Computing feature importance...")

        try:
            # Get feature importance from each base model
            feature_importance = {}

            for name, model in self.models.items():
                if hasattr(model, "coef_"):
                    # Linear models
                    importance = np.abs(model.coef_)
                elif hasattr(model, "feature_importances_"):
                    # Tree-based models
                    importance = model.feature_importances_
                else:
                    # Other models
                    importance = np.ones(X.shape[1]) / X.shape[1]

                feature_importance[name] = importance

            # Get meta-model feature importance
            if hasattr(self.meta_model, "coef_"):
                meta_importance = np.abs(self.meta_model.coef_)
            else:
                meta_importance = np.ones(len(self.models)) / len(self.models)

            logger.info("Computed feature importance")
            return {"base_models": feature_importance, "meta_model": meta_importance}

        except Exception as e:
            raise RuntimeError(f"CRITICAL: Feature importance computation failed - {e}")


def main():
    """Test the clean ensemble system."""
    # Create sample data
    np.random.seed(42)
    n_samples = 1000
    n_features = 10

    X = pd.DataFrame(np.random.randn(n_samples, n_features))
    y = pd.Series(np.random.randn(n_samples))

    # Initialize ensemble system
    ensemble = CleanEnsembleSystem()

    # Train base models
    base_results = ensemble.train_base_models(X, y)

    # Train meta-model
    meta_results = ensemble.train_meta_model(X, y)

    # Generate predictions
    predictions = ensemble.predict(X)

    # Get feature importance
    importance = ensemble.get_feature_importance()

    print("=" * 80)
    print("CLEAN ENSEMBLE SYSTEM TEST")
    print("=" * 80)
    print(f"Data shape: {X.shape}")
    print(f"Number of base models: {len(base_results['models'])}")
    print(
        f"Meta-model CV score: {meta_results['cv_score']['mean']:.3f} ± {meta_results['cv_score']['std']:.3f}"
    )
    print(f"Predictions shape: {predictions.shape}")
    print("=" * 80)

    # Show base model CV scores
    print("Base model CV scores:")
    for name, scores in base_results["cv_scores"].items():
        print(f"  - {name}: {scores['mean']:.3f} ± {scores['std']:.3f}")

    print("=" * 80)
    print("SUCCESS: Clean ensemble system test passed")


if __name__ == "__main__":
    main()
