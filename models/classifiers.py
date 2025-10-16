"""
Classifier Module
=================

Implements calibrated RandomForestClassifier with class-imbalance awareness.
"""

import numpy as np
import pandas as pd
import logging
from typing import Tuple, Optional, Dict, Any
from sklearn.ensemble import RandomForestClassifier
from sklearn.calibration import CalibratedClassifierCV
from sklearn.metrics import classification_report, confusion_matrix
from sklearn.utils.class_weight import compute_class_weight

logger = logging.getLogger(__name__)

def train_calibrated_rf(X_train: np.ndarray, y_train: np.ndarray, 
                       method: str = "isotonic", n_estimators: int = 400,
                       random_state: int = 42) -> CalibratedClassifierCV:
    """
    Train a calibrated RandomForestClassifier with class balancing.
    
    Args:
        X_train: Training features
        y_train: Training class labels (0, 1, 2)
        method: Calibration method ("isotonic" or "sigmoid")
        n_estimators: Number of trees in forest
        random_state: Random seed
    
    Returns:
        Calibrated classifier
    """
    classes = np.array([0, 1, 2])
    
    # Compute balanced class weights
    cw = compute_class_weight("balanced", classes=classes, y=y_train)
    class_weight = {c: w for c, w in zip(classes, cw)}
    
    logger.info(f"Class weights: {class_weight}")
    
    # Create RandomForestClassifier
    rf = RandomForestClassifier(
        n_estimators=n_estimators,
        max_depth=None,
        min_samples_leaf=3,
        n_jobs=-1,
        random_state=random_state,
        class_weight=class_weight,
        oob_score=False
    )
    
    # Calibrate the classifier
    clf = CalibratedClassifierCV(rf, method=method, cv=3)
    clf.fit(X_train, y_train)
    
    logger.info(f"Trained calibrated RandomForestClassifier with {n_estimators} trees")
    return clf

def make_trade_scores(clf: CalibratedClassifierCV, X: np.ndarray, 
                     symbol: str, bucket_stats: Optional[Dict[str, Dict[str, float]]] = None) -> Tuple[np.ndarray, ...]:
    """
    Convert classifier probabilities to trade scores.
    
    Args:
        clf: Trained calibrated classifier
        X: Feature matrix
        symbol: Symbol name for bucket stats lookup
        bucket_stats: Optional bucket mean statistics
    
    Returns:
        Tuple of (P_down, P_mid, P_up, edge, score)
    """
    proba = clf.predict_proba(X)  # cols in class order [0,1,2]
    P_down, P_mid, P_up = proba[:, 0], proba[:, 1], proba[:, 2]
    edge = P_up - P_down
    
    if bucket_stats is None:
        score = edge
    else:
        stats = bucket_stats.get(symbol, {"mu_down": -0.01, "mu_mid": 0.0, "mu_up": 0.01})
        mu = np.array([stats["mu_down"], stats["mu_mid"], stats["mu_up"]])
        exp_ret = (proba * mu).sum(axis=1)
        score = edge * np.maximum(0.0, exp_ret)
    
    return P_down, P_mid, P_up, edge, score

def eval_classifier(y_true: np.ndarray, proba: np.ndarray) -> Dict[str, Any]:
    """
    Evaluate classifier performance.
    
    Args:
        y_true: True class labels
        proba: Predicted probabilities
    
    Returns:
        Dictionary with evaluation metrics
    """
    y_pred = proba.argmax(axis=1)
    
    # Classification report
    report = classification_report(y_true, y_pred, labels=[0, 1, 2], 
                                 target_names=['Down', 'Flat', 'Up'], 
                                 output_dict=True, zero_division=0)
    
    # Confusion matrix
    cm = confusion_matrix(y_true, y_pred, labels=[0, 1, 2])
    
    # Class distribution
    class_dist = {i: np.sum(y_true == i) for i in [0, 1, 2]}
    
    logger.info(f"Classification Report:\n{classification_report(y_true, y_pred, labels=[0,1,2], target_names=['Down','Flat','Up'])}")
    
    return {
        'classification_report': report,
        'confusion_matrix': cm,
        'class_distribution': class_dist,
        'accuracy': report['accuracy']
    }

def predict_with_scores(clf: CalibratedClassifierCV, X: np.ndarray, 
                       symbol: str = "UNKNOWN", bucket_stats: Optional[Dict[str, Dict[str, float]]] = None) -> Dict[str, np.ndarray]:
    """
    Make predictions with trade scores.
    
    Args:
        clf: Trained classifier
        X: Feature matrix
        symbol: Symbol name
        bucket_stats: Optional bucket statistics
    
    Returns:
        Dictionary with predictions and scores
    """
    P_down, P_mid, P_up, edge, score = make_trade_scores(clf, X, symbol, bucket_stats)
    
    return {
        'P_down': P_down,
        'P_mid': P_mid, 
        'P_up': P_up,
        'edge': edge,
        'score': score,
        'predicted_class': np.argmax(np.column_stack([P_down, P_mid, P_up]), axis=1)
    }







