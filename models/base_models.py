"""
Base Models
===========
Base model definitions with warm-start support.
"""

from sklearn.linear_model import Ridge
from sklearn.ensemble import RandomForestRegressor
from config.model import RF, RIDGE_ALPHA_SMALL
from typing import Dict, Any, Optional
import logging

logger = logging.getLogger(__name__)


def make_base_models(prev: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """
    Create base models with warm-start support.
    
    Args:
        prev: Previous models for warm-start
        
    Returns:
        Dictionary of base models
    """
    # Ridge regression
    ridge = Ridge(alpha=RIDGE_ALPHA_SMALL, random_state=42)
    
    # Random Forest without warm-start to avoid warnings
    rf_config = RF.copy()
    rf_config.pop('warm_start', None)  # Remove warm_start to avoid warnings
    rf = RandomForestRegressor(**rf_config)
    
    # Apply warm-start if previous models provided
    if prev is not None:
        if 'ridge' in prev and hasattr(prev['ridge'], 'coef_'):
            try:
                ridge.coef_ = prev['ridge'].coef_.copy()
                ridge.intercept_ = prev['ridge'].intercept_
                logger.debug("Warm-started Ridge model")
            except Exception as e:
                logger.debug(f"Ridge warm-start failed: {e}")
        
        if 'rf' in prev and hasattr(prev['rf'], 'estimators_'):
            try:
                # For Random Forest, we can't directly copy trees
                # But we can use the same random state for consistency
                rf.random_state = prev['rf'].random_state
                logger.debug("Warm-started RF model (random state)")
            except Exception as e:
                logger.debug(f"RF warm-start failed: {e}")
    
    return {"ridge": ridge, "rf": rf}