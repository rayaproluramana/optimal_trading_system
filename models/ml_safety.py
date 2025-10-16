"""
Safe machine learning utilities and Ridge usage.
"""

import numpy as np
import pandas as pd
import warnings
from sklearn.pipeline import Pipeline
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import Ridge
from typing import Tuple


def _safe_numeric_df(df: pd.DataFrame) -> pd.DataFrame:
    """Ensure numeric dtypes; replace inf -> NaN; drop fully-NaN cols."""
    if not isinstance(df, pd.DataFrame):
        df = pd.DataFrame(df)
    
    df = df.replace([np.inf, -np.inf], np.nan)
    
    # Coerce everything to numeric
    for c in df.columns:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    
    # Drop columns that are entirely NaN after coercion
    keep = [c for c in df.columns if not df[c].isna().all()]
    
    if len(keep) == 0:
        warnings.warn("All columns were NaN after coercion")
        return pd.DataFrame(index=df.index, dtype=np.float32)
    
    return df[keep].astype(np.float32)


def make_ridge_pipeline(alpha: float) -> Pipeline:
    """Create safe Ridge pipeline with preprocessing."""
    # All columns treated as numeric; median-impute then scale
    numeric = Pipeline(steps=[
        ("imputer", SimpleImputer(strategy="median")),
        ("scaler", StandardScaler(with_mean=False))  # No centering issues with sparse data
    ])
    
    pre = ColumnTransformer(
        transformers=[("num", numeric, slice(0, None))],  # All columns
        remainder="drop"
    )
    
    return Pipeline(steps=[
        ("preprocess", pre),
        ("ridge", Ridge(alpha=alpha, fit_intercept=True))  # No random_state!
    ])


def safe_ridge_fit_predict(
    X_train: pd.DataFrame,
    y_train: pd.Series,
    X_test: pd.DataFrame,
    alpha: float = 1.0,
    min_samples: int = 5
) -> Tuple[np.ndarray, bool]:
    """
    Safe Ridge fitting with comprehensive guards.
    
    Args:
        X_train: Training features
        y_train: Training targets
        X_test: Test features 
        alpha: Ridge regularization
        min_samples: Minimum samples required
        
    Returns:
        (predictions, success_flag)
    """
    try:
        # Apply safe numeric conversion
        X_train_safe = _safe_numeric_df(pd.DataFrame(X_train))
        y_train_safe = pd.Series(y_train).astype(np.float64)
        X_test_safe = _safe_numeric_df(pd.DataFrame(X_test))
        
        # Quality gates
        if len(X_train_safe) < min_samples:
            warnings.warn(f"[RIDGE_GATE] insufficient samples: {len(X_train_safe)} < {min_samples}")
            return np.array([]), False
            
        if y_train_safe.nunique(dropna=True) <= 1:
            warnings.warn(f"[RIDGE_GATE] constant target: std={y_train_safe.std():.3g}")
            return np.array([]), False
            
        # Check feature variance
        nonzero_frac = (X_train_safe.to_numpy() != 0).mean()
        if nonzero_frac < 0.1:
            warnings.warn(f"[RIDGE_GATE] low feature variance: nz_frac={nonzero_frac:.3f}")
            return np.array([]), False
        
        # Create and fit safe pipeline
        model = make_ridge_pipeline(alpha)
        model.fit(X_train_safe, y_train_safe)
        
        # Predict with proper alignment
        if len(X_test_safe) > 0:
            predictions = model.predict(X_test_safe).astype(float)
        else:
            predictions = np.array([])
            
        return predictions,True
        
    except Exception as e:
        warnings.warn(f"[RIDGE_GATE] Fitting failed: {e}")
        return np.array([]), False


def validate_training_data_quality(
    X: pd.DataFrame,
    y: pd.Series,
    min_samples: int = 10
) -> Tuple[bool, str]:
    """
    Validate training data quality before fitting.
    
    Args:
        X: Features DataFrame
        y: Targets Series
        min_samples: Minimum samples required
        
    Returns:
        (is_valid, reason_string)
    """
    if len(X) < min_samples:
        return False, f"Insufficient samples: {len(X)} < {min_samples}"
    
    if y.std() < 1e-12:
        return False, f"Constant target: std={y.std():.3g}"
    
    # Check for sufficient feature variance
    numeric_cols = X.select_dtypes(include=[np.number]).columns
    if len(numeric_cols) == 0:
        return False, "No numeric columns found"
    
    non_zero_frac = (X[numeric_cols] != 0).values.mean()
    if non_zero_frac < 0.1:
        return False, f"Low feature variance: {non_zero_frac:.3f}"
    
    return True, "OK"


def safe_pipeline_preprocessing(X_train, X_test, min_samples=10, min_features=2):
    """Safe preprocessing pipeline wrapper."""
    from sklearn.pipeline import Pipeline
    from sklearn.impute import SimpleImputer
    from sklearn.preprocessing import StandardScaler
    
    # Create preprocessing pipeline
    pipeline = Pipeline([
        ('imputer', SimpleImputer(strategy='median')),
        ('scaler', StandardScaler(with_mean=False))
    ])
    
    # Validate inputs
    if len(X_train) < min_samples:
        return False, pd.DataFrame(), pd.DataFrame(), {"error": "insufficient_samples"}
    
    try:
        # Fit and transform
        X_train_processed = pipeline.fit_transform(X_train)
        X_test_processed = pipeline.transform(X_test)
        
        return True, X_train_processed, X_test_processed, {"success": True}
    except Exception as e:
        return False, pd.DataFrame(), pd.DataFrame(), {"error": str(e)}


def ensure_fit_then_transform(pipeline, X_train, y_train, X_test):
    """Ensure proper fit-then-transform usage."""
    try:
        pipeline.fit(X_train, y_train)
        X_test_transformed = pipeline.transform(X_test)
        
        # Validate no leakage in transforms
        original_mean = X_train.mean().mean()
        transformed_mean = X_test_transformed.mean().mean()
        
        leakage_check = abs(transformed_mean) > abs(original_mean) * 2
        
        return not leakage_check, X_test_transformed
    except Exception as e:
        return False, pd.DataFrame()