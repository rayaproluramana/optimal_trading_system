"""
Entry-Mode Meta-Learner

Chooses between ANTICIPATE, CONFIRM, and RETEST entry modes
to maximize after-cost edge based on symbol DNA, volume, and context.
"""

import pandas as pd
import numpy as np
from typing import Dict, List, Optional, Tuple, Any
import logging
from datetime import datetime
# REMOVED: from sklearn.model_selection import TimeSeriesSplit - using PurgedCVTrainer instead
from core_functionality.purged_cv_utility import PurgedCVTrainer, PurgedGroupTimeSeriesSplit
from sklearn.calibration import CalibratedClassifierCV
from sklearn.metrics import classification_report, confusion_matrix
import joblib

logger = logging.getLogger(__name__)

class EntryModeMetaLearner:
    """
    Meta-learner for choosing optimal entry mode.
    
    Entry Modes:
    1. ANTICIPATE: Place resting limit near top of base (pre-breakout)
    2. CONFIRM: Stop-limit through level (trigger = level*(1+ε), limit = trigger+δ)
    3. RETEST: Wait for breach, then buy pullback to level±tick
    
    Features:
    - p_imminent (from imminence model)
    - Calibrated P10/P50/P90 predictions
    - Interval width (P90-P10)
    - Volume thrust z-scores
    - VWAP pressure
    - Proximity to breakout level
    - Regime probabilities
    - Alpha DNA vector
    """
    
    def __init__(self, config: Optional[Dict[str, Any]] = None):
        """Initialize entry mode meta-learner."""
        self.config = config or self._get_default_config()
        self.model = None
        self.calibrated_model = None
        self.feature_importance_ = None
        self.is_fitted = False
        
    def _get_default_config(self) -> Dict[str, Any]:
        """Get default configuration."""
        return {
            'entry_mode': {
                'modes': ['ANTICIPATE', 'CONFIRM', 'RETEST'],
                'min_samples_per_mode': 100,
                'test_size': 0.2,
                'cv_folds': 5,
                'purge_days': 5,
                'embargo_days': 3,
                'calibration_method': 'isotonic',
                'random_state': 42,
                
                # Feature groups
                'features': {
                    'imminence_features': [
                        'p_imminent', 'imminence_confidence'
                    ],
                    'prediction_features': [
                        'p10', 'p50', 'p90', 'interval_width', 'p10_positive'
                    ],
                    'volume_features': [
                        'rvol_5', 'vol_z_5', 'vwap_pressure', 'vwap_pressure_atr'
                    ],
                    'proximity_features': [
                        'proximity_to_upper', 'breakout_proximity', 'squeeze_length'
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
                    'random_state': 42,
                    'objective': 'multiclass',
                    'num_class': 3
                },
                
                # Entry mode thresholds
                'mode_thresholds': {
                    'ANTICIPATE': 0.6,
                    'CONFIRM': 0.5,
                    'RETEST': 0.4
                },
                
                # Fallback logic
                'fallback_mode': 'CONFIRM',
                'min_mode_probability': 0.3
            }
        }
    
    def prepare_features(self, candidates_df: pd.DataFrame,
                        imminence_probs: pd.DataFrame,
                        conformal_predictions: pd.DataFrame,
                        volume_features: pd.DataFrame,
                        alpha_dna: Dict[str, np.ndarray],
                        regime_probs: pd.DataFrame) -> pd.DataFrame:
        """
        Prepare feature matrix for entry mode meta-learner.
        
        Args:
            candidates_df: DataFrame with candidate symbols and timestamps
            imminence_probs: DataFrame with imminence probabilities
            conformal_predictions: DataFrame with P10/P50/P90 predictions
            volume_features: DataFrame with volume trajectory features
            alpha_dna: Dictionary mapping symbols to DNA vectors
            regime_probs: DataFrame with regime probabilities
            
        Returns:
            Feature matrix with all required features
        """
        logger.info("Preparing features for entry mode meta-learner")
        
        features_list = []
        
        for _, candidate in candidates_df.iterrows():
            symbol = candidate['symbol']
            timestamp = candidate['timestamp']
            
            # Get imminence probability
            imminence_data = imminence_probs[
                (imminence_probs['symbol'] == symbol) & 
                (imminence_probs['timestamp'] == timestamp)
            ]
            
            # Get conformal predictions
            conformal_data = conformal_predictions[
                (conformal_predictions['symbol'] == symbol) & 
                (conformal_predictions['timestamp'] == timestamp)
            ]
            
            # Get volume features
            volume_data = volume_features[
                (volume_features['symbol'] == symbol) & 
                (volume_features['timestamp'] == timestamp)
            ]
            
            # Get regime probabilities
            regime_data = regime_probs[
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
            
            # Add imminence features
            if not imminence_data.empty:
                feature_row['p_imminent'] = imminence_data['probability'].iloc[0]
                feature_row['imminence_confidence'] = imminence_data.get('confidence', 0.5)
            else:
                feature_row['p_imminent'] = 0.5
                feature_row['imminence_confidence'] = 0.5
            
            # Add prediction features
            if not conformal_data.empty:
                feature_row['p10'] = conformal_data['p10'].iloc[0]
                feature_row['p50'] = conformal_data['p50'].iloc[0]
                feature_row['p90'] = conformal_data['p90'].iloc[0]
                feature_row['interval_width'] = conformal_data['p90'].iloc[0] - conformal_data['p10'].iloc[0]
                feature_row['p10_positive'] = 1 if conformal_data['p10'].iloc[0] > 0 else 0
            else:
                feature_row['p10'] = 0.0
                feature_row['p50'] = 0.0
                feature_row['p90'] = 0.0
                feature_row['interval_width'] = 0.0
                feature_row['p10_positive'] = 0
            
            # Add volume features
            volume_feature_names = self.config['entry_mode']['features']['volume_features']
            for feature in volume_feature_names:
                if not volume_data.empty and feature in volume_data.columns:
                    feature_row[feature] = volume_data[feature].iloc[0]
                else:
                    feature_row[feature] = 0.0
            
            # Add proximity features
            proximity_feature_names = self.config['entry_mode']['features']['proximity_features']
            for feature in proximity_feature_names:
                if not volume_data.empty and feature in volume_data.columns:
                    feature_row[feature] = volume_data[feature].iloc[0]
                else:
                    feature_row[feature] = 0.0
            
            # Add DNA features (first few components)
            dna_feature_names = self.config['entry_mode']['features']['dna_features']
            for i, feature in enumerate(dna_feature_names):
                if i < len(dna_vector):
                    feature_row[feature] = dna_vector[i]
                else:
                    feature_row[feature] = 0.0
            
            # Add regime features
            regime_feature_names = self.config['entry_mode']['features']['regime_features']
            for feature in regime_feature_names:
                if not regime_data.empty and feature in regime_data.columns:
                    feature_row[feature] = regime_data[feature].iloc[0]
                else:
                    feature_row[feature] = 0.25  # Equal probability
            
            features_list.append(feature_row)
        
        features_df = pd.DataFrame(features_list)
        
        logger.info(f"Prepared feature matrix: {features_df.shape}")
        return features_df
    
    def create_meta_labels(self, candidates_df: pd.DataFrame,
                          ohlcv_data: Dict[str, pd.DataFrame],
                          execution_costs: Dict[str, float]) -> pd.Series:
        """
        Create meta-labels by simulating all 3 entry modes and choosing the best.
        
        Args:
            candidates_df: DataFrame with candidate symbols and timestamps
            ohlcv_data: Dictionary mapping symbols to OHLCV data
            execution_costs: Dictionary mapping symbols to execution costs
            
        Returns:
            Series with optimal entry mode labels
        """
        logger.info("Creating meta-labels for entry mode selection")
        
        modes = self.config['entry_mode']['modes']
        labels = []
        
        for _, candidate in candidates_df.iterrows():
            symbol = candidate['symbol']
            timestamp = candidate['timestamp']
            
            if symbol not in ohlcv_data:
                labels.append('CONFIRM')  # Default fallback
                continue
            
            symbol_data = ohlcv_data[symbol]
            
            # Find candidate timestamp in data
            try:
                candidate_idx = symbol_data.index.get_loc(timestamp)
            except KeyError:
                labels.append('CONFIRM')
                continue
            
            # Simulate all 3 entry modes
            mode_pnls = {}
            
            for mode in modes:
                pnl = self._simulate_entry_mode(
                    symbol_data, candidate_idx, mode, 
                    execution_costs.get(symbol, 0.001)
                )
                mode_pnls[mode] = pnl
            
            # Choose mode with highest PnL
            best_mode = max(mode_pnls.keys(), key=lambda k: mode_pnls[k])
            labels.append(best_mode)
        
        labels_series = pd.Series(labels, index=candidates_df.index)
        
        # Log mode distribution
        mode_counts = labels_series.value_counts()
        logger.info(f"Meta-label distribution: {mode_counts.to_dict()}")
        
        return labels_series
    
    def _simulate_entry_mode(self, symbol_data: pd.DataFrame, 
                           candidate_idx: int, mode: str, 
                           execution_cost: float) -> float:
        """
        Simulate entry mode and return PnL.
        
        Args:
            symbol_data: OHLCV data for symbol
            candidate_idx: Index of candidate timestamp
            mode: Entry mode ('ANTICIPATE', 'CONFIRM', 'RETEST')
            execution_cost: Execution cost as fraction
            
        Returns:
            Simulated PnL
        """
        if candidate_idx >= len(symbol_data) - 10:  # Need future data
            return 0.0
        
        current_price = symbol_data.iloc[candidate_idx]['close']
        breakout_level = symbol_data.iloc[candidate_idx]['high'] * 1.01  # 1% above high
        
        if mode == 'ANTICIPATE':
            # Place limit order near breakout level
            entry_price = breakout_level * 0.995  # 0.5% below breakout
            
            # Check if filled within next 5 bars
            for i in range(1, min(6, len(symbol_data) - candidate_idx)):
                check_idx = candidate_idx + i
                high_price = symbol_data.iloc[check_idx]['high']
                
                if high_price >= entry_price:
                    # Order filled, calculate PnL
                    exit_price = symbol_data.iloc[check_idx]['close']
                    pnl = (exit_price - entry_price) / entry_price - execution_cost
                    return pnl
            
            return 0.0  # Order not filled
        
        elif mode == 'CONFIRM':
            # Stop-limit through breakout level
            trigger_price = breakout_level * 1.002  # 0.2% above breakout
            limit_price = trigger_price * 1.005    # 0.5% above trigger
            
            # Check if triggered within next 5 bars
            for i in range(1, min(6, len(symbol_data) - candidate_idx)):
                check_idx = candidate_idx + i
                high_price = symbol_data.iloc[check_idx]['high']
                
                if high_price >= trigger_price:
                    # Triggered, assume filled at limit price
                    exit_price = symbol_data.iloc[check_idx]['close']
                    pnl = (exit_price - limit_price) / limit_price - execution_cost
                    return pnl
            
            return 0.0  # Not triggered
        
        elif mode == 'RETEST':
            # Wait for breakout, then buy pullback
            breakout_occurred = False
            breakout_idx = None
            
            # Find breakout
            for i in range(1, min(6, len(symbol_data) - candidate_idx)):
                check_idx = candidate_idx + i
                high_price = symbol_data.iloc[check_idx]['high']
                
                if high_price >= breakout_level:
                    breakout_occurred = True
                    breakout_idx = check_idx
                    break
            
            if not breakout_occurred:
                return 0.0
            
            # Look for pullback after breakout
            for i in range(1, min(4, len(symbol_data) - breakout_idx)):
                pullback_idx = breakout_idx + i
                low_price = symbol_data.iloc[pullback_idx]['low']
                
                # Buy pullback near breakout level
                if low_price <= breakout_level * 1.005:  # Within 0.5% of breakout
                    entry_price = breakout_level * 1.002  # Slightly above breakout
                    exit_price = symbol_data.iloc[pullback_idx]['close']
                    pnl = (exit_price - entry_price) / entry_price - execution_cost
                    return pnl
            
            return 0.0  # No pullback found
        
        else:
            return 0.0
    
    def fit(self, X: pd.DataFrame, y: pd.Series, 
            timestamps: Optional[pd.Series] = None) -> 'EntryModeMetaLearner':
        """
        Fit the entry mode meta-learner.
        
        Args:
            X: Feature matrix
            y: Entry mode labels
            timestamps: Timestamps for purged CV
            
        Returns:
            Fitted model
        """
        logger.info("Fitting entry mode meta-learner")
        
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
        self.model = LGBMClassifier(**self.config['entry_mode']['model_params'])
        
        # Fit with purged CV
        cv_scores = []
        feature_importance_list = []
        
        for train_idx, val_idx in cv_splits:
            X_train, X_val = X_features.iloc[train_idx], X_features.iloc[val_idx]
            y_train, y_val = y.iloc[train_idx], y.iloc[val_idx]
            
            # Fit model
            self.model.fit(X_train, y_train)
            
            # Predict and score
            y_pred = self.model.predict(X_val)
            score = (y_pred == y_val).mean()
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
            method=self.config['entry_mode']['calibration_method'],
            cv=3
        )
        self.calibrated_model.fit(X_features, y)
        
        self.is_fitted = True
        
        logger.info(f"Model fitted with CV accuracy: {np.mean(cv_scores):.3f} ± {np.std(cv_scores):.3f}")
        logger.info(f"Feature importance top 5: {self._get_top_features(5)}")
        
        return self
    
    def _create_purged_splits(self, timestamps: pd.Series) -> List[Tuple[np.ndarray, np.ndarray]]:
        """Create purged time series cross-validation splits."""
        purge_days = self.config['entry_mode']['purge_days']
        embargo_days = self.config['entry_mode']['embargo_days']
        cv_folds = self.config['entry_mode']['cv_folds']
        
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
        Predict probabilities for each entry mode.
        
        Args:
            X: Feature matrix
            
        Returns:
            Array of probabilities for each mode
        """
        if not self.is_fitted:
            raise ValueError("Model must be fitted before prediction")
        
        feature_cols = [col for col in X.columns if col not in ['symbol', 'timestamp', 'candidate_id']]
        X_features = X[feature_cols].fillna(0)
        
        if self.calibrated_model is not None:
            return self.calibrated_model.predict_proba(X_features)
        else:
            return self.model.predict_proba(X_features)
    
    def predict(self, X: pd.DataFrame) -> np.ndarray:
        """
        Predict optimal entry mode.
        
        Args:
            X: Feature matrix
            
        Returns:
            Array of predicted entry modes
        """
        if not self.is_fitted:
            raise ValueError("Model must be fitted before prediction")
        
        proba = self.predict_proba(X)
        mode_indices = np.argmax(proba, axis=1)
        
        modes = self.config['entry_mode']['modes']
        predictions = [modes[i] for i in mode_indices]
        
        return np.array(predictions)
    
    def predict_with_confidence(self, X: pd.DataFrame) -> Tuple[np.ndarray, np.ndarray]:
        """
        Predict entry mode with confidence scores.
        
        Args:
            X: Feature matrix
            
        Returns:
            Tuple of (predictions, confidence_scores)
        """
        proba = self.predict_proba(X)
        mode_indices = np.argmax(proba, axis=1)
        confidence_scores = np.max(proba, axis=1)
        
        modes = self.config['entry_mode']['modes']
        predictions = [modes[i] for i in mode_indices]
        
        return np.array(predictions), confidence_scores
    
    def evaluate(self, X: pd.DataFrame, y: pd.Series) -> Dict[str, Any]:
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
        
        y_pred = self.predict(X)
        y_pred_proba = self.predict_proba(X)
        
        # Classification report
        report = classification_report(y, y_pred, output_dict=True)
        
        # Confusion matrix
        cm = confusion_matrix(y, y_pred)
        
        # Mode-specific metrics
        modes = self.config['entry_mode']['modes']
        mode_metrics = {}
        
        for i, mode in enumerate(modes):
            mode_mask = y == mode
            if mode_mask.sum() > 0:
                mode_accuracy = (y_pred[mode_mask] == mode).mean()
                mode_metrics[f'{mode}_accuracy'] = mode_accuracy
        
        metrics = {
            'overall_accuracy': report['accuracy'],
            'macro_avg_precision': report['macro avg']['precision'],
            'macro_avg_recall': report['macro avg']['recall'],
            'macro_avg_f1': report['macro avg']['f1-score'],
            'confusion_matrix': cm.tolist(),
            'mode_metrics': mode_metrics,
            'class_report': report
        }
        
        logger.info(f"Model evaluation: Accuracy={metrics['overall_accuracy']:.3f}, "
                   f"Macro F1={metrics['macro_avg_f1']:.3f}")
        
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
