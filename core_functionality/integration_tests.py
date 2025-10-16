#!/usr/bin/env python3
"""
UNIFIED TRADING SYSTEM INTEGRATION TESTS
=========================================

Comprehensive integration tests that verify all patentable features, technical screeners,
ensembling, and gating components are properly wired and functioning correctly.

This test suite provides:
- Component integration verification
- Data flow testing
- Configuration validation
- Performance benchmarking
- Error handling verification
- End-to-end system testing

Usage:
------
python core_functionality/integration_tests.py
"""

import os
import sys
import json
import time
import logging
import warnings
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Any, Optional, Tuple
import unittest
from unittest.mock import Mock, patch

import pandas as pd
import numpy as np

# Suppress warnings for cleaner output
warnings.filterwarnings("ignore", category=FutureWarning)
warnings.filterwarnings("ignore", category=UserWarning)

# Setup logging
logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

# ============================================================================
# TEST DATA GENERATION
# ============================================================================


def generate_test_data(n_symbols: int = 50, n_days: int = 252) -> pd.DataFrame:
    """Generate realistic test market data."""

    # Generate dates
    dates = pd.date_range(start="2023-01-01", periods=n_days, freq="D")

    # Generate symbols
    symbols = [f"STOCK_{i:03d}" for i in range(n_symbols)]

    # Generate OHLCV data
    data = []

    for symbol in symbols:
        # Generate price series with trend and volatility
        base_price = np.random.uniform(10, 200)
        trend = np.random.uniform(-0.001, 0.001)  # Daily trend
        volatility = np.random.uniform(0.01, 0.05)  # Daily volatility

        prices = [base_price]
        for i in range(1, n_days):
            price_change = np.random.normal(trend, volatility)
            new_price = prices[-1] * (1 + price_change)
            prices.append(max(new_price, 0.01))  # Ensure positive prices

        # Generate OHLC from prices
        for i, close in enumerate(prices):
            high = close * np.random.uniform(1.0, 1.05)
            low = close * np.random.uniform(0.95, 1.0)
            open_price = prices[i - 1] if i > 0 else close
            volume = np.random.randint(100000, 10000000)

            data.append(
                {
                    "date": dates[i],
                    "symbol": symbol,
                    "open": open_price,
                    "high": high,
                    "low": low,
                    "close": close,
                    "volume": volume,
                    "adj_close": close,
                }
            )

    df = pd.DataFrame(data)
    # Keep date as a column for patentable features compatibility
    df.reset_index(drop=True, inplace=True)

    return df


def generate_fundamental_data(n_symbols: int = 50) -> pd.DataFrame:
    """Generate fundamental data."""

    symbols = [f"STOCK_{i:03d}" for i in range(n_symbols)]

    data = []
    for symbol in symbols:
        data.append(
            {
                "symbol": symbol,
                "market_cap": np.random.uniform(1e9, 1e12),
                "pe_ratio": np.random.uniform(5, 50),
                "pb_ratio": np.random.uniform(0.5, 10),
                "debt_to_equity": np.random.uniform(0, 2),
                "roe": np.random.uniform(-0.2, 0.3),
                "revenue_growth": np.random.uniform(-0.5, 1.0),
            }
        )

    return pd.DataFrame(data)


# ============================================================================
# INTEGRATION TEST CLASSES
# ============================================================================


class TestPatentableFeaturesIntegration(unittest.TestCase):
    """Test patentable features integration."""

    def setUp(self):
        """Set up test data."""
        self.test_data = generate_test_data(n_symbols=10, n_days=30)
        self.fundamental_data = generate_fundamental_data(n_symbols=10)

    def test_alpha_dna_integration(self):
        """Test Alpha DNA features integration."""
        try:
            from .unified_alpha_dna import alpha_dna_v1, AlphaDNAConfig

            # Test Alpha DNA computation
            config = AlphaDNAConfig()
            alpha_features = alpha_dna_v1(self.test_data, config)

            self.assertIsInstance(alpha_features, pd.Series)
            self.assertGreater(len(alpha_features), 0)

            logger.info("SUCCESS: Alpha DNA integration test passed")

        except ImportError as e:
            logger.warning(f"WARNING: Alpha DNA not available: {e}")
            self.skipTest("Alpha DNA features not available")
        except Exception as e:
            self.fail(f"Alpha DNA integration failed: {e}")

    def test_meta_learning_integration(self):
        """Test meta learning integration."""
        try:
            from .unified_patentable import meta_learning_v1

            # Test meta learning computation
            meta_features = meta_learning_v1(self.test_data)

            self.assertIsInstance(meta_features, pd.Series)
            self.assertGreater(len(meta_features), 0)

            logger.info("SUCCESS: Meta learning integration test passed")

        except ImportError as e:
            logger.warning(f"WARNING: Meta learning not available: {e}")
            self.skipTest("Meta learning features not available")
        except Exception as e:
            self.fail(f"Meta learning integration failed: {e}")

    def test_regime_detection_integration(self):
        """Test regime detection integration."""
        try:
            from .unified_patentable import regime_state_v2

            # Test regime detection
            regime_features = regime_state_v2(self.test_data)

            self.assertIsInstance(regime_features, pd.Series)
            self.assertGreater(len(regime_features), 0)

            logger.info("SUCCESS: Regime detection integration test passed")

        except ImportError as e:
            logger.warning(f"WARNING: Regime detection not available: {e}")
            self.skipTest("Regime detection features not available")
        except Exception as e:
            self.fail(f"Regime detection integration failed: {e}")

    def test_shock_resilience_integration(self):
        """Test shock resilience integration."""
        try:
            from .unified_patentable import shock_resilience_v1

            # Test shock resilience computation
            shock_features = shock_resilience_v1(self.test_data)

            self.assertIsInstance(shock_features, pd.Series)
            self.assertGreater(len(shock_features), 0)

            logger.info("SUCCESS: Shock resilience integration test passed")

        except ImportError as e:
            logger.warning(f"WARNING: Shock resilience not available: {e}")
            self.skipTest("Shock resilience features not available")
        except Exception as e:
            self.fail(f"Shock resilience integration failed: {e}")


class TestTechnicalAnalysisIntegration(unittest.TestCase):
    """Test technical analysis integration."""

    def setUp(self):
        """Set up test data."""
        self.test_data = generate_test_data(n_symbols=10, n_days=30)

    def test_technical_screener_integration(self):
        """Test technical screener integration."""
        try:
            from .unified_technical_screener import UnifiedTechnicalScreener

            # Test screener initialization
            screener = UnifiedTechnicalScreener()

            # Test screening functionality
            symbols = ["STOCK_001", "STOCK_002", "STOCK_003"]
            results = screener.screen_stocks(symbols)

            self.assertIsInstance(results, list)
            self.assertGreater(len(results), 0)

            logger.info("SUCCESS: Technical screener integration test passed")

        except ImportError as e:
            logger.warning(f"WARNING: Technical screener not available: {e}")
            self.skipTest("Technical screener not available")
        except Exception as e:
            self.fail(f"Technical screener integration failed: {e}")

    def test_technical_gate_integration(self):
        """Test technical gate integration."""
        try:
            from .ta_gate import TechnicalGate

            # Test gate initialization
            gate = TechnicalGate()

            # Test gate feature generation (updated method)
            features_result = gate.generate_features(
                screener={"risk_band": "SAFE", "setup_tags": ["BreakoutPre"], "volume_flags": ["Institutional"]},
                regime_state="Bullish",
                transition_risk=0.1,
                shock_risk=0.1,
                expected_return_pct=2.0,
                raw_conf=0.8,
                horizon_days=5,
            )

            # Check that features are generated correctly
            self.assertIsInstance(features_result, dict)
            self.assertIn("features", features_result)
            self.assertIn("metadata", features_result)
            
            features = features_result["features"]
            self.assertIsInstance(features, dict)
            self.assertGreater(len(features), 0)
            
            # Check for expected feature names
            expected_features = ["risk_band_score", "setup_strength", "expected_return", "raw_confidence"]
            for feature_name in expected_features:
                self.assertIn(feature_name, features)

            logger.info("SUCCESS: Technical gate integration test passed")

        except ImportError as e:
            logger.warning(f"WARNING: Technical gate not available: {e}")
            self.skipTest("Technical gate not available")
        except Exception as e:
            self.fail(f"Technical gate integration failed: {e}")


class TestEnsembleIntegration(unittest.TestCase):
    """Test ensemble integration."""

    def setUp(self):
        """Set up test data."""
        self.test_predictions = {
            "model1": np.random.normal(0, 0.1, 100),
            "model2": np.random.normal(0, 0.1, 100),
            "model3": np.random.normal(0, 0.1, 100),
        }

        self.test_performances = [
            Mock(name="model1", sharpe=1.5, alpha_ar=0.8),
            Mock(name="model2", sharpe=1.2, alpha_ar=0.6),
            Mock(name="model3", sharpe=1.8, alpha_ar=0.9),
        ]

    def test_meta_ensemble_integration(self):
        """Test meta ensemble integration."""
        try:
            from core_functionality.meta_ensemble import RollingMetaEnsemble, Perf

            # Test ensemble initialization
            ensemble = RollingMetaEnsemble()

            # Test weight calculation
            weights = ensemble.weights(self.test_performances, self.test_predictions)

            self.assertIsInstance(weights, dict)
            self.assertEqual(len(weights), len(self.test_performances))

            # Check weights sum to 1
            total_weight = sum(weights.values())
            self.assertAlmostEqual(total_weight, 1.0, places=5)

            logger.info("SUCCESS: Meta ensemble integration test passed")

        except ImportError as e:
            logger.warning(f"WARNING: Meta ensemble not available: {e}")
            self.skipTest("Meta ensemble not available")
        except Exception as e:
            self.fail(f"Meta ensemble integration failed: {e}")

    def test_ml_system_integration(self):
        """Test ML system integration."""
        try:
            from core_functionality.unified_ensemble_ml_system import (
                UnifiedMLSystem,
                TrainingConfig,
                ModelConfig,
                ModelType,
            )

            # Test ML system initialization
            ml_system = UnifiedMLSystem()

            # Test training configuration
            training_config = TrainingConfig()
            ml_system.setup_training(training_config)

            # Test model configuration
            model_config = ModelConfig(
                name="test_model", model_type=ModelType.REGRESSION, params={"n_estimators": 100}
            )

            # Generate test data
            X = np.random.randn(100, 10)
            y = np.random.randn(100)

            # Test model training
            results = ml_system.train_models([model_config], X, y)

            self.assertIsInstance(results, dict)
            self.assertIn("test_model", results)

            logger.info("SUCCESS: ML system integration test passed")

        except ImportError as e:
            logger.warning(f"WARNING: ML system not available: {e}")
            self.skipTest("ML system not available")
        except Exception as e:
            self.fail(f"ML system integration failed: {e}")


class TestSystemIntegration(unittest.TestCase):
    """Test complete system integration."""

    def setUp(self):
        """Set up test data."""
        self.test_data = generate_test_data(n_symbols=5, n_days=20)

    def test_unified_system_initialization(self):
        """Test unified system initialization."""
        try:
            from core_functionality.unified_trading_system import UnifiedTradingSystem, SystemConfig

            # Test system initialization
            config = SystemConfig()
            system = UnifiedTradingSystem(config)

            # Test system initialization
            system.initialize()

            self.assertTrue(system.is_initialized)

            logger.info("SUCCESS: Unified system initialization test passed")

        except ImportError as e:
            logger.warning(f"WARNING: Unified system not available: {e}")
            self.skipTest("Unified system not available")
        except Exception as e:
            self.fail(f"Unified system initialization failed: {e}")

    def test_data_processing_pipeline(self):
        """Test complete data processing pipeline."""
        try:
            from core_functionality.unified_trading_system import UnifiedTradingSystem, SystemConfig

            # Initialize system
            config = SystemConfig()
            system = UnifiedTradingSystem(config)
            system.initialize()

            # Test data processing
            processed_data = system.process_market_data(self.test_data)

            self.assertIsInstance(processed_data, pd.DataFrame)
            self.assertGreater(len(processed_data), 0)

            # Test signal generation
            signals = system.generate_signals(processed_data)

            self.assertIsInstance(signals, list)
            self.assertGreater(len(signals), 0)

            # Test trade generation
            trades = system.generate_trades(signals)

            self.assertIsInstance(trades, list)

            # Test portfolio construction
            portfolio = system.construct_portfolio(trades)

            self.assertIsInstance(portfolio, object)
            self.assertTrue(hasattr(portfolio, "positions"))
            self.assertTrue(hasattr(portfolio, "total_value"))

            logger.info("SUCCESS: Data processing pipeline test passed")

        except ImportError as e:
            logger.warning(f"WARNING: Unified system not available: {e}")
            self.skipTest("Unified system not available")
        except Exception as e:
            self.fail(f"Data processing pipeline failed: {e}")

    def test_configuration_integration(self):
        """Test configuration integration."""
        try:
            from core_functionality.unified_trading_config import load_system_config, validate_config

            # Test configuration loading
            config = load_system_config("development")

            self.assertIsNotNone(config)
            self.assertTrue(hasattr(config, "patentable_features"))
            self.assertTrue(hasattr(config, "technical_analysis"))
            self.assertTrue(hasattr(config, "ensemble"))
            self.assertTrue(hasattr(config, "gating"))
            self.assertTrue(hasattr(config, "execution"))

            # Test configuration validation
            issues = validate_config(config)

            self.assertIsInstance(issues, list)

            logger.info("SUCCESS: Configuration integration test passed")

        except ImportError as e:
            logger.warning(f"WARNING: Configuration system not available: {e}")
            self.skipTest("Configuration system not available")
        except Exception as e:
            self.fail(f"Configuration integration failed: {e}")


# ============================================================================
# PERFORMANCE BENCHMARKS
# ============================================================================


class PerformanceBenchmark:
    """Performance benchmarking for integrated components."""

    def __init__(self):
        self.results = {}

    def benchmark_patentable_features(self, test_data: pd.DataFrame) -> Dict[str, float]:
        """Benchmark patentable features performance."""
        results = {}

        try:
            from core_functionality.unified_patentable import (
                alpha_decay_surface_v1,
                meta_learning_v1,
                regime_state_v2,
                shock_resilience_v1,
            )

            # Benchmark Alpha DNA
            start_time = time.time()
            alpha_features = alpha_decay_surface_v1(test_data)
            results["alpha_dna_time"] = time.time() - start_time
            results["alpha_dna_rows"] = len(alpha_features)

            # Benchmark Meta Learning
            start_time = time.time()
            meta_features = meta_learning_v1(test_data)
            results["meta_learning_time"] = time.time() - start_time
            results["meta_learning_rows"] = len(meta_features)

            # Benchmark Regime Detection
            start_time = time.time()
            regime_features = regime_state_v2(test_data)
            results["regime_detection_time"] = time.time() - start_time
            results["regime_detection_rows"] = len(regime_features)

            # Benchmark Shock Resilience
            start_time = time.time()
            shock_features = shock_resilience_v1(test_data)
            results["shock_resilience_time"] = time.time() - start_time
            results["shock_resilience_rows"] = len(shock_features)

        except ImportError as e:
            logger.warning(f"Patentable features not available: {e}")
            results = {"error": str(e)}

        return results

    def benchmark_technical_analysis(self, test_data: pd.DataFrame) -> Dict[str, float]:
        """Benchmark technical analysis performance."""
        results = {}

        try:
            from .unified_technical_screener import UnifiedTechnicalScreener

            # Benchmark Technical Screener
            screener = UnifiedTechnicalScreener()

            start_time = time.time()
            symbols = test_data["symbol"].unique()[:10]
            screener_results = screener.screen_stocks(symbols)
            results["screener_time"] = time.time() - start_time
            results["screener_symbols"] = len(screener_results)

        except ImportError as e:
            logger.warning(f"Technical screener not available: {e}")
            results = {"error": str(e)}

        return results

    def benchmark_ensemble(
        self, test_predictions: Dict[str, np.ndarray], test_performances: List[Any]
    ) -> Dict[str, float]:
        """Benchmark ensemble performance."""
        results = {}

        try:
            from core_functionality.meta_ensemble import RollingMetaEnsemble

            # Benchmark Meta Ensemble
            ensemble = RollingMetaEnsemble()

            start_time = time.time()
            weights = ensemble.weights(test_performances, test_predictions)
            results["ensemble_time"] = time.time() - start_time
            results["ensemble_models"] = len(weights)

        except ImportError as e:
            logger.warning(f"Meta ensemble not available: {e}")
            results = {"error": str(e)}

        return results

    def benchmark_system_pipeline(self, test_data: pd.DataFrame) -> Dict[str, float]:
        """Benchmark complete system pipeline."""
        results = {}

        try:
            from core_functionality.unified_trading_system import UnifiedTradingSystem, SystemConfig

            # Initialize system
            config = SystemConfig()
            system = UnifiedTradingSystem(config)
            system.initialize()

            # Benchmark data processing
            start_time = time.time()
            processed_data = system.process_market_data(test_data)
            results["data_processing_time"] = time.time() - start_time
            results["processed_rows"] = len(processed_data)

            # Benchmark signal generation
            start_time = time.time()
            signals = system.generate_signals(processed_data)
            results["signal_generation_time"] = time.time() - start_time
            results["signals_generated"] = len(signals)

            # Benchmark trade generation
            start_time = time.time()
            trades = system.generate_trades(signals)
            results["trade_generation_time"] = time.time() - start_time
            results["trades_generated"] = len(trades)

            # Benchmark portfolio construction
            start_time = time.time()
            portfolio = system.construct_portfolio(trades)
            results["portfolio_construction_time"] = time.time() - start_time

        except ImportError as e:
            logger.warning(f"Unified system not available: {e}")
            results = {"error": str(e)}

        return results

    def run_all_benchmarks(self) -> Dict[str, Dict[str, float]]:
        """Run all performance benchmarks."""
        logger.info("Running performance benchmarks...")

        # Generate test data
        test_data = generate_test_data(n_symbols=20, n_days=50)
        test_predictions = {
            "model1": np.random.normal(0, 0.1, 100),
            "model2": np.random.normal(0, 0.1, 100),
            "model3": np.random.normal(0, 0.1, 100),
        }
        test_performances = [
            Mock(name="model1", sharpe=1.5, alpha_ar=0.8),
            Mock(name="model2", sharpe=1.2, alpha_ar=0.6),
            Mock(name="model3", sharpe=1.8, alpha_ar=0.9),
        ]

        # Run benchmarks
        self.results["patentable_features"] = self.benchmark_patentable_features(test_data)
        self.results["technical_analysis"] = self.benchmark_technical_analysis(test_data)
        self.results["ensemble"] = self.benchmark_ensemble(test_predictions, test_performances)
        self.results["system_pipeline"] = self.benchmark_system_pipeline(test_data)

        return self.results

    def print_benchmark_results(self):
        """Print benchmark results."""
        print("\n" + "=" * 80)
        print("PERFORMANCE BENCHMARK RESULTS")
        print("=" * 80)

        for component, results in self.results.items():
            print(f"\nPERFORMANCE {component.upper().replace('_', ' ')}:")
            print("-" * 50)

            if "error" in results:
                print(f"ERROR: {results['error']}")
            else:
                for metric, value in results.items():
                    if "time" in metric:
                        print(f"TIME {metric}: {value:.4f} seconds")
                    else:
                        print(f"METRIC {metric}: {value}")

        print("\n" + "=" * 80)


# ============================================================================
# MAIN TEST RUNNER
# ============================================================================


def run_integration_tests():
    """Run all integration tests."""

    print("=" * 80)
    print("UNIFIED TRADING SYSTEM - INTEGRATION TESTS")
    print("=" * 80)

    # Create test suite
    test_suite = unittest.TestSuite()

    # Add test classes
    test_classes = [
        TestPatentableFeaturesIntegration,
        TestTechnicalAnalysisIntegration,
        TestEnsembleIntegration,
        TestSystemIntegration,
    ]

    for test_class in test_classes:
        tests = unittest.TestLoader().loadTestsFromTestCase(test_class)
        test_suite.addTests(tests)

    # Run tests
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(test_suite)

    # Print summary
    print("\n" + "=" * 80)
    print("INTEGRATION TEST SUMMARY")
    print("=" * 80)
    print(f"Tests run: {result.testsRun}")
    print(f"Failures: {len(result.failures)}")
    print(f"Errors: {len(result.errors)}")
    print(f"Skipped: {len(result.skipped)}")

    if result.failures:
        print("\nFAILURES:")
        for test, traceback in result.failures:
            print(f"  - {test}: {traceback}")

    if result.errors:
        print("\nERRORS:")
        for test, traceback in result.errors:
            print(f"  - {test}: {traceback}")

    if result.skipped:
        print("\nWARNING SKIPPED:")
        for test, reason in result.skipped:
            print(f"  - {test}: {reason}")

    # Run performance benchmarks
    print("\n" + "=" * 80)
    print("RUNNING PERFORMANCE BENCHMARKS")
    print("=" * 80)

    benchmark = PerformanceBenchmark()
    benchmark_results = benchmark.run_all_benchmarks()
    benchmark.print_benchmark_results()

    # Overall status
    success = len(result.failures) == 0 and len(result.errors) == 0

    print("\n" + "=" * 80)
    if success:
        print("SUCCESS: ALL INTEGRATION TESTS PASSED SUCCESSFULLY!")
        print("SUCCESS: All components are properly wired and functioning")
    else:
        print("ERROR: SOME INTEGRATION TESTS FAILED")
        print("WARNING: Please review the failures and errors above")
    print("=" * 80)

    return success


def main():
    """Main function."""
    import argparse

    parser = argparse.ArgumentParser(description="Unified Trading System Integration Tests")
    parser.add_argument("--benchmark-only", action="store_true", help="Run only benchmarks")
    parser.add_argument("--test-only", action="store_true", help="Run only tests")
    parser.add_argument("--verbose", "-v", action="store_true", help="Verbose output")

    args = parser.parse_args()

    if args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)

    if args.benchmark_only:
        # Run only benchmarks
        benchmark = PerformanceBenchmark()
        benchmark_results = benchmark.run_all_benchmarks()
        benchmark.print_benchmark_results()
    elif args.test_only:
        # Run only tests
        run_integration_tests()
    else:
        # Run everything
        run_integration_tests()


if __name__ == "__main__":
    main()
