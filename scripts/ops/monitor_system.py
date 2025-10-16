#!/usr/bin/env python3
"""
Comprehensive ops monitoring and alerting system.
Monitors system health, gates, performance metrics, and sends alerts.
"""

import json
import os
import sys
import argparse
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from datetime import datetime, timedelta
from pathlib import Path
import pandas as pd


class TradingSystemMonitor:
    def __init__(self, config_file=None):
        self.config = self._load_config(config_file)
        self.alerts = []

    def _load_config(self, config_file):
        """Load monitoring configuration."""
        default_config = {
            "alerts": {
                "email": {
                    "enabled": False,
                    "smtp_server": "smtp.gmail.com",
                    "smtp_port": 587,
                    "username": "",
                    "password": "",
                    "to_addresses": [],
                },
                "slack": {"enabled": False, "webhook_url": ""},
            },
            "thresholds": {
                "ir_min": 1.0,
                "ic_min": 0.015,
                "precision_min": 0.50,
                "coverage_min": 0.90,
                "turnover_max": 0.60,
                "max_dd_max": -0.25,
                "slippage_mean_max": 5.0,
                "slippage_p99_max": 25.0,
            },
            "sample_size": {"precision_min_days": 40, "slippage_min_days": 40},
        }

        if config_file and os.path.exists(config_file):
            with open(config_file, "r") as f:
                user_config = json.load(f)
                default_config.update(user_config)

        return default_config

    def check_system_health(self):
        """Check overall system health."""
        health_status = {"timestamp": datetime.now().isoformat(), "status": "HEALTHY", "checks": {}}

        # Check latest report exists
        latest_report = Path("outputs/latest/report.json")
        if not latest_report.exists():
            health_status["status"] = "CRITICAL"
            health_status["checks"]["latest_report"] = "MISSING"
            self.alerts.append("CRITICAL: Latest report.json missing")
        else:
            health_status["checks"]["latest_report"] = "OK"

        # Check models/current exists
        current_model = Path("models/current")
        if not current_model.exists():
            health_status["status"] = "WARNING"
            health_status["checks"]["current_model"] = "MISSING"
            self.alerts.append("WARNING: models/current missing")
        else:
            health_status["checks"]["current_model"] = "OK"

        # Check recent activity
        if latest_report.exists():
            report_time = datetime.fromtimestamp(latest_report.stat().st_mtime)
            if datetime.now() - report_time > timedelta(hours=25):
                health_status["status"] = "WARNING"
                health_status["checks"]["recent_activity"] = "STALE"
                self.alerts.append(
                    f"WARNING: Last report is {(datetime.now() - report_time).total_seconds() / 3600:.1f} hours old"
                )
            else:
                health_status["checks"]["recent_activity"] = "OK"

        return health_status

    def check_performance_metrics(self):
        """Check performance metrics against thresholds."""
        metrics_status = {
            "timestamp": datetime.now().isoformat(),
            "status": "HEALTHY",
            "metrics": {},
        }

        latest_report = Path("outputs/latest/report.json")
        if not latest_report.exists():
            metrics_status["status"] = "CRITICAL"
            metrics_status["error"] = "No latest report found"
            return metrics_status

        try:
            with open(latest_report, "r") as f:
                report = json.load(f)

            thresholds = self.config["thresholds"]

            # Check IR
            ir = report.get("pnl", {}).get("net_ir", 0)
            metrics_status["metrics"]["ir"] = {
                "value": ir,
                "threshold": thresholds["ir_min"],
                "status": "PASS" if ir >= thresholds["ir_min"] else "FAIL",
            }
            if ir < thresholds["ir_min"]:
                metrics_status["status"] = "WARNING"
                self.alerts.append(f"WARNING: IR {ir:.3f} below threshold {thresholds['ir_min']}")

            # Check IC
            ic = report.get("ic", 0)
            metrics_status["metrics"]["ic"] = {
                "value": ic,
                "threshold": thresholds["ic_min"],
                "status": "PASS" if ic >= thresholds["ic_min"] else "FAIL",
            }
            if ic < thresholds["ic_min"]:
                metrics_status["status"] = "WARNING"
                self.alerts.append(f"WARNING: IC {ic:.3f} below threshold {thresholds['ic_min']}")

            # Check Precision
            precision = report.get("precision", {}).get("p_at_top", 0)
            precision_days = report.get("precision", {}).get("n_days", 0)
            min_days = self.config["sample_size"]["precision_min_days"]

            metrics_status["metrics"]["precision"] = {
                "value": precision,
                "days": precision_days,
                "threshold": thresholds["precision_min"],
                "min_days": min_days,
                "status": "PASS"
                if precision >= thresholds["precision_min"] and precision_days >= min_days
                else "FAIL",
            }
            if precision < thresholds["precision_min"]:
                metrics_status["status"] = "WARNING"
                self.alerts.append(
                    f"WARNING: Precision {precision:.3f} below threshold {thresholds['precision_min']}"
                )
            if precision_days < min_days:
                metrics_status["status"] = "WARNING"
                self.alerts.append(
                    f"WARNING: Precision days {precision_days} below minimum {min_days}"
                )

            # Check Coverage
            coverage = report.get("coverage", 0)
            metrics_status["metrics"]["coverage"] = {
                "value": coverage,
                "threshold": thresholds["coverage_min"],
                "status": "PASS" if coverage >= thresholds["coverage_min"] else "FAIL",
            }
            if coverage < thresholds["coverage_min"]:
                metrics_status["status"] = "WARNING"
                self.alerts.append(
                    f"WARNING: Coverage {coverage:.3f} below threshold {thresholds['coverage_min']}"
                )

            # Check Turnover
            turnover = report.get("turnover", 0)
            metrics_status["metrics"]["turnover"] = {
                "value": turnover,
                "threshold": thresholds["turnover_max"],
                "status": "PASS" if turnover <= thresholds["turnover_max"] else "FAIL",
            }
            if turnover > thresholds["turnover_max"]:
                metrics_status["status"] = "WARNING"
                self.alerts.append(
                    f"WARNING: Turnover {turnover:.3f} above threshold {thresholds['turnover_max']}"
                )

            # Check Max Drawdown
            max_dd = report.get("pnl", {}).get("max_drawdown", 0)
            metrics_status["metrics"]["max_drawdown"] = {
                "value": max_dd,
                "threshold": thresholds["max_dd_max"],
                "status": "PASS" if max_dd >= thresholds["max_dd_max"] else "FAIL",
            }
            if max_dd < thresholds["max_dd_max"]:
                metrics_status["status"] = "WARNING"
                self.alerts.append(
                    f"WARNING: Max DD {max_dd:.3f} below threshold {thresholds['max_dd_max']}"
                )

            # Check Slippage
            slippage = report.get("slippage", {})
            slippage_days = slippage.get("n_days", 0)
            slippage_mean = slippage.get("mean_bps", 0)
            slippage_p99 = slippage.get("p99_bps", 0)
            min_slippage_days = self.config["sample_size"]["slippage_min_days"]

            metrics_status["metrics"]["slippage"] = {
                "days": slippage_days,
                "mean_bps": slippage_mean,
                "p99_bps": slippage_p99,
                "min_days": min_slippage_days,
                "mean_threshold": thresholds["slippage_mean_max"],
                "p99_threshold": thresholds["slippage_p99_max"],
                "status": "PASS"
                if (
                    slippage_days >= min_slippage_days
                    and slippage_mean <= thresholds["slippage_mean_max"]
                    and slippage_p99 <= thresholds["slippage_p99_max"]
                )
                else "FAIL",
            }

            if slippage_days < min_slippage_days:
                metrics_status["status"] = "WARNING"
                self.alerts.append(
                    f"WARNING: Slippage days {slippage_days} below minimum {min_slippage_days}"
                )
            if slippage_mean > thresholds["slippage_mean_max"]:
                metrics_status["status"] = "WARNING"
                self.alerts.append(
                    f"WARNING: Slippage mean {slippage_mean:.1f} bps above threshold {thresholds['slippage_mean_max']}"
                )
            if slippage_p99 > thresholds["slippage_p99_max"]:
                metrics_status["status"] = "WARNING"
                self.alerts.append(
                    f"WARNING: Slippage p99 {slippage_p99:.1f} bps above threshold {thresholds['slippage_p99_max']}"
                )

        except Exception as e:
            metrics_status["status"] = "CRITICAL"
            metrics_status["error"] = str(e)
            self.alerts.append(f"CRITICAL: Error reading metrics: {e}")

        return metrics_status

    def check_gates_status(self):
        """Check gates status from latest report."""
        gates_status = {"timestamp": datetime.now().isoformat(), "status": "HEALTHY", "gates": {}}

        latest_report = Path("outputs/latest/report.json")
        if not latest_report.exists():
            gates_status["status"] = "CRITICAL"
            gates_status["error"] = "No latest report found"
            return gates_status

        try:
            with open(latest_report, "r") as f:
                report = json.load(f)

            gates = report.get("gates", {})
            overall_pass = gates.get("overall_pass", False)

            gates_status["overall_pass"] = overall_pass
            gates_status["gates"] = gates

            if not overall_pass:
                gates_status["status"] = "WARNING"
                failed_gates = []
                for category, category_gates in gates.items():
                    if isinstance(category_gates, dict):
                        for gate_name, gate_status in category_gates.items():
                            if isinstance(gate_status, bool) and not gate_status:
                                failed_gates.append(f"{category}.{gate_name}")

                self.alerts.append(f"WARNING: Gates failed: {', '.join(failed_gates)}")

        except Exception as e:
            gates_status["status"] = "CRITICAL"
            gates_status["error"] = str(e)
            self.alerts.append(f"CRITICAL: Error reading gates: {e}")

        return gates_status

    def check_ready_for_strict(self):
        """Check if system is ready for strict gates."""
        ready_status = {"timestamp": datetime.now().isoformat(), "ready": False, "checks": {}}

        latest_report = Path("outputs/latest/report.json")
        if not latest_report.exists():
            ready_status["checks"]["latest_report"] = "MISSING"
            return ready_status

        try:
            with open(latest_report, "r") as f:
                report = json.load(f)

            precision_days = report.get("precision", {}).get("n_days", 0)
            slippage_days = report.get("slippage", {}).get("n_days", 0)

            ready_status["checks"]["precision_days"] = {
                "value": precision_days,
                "required": 60,
                "ready": precision_days >= 60,
            }

            ready_status["checks"]["slippage_days"] = {
                "value": slippage_days,
                "required": 60,
                "ready": slippage_days >= 60,
            }

            ready_status["ready"] = precision_days >= 60 and slippage_days >= 60

            if ready_status["ready"]:
                self.alerts.append("INFO: System ready for strict gates")
            else:
                self.alerts.append(
                    f"INFO: System not ready for strict gates (precision: {precision_days}/60, slippage: {slippage_days}/60)"
                )

        except Exception as e:
            ready_status["error"] = str(e)
            self.alerts.append(f"CRITICAL: Error checking strict readiness: {e}")

        return ready_status

    def send_alerts(self):
        """Send alerts via configured channels."""
        if not self.alerts:
            return

        alert_message = f"""
Trading System Alert - {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}

Alerts:
{chr(10).join(f"- {alert}" for alert in self.alerts)}

Please check the system status and take appropriate action.
        """

        # Email alerts
        if self.config["alerts"]["email"]["enabled"]:
            self._send_email_alert(alert_message)

        # Slack alerts
        if self.config["alerts"]["slack"]["enabled"]:
            self._send_slack_alert(alert_message)

        print(alert_message)

    def _send_email_alert(self, message):
        """Send email alert."""
        try:
            email_config = self.config["alerts"]["email"]

            msg = MIMEMultipart()
            msg["From"] = email_config["username"]
            msg["To"] = ", ".join(email_config["to_addresses"])
            msg["Subject"] = "Trading System Alert"

            msg.attach(MIMEText(message, "plain"))

            server = smtplib.SMTP(email_config["smtp_server"], email_config["smtp_port"])
            server.starttls()
            server.login(email_config["username"], email_config["password"])
            server.send_message(msg)
            server.quit()

            print("Email alert sent successfully")
        except Exception as e:
            print(f"Failed to send email alert: {e}")

    def _send_slack_alert(self, message):
        """Send Slack alert."""
        try:
            import requests

            webhook_url = self.config["alerts"]["slack"]["webhook_url"]
            payload = {"text": message}

            response = requests.post(webhook_url, json=payload)
            response.raise_for_status()

            print("Slack alert sent successfully")
        except Exception as e:
            print(f"Failed to send Slack alert: {e}")

    def generate_report(self):
        """Generate comprehensive monitoring report."""
        report = {
            "timestamp": datetime.now().isoformat(),
            "system_health": self.check_system_health(),
            "performance_metrics": self.check_performance_metrics(),
            "gates_status": self.check_gates_status(),
            "strict_readiness": self.check_ready_for_strict(),
            "alerts": self.alerts,
        }

        return report


def main():
    parser = argparse.ArgumentParser(description="Trading System Monitor")
    parser.add_argument("--config", help="Configuration file path")
    parser.add_argument("--output", help="Output report file path")
    parser.add_argument("--send-alerts", action="store_true", help="Send alerts")
    parser.add_argument("--quiet", action="store_true", help="Quiet mode")

    args = parser.parse_args()

    monitor = TradingSystemMonitor(args.config)

    # Generate report
    report = monitor.generate_report()

    # Save report
    if args.output:
        with open(args.output, "w") as f:
            json.dump(report, f, indent=2)
        if not args.quiet:
            print(f"Report saved to {args.output}")

    # Send alerts
    if args.send_alerts:
        monitor.send_alerts()

    # Print summary
    if not args.quiet:
        print(f"\nSystem Status: {report['system_health']['status']}")
        print(f"Performance Status: {report['performance_metrics']['status']}")
        print(f"Gates Status: {report['gates_status']['status']}")
        print(f"Ready for Strict: {report['strict_readiness']['ready']}")

        if report["alerts"]:
            print(f"\nAlerts ({len(report['alerts'])}):")
            for alert in report["alerts"]:
                print(f"  - {alert}")

    # Exit with appropriate code
    if report["system_health"]["status"] == "CRITICAL":
        sys.exit(2)
    elif (
        report["system_health"]["status"] == "WARNING"
        or report["performance_metrics"]["status"] == "WARNING"
    ):
        sys.exit(1)
    else:
        sys.exit(0)


if __name__ == "__main__":
    main()
