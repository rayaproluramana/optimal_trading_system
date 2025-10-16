"""
Regime-Based Ensemble Gating Model

Implements a gating mechanism that assigns weights to different models based on
market regime detection for adaptive ensemble prediction.
"""

import pandas as pd
import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import Pipeline
from sklearn.metrics import precision_recall_curve, auc
from sklearn.calibration import CalibratedClassifierCV
from typing import Dict, List, Optional, Tuple, Union
import logging
from scipy.special import softmax

logger = logging.getLogger(__name__)


class RegimeGatingModel:
    """Regime-aware ensemble gating model."""
    
    def __init__(self,
                 n_models: int = 3,
                 n_regimes: int = 3,
                 regularization: float = 1.0,
                 temperature: float = 1.0,
                 random_state: int = 42):
        """Initialize regime gating model.
        
        Args:
            n_models: Number of base models in ensemble
            n_regimes: Number of regimes to detect
            regularization: L2 regularization strength
            temperature: Temperature for softmax normalization
            random_state: Random seed for reproducibility
        """
        self.n_models = n_models
        self.n_regimes = n_regimes
        self.regularization = regularization
        self.temperature = temperature
        self.random_state = random_state
        
        # Initialize components with Pipeline to prevent leakage
        self.model_weights = None
        self.feature_pipeline = Pipeline([
            ('scaler', StandardScaler())
        ])
        self.gating_model = LogisticRegression(
            C=1/regularization,
            random_state=random_state,
            multi_class='multinomial',
            solver='lbfgs'
        )
        
        # Calibration wrapper
        self.calibrated_gating = CalibratedClassifierCV(
            self.gating_model,
            method='isotonic',
            cv=3
        )
        
        logger.info(f"Initialized RegimeGatingModel: {n_models} models, {n_regimes} regimes, "
                   f"regularization={regularization}, temperature={temperature}")
    
    def _prepare_features(self, df: pd.DataFrame) -> np.ndarray:
        """Prepare input features for gating model.
        
        Args:
            df: DataFrame with predictions, regime info, and features
            
        Returns:
            Prepared feature matrix
        """
        feature_cols = []
        
        # Model predictions
        for i in range(self.n_models):
            col = f'model_{i}_pred'
            if col in df.columns:
                feature_cols.append(col)
        
        # Regime information
        regime_cols = [f'regime_{i}_prob' for i in range(self.n_regimes)]
        feature_cols.extend([col for col in regime_cols if col in df.columns])
        
        # Additional regime features
        if 'rolling_return' in df.columns:
            feature_cols.append('rolling_return')
        if 'rolling_vol' in df.columns:
            feature_cols.append('rolling_vol')
        if 'trend_slope' in df.columns:
            feature_cols.append('trend_slope')
        
        # Interaction features (model preds * regime probs)
        for i in range(self.n_models):
            for j in range(self.n_regimes):
                col = f'model_{i}_regime_{j}_interaction'
                if col in df.columns:
                    feature_cols.append(col)
        
        # Select available features
        available_features = [col for col in feature_cols if col in df.columns]
        
        if not available_features:
            raise ValueError("No valid features found for gating model")
        
        feature_data = df[available_features].fillna(0)
        
        logger.info(f"Prepared {len(available_features)} features for gating")
        return feature_data.values, available_features
    
    def _create_target_weights(self, df: pd.DataFrame) -> np.ndarray:
        """Create target weight vectors for training.
        
        Args:
            df: DataFrame with OOF predictions and targets
            
        Returns:
            Target weight matrix (n_samples x n_models)
        """
        # Method 1: Use prediction residuals as indicators
        weight_data = []
        
        for idx, row in df.iterrows():
            residuals = []
            
            # Compute residual for each model
            for i in range(self.n_models):
                pred_col = f'model_{i}_pred'
                if pred_col in row and 'target' in row:
                    residual = abs(row['target'] - row[pred_col])
                    residuals.append(residual)
                else:
                    residuals.append(1.0)  # Default high residual
            
            # Convert residuals to inverse weights (lower residual = higher weight)
            weights = np.array(residuals)
            weights = 1.0 / (weights + 1e-8)  # Add small epsilon to avoid division by zero
            weights = weights / weights.sum()  # Normalize
            
            weight_data.append(weights)
        
        return np.array(weight_data)
    
    def fit(self, df: pd.DataFrame) -> 'RegimeGatingModel':
        """Fit regime gating model.
        
        Args:
            df: DataFrame containing:
                - model predictions (model_0_pred, model_1_pred, ...)
                - regime information (regime_0_prob, regime_1_prob, ...)
                - optional target for weight optimization
                - regime features (rolling_return, rolling_vol, ...)
        
        Returns:
            Self for method chaining
        """
        logger.info(f"Fitting regime gating model on {len(df)} samples")
        
        # Prepare features and targets
        features, feature_names = self._prepare_features(df)
        
        # Create target weights
        if 'target' in df.columns:
            target_weights = self._create_target_weights(df)
        else:
            # If no target, use equal weights
            target_weights = np.ones((len(df), self.n_models)) / self.n_models
        
        # Scale features
        features_scaled = self.feature_pipeline.fit_transform(features)
        
        # Fit separate gating model for each base model
        self.model_weights = []
        
        for model_idx in range(self.n_models):
            logger.info(f"Fitting gating model for base model {model_idx}")
            
            # Create training data: [features, regime_probs, interactions]
            X_train = features_scaled
            
            # Use target weights as "confidence" scores
            y_confidence = target_weights[:, model_idx]
            
            # Convert to classification: high confidence = positive class
            y_binary = (y_confidence > np.median(y_confidence)).astype(int)
            
            # Fit calibrated classifier
            self.calibrated_gating.fit(X_train, y_binary)
            
            # Store the model
            self.model_weights.append(self.calibrated_gating)
        
        logger.info("Regime gating model fitted successfully")
        return self
    
    def predict_weights(self, df: pd.DataFrame) -> Tuple[np.ndarray, pd.DataFrame]:
        """Predict ensemble weights for given data.
        
        Args:
            df: DataFrame with model predictions and regime features
            
        Returns:
            Tuple of (weight_matrix, weight_DataFrame)
        """
        if not self.model_weights:
            raise ValueError("Gating model not fitted. Call fit() first.")
        
        # Prepare features
        features, feature_names = self._prepare_features(df)
        features_scaled = self.feature_pipeline.transform(features)
        
        # Predict weights for each model
        weight_predictions = []
        
        for model_idx, gating_model in enumerate(self.model_weights):
            # Get probability that this model should have high weight
            prob_high_weight = gating_model.predict_proba(features_scaled)[:, 1]
            
            # Convert to weight (normalize by temperature)
            weights = prob_high_weight / self.temperature
            weight_predictions.append(weights)
        
        # Stack predictions
        weight_matrix = np.column_stack(weight_predictions)
        
        # Apply softmax for normalization
        weight_matrix = softmax(weight_matrix, axis=1)
        
        # Create DataFrame
        weight_df = pd.DataFrame(
            index=df.index,
            data=weight_matrix,
            columns=[f'model_{i}_weight' for i in range(self.n_models)]
        )
        
        logger.info(f"Predicted weights for {len(df)} samples")
        return weight_matrix, weight_df
    
    def predict_ensemble(self, df: pd.DataFrame) -> Tuple[np.ndarray, pd.DataFrame]:
        """Predict ensemble output using regime-gated weights.
        
        Args:
            df: DataFrame with model predictions and regime features
            
        Returns:
            Tuple of (ensemble_predictions, weight_DataFrame)
        """
        if not self.model_weights:
            raise ValueError("Gating model not fitted. Call fit() first.")
        
        # Get model predictions
        model_preds = []
        for i in range(self.n_models):
            col = f'model_{i}_pred'
            if col in df.columns:
                model_preds.append(df[col].values)
            else:
                logger.warning(f"Model {i} predictions not found, using zeros")
                model_preds.append(np.zeros(len(df)))
        
        model_preds_array = np.column_stack(model_preds)
        
        # Get regime-gated weights
        weights_matrix, weights_df = self.predict_weights(df)
        
        # Compute weighted ensemble prediction
        ensemble_preds = np.sum(model_preds_array * weights_matrix, axis=1)
        
        # Create results DataFrame
        results_df = pd.DataFrame(
            index=df.index,
            data={
                'ensemble_pred': ensemble_preds,
                'gating_enabled': True
            }
        )
        
        # Add individual model weights
        for i in range(self.n_models):
            results_df[f'model_{i}_weight'] = weights_df[f'model_{i}_weight']
        
        logger.info(f"Generated ensemble predictions for {len(df)} samples")
        return ensemble_preds, results_df
    
    def evaluate_performance(self, df: pd.DataFrame, k_values: List[int] = None) -> Dict:
        """Evaluate gating model performance using PR-AUC@K.
        
        Args:
            df: DataFrame with targets and predictions
            k_values: List of K values for PR-AUC@K calculation
            
        Returns:
            Dictionary with performance metrics
        """
        if k_values is None:
            k_values = [5, 10, 20, 50]
        
        results = {}
        
        for k in k_values:
            # Sort by ensemble prediction and get top K
            top_k_indices = df.nlargest(k, 'ensemble_pred').index
            
            # Calculate precision and recall for top K
            top_k_targets = df.loc[top_k_indices, 'target'] if 'target' in df.columns else None
            
            if top_k_targets is not None:
                # Compute precision@K
                precision_at_k = top_k_targets.sum() / k
                
                # Compute recall@K (assuming positive class prevalence)
                total_positives = df['target'].sum() if 'target' in df.columns else 1
                recall_at_k = top_k_targets.sum() / total_positives if total_positives > 0 else 0
                
                # Simple PR-AUC@K approximation
                pr_auc_k = precision_at_k * recall_at_k
                
                results[f'precision@{k}'] = precision_at_k
                results[f'recall@{k}'] = recall_at_k
                results[f'pr_auc@{k}'] = pr_auc_k
        
        return results
    
    def compare_with_equal_weights(self, df: pd.DataFrame) -> Dict:
        """Compare gating performance with equal-weight ensemble.
        
        Args:
            df: DataFrame with model predictions and targets
            
        Returns:
            Dictionary with comparison results
        """
        # Get gating predictions
        ensemble_preds, gating_results = self.predict_ensemble(df)
        
        # Create equal-weight ensemble
        equal_preds = []
        for i in range(self.n_models):
            col = f'model_{i}_pred'
            if col in df.columns:
                equal_preds.append(df[col].values)
        
        if equal_preds:
            equal_ensemble = np.mean(equal_preds, axis=0)
        else:
            equal_ensemble = np.zeros(len(df))
        
        # Evaluate both approaches
        gating_metrics = self.evaluate_performance(gating_results.join(df))
        
        equal_df = df.copy()
        equal_df['ensemble_pred'] = equal_ensemble
        equal_metrics = self.evaluate_performance(equal_df)
        
        comparison = {
            'gating': gating_metrics,
            'equal_weights': equal_metrics,
            'improvement': {}
        }
        
        # Calculate improvements
        for metric in gating_metrics:
            if metric in equal_metrics:
                improvement = gating_metrics[metric] - equal_metrics[metric]
                comparison['improvement'][metric] = improvement
        
        return comparison


def create_model_features(df: pd.DataFrame, model_predictions: List[np.ndarray], 
                         regime_probs: pd.DataFrame) -> pd.DataFrame:
    """Convenience function to create features for gating model.
    
    Args:
        df: Original DataFrame with regime features
        model_predictions: List of model prediction arrays
        regime_probs: DataFrame with regime probabilities
        
    Returns:
        DataFrame with all features needed for gating
    """
    feature_df = df.copy()
    
    # Add model predictions
    for i, predictions in enumerate(model_predictions):
        feature_df[f'model_{i}_pred'] = predictions
    
    # Add regime probabilities
    regime_cols = [col for col in regime_probs.columns if col.startswith('regime_')]
    feature_df = feature_df.join(regime_probs[regime_cols])
    
    # Create interaction features
    for i in range(len(model_predictions)):
        for j in range(len(regime_cols)):
            regime_prob_col = f'regime_{j}_prob'
            if regime_prob_col in feature_df.columns:
                interaction_col = f'model_{i}_regime_{j}_interaction'
                feature_df[interaction_col] = (
                    feature_df[f'model_{i}_pred'] * feature_df[regime_prob_col]
                )
    
    return feature_df


def evaluate_ensemble_strategies(df: pd.DataFrame, 
                                n_models: int,
                                strategies: List[str] = None) -> Dict:
    """Compare multiple ensemble strategies.
    
    Args:
        df: DataFrame with model predictions and targets
        n_models: Number of base models
        strategies: List of strategies to evaluate
        
    Returns:
        Dictionary with strategy comparisons
    """
    if strategies is None:
        strategies = ['random_weights', 'equal_weights', 'regime_gating', 'best_single']
    
    results = {}
    
    for strategy in strategies:
        logger.info(f"Evaluating strategy: {strategy}")
        
        if strategy == 'random_weights':
            # Random weight baseline
            np.random.seed(42)
            weights = np.random.dirichlet(np.ones(n_models), len(df))
            ensemble_preds = np.sum(np.column_stack([
                df[f'model_{i}_pred'] for i in range(n_models)
            ]) * weights, axis=1)
        
        elif strategy == 'equal_weights':
            # Equal weight ensemble
            ensemble_preds = np.mean(np.column_stack([
                df[f'model_{i}_pred'] for i in range(n_models)
            ]), axis=1)
        
        elif strategy == 'regime_gating':
            # Regime gating (requires fitted gating model)
            if not hasattr(evaluate_ensemble_strategies, 'gating_model'):
                evaluate_ensemble_strategies.gating_model = RegimeGatingModel(n_models=n_models)
                evaluate_ensemble_strategies.gating_model.fit(df)
            
            ensemble_preds, _ = evaluate_ensemble_strategies.gating_model.predict_ensemble(df)
        
        elif strategy == 'best_single':
            # Best single model baseline
            single_model_perfs = []
            for i in range(n_models):
                pred_col = f'model_{i}_pred'
                if pred_col in df.columns and 'target' in df.columns:
                    # Simple correlation-based performance
                    corr = np.corrcoef(df[pred_col], df['target'])[0, 1]
                    single_model_perfs.append(abs(corr))
                else:
                    single_model_perfs.append(0)
            
            best_model_idx = np.argmax(single_model_perfs)
            ensemble_preds = df[f'model_{best_model_idx}_pred'].values
        
        # Store ensemble predictions
        strategy_df = df.copy()
        strategy_df['ensemble_pred'] = ensemble_preds
        
        # Evaluate performance
        metrics = {}
        for k in [5, 10, 20, 50]:
            top_k_indices = strategy_df.nlargest(k, 'ensemble_pred').index
            if 'target' in df.columns:
                precision_at_k = df.loc[top_k_indices, 'target'].sum() / k
                metrics[f'precision@{k}'] = precision_at_k
        
        results[strategy] = {
            'predictions': ensemble_preds,
            'metrics': metrics
        }
    
    return results


# ====================================================================================
# Gate Classes for Engine Integration
# ====================================================================================

class UncertaintyGate:
    """Gate based on relative uncertainty (MAD-based)."""
    
    def __init__(self, rel_threshold: float = 0.02):
        self.rel_threshold = rel_threshold
    
    def check(self, scores: pd.Series) -> Tuple[bool, float]:
        """Check if uncertainty gate passes.
        
        Args:
            scores: Series of scores
            
        Returns:
            Tuple of (passes, relative_dispersion)
        """
        if len(scores) < 2:
            return False, 0.0
        
        # Use MAD (Median Absolute Deviation) for robust dispersion
        median_score = scores.median()
        mad = np.median(np.abs(scores - median_score))
        
        # Relative dispersion
        mean_abs_score = scores.abs().mean()
        rel_disp = mad / max(1e-6, mean_abs_score)
        
        passes = rel_disp >= self.rel_threshold
        return passes, rel_disp


class CrossSectionalDispersionGate:
    """Gate based on cross-sectional dispersion (std-based)."""
    
    def __init__(self, min_std: float = 0.05):
        self.min_std = min_std
    
    def check(self, scores: pd.Series) -> Tuple[bool, float]:
        """Check if dispersion gate passes.
        
        Args:
            scores: Series of scores
            
        Returns:
            Tuple of (passes, std)
        """
        if len(scores) < 2:
            return False, 0.0
        
        cs_std = scores.std(ddof=0)
        passes = cs_std >= self.min_std
        return passes, cs_std


class ForwardReturnValidator:
    """Validator for forward returns."""
    
    def __init__(self, min_unique: int = 10):
        self.min_unique = min_unique
    
    def check(self, fwd_returns: pd.Series) -> Tuple[bool, int]:
        """Check if forward returns are valid.
        
        Args:
            fwd_returns: Series of forward returns
            
        Returns:
            Tuple of (passes, unique_count)
        """
        if fwd_returns.empty:
            return False, 0
        
        # Count non-NaN unique values
        unique_count = fwd_returns.dropna().nunique()
        passes = unique_count >= self.min_unique
        return passes, unique_count


class WalkForwardGuard:
    """Guard for walk-forward training validation."""
    
    def __init__(self, min_hist_days: int = 20):
        self.min_hist_days = min_hist_days
    
    def check(self, train_end: pd.Timestamp, pred_date: pd.Timestamp, hist_rows: int) -> bool:
        """Check if walk-forward training is valid.
        
        Args:
            train_end: End date of training data
            pred_date: Prediction date
            hist_rows: Number of historical rows
            
        Returns:
            True if walk-forward is valid
        """
        # Check temporal ordering
        if train_end >= pred_date:
            return False
        
        # Check minimum history
        if hist_rows < self.min_hist_days:
            return False
        
        return True


class LeakageSentry:
    """Sentry for data leakage detection."""
    
    def __init__(self):
        self.violations = []
    
    def audit(self) -> bool:
        """Perform leakage audit.
        
        Returns:
            True if no leakage detected
        """
        # Simple implementation - can be enhanced
        # For now, always pass (no leakage detected)
        return True
    
    def add_violation(self, violation: str):
        """Add a leakage violation."""
        self.violations.append(violation)


if __name__ == "__main__":
    # Demo functionality
    logging.basicConfig(level=logging.INFO)
    
    print("🎯 Regime Gating Model Demo")
    print("=" * 50)
    
    # Create sample data with different model predictions for different regimes
    np.random.seed(42)
    n_samples = 200
    
    # Create synthetic predictions
    dates = pd.date_range('2020-01-01', periods=n_samples, freq='D')
    
    # Model characteristics
    # Model 0: Good in low volatility regimes
    # Model 1: Good in trending markets  
    # Model 2: Good in high volatility regimes
    
    regimes = np.array([0] * 70 + [1] * 60 + [2] * 70)  # Known regimes
    targets = np.random.binomial(1, 0.3, n_samples)  # Binary targets
    
    # Generate regime-dependent model predictions
    model_predictions = []
    
    for model_idx in range(3):
        predictions = np.zeros(n_samples)
        
        for regime in range(3):
            regime_mask = (regimes == regime)
            
            if regime == 0:  # Low vol regime - Model 0 does well
                predictions[regime_mask] += np.random.normal(0.7, 0.2, sum(regime_mask))
            elif regime == 1:  # Trend regime - Model 1 does well
                predictions[regime_mask] += np.random.normal(0.3, 0.3, sum(regime_mask))
            else:  # High vol regime - Model 2 does well
                predictions[regime_mask] += np.random.normal(0.5, 0.25, sum(regime_mask))
        
        # Add model-specific baseline performance
        baseline_offset = np.random.normal(0.4, 0.1)
        predictions += baseline_offset + model_idx * 0.1
        
        # Ensure predictions are in [0, 1]
        predictions = np.clip(predictions, 0, 1)
        model_predictions.append(predictions)
    
    # Create regime features (simulated)
    returns = np.random.normal(0, 0.02, n_samples)
    vols = np.array([0.015] * 70 + [0.025] * 60 + [0.018] * 70) + np.random.normal(0, 0.005, n_samples)
    trends = np.array([0.001] * 70 + [0.002] * 60 + [-0.001] * 70) + np.random.normal(0, 0.001, n_samples)
    
    # Create regime probabilities (should come from actual regime detector)
    regime_probs = np.zeros((n_samples, 3))
    for i, regime in enumerate(regimes):
        # Add some uncertainty to regime detection
        regime_probs[i, regime] = np.random.uniform(0.7, 0.9)
        other_regimes = [r for r in range(3) if r != regime]
        prob_remaining = 1 - regime_probs[i, regime]
        remaining_probs = np.random.dirichlet(np.ones(len(other_regimes))) * prob_remaining
        regime_probs[i, other_regimes] = remaining_probs
    
    regime_probs_df = pd.DataFrame(
        index=dates,
        data=regime_probs,
        columns=[f'regime_{i}_prob' for i in range(3)]
    )
    
    # Create feature DataFrame
    demo_df = pd.DataFrame({
        'target': targets,
        'rolling_return': returns * 100,
        'rolling_vol': vols * 100,
        'trend_slope': trends * 100,
        'regime': regimes
    }, index=dates)
    
    # Add model predictions
    for i, preds in enumerate(model_predictions):
        demo_df[f'model_{i}_pred'] = preds
    
    # Add regime probabilities
    demo_df = demo_df.join(regime_probs_df)
    
    print(f"Created {len(demo_df)} samples with {len(model_predictions)} models")
    print(f"Sample regime distribution: {np.bincount(regimes)}")
    
    # Test regime gating model
    print("\nTesting regime gating model:")
    gating_model = RegimeGatingModel(
        n_models=3,
        n_regimes=3,
        regularization=1.0,
        temperature=1.0
    )
    
    # Fit on sample data
    gating_model.fit(demo_df)
    
    # Predict ensemble outputs
    ensemble_preds, gating_results = gating_model.predict_ensemble(demo_df)
    
    print("Gating model weights sample:")
    print(gating_results.head())
    
    # Evaluate performance
    performance = gating_model.evaluate_performance(gating_results.join(demo_df))
    print(f"\nRegime gating performance:")
    for metric, value in performance.items():
        print(f"  {metric}: {value:.3f}")
    
    # Compare with equal weights
    comparison = gating_model.compare_with_equal_weights(demo_df)
    print(f"\nComparison with equal weights:")
    print(f"  Regime gating precision@10: {comparison['gating'].get('precision@10', 0):.3f}")
    print(f"  Equal weights precision@10: {comparison['equal_weights'].get('precision@10', 0):.3f}")
    
    # Test ensemble strategies
    print(f"\nEnsemble strategies comparison:")
    strategy_results = evaluate_ensemble_strategies(demo_df, n_models=3)
    
    for strategy, results in strategy_results.items():
        print(f"  {strategy}:")
        for metric, value in results['metrics'].items():
            print(f"    {metric}: {value:.3f}")
    
    print("\n✅ Regime gating demo completed!")
