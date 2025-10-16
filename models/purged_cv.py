"""
Purged walk-forward cross-validation for temporal model selection.
"""

import pandas as pd
import numpy as np
from typing import Generator, Tuple, List
import logging

logger = logging.getLogger(__name__)


def purged_walk_forward_split(
    idx: pd.DatetimeIndex, 
    n_splits: int = 5, 
    embargo_days: int = 1
) -> Generator[Tuple[pd.DatetimeIndex, pd.DatetimeIndex], None, None]:
    """
    Pure purged walk-forward split for model selection within training window.
    
    Args:
        idx: DatetimeIndex sorted by date
        n_splits: Number of CV splits
        embargo_days: Embargo period between train and test
        
    Yields:
        (train_idx, test_idx) tuples
    """
    n = len(idx)
    
    if n < n_splits * 2:
        logger.warning(f"Insufficient data for {n_splits} splits: {n} observations")
        return
    
    for i in range(n_splits - 1):  # Adjusted loop
        # Calculate split boundaries
        tr_end_idx = int(n * (i + 1) / (n_splits + 1))
        te_end_idx = int(n * (i + 2) / (n_splits + 1))
        
        # Convert to dates
        tr_end = idx[tr_end_idx]
        te_start = tr_end + pd.Timedelta(days=embargo_days)
        te_end = idx[te_end_idx]
        
        # Find test start in index
        test_start_mask = idx >= te_start
        if not test_start_mask.any():
            logger.debug(f"Splits {i}: No test data after embargo")
            continue
        
        te_start_actual = idx[test_start_mask][0]
        
        # Create masks
        tr_mask = idx <= tr_end
        te_mask = (idx >= te_start_actual) & (idx <= te_end)
        
        # Extract indices
        train_indices = idx[tr_mask]
        test_indices = idx[te_mask]
        
        # Validate split quality
        if len(train_indices) < 10 or len(test_indices) < 3:
            logger.debug(f"Splits {i}: Insufficient data - train={len(train_indices)}, test={len(test_indices)}")
            continue
        
        logger.debug(f"Splits {i}: train=[{train_indices[0]}:{train_indices[-1]}], test=[{test_indices[0]}:{test_indices[-1]}]")
        
        yield train_indices, test_indices


def cross_validate_temporal_model(
    X: pd.DataFrame,
    y: pd.Series,
    model_class,
    model_params: dict = None,
    n_splits: int = 3,
    embargo_days: int = 1,
    random_state: int = 42
) -> dict:
    """
    Cross-validate model using purged temporal splits.
    
    Args:
        X: Features DataFrame (DatetimeIndex)
        y: Targets Series (same index as X)
        model_class: Model class to instantiate
        model_params: Parameters for model
        n_splits: Number of CV folds
        embargo_days: Embargo period
        random_state: Random state for reproducibility
        
    Returns:
        Dictionary with CV results
    """
    if model_params is None:
        model_params = {}
    
    # Ensure sorted index
    X_sorted = X.sort_index()
    y_sorted = y.sort_index()
    
    # Align indices
    common_idx = X_sorted.index.intersection(y_sorted.index)
    if len(common_idx) < 20:
        logger.warning(f"Insufficient aligned data for CV: {len(common_idx)} observations")
        return {
            'mean_score': np.nan,
            'std_score': np.nan,
            'n_folds': 0,
            'fold_scores': []
        }
    
    X_aligned = X_sorted.loc[common_idx]
    y_aligned = y_sorted.loc[common_idx]
    
    # Generate splits
    splits = list(purged_walk_forward_split(common_idx, n_splits, embargo_days))
    
    if len(splits) == 0:
        logger.warning("No valid splits generated")
        return {
            'mean_score': np.nan,
            'std_score': np.nan,
            'n_folds': 0,
            'fold_scores': []
        }
    
    fold_results = []
    fold_train_sizes = []
    fold_test_sizes = []
    
    for fold_idx, (train_idx, test_idx) in enumerate(splits):
        try:
            # Prepare fold data
            X_train_fold = X_aligned.loc[train_idx]
            y_train_fold = y_aligned.loc[train_idx]
            X_test_fold = X_aligned.loc[test_idx]
            y_test_fold = y_aligned.loc[test_idx]
            
            # Additional validation
            if len(X_train_fold) < 10 or len(X_test_fold) < 3:
                continue
            
            # Instantiate model with fixed random state
            model_params_fold = {**model_params, 'random_state': random_state}
            model = model_class(**model_params_fold)
            
            # Safely fit model
            try:
                model.fit(X_train_fold, y_train_fold)
            except Exception as e:
                logger.warning(f"Model fitting failed on fold {fold_idx}: {e}")
                continue
            
            # Predict and evaluate
            try:
                y_pred = model.predict(X_test_fold)
                
                # Simple error metric (can be customized)
                fold_score = np.mean(np.abs(y_pred - y_test_fold))
                
                fold_results.append(fold_score)
                fold_train_sizes.append(len(X_train_fold))
                fold_test_sizes.append(len(X_test_fold))
                
                logger.debug(f"Fold {fold_idx}: score={fold_score:.4f}, train_n={len(X_train_fold)}, test_n={len(X_test_fold)}")
                
            except Exception as e:
                logger.warning(f"Prediction failed on fold {fold_idx}: {e}")
                continue
                
        except Exception as e:
            logger.warning(f"Fold {fold_idx} processing failed: {e}")
            continue
    
    # Compile results
    if not fold_results:
        return {
            'mean_score': np.nan,
            'std_score': np.nan,
            'n_folds': 0,
            'fold_scores': fold_results,
            'train_sizes': fold_train_sizes,
            'test_sizes': fold_test_sizes
        }
    
    results = {
        'mean_score': float(np.mean(fold_results)),
        'std_score': float(np.std(fold_results)),
        'mean_train_size': float(np.mean(fold_train_sizes)),
        'mean_test_size': float(np.mean(fold_test_sizes)),
        'n_folds': len(fold_results),
        'fold_scores': fold_results,
        'train_sizes': fold_train_sizes,
        'test_sizes': fold_test_sizes
    }
    
    logger.info(f"CV completed: {results['n_folds']} folds, mean_score={results['mean_score']:.4f} ± {results['std_score']:.4f}")
    
    return results


def validate_split_purging(
    train_idx: pd.DatetimeIndex,
    test_idx: pd.DatetimeIndex, 
    embargo_days: int
) -> bool:
    """
    Validate that a temporal split respects purging rules.
    
    Args:
        train_idx: Training data indices
        test_idx: Test data indices  
        embargo_days: Required embargo period
        
    Returns:
        True if split is properly purged
    """
    # All training data must be before embargo cutoff
    embargo_cutoff = test_idx.min() - pd.Timedelta(days=embargo_days)
    
    violating_mask = train_idx > embargo_cutoff
    if violating_mask.any():
        violating_dates = train_idx[violating_mask]
        logger.error(f"Purging violation: {len(violating_dates)} train dates after embargo cutoff")
        return False
    
    # Check for overlap between train and test
    overlap = pd.Index.intersection(train_idx, test_idx)
    if len(overlap) > 0:
        logger.error(f"Train/test overlap detected: {len(overlap)} dates")
        return False
    
    # Validate time ordering
    if len(train_idx) > 0 and len(test_idx) > 0:
        latest_train = train_idx.max()
        earliest_test = test_idx.min()
        
        if latest_train >= earliest_test:
            logger.error(f"Temporal ordering violation: train_end={latest_train} >= test_start={earliest_test}")
            return False
    
    return True


def temporal_model_selection(
    X: pd.DataFrame,
    y: pd.Series,
    model_candidates: List[tuple],
    n_splits: int = 3,
    embargo_days: int = 1,
    random_state: int = 42
) -> dict:
    """
    Temporal model selection using purged CV.
    
    Args:
        X: Feature DataFrame
        y: Target Series
        model_candidates: List of (model_class, params_dict) tuples
        n_splits: Number of CV folds
        embargo_days: Embargo period
        random_state: Random state
        
    Returns:
        Dictionary with model selection results
    """
    logger.info(f"Starting temporal model selection with {len(model_candidates)} candidates")
    
    results = {}
    
    for i, (model_class, model_params) in enumerate(model_candidates):
        try:
            cv_results = cross_validate_temporal_model(
                X=X, y=y,
                model_class=model_class,
                model_params=model_params,
                n_splits=n_splits,
                embargo_days=embargo_days,
                random_state=random_state
            )
            
            results[f"model_{i}"] = {
                'model_class': model_class.__name__,
                'params': model_params,
                'cv_mean': cv_results['mean_score'],
                'cv_std': cv_results['std_score'],
                'n_folds': cv_results['n_folds']
            }
            
            logger.info(f"Model {i} ({model_class.__name__}): CV score = {cv_results['mean_score']:.4f} ± {cv_results['std_score']:.4f}")
            
        except Exception as e:
            logger.warning(f"Model {i} CV failed: {e}")
            results[f"model_{i}"] = {
                'model_class': model_class.__name__,
                'params': model_params,
                'cv_mean': np.nan,
                'cv_std': np.nan,
                'n_folds': 0,
                'error': str(e)
            }
    
    # Find best model
    valid_results = {k: v for k, v in results.items() if pd.notna(v['cv_mean']) and v['n_folds'] > 0}
    
    if valid_results:
        best_model_key = min(valid_results.keys(), key=lambda k: valid_results[k]['cv_mean'])
        results['best_model'] = best_model_key
        results['best_score'] = valid_results[best_model_key]['cv_mean']
        
        logger.info(f"Best model: {best_model_key} with score {results['best_score']:.4f}")
    else:
        logger.warning("No valid models found in temporal model selection")
        results['best_model'] = None
        results['best_score'] = np.nan
    
    return results