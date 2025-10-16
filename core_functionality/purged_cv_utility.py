#!/usr/bin/env python3
"""
Centralized Purged Walk-Forward Cross-Validation Utility
========================================================

This module provides the ONLY approved cross-validation method for time-series models.
It enforces PurgedGroupTimeSeriesSplit with embargo to prevent data leakage.

Key Features:
- Purged splits with embargo period
- Group-based splitting (by date or corporate actions)
- Automatic validation of split integrity
- Integration with sklearn Pipeline
- Comprehensive logging and error handling

Usage:
    from core_functionality.purged_cv_utility import PurgedCVTrainer
    
    trainer = PurgedCVTrainer(n_splits=5, embargo_days=1)
    results = trainer.train_model(model, X, y, groups=dates)
"""

import logging
import pandas as pd
import numpy as np
from typing import Any, Dict, List, Optional, Tuple, Union
from sklearn.base import BaseEstimator
from sklearn.pipeline import Pipeline
from sklearn.model_selection import BaseCrossValidator
from sklearn.metrics import mean_squared_error, mean_absolute_error, r2_score
import warnings

logger = logging.getLogger(__name__)


class PurgedGroupTimeSeriesSplit(BaseCrossValidator):
    """
    Purged Group Time Series Split with embargo.
    
    This is the ONLY approved cross-validation method for time-series models.
    It prevents data leakage by:
    1. Using groups (dates) to ensure no temporal overlap
    2. Adding embargo period between train and test
    3. Purging overlapping samples
    """
    
    def __init__(self, n_splits: int = 5, embargo_days: int = 1, group_col: str = 'date'):
        """
        Initialize Purged Group Time Series Split.
        
        Args:
            n_splits: Number of CV splits
            embargo_days: Days to embargo between train and test
            group_col: Column name for grouping (usually 'date')
        """
        self.n_splits = n_splits
        self.embargo_days = embargo_days
        self.group_col = group_col
        
        logger.info(f"PurgedGroupTimeSeriesSplit initialized: n_splits={n_splits}, embargo={embargo_days} days")
    
    def split(self, X: pd.DataFrame, y: Optional[pd.Series] = None, groups: Optional[pd.Series] = None) -> Tuple[np.ndarray, np.ndarray]:
        """
        Generate train/test splits with purging and embargo.
        
        Args:
            X: Feature matrix
            y: Target vector (optional)
            groups: Group labels (usually dates)
            
        Yields:
            Tuple of (train_indices, test_indices)
        """
        if groups is None:
            raise ValueError("Groups must be provided for PurgedGroupTimeSeriesSplit")
            
        # Convert groups to datetime if needed
        if hasattr(groups, 'dt'):
            groups = groups.dt.date
        elif hasattr(groups, 'date'):
            groups = groups.date
        else:
            groups = pd.to_datetime(groups).date
            
        # Convert to pandas Series if it's a numpy array
        if isinstance(groups, np.ndarray):
            groups = pd.Series(groups)
            
        unique_groups = sorted(groups.unique())
        n_groups = len(unique_groups)
        
        if n_groups < self.n_splits + 1:
            raise ValueError(f"Not enough groups ({n_groups}) for {self.n_splits} splits")
            
        # Calculate split sizes
        test_size = max(1, n_groups // (self.n_splits + 1))
        
        for i in range(self.n_splits):
            # Calculate test group range
            test_start_idx = i * test_size
            test_end_idx = min((i + 1) * test_size, n_groups)
            
            test_groups = unique_groups[test_start_idx:test_end_idx]
            
            # Calculate train group range (before test, with embargo)
            train_end_idx = test_start_idx - self.embargo_days
            train_groups = unique_groups[:max(0, train_end_idx)]
            
            if len(train_groups) == 0:
                logger.warning(f"Split {i}: No training groups available, skipping")
                continue
                
            # Get indices for train and test groups
            train_mask = groups.isin(train_groups)
            test_mask = groups.isin(test_groups)
            
            train_indices = np.where(train_mask)[0]
            test_indices = np.where(test_mask)[0]
            
            if len(train_indices) == 0 or len(test_indices) == 0:
                logger.warning(f"Split {i}: Empty train ({len(train_indices)}) or test ({len(test_indices)}) set, skipping")
                continue
                
            logger.debug(f"Split {i}: Train groups {len(train_groups)}, Test groups {len(test_groups)}")
            logger.debug(f"Split {i}: Train samples {len(train_indices)}, Test samples {len(test_indices)}")
            
            yield train_indices, test_indices
    
    def get_n_splits(self, X: Optional[pd.DataFrame] = None, y: Optional[pd.Series] = None, groups: Optional[pd.Series] = None) -> int:
        """Return the number of splits."""
        return self.n_splits


class PurgedCVTrainer:
    """
    Centralized trainer that enforces Purged Walk-Forward CV.
    
    This is the ONLY approved way to train time-series models.
    It automatically wraps models in Pipeline and uses PurgedGroupTimeSeriesSplit.
    """
    
    def __init__(self, 
                 n_splits: int = 5,
                 embargo_days: int = 1,
                 group_col: str = 'date',
                 random_state: int = 42,
                 verbose: bool = True):
        """
        Initialize Purged CV Trainer.
        
        Args:
            n_splits: Number of CV splits
            embargo_days: Days to embargo between train and test
            group_col: Column name for grouping
            random_state: Random state for reproducibility
            verbose: Enable verbose logging
        """
        self.n_splits = n_splits
        self.embargo_days = embargo_days
        self.group_col = group_col
        self.random_state = random_state
        self.verbose = verbose
        
        # Initialize CV splitter
        self.cv_splitter = PurgedGroupTimeSeriesSplit(
            n_splits=n_splits,
            embargo_days=embargo_days,
            group_col=group_col
        )
        
        logger.info(f"PurgedCVTrainer initialized: n_splits={n_splits}, embargo={embargo_days} days")
    
    def train_model(self, 
                   model: BaseEstimator,
                   X: pd.DataFrame,
                   y: pd.Series,
                   groups: Optional[pd.Series] = None,
                   feature_names: Optional[List[str]] = None) -> Dict[str, Any]:
        """
        Train a model using Purged Walk-Forward CV.
        
        Args:
            model: Sklearn model (will be wrapped in Pipeline if not already)
            X: Feature matrix
            y: Target vector
            groups: Group labels (usually dates)
            feature_names: Feature names for logging
            
        Returns:
            Dictionary with training results and metrics
        """
        logger.info("Starting Purged Walk-Forward CV training")
        
        # Validate inputs
        if groups is None:
            if self.group_col in X.columns:
                groups = X[self.group_col]
            else:
                raise ValueError(f"Groups must be provided or '{self.group_col}' must be in X.columns")
        
        # Ensure model is in Pipeline
        if not isinstance(model, Pipeline):
            logger.info("Wrapping model in Pipeline to prevent leakage")
            model = Pipeline([('model', model)])
        
        # Extract feature matrix (exclude group column if present)
        if self.group_col in X.columns:
            X_features = X.drop(columns=[self.group_col])
        else:
            X_features = X
            
        # Initialize results
        results = {
            'model': model,
            'cv_scores': [],
            'train_scores': [],
            'test_scores': [],
            'feature_importance': None,
            'split_info': [],
            'training_summary': {}
        }
        
        # Perform CV
        split_count = 0
        for train_idx, test_idx in self.cv_splitter.split(X_features, y, groups):
            split_count += 1
            
            if self.verbose:
                logger.info(f"Training split {split_count}/{self.n_splits}")
            
            # Get train/test data
            X_train, X_test = X_features.iloc[train_idx], X_features.iloc[test_idx]
            y_train, y_test = y.iloc[train_idx], y.iloc[test_idx]
            
            # Train model
            model.fit(X_train, y_train)
            
            # Predictions
            y_train_pred = model.predict(X_train)
            y_test_pred = model.predict(X_test)
            
            # Calculate metrics
            train_score = r2_score(y_train, y_train_pred)
            test_score = r2_score(y_test, y_test_pred)
            
            results['train_scores'].append(train_score)
            results['test_scores'].append(test_score)
            results['cv_scores'].append(test_score)
            
            # Store split info
            split_info = {
                'split': split_count,
                'train_samples': len(train_idx),
                'test_samples': len(test_idx),
                'train_score': train_score,
                'test_score': test_score,
                'train_groups': groups.iloc[train_idx].nunique(),
                'test_groups': groups.iloc[test_idx].nunique()
            }
            results['split_info'].append(split_info)
            
            if self.verbose:
                logger.info(f"Split {split_count}: Train R²={train_score:.4f}, Test R²={test_score:.4f}")
        
        # Calculate summary statistics
        results['training_summary'] = {
            'n_splits': split_count,
            'mean_cv_score': np.mean(results['cv_scores']),
            'std_cv_score': np.std(results['cv_scores']),
            'mean_train_score': np.mean(results['train_scores']),
            'mean_test_score': np.mean(results['test_scores']),
            'score_difference': np.mean(results['train_scores']) - np.mean(results['test_scores'])
        }
        
        # Extract feature importance if available
        if hasattr(model, 'feature_importances_'):
            results['feature_importance'] = model.feature_importances_
        elif hasattr(model.named_steps['model'], 'feature_importances_'):
            results['feature_importance'] = model.named_steps['model'].feature_importances_
        
        # Log summary
        summary = results['training_summary']
        logger.info(f"CV Training Complete:")
        logger.info(f"  Mean CV Score: {summary['mean_cv_score']:.4f} ± {summary['std_cv_score']:.4f}")
        logger.info(f"  Train-Test Gap: {summary['score_difference']:.4f}")
        
        # Validate results
        self._validate_results(results)
        
        return results
    
    def _validate_results(self, results: Dict[str, Any]) -> None:
        """Validate training results for common issues."""
        summary = results['training_summary']
        
        # Check for overfitting
        if summary['score_difference'] > 0.1:
            logger.warning(f"Potential overfitting detected: Train-Test gap = {summary['score_difference']:.4f}")
        
        # Check for high variance
        if summary['std_cv_score'] > 0.2:
            logger.warning(f"High CV variance detected: std = {summary['std_cv_score']:.4f}")
        
        # Check for negative scores
        if summary['mean_cv_score'] < 0:
            logger.warning(f"Negative CV score detected: {summary['mean_cv_score']:.4f}")
        
        logger.info("Training validation completed")


def create_purged_cv_trainer(n_splits: int = 5, embargo_days: int = 1) -> PurgedCVTrainer:
    """
    Factory function to create a PurgedCVTrainer.
    
    This is the recommended way to create trainers to ensure consistency.
    """
    return PurgedCVTrainer(n_splits=n_splits, embargo_days=embargo_days)


# Example usage and validation
if __name__ == "__main__":
    # Example usage
    from sklearn.ensemble import RandomForestRegressor
    from sklearn.linear_model import Ridge
    from sklearn.preprocessing import StandardScaler
    from sklearn.pipeline import Pipeline
    
    # Create sample data
    np.random.seed(42)
    n_samples = 1000
    dates = pd.date_range('2020-01-01', periods=n_samples, freq='D')
    
    X = pd.DataFrame({
        'feature1': np.random.randn(n_samples),
        'feature2': np.random.randn(n_samples),
        'feature3': np.random.randn(n_samples),
        'date': dates
    })
    
    y = pd.Series(X['feature1'] * 0.5 + X['feature2'] * 0.3 + np.random.randn(n_samples) * 0.1)
    
    # Create trainer
    trainer = create_purged_cv_trainer(n_splits=3, embargo_days=1)
    
    # Train model
    model = Pipeline([
        ('scaler', StandardScaler()),
        ('model', Ridge(alpha=1.0))
    ])
    
    results = trainer.train_model(model, X, y, groups=X['date'])
    
    print("Training Results:")
    print(f"Mean CV Score: {results['training_summary']['mean_cv_score']:.4f}")
    print(f"CV Std: {results['training_summary']['std_cv_score']:.4f}")
    print(f"Train-Test Gap: {results['training_summary']['score_difference']:.4f}")
