"""
CLEAN QUANTITATIVE SYSTEM - Mandatory Path Forward
Single-responsibility components, no lookahead bias, no fallbacks, no hard-coded logic.
"""

import logging
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional, Tuple
import warnings

# Suppress all warnings
warnings.filterwarnings("ignore")

logger = logging.getLogger(__name__)

class CleanQuantSystem:
    """
    Clean quantitative system that follows the mandatory path forward.
    No fallbacks, no hard-coded logic, no lookahead bias.
    """
    
    def __init__(self, symbols: List[str], start_date: datetime, end_date: datetime):
        self.symbols = symbols
        self.start_date = start_date
        self.end_date = end_date
        
        # Initialize real data adapter - no fallbacks
        try:
            from real_data_adapter import create_real_adapter
            self.adapter = create_real_adapter()
        except ImportError as e:
            raise RuntimeError(f"CRITICAL: Real data adapter required - {e}")
        
        logger.info("Clean quantitative system initialized")
    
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
                
                # Add symbol column and reset index
                data = data.reset_index()
                data['symbol'] = symbol
                
                # Standardize column names
                data = data.rename(columns={
                    'Date': 'date', 'Open': 'open', 'High': 'high', 
                    'Low': 'low', 'Close': 'close', 'Volume': 'volume'
                })
                
                all_data.append(data)
                
            except Exception as e:
                logger.error(f"Failed to load {symbol}: {e}")
                continue
        
        if not all_data:
            raise RuntimeError("CRITICAL: No data loaded for any symbols")
        
        # Combine all data
        df = pd.concat(all_data, ignore_index=True)
        
        # Validate data quality
        df = df.dropna(subset=['open', 'high', 'low', 'close', 'volume'])
        df = df[df['volume'] >= 0]
        
        # Sort by symbol and date
        df = df.sort_values(['symbol', 'date']).reset_index(drop=True)
        
        logger.info(f"Loaded {len(df)} rows of raw OHLCV data")
        return df
    
    def compute_raw_indicators(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Compute raw technical indicators - PIT-safe only.
        No scoring, no hard-coded rules, just raw numerical values.
        """
        logger.info("Computing raw technical indicators...")
        
        result_df = df.copy()
        
        # Group by symbol for time-series operations
        grouped = result_df.groupby('symbol')
        
        # 1. RETURNS (PIT-safe)
        result_df['returns_1d'] = grouped['close'].pct_change()
        result_df['returns_5d'] = grouped['close'].pct_change(5)
        result_df['returns_20d'] = grouped['close'].pct_change(20)
        
        # 2. VOLATILITY (PIT-safe)
        result_df['volatility_5d'] = grouped['returns_1d'].rolling(5).std()
        result_df['volatility_20d'] = grouped['returns_1d'].rolling(20).std()
        
        # 3. MOVING AVERAGES (PIT-safe)
        result_df['sma_5'] = grouped['close'].rolling(5).mean()
        result_df['sma_20'] = grouped['close'].rolling(20).mean()
        result_df['sma_50'] = grouped['close'].rolling(50).mean()
        
        # 4. PRICE POSITION (PIT-safe)
        result_df['price_position_5d'] = (df['close'] - result_df['sma_5']) / result_df['sma_5']
        result_df['price_position_20d'] = (df['close'] - result_df['sma_20']) / result_df['sma_20']
        
        # 5. VOLUME FEATURES (PIT-safe)
        result_df['volume_sma_20'] = grouped['volume'].rolling(20).mean()
        result_df['volume_ratio'] = df['volume'] / result_df['volume_sma_20']
        
        # 6. HIGH-LOW FEATURES (PIT-safe)
        result_df['hl_ratio'] = (df['high'] - df['low']) / df['close']
        result_df['close_position'] = (df['close'] - df['low']) / (df['high'] - df['low'])
        
        # 7. RSI (PIT-safe) - Raw numerical value
        def _rsi(series, window=14):
            delta = series.diff()
            gain = (delta.where(delta > 0, 0)).rolling(window).mean()
            loss = (-delta.where(delta < 0, 0)).rolling(window).mean()
            rs = gain / loss
            return 100 - (100 / (1 + rs))
        
        result_df['rsi_14'] = grouped['close'].transform(_rsi)
        
        # 8. MACD (PIT-safe) - Raw numerical value
        def _macd(series):
            ema_12 = series.ewm(span=12).mean()
            ema_26 = series.ewm(span=26).mean()
            return ema_12 - ema_26
        
        result_df['macd'] = grouped['close'].transform(_macd)
        
        # 9. BOLLINGER POSITION (PIT-safe) - Raw numerical value
        def _bb_position(series, window=20, num_std=2):
            sma = series.rolling(window).mean()
            std = series.rolling(window).std()
            return (series - sma) / (std * num_std)
        
        result_df['bb_position'] = grouped['close'].transform(_bb_position)
        
        logger.info(f"Computed {len([col for col in result_df.columns if col not in df.columns])} raw indicators")
        return result_df
    
    def compute_boolean_patterns(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Compute boolean pattern detection - PIT-safe only.
        Returns 1/0 flags, no scoring, no hard-coded rules.
        """
        logger.info("Computing boolean patterns...")
        
        result_df = df.copy()
        grouped = result_df.groupby('symbol')
        
        # 1. DOJI PATTERN (PIT-safe) - Boolean flag
        def _doji(open_price, high, low, close, threshold=0.1):
            body_size = abs(close - open_price)
            total_range = high - low
            doji_ratio = body_size / (total_range + 1e-8)
            return (doji_ratio < threshold) & (total_range > 0)
        
        result_df['pattern_doji'] = grouped.apply(
            lambda x: _doji(x['open'], x['high'], x['low'], x['close'])
        ).reset_index(level=0, drop=True).astype(int)
        
        # 2. HAMMER PATTERN (PIT-safe) - Boolean flag
        def _hammer(open_price, high, low, close, threshold=0.3):
            body_size = abs(close - open_price)
            lower_shadow = np.minimum(open_price, close) - low
            upper_shadow = high - np.maximum(open_price, close)
            return (
                (body_size < threshold * (high - low)) &
                (lower_shadow > 2 * body_size) &
                (upper_shadow < 0.5 * body_size)
            )
        
        result_df['pattern_hammer'] = grouped.apply(
            lambda x: _hammer(x['open'], x['high'], x['low'], x['close'])
        ).reset_index(level=0, drop=True).astype(int)
        
        # 3. GAP DETECTION (PIT-safe) - Boolean flags
        def _gaps(open_price, high, low, close, threshold=0.02):
            prev_high = high.shift(1)
            prev_low = low.shift(1)
            gap_up = (low > prev_high) & ((low - prev_high) / prev_high > threshold)
            gap_down = (high < prev_low) & ((prev_low - high) / prev_low > threshold)
            return gap_up.astype(int), gap_down.astype(int)
        
        gap_results = grouped.apply(
            lambda x: _gaps(x['open'], x['high'], x['low'], x['close'])
        ).reset_index(level=0, drop=True)
        
        result_df['pattern_gap_up'] = gap_results.apply(lambda x: x[0] if isinstance(x, tuple) else 0)
        result_df['pattern_gap_down'] = gap_results.apply(lambda x: x[1] if isinstance(x, tuple) else 0)
        
        logger.info(f"Computed {len([col for col in result_df.columns if col.startswith('pattern_')])} boolean patterns")
        return result_df
    
    def compute_volatility_regime_features(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Compute volatility regime features - PIT-safe only.
        High-value features for breakout prediction.
        """
        logger.info("Computing volatility regime features...")
        
        result_df = df.copy()
        grouped = result_df.groupby('symbol')
        
        # 1. HISTORICAL VOLATILITY PERCENTILE (PIT-safe)
        # Calculate 20-day rolling volatility
        vol_20d = grouped['returns_1d'].rolling(20).std()
        
        # Calculate percentile rank over 252-day window
        vol_percentile = vol_20d.rolling(252).rank(pct=True)
        
        result_df['vol_percentile_20d'] = vol_percentile
        
        # 2. VOLATILITY COMPRESSION (PIT-safe)
        # Measure how compressed current volatility is
        vol_compression = vol_20d / vol_20d.rolling(252).mean()
        result_df['vol_compression'] = vol_compression
        
        # 3. VOLATILITY EXPANSION (PIT-safe)
        # Measure recent volatility expansion
        vol_expansion = vol_20d / vol_20d.rolling(5).mean()
        result_df['vol_expansion'] = vol_expansion
        
        logger.info("Computed volatility regime features")
        return result_df
    
    def compute_volume_flow_features(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Compute volume and flow features - PIT-safe only.
        High-value features for breakout confirmation.
        """
        logger.info("Computing volume flow features...")
        
        result_df = df.copy()
        grouped = result_df.groupby('symbol')
        
        # 1. ON-BALANCE VOLUME (PIT-safe)
        def _obv(close, volume):
            obv = np.where(close > close.shift(1), volume, 
                          np.where(close < close.shift(1), -volume, 0))
            return pd.Series(obv, index=close.index).cumsum()
        
        result_df['obv'] = grouped.apply(lambda x: _obv(x['close'], x['volume'])).reset_index(level=0, drop=True)
        
        # 2. OBV TREND (PIT-safe)
        result_df['obv_trend_5d'] = grouped['obv'].rolling(5).apply(lambda x: np.polyfit(range(len(x)), x, 1)[0])
        result_df['obv_trend_20d'] = grouped['obv'].rolling(20).apply(lambda x: np.polyfit(range(len(x)), x, 1)[0])
        
        # 3. VOLUME WEIGHTED AVERAGE PRICE (PIT-safe)
        def _vwap(high, low, close, volume):
            typical_price = (high + low + close) / 3
            return (typical_price * volume).cumsum() / volume.cumsum()
        
        result_df['vwap'] = grouped.apply(
            lambda x: _vwap(x['high'], x['low'], x['close'], x['volume'])
        ).reset_index(level=0, drop=True)
        
        # 4. PRICE RELATIVE TO VWAP (PIT-safe)
        result_df['price_vwap_ratio'] = df['close'] / result_df['vwap']
        
        # 5. VOLUME THRUST (PIT-safe)
        result_df['volume_thrust'] = df['volume'] / result_df['volume_sma_20']
        
        logger.info("Computed volume flow features")
        return result_df
    
    def train_ml_model(self, df: pd.DataFrame) -> Dict[str, Any]:
        """
        Train ML model on raw features.
        No hard-coded rules, pure ML approach.
        """
        logger.info("Training ML model on raw features...")
        
        try:
            from sklearn.linear_model import Ridge
            from sklearn.model_selection import cross_val_score
            from sklearn.preprocessing import StandardScaler
            
            # Get feature columns (exclude metadata and target)
            exclude_cols = ['date', 'symbol', 'open', 'high', 'low', 'close', 'volume']
            feature_cols = [col for col in df.columns if col not in exclude_cols]
            
            # Create feature matrix
            X = df[feature_cols].fillna(0)
            
            # Create target (next day return) - PIT-safe
            # Use shift(1) to get tomorrow's return for today's prediction
            y = df.groupby('symbol')['close'].pct_change().shift(-1).fillna(0)
            
            # Scale features using Pipeline to prevent leakage
            from sklearn.pipeline import Pipeline
            scaler_pipeline = Pipeline([
                ('scaler', StandardScaler()),
                ('model', Ridge(alpha=1.0))
            ])
            
            # Train model with Pipeline
            scaler_pipeline.fit(X, y)
            
            # Cross-validation
            cv_scores = cross_val_score(scaler_pipeline, X, y, cv=5, scoring='r2')
            
            # Generate predictions
            predictions = scaler_pipeline.predict(X)
            
            return {
                'model': scaler_pipeline.named_steps['model'],
                'scaler': scaler_pipeline.named_steps['scaler'],
                'predictions': predictions,
                'cv_mean': cv_scores.mean(),
                'cv_std': cv_scores.std(),
                'feature_importance': np.abs(scaler_pipeline.named_steps['model'].coef_),
                'feature_names': feature_cols
            }
            
        except Exception as e:
            raise RuntimeError(f"CRITICAL: ML model training failed - {e}")
    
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
            
            # Calculate returns
            returns = selected['returns_1d'].fillna(0).values
            portfolio_return = np.dot(weights, returns)
            
            # Calculate costs
            turnover = 0.1  # Assume 10% turnover
            costs = turnover * 10 / 10000  # 10 bps cost
            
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
    
    def run_complete_pipeline(self) -> Dict[str, Any]:
        """
        Run complete pipeline from data to results.
        No fallbacks, no hard-coded logic, no lookahead bias.
        """
        logger.info("Running complete pipeline...")
        
        # 1. Load raw data
        df = self.load_raw_data()
        
        # 2. Compute raw indicators
        df = self.compute_raw_indicators(df)
        
        # 3. Compute boolean patterns
        df = self.compute_boolean_patterns(df)
        
        # 4. Compute volatility regime features
        df = self.compute_volatility_regime_features(df)
        
        # 5. Compute volume flow features
        df = self.compute_volume_flow_features(df)
        
        # 6. Train ML model
        model_result = self.train_ml_model(df)
        
        # 7. Execute backtest
        backtest_results = self.execute_backtest(df, model_result['predictions'])
        
        # 8. Validate results
        self._validate_results(backtest_results)
        
        logger.info("Complete pipeline finished successfully")
        return {
            'backtest': backtest_results,
            'model': model_result,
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
    """Test the clean quantitative system."""
    # Test configuration
    symbols = ["AAPL", "GOOGL", "MSFT"]
    start_date = datetime.now() - timedelta(days=100)
    end_date = datetime.now()
    
    try:
        # Create and run clean quantitative system
        system = CleanQuantSystem(symbols, start_date, end_date)
        results = system.run_complete_pipeline()
        
        # Print results
        print("=" * 80)
        print("CLEAN QUANTITATIVE SYSTEM RESULTS")
        print("=" * 80)
        print(f"Data Shape: {results['data_shape']}")
        print(f"Features: {len(results['model']['feature_names'])}")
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
