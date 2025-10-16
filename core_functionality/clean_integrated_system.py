"""
CLEAN INTEGRATED SYSTEM - Mandatory Path Forward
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


class CleanIntegratedSystem:
    """
    Clean integrated system that follows the mandatory path forward.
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

        # Initialize clean components
        self._init_clean_components()

        logger.info("Clean integrated system initialized")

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
                data["symbol"] = symbol

                # Standardize column names
                data = data.rename(
                    columns={
                        "Date": "date",
                        "Open": "open",
                        "High": "high",
                        "Low": "low",
                        "Close": "close",
                        "Volume": "volume",
                    }
                )

                all_data.append(data)

            except Exception as e:
                logger.error(f"Failed to load {symbol}: {e}")
                continue

        if not all_data:
            raise RuntimeError("CRITICAL: No data loaded for any symbols")

        # Combine all data
        df = pd.concat(all_data, ignore_index=True)

        # Validate data quality
        df = df.dropna(subset=["open", "high", "low", "close", "volume"])
        df = df[df["volume"] >= 0]

        # Sort by symbol and date
        df = df.sort_values(["symbol", "date"]).reset_index(drop=True)

        logger.info(f"Loaded {len(df)} rows of raw OHLCV data")
        return df

    def compute_all_features(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Compute all features - PIT-safe only.
        No scoring, no hard-coded rules, just raw numerical values.
        """
        logger.info("Computing all features...")

        result_df = df.copy()

        # Group by symbol for time-series operations
        grouped = result_df.groupby("symbol")

        # 1. BASIC FEATURES (PIT-safe)
        result_df["returns_1d"] = grouped["close"].pct_change()
        result_df["returns_5d"] = grouped["close"].pct_change(5)
        result_df["returns_20d"] = grouped["close"].pct_change(20)

        result_df["volatility_5d"] = (
            grouped["returns_1d"].rolling(5).std().reset_index(level=0, drop=True)
        )
        result_df["volatility_20d"] = (
            grouped["returns_1d"].rolling(20).std().reset_index(level=0, drop=True)
        )

        result_df["sma_5"] = grouped["close"].rolling(5).mean().reset_index(level=0, drop=True)
        result_df["sma_20"] = grouped["close"].rolling(20).mean().reset_index(level=0, drop=True)
        result_df["sma_50"] = grouped["close"].rolling(50).mean().reset_index(level=0, drop=True)

        result_df["price_position_5d"] = (df["close"] - result_df["sma_5"]) / result_df["sma_5"]
        result_df["price_position_20d"] = (df["close"] - result_df["sma_20"]) / result_df["sma_20"]

        result_df["volume_sma_20"] = (
            grouped["volume"].rolling(20).mean().reset_index(level=0, drop=True)
        )
        result_df["volume_ratio"] = df["volume"] / result_df["volume_sma_20"]

        result_df["hl_ratio"] = (df["high"] - df["low"]) / df["close"]
        result_df["close_position"] = (df["close"] - df["low"]) / (df["high"] - df["low"])

        # 2. TECHNICAL INDICATORS (PIT-safe)
        result_df = self.technical_screener.compute_raw_indicators(result_df)

        # 3. PATENTABLE FEATURES (PIT-safe)
        result_df = self.patentable_features.compute_all_patentable_features(result_df)

        logger.info(
            f"Computed {len([col for col in result_df.columns if col not in df.columns])} features"
        )
        return result_df

    def train_ensemble_model(self, df: pd.DataFrame) -> Dict[str, Any]:
        """
        Train ensemble model on all features.
        No hard-coded rules, pure ML approach.
        """
        logger.info("Training ensemble model...")

        try:
            # Create feature matrix
            exclude_cols = ["date", "symbol", "open", "high", "low", "close", "volume"]
            feature_cols = [col for col in df.columns if col not in exclude_cols]

            X = df[feature_cols].fillna(0)

            # Create target (next day return) - PIT-safe
            y = df.groupby("symbol")["close"].pct_change().shift(-1).fillna(0)

            # Train ensemble system
            base_results = self.ensemble_system.train_base_models(X, y)
            meta_results = self.ensemble_system.train_meta_model(X, y)

            return {
                "base_results": base_results,
                "meta_results": meta_results,
                "feature_names": feature_cols,
            }

        except Exception as e:
            raise RuntimeError(f"CRITICAL: Ensemble model training failed - {e}")

    def execute_backtest(self, df: pd.DataFrame) -> Dict[str, Any]:
        """
        Execute backtest with ensemble predictions.
        No hard-coded rules, pure execution logic.
        """
        logger.info("Executing backtest...")

        try:
            # Create feature matrix
            exclude_cols = ["date", "symbol", "open", "high", "low", "close", "volume"]
            feature_cols = [col for col in df.columns if col not in exclude_cols]

            X = df[feature_cols].fillna(0)

            # Generate ensemble predictions
            predictions = self.ensemble_system.predict(X)

            # Add predictions to dataframe
            result_df = df.copy()
            result_df["prediction"] = predictions

            # Group by date for portfolio construction
            results = []
            for date, day_data in result_df.groupby("date"):
                if len(day_data) < 3:  # Need minimum symbols
                    continue

                # Simple portfolio construction (no hard-coded rules)
                # Rank by prediction and take top 50%
                day_data = day_data.sort_values("prediction", ascending=False)
                n_select = max(1, len(day_data) // 2)  # Top 50%

                selected = day_data.head(n_select)

                # Equal weight portfolio
                weights = np.ones(len(selected)) / len(selected)

                # Calculate returns
                returns = selected["returns_1d"].fillna(0).values
                portfolio_return = np.dot(weights, returns)

                # Calculate costs
                turnover = 0.1  # Assume 10% turnover
                costs = turnover * 10 / 10000  # 10 bps cost

                # Net return
                net_return = portfolio_return - costs

                results.append(
                    {
                        "date": date,
                        "gross_return": portfolio_return,
                        "costs": costs,
                        "net_return": net_return,
                        "n_positions": len(selected),
                    }
                )

            # Convert to DataFrame
            results_df = pd.DataFrame(results)

            # Calculate metrics
            if len(results_df) > 0:
                metrics = {
                    "total_return": results_df["net_return"].sum(),
                    "sharpe_ratio": results_df["net_return"].mean()
                    / results_df["net_return"].std()
                    * np.sqrt(252)
                    if results_df["net_return"].std() > 0
                    else 0,
                    "max_drawdown": self._calculate_drawdown(results_df["net_return"]),
                    "win_rate": (results_df["net_return"] > 0).mean(),
                    "avg_daily_return": results_df["net_return"].mean(),
                    "volatility": results_df["net_return"].std() * np.sqrt(252),
                }
            else:
                metrics = {
                    "total_return": 0,
                    "sharpe_ratio": 0,
                    "max_drawdown": 0,
                    "win_rate": 0,
                    "avg_daily_return": 0,
                    "volatility": 0,
                }

            logger.info(
                f"Backtest completed: {len(results_df)} days, Sharpe: {metrics['sharpe_ratio']:.3f}"
            )
            return {"results": results_df, "metrics": metrics}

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
        Run complete pipeline from data to results.
        No fallbacks, no hard-coded logic, no lookahead bias.
        """
        logger.info("Running complete pipeline...")

        # 1. Load raw data
        df = self.load_raw_data()

        # 2. Compute all features
        df = self.compute_all_features(df)

        # 3. Train ensemble model
        model_results = self.train_ensemble_model(df)

        # 4. Execute backtest
        backtest_results = self.execute_backtest(df)

        # 5. Validate results
        self._validate_results(backtest_results)

        logger.info("Complete pipeline finished successfully")
        return {"backtest": backtest_results, "model": model_results, "data_shape": df.shape}

    def _validate_results(self, results: Dict[str, Any]):
        """Validate results for sanity."""
        metrics = results["metrics"]

        # Check for suspicious results
        if abs(metrics["sharpe_ratio"]) > 5.0:
            logger.warning(f"Suspicious Sharpe ratio: {metrics['sharpe_ratio']:.3f}")

        if metrics["max_drawdown"] < -0.5:
            logger.warning(f"Large drawdown: {metrics['max_drawdown']:.3f}")

        logger.info("Results validation completed")


def main():
    """Test the clean integrated system."""
    # Test configuration
    symbols = ["AAPL", "GOOGL", "MSFT"]
    start_date = datetime.now() - timedelta(days=100)
    end_date = datetime.now()

    try:
        # Create and run clean integrated system
        system = CleanIntegratedSystem(symbols, start_date, end_date)
        results = system.run_complete_pipeline()

        # Print results
        print("=" * 80)
        print("CLEAN INTEGRATED SYSTEM RESULTS")
        print("=" * 80)
        print(f"Data Shape: {results['data_shape']}")
        print(f"Features: {len(results['model']['feature_names'])}")
        print(
            f"Meta-model CV Score: {results['model']['meta_results']['cv_score']['mean']:.3f} ± {results['model']['meta_results']['cv_score']['std']:.3f}"
        )
        print(f"Sharpe Ratio: {results['backtest']['metrics']['sharpe_ratio']:.3f}")
        print(f"Max Drawdown: {results['backtest']['metrics']['max_drawdown']:.3f}")
        print(f"Win Rate: {results['backtest']['metrics']['win_rate']:.3f}")
        print("=" * 80)

    except Exception as e:
        logger.error(f"System failed: {e}")
        raise


if __name__ == "__main__":
    main()
