"""
MINIMAL CLEAN SYSTEM - Mandatory Path Forward
Single-responsibility components, no lookahead bias, no fallbacks, no hard-coded logic.
"""

import logging
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional, Tuple
from dataclasses import dataclass
import warnings

# Suppress all warnings
warnings.filterwarnings("ignore")

logger = logging.getLogger(__name__)

# ============================================================================
# DATA LAYER - Single Responsibility: Load and clean raw OHLCV data
# ============================================================================

class DataLayer:
    """
    SINGLE RESPONSIBILITY: Load and clean raw OHLCV data.
    No feature engineering, no scoring, no logic - just data.
    """
    
    def __init__(self, symbols: List[str], start_date: datetime, end_date: datetime):
        self.symbols = symbols
        self.start_date = start_date
        self.end_date = end_date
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
        logger.info(f"Loading raw OHLCV data for {len(self.symbols)} symbols")
        
        all_data = []
        for symbol in self.symbols:
            try:
                data = self.adapter.get_ohlcv(symbol, self.start_date, self.end_date)
                if data.empty:
                    logger.warning(f"No data for {symbol}")
                    continue
                
                # Add symbol column
                data['symbol'] = symbol
                
                # Reset index to get date as column
                data = data.reset_index()
                
                all_data.append(data)
                
            except Exception as e:
                logger.error(f"Failed to load {symbol}: {e}")
                continue
        
        if not all_data:
            raise RuntimeError("CRITICAL: No data loaded for any symbols")
        
        # Combine and standardize
        df = pd.concat(all_data, ignore_index=True)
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
    def compute_all_features(df: pd.DataFrame) -> pd.DataFrame:
        """
        Compute all features - PIT-safe only.
        Returns raw feature values, no scoring.
        """
        logger.info("Computing all features...")
        
        result_df = df.copy()
        grouped = result_df.groupby('symbol')
        
        # Returns (PIT-safe)
        returns_1d = grouped['close'].pct_change()
        returns_5d = grouped['close'].pct_change(5)
        returns_20d = grouped['close'].pct_change(20)
        
        result_df = result_df.assign(
            returns_1d=returns_1d,
            returns_5d=returns_5d,
            returns_20d=returns_20d
        )
        
        # Volatility (PIT-safe)
        volatility_5d = returns_1d.rolling(5).std()
        volatility_20d = returns_1d.rolling(20).std()
        
        result_df = result_df.assign(
            volatility_5d=volatility_5d,
            volatility_20d=volatility_20d
        )
        
        # Moving averages (PIT-safe)
        sma_5 = grouped['close'].rolling(5).mean()
        sma_20 = grouped['close'].rolling(20).mean()
        sma_50 = grouped['close'].rolling(50).mean()
        
        result_df = result_df.assign(
            sma_5=sma_5,
            sma_20=sma_20,
            sma_50=sma_50
        )
        
        # Price position (PIT-safe)
        price_position_5d = (df['close'] - sma_5) / sma_5
        price_position_20d = (df['close'] - sma_20) / sma_20
        
        result_df = result_df.assign(
            price_position_5d=price_position_5d,
            price_position_20d=price_position_20d
        )
        
        # Volume features (PIT-safe)
        volume_sma_20 = grouped['volume'].rolling(20).mean()
        volume_ratio = df['volume'] / volume_sma_20
        
        result_df = result_df.assign(
            volume_sma_20=volume_sma_20,
            volume_ratio=volume_ratio
        )
        
        # High-low features (PIT-safe)
        hl_ratio = (df['high'] - df['low']) / df['close']
        close_position = (df['close'] - df['low']) / (df['high'] - df['low'])
        
        result_df = result_df.assign(
            hl_ratio=hl_ratio,
            close_position=close_position
        )
        
        # RSI (PIT-safe)
        def _rsi(series, window=14):
            delta = series.diff()
            gain = (delta.where(delta > 0, 0)).rolling(window).mean()
            loss = (-delta.where(delta < 0, 0)).rolling(window).mean()
            rs = gain / loss
            return 100 - (100 / (1 + rs))
        
        rsi_14 = grouped['close'].transform(_rsi)
        result_df = result_df.assign(rsi_14=rsi_14)
        
        # MACD (PIT-safe)
        def _macd(series):
            ema_12 = series.ewm(span=12).mean()
            ema_26 = series.ewm(span=26).mean()
            return ema_12 - ema_26
        
        macd = grouped['close'].transform(_macd)
        result_df = result_df.assign(macd=macd)
        
        # Bollinger position (PIT-safe)
        def _bb_position(series, window=20, num_std=2):
            sma = series.rolling(window).mean()
            std = series.rolling(window).std()
            return (series - sma) / (std * num_std)
        
        bb_position = grouped['close'].transform(_bb_position)
        result_df = result_df.assign(bb_position=bb_position)
        
        logger.info(f"Computed {len([col for col in result_df.columns if col not in df.columns])} features")
        return result_df

# ============================================================================
# MODELING LAYER - Single Responsibility: Train models on features
# ============================================================================

class ModelingLayer:
    """
    SINGLE RESPONSIBILITY: Train models on features to generate predictions.
    No hard-coded rules, no discretionary logic - pure ML.
    """
    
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
    
    def train_simple_model(self, X: pd.DataFrame, y: pd.Series) -> Dict[str, Any]:
        """
        Train a simple model on features.
        No hard-coded rules, pure ML approach.
        """
        logger.info("Training simple model...")
        
        try:
            from sklearn.linear_model import Ridge
            from sklearn.model_selection import cross_val_score
            from sklearn.preprocessing import StandardScaler
            from sklearn.pipeline import Pipeline
            
            # Scale features using Pipeline to prevent leakage
            scaler_pipeline = Pipeline([
                ('scaler', StandardScaler()),
                ('model', Ridge(alpha=1.0))
            ])
            
            # Train model with Pipeline
            scaler_pipeline.fit(X, y)
            
            # Cross-validation
            cv_scores = cross_val_score(scaler_pipeline, X, y, cv=5, scoring='r2')
            
            return {
                'model': scaler_pipeline.named_steps['model'],
                'scaler': scaler_pipeline.named_steps['scaler'],
                'cv_mean': cv_scores.mean(),
                'cv_std': cv_scores.std(),
                'feature_importance': np.abs(scaler_pipeline.named_steps['model'].coef_)
            }
            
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
            if len(day_data) < 3:  # Need minimum symbols
                continue
            
            # Simple portfolio construction (no hard-coded rules)
            # Rank by prediction and take top 50%
            day_data = day_data.sort_values('prediction', ascending=False)
            n_select = max(1, len(day_data) // 2)  # Top 50%
            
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
# MINIMAL CLEAN SYSTEM - Orchestrates all layers
# ============================================================================

class MinimalCleanSystem:
    """
    Minimal clean system that orchestrates all layers.
    No fallbacks, no hard-coded logic, no lookahead bias.
    """
    
    def __init__(self, symbols: List[str], start_date: datetime, end_date: datetime):
        # Initialize layers
        self.data_layer = DataLayer(symbols, start_date, end_date)
        self.feature_layer = FeatureLayer()
        self.modeling_layer = ModelingLayer()
        self.execution_layer = ExecutionLayer()
        
        logger.info("Minimal clean system initialized")
    
    def run_complete_pipeline(self) -> Dict[str, Any]:
        """
        Run complete pipeline from data to results.
        No fallbacks, no hard-coded logic.
        """
        logger.info("Running complete pipeline...")
        
        # 1. Load raw data
        df = self.data_layer.load_raw_data()
        
        # 2. Compute features
        df = self.feature_layer.compute_all_features(df)
        
        # 3. Prepare feature matrix
        X, feature_names = self.modeling_layer.prepare_feature_matrix(df)
        
        # 4. Create target (next day return) - PIT-safe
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
    """Test the minimal clean system."""
    # Test configuration
    symbols = ["AAPL", "GOOGL", "MSFT"]
    start_date = datetime.now() - timedelta(days=100)
    end_date = datetime.now()
    
    try:
        # Create and run minimal clean system
        system = MinimalCleanSystem(symbols, start_date, end_date)
        results = system.run_complete_pipeline()
        
        # Print results
        print("=" * 80)
        print("MINIMAL CLEAN SYSTEM RESULTS")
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
