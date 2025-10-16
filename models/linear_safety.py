# models/linear_safety.py
from __future__ import annotations
import numpy as np
import pandas as pd
from typing import Optional, Sequence, Tuple, Dict

from sklearn.pipeline import Pipeline
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import Ridge

NUMERIC_DTYPES = (np.number,)

def _coerce_numeric(X: pd.DataFrame) -> pd.DataFrame:
    # Convert non-numeric columns to numeric (errors->NaN), keep index/cols
    for c in X.columns:
        if not np.issubdtype(X[c].dtype, np.number):
            X[c] = pd.to_numeric(X[c], errors="coerce")
    return X

def summarize_nan_issues(X: pd.DataFrame) -> Dict[str, int]:
    # Count NaNs/Infs by column (for logging)
    s_nan = X.isna().sum()
    s_inf = np.isinf(X.to_numpy()).sum(axis=0)
    return {c: int(s_nan[i] + s_inf[i]) for i, c in enumerate(X.columns) if s_nan[i] or s_inf[i]}

def sanitize_frame(X: pd.DataFrame) -> pd.DataFrame:
    X = _coerce_numeric(X.copy())
    # Replace inf/-inf with NaN
    arr = X.to_numpy(dtype=float, copy=True)
    arr[~np.isfinite(arr)] = np.nan
    return pd.DataFrame(arr, index=X.index, columns=X.columns)

def drop_all_nan_and_constant_cols(X: pd.DataFrame, min_var: float = 0.0) -> pd.DataFrame:
    # Remove columns that are all-NaN or constant (variance<=min_var):
    keep = []
    for c in X.columns:
        col = X[c]
        if col.isna().all():
            continue
        if np.nanvar(col.values) <= min_var:
            continue
        keep.append(c)
    return X[keep]


def make_safe_ridge(alpha: float = 1.0, fit_intercept: bool = True, random_state: Optional[int] = 0) -> Pipeline:
    """
    Returns a pipeline:
    - numeric coercion is done by caller (we sanitize DataFrame first)
    - SimpleImputer(median) for NaNs
    - StandardScaler for stability
    - Ridge
    """
    # Note: we keep preprocessing outside sklearn steps for better column-level diagnostics
    return Pipeline(steps=[
        ("imputer", SimpleImputer(strategy="median")),
        ("scaler", StandardScaler(with_mean=True, with_std=True)),
        ("ridge", Ridge(alpha=alpha, fit_intercept=fit_intercept, random_state=random_state))
    ])


def prepare_Xy_for_ridge(
    X_raw: pd.DataFrame,
    y_raw: pd.Series | np.ndarray,
    *,
    min_columns_after_drop: int = 3,
) -> Tuple[pd.DataFrame, np.ndarray, Dict[str, int]]:
    """
    - Coerce to numeric
    - Replace infs with NaN
    - Drop all-NaN / constant cols
    - Align X/y (drop rows with y NaN)
    - Return sanitized X, y, and a dict of offending-feature counts
    """
    if isinstance(y_raw, pd.Series):
        y = y_raw.to_numpy()
    else:
        y = np.asarray(y_raw)

    X = sanitize_frame(X_raw)
    offenders = summarize_nan_issues(X)
    X = drop_all_nan_and_constant_cols(X)

    # Drop rows where y is NaN
    mask = np.isfinite(y)
    if mask.sum() < len(y):
        X = X.loc[mask]
        y = y[mask]

    # After dropping rows for y, re-check columns that became all all-NaN:
    X = X.dropna(axis=1, how="all")

    if X.shape[1] < min_columns_after_drop:
        # leave it to caller to decide fallback; we still return something valid
        pass

    return X, y, offenders


def score_with_ridge(model: Pipeline, X_pred: pd.DataFrame, log) -> pd.Series:
    """
    Score using fitted pipeline with proper preprocessing.
    """
    from models.linear_safety import sanitize_frame, drop_all_nan_and_constant_cols

    Xp = sanitize_frame(X_pred)
    # Align columns to training columns if you cache them:
    # Keep order & subset to model's training columns if you store them.
    # If you don't store cols, rely on imputer to handle new NaNs.
    # Drop columns that are completely NaN (new symbols/dates)
    Xp = drop_all_nan_and_constant_cols(Xp)

    scores = model.predict(Xp)  # pipeline handles imputation & scaling
    return pd.Series(scores, index=Xp.index)






