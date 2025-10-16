#!/usr/bin/env python3
"""
Comprehensive Gate Health Check Script.

This script integrates the Gate Doctor, Auto-Remediation, and Monitoring systems
to provide a complete gate health check and remediation workflow.
"""

import json
import logging
import sys
import argparse
from pathlib import Path
from typing import Dict, List, Any, Optional
import yaml
import pandas as pd

# Add the project root to the Python path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from scripts.ops.gate_doctor import GateDoctor
from scripts.ops.auto_remediation import AutoRemediationEngine
from scripts.ops.gate_monitor import GateMonitor

logger = logging.getLogger(__name__)


class GateHealthChecker:
    """Comprehensive gate health checking and remediation system."""

    def __init__(self, config_path: str, workspace_root: str = "."):
        self.config_path = config_path
        self.workspace_root = Path(workspace_root)
        self.config = self._load_config()

        # Initialize subsystems
        self.gate_doctor = GateDoctor(self.config)
        self.remediation_engine = AutoRemediationEngine(config_path, workspace_root)
        self.monitor = GateMonitor(config_path, workspace_root)

    def _load_config(self) -> Dict[str, Any]:
        """Load the configuration file."""
        with open(self.config_path, "r") as f:
            return yaml.safe_load(f)

    def run_complete_health_check(
        self, report_path: str, auto_remediate: bool = True
    ) -> Dict[str, Any]:
        """Run a complete gate health check with optional auto-remediation."""
        logger.info("Starting comprehensive gate health check")

        results = {
            "timestamp": pd.Timestamp.now().isoformat(),
            "report_path": report_path,
            "auto_remediation_enabled": auto_remediate,
            "phases": {},
        }

        # Phase 1: Load and analyze report
        logger.info("Phase 1: Loading and analyzing report")
        try:
            with open(report_path, "r") as f:
                report = json.load(f)
            results["phases"]["report_analysis"] = {
                "success": True,
                "report_loaded": True,
                "overall_pass": report.get("gates", {}).get("overall_pass", False),
            }
        except Exception as e:
            logger.error(f"Failed to load report: {e}")
            results["phases"]["report_analysis"] = {"success": False, "error": str(e)}
            return results

        # Phase 2: Gate Doctor diagnosis
        logger.info("Phase 2: Running Gate Doctor diagnosis")
        try:
            remediation_plans = self.gate_doctor.diagnose_gates(report)
            remediation_report = self.gate_doctor.generate_remediation_report(remediation_plans)

            results["phases"]["gate_doctor"] = {
                "success": True,
                "plans_generated": len(remediation_plans),
                "remediation_report": remediation_report,
            }
        except Exception as e:
            logger.error(f"Gate Doctor diagnosis failed: {e}")
            results["phases"]["gate_doctor"] = {"success": False, "error": str(e)}
            return results

        # Phase 3: Auto-remediation (if enabled and needed)
        if auto_remediate and remediation_plans:
            logger.info("Phase 3: Running auto-remediation")
            try:
                remediation_results = self.remediation_engine.run_remediation_cycle(
                    remediation_report
                )

                results["phases"]["auto_remediation"] = {
                    "success": True,
                    "plans_processed": remediation_results["plans_processed"],
                    "plans_successful": remediation_results["plans_successful"],
                    "plans_failed": remediation_results["plans_failed"],
                    "results": remediation_results,
                }

                # If remediation was successful, re-run the health check
                if remediation_results["plans_successful"] > 0:
                    logger.info("Re-running health check after remediation")
                    # This would trigger a new backtest run in a real system
                    results["phases"]["post_remediation_check"] = {
                        "success": True,
                        "message": "Remediation applied, re-run backtest to verify fixes",
                    }

            except Exception as e:
                logger.error(f"Auto-remediation failed: {e}")
                results["phases"]["auto_remediation"] = {"success": False, "error": str(e)}
        else:
            results["phases"]["auto_remediation"] = {
                "success": True,
                "skipped": True,
                "reason": "No remediation needed"
                if not remediation_plans
                else "Auto-remediation disabled",
            }

        # Phase 4: Monitoring and alerting
        logger.info("Phase 4: Running monitoring and alerting")
        try:
            monitoring_results = self.monitor.run_monitoring_cycle(report_path)

            results["phases"]["monitoring"] = {
                "success": True,
                "alerts_sent": monitoring_results["alerts_sent"],
                "total_alerts": monitoring_results["total_alerts"],
                "results": monitoring_results,
            }
        except Exception as e:
            logger.error(f"Monitoring failed: {e}")
            results["phases"]["monitoring"] = {"success": False, "error": str(e)}

        # Phase 5: Generate summary and recommendations
        logger.info("Phase 5: Generating summary and recommendations")
        try:
            summary = self._generate_health_summary(results)
            results["summary"] = summary

            # Determine overall success
            results["overall_success"] = all(
                phase.get("success", False) for phase in results["phases"].values()
            )

        except Exception as e:
            logger.error(f"Summary generation failed: {e}")
            results["summary"] = {"error": str(e)}
            results["overall_success"] = False

        logger.info(
            f"Gate health check complete: {'SUCCESS' if results['overall_success'] else 'FAILED'}"
        )

        return results

    def _generate_health_summary(self, results: Dict[str, Any]) -> Dict[str, Any]:
        """Generate a comprehensive health summary."""
        summary = {
            "overall_status": "unknown",
            "critical_issues": [],
            "warnings": [],
            "recommendations": [],
            "next_steps": [],
        }

        # Analyze Gate Doctor results
        gate_doctor_phase = results["phases"].get("gate_doctor", {})
        if gate_doctor_phase.get("success"):
            remediation_report = gate_doctor_phase.get("remediation_report", {})

            if remediation_report.get("status") == "healthy":
                summary["overall_status"] = "healthy"
            elif remediation_report.get("status") == "critical":
                summary["overall_status"] = "critical"
                summary["critical_issues"].append("Critical gate failures detected")
            elif remediation_report.get("status") == "degraded":
                summary["overall_status"] = "degraded"
                summary["warnings"].append("Some gates failing, system degraded")

            # Add specific issues
            for plan in remediation_report.get("plans", []):
                if plan["severity"] == "P0":
                    summary["critical_issues"].append(f"{plan['gate_name']}: {plan['root_cause']}")
                elif plan["severity"] == "P1":
                    summary["warnings"].append(f"{plan['gate_name']}: {plan['root_cause']}")

            # Add recommendations
            summary["recommendations"].extend(remediation_report.get("recommendations", []))

        # Analyze auto-remediation results
        remediation_phase = results["phases"].get("auto_remediation", {})
        if remediation_phase.get("success") and not remediation_phase.get("skipped"):
            plans_processed = remediation_phase.get("plans_processed", 0)
            plans_successful = remediation_phase.get("plans_successful", 0)

            if plans_successful > 0:
                summary["next_steps"].append(
                    f"Auto-remediation applied to {plans_successful}/{plans_processed} issues"
                )
                summary["next_steps"].append("Re-run backtest to verify fixes")

            if plans_processed > plans_successful:
                summary["warnings"].append(
                    f"{plans_processed - plans_successful} issues require manual intervention"
                )

        # Analyze monitoring results
        monitoring_phase = results["phases"].get("monitoring", {})
        if monitoring_phase.get("success"):
            alerts_sent = monitoring_phase.get("alerts_sent", 0)
            if alerts_sent > 0:
                summary["next_steps"].append(f"{alerts_sent} alerts sent to operations team")

        # Default recommendations if no specific issues found
        if not summary["recommendations"]:
            if summary["overall_status"] == "healthy":
                summary["recommendations"].append("Continue monitoring gate health")
            else:
                summary["recommendations"].append("Review failed gates and apply appropriate fixes")

        return summary

    def generate_health_report(self, results: Dict[str, Any], output_path: str) -> None:
        """Generate a comprehensive health report."""
        report_content = {
            "gate_health_report": {
                "timestamp": results["timestamp"],
                "report_path": results["report_path"],
                "overall_success": results["overall_success"],
                "summary": results.get("summary", {}),
                "phases": results["phases"],
            }
        }

        with open(output_path, "w") as f:
            json.dump(report_content, f, indent=2)

        logger.info(f"Health report saved to {output_path}")

    def print_health_summary(self, results: Dict[str, Any]) -> None:
        """Print a human-readable health summary."""
        summary = results.get("summary", {})

        print("\n" + "=" * 60)
        print("GATE HEALTH CHECK SUMMARY")
        print("=" * 60)

        print(f"Overall Status: {summary.get('overall_status', 'unknown').upper()}")
        print(f"Overall Success: {'YES' if results.get('overall_success') else 'NO'}")
        print(f"Timestamp: {results['timestamp']}")

        if summary.get("critical_issues"):
            print(f"\nCRITICAL ISSUES ({len(summary['critical_issues'])}):")
            for issue in summary["critical_issues"]:
                print(f"  • {issue}")

        if summary.get("warnings"):
            print(f"\nWARNINGS ({len(summary['warnings'])}):")
            for warning in summary["warnings"]:
                print(f"  • {warning}")

        if summary.get("recommendations"):
            print(f"\nRECOMMENDATIONS ({len(summary['recommendations'])}):")
            for rec in summary["recommendations"]:
                print(f"  • {rec}")

        if summary.get("next_steps"):
            print(f"\nNEXT STEPS ({len(summary['next_steps'])}):")
            for step in summary["next_steps"]:
                print(f"  • {step}")

        print("\n" + "=" * 60)


def main():
    """CLI entry point for comprehensive gate health checking."""
    parser = argparse.ArgumentParser(description="Comprehensive Gate Health Check")
    parser.add_argument("--report", required=True, help="Path to report.json")
    parser.add_argument("--config", required=True, help="Path to config.yaml")
    parser.add_argument("--workspace-root", default=".", help="Workspace root directory")
    parser.add_argument("--no-auto-remediate", action="store_true", help="Disable auto-remediation")
    parser.add_argument("--output", help="Path to output health report")
    parser.add_argument("--verbose", action="store_true", help="Enable verbose logging")

    args = parser.parse_args()

    # Configure logging
    log_level = logging.DEBUG if args.verbose else logging.INFO
    logging.basicConfig(
        level=log_level, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    )

    # Initialize health checker
    health_checker = GateHealthChecker(args.config, args.workspace_root)

    # Run comprehensive health check
    auto_remediate = not args.no_auto_remediate
    results = health_checker.run_complete_health_check(args.report, auto_remediate)

    # Print summary
    health_checker.print_health_summary(results)

    # Save report if requested
    if args.output:
        health_checker.generate_health_report(results, args.output)

    # Exit with appropriate code
    sys.exit(0 if results.get("overall_success") else 1)


if __name__ == "__main__":
    main()
