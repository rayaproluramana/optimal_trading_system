"""
Model Configuration
==================
Configuration parameters for model training and ensemble system.
"""

# Walk-forward training parameters (relaxed for better model activation)
MIN_HISTORY_DAYS = 5       # was 15 - further relaxed
MIN_TRAIN_SAMPLES = 8      # was 12-15 - further relaxed

# Feature flags
USE_LEGACY_WF = False      # Kill legacy walk-forward path
MIN_UNIQUE_DATES = 5       # minimum unique dates required
MAX_EXPANDING_DAYS = 180   # cap expanding WF window (~9 months)

# Baseline fallback
USE_BASELINE_FALLBACK = True

# Meta-learner configuration
META_NO_CV_THRESHOLD = 200  # Use no-CV meta when n_samples < this

# Regularization parameters
RIDGE_ALPHA_SMALL = 0.5    # For small datasets
RIDGE_ALPHA_LARGE = 0.3    # For large datasets

# Random Forest configuration
RF = dict(
    n_estimators=200,
    min_samples_leaf=3,
    random_state=42,
    n_jobs=-1
)

# Task configuration
TASK_CONFIG = {
    'kind': 'regression',
    'horizon': '3d',
    'target_col': 'fwd_ret_3d'
}

# Feature engineering
FEATURE_CONFIG = {
    'min_data_points': 1,
    'rolling_windows': [5, 10, 20, 50],
    'technical_indicators': True,
    'alpha_dna': True
}

# Cross-validation
CV_CONFIG = {
    'n_splits': 5,
    'embargo_pct': 0.01,
    'time_purged': True
}
