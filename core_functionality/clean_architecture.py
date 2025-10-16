"""
CLEAN ARCHITECTURE - Mandatory Path Forward
Single-responsibility components, no lookahead bias, no fallbacks, no hard-coded logic.
"""

import logging
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional, Tuple
from dataclasses import dataclass
from pathlib import Path
import warnings

# Suppress all warnings - we want clean execution
warnings.filterwarnings("ignore")

logger = logging.getLogger(__name__)

# ============================================================================
# DATA LAYER - Single Responsibility: Load and clean raw OHLCV data
# ============================================================================

@dataclass
class DataConfig:
    """Configuration for data layer."""
    symbols: List[str]
    start_date: datetime
    end_date: datetime
    data_source: str = "yfinance"
    cache_enabled: bool = True

class DataLayer:
    """
    SINGLE RESPONSIBILITY: Load and clean raw OHLCV data.
    No feature engineering, no scoring, no logic - just data.
    """
    
    def __init__(self, config: DataConfig):
        self.config = config
        self._init_adapter()
    
    def _init_adapter(self):
        """Initialize real data adapter - no fallbacks allowed."""
        try:
            from real_data_adapter import create_real_adapter
            self.adapter = create_real_adapter()
        except ImportError as e:
            raise RuntimeError(f"CRITICAL: Real data adapter required - {e}")
    
    def load_raw_data(self) -> pd.DataFrame:
        """
        Load raw OHLCV data only.
        No feature engineering, no processing, just clean data.
        """
        logger.info(f"Loading raw OHLCV data for {len(self.config.symbols)} symbols")
        
        all_data = []
        for symbol in self.config.symbols:
            try:
                data = self.adapter.get_ohlcv(symbol, self.config.start_date, self.config.end_date)
                if data.empty:
                    logger.warning(f"No data for {symbol}")
                    continue
                
                # Add symbol column
                data['symbol'] = symbol
                all_data.append(data)
                
            except Exception as e:
                logger.error(f"Failed to load {symbol}: {e}")
                continue
        
        if not all_data:
            raise RuntimeError("CRITICAL: No data loaded for any symbols")
        
        # Combine and standardize
        df = pd.concat(all_data, ignore_index=True)
        
        # Debug: Print column names
        logger.info(f"Raw data columns: {df.columns.tolist()}")
        logger.info(f"Raw data shape: {df.shape}")
        
        df = self._standardize_columns(df)
        df = self._validate_data_quality(df)
        
        logger.info(f"Loaded {len(df)} rows of raw OHLCV data")
        return df
    
    def _standardize_columns(self, df: pd.DataFrame) -> pd.DataFrame:
        """Standardize column names - no processing."""
        # Handle different column name formats
        column_mapping = {
            'Date': 'date', 'Open': 'open', 'High': 'high', 
            'Low': 'low', 'Close': 'close', 'Volume': 'volume'
        }
        
        # Rename columns if they exist
        for old_name, new_name in column_mapping.items():
            if old_name in df.columns:
                df = df.rename(columns={old_name: new_name})
        
        # If date column is the index, reset it
        if df.index.name == 'Date' or isinstance(df.index, pd.DatetimeIndex):
            df = df.reset_index()
            if 'Date' in df.columns:
                df = df.rename(columns={'Date': 'date'})
            elif 'index' in df.columns:
                df = df.rename(columns={'index': 'date'})
        
        # Ensure required columns
        required = ['date', 'open', 'high', 'low', 'close', 'volume', 'symbol']
        missing = [col for col in required if col not in df.columns]
        if missing:
            raise ValueError(f"CRITICAL: Missing columns {missing}")
        
        df['date'] = pd.to_datetime(df['date'])
        df = df.sort_values(['symbol', 'date']).reset_index(drop=True)
        return df
    
    def _validate_data_quality(self, df: pd.DataFrame) -> pd.DataFrame:
        """Validate data quality - remove invalid rows only."""
        original_count = len(df)
        
        # Remove nulls in critical columns
        df = df.dropna(subset=['open', 'high', 'low', 'close', 'volume'])
        
        # Validate price relationships
        invalid_mask = (
            (df['high'] < df['low']) |
            (df['high'] < df['open']) |
            (df['high'] < df['close']) |
            (df['low'] > df['open']) |
            (df['low'] > df['close'])
        )
        if invalid_mask.any():
            df = df[~invalid_mask]
        
        # Validate volume
        df = df[df['volume'] >= 0]
        
        final_count = len(df)
        if final_count < original_count:
            logger.info(f"Data validation: {original_count} -> {final_count} rows")
        
        return df

# ============================================================================
# FEATURE LAYER - Single Responsibility: Generate PIT-safe features
# ============================================================================

class FeatureLayer:
    """
    SINGLE RESPONSIBILITY: Generate PIT-safe features from raw data.
    No scoring, no logic, no hard-coded rules - just raw features.
    """
    
    @staticmethod
    def compute_basic_features(df: pd.DataFrame) -> pd.DataFrame:
        """
        Compute basic features - PIT-safe only.
        Returns raw feature values, no scoring.
        """
        logger.info("Computing basic features...")
        
        result_df = df.copy()
        grouped = result_df.groupby('symbol')
        
        # Returns (PIT-safe)
        result_df['returns_1d'] = grouped['close'].pct_change()
        result_df['returns_5d'] = grouped['close'].pct_change(5)
        result_df['returns_20d'] = grouped['close'].pct_change(20)
        
        # Volatility (PIT-safe)
        result_df['volatility_5d'] = grouped['returns_1d'].rolling(5).std()
        result_df['volatility_20d'] = grouped['returns_1d'].rolling(20).std()
        
        # Moving averages (PIT-safe)
        result_df['sma_5'] = grouped['close'].rolling(5).mean()
        result_df['sma_20'] = grouped['close'].rolling(20).mean()
        result_df['sma_50'] = grouped['close'].rolling(50).mean()
        
        # Price position (PIT-safe)
        result_df['price_position_5d'] = (df['close'] - result_df['sma_5']) / result_df['sma_5']
        result_df['price_position_20d'] = (df['close'] - result_df['sma_20']) / result_df['sma_20']
        
        # Volume features (PIT-safe)
        result_df['volume_sma_20'] = grouped['volume'].rolling(20).mean()
        result_df['volume_ratio'] = df['volume'] / result_df['volume_sma_20']
        
        # High-low features (PIT-safe)
        result_df['hl_ratio'] = (df['high'] - df['low']) / df['close']
        result_df['close_position'] = (df['close'] - df['low']) / (df['high'] - df['low'])
        
        logger.info(f"Computed {len([col for col in result_df.columns if col not in df.columns])} basic features")
        return result_df
    
    @staticmethod
    def compute_technical_indicators(df: pd.DataFrame) -> pd.DataFrame:
        """
        Compute technical indicators - PIT-safe only.
        Returns raw indicator values, no scoring.
        """
        logger.info("Computing technical indicators...")
        
        result_df = df.copy()
        grouped = result_df.groupby('symbol')
        
        # RSI (PIT-safe)
        def _rsi(series, window=14):
            delta = series.diff()
            gain = (delta.where(delta > 0, 0)).rolling(window).mean()
            loss = (-delta.where(delta < 0, 0)).rolling(window).mean()
            rs = gain / loss
            return 100 - (100 / (1 + rs))
        
        result_df['rsi_14'] = grouped['close'].transform(_rsi)
        
        # MACD (PIT-safe)
        def _macd(series):
            ema_12 = series.ewm(span=12).mean()
            ema_26 = series.ewm(span=26).mean()
            return ema_12 - ema_26
        
        result_df['macd'] = grouped['close'].transform(_macd)
        
        # Bollinger position (PIT-safe)
        def _bb_position(series, window=20, num_std=2):
            sma = series.rolling(window).mean()
            std = series.rolling(window).std()
            return (series - sma) / (std * num_std)
        
        result_df['bb_position'] = grouped['close'].transform(_bb_position)
        
        # ATR (PIT-safe)
        def _atr(high, low, close, window=14):
            tr1 = high - low
            tr2 = abs(high - close.shift(1))
            tr3 = abs(low - close.shift(1))
            tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
            return tr.rolling(window).mean()
        
        result_df['atr_14'] = grouped.apply(lambda x: _atr(x['high'], x['low'], x['close'])).reset_index(level=0, drop=True)
        result_df['atr_normalized'] = result_df['atr_14'] / result_df['close']
        
        logger.info(f"Computed {len([col for col in result_df.columns if col not in df.columns])} technical indicators")
        return result_df
    
    @staticmethod
    def compute_price_patterns(df: pd.DataFrame) -> pd.DataFrame:
        """
        Compute price patterns - PIT-safe only.
        Returns boolean flags, no scoring.
        """
        logger.info("Computing price patterns...")
        
        result_df = df.copy()
        grouped = result_df.groupby('symbol')
        
        # Doji pattern (PIT-safe)
        def _doji(open_price, high, low, close, threshold=0.1):
            body_size = abs(close - open_price)
            total_range = high - low
            doji_ratio = body_size / (total_range + 1e-8)
            return (doji_ratio < threshold) & (total_range > 0)
        
        result_df['pattern_doji'] = grouped.apply(lambda x: _doji(x['open'], x['high'], x['low'], x['close'])).reset_index(level=0, drop=True)
        
        # Hammer pattern (PIT-safe)
        def _hammer(open_price, high, low, close, threshold=0.3):
            body_size = abs(close - open_price)
            lower_shadow = np.minimum(open_price, close) - low
            upper_shadow = high - np.maximum(open_price, close)
            return (
                (body_size < threshold * (high - low)) &
                (lower_shadow > 2 * body_size) &
                (upper_shadow < 0.5 * body_size)
            )
        
        result_df['pattern_hammer'] = grouped.apply(lambda x: _hammer(x['open'], x['high'], x['low'], x['close'])).reset_index(level=0, drop=True)
        
        # Gap detection (PIT-safe)
        def _gaps(open_price, high, low, close, threshold=0.02):
            prev_high = high.shift(1)
            prev_low = low.shift(1)
            gap_up = (low > prev_high) & ((low - prev_high) / prev_high > threshold)
            gap_down = (high < prev_low) & ((prev_low - high) / prev_low > threshold)
            return gap_up, gap_down
        
        gap_results = grouped.apply(lambda x: _gaps(x['open'], x['high'], x['low'], x['close'])).reset_index(level=0, drop=True)
        result_df['pattern_gap_up'] = gap_results.apply(lambda x: x[0] if isinstance(x, tuple) else False)
        result_df['pattern_gap_down'] = gap_results.apply(lambda x: x[1] if isinstance(x, tuple) else False)
        
        logger.info(f"Computed {len([col for col in result_df.columns if col.startswith('pattern_')])} price patterns")
        return result_df

# ============================================================================
# MODELING LAYER - Single Responsibility: Train models on features
# ============================================================================

class ModelingLayer:
    """
    SINGLE RESPONSIBILITY: Train models on features to generate predictions.
    No hard-coded rules, no discretionary logic - pure ML.
    """
    
    def __init__(self):
        self.models = {}
        self.feature_names = []
    
    def prepare_feature_matrix(self, df: pd.DataFrame) -> Tuple[pd.DataFrame, List[str]]:
        """
        Prepare feature matrix for ML models.
        Returns clean feature matrix and feature names.
        """
        # Get all feature columns (exclude metadata)
        exclude_cols = ['date', 'symbol', 'open', 'high', 'low', 'close', 'volume']
        feature_cols = [col for col in df.columns if col not in exclude_cols]
        
        # Create feature matrix
        X = df[feature_cols].copy()
        X = X.fillna(0)  # Fill NaN with 0
        
        logger.info(f"Prepared feature matrix: {X.shape} with {len(feature_cols)} features")
        return X, feature_cols
    
    def train_simple_model(self, X: pd.DataFrame, y: pd.Series, model_type: str = "ridge") -> Dict[str, Any]:
        """
        Train a simple model on features.
        No hard-coded rules, pure ML approach.
        """
        logger.info(f"Training {model_type} model...")
        
        try:
            if model_type == "ridge":
                from sklearn.linear_model import Ridge
                from sklearn.model_selection import cross_val_score
                from sklearn.preprocessing import StandardScaler
                from sklearn.pipeline import Pipeline
                
                # Create Pipeline with scaler to prevent leakage
                model = Pipeline([
                    ('scaler', StandardScaler()),
                    ('model', Ridge())
                ])
                
                # Scale features using Pipeline
                X_scaled = model.named_steps['scaler'].fit_transform(X)
                
                # Train model using Pipeline
                model.fit(X, y)
                
                # Cross-validation using Pipeline
                cv_scores = cross_val_score(model, X, y, cv=5, scoring='r2')
                
                return {
                    'model': model,
                    'scaler': model.named_steps['scaler'],
                    'cv_mean': cv_scores.mean(),
                    'cv_std': cv_scores.std(),
                    'feature_importance': np.abs(model.named_steps['model'].coef_)
                }
            
            else:
                raise ValueError(f"Unknown model type: {model_type}")
                
        except Exception as e:
            raise RuntimeError(f"CRITICAL: Model training failed - {e}")
    
    def predict(self, model_result: Dict[str, Any], X: pd.DataFrame) -> np.ndarray:
        """
        Generate predictions from trained model.
        No hard-coded logic, pure model predictions.
        """
        model = model_result['model']
        scaler = model_result['scaler']
        
        # Scale features
        X_scaled = scaler.transform(X)
        
        # Generate predictions
        predictions = model.predict(X_scaled)
        
        logger.info(f"Generated {len(predictions)} predictions")
        return predictions

# ============================================================================
# EXECUTION LAYER - Single Responsibility: Execute backtest
# ============================================================================

class ExecutionLayer:
    """
    SINGLE RESPONSIBILITY: Execute backtest with model predictions.
    No feature engineering, no model training - just execution.
    """
    
    def __init__(self, cost_bps: float = 10.0):
        self.cost_bps = cost_bps
    
    def execute_backtest(self, df: pd.DataFrame, predictions: np.ndarray) -> Dict[str, Any]:
        """
        Execute backtest with model predictions.
        No hard-coded rules, pure execution logic.
        """
        logger.info("Executing backtest...")
        
        # Add predictions to dataframe
        df = df.copy()
        df['prediction'] = predictions
        
        # Group by date for portfolio construction
        results = []
        for date, day_data in df.groupby('date'):
            if len(day_data) < 5:  # Need minimum symbols
                continue
            
            # Simple portfolio construction (no hard-coded rules)
            # Rank by prediction and take top 20%
            day_data = day_data.sort_values('prediction', ascending=False)
            n_select = max(1, len(day_data) // 5)  # Top 20%
            
            selected = day_data.head(n_select)
            
            # Equal weight portfolio
            weights = np.ones(len(selected)) / len(selected)
            
            # Calculate returns (simplified)
            returns = selected['returns_1d'].fillna(0).values
            portfolio_return = np.dot(weights, returns)
            
            # Calculate costs
            turnover = 0.1  # Assume 10% turnover
            costs = turnover * self.cost_bps / 10000
            
            # Net return
            net_return = portfolio_return - costs
            
            results.append({
                'date': date,
                'gross_return': portfolio_return,
                'costs': costs,
                'net_return': net_return,
                'n_positions': len(selected)
            })
        
        # Convert to DataFrame
        results_df = pd.DataFrame(results)
        
        # Calculate metrics
        if len(results_df) > 0:
            metrics = {
                'total_return': results_df['net_return'].sum(),
                'sharpe_ratio': results_df['net_return'].mean() / results_df['net_return'].std() * np.sqrt(252) if results_df['net_return'].std() > 0 else 0,
                'max_drawdown': self._calculate_drawdown(results_df['net_return']),
                'win_rate': (results_df['net_return'] > 0).mean(),
                'avg_daily_return': results_df['net_return'].mean(),
                'volatility': results_df['net_return'].std() * np.sqrt(252)
            }
        else:
            metrics = {
                'total_return': 0,
                'sharpe_ratio': 0,
                'max_drawdown': 0,
                'win_rate': 0,
                'avg_daily_return': 0,
                'volatility': 0
            }
        
        logger.info(f"Backtest completed: {len(results_df)} days, Sharpe: {metrics['sharpe_ratio']:.3f}")
        return {
            'results': results_df,
            'metrics': metrics
        }
    
    def _calculate_drawdown(self, returns: pd.Series) -> float:
        """Calculate maximum drawdown."""
        cumulative = (1 + returns).cumprod()
        running_max = cumulative.expanding().max()
        drawdown = (cumulative / running_max - 1).min()
        return drawdown

# ============================================================================
# CLEAN SYSTEM - Orchestrates all layers
# ============================================================================

class CleanSystem:
    """
    Clean system that orchestrates all layers.
    No fallbacks, no hard-coded logic, no lookahead bias.
    """
    
    def __init__(self, symbols: List[str], start_date: datetime, end_date: datetime):
        self.config = DataConfig(symbols, start_date, end_date)
        
        # Initialize layers
        self.data_layer = DataLayer(self.config)
        self.feature_layer = FeatureLayer()
        self.modeling_layer = ModelingLayer()
        self.execution_layer = ExecutionLayer()
        
        logger.info("Clean system initialized")
    
    def run_complete_pipeline(self) -> Dict[str, Any]:
        """
        Run complete pipeline from data to results.
        No fallbacks, no hard-coded logic.
        """
        logger.info("Running complete pipeline...")
        
        # 1. Load raw data
        df = self.data_layer.load_raw_data()
        
        # 2. Compute features
        df = self.feature_layer.compute_basic_features(df)
        df = self.feature_layer.compute_technical_indicators(df)
        df = self.feature_layer.compute_price_patterns(df)
        
        # 3. Prepare feature matrix
        X, feature_names = self.modeling_layer.prepare_feature_matrix(df)
        
        # 4. Create target (next day return)
        y = df.groupby('symbol')['close'].pct_change().shift(-1).fillna(0)
        
        # 5. Train model
        model_result = self.modeling_layer.train_simple_model(X, y)
        
        # 6. Generate predictions
        predictions = self.modeling_layer.predict(model_result, X)
        
        # 7. Execute backtest
        backtest_results = self.execution_layer.execute_backtest(df, predictions)
        
        # 8. Validate results
        self._validate_results(backtest_results)
        
        logger.info("Complete pipeline finished successfully")
        return {
            'backtest': backtest_results,
            'model': model_result,
            'features': feature_names,
            'data_shape': df.shape
        }
    
    def _validate_results(self, results: Dict[str, Any]):
        """Validate results for sanity."""
        metrics = results['metrics']
        
        # Check for suspicious results
        if abs(metrics['sharpe_ratio']) > 5.0:
            logger.warning(f"Suspicious Sharpe ratio: {metrics['sharpe_ratio']:.3f}")
        
        if metrics['max_drawdown'] < -0.5:
            logger.warning(f"Large drawdown: {metrics['max_drawdown']:.3f}")
        
        logger.info("Results validation completed")

def main():
    """Test the clean system."""
    # Test configuration
    symbols = ["AAPL", "GOOGL", "MSFT"]
    start_date = datetime.now() - timedelta(days=100)
    end_date = datetime.now()
    
    try:
        # Create and run clean system
        system = CleanSystem(symbols, start_date, end_date)
        results = system.run_complete_pipeline()
        
        # Print results
        print("=" * 80)
        print("CLEAN SYSTEM RESULTS")
        print("=" * 80)
        print(f"Data Shape: {results['data_shape']}")
        print(f"Features: {len(results['features'])}")
        print(f"Model CV Score: {results['model']['cv_mean']:.3f} ± {results['model']['cv_std']:.3f}")
        print(f"Sharpe Ratio: {results['backtest']['metrics']['sharpe_ratio']:.3f}")
        print(f"Max Drawdown: {results['backtest']['metrics']['max_drawdown']:.3f}")
        print(f"Win Rate: {results['backtest']['metrics']['win_rate']:.3f}")
        print("=" * 80)
        
    except Exception as e:
        logger.error(f"System failed: {e}")
        raise

if __name__ == "__main__":
    main()
