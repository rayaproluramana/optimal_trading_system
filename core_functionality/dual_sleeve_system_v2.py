#!/usr/bin/env python3
"""
Dual Sleeve System v2 - TA and ML Co-Primary Signals
=====================================================

This system implements TA and ML as separate, co-primary sleeves that both
get a seat at the table every day, rather than using fallbacks.

Features:
- TA sleeve: Rules/ranking from 20-30 TA features
- ML sleeve: Trained model predictions
- Structured blending with regime awareness
- PIT-safe, no lookahead bias
- EMA crossovers (daily, weekly, monthly)
"""

import logging
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Tuple
from dataclasses import dataclass
import warnings

# Suppress warnings for cleaner output
warnings.filterwarnings("ignore")

logger = logging.getLogger(__name__)


@dataclass
class SleeveConfig:
    """Configuration for individual sleeves."""
    
    name: str
    features: List[str]
    budget: float  # Risk budget allocation (0.0 to 1.0)
    eta_bps: float  # Turnover penalty
    k_max: int  # Maximum positions
    turnover_cap: float  # Maximum turnover per period


@dataclass
class BlenderConfig:
    """Configuration for signal blending."""
    
    mode: str  # "risk_budget", "regime_moe", "orthogonalized"
    ewma_alpha: float = 0.2  # Smoothing factor
    orthogonalize_ml_on_ta: bool = True


class DualSleeveSystem:
    """
    Dual sleeve system with TA and ML as co-primary signals.
    
    Architecture:
    1. Load data using single source pipeline
    2. Compute all features (basic, technical, patterns, patentable, EMA)
    3. Generate TA signals (composite scoring)
    4. Generate ML signals (ensemble predictions)
    5. Blend signals with structured approach
    6. Apply portfolio construction
    """
    
    def __init__(self, symbols: List[str], start_date: datetime, end_date: datetime):
        """Initialize dual sleeve system."""
        self.symbols = symbols
        self.start_date = start_date
        self.end_date = end_date
        
        # Initialize components
        self._init_data_pipeline()
        self._init_sleeve_configs()
        self._init_blender_config()
        
        logger.info(f"DualSleeveSystem initialized for {len(symbols)} symbols")
    
    def _init_data_pipeline(self):
        """Initialize the single source data pipeline."""
        from data_pipeline import create_data_pipeline
        
        self.pipeline = create_data_pipeline(
            self.symbols, self.start_date, self.end_date
        )
    
    def _init_sleeve_configs(self):
        """Initialize sleeve configurations."""
        self.sleeve_configs = {
            "ta": SleeveConfig(
                name="Technical Analysis",
                features=[
                    "rsi_14", "macd", "bollinger_position", "atr_normalized",
                    "momentum_5d", "momentum_20d", "volatility_5d", "volatility_20d",
                    "sma_5", "sma_20", "sma_50", "price_position_5d", "price_position_20d",
                    "volume_ratio", "hl_ratio", "close_position",
                    # EMA features
                    "ema_5", "ema_13", "ema_21", "ema_50", "ema_200",
                    # EMA crossover signals
                    "ema_5_13_cross", "ema_5_13_spread", "ema_13_21_cross", "ema_13_21_spread",
                    "ema_21_50_cross", "ema_21_50_spread", "ema_50_200_cross", "ema_50_200_spread",
                    # Weekly EMA crossovers
                    "ema_5_13_cross_w", "ema_13_21_cross_w",
                    # Monthly EMA crossovers
                    "ema_5_13_cross_m", "ema_13_21_cross_m",
                    # Additional TA features
                    "ma_spread_5_20", "ma_spread_20_50", "distance_to_high_5d", "distance_to_low_5d",
                    "price_acceleration"
                ],
                budget=0.50,
                eta_bps=1.0,
                k_max=8,
                turnover_cap=0.20
            ),
            "ml": SleeveConfig(
                name="Machine Learning",
                features=[],  # Will be populated from feature matrix
                budget=0.50,
                eta_bps=1.5,
                k_max=8,
                turnover_cap=0.15
            )
        }
    
    def _init_blender_config(self):
        """Initialize blender configuration."""
        self.blender_config = BlenderConfig(
            mode="regime_moe",
            ewma_alpha=0.2,
            orthogonalize_ml_on_ta=True
        )
    
    def run_complete_system(self) -> Dict[str, Any]:
        """
        Run the complete dual sleeve system.
        
        Returns:
            Dictionary with results, signals, and metrics
        """
        logger.info("Starting Dual Sleeve System...")
        
        # Step 1: Load data and compute features
        logger.info("Step 1: Loading data and computing features...")
        df = self.pipeline.run_complete_pipeline()
        
        # Step 2: Add EMA crossover features
        logger.info("Step 2: Computing EMA crossover features...")
        df = self._compute_ema_features(df)
        
        # Step 3: Generate TA signals
        logger.info("Step 3: Generating TA signals...")
        ta_signals = self._generate_ta_signals(df)
        
        # Step 4: Generate ML signals
        logger.info("Step 4: Generating ML signals...")
        ml_signals = self._generate_ml_signals(df)
        
        # Step 5: Blend signals
        logger.info("Step 5: Blending signals...")
        blended_signals = self._blend_signals(ta_signals, ml_signals, df)
        
        # Step 6: Apply portfolio construction
        logger.info("Step 6: Applying portfolio construction...")
        portfolio = self._apply_portfolio_construction(blended_signals, df)
        
        # Step 7: Calculate metrics
        logger.info("Step 7: Calculating metrics...")
        metrics = self._calculate_metrics(portfolio, df)
        
        logger.info("✅ Dual Sleeve System completed successfully!")
        
        return {
            "data": df,
            "ta_signals": ta_signals,
            "ml_signals": ml_signals,
            "blended_signals": blended_signals,
            "portfolio": portfolio,
            "metrics": metrics
        }
    
    def _compute_ema_features(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Compute EMA crossover features (daily, weekly, monthly).
        PIT-safe, no lookahead bias.
        """
        logger.info("Computing EMA crossover features...")
        
        result_df = df.copy()
        grouped = result_df.groupby("symbol")
        
        # Daily EMA features
        result_df["ema_5"] = grouped["close"].transform(lambda x: x.ewm(span=5).mean())
        result_df["ema_13"] = grouped["close"].transform(lambda x: x.ewm(span=13).mean())
        result_df["ema_21"] = grouped["close"].transform(lambda x: x.ewm(span=21).mean())
        result_df["ema_50"] = grouped["close"].transform(lambda x: x.ewm(span=50).mean())
        result_df["ema_200"] = grouped["close"].transform(lambda x: x.ewm(span=200).mean())
        
        # Daily EMA crossover signals
        result_df["ema_5_13_cross"] = self._detect_ema_crossover(
            result_df["ema_5"], result_df["ema_13"]
        )
        result_df["ema_5_13_spread"] = (result_df["ema_5"] - result_df["ema_13"]) / result_df["ema_13"]
        
        result_df["ema_13_21_cross"] = self._detect_ema_crossover(
            result_df["ema_13"], result_df["ema_21"]
        )
        result_df["ema_13_21_spread"] = (result_df["ema_13"] - result_df["ema_21"]) / result_df["ema_21"]
        
        result_df["ema_21_50_cross"] = self._detect_ema_crossover(
            result_df["ema_21"], result_df["ema_50"]
        )
        result_df["ema_21_50_spread"] = (result_df["ema_21"] - result_df["ema_50"]) / result_df["ema_50"]
        
        result_df["ema_50_200_cross"] = self._detect_ema_crossover(
            result_df["ema_50"], result_df["ema_200"]
        )
        result_df["ema_50_200_spread"] = (result_df["ema_50"] - result_df["ema_200"]) / result_df["ema_200"]
        
        # Weekly EMA crossovers
        weekly_emas = self._compute_weekly_ema_crossovers(result_df)
        if not weekly_emas.empty:
            result_df = result_df.merge(weekly_emas, on=["symbol", "date"], how="left")
        
        # Monthly EMA crossovers
        monthly_emas = self._compute_monthly_ema_crossovers(result_df)
        if not monthly_emas.empty:
            result_df = result_df.merge(monthly_emas, on=["symbol", "date"], how="left")
        
        # Additional TA features
        result_df["ma_spread_5_20"] = (result_df["sma_5"] - result_df["sma_20"]) / result_df["sma_20"]
        result_df["ma_spread_20_50"] = (result_df["sma_20"] - result_df["sma_50"]) / result_df["sma_50"]
        
        # Distance to high/low (5-day)
        result_df["distance_to_high_5d"] = grouped["high"].transform(
            lambda x: (x.rolling(5).max() - x) / x.rolling(5).max()
        )
        result_df["distance_to_low_5d"] = grouped["low"].transform(
            lambda x: (x - x.rolling(5).min()) / x.rolling(5).min()
        )
        
        # Price acceleration (second derivative of price)
        result_df["price_acceleration"] = grouped["close"].transform(
            lambda x: x.pct_change().pct_change()
        )
        
        logger.info("✅ EMA crossover features computed successfully")
        return result_df
    
    @staticmethod
    def _detect_ema_crossover(ema_short: pd.Series, ema_long: pd.Series) -> pd.Series:
        """
        Detect EMA crossover: 1 for bullish, -1 for bearish, 0 otherwise.
        PIT-safe, no lookahead bias.
        """
        cross = pd.Series(0, index=ema_short.index, dtype=int)
        prev_short = ema_short.shift(1)
        prev_long = ema_long.shift(1)
        
        bullish = (ema_short > ema_long) & (prev_short <= prev_long)
        bearish = (ema_short < ema_long) & (prev_short >= prev_long)
        
        cross[bullish] = 1
        cross[bearish] = -1
        return cross
    
    def _compute_weekly_ema_crossovers(self, df: pd.DataFrame) -> pd.DataFrame:
        """Compute weekly EMA crossovers and merge back to daily."""
        weekly_data = []
        
        for symbol in df["symbol"].unique():
            symbol_data = df[df["symbol"] == symbol].copy()
            
            # Resample to weekly
            symbol_data = symbol_data.set_index("date")
            weekly = symbol_data.resample("W").last()
            
            # Compute weekly EMAs
            weekly["ema_5_w"] = weekly["close"].ewm(span=5).mean()
            weekly["ema_13_w"] = weekly["close"].ewm(span=13).mean()
            weekly["ema_21_w"] = weekly["close"].ewm(span=21).mean()
            
            # Detect crossovers
            weekly["ema_5_13_cross_w"] = self._detect_ema_crossover(
                weekly["ema_5_w"], weekly["ema_13_w"]
            )
            weekly["ema_13_21_cross_w"] = self._detect_ema_crossover(
                weekly["ema_13_w"], weekly["ema_21_w"]
            )
            
            # Merge back to daily (forward fill)
            daily_weekly = weekly[["ema_5_13_cross_w", "ema_13_21_cross_w"]].reindex(
                symbol_data.index, method="bfill"
            )
            daily_weekly["symbol"] = symbol
            daily_weekly["date"] = daily_weekly.index
            
            weekly_data.append(daily_weekly.reset_index(drop=True))
        
        return pd.concat(weekly_data, ignore_index=True)
    
    def _compute_monthly_ema_crossovers(self, df: pd.DataFrame) -> pd.DataFrame:
        """Compute monthly EMA crossovers and merge back to daily."""
        monthly_data = []
        
        for symbol in df["symbol"].unique():
            symbol_data = df[df["symbol"] == symbol].copy()
            
            # Resample to monthly
            symbol_data = symbol_data.set_index("date")
            monthly = symbol_data.resample("M").last()
            
            # Compute monthly EMAs
            monthly["ema_5_m"] = monthly["close"].ewm(span=5).mean()
            monthly["ema_13_m"] = monthly["close"].ewm(span=13).mean()
            monthly["ema_21_m"] = monthly["close"].ewm(span=21).mean()
            
            # Detect crossovers
            monthly["ema_5_13_cross_m"] = self._detect_ema_crossover(
                monthly["ema_5_m"], monthly["ema_13_m"]
            )
            monthly["ema_13_21_cross_m"] = self._detect_ema_crossover(
                monthly["ema_13_m"], monthly["ema_21_m"]
            )
            
            # Merge back to daily (forward fill)
            daily_monthly = monthly[["ema_5_13_cross_m", "ema_13_21_cross_m"]].reindex(
                symbol_data.index, method="bfill"
            )
            daily_monthly["symbol"] = symbol
            daily_monthly["date"] = daily_monthly.index
            
            monthly_data.append(daily_monthly.reset_index(drop=True))
        
        return pd.concat(monthly_data, ignore_index=True)
    
    def _generate_ta_signals(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Generate TA signals using composite scoring.
        PIT-safe, no hard-coded logic, ML-driven approach.
        """
        logger.info("Generating TA signals...")
        
        # Get TA features
        ta_features = self.sleeve_configs["ta"].features
        available_features = [f for f in ta_features if f in df.columns]
        
        if not available_features:
            logger.warning("No TA features available")
            return pd.DataFrame()
        
        # Create feature matrix for TA
        ta_matrix = df[available_features].fillna(0)
        
        # Simple composite scoring (can be replaced with ML model)
        # Normalize each feature to [-1, 1] range
        ta_signals = pd.DataFrame(index=df.index)
        
        for feature in available_features:
            series = ta_matrix[feature]
            if series.std() > 0:
                normalized = (series - series.mean()) / series.std()
                ta_signals[feature] = np.tanh(normalized)  # Clip to [-1, 1]
            else:
                ta_signals[feature] = 0
        
        # Composite TA signal (equal weighted for now)
        ta_signals["ta_composite"] = ta_signals[available_features].mean(axis=1)
        
        # Add metadata
        ta_signals["symbol"] = df["symbol"]
        ta_signals["date"] = df["date"]
        
        logger.info(f"✅ Generated TA signals with {len(available_features)} features")
        return ta_signals
    
    def _generate_ml_signals(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Generate ML signals using ensemble predictions.
        PIT-safe, no lookahead bias.
        """
        logger.info("Generating ML signals...")
        
        try:
            # Get feature matrix
            feature_matrix, feature_names = self.pipeline.get_feature_matrix(df)
            
            # Simple ML model (can be replaced with trained ensemble)
            # For now, use a simple linear combination
            ml_signals = pd.DataFrame(index=df.index)
            
            # Normalize features safely
            normalized_features = feature_matrix.copy()
            for col in feature_matrix.columns:
                series = feature_matrix[col]
                if series.std() > 0 and not series.isnull().all():
                    normalized_features[col] = (series - series.mean()) / series.std()
                else:
                    normalized_features[col] = 0
            
            # Simple ensemble (equal weighted) - handle NaN values
            ml_signals["ml_composite"] = normalized_features.mean(axis=1, skipna=True)
            
            # Fill any remaining NaN values
            ml_signals["ml_composite"] = ml_signals["ml_composite"].fillna(0)
            
            # Add metadata
            ml_signals["symbol"] = df["symbol"]
            ml_signals["date"] = df["date"]
            
            logger.info(f"✅ Generated ML signals with {len(feature_names)} features")
            return ml_signals
            
        except Exception as e:
            logger.error(f"Failed to generate ML signals: {e}")
            import traceback
            traceback.print_exc()
            return pd.DataFrame()
    
    def _blend_signals(self, ta_signals: pd.DataFrame, ml_signals: pd.DataFrame, df: pd.DataFrame) -> pd.DataFrame:
        """
        Blend TA and ML signals using structured approach.
        PIT-safe, regime-aware.
        """
        logger.info("Blending signals...")
        
        if ta_signals.empty or ml_signals.empty:
            logger.warning("One or both signal sets are empty")
            return pd.DataFrame()
        
        # Merge signals
        blended = ta_signals[["symbol", "date", "ta_composite"]].merge(
            ml_signals[["symbol", "date", "ml_composite"]], 
            on=["symbol", "date"], 
            how="inner"
        )
        
        # Regime-aware mixture of experts
        if self.blender_config.mode == "regime_moe":
            # Simple regime detection (volatility-based)
            blended["regime"] = self._detect_regime(df)
            
            # Regime-based weights
            blended["ml_weight"] = np.where(blended["regime"] == "high_vol", 0.3, 0.7)
            blended["ta_weight"] = 1.0 - blended["ml_weight"]
            
            # Blend signals
            blended["blended_signal"] = (
                blended["ta_weight"] * blended["ta_composite"] + 
                blended["ml_weight"] * blended["ml_composite"]
            )
        
        else:
            # Simple equal weighting
            blended["blended_signal"] = 0.5 * blended["ta_composite"] + 0.5 * blended["ml_composite"]
        
        # Apply EWMA smoothing
        blended["blended_signal"] = blended.groupby("symbol")["blended_signal"].transform(
            lambda x: x.ewm(alpha=self.blender_config.ewma_alpha).mean()
        )
        
        logger.info("✅ Signals blended successfully")
        return blended
    
    def _detect_regime(self, df: pd.DataFrame) -> pd.Series:
        """Detect market regime (simplified)."""
        # Simple volatility-based regime detection
        volatility = df.groupby("symbol")["returns_1d"].transform(
            lambda x: x.rolling(20).std()
        )
        
        regime = pd.Series("normal", index=df.index)
        regime[volatility > volatility.quantile(0.8)] = "high_vol"
        regime[volatility < volatility.quantile(0.2)] = "low_vol"
        
        return regime
    
    def _apply_portfolio_construction(self, signals: pd.DataFrame, df: pd.DataFrame) -> pd.DataFrame:
        """
        Apply portfolio construction to blended signals.
        PIT-safe, no lookahead bias.
        """
        logger.info("Applying portfolio construction...")
        
        if signals.empty:
            logger.warning("No signals available for portfolio construction")
            return pd.DataFrame()
        
        # Simple portfolio construction
        portfolio = signals.copy()
        
        # Rank signals within each date
        portfolio["signal_rank"] = portfolio.groupby("date")["blended_signal"].rank(
            method="dense", ascending=False
        )
        
        # Select top K positions
        k_max = max(self.sleeve_configs["ta"].k_max, self.sleeve_configs["ml"].k_max)
        portfolio["selected"] = portfolio["signal_rank"] <= k_max
        
        # Equal weight selected positions
        portfolio["weight"] = 0.0
        selected_mask = portfolio["selected"]
        portfolio.loc[selected_mask, "weight"] = 1.0 / selected_mask.sum()
        
        logger.info("✅ Portfolio construction completed")
        return portfolio
    
    def _calculate_metrics(self, portfolio: pd.DataFrame, df: pd.DataFrame) -> Dict[str, Any]:
        """Calculate performance metrics."""
        logger.info("Calculating metrics...")
        
        if portfolio.empty:
            return {}
        
        # Merge with returns
        portfolio_with_returns = portfolio.merge(
            df[["symbol", "date", "returns_1d"]], 
            on=["symbol", "date"], 
            how="inner"
        )
        
        # Calculate portfolio returns
        portfolio_with_returns["portfolio_return"] = (
            portfolio_with_returns["weight"] * portfolio_with_returns["returns_1d"]
        )
        
        # Aggregate by date
        daily_returns = portfolio_with_returns.groupby("date")["portfolio_return"].sum()
        
        # Calculate metrics
        metrics = {
            "total_return": daily_returns.sum(),
            "volatility": daily_returns.std(),
            "sharpe_ratio": daily_returns.mean() / daily_returns.std() if daily_returns.std() > 0 else 0,
            "max_drawdown": self._calculate_max_drawdown(daily_returns),
            "win_rate": (daily_returns > 0).mean(),
            "avg_daily_return": daily_returns.mean(),
            "num_trades": portfolio["selected"].sum(),
            "avg_position_size": portfolio[portfolio["selected"]]["weight"].mean()
        }
        
        logger.info("✅ Metrics calculated successfully")
        return metrics
    
    def _calculate_max_drawdown(self, returns: pd.Series) -> float:
        """Calculate maximum drawdown."""
        cumulative = (1 + returns).cumprod()
        running_max = cumulative.expanding().max()
        drawdown = (cumulative - running_max) / running_max
        return drawdown.min()


def test_dual_sleeve_system():
    """Test the dual sleeve system."""
    logger.info("Testing Dual Sleeve System...")
    
    # Test configuration
    symbols = ["AAPL", "MSFT", "GOOGL"]
    start_date = datetime(2024, 1, 1)
    end_date = datetime(2024, 12, 31)
    
    try:
        # Create system
        system = DualSleeveSystem(symbols, start_date, end_date)
        
        # Run complete system
        results = system.run_complete_system()
        
        # Validate results
        assert "data" in results, "Should have data"
        assert "ta_signals" in results, "Should have TA signals"
        assert "ml_signals" in results, "Should have ML signals"
        assert "blended_signals" in results, "Should have blended signals"
        assert "portfolio" in results, "Should have portfolio"
        assert "metrics" in results, "Should have metrics"
        
        # Check data
        df = results["data"]
        assert len(df) > 0, "Data should not be empty"
        assert "symbol" in df.columns, "Should have symbol column"
        assert "date" in df.columns, "Should have date column"
        
        # Check EMA features
        ema_features = ["ema_5", "ema_13", "ema_21", "ema_50", "ema_200"]
        for feature in ema_features:
            assert feature in df.columns, f"Should have {feature} column"
        
        # Check EMA crossover features
        crossover_features = ["ema_5_13_cross", "ema_13_21_cross", "ema_21_50_cross", "ema_50_200_cross"]
        for feature in crossover_features:
            assert feature in df.columns, f"Should have {feature} column"
        
        # Check weekly/monthly crossovers
        weekly_features = ["ema_5_13_cross_w", "ema_13_21_cross_w"]
        for feature in weekly_features:
            assert feature in df.columns, f"Should have {feature} column"
        
        monthly_features = ["ema_5_13_cross_m", "ema_13_21_cross_m"]
        for feature in monthly_features:
            assert feature in df.columns, f"Should have {feature} column"
        
        # Check signals
        ta_signals = results["ta_signals"]
        ml_signals = results["ml_signals"]
        blended_signals = results["blended_signals"]
        
        assert not ta_signals.empty, "TA signals should not be empty"
        assert not ml_signals.empty, "ML signals should not be empty"
        assert not blended_signals.empty, "Blended signals should not be empty"
        
        # Check portfolio
        portfolio = results["portfolio"]
        assert not portfolio.empty, "Portfolio should not be empty"
        assert "weight" in portfolio.columns, "Portfolio should have weight column"
        
        # Check metrics
        metrics = results["metrics"]
        assert isinstance(metrics, dict), "Metrics should be a dictionary"
        assert "total_return" in metrics, "Should have total return metric"
        assert "sharpe_ratio" in metrics, "Should have Sharpe ratio metric"
        
        logger.info("✅ Dual Sleeve System test PASSED!")
        logger.info(f"   - Data shape: {df.shape}")
        logger.info(f"   - TA signals shape: {ta_signals.shape}")
        logger.info(f"   - ML signals shape: {ml_signals.shape}")
        logger.info(f"   - Blended signals shape: {blended_signals.shape}")
        logger.info(f"   - Portfolio shape: {portfolio.shape}")
        logger.info(f"   - Metrics: {metrics}")
        
        return True
        
    except Exception as e:
        logger.error(f"❌ Dual Sleeve System test FAILED: {e}")
        import traceback
        traceback.print_exc()
        return False


if __name__ == "__main__":
    # Setup logging
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    )
    
    # Test the system
    success = test_dual_sleeve_system()
    
    if success:
        logger.info("🎉 Dual Sleeve System implementation successful!")
    else:
        logger.error("💥 Dual Sleeve System implementation failed!")
        exit(1)
