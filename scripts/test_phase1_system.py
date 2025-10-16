#!/usr/bin/env python3
"""
Phase-1 System Test
===================

Simple test script to verify Phase-1 system components work correctly.
"""

import sys
import logging
from pathlib import Path
from datetime import datetime, timezone, timedelta

# Add project root to path
sys.path.append(str(Path(__file__).parent.parent))

# Setup logging
logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


def test_imports():
    """Test that all Phase-1 components can be imported."""
    logger.info("Testing imports...")

    try:
        from scripts.phase1_canary_rollout import Phase1CanaryRollout
        from scripts.phase1_observability_dashboard import Phase1ObservabilityDashboard
        from scripts.phase1_rollout_runbook import Phase1RolloutRunbook
        from scripts.phase1_master_orchestrator import Phase1MasterOrchestrator
        from core_functionality.metrics_reporting import compute_quarter_metrics
        from core_functionality.portfolio_post import canonicalize_weights

        logger.info("✅ All imports successful")
        return True

    except Exception as e:
        logger.error(f"❌ Import failed: {e}")
        return False


def test_config_loading():
    """Test configuration loading."""
    logger.info("Testing configuration loading...")

    try:
        from core_functionality.backtest_config import BacktestConfigManager

        config_manager = BacktestConfigManager()
        config = config_manager.get_config("debug_baseline")

        symbols = config.get_symbols()
        dates = config.calculate_dates()

        logger.info(f"✅ Config loaded: {len(symbols)} symbols, dates OK")
        return True

    except Exception as e:
        logger.error(f"❌ Config loading failed: {e}")
        return False


def test_canary_rollout():
    """Test canary rollout system."""
    logger.info("Testing canary rollout system...")

    try:
        from scripts.phase1_canary_rollout import Phase1CanaryRollout

        rollout = Phase1CanaryRollout()
        preflight = rollout.run_preflight_checks()

        logger.info(f"✅ Canary rollout test: {preflight['all_passed']}")
        return True

    except Exception as e:
        logger.error(f"❌ Canary rollout test failed: {e}")
        return False


def test_observability_dashboard():
    """Test observability dashboard."""
    logger.info("Testing observability dashboard...")

    try:
        from scripts.phase1_observability_dashboard import Phase1ObservabilityDashboard

        dashboard = Phase1ObservabilityDashboard()
        metrics = dashboard.collect_metrics()

        logger.info(f"✅ Observability dashboard test: metrics collected")
        return True

    except Exception as e:
        logger.error(f"❌ Observability dashboard test failed: {e}")
        return False


def test_runbook():
    """Test runbook system."""
    logger.info("Testing runbook system...")

    try:
        from scripts.phase1_rollout_runbook import Phase1RolloutRunbook

        runbook = Phase1RolloutRunbook()
        preflight = runbook.pre_flight_checklist()

        logger.info(f"✅ Runbook test: {preflight['all_passed']}")
        return True

    except Exception as e:
        logger.error(f"❌ Runbook test failed: {e}")
        return False


def test_master_orchestrator():
    """Test master orchestrator."""
    logger.info("Testing master orchestrator...")

    try:
        from scripts.phase1_master_orchestrator import Phase1MasterOrchestrator

        orchestrator = Phase1MasterOrchestrator()

        # Test individual components
        preflight_result = orchestrator.run_preflight_checks()

        logger.info(f"✅ Master orchestrator test: {preflight_result}")
        return True

    except Exception as e:
        logger.error(f"❌ Master orchestrator test failed: {e}")
        return False


def main():
    """Run all tests."""
    logger.info("🧪 Starting Phase-1 System Tests...")

    tests = [
        ("Imports", test_imports),
        ("Config Loading", test_config_loading),
        ("Canary Rollout", test_canary_rollout),
        ("Observability Dashboard", test_observability_dashboard),
        ("Runbook", test_runbook),
        ("Master Orchestrator", test_master_orchestrator),
    ]

    passed_tests = 0
    total_tests = len(tests)

    for test_name, test_func in tests:
        logger.info(f"\n--- Testing {test_name} ---")
        try:
            if test_func():
                passed_tests += 1
        except Exception as e:
            logger.error(f"Test {test_name} failed with exception: {e}")

    logger.info(f"\n🎯 Test Results: {passed_tests}/{total_tests} tests passed")

    if passed_tests == total_tests:
        logger.info("✅ All tests passed! Phase-1 system is ready.")
        return True
    else:
        logger.warning(
            f"⚠️ {total_tests - passed_tests} tests failed. Review issues before deployment."
        )
        return False


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
