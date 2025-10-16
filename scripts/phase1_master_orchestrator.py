#!/usr/bin/env python3
"""
Phase-1 Master Orchestrator
===========================

Master script that orchestrates all Phase-1 canary rollout components:
- Pre-flight checks
- Daily operations
- Observability dashboard
- Discipline audit
- Rollout management
- Incident response
"""

import sys
import logging
import argparse
from pathlib import Path
from datetime import datetime, timezone, timedelta
from typing import Dict, Any, List, Optional
import json
import subprocess
import os

# Add project root to path
sys.path.append(str(Path(__file__).parent.parent))

from core_functionality.backtest_config import BacktestConfigManager

# Setup logging
logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


class Phase1MasterOrchestrator:
    """Master orchestrator for Phase-1 canary rollout."""

    def __init__(self):
        self.config_manager = BacktestConfigManager()
        self.config = self.config_manager.get_config("debug_baseline")
        self.orchestration_status = "initialized"
        self.execution_log = []
        self.results = {}

    def run_preflight_checks(self) -> bool:
        """Run comprehensive pre-flight checks."""
        logger.info("🚀 Running Phase-1 Pre-flight Checks...")

        try:
            # Import and run canary rollout pre-flight
            from scripts.phase1_canary_rollout import Phase1CanaryRollout

            rollout = Phase1CanaryRollout()
            preflight_result = rollout.run_preflight_checks()

            self.results["preflight"] = preflight_result

            if preflight_result["all_passed"]:
                logger.info("✅ Pre-flight checks PASSED")
                return True
            else:
                logger.error("❌ Pre-flight checks FAILED")
                return False

        except Exception as e:
            logger.error(f"Pre-flight checks failed: {e}")
            self.results["preflight"] = {"error": str(e), "all_passed": False}
            return False

    def run_discipline_audit(self) -> bool:
        """Run discipline audit."""
        logger.info("🔍 Running Discipline Audit...")

        try:
            # Import and run discipline audit
            from scripts.discipline_audit import run_discipline_audit

            # Run audit for recent period
            start_date = datetime.now(timezone.utc) - timedelta(days=7)
            end_date = datetime.now(timezone.utc)

            audit_result = run_discipline_audit(
                "Recent Period", start_date.isoformat(), end_date.isoformat()
            )

            self.results["discipline_audit"] = audit_result

            if audit_result.get("overall_pass", False):
                logger.info("✅ Discipline audit PASSED")
                return True
            else:
                logger.warning("⚠️ Discipline audit FAILED")
                return False

        except Exception as e:
            logger.error(f"Discipline audit failed: {e}")
            self.results["discipline_audit"] = {"error": str(e), "overall_pass": False}
            return False

    def run_observability_dashboard(self) -> bool:
        """Run observability dashboard."""
        logger.info("📊 Running Observability Dashboard...")

        try:
            # Import and run observability dashboard
            from scripts.phase1_observability_dashboard import Phase1ObservabilityDashboard

            dashboard = Phase1ObservabilityDashboard()
            metrics = dashboard.collect_metrics()
            alerts = dashboard.check_alerts(metrics)

            self.results["observability"] = {
                "metrics": metrics.__dict__,
                "alerts": alerts,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }

            # Check for critical alerts
            critical_alerts = [alert for alert in alerts if alert.get("severity") == "critical"]

            if not critical_alerts:
                logger.info("✅ Observability dashboard OK - No critical alerts")
                return True
            else:
                logger.warning(
                    f"⚠️ Observability dashboard - {len(critical_alerts)} critical alerts"
                )
                return False

        except Exception as e:
            logger.error(f"Observability dashboard failed: {e}")
            self.results["observability"] = {"error": str(e)}
            return False

    def run_canary_rollout(self) -> bool:
        """Run canary rollout system."""
        logger.info("🎯 Running Canary Rollout System...")

        try:
            # Import and run canary rollout
            from scripts.phase1_canary_rollout import Phase1CanaryRollout

            rollout = Phase1CanaryRollout()

            # Run daily gates
            symbols = rollout.config.get_symbols()[:10]
            start_date = datetime.now(timezone.utc) - timedelta(days=7)
            end_date = datetime.now(timezone.utc)

            from core_functionality.ta_only_backtest import create_ta_backtest

            ta_system = create_ta_backtest(
                symbols,
                start_date,
                end_date,
                max_positions=5,
                max_weight=0.2,
                ensure_historical_data=False,
            )

            results = ta_system.run_ta_backtest()
            portfolio_df = results.get("portfolio", pd.DataFrame())

            if portfolio_df.empty:
                logger.error("No portfolio data for canary rollout")
                return False

            returns_df = portfolio_df[["symbol", "date", "ret_fwd"]].copy()
            gate_result = rollout.run_daily_gates(portfolio_df, returns_df)

            # Check kill-switch
            kill_switch_triggered = rollout.check_kill_switch(portfolio_df, returns_df)

            self.results["canary_rollout"] = {
                "gate_result": gate_result,
                "kill_switch_triggered": kill_switch_triggered,
                "rollout_status": rollout.get_rollout_status(),
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }

            if kill_switch_triggered:
                logger.error("🚨 Kill-switch triggered!")
                return False

            if gate_result["all_passed"]:
                logger.info("✅ Canary rollout gates PASSED")
                return True
            else:
                logger.warning("⚠️ Canary rollout gates FAILED")
                return False

        except Exception as e:
            logger.error(f"Canary rollout failed: {e}")
            self.results["canary_rollout"] = {"error": str(e)}
            return False

    def run_quarterly_backtests(self) -> bool:
        """Run quarterly backtests."""
        logger.info("📈 Running Quarterly Backtests...")

        try:
            # Import and run quarterly backtests
            from scripts.run_quarterly_backtests import run_quarterly_backtest

            # Run backtest for recent quarter
            start_date = datetime.now(timezone.utc) - timedelta(days=30)
            end_date = datetime.now(timezone.utc)

            result = run_quarterly_backtest(
                "Recent Period", start_date.isoformat(), end_date.isoformat()
            )

            self.results["quarterly_backtests"] = result

            if result.get("success", False):
                logger.info("✅ Quarterly backtests PASSED")
                return True
            else:
                logger.warning("⚠️ Quarterly backtests FAILED")
                return False

        except Exception as e:
            logger.error(f"Quarterly backtests failed: {e}")
            self.results["quarterly_backtests"] = {"error": str(e), "success": False}
            return False

    def run_runbook_validation(self) -> bool:
        """Run runbook validation."""
        logger.info("📖 Running Runbook Validation...")

        try:
            # Import and run runbook
            from scripts.phase1_rollout_runbook import Phase1RolloutRunbook

            runbook = Phase1RolloutRunbook()
            preflight = runbook.pre_flight_checklist()
            daily_ops = runbook.daily_operations_checklist()

            self.results["runbook_validation"] = {
                "preflight": preflight,
                "daily_operations": daily_ops,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }

            if preflight["all_passed"] and daily_ops["all_passed"]:
                logger.info("✅ Runbook validation PASSED")
                return True
            else:
                logger.warning("⚠️ Runbook validation FAILED")
                return False

        except Exception as e:
            logger.error(f"Runbook validation failed: {e}")
            self.results["runbook_validation"] = {"error": str(e)}
            return False

    def run_full_orchestration(self) -> Dict[str, Any]:
        """Run full orchestration of all Phase-1 components."""
        logger.info("🎭 Starting Full Phase-1 Orchestration...")

        orchestration_results = {
            "start_time": datetime.now(timezone.utc).isoformat(),
            "components": {},
            "overall_status": "running",
        }

        # Run all components
        components = [
            ("preflight_checks", self.run_preflight_checks),
            ("discipline_audit", self.run_discipline_audit),
            ("observability_dashboard", self.run_observability_dashboard),
            ("canary_rollout", self.run_canary_rollout),
            ("quarterly_backtests", self.run_quarterly_backtests),
            ("runbook_validation", self.run_runbook_validation),
        ]

        passed_components = 0
        total_components = len(components)

        for component_name, component_func in components:
            logger.info(f"Running {component_name}...")
            try:
                result = component_func()
                orchestration_results["components"][component_name] = {
                    "status": "passed" if result else "failed",
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                }
                if result:
                    passed_components += 1
            except Exception as e:
                logger.error(f"Component {component_name} failed: {e}")
                orchestration_results["components"][component_name] = {
                    "status": "error",
                    "error": str(e),
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                }

        # Determine overall status
        if passed_components == total_components:
            orchestration_results["overall_status"] = "success"
            logger.info("🎉 All Phase-1 components PASSED!")
        elif passed_components >= total_components * 0.8:  # 80% pass rate
            orchestration_results["overall_status"] = "partial_success"
            logger.warning("⚠️ Phase-1 components PARTIALLY PASSED")
        else:
            orchestration_results["overall_status"] = "failed"
            logger.error("❌ Phase-1 components FAILED")

        orchestration_results["end_time"] = datetime.now(timezone.utc).isoformat()
        orchestration_results["passed_components"] = passed_components
        orchestration_results["total_components"] = total_components
        orchestration_results["pass_rate"] = passed_components / total_components

        self.results["orchestration"] = orchestration_results
        return orchestration_results

    def generate_execution_report(self) -> str:
        """Generate comprehensive execution report."""
        report = []
        report.append("=" * 80)
        report.append("PHASE-1 MASTER ORCHESTRATION REPORT")
        report.append("=" * 80)

        if "orchestration" in self.results:
            orchestration = self.results["orchestration"]
            report.append(f"\nEXECUTION SUMMARY:")
            report.append(f"  Start Time: {orchestration['start_time']}")
            report.append(f"  End Time: {orchestration['end_time']}")
            report.append(f"  Overall Status: {orchestration['overall_status'].upper()}")
            report.append(f"  Pass Rate: {orchestration['pass_rate']:.1%}")
            report.append(
                f"  Components Passed: {orchestration['passed_components']}/{orchestration['total_components']}"
            )

            report.append(f"\nCOMPONENT STATUS:")
            for component_name, component_result in orchestration["components"].items():
                status_icon = "✅" if component_result["status"] == "passed" else "❌"
                report.append(f"  {status_icon} {component_name}: {component_result['status']}")

        # Detailed results
        report.append(f"\nDETAILED RESULTS:")
        for result_name, result_data in self.results.items():
            if result_name != "orchestration":
                report.append(f"\n{result_name.upper()}:")
                if isinstance(result_data, dict):
                    for key, value in result_data.items():
                        if isinstance(value, (str, int, float, bool)):
                            report.append(f"  {key}: {value}")
                        elif isinstance(value, dict) and len(str(value)) < 100:
                            report.append(f"  {key}: {value}")

        # Recommendations
        report.append(f"\nRECOMMENDATIONS:")
        if "orchestration" in self.results:
            orchestration = self.results["orchestration"]
            if orchestration["overall_status"] == "success":
                report.append("  ✅ System ready for Phase-1 deployment")
                report.append("  ✅ Proceed with shadow phase (0% capital)")
                report.append("  ✅ Monitor all safety gates closely")
            elif orchestration["overall_status"] == "partial_success":
                report.append("  ⚠️ Address failed components before deployment")
                report.append("  ⚠️ Consider running individual component tests")
                report.append("  ⚠️ Review and fix identified issues")
            else:
                report.append("  ❌ System not ready for deployment")
                report.append("  ❌ Fix all critical issues before proceeding")
                report.append("  ❌ Re-run orchestration after fixes")

        report.append("\n" + "=" * 80)
        return "\n".join(report)

    def export_results(self, output_path: str) -> bool:
        """Export orchestration results to JSON."""
        try:
            export_data = {
                "export_timestamp": datetime.now(timezone.utc).isoformat(),
                "orchestration_status": self.orchestration_status,
                "results": self.results,
                "execution_log": self.execution_log,
            }

            with open(output_path, "w") as f:
                json.dump(export_data, f, indent=2)

            logger.info(f"Results exported to {output_path}")
            return True

        except Exception as e:
            logger.error(f"Failed to export results: {e}")
            return False


def main():
    """Main entry point for Phase-1 master orchestrator."""
    parser = argparse.ArgumentParser(description="Phase-1 Master Orchestrator")
    parser.add_argument(
        "--component",
        choices=[
            "preflight",
            "discipline",
            "observability",
            "canary",
            "quarterly",
            "runbook",
            "all",
        ],
        default="all",
        help="Component to run (default: all)",
    )
    parser.add_argument(
        "--output-dir", default="results", help="Output directory for results (default: results)"
    )
    parser.add_argument("--verbose", action="store_true", help="Enable verbose logging")

    args = parser.parse_args()

    if args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)

    logger.info("🎭 Starting Phase-1 Master Orchestrator...")

    orchestrator = Phase1MasterOrchestrator()

    # Create output directory
    output_dir = Path(args.output_dir)
    output_dir.mkdir(exist_ok=True)

    # Run specified component(s)
    if args.component == "all":
        orchestration_results = orchestrator.run_full_orchestration()
    else:
        # Run individual component
        component_map = {
            "preflight": orchestrator.run_preflight_checks,
            "discipline": orchestrator.run_discipline_audit,
            "observability": orchestrator.run_observability_dashboard,
            "canary": orchestrator.run_canary_rollout,
            "quarterly": orchestrator.run_quarterly_backtests,
            "runbook": orchestrator.run_runbook_validation,
        }

        if args.component in component_map:
            component_func = component_map[args.component]
            result = component_func()
            logger.info(f"Component {args.component}: {'PASSED' if result else 'FAILED'}")
        else:
            logger.error(f"Unknown component: {args.component}")
            return False

    # Generate and display report
    report = orchestrator.generate_execution_report()
    logger.info(f"\n{report}")

    # Export results
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    results_file = output_dir / f"phase1_orchestration_{timestamp}.json"
    orchestrator.export_results(str(results_file))

    logger.info("🎯 Phase-1 master orchestration completed!")


if __name__ == "__main__":
    main()
