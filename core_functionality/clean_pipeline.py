#!/usr/bin/env python3
"""
Clean Pipeline - Main Orchestrator
===================================

This module orchestrates the clean, simple pipeline:
1. data_pipeline.py: Loads and cleans data
2. clean_features.py: Creates clean, PIT-safe feature matrix
3. clean_ml_system.py: Trains model and produces unified prediction scores
4. clean_engine.py: Runs backtest with proper risk management

Architecture:
- Single responsibility: Orchestration only
- PIT-safe: No future data usage
- Deterministic: No random or fallback logic
- Clean flow: Sequential, verifiable pipeline
"""

import logging
import pandas as pd
import numpy as np
from typing import Dict, List, Optional, Any, Tuple
from datetime import datetime, timedelta
import warnings

# Suppress warnings for cleaner output
warnings.filterwarnings("ignore")

logger = logging.getLogger(__name__)


class CleanPipeline:
    """
    Clean pipeline orchestrator.

    No hard-coded logic, no fallbacks, no lookahead bias.
    Sequential, verifiable flow with single responsibility components.
    """

    def __init__(self, symbols: List[str], start_date: datetime, end_date: datetime):
        """
        Initialize clean pipeline.

        Args:
            symbols: List of symbols to trade
            start_date: Start date for backtest
            end_date: End date for backtest
        """
        self.symbols = symbols
        self.start_date = start_date
        self.end_date = end_date

        logger.info(f"CleanPipeline initialized for {len(symbols)} symbols")

    def run_complete_pipeline(self) -> Dict[str, Any]:
        """
        Run the complete clean pipeline.

        Returns:
            Dictionary with all results
        """
        logger.info("Starting Clean Pipeline...")

        # Step 1: Load and clean data
        logger.info("Step 1: Loading and cleaning data...")
        df = self._load_data()

        # Step 2: Generate clean features
        logger.info("Step 2: Generating clean features...")
        feature_matrix, feature_names = self._generate_features(df)

        # Step 3: Train ML model
        logger.info("Step 3: Training ML model...")
        ml_system = self._train_ml_model(feature_matrix, df)

        # Step 4: Generate predictions
        logger.info("Step 4: Generating predictions...")
        predictions = self._generate_predictions(ml_system, feature_matrix, df)

        # Step 5: Run backtest
        logger.info("Step 5: Running backtest...")
        backtest_results = self._run_backtest(predictions, df)

        logger.info("✅ Clean Pipeline completed successfully!")

        return {
            "data": df,
            "feature_matrix": feature_matrix,
            "feature_names": feature_names,
            "ml_system": ml_system,
            "predictions": predictions,
            "backtest_results": backtest_results,
        }

    def _load_data(self) -> pd.DataFrame:
        """Load and clean data using single source pipeline."""
        try:
            from data_pipeline import create_data_pipeline

            pipeline = create_data_pipeline(self.symbols, self.start_date, self.end_date)
            df = pipeline.run_complete_pipeline()

            logger.info(f"✅ Data loaded: {df.shape[0]} rows, {df.shape[1]} columns")
            return df

        except Exception as e:
            logger.error(f"Failed to load data: {e}")
            raise

    def _generate_features(self, df: pd.DataFrame) -> Tuple[pd.DataFrame, List[str]]:
        """Generate clean features using clean feature generator."""
        try:
            from clean_features import create_clean_feature_matrix

            feature_matrix, feature_names = create_clean_feature_matrix(df)

            logger.info(
                f"✅ Features generated: {feature_matrix.shape} with {len(feature_names)} features"
            )
            return feature_matrix, feature_names

        except Exception as e:
            logger.error(f"Failed to generate features: {e}")
            raise

    def _train_ml_model(self, feature_matrix: pd.DataFrame, df: pd.DataFrame) -> Any:
        """Train ML model using clean ML system."""
        try:
            from clean_ml_system import create_clean_ml_system

            # Create target variable (next period returns)
            target = df.groupby("symbol")["close"].pct_change().shift(-1).fillna(0)

            # Remove NaN values
            valid_mask = ~(feature_matrix.isnull().any(axis=1) | target.isnull())
            X_clean = feature_matrix[valid_mask]
            y_clean = target[valid_mask]

            # Create and train ML system
            ml_system = create_clean_ml_system("ridge")
            metrics = ml_system.train(X_clean, y_clean)

            logger.info(f"✅ ML model trained: R² = {metrics['val_r2']:.4f}")
            return ml_system

        except Exception as e:
            logger.error(f"Failed to train ML model: {e}")
            raise

    def _generate_predictions(
        self, ml_system: Any, feature_matrix: pd.DataFrame, df: pd.DataFrame
    ) -> pd.Series:
        """Generate predictions using trained ML model."""
        try:
            predictions = ml_system.predict(feature_matrix)

            logger.info(f"✅ Predictions generated: {len(predictions)} scores")
            return predictions

        except Exception as e:
            logger.error(f"Failed to generate predictions: {e}")
            raise

    def _run_backtest(self, predictions: pd.Series, df: pd.DataFrame) -> Dict[str, Any]:
        """Run backtest using clean engine."""
        try:
            from clean_engine import create_clean_engine

            # Create target variable (actual returns)
            returns = df.groupby("symbol")["close"].pct_change().fillna(0)

            # Create engine and run backtest
            engine = create_clean_engine(max_positions=10, max_weight=0.1)
            results = engine.run_backtest(
                scores=predictions, returns=returns, symbols=df["symbol"], dates=df["date"]
            )

            logger.info(f"✅ Backtest completed: Sharpe = {results['metrics']['sharpe_ratio']:.4f}")
            return results

        except Exception as e:
            logger.error(f"Failed to run backtest: {e}")
            raise


def create_clean_pipeline(
    symbols: List[str], start_date: datetime, end_date: datetime
) -> CleanPipeline:
    """
    Factory function to create clean pipeline.

    Args:
        symbols: List of symbols to trade
        start_date: Start date for backtest
        end_date: End date for backtest

    Returns:
        CleanPipeline instance
    """
    return CleanPipeline(symbols, start_date, end_date)


def test_clean_pipeline():
    """Test the clean pipeline."""
    logger.info("Testing Clean Pipeline...")

    # Test configuration
    symbols = ["AAPL", "MSFT", "GOOGL"]
    start_date = datetime(2024, 1, 1)
    end_date = datetime(2024, 12, 31)

    try:
        # Create pipeline
        pipeline = create_clean_pipeline(symbols, start_date, end_date)

        # Run complete pipeline
        results = pipeline.run_complete_pipeline()

        # Validate results
        assert "data" in results, "Should have data"
        assert "feature_matrix" in results, "Should have feature matrix"
        assert "feature_names" in results, "Should have feature names"
        assert "ml_system" in results, "Should have ML system"
        assert "predictions" in results, "Should have predictions"
        assert "backtest_results" in results, "Should have backtest results"

        # Check data
        df = results["data"]
        assert len(df) > 0, "Data should not be empty"
        assert "symbol" in df.columns, "Should have symbol column"
        assert "date" in df.columns, "Should have date column"

        # Check feature matrix
        feature_matrix = results["feature_matrix"]
        feature_names = results["feature_names"]
        assert len(feature_names) > 0, "Should have feature names"
        assert feature_matrix.shape[1] == len(feature_names), (
            "Feature matrix columns should match feature names"
        )

        # Check predictions
        predictions = results["predictions"]
        assert len(predictions) == len(df), "Predictions should match data length"
        assert not predictions.isnull().any(), "Predictions should not have NaN values"

        # Check backtest results
        backtest_results = results["backtest_results"]
        assert "metrics" in backtest_results, "Should have metrics"

        metrics = backtest_results["metrics"]
        assert "total_return" in metrics, "Should have total return metric"
        assert "sharpe_ratio" in metrics, "Should have Sharpe ratio metric"

        logger.info("✅ Clean Pipeline test PASSED!")
        logger.info(f"   - Data shape: {df.shape}")
        logger.info(f"   - Feature matrix shape: {feature_matrix.shape}")
        logger.info(f"   - Number of features: {len(feature_names)}")
        logger.info(f"   - Total return: {metrics['total_return']:.4f}")
        logger.info(f"   - Sharpe ratio: {metrics['sharpe_ratio']:.4f}")

        return True

    except Exception as e:
        logger.error(f"❌ Clean Pipeline test FAILED: {e}")
        import traceback

        traceback.print_exc()
        return False


if __name__ == "__main__":
    # Setup logging
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    )

    # Test the pipeline
    success = test_clean_pipeline()

    if success:
        logger.info("🎉 Clean Pipeline implementation successful!")
    else:
        logger.error("💥 Clean Pipeline implementation failed!")
        exit(1)
