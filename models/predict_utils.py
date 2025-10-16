"""
Prediction Utilities for Unified Model Scoring
============================================

Converts model outputs to unified scores regardless of task type.
"""

import numpy as np
import logging

logger = logging.getLogger(__name__)

def model_to_score(model, X, task_kind, bucket_means=None, proba_class=1):
    """
    Returns a 1-D np.array of 'score':
    - regression: direct predict()
    - classification: expected return from class probabilities; 
      if bucket_means is None, use proba of class=proba_class.
    """
    if task_kind != "classification":
        return np.asarray(model.predict(X))

    if hasattr(model, "predict_proba"):
        P = model.predict_proba(X)
        if bucket_means:
            # expected return = sum_k p_k * mu_k
            mus = np.array([bucket_means.get(k, 0.0) for k in range(P.shape[1])])
            return (P * mus).sum(axis=1)
        return P[:, proba_class]
    # fallback to decision_function or predict
    if hasattr(model, "decision_function"):
        return np.asarray(model.decision_function(X))
    return np.asarray(model.predict(X))







