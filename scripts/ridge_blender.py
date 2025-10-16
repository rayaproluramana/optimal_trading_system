#!/usr/bin/env python3
"""
Ridge-blended Alpha with Purged+Embargoed CV
Stable combination weights using ridge regression with proper time series validation
"""

import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge
from typing import List, Tuple, Dict
import warnings
warnings.filterwarnings('ignore')

def purged_time_series_split(t_idx: np.ndarray, 
                           n_splits: int = 5, 
                           embargo_frac: float = 0.01) -> List[Tuple[np.ndarray, np.ndarray]]:
    """
    Generate purged time series cross-validation splits
    
    Args:
        t_idx: Array of timestamps sorted ascending
        n_splits: Number of CV folds
        embargo_frac: Fraction of data to embargo between train/test
        
    Returns:
        List of (train_indices, test_indices) tuples
    """
    N = len(t_idx)
    fold_sizes = np.full(n_splits, N // n_splits, dtype=int)
    fold_sizes[:N % n_splits] += 1
    
    splits = []
    start = 0
    
    for k in range(n_splits):
        test_start, test_end = start, start + fold_sizes[k]
        start = test_end
        
        # Calculate embargo period
        emb = int(np.ceil(embargo_frac * N))
        
        # Purge overlapping periods
        train_end = max(0, test_start - emb)
        train_start = min(N, test_end + emb)
        
        # Create train indices (before test - embargo, after test + embargo)
        train_idx = np.r_[np.arange(0, train_end), np.arange(train_start, N)]
        test_idx = np.arange(test_start, test_end)
        
        splits.append((train_idx, test_idx))
    
    return splits

def fit_ridge_blender(feat_df: pd.DataFrame, 
                     target_col: str, 
                     feat_cols: List[str], 
                     alphas: Tuple[float, ...] = (0.1, 1.0, 10.0), 
                     embargo: float = 0.01) -> Tuple[Ridge, float]:
    """
    Fit ridge regression with purged cross-validation
    
    Args:
        feat_df: DataFrame with features and target
        target_col: Target column name
        feat_cols: List of feature column names
        alphas: Tuple of alpha values to test
        embargo: Embargo fraction for CV
        
    Returns:
        Tuple of (best_model, best_score)
    """
    # Prepare data
    t = feat_df['date'].values
    y = feat_df[target_col].values
    X = feat_df[feat_cols].values
    
    best_model = None
    best_score = -1e9
    best_alpha = None
    
    # Test different alpha values
    for alpha in alphas:
        scores = []
        
        # Cross-validation with purged splits
        for train_idx, test_idx in purged_time_series_split(t, n_splits=5, embargo_frac=embargo):
            if len(train_idx) == 0 or len(test_idx) == 0:
                continue
                
            # Fit model
            model = Ridge(alpha=alpha, fit_intercept=True)
            model.fit(X[train_idx], y[train_idx])
            
            # Predict
            pred = model.predict(X[test_idx])
            
            # Use IC (Spearman correlation) for stability
            if len(pred) > 1 and len(y[test_idx]) > 1:
                ic = pd.Series(pred).corr(pd.Series(y[test_idx]), method='spearman')
                if not np.isnan(ic):
                    scores.append(ic)
        
        # Average score across folds
        if scores:
            avg_score = np.nanmean(scores)
            if avg_score > best_score:
                best_score = avg_score
                best_alpha = alpha
    
    # Fit final model with best alpha
    if best_alpha is not None:
        best_model = Ridge(alpha=best_alpha, fit_intercept=True)
        best_model.fit(X, y)
    else:
        # Fallback to default alpha
        best_model = Ridge(alpha=1.0, fit_intercept=True)
        best_model.fit(X, y)
        best_score = 0.0
    
    return best_model, best_score

def analyze_feature_importance(model: Ridge, feat_cols: List[str]) -> pd.DataFrame:
    """
    Analyze feature importance from ridge model
    
    Args:
        model: Fitted ridge model
        feat_cols: List of feature column names
        
    Returns:
        DataFrame with feature importance analysis
    """
    importance_df = pd.DataFrame({
        'feature': feat_cols,
        'coefficient': model.coef_,
        'abs_coefficient': np.abs(model.coef_),
        'importance_rank': np.argsort(np.abs(model.coef_))[::-1] + 1
    })
    
    # Normalize importance
    importance_df['normalized_importance'] = importance_df['abs_coefficient'] / importance_df['abs_coefficient'].sum()
    
    return importance_df.sort_values('abs_coefficient', ascending=False)

def predict_ridge_blender(model: Ridge, 
                         feat_df: pd.DataFrame, 
                         feat_cols: List[str]) -> pd.Series:
    """
    Generate predictions using fitted ridge model
    
    Args:
        model: Fitted ridge model
        feat_df: DataFrame with features
        feat_cols: List of feature column names
        
    Returns:
        Series with predictions
    """
    X = feat_df[feat_cols].values
    predictions = model.predict(X)
    return pd.Series(predictions, index=feat_df.index, name='ridge_score')

def demo_ridge_blender():
    """Demonstrate ridge blending functionality"""
    print("=== Ridge-blended Alpha Demo ===")
    
    # Generate test data
    np.random.seed(42)
    n_symbols = 100
    n_days = 200
    
    symbols = [f"SYMBOL_{i:03d}" for i in range(n_symbols)]
    dates = pd.date_range('2023-01-01', periods=n_days, freq='D')
    
    # Create test features and target
    data = []
    for date in dates:
        for symbol in symbols:
            # Generate features with different predictive power
            feature1 = np.random.normal(0, 1)  # Weak signal
            feature2 = np.random.normal(0, 1)  # Medium signal
            feature3 = np.random.normal(0, 1)  # Strong signal
            
            # Generate target with feature relationships
            target = (0.1 * feature1 + 0.3 * feature2 + 0.6 * feature3 + 
                     np.random.normal(0, 0.5))  # Add noise
            
            data.append({
                'date': date,
                'symbol': symbol,
                'feature1': feature1,
                'feature2': feature2,
                'feature3': feature3,
                'target': target
            })
    
    df = pd.DataFrame(data)
    
    print(f"Generated {len(df)} data points")
    print(f"Symbols: {n_symbols}, Days: {n_days}")
    
    # Prepare features
    feat_cols = ['feature1', 'feature2', 'feature3']
    
    # Fit ridge blender
    model, best_score = fit_ridge_blender(df, 'target', feat_cols, 
                                        alphas=(0.1, 1.0, 10.0, 100.0))
    
    print(f"\nRidge Blending Results:")
    print(f"  Best CV Score (IC): {best_score:.4f}")
    print(f"  Model Alpha: {model.alpha}")
    print(f"  Intercept: {model.intercept_:.4f}")
    
    # Analyze feature importance
    importance_df = analyze_feature_importance(model, feat_cols)
    
    print(f"\nFeature Importance:")
    print(importance_df.to_string(index=False, float_format='%.4f'))
    
    # Generate predictions
    predictions = predict_ridge_blender(model, df, feat_cols)
    
    # Analyze predictions
    print(f"\nPrediction Analysis:")
    print(f"  Mean prediction: {predictions.mean():.4f}")
    print(f"  Std prediction: {predictions.std():.4f}")
    print(f"  Correlation with target: {predictions.corr(df['target']):.4f}")
    
    # Show sample results
    print(f"\nSample Results:")
    sample_df = df.head(10).copy()
    sample_df['ridge_score'] = predictions.head(10)
    print(sample_df[['date', 'symbol', 'target', 'ridge_score']].to_string(index=False))

if __name__ == "__main__":
    demo_ridge_blender()
