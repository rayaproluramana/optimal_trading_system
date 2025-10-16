"""
Breakout Imminence Model

Binary classifier trained on candidates to predict "breakout within K bars"
using survival hazard, volume signals, and Alpha DNA features.
"""

import pandas as pd
import numpy as np
from typing import Dict, List, Optional, Tuple, Any
import logging
from datetime import datetime
# REMOVED: from sklearn.model_selection import TimeSeriesSplit - using PurgedCVTrainer instead
from core_functionality.purged_cv_utility import PurgedCVTrainer, PurgedGroupTimeSeriesSplit
from sklearn.calibration import CalibratedClassifierCV
from sklearn.metrics import precision_recall_curve, roc_auc_score
import joblib

logger = logging.getLogger(__name__)

class BreakoutImminenceModel:
    """
    Predicts probability of breakout within K bars for candidate symbols.
    
    Features:
    - Survival hazard features (current hazard, Δhazard, EMA(hazard))
    - Volume signals (RVOL, volume z-score, OBV, ADL, VWAP pressure)
    - Proximity metrics (distance to breakout level)
    - Squeeze statistics (length, band width)
    - Alpha DNA vector (symbol personality)
    - Regime probabilities
    """
    
    def __init__(self, config: Optional[Dict[str, Any]] = None):
        """Initialize imminence model."""
        self.config = config or self._get_default_config()
        self.model = None
        self.calibrated_model = None
        self.feature_importance_ = None
        self.is_fitted = False
        
    def _get_default_config(self) -> Dict[str, Any]:
        """Get default configuration."""
        return {
            'imminence': {
                'horizon_bars': 5,  # K bars for daily, 6 for 60m
                'min_samples': 1000,
                'test_size': 0.2,
                'cv_folds': 5,
                'purge_days': 5,  # Purge period for time series CV
                'embargo_days': 3,  # Embargo period
                'calibration_method': 'isotonic',
                'random_state': 42,
                
                # Feature groups
                'features': {
                    'hazard_features': [
                        'hazard_current', 'hazard_delta', 'hazard_ema',
                        'hazard_acceleration', 'hazard_volatility'
                    ],
                    'volume_features': [
                        'rvol_5', 'rvol_20', 'vol_z_5', 'obv_sma', 'adl_sma',
                        'vwap_pressure', 'vwap_pressure_atr'
                    ],
                    'proximity_features': [
                        'proximity_to_upper', 'breakout_proximity',
                        'squeeze_length', 'band_width_ratio'
                    ],
                    'dna_features': [
                        'dna_follow_through_5', 'dna_adverse_excursion',
                        'dna_volume_thrust_success', 'dna_bull_success_rate'
                    ],
                    'regime_features': [
                        'regime_bull_prob', 'regime_bear_prob', 
                        'regime_sideways_prob', 'regime_transition_prob'
                    ]
                },
                
                # Model parameters
                'model_params': {
                    'n_estimators': 100,
                    'max_depth': 6,
                    'learning_rate': 0.1,
                    'subsample': 0.8,
                    'colsample_bytree': 0.8,
                    'random_state': 42
                }
            }
        }
    
    def prepare_features(self, candidates_df: pd.DataFrame, 
                        volume_features: pd.DataFrame,
                        alpha_dna: Dict[str, np.ndarray],
                        regime_probs: pd.DataFrame) -> pd.DataFrame:
        """
        Prepare feature matrix for imminence model.
        
        Args:
            candidates_df: DataFrame with candidate symbols and timestamps
            volume_features: DataFrame with volume trajectory features
            alpha_dna: Dictionary mapping symbols to DNA vectors
            regime_probs: DataFrame with regime probabilities
            
        Returns:
            Feature matrix with all required features
        """
        logger.info("Preparing features for imminence model")
        
        features_list = []
        
        for _, candidate in candidates_df.iterrows():
            symbol = candidate['symbol']
            timestamp = candidate['timestamp']
            
            # Get volume features for this symbol and timestamp
            symbol_volume = volume_features[
                (volume_features['symbol'] == symbol) & 
                (volume_features['timestamp'] == timestamp)
            ]
            
            if symbol_volume.empty:
                continue
            
            # Get regime probabilities
            symbol_regime = regime_probs[
                (regime_probs['symbol'] == symbol) & 
                (regime_probs['timestamp'] == timestamp)
            ]
            
            # Get Alpha DNA
            dna_vector = alpha_dna.get(symbol, np.zeros(50))
            
            # Create feature row
            feature_row = {
                'symbol': symbol,
                'timestamp': timestamp,
                'candidate_id': candidate.get('candidate_id', f"{symbol}_{timestamp}")
            }
            
            # Add volume features
            for feature in self.config['imminence']['features']['volume_features']:
                if feature in symbol_volume.columns:
                    feature_row[feature] = symbol_volume[feature].iloc[0]
                else:
                    feature_row[feature] = 0.0
            
            # Add proximity features
            for feature in self.config['imminence']['features']['proximity_features']:
                if feature in symbol_volume.columns:
                    feature_row[feature] = symbol_volume[feature].iloc[0]
                else:
                    feature_row[feature] = 0.0
            
            # Add DNA features (first few components)
            dna_features = self.config['imminence']['features']['dna_features']
            for i, feature in enumerate(dna_features):
                if i < len(dna_vector):
                    feature_row[feature] = dna_vector[i]
                else:
                    feature_row[feature] = 0.0
            
            # Add regime features
            for feature in self.config['imminence']['features']['regime_features']:
                if not symbol_regime.empty and feature in symbol_regime.columns:
                    feature_row[feature] = symbol_regime[feature].iloc[0]
                else:
                    feature_row[feature] = 0.25  # Equal probability
            
            # Add hazard features (mock for now)
            hazard_features = self.config['imminence']['features']['hazard_features']
            for feature in hazard_features:
                feature_row[feature] = np.random.uniform(0, 1)  # Mock hazard features
            
            features_list.append(feature_row)
        
        features_df = pd.DataFrame(features_list)
        
        logger.info(f"Prepared {len(features_df)} feature rows with {len(features_df.columns)} features")
        return features_df
    
    def create_labels(self, candidates_df: pd.DataFrame, 
                     ohlcv_data: Dict[str, pd.DataFrame],
                     horizon_bars: Optional[int] = None) -> pd.Series:
        """
        Create labels for imminence model.
        
        Args:
            candidates_df: DataFrame with candidate symbols and timestamps
            ohlcv_data: Dictionary mapping symbols to OHLCV data
            horizon_bars: Number of bars to look ahead (if None, use config)
            
        Returns:
            Series with binary labels (1 if breakout within horizon)
        """
        if horizon_bars is None:
            horizon_bars = self.config['imminence']['horizon_bars']
        
        logger.info(f"Creating labels for {horizon_bars}-bar horizon")
        
        labels = []
        
        for _, candidate in candidates_df.iterrows():
            symbol = candidate['symbol']
            timestamp = candidate['timestamp']
            
            if symbol not in ohlcv_data:
                labels.append(0)
                continue
            
            symbol_data = ohlcv_data[symbol]
            
            # Find candidate timestamp in data
            candidate_idx = symbol_data.index.get_loc(timestamp)
            
            # Check if breakout occurs within horizon
            breakout_occurred = False
            
            for i in range(1, min(horizon_bars + 1, len(symbol_data) - candidate_idx)):
                check_idx = candidate_idx + i
                
                # Simple breakout detection (price above recent high)
                recent_high = symbol_data.iloc[candidate_idx:check_idx]['high'].max()
                current_high = symbol_data.iloc[check_idx]['high']
                
                if current_high > recent_high * 1.01:  # 1% breakout threshold
                    breakout_occurred = True
                    break
            
            labels.append(1 if breakout_occurred else 0)
        
        labels_series = pd.Series(labels, index=candidates_df.index)
        
        logger.info(f"Created labels: {labels_series.sum()}/{len(labels_series)} positive ({labels_series.mean():.1%})")
        return labels_series
    
    def fit(self, X: pd.DataFrame, y: pd.Series, 
            timestamps: Optional[pd.Series] = None) -> 'BreakoutImminenceModel':
        """
        Fit the imminence model with purged time series cross-validation.
        
        Args:
            X: Feature matrix
            y: Binary labels
            timestamps: Timestamps for purged CV
            
        Returns:
            Fitted model
        """
        logger.info("Fitting breakout imminence model")
        
        if len(X) < self.config['imminence']['min_samples']:
            logger.warning(f"Insufficient samples: {len(X)} < {self.config['imminence']['min_samples']}")
            return self
        
        # Prepare features (exclude metadata columns)
        feature_cols = [col for col in X.columns if col not in ['symbol', 'timestamp', 'candidate_id']]
        X_features = X[feature_cols].fillna(0)
        
        # Handle timestamps for purged CV
        if timestamps is None:
            timestamps = X['timestamp'] if 'timestamp' in X.columns else pd.Series(range(len(X)))
        
        # Create purged time series splits
        cv_splits = self._create_purged_splits(timestamps)
        
        # Initialize model
        from lightgbm import LGBMClassifier
        self.model = LGBMClassifier(**self.config['imminence']['model_params'])
        
        # Fit with purged CV
        cv_scores = []
        feature_importance_list = []
        
        for train_idx, val_idx in cv_splits:
            X_train, X_val = X_features.iloc[train_idx], X_features.iloc[val_idx]
            y_train, y_val = y.iloc[train_idx], y.iloc[val_idx]
            
            # Fit model
            self.model.fit(X_train, y_train)
            
            # Predict and score
            y_pred_proba = self.model.predict_proba(X_val)[:, 1]
            score = roc_auc_score(y_val, y_pred_proba)
            cv_scores.append(score)
            
            # Collect feature importance
            feature_importance_list.append(self.model.feature_importances_)
        
        # Average feature importance
        self.feature_importance_ = np.mean(feature_importance_list, axis=0)
        
        # Fit final model on all data
        self.model.fit(X_features, y)
        
        # Calibrate probabilities
        self.calibrated_model = CalibratedClassifierCV(
            self.model, 
            method=self.config['imminence']['calibration_method'],
            cv=3
        )
        self.calibrated_model.fit(X_features, y)
        
        self.is_fitted = True
        
        logger.info(f"Model fitted with CV AUC: {np.mean(cv_scores):.3f} ± {np.std(cv_scores):.3f}")
        logger.info(f"Feature importance top 5: {self._get_top_features(5)}")
        
        return self
    
    def _create_purged_splits(self, timestamps: pd.Series) -> List[Tuple[np.ndarray, np.ndarray]]:
        """Create purged time series cross-validation splits."""
        purge_days = self.config['imminence']['purge_days']
        embargo_days = self.config['imminence']['embargo_days']
        cv_folds = self.config['imminence']['cv_folds']
        
        # Sort by timestamp
        sorted_indices = timestamps.argsort()
        sorted_timestamps = timestamps.iloc[sorted_indices]
        
        splits = []
        n_samples = len(timestamps)
        
        for i in range(cv_folds):
            # Calculate split points
            val_start = int((i + 1) * n_samples / (cv_folds + 1))
            val_end = int((i + 2) * n_samples / (cv_folds + 1))
            
            # Create validation set
            val_indices = sorted_indices[val_start:val_end]
            
            # Create training set with purge and embargo
            train_indices = []
            val_start_time = sorted_timestamps.iloc[val_start]
            val_end_time = sorted_timestamps.iloc[val_end - 1]
            
            for j, idx in enumerate(sorted_indices):
                timestamp = sorted_timestamps.iloc[j]
                
                # Check purge period
                if timestamp >= val_start_time - pd.Timedelta(days=purge_days):
                    continue
                
                # Check embargo period
                if timestamp <= val_end_time + pd.Timedelta(days=embargo_days):
                    continue
                
                train_indices.append(idx)
            
            splits.append((np.array(train_indices), val_indices))
        
        return splits
    
    def _get_top_features(self, n: int) -> List[str]:
        """Get top N features by importance."""
        if self.feature_importance_ is None:
            return []
        
        feature_cols = [col for col in self.model.feature_name_ if col not in ['symbol', 'timestamp', 'candidate_id']]
        top_indices = np.argsort(self.feature_importance_)[-n:][::-1]
        return [feature_cols[i] for i in top_indices]
    
    def predict_proba(self, X: pd.DataFrame) -> np.ndarray:
        """
        Predict probability of breakout within horizon.
        
        Args:
            X: Feature matrix
            
        Returns:
            Array of probabilities
        """
        if not self.is_fitted:
            raise ValueError("Model must be fitted before prediction")
        
        feature_cols = [col for col in X.columns if col not in ['symbol', 'timestamp', 'candidate_id']]
        X_features = X[feature_cols].fillna(0)
        
        if self.calibrated_model is not None:
            return self.calibrated_model.predict_proba(X_features)[:, 1]
        else:
            return self.model.predict_proba(X_features)[:, 1]
    
    def predict(self, X: pd.DataFrame, threshold: float = 0.5) -> np.ndarray:
        """
        Predict binary labels.
        
        Args:
            X: Feature matrix
            threshold: Classification threshold
            
        Returns:
            Array of binary predictions
        """
        proba = self.predict_proba(X)
        return (proba >= threshold).astype(int)
    
    def evaluate(self, X: pd.DataFrame, y: pd.Series) -> Dict[str, float]:
        """
        Evaluate model performance.
        
        Args:
            X: Feature matrix
            y: True labels
            
        Returns:
            Dictionary with evaluation metrics
        """
        if not self.is_fitted:
            raise ValueError("Model must be fitted before evaluation")
        
        y_pred_proba = self.predict_proba(X)
        y_pred = self.predict(X)
        
        # Compute metrics
        auc = roc_auc_score(y, y_pred_proba)
        
        # Precision-Recall curve
        precision, recall, thresholds = precision_recall_curve(y, y_pred_proba)
        
        # Find optimal threshold (maximize F1)
        f1_scores = 2 * (precision * recall) / (precision + recall + 1e-8)
        optimal_idx = np.argmax(f1_scores)
        optimal_threshold = thresholds[optimal_idx]
        
        # Compute metrics at optimal threshold
        y_pred_optimal = (y_pred_proba >= optimal_threshold).astype(int)
        
        from sklearn.metrics import precision_score, recall_score, f1_score, accuracy_score
        
        metrics = {
            'auc': auc,
            'precision': precision_score(y, y_pred_optimal),
            'recall': recall_score(y, y_pred_optimal),
            'f1': f1_score(y, y_pred_optimal),
            'accuracy': accuracy_score(y, y_pred_optimal),
            'optimal_threshold': optimal_threshold,
            'positive_rate': y.mean()
        }
        
        logger.info(f"Model evaluation: AUC={auc:.3f}, F1={metrics['f1']:.3f}, Precision={metrics['precision']:.3f}")
        
        return metrics
    
    def save_model(self, filepath: str):
        """Save fitted model."""
        if not self.is_fitted:
            raise ValueError("Model must be fitted before saving")
        
        model_data = {
            'model': self.model,
            'calibrated_model': self.calibrated_model,
            'feature_importance': self.feature_importance_,
            'config': self.config,
            'is_fitted': self.is_fitted
        }
        
        joblib.dump(model_data, filepath)
        logger.info(f"Model saved to {filepath}")
    
    def load_model(self, filepath: str):
        """Load fitted model."""
        model_data = joblib.load(filepath)
        
        self.model = model_data['model']
        self.calibrated_model = model_data['calibrated_model']
        self.feature_importance_ = model_data['feature_importance']
        self.config = model_data['config']
        self.is_fitted = model_data['is_fitted']
        
        logger.info(f"Model loaded from {filepath}")
