"""
Entry Policy Head

Learns optimal hyper-parameters (ε, δ, stop multiple, min hold) 
from context instead of using fixed configurations.
"""

import pandas as pd
import numpy as np
from typing import Dict, List, Optional, Tuple, Any
import logging
from datetime import datetime
# REMOVED: from sklearn.model_selection import TimeSeriesSplit - using PurgedCVTrainer instead
from core_functionality.purged_cv_utility import PurgedCVTrainer, PurgedGroupTimeSeriesSplit
from sklearn.metrics import mean_squared_error, mean_absolute_error
import joblib

logger = logging.getLogger(__name__)

class EntryPolicyHead:
    """
    Learns optimal policy parameters for entry modes.
    
    Policy Parameters:
    - epsilon: Trigger offset for CONFIRM mode (level * (1 + ε))
    - delta: Limit offset for CONFIRM mode (trigger + δ)
    - stop_atr_mult: Stop loss multiple (ATR * multiplier)
    - min_hold_bars: Minimum holding period
    - anticipate_offset: Offset for ANTICIPATE mode
    - retest_tolerance: Tolerance for RETEST mode
    """
    
    def __init__(self, config: Optional[Dict[str, Any]] = None):
        """Initialize policy head."""
        self.config = config or self._get_default_config()
        self.models = {}  # One model per parameter
        self.is_fitted = False
        
    def _get_default_config(self) -> Dict[str, Any]:
        """Get default configuration."""
        return {
            'policy_head': {
                'parameters': {
                    'epsilon': {'min': 0.001, 'max': 0.01, 'default': 0.002},  # 0.1% to 1%
                    'delta': {'min': 0.002, 'max': 0.02, 'default': 0.005},     # 0.2% to 2%
                    'stop_atr_mult': {'min': 1.0, 'max': 3.0, 'default': 2.0}, # 1x to 3x ATR
                    'min_hold_bars': {'min': 1, 'max': 10, 'default': 3},       # 1 to 10 bars
                    'anticipate_offset': {'min': 0.005, 'max': 0.02, 'default': 0.01}, # 0.5% to 2%
                    'retest_tolerance': {'min': 0.002, 'max': 0.01, 'default': 0.005}  # 0.2% to 1%
                },
                
                'model_params': {
                    'n_estimators': 50,
                    'max_depth': 4,
                    'learning_rate': 0.1,
                    'subsample': 0.8,
                    'colsample_bytree': 0.8,
                    'random_state': 42
                },
                
                'cv_folds': 5,
                'purge_days': 5,
                'embargo_days': 3,
                'test_size': 0.2,
                'random_state': 42
            }
        }
    
    def prepare_features(self, candidates_df: pd.DataFrame,
                        imminence_probs: pd.DataFrame,
                        conformal_predictions: pd.DataFrame,
                        volume_features: pd.DataFrame,
                        alpha_dna: Dict[str, np.ndarray],
                        regime_probs: pd.DataFrame) -> pd.DataFrame:
        """
        Prepare feature matrix for policy head.
        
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
        logger.info("Preparing features for policy head")
        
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
            else:
                feature_row['p_imminent'] = 0.5
            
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
            volume_feature_names = ['rvol_5', 'vol_z_5', 'vwap_pressure', 'vwap_pressure_atr']
            for feature in volume_feature_names:
                if not volume_data.empty and feature in volume_data.columns:
                    feature_row[feature] = volume_data[feature].iloc[0]
                else:
                    feature_row[feature] = 0.0
            
            # Add proximity features
            proximity_feature_names = ['proximity_to_upper', 'breakout_proximity', 'squeeze_length']
            for feature in proximity_feature_names:
                if not volume_data.empty and feature in volume_data.columns:
                    feature_row[feature] = volume_data[feature].iloc[0]
                else:
                    feature_row[feature] = 0.0
            
            # Add DNA features (first few components)
            dna_feature_names = ['dna_follow_through_5', 'dna_adverse_excursion', 
                               'dna_volume_thrust_success', 'dna_bull_success_rate']
            for i, feature in enumerate(dna_feature_names):
                if i < len(dna_vector):
                    feature_row[feature] = dna_vector[i]
                else:
                    feature_row[feature] = 0.0
            
            # Add regime features
            regime_feature_names = ['regime_bull_prob', 'regime_bear_prob', 
                                  'regime_sideways_prob', 'regime_transition_prob']
            for feature in regime_feature_names:
                if not regime_data.empty and feature in regime_data.columns:
                    feature_row[feature] = regime_data[feature].iloc[0]
                else:
                    feature_row[feature] = 0.25  # Equal probability
            
            features_list.append(feature_row)
        
        features_df = pd.DataFrame(features_list)
        
        logger.info(f"Prepared feature matrix: {features_df.shape}")
        return features_df
    
    def create_policy_targets(self, candidates_df: pd.DataFrame,
                            ohlcv_data: Dict[str, pd.DataFrame],
                            execution_costs: Dict[str, float]) -> pd.DataFrame:
        """
        Create policy parameter targets by optimizing for maximum PnL.
        
        Args:
            candidates_df: DataFrame with candidate symbols and timestamps
            ohlcv_data: Dictionary mapping symbols to OHLCV data
            execution_costs: Dictionary mapping symbols to execution costs
            
        Returns:
            DataFrame with optimal policy parameters
        """
        logger.info("Creating policy parameter targets")
        
        parameters = self.config['policy_head']['parameters']
        targets_list = []
        
        for _, candidate in candidates_df.iterrows():
            symbol = candidate['symbol']
            timestamp = candidate['timestamp']
            
            if symbol not in ohlcv_data:
                # Use default parameters
                target_row = {param: params['default'] for param, params in parameters.items()}
                target_row['symbol'] = symbol
                target_row['timestamp'] = timestamp
                targets_list.append(target_row)
                continue
            
            symbol_data = ohlcv_data[symbol]
            
            # Find candidate timestamp in data
            try:
                candidate_idx = symbol_data.index.get_loc(timestamp)
            except KeyError:
                target_row = {param: params['default'] for param, params in parameters.items()}
                target_row['symbol'] = symbol
                target_row['timestamp'] = timestamp
                targets_list.append(target_row)
                continue
            
            # Optimize each parameter
            target_row = {'symbol': symbol, 'timestamp': timestamp}
            
            for param_name, param_config in parameters.items():
                optimal_value = self._optimize_parameter(
                    symbol_data, candidate_idx, param_name, param_config,
                    execution_costs.get(symbol, 0.001)
                )
                target_row[param_name] = optimal_value
            
            targets_list.append(target_row)
        
        targets_df = pd.DataFrame(targets_list)
        
        logger.info(f"Created policy targets: {targets_df.shape}")
        return targets_df
    
    def _optimize_parameter(self, symbol_data: pd.DataFrame, candidate_idx: int,
                          param_name: str, param_config: Dict[str, float],
                          execution_cost: float) -> float:
        """
        Optimize a single parameter by grid search.
        
        Args:
            symbol_data: OHLCV data for symbol
            candidate_idx: Index of candidate timestamp
            param_name: Parameter name
            param_config: Parameter configuration
            execution_cost: Execution cost
            
        Returns:
            Optimal parameter value
        """
        min_val = param_config['min']
        max_val = param_config['max']
        default_val = param_config['default']
        
        # Create parameter grid
        n_points = 10
        param_values = np.linspace(min_val, max_val, n_points)
        
        best_value = default_val
        best_pnl = -np.inf
        
        for param_value in param_values:
            # Simulate trading with this parameter value
            pnl = self._simulate_with_parameter(
                symbol_data, candidate_idx, param_name, param_value, execution_cost
            )
            
            if pnl > best_pnl:
                best_pnl = pnl
                best_value = param_value
        
        return best_value
    
    def _simulate_with_parameter(self, symbol_data: pd.DataFrame, candidate_idx: int,
                               param_name: str, param_value: float,
                               execution_cost: float) -> float:
        """
        Simulate trading with specific parameter value.
        
        Args:
            symbol_data: OHLCV data for symbol
            candidate_idx: Index of candidate timestamp
            param_name: Parameter name
            param_value: Parameter value
            execution_cost: Execution cost
            
        Returns:
            Simulated PnL
        """
        if candidate_idx >= len(symbol_data) - 10:  # Need future data
            return 0.0
        
        current_price = symbol_data.iloc[candidate_idx]['close']
        breakout_level = symbol_data.iloc[candidate_idx]['high'] * 1.01
        
        if param_name == 'epsilon':
            # CONFIRM mode trigger offset
            trigger_price = breakout_level * (1 + param_value)
            
            # Check if triggered within next 5 bars
            for i in range(1, min(6, len(symbol_data) - candidate_idx)):
                check_idx = candidate_idx + i
                high_price = symbol_data.iloc[check_idx]['high']
                
                if high_price >= trigger_price:
                    # Triggered, assume filled at trigger price
                    exit_price = symbol_data.iloc[check_idx]['close']
                    pnl = (exit_price - trigger_price) / trigger_price - execution_cost
                    return pnl
            
            return 0.0
        
        elif param_name == 'delta':
            # CONFIRM mode limit offset
            trigger_price = breakout_level * 1.002
            limit_price = trigger_price * (1 + param_value)
            
            # Check if triggered within next 5 bars
            for i in range(1, min(6, len(symbol_data) - candidate_idx)):
                check_idx = candidate_idx + i
                high_price = symbol_data.iloc[check_idx]['high']
                
                if high_price >= trigger_price:
                    # Triggered, assume filled at limit price
                    exit_price = symbol_data.iloc[check_idx]['close']
                    pnl = (exit_price - limit_price) / limit_price - execution_cost
                    return pnl
            
            return 0.0
        
        elif param_name == 'anticipate_offset':
            # ANTICIPATE mode offset
            entry_price = breakout_level * (1 - param_value)
            
            # Check if filled within next 5 bars
            for i in range(1, min(6, len(symbol_data) - candidate_idx)):
                check_idx = candidate_idx + i
                high_price = symbol_data.iloc[check_idx]['high']
                
                if high_price >= entry_price:
                    # Order filled, calculate PnL
                    exit_price = symbol_data.iloc[check_idx]['close']
                    pnl = (exit_price - entry_price) / entry_price - execution_cost
                    return pnl
            
            return 0.0
        
        elif param_name == 'retest_tolerance':
            # RETEST mode tolerance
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
                
                # Buy pullback within tolerance
                if low_price <= breakout_level * (1 + param_value):
                    entry_price = breakout_level * 1.002
                    exit_price = symbol_data.iloc[pullback_idx]['close']
                    pnl = (exit_price - entry_price) / entry_price - execution_cost
                    return pnl
            
            return 0.0
        
        else:
            # For other parameters, use default simulation
            return 0.0
    
    def fit(self, X: pd.DataFrame, y: pd.DataFrame, 
            timestamps: Optional[pd.Series] = None) -> 'EntryPolicyHead':
        """
        Fit policy head models for each parameter.
        
        Args:
            X: Feature matrix
            y: Policy parameter targets
            timestamps: Timestamps for purged CV
            
        Returns:
            Fitted model
        """
        logger.info("Fitting policy head models")
        
        # Prepare features (exclude metadata columns)
        feature_cols = [col for col in X.columns if col not in ['symbol', 'timestamp', 'candidate_id']]
        X_features = X[feature_cols].fillna(0)
        
        # Handle timestamps for purged CV
        if timestamps is None:
            timestamps = X['timestamp'] if 'timestamp' in X.columns else pd.Series(range(len(X)))
        
        # Create purged time series splits
        cv_splits = self._create_purged_splits(timestamps)
        
        # Fit model for each parameter
        parameters = self.config['policy_head']['parameters']
        
        for param_name, param_config in parameters.items():
            logger.info(f"Fitting model for parameter: {param_name}")
            
            # Get target values
            if param_name in y.columns:
                y_param = y[param_name].fillna(param_config['default'])
            else:
                y_param = pd.Series([param_config['default']] * len(X_features))
            
            # Initialize model
            from lightgbm import LGBMRegressor
            model = LGBMRegressor(**self.config['policy_head']['model_params'])
            
            # Fit with purged CV
            cv_scores = []
            
            for train_idx, val_idx in cv_splits:
                X_train, X_val = X_features.iloc[train_idx], X_features.iloc[val_idx]
                y_train, y_val = y_param.iloc[train_idx], y_param.iloc[val_idx]
                
                # Fit model
                model.fit(X_train, y_train)
                
                # Predict and score
                y_pred = model.predict(X_val)
                score = mean_squared_error(y_val, y_pred)
                cv_scores.append(score)
            
            # Fit final model on all data
            model.fit(X_features, y_param)
            
            # Store model
            self.models[param_name] = model
            
            logger.info(f"Parameter {param_name}: CV MSE = {np.mean(cv_scores):.6f} ± {np.std(cv_scores):.6f}")
        
        self.is_fitted = True
        
        logger.info("Policy head models fitted successfully")
        return self
    
    def _create_purged_splits(self, timestamps: pd.Series) -> List[Tuple[np.ndarray, np.ndarray]]:
        """Create purged time series cross-validation splits."""
        purge_days = self.config['policy_head']['purge_days']
        embargo_days = self.config['policy_head']['embargo_days']
        cv_folds = self.config['policy_head']['cv_folds']
        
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
    
    def predict_policy(self, X: pd.DataFrame) -> pd.DataFrame:
        """
        Predict policy parameters for given features.
        
        Args:
            X: Feature matrix
            
        Returns:
            DataFrame with predicted policy parameters
        """
        if not self.is_fitted:
            raise ValueError("Model must be fitted before prediction")
        
        feature_cols = [col for col in X.columns if col not in ['symbol', 'timestamp', 'candidate_id']]
        X_features = X[feature_cols].fillna(0)
        
        # Predict each parameter
        predictions = {}
        parameters = self.config['policy_head']['parameters']
        
        for param_name, param_config in parameters.items():
            if param_name in self.models:
                pred_values = self.models[param_name].predict(X_features)
                
                # Clip to valid range
                pred_values = np.clip(pred_values, param_config['min'], param_config['max'])
                predictions[param_name] = pred_values
            else:
                # Use default value
                predictions[param_name] = np.full(len(X_features), param_config['default'])
        
        # Create result DataFrame
        result_df = pd.DataFrame(predictions)
        
        # Add metadata if available
        if 'symbol' in X.columns:
            result_df['symbol'] = X['symbol'].values
        if 'timestamp' in X.columns:
            result_df['timestamp'] = X['timestamp'].values
        
        return result_df
    
    def evaluate(self, X: pd.DataFrame, y: pd.DataFrame) -> Dict[str, Any]:
        """
        Evaluate policy head performance.
        
        Args:
            X: Feature matrix
            y: True policy parameters
            
        Returns:
            Dictionary with evaluation metrics
        """
        if not self.is_fitted:
            raise ValueError("Model must be fitted before evaluation")
        
        y_pred = self.predict_policy(X)
        
        # Calculate metrics for each parameter
        parameters = self.config['policy_head']['parameters']
        metrics = {}
        
        for param_name in parameters.keys():
            if param_name in y.columns and param_name in y_pred.columns:
                mse = mean_squared_error(y[param_name], y_pred[param_name])
                mae = mean_absolute_error(y[param_name], y_pred[param_name])
                
                metrics[f'{param_name}_mse'] = mse
                metrics[f'{param_name}_mae'] = mae
        
        # Overall metrics
        metrics['overall_mse'] = np.mean([metrics.get(f'{p}_mse', 0) for p in parameters.keys()])
        metrics['overall_mae'] = np.mean([metrics.get(f'{p}_mae', 0) for p in parameters.keys()])
        
        logger.info(f"Policy head evaluation: Overall MSE={metrics['overall_mse']:.6f}, "
                   f"MAE={metrics['overall_mae']:.6f}")
        
        return metrics
    
    def save_model(self, filepath: str):
        """Save fitted model."""
        if not self.is_fitted:
            raise ValueError("Model must be fitted before saving")
        
        model_data = {
            'models': self.models,
            'config': self.config,
            'is_fitted': self.is_fitted
        }
        
        joblib.dump(model_data, filepath)
        logger.info(f"Policy head saved to {filepath}")
    
    def load_model(self, filepath: str):
        """Load fitted model."""
        model_data = joblib.load(filepath)
        
        self.models = model_data['models']
        self.config = model_data['config']
        self.is_fitted = model_data['is_fitted']
        
        logger.info(f"Policy head loaded from {filepath}")
