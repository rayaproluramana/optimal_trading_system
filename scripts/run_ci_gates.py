"""
CI GATES - FAST + DECISIVE
Type & style checks, comprehensive tests, and production validation.
"""

import subprocess
import sys
import os
from pathlib import Path
import logging

logger = logging.getLogger(__name__)


def run_ci_gates():
    """Run all CI gates and return success status."""
    gates = [
        ("Type & Style", run_type_style_checks),
        ("Production Tests", run_production_tests),
        ("Object Dtype Guard", run_object_dtype_tests),
        ("Composite Bounds", run_composite_bounds_tests),
        ("Coverage Gate", run_coverage_tests),
        ("Join Integrity", run_join_integrity_tests),
    ]
    
    results = {}
    overall_success = True
    
    for gate_name, gate_func in gates:
        try:
            logger.info(f"Running {gate_name}...")
            success = gate_func()
            results[gate_name] = success
            if success:
                logger.info(f"✅ {gate_name} PASSED")
            else:
                logger.error(f"❌ {gate_name} FAILED")
                overall_success = False
        except Exception as e:
            logger.error(f"❌ {gate_name} ERROR: {e}")
            results[gate_name] = False
            overall_success = False
    
    return overall_success, results


def run_type_style_checks():
    """Run ruff, black, isort, and optional mypy checks."""
    try:
        # Check if tools are available
        tools = {
            "ruff": ["ruff", "check", "."],
            "black": ["black", "--check", "."],
            "isort": ["isort", "--check-only", "."],
        }
        
        # Optional mypy
        try:
            subprocess.run(["mypy", "--version"], capture_output=True, check=True)
            tools["mypy"] = ["mypy", "core_functionality/", "scripts/", "tests/"]
        except (subprocess.CalledProcessError, FileNotFoundError):
            logger.info("mypy not available, skipping type checking")
        
        for tool_name, cmd in tools.items():
            logger.info(f"Running {tool_name}...")
            result = subprocess.run(cmd, capture_output=True, text=True)
            if result.returncode != 0:
                logger.error(f"{tool_name} failed:")
                logger.error(result.stdout)
                logger.error(result.stderr)
                return False
        
        return True
    except Exception as e:
        logger.error(f"Type/style checks failed: {e}")
        return False


def run_production_tests():
    """Run the comprehensive production test suite."""
    try:
        # Run numeric blocks tests
        result = subprocess.run([
            sys.executable, "-m", "pytest", 
            "tests/test_numeric_blocks.py", 
            "-v", "--tb=short"
        ], capture_output=True, text=True)
        
        if result.returncode != 0:
            logger.error("Production tests failed:")
            logger.error(result.stdout)
            logger.error(result.stderr)
            return False
        
        return True
    except Exception as e:
        logger.error(f"Production tests failed: {e}")
        return False


def run_object_dtype_tests():
    """Test that no indicator columns are object dtype."""
    try:
        import pandas as pd
        import numpy as np
        from core_functionality.production_indicators import ProductionIndicators
        
        # Create test data
        np.random.seed(42)
        test_data = pd.DataFrame({
            'symbol': ['TEST'] * 100,
            'date': pd.date_range('2024-01-01', periods=100),
            'open': np.random.uniform(90, 110, 100),
            'high': np.random.uniform(100, 120, 100),
            'low': np.random.uniform(80, 100, 100),
            'close': np.random.uniform(90, 110, 100),
            'volume': np.random.randint(1000, 10000, 100)
        })
        
        # Calculate indicators
        config = {"features": {"bundle": "institutional"}}
        indicators = ProductionIndicators(config)
        result = indicators._calculate_symbol_indicators(test_data)
        
        # Check feature contract
        feature_contract = indicators.get_feature_contract()
        
        # Assert all contracted features are float64
        for feature in feature_contract:
            if feature in result.columns:
                dtype = str(result[feature].dtype)
                if dtype == "object":
                    logger.error(f"Feature {feature} has object dtype: {dtype}")
                    return False
                if not pd.api.types.is_numeric_dtype(result[feature]):
                    logger.error(f"Feature {feature} is not numeric: {dtype}")
                    return False
        
        return True
    except Exception as e:
        logger.error(f"Object dtype tests failed: {e}")
        return False


def run_composite_bounds_tests():
    """Test composite signal bounds (0.2 ≤ std ≤ 2.0 after rescale)."""
    try:
        import pandas as pd
        import numpy as np
        from core_functionality.clean_technical_screener import CleanTechnicalScreener
        
        # Create test data
        np.random.seed(42)
        test_data = pd.DataFrame({
            'symbol': ['TEST'] * 200,
            'date': pd.date_range('2024-01-01', periods=200),
            'open': np.random.uniform(90, 110, 200),
            'high': np.random.uniform(100, 120, 200),
            'low': np.random.uniform(80, 100, 200),
            'close': np.random.uniform(90, 110, 200),
            'volume': np.random.randint(1000, 10000, 200)
        })
        
        # Calculate composite
        screener = CleanTechnicalScreener()
        result = screener.compute_raw_indicators(test_data)
        
        if 'ta_composite' in result.columns:
            std = result['ta_composite'].std()
            if not (0.2 <= std <= 2.0):
                logger.error(f"Composite std out of bounds: {std:.3f} (expected 0.2-2.0)")
                return False
        
        return True
    except Exception as e:
        logger.error(f"Composite bounds tests failed: {e}")
        return False


def run_coverage_tests():
    """Test coverage gate (≥95% non-null)."""
    try:
        import pandas as pd
        import numpy as np
        from core_functionality.clean_technical_screener import CleanTechnicalScreener
        
        # Create test data
        np.random.seed(42)
        test_data = pd.DataFrame({
            'symbol': ['TEST'] * 200,
            'date': pd.date_range('2024-01-01', periods=200),
            'open': np.random.uniform(90, 110, 200),
            'high': np.random.uniform(100, 120, 200),
            'low': np.random.uniform(80, 100, 200),
            'close': np.random.uniform(90, 110, 200),
            'volume': np.random.randint(1000, 10000, 200)
        })
        
        # Calculate indicators
        screener = CleanTechnicalScreener()
        result = screener.compute_raw_indicators(test_data)
        
        if 'ta_composite' in result.columns:
            coverage = result['ta_composite'].notna().mean()
            if coverage < 0.95:
                logger.error(f"Coverage too low: {coverage:.3f} (expected ≥0.95)")
                return False
        
        return True
    except Exception as e:
        logger.error(f"Coverage tests failed: {e}")
        return False


def run_join_integrity_tests():
    """Test signals↔returns overlap integrity."""
    try:
        import pandas as pd
        import numpy as np
        from core_functionality.ta_only_backtest import TAOnlyBacktest
        
        # Create test data
        np.random.seed(42)
        test_data = pd.DataFrame({
            'symbol': ['TEST'] * 200,
            'date': pd.date_range('2024-01-01', periods=200),
            'open': np.random.uniform(90, 110, 200),
            'high': np.random.uniform(100, 120, 200),
            'low': np.random.uniform(80, 100, 200),
            'close': np.random.uniform(90, 110, 200),
            'volume': np.random.randint(1000, 10000, 200)
        })
        
        # Test backtest with minimal config
        config = {
            "selection": {"mode": "dual_sided_topk", "top_k_per_side": 2},
            "filter": {"floor": "none"},
            "alpha": {"source": "ta_composite"},
            "returns": {"source": "from_prices", "forward_h": 1},
            "risk": {"allow_zero_exposure": False}
        }
        
        backtest = TAOnlyBacktest(config=config)
        
        # This should not fail with overlap issues
        try:
            result = backtest.run_ta_backtest()
            if result.get("status") == "failed":
                logger.error(f"Backtest failed: {result.get('reason')}")
                return False
        except Exception as e:
            logger.error(f"Backtest exception: {e}")
            return False
        
        return True
    except Exception as e:
        logger.error(f"Join integrity tests failed: {e}")
        return False


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    success, results = run_ci_gates()
    
    print("\n" + "="*50)
    print("CI GATES SUMMARY")
    print("="*50)
    for gate_name, gate_success in results.items():
        status = "✅ PASSED" if gate_success else "❌ FAILED"
        print(f"{gate_name}: {status}")
    
    print(f"\nOverall: {'✅ ALL GATES PASSED' if success else '❌ SOME GATES FAILED'}")
    sys.exit(0 if success else 1)



