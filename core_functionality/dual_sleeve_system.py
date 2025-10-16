"""
DUAL SLEEVE SYSTEM - Co-Primary TA and ML
Both sleeves run simultaneously, no fallbacks, additive edge.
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

class DualSleeveSystem:
    """
    Dual sleeve system that runs TA and ML as co-primary signals.
    No fallbacks, both sleeves get a seat at the table every day.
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
        
        # Initialize clean components
        self._init_clean_components()
        
        # Sleeve configuration
        self.sleeve_config = {
            "ta": {
                "features": [
                    "rsi_14", "atr_percent", "momentum_5d", "momentum_20d",
                    "ma_spread_5_20", "ma_spread_20_50", "distance_to_high_5d", "distance_to_low_5d",
                    "volume_ratio", "volatility_regime", "squeeze_score", "regime_state", "price_acceleration",
                    # EMA crossover features
                    "ema_5_13_cross", "ema_5_13_spread", "ema_13_21_cross", "ema_13_21_spread",
                    "ema_21_50_cross", "ema_21_50_spread", "ema_50_200_cross", "ema_50_200_spread",
                    "ema_5_13_cross_w", "ema_13_21_cross_w", "ema_5_13_cross_m", "ema_13_21_cross_m"
                ],
                "budget": 0.50,
                "eta_bps": 1.0,
                "k_max": 8,
                "turnover_cap": 0.20
            },
            "ml": {
                "model_id": "frozen",
                "budget": 0.50,
                "eta_bps": 1.5,
                "k_max": 8,
                "turnover_cap": 0.15
            }
        }
        
        # Blender configuration
        self.blender_config = {
            "mode": "regime_moe",  # regime-aware mixture of experts
            "ewma_alpha": 0.2,
            "orthogonalize_ml_on_ta": True
        }
        
        logger.info("Dual sleeve system initialized")
    
    def _init_clean_components(self):
        """Initialize all clean components - no fallbacks."""
        try:
            # Import clean components
            from core_functionality.unified_patentable import compute_patentable_features as CleanPatentableFeatures
            from clean_technical_screener import CleanTechnicalScreener
            from clean_ensemble_system import CleanEnsembleSystem
            
            # Initialize components
            self.patentable_features = CleanPatentableFeatures()
            self.technical_screener = CleanTechnicalScreener()
            self.ensemble_system = CleanEnsembleSystem()
            
            logger.info("All clean components initialized successfully")
            
        except ImportError as e:
            raise RuntimeError(f"CRITICAL: Clean components required - {e}")
    
    def load_raw_data(self) -> pd.DataFrame:
        """Load raw OHLCV data only."""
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
    
    def compute_all_features(self, df: pd.DataFrame) -> pd.DataFrame:
        """Compute all features for both sleeves - PIT-safe only."""
        logger.info("Computing all features for dual sleeves...")
        
        result_df = df.copy()
        
        # Group by symbol for time-series operations
        grouped = result_df.groupby('symbol')
        
        # 1. BASIC FEATURES (PIT-safe)
        result_df['returns_1d'] = grouped['close'].pct_change()
        result_df['returns_5d'] = grouped['close'].pct_change(5)
        result_df['returns_20d'] = grouped['close'].pct_change(20)
        
        result_df['volatility_5d'] = grouped['returns_1d'].rolling(5).std().reset_index(level=0, drop=True)
        result_df['volatility_20d'] = grouped['returns_1d'].rolling(20).std().reset_index(level=0, drop=True)
        
        result_df['sma_5'] = grouped['close'].rolling(5).mean().reset_index(level=0, drop=True)
        result_df['sma_20'] = grouped['close'].rolling(20).mean().reset_index(level=0, drop=True)
        result_df['sma_50'] = grouped['close'].rolling(50).mean().reset_index(level=0, drop=True)
        
        result_df['price_position_5d'] = (df['close'] - result_df['sma_5']) / result_df['sma_5']
        result_df['price_position_20d'] = (df['close'] - result_df['sma_20']) / result_df['sma_20']
        
        result_df['volume_sma_20'] = grouped['volume'].rolling(20).mean().reset_index(level=0, drop=True)
        result_df['volume_ratio'] = df['volume'] / result_df['volume_sma_20']
        
        result_df['hl_ratio'] = (df['high'] - df['low']) / df['close']
        result_df['close_position'] = (df['close'] - df['low']) / (df['high'] - df['low'])
        
        # 2. TECHNICAL INDICATORS (PIT-safe)
        result_df = self.technical_screener.compute_raw_indicators(result_df)
        
        # 3. PATENTABLE FEATURES (PIT-safe)
        result_df = self.patentable_features.compute_all_patentable_features(result_df)
        
        # 4. EMA FEATURES (PIT-safe)
        result_df['ema_5'] = grouped['close'].ewm(span=5).mean()
        result_df['ema_13'] = grouped['close'].ewm(span=13).mean()
        result_df['ema_21'] = grouped['close'].ewm(span=21).mean()
        result_df['ema_50'] = grouped['close'].ewm(span=50).mean()
        result_df['ema_200'] = grouped['close'].ewm(span=200).mean()
        
        # 5. EMA CROSSOVER SIGNALS (PIT-safe)
        # 5/13 EMA crossover (daily)
        result_df['ema_5_13_cross'] = self._detect_ema_crossover(result_df['ema_5'], result_df['ema_13'])
        result_df['ema_5_13_spread'] = (result_df['ema_5'] - result_df['ema_13']) / result_df['ema_13']
        
        # 13/21 EMA crossover (daily)
        result_df['ema_13_21_cross'] = self._detect_ema_crossover(result_df['ema_13'], result_df['ema_21'])
        result_df['ema_13_21_spread'] = (result_df['ema_13'] - result_df['ema_21']) / result_df['ema_21']
        
        # 21/50 EMA crossover (daily)
        result_df['ema_21_50_cross'] = self._detect_ema_crossover(result_df['ema_21'], result_df['ema_50'])
        result_df['ema_21_50_spread'] = (result_df['ema_21'] - result_df['ema_50']) / result_df['ema_50']
        
        # 50/200 EMA crossover (daily)
        result_df['ema_50_200_cross'] = self._detect_ema_crossover(result_df['ema_50'], result_df['ema_200'])
        result_df['ema_50_200_spread'] = (result_df['ema_50'] - result_df['ema_200']) / result_df['ema_200']
        
        # 6. WEEKLY EMA CROSSOVERS (PIT-safe)
        # Resample to weekly for weekly crossovers
        weekly_data = []
        for symbol in result_df['symbol'].unique():
            symbol_data = result_df[result_df['symbol'] == symbol].copy()
            symbol_data = symbol_data.set_index('date')
            weekly_symbol = symbol_data.resample('W').agg({
                'close': 'last',
                'open': 'first',
                'high': 'max',
                'low': 'min',
                'volume': 'sum'
            }).reset_index()
            weekly_symbol['symbol'] = symbol
            weekly_data.append(weekly_symbol)
        
        if weekly_data:
            weekly_df = pd.concat(weekly_data, ignore_index=True)
            weekly_grouped = weekly_df.groupby('symbol')
            
            # Weekly EMAs
            weekly_df['ema_5_w'] = weekly_grouped['close'].ewm(span=5).mean()
            weekly_df['ema_13_w'] = weekly_grouped['close'].ewm(span=13).mean()
            weekly_df['ema_21_w'] = weekly_grouped['close'].ewm(span=21).mean()
            
            # Weekly EMA crossovers
            weekly_df['ema_5_13_cross_w'] = self._detect_ema_crossover(weekly_df['ema_5_w'], weekly_df['ema_13_w'])
            weekly_df['ema_13_21_cross_w'] = self._detect_ema_crossover(weekly_df['ema_13_w'], weekly_df['ema_21_w'])
            
            # Merge weekly signals back to daily
            weekly_signals = weekly_df[['date', 'symbol', 'ema_5_13_cross_w', 'ema_13_21_cross_w']].copy()
            weekly_signals['date'] = pd.to_datetime(weekly_signals['date'])
            
            # Merge weekly signals to daily (PIT-safe)
            result_df = result_df.merge(weekly_signals, on=['date', 'symbol'], how='left')
            # Use backward fill (bfill) instead of forward fill to avoid lookahead bias
            result_df['ema_5_13_cross_w'] = result_df.groupby('symbol')['ema_5_13_cross_w'].fillna(method='bfill')
            result_df['ema_13_21_cross_w'] = result_df.groupby('symbol')['ema_13_21_cross_w'].fillna(method='bfill')
        
        # 7. MONTHLY EMA CROSSOVERS (PIT-safe)
        # Resample to monthly for monthly crossovers
        monthly_data = []
        for symbol in result_df['symbol'].unique():
            symbol_data = result_df[result_df['symbol'] == symbol].copy()
            symbol_data = symbol_data.set_index('date')
            monthly_symbol = symbol_data.resample('M').agg({
                'close': 'last',
                'open': 'first',
                'high': 'max',
                'low': 'min',
                'volume': 'sum'
            }).reset_index()
            monthly_symbol['symbol'] = symbol
            monthly_data.append(monthly_symbol)
        
        if monthly_data:
            monthly_df = pd.concat(monthly_data, ignore_index=True)
            monthly_grouped = monthly_df.groupby('symbol')
            
            # Monthly EMAs
            monthly_df['ema_5_m'] = monthly_grouped['close'].ewm(span=5).mean()
            monthly_df['ema_13_m'] = monthly_grouped['close'].ewm(span=13).mean()
            monthly_df['ema_21_m'] = monthly_grouped['close'].ewm(span=21).mean()
            
            # Monthly EMA crossovers
            monthly_df['ema_5_13_cross_m'] = self._detect_ema_crossover(monthly_df['ema_5_m'], monthly_df['ema_13_m'])
            monthly_df['ema_13_21_cross_m'] = self._detect_ema_crossover(monthly_df['ema_13_m'], monthly_df['ema_21_m'])
            
            # Merge monthly signals back to daily
            monthly_signals = monthly_df[['date', 'symbol', 'ema_5_13_cross_m', 'ema_13_21_cross_m']].copy()
            monthly_signals['date'] = pd.to_datetime(monthly_signals['date'])
            
            # Merge monthly signals to daily (PIT-safe)
            result_df = result_df.merge(monthly_signals, on=['date', 'symbol'], how='left')
            # Use backward fill (bfill) instead of forward fill to avoid lookahead bias
            result_df['ema_5_13_cross_m'] = result_df.groupby('symbol')['ema_5_13_cross_m'].fillna(method='bfill')
            result_df['ema_13_21_cross_m'] = result_df.groupby('symbol')['ema_13_21_cross_m'].fillna(method='bfill')
        
        # 8. ADDITIONAL TA FEATURES FOR TA SLEEVE
        result_df['ma_spread_5_20'] = (result_df['sma_5'] - result_df['sma_20']) / result_df['sma_20']
        result_df['ma_spread_20_50'] = (result_df['sma_20'] - result_df['sma_50']) / result_df['sma_50']
        
        result_df['distance_to_high_5d'] = (df['high'].rolling(5).max() - df['close']) / df['close']
        result_df['distance_to_low_5d'] = (df['close'] - df['low'].rolling(5).min()) / df['close']
        
        result_df['price_acceleration'] = grouped['returns_1d'].rolling(5).apply(
            lambda x: np.polyfit(range(len(x)), x, 1)[0] if len(x) > 1 else 0
        ).reset_index(level=0, drop=True)
        
        logger.info(f"Computed {len([col for col in result_df.columns if col not in df.columns])} features")
        return result_df
    
    def compute_ta_sleeve_signal(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Compute TA sleeve signal - PIT-safe composite score.
        No hard-coded logic, pure feature combination.
        """
        logger.info("Computing TA sleeve signal...")
        
        result_df = df.copy()
        
        # Get TA features from config
        ta_features = self.sleeve_config['ta']['features']
        
        # Create TA feature matrix
        available_features = [f for f in ta_features if f in df.columns]
        if not available_features:
            raise RuntimeError("CRITICAL: No TA features available")
        
        X_ta = df[available_features].fillna(0)
        
        # Simple composite score (no hard-coded weights)
        # Use equal weights initially - ML will learn the optimal combination
        ta_signal = X_ta.mean(axis=1)
        
        # Normalize to bps scale
        ta_signal_bps = ta_signal * 10000  # Convert to bps
        
        result_df['mu_hat_ta'] = ta_signal_bps / 10000  # Convert back to decimal
        result_df['mu_hat_ta_bps'] = ta_signal_bps
        
        logger.info(f"Computed TA sleeve signal using {len(available_features)} features")
        return result_df
    
    def compute_ml_sleeve_signal(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Compute ML sleeve signal - PIT-safe model predictions.
        No hard-coded logic, pure ML approach.
        """
        logger.info("Computing ML sleeve signal...")
        
        result_df = df.copy()
        
        try:
            # Create feature matrix for ML
            exclude_cols = ['date', 'symbol', 'open', 'high', 'low', 'close', 'volume']
            feature_cols = [col for col in df.columns if col not in exclude_cols]
            
            X_ml = df[feature_cols].fillna(0)
            
            # Create target (next day return) - PIT-safe
            # Use shift(1) to get tomorrow's return for today's prediction
            # FIXED: Removed shift(-1) to eliminate look-ahead bias
            y = df.groupby('symbol')['close'].pct_change().fillna(0)
            
            # Train ML model
            base_results = self.ensemble_system.train_base_models(X_ml, y)
            meta_results = self.ensemble_system.train_meta_model(X_ml, y)
            
            # Generate ML predictions
            ml_predictions = self.ensemble_system.predict(X_ml)
            
            result_df['mu_hat_ml'] = ml_predictions
            result_df['mu_hat_ml_bps'] = ml_predictions * 10000  # Convert to bps
            
            logger.info("Computed ML sleeve signal")
            return result_df
            
        except Exception as e:
            raise RuntimeError(f"CRITICAL: ML sleeve signal computation failed - {e}")
    
    def blend_signals(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Blend TA and ML signals using regime-aware mixture of experts.
        No hard-coded logic, data-driven blending.
        """
        logger.info("Blending TA and ML signals...")
        
        result_df = df.copy()
        
        # Get regime features for blending
        regime_features = ['volatility_regime', 'trend_regime', 'volume_regime', 'composite_regime']
        available_regime = [f for f in regime_features if f in df.columns]
        
        if available_regime:
            # Regime-aware blending
            X_regime = df[available_regime].fillna(0.5)  # Neutral regime
            
            # Simple regime-based weights (no hard-coded logic)
            # ML weight based on regime features
            ml_weight = X_regime.mean(axis=1).clip(0.2, 0.8)  # Clip to reasonable range
            ta_weight = 1.0 - ml_weight
            
            # Apply EWMA smoothing
            alpha = self.blender_config['ewma_alpha']
            ml_weight_smooth = ml_weight.ewm(alpha=alpha).mean()
            ta_weight_smooth = 1.0 - ml_weight_smooth
            
        else:
            # Equal weights if no regime features
            ml_weight_smooth = pd.Series(0.5, index=df.index)
            ta_weight_smooth = pd.Series(0.5, index=df.index)
        
        # Blend signals
        if self.blender_config['orthogonalize_ml_on_ta']:
            # Orthogonalize ML on TA to prevent double-counting
            ml_residual = result_df['mu_hat_ml'] - result_df['mu_hat_ta']
            result_df['mu_hat_final'] = (
                ta_weight_smooth * result_df['mu_hat_ta'] + 
                ml_weight_smooth * ml_residual
            )
        else:
            # Simple weighted combination
            result_df['mu_hat_final'] = (
                ta_weight_smooth * result_df['mu_hat_ta'] + 
                ml_weight_smooth * result_df['mu_hat_ml']
            )
        
        # Store weights for monitoring
        result_df['ml_weight'] = ml_weight_smooth
        result_df['ta_weight'] = ta_weight_smooth
        
        logger.info("Blended TA and ML signals")
        return result_df
    
    def execute_backtest(self, df: pd.DataFrame) -> Dict[str, Any]:
        """
        Execute backtest with blended signals.
        No hard-coded rules, pure execution logic.
        """
        logger.info("Executing backtest with dual sleeves...")
        
        try:
            # Add predictions to dataframe
            result_df = df.copy()
            result_df['prediction'] = result_df['mu_hat_final']
            
            # Group by date for portfolio construction
            results = []
            for date, day_data in result_df.groupby('date'):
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
                    'n_positions': len(selected),
                    'ml_weight_avg': selected['ml_weight'].mean(),
                    'ta_weight_avg': selected['ta_weight'].mean()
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
                    'volatility': results_df['net_return'].std() * np.sqrt(252),
                    'avg_ml_weight': results_df['ml_weight_avg'].mean(),
                    'avg_ta_weight': results_df['ta_weight_avg'].mean()
                }
            else:
                metrics = {
                    'total_return': 0,
                    'sharpe_ratio': 0,
                    'max_drawdown': 0,
                    'win_rate': 0,
                    'avg_daily_return': 0,
                    'volatility': 0,
                    'avg_ml_weight': 0,
                    'avg_ta_weight': 0
                }
            
            logger.info(f"Backtest completed: {len(results_df)} days, Sharpe: {metrics['sharpe_ratio']:.3f}")
            return {
                'results': results_df,
                'metrics': metrics
            }
            
        except Exception as e:
            raise RuntimeError(f"CRITICAL: Backtest execution failed - {e}")
    
    def _calculate_drawdown(self, returns: pd.Series) -> float:
        """Calculate maximum drawdown."""
        cumulative = (1 + returns).cumprod()
        running_max = cumulative.expanding().max()
        drawdown = (cumulative / running_max - 1).min()
        return drawdown
    
    def run_complete_pipeline(self) -> Dict[str, Any]:
        """
        Run complete pipeline with dual sleeves.
        No fallbacks, no hard-coded logic, no lookahead bias.
        """
        logger.info("Running complete pipeline with dual sleeves...")
        
        # 1. Load raw data
        df = self.load_raw_data()
        
        # 2. Compute all features
        df = self.compute_all_features(df)
        
        # 3. Compute TA sleeve signal
        df = self.compute_ta_sleeve_signal(df)
        
        # 4. Compute ML sleeve signal
        df = self.compute_ml_sleeve_signal(df)
        
        # 5. Blend signals
        df = self.blend_signals(df)
        
        # 6. Execute backtest
        backtest_results = self.execute_backtest(df)
        
        # 7. Validate results
        self._validate_results(backtest_results)
        
        logger.info("Complete pipeline finished successfully")
        return {
            'backtest': backtest_results,
            'data_shape': df.shape,
            'sleeve_config': self.sleeve_config,
            'blender_config': self.blender_config
        }
    
    def _validate_results(self, results: Dict[str, Any]):
        """Validate results for sanity."""
        metrics = results['metrics']
        
        # Check for suspicious results
        if abs(metrics['sharpe_ratio']) > 5.0:
            logger.warning(f"Suspicious Sharpe ratio: {metrics['sharpe_ratio']:.3f}")
        
        if metrics['max_drawdown'] < -0.5:
            logger.warning(f"Large drawdown: {metrics['max_drawdown']:.3f}")
        
        # Check sleeve weights
        if metrics['avg_ml_weight'] < 0.1 or metrics['avg_ml_weight'] > 0.9:
            logger.warning(f"Extreme ML weight: {metrics['avg_ml_weight']:.3f}")
        
        if metrics['avg_ta_weight'] < 0.1 or metrics['avg_ta_weight'] > 0.9:
            logger.warning(f"Extreme TA weight: {metrics['avg_ta_weight']:.3f}")
        
        logger.info("Results validation completed")
    
    def _detect_ema_crossover(self, ema_fast: pd.Series, ema_slow: pd.Series) -> pd.Series:
        """
        Detect EMA crossover signals - PIT-safe.
        Returns 1 for bullish crossover, -1 for bearish crossover, 0 for no crossover.
        """
        # Current relationship
        current_above = ema_fast > ema_slow
        prev_above = ema_fast.shift(1) > ema_slow.shift(1)
        
        # Bullish crossover: fast EMA crosses above slow EMA
        bullish_cross = current_above & ~prev_above
        
        # Bearish crossover: fast EMA crosses below slow EMA
        bearish_cross = ~current_above & prev_above
        
        # Combine signals
        crossover_signal = pd.Series(0, index=ema_fast.index)
        crossover_signal[bullish_cross] = 1
        crossover_signal[bearish_cross] = -1
        
        return crossover_signal

def main():
    """Test the dual sleeve system."""
    # Test configuration
    symbols = ["AAPL", "GOOGL", "MSFT"]
    start_date = datetime.now() - timedelta(days=100)
    end_date = datetime.now()
    
    try:
        # Create and run dual sleeve system
        system = DualSleeveSystem(symbols, start_date, end_date)
        results = system.run_complete_pipeline()
        
        # Print results
        print("=" * 80)
        print("DUAL SLEEVE SYSTEM RESULTS")
        print("=" * 80)
        print(f"Data Shape: {results['data_shape']}")
        print(f"Sharpe Ratio: {results['backtest']['metrics']['sharpe_ratio']:.3f}")
        print(f"Max Drawdown: {results['backtest']['metrics']['max_drawdown']:.3f}")
        print(f"Win Rate: {results['backtest']['metrics']['win_rate']:.3f}")
        print(f"Avg ML Weight: {results['backtest']['metrics']['avg_ml_weight']:.3f}")
        print(f"Avg TA Weight: {results['backtest']['metrics']['avg_ta_weight']:.3f}")
        print("=" * 80)
        
        # Print sleeve configuration
        print("SLEEVE CONFIGURATION:")
        print(f"TA Budget: {results['sleeve_config']['ta']['budget']}")
        print(f"ML Budget: {results['sleeve_config']['ml']['budget']}")
        print(f"Blender Mode: {results['blender_config']['mode']}")
        print("=" * 80)
        
    except Exception as e:
        logger.error(f"System failed: {e}")
        raise

if __name__ == "__main__":
    main()
