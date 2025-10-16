#!/usr/bin/env python3
"""
Gate Monitoring and Alerting System.

This module provides comprehensive monitoring, alerting, and health checks
for the progressive trading system gates.
"""

import json
import logging
import time
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Any, Optional, Tuple
import pandas as pd
import numpy as np
import yaml

# Optional email imports
try:
    import smtplib
    from email.mime.text import MimeText
    from email.mime.multipart import MimeMultipart

    EMAIL_AVAILABLE = True
except ImportError:
    EMAIL_AVAILABLE = False

logger = logging.getLogger(__name__)


class GateMonitor:
    """Main gate monitoring and alerting system."""

    def __init__(self, config_path: str, workspace_root: str = "."):
        self.config_path = config_path
        self.workspace_root = Path(workspace_root)
        self.config = self._load_config()
        self.monitoring_config = self.config.get("monitoring", {})

    def _load_config(self) -> Dict[str, Any]:
        """Load the configuration file."""
        with open(self.config_path, "r") as f:
            return yaml.safe_load(f)

    def check_gate_health(self, report_path: str) -> Dict[str, Any]:
        """Check the health of all gates in a report."""
        with open(report_path, "r") as f:
            report = json.load(f)

        gates = report.get("gates", {})
        overall_pass = gates.get("overall_pass", False)

        health_check = {
            "timestamp": datetime.now().isoformat(),
            "report_path": report_path,
            "overall_pass": overall_pass,
            "gate_status": {},
            "alerts": [],
            "metrics": self._extract_gate_metrics(report),
        }

        # Check each gate category
        for category, gate_results in gates.items():
            if isinstance(gate_results, dict) and category != "summary":
                health_check["gate_status"][category] = self._check_category_health(
                    category, gate_results, report
                )

        # Generate alerts
        health_check["alerts"] = self._generate_alerts(health_check)

        return health_check

    def _extract_gate_metrics(self, report: Dict[str, Any]) -> Dict[str, Any]:
        """Extract key metrics for monitoring."""
        metrics = {}

        # Slippage metrics
        slippage = report.get("slippage", {})
        metrics["slippage"] = {
            "n_days": slippage.get("n_days", 0),
            "mean_bps": slippage.get("mean_bps", 0.0),
            "p99_bps": slippage.get("p99_bps", 0.0),
            "data_sufficient": slippage.get("data_sufficient", False),
        }

        # Precision metrics
        precision = report.get("precision", {})
        metrics["precision"] = {
            "p_at_top": precision.get("p_at_top", 0.0),
            "n_days": precision.get("n_days", 0),
        }

        # PnL metrics
        pnl = report.get("pnl", {})
        metrics["pnl"] = {
            "net_ir": pnl.get("net_ir", 0.0),
            "max_drawdown": pnl.get("max_drawdown", 0.0),
            "n_days": pnl.get("n_days", 0),
        }

        # Coverage metrics
        metrics["coverage"] = report.get("coverage", 0.0)
        metrics["turnover"] = report.get("turnover", 0.0)

        return metrics

    def _check_category_health(
        self, category: str, gate_results: Dict[str, Any], report: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Check health of a specific gate category."""
        health = {
            "category": category,
            "passed": True,
            "failed_gates": [],
            "warnings": [],
            "metrics": {},
        }

        for gate_name, gate_passed in gate_results.items():
            if isinstance(gate_passed, bool):
                if not gate_passed:
                    health["passed"] = False
                    health["failed_gates"].append(gate_name)

                    # Add specific warnings based on gate type
                    warning = self._get_gate_warning(category, gate_name, report)
                    if warning:
                        health["warnings"].append(warning)

        return health

    def _get_gate_warning(
        self, category: str, gate_name: str, report: Dict[str, Any]
    ) -> Optional[str]:
        """Get specific warning message for a failed gate."""
        warnings = {
            "performance": {
                "precision_acceptable": "Precision below threshold - review model performance",
                "ir_acceptable": "Information ratio below acceptable level",
                "ic_acceptable": "Information coefficient below acceptable level",
            },
            "risk": {
                "max_dd_acceptable": "Maximum drawdown exceeds acceptable level",
                "beta_acceptable": "Beta exposure outside acceptable range",
            },
            "operational": {
                "coverage_acceptable": "Universe coverage below acceptable level",
                "turnover_acceptable": "Turnover outside acceptable range",
                "net_vs_gross_acceptable": "Net vs gross performance ratio concerning",
            },
            "costs": {
                "slippage_data_sufficient": "Insufficient slippage data for reliable cost estimates",
                "slippage_mean_acceptable": "Mean slippage exceeds acceptable level",
                "slippage_p99_acceptable": "P99 slippage exceeds acceptable level",
            },
        }

        return warnings.get(category, {}).get(gate_name)

    def _generate_alerts(self, health_check: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Generate alerts based on health check results."""
        alerts = []

        if not health_check["overall_pass"]:
            # Critical alert for overall failure
            alerts.append(
                {
                    "severity": "critical",
                    "type": "overall_failure",
                    "message": "Overall gate status: FAILED",
                    "timestamp": health_check["timestamp"],
                }
            )

        # Check for specific gate failures
        for category, status in health_check["gate_status"].items():
            if not status["passed"]:
                alerts.append(
                    {
                        "severity": "high",
                        "type": "gate_failure",
                        "category": category,
                        "failed_gates": status["failed_gates"],
                        "warnings": status["warnings"],
                        "message": f"Gate category '{category}' failed: {', '.join(status['failed_gates'])}",
                        "timestamp": health_check["timestamp"],
                    }
                )

        # Check for metric thresholds
        metrics = health_check["metrics"]

        # Slippage alerts
        if metrics["slippage"]["n_days"] < 60:
            alerts.append(
                {
                    "severity": "medium",
                    "type": "insufficient_data",
                    "metric": "slippage_days",
                    "value": metrics["slippage"]["n_days"],
                    "threshold": 60,
                    "message": f"Insufficient slippage data: {metrics['slippage']['n_days']} days (need 60+)",
                    "timestamp": health_check["timestamp"],
                }
            )

        if metrics["slippage"]["mean_bps"] > 10:
            alerts.append(
                {
                    "severity": "high",
                    "type": "high_slippage",
                    "metric": "mean_slippage",
                    "value": metrics["slippage"]["mean_bps"],
                    "threshold": 10,
                    "message": f"High mean slippage: {metrics['slippage']['mean_bps']:.2f} bps",
                    "timestamp": health_check["timestamp"],
                }
            )

        # Precision alerts
        if metrics["precision"]["p_at_top"] < 0.5:
            alerts.append(
                {
                    "severity": "high",
                    "type": "low_precision",
                    "metric": "precision",
                    "value": metrics["precision"]["p_at_top"],
                    "threshold": 0.5,
                    "message": f"Low precision: {metrics['precision']['p_at_top']:.3f}",
                    "timestamp": health_check["timestamp"],
                }
            )

        return alerts

    def send_alert(self, alert: Dict[str, Any], recipients: List[str]) -> bool:
        """Send an alert via email."""
        if not EMAIL_AVAILABLE:
            logger.warning("Email functionality not available - alert not sent")
            return False

        try:
            # Get email configuration
            email_config = self.monitoring_config.get("email", {})
            if not email_config:
                logger.warning("No email configuration found")
                return False

            # Create email message
            msg = MimeMultipart()
            msg["From"] = email_config.get("from", "gate-monitor@trading-system.com")
            msg["To"] = ", ".join(recipients)
            msg["Subject"] = f"[{alert['severity'].upper()}] Gate Alert: {alert['type']}"

            # Create email body
            body = self._create_alert_email_body(alert)
            msg.attach(MimeText(body, "html"))

            # Send email
            with smtplib.SMTP(
                email_config.get("smtp_host", "localhost"), email_config.get("smtp_port", 587)
            ) as server:
                if email_config.get("use_tls", True):
                    server.starttls()

                if email_config.get("username") and email_config.get("password"):
                    server.login(email_config["username"], email_config["password"])

                server.send_message(msg)

            logger.info(f"Alert sent successfully to {len(recipients)} recipients")
            return True

        except Exception as e:
            logger.error(f"Failed to send alert: {e}")
            return False

    def _create_alert_email_body(self, alert: Dict[str, Any]) -> str:
        """Create HTML email body for alert."""
        severity_colors = {
            "critical": "#dc3545",
            "high": "#fd7e14",
            "medium": "#ffc107",
            "low": "#28a745",
        }

        color = severity_colors.get(alert["severity"], "#6c757d")

        html = f"""
        <html>
        <body>
            <h2 style="color: {color};">Gate Alert: {alert["type"].replace("_", " ").title()}</h2>
            <p><strong>Severity:</strong> {alert["severity"].upper()}</p>
            <p><strong>Time:</strong> {alert["timestamp"]}</p>
            <p><strong>Message:</strong> {alert["message"]}</p>
        """

        if "failed_gates" in alert:
            html += f"<p><strong>Failed Gates:</strong> {', '.join(alert['failed_gates'])}</p>"

        if "warnings" in alert:
            html += "<p><strong>Warnings:</strong></p><ul>"
            for warning in alert["warnings"]:
                html += f"<li>{warning}</li>"
            html += "</ul>"

        if "metric" in alert:
            html += f"<p><strong>Metric:</strong> {alert['metric']} = {alert['value']} (threshold: {alert['threshold']})</p>"

        html += """
            <hr>
            <p><em>This is an automated alert from the Progressive Trading System Gate Monitor.</em></p>
        </body>
        </html>
        """

        return html

    def run_monitoring_cycle(self, report_path: str) -> Dict[str, Any]:
        """Run a complete monitoring cycle."""
        logger.info("Starting gate monitoring cycle")

        # Check gate health
        health_check = self.check_gate_health(report_path)

        # Send alerts if needed
        alerts_sent = 0
        recipients = self.monitoring_config.get("alert_recipients", [])

        for alert in health_check["alerts"]:
            if alert["severity"] in ["critical", "high"]:
                if self.send_alert(alert, recipients):
                    alerts_sent += 1

        # Save monitoring results
        monitoring_results = {
            "cycle_id": f"monitoring_{int(time.time())}",
            "timestamp": datetime.now().isoformat(),
            "health_check": health_check,
            "alerts_sent": alerts_sent,
            "total_alerts": len(health_check["alerts"]),
        }

        # Save to monitoring log
        log_path = (
            self.workspace_root
            / "outputs"
            / "monitoring"
            / f"gate_monitor_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        )
        log_path.parent.mkdir(parents=True, exist_ok=True)

        with open(log_path, "w") as f:
            json.dump(monitoring_results, f, indent=2)

        logger.info(
            f"Monitoring cycle complete: {alerts_sent} alerts sent, {len(health_check['alerts'])} total alerts"
        )

        return monitoring_results

    def generate_health_dashboard(self, days_back: int = 7) -> Dict[str, Any]:
        """Generate a health dashboard for the last N days."""
        monitoring_dir = self.workspace_root / "outputs" / "monitoring"

        if not monitoring_dir.exists():
            return {"error": "No monitoring data found"}

        # Find monitoring files from the last N days
        cutoff_date = datetime.now() - timedelta(days=days_back)
        monitoring_files = []

        for file_path in monitoring_dir.glob("gate_monitor_*.json"):
            try:
                file_time = datetime.fromtimestamp(file_path.stat().st_mtime)
                if file_time >= cutoff_date:
                    monitoring_files.append(file_path)
            except Exception:
                continue

        if not monitoring_files:
            return {"error": f"No monitoring data found for the last {days_back} days"}

        # Load and aggregate monitoring data
        dashboard_data = {
            "period": f"Last {days_back} days",
            "total_cycles": len(monitoring_files),
            "overall_pass_rate": 0.0,
            "gate_failure_counts": {},
            "alert_counts": {"critical": 0, "high": 0, "medium": 0, "low": 0},
            "metrics_trends": {
                "slippage_days": [],
                "mean_slippage": [],
                "precision": [],
                "coverage": [],
            },
            "recent_alerts": [],
        }

        pass_count = 0

        for file_path in sorted(monitoring_files):
            try:
                with open(file_path, "r") as f:
                    data = json.load(f)

                health_check = data.get("health_check", {})

                if health_check.get("overall_pass", False):
                    pass_count += 1

                # Count gate failures
                for category, status in health_check.get("gate_status", {}).items():
                    if not status.get("passed", True):
                        dashboard_data["gate_failure_counts"][category] = (
                            dashboard_data["gate_failure_counts"].get(category, 0) + 1
                        )

                # Count alerts
                for alert in health_check.get("alerts", []):
                    severity = alert.get("severity", "low")
                    dashboard_data["alert_counts"][severity] += 1

                # Collect metrics trends
                metrics = health_check.get("metrics", {})
                dashboard_data["metrics_trends"]["slippage_days"].append(
                    metrics.get("slippage", {}).get("n_days", 0)
                )
                dashboard_data["metrics_trends"]["mean_slippage"].append(
                    metrics.get("slippage", {}).get("mean_bps", 0.0)
                )
                dashboard_data["metrics_trends"]["precision"].append(
                    metrics.get("precision", {}).get("p_at_top", 0.0)
                )
                dashboard_data["metrics_trends"]["coverage"].append(metrics.get("coverage", 0.0))

            except Exception as e:
                logger.warning(f"Failed to load monitoring file {file_path}: {e}")

        dashboard_data["overall_pass_rate"] = (
            pass_count / len(monitoring_files) if monitoring_files else 0.0
        )

        # Get recent alerts (last 10)
        all_alerts = []
        for file_path in sorted(monitoring_files, reverse=True)[:5]:  # Last 5 files
            try:
                with open(file_path, "r") as f:
                    data = json.load(f)

                for alert in data.get("health_check", {}).get("alerts", []):
                    all_alerts.append(alert)
            except Exception:
                continue

        dashboard_data["recent_alerts"] = sorted(
            all_alerts, key=lambda x: x.get("timestamp", ""), reverse=True
        )[:10]

        return dashboard_data


def main():
    """CLI entry point for gate monitoring."""
    import argparse

    parser = argparse.ArgumentParser(description="Gate Monitoring and Alerting System")
    parser.add_argument("--report", required=True, help="Path to report.json")
    parser.add_argument("--config", required=True, help="Path to config.yaml")
    parser.add_argument("--workspace-root", default=".", help="Workspace root directory")
    parser.add_argument("--dashboard", action="store_true", help="Generate health dashboard")
    parser.add_argument("--days-back", type=int, default=7, help="Days back for dashboard")
    parser.add_argument("--output", help="Path to output monitoring results")

    args = parser.parse_args()

    # Initialize monitor
    monitor = GateMonitor(args.config, args.workspace_root)

    if args.dashboard:
        # Generate dashboard
        dashboard = monitor.generate_health_dashboard(args.days_back)

        if args.output:
            with open(args.output, "w") as f:
                json.dump(dashboard, f, indent=2)
            print(f"Dashboard saved to {args.output}")
        else:
            print(json.dumps(dashboard, indent=2))
    else:
        # Run monitoring cycle
        results = monitor.run_monitoring_cycle(args.report)

        if args.output:
            with open(args.output, "w") as f:
                json.dump(results, f, indent=2)
            print(f"Monitoring results saved to {args.output}")
        else:
            print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
