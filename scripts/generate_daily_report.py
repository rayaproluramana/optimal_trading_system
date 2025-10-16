#!/usr/bin/env python3
"""
Daily Pilot Report Generator
============================

Generates daily pilot reports using the template and current data.

Usage:
    python scripts/generate_daily_report.py --date 20240115
"""

import argparse
import json
import logging
import sys
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


class DailyReportGenerator:
    """Daily pilot report generator."""
    
    def __init__(self, date: str):
        """Initialize report generator."""
        self.date = date
        self.date_obj = datetime.strptime(date, "%Y%m%d")
        self.metrics = {}
        self.tripwires = {}
        self.logs = []
        self.issues = []
        
        logger.info(f"Daily report generator initialized for {date}")
    
    def load_data(self) -> None:
        """Load data for the report."""
        logger.info("Loading data for daily report...")
        
        # Load metrics
        self._load_metrics()
        
        # Load tripwires
        self._load_tripwires()
        
        # Load logs
        self._load_logs()
        
        # Load issues
        self._load_issues()
        
        logger.info("Data loaded successfully")
    
    def _load_metrics(self) -> None:
        """Load metrics data."""
        try:
            metrics_file = Path(f"artifacts/daily_{self.date}.json")
            if metrics_file.exists():
                with open(metrics_file, 'r') as f:
                    self.metrics = json.load(f)
            else:
                logger.warning(f"Metrics file not found for {self.date}")
                self.metrics = {}
        except Exception as e:
            logger.error(f"Failed to load metrics: {e}")
            self.metrics = {}
    
    def _load_tripwires(self) -> None:
        """Load tripwires data."""
        try:
            tripwires_file = Path("artifacts/tripwire.json")
            if tripwires_file.exists():
                with open(tripwires_file, 'r') as f:
                    self.tripwires = json.load(f)
            else:
                logger.warning("Tripwires file not found")
                self.tripwires = {}
        except Exception as e:
            logger.error(f"Failed to load tripwires: {e}")
            self.tripwires = {}
    
    def _load_logs(self) -> None:
        """Load logs data."""
        try:
            logs_file = Path("artifacts/logs.ndjson")
            if logs_file.exists():
                with open(logs_file, 'r') as f:
                    self.logs = [json.loads(line) for line in f if line.strip()]
            else:
                logger.warning("Logs file not found")
                self.logs = []
        except Exception as e:
            logger.error(f"Failed to load logs: {e}")
            self.logs = []
    
    def _load_issues(self) -> None:
        """Load issues data."""
        try:
            issues_file = Path(f"artifacts/issues_{self.date}.json")
            if issues_file.exists():
                with open(issues_file, 'r') as f:
                    self.issues = json.load(f)
            else:
                logger.warning(f"Issues file not found for {self.date}")
                self.issues = []
        except Exception as e:
            logger.error(f"Failed to load issues: {e}")
            self.issues = []
    
    def generate_report(self) -> str:
        """Generate the daily report."""
        logger.info("Generating daily report...")
        
        # Load template
        template = self._load_template()
        
        # Replace placeholders
        report = self._replace_placeholders(template)
        
        return report
    
    def _load_template(self) -> str:
        """Load the report template."""
        try:
            template_file = Path("pilot_kit/templates/daily_pilot_report_template.md")
            with open(template_file, 'r') as f:
                return f.read()
        except Exception as e:
            logger.error(f"Failed to load template: {e}")
            return self._get_default_template()
    
    def _get_default_template(self) -> str:
        """Get default template if file not found."""
        return """# Daily Pilot Report - {date}

## Executive Summary
- **Overall Status**: {overall_status}
- **Key Highlights**: {highlights}
- **Critical Issues**: {critical_issues}
- **Actions Required**: {actions_required}

## Performance Summary
{performance_summary}

## Risk Metrics
{risk_metrics}

## Operational Status
{operational_status}

## Tripwire Status
{tripwire_status}

## Issues & Actions
{issues_actions}

## Sign-off
**Pilot Operator**: _________________ Date: _________
**Quant Review**: _________________ Date: _________
"""
    
    def _replace_placeholders(self, template: str) -> str:
        """Replace placeholders in template."""
        replacements = {
            "date": self.date_obj.strftime("%Y-%m-%d"),
            "overall_status": self._get_overall_status(),
            "highlights": self._get_highlights(),
            "critical_issues": self._get_critical_issues(),
            "actions_required": self._get_actions_required(),
            "performance_summary": self._get_performance_summary(),
            "risk_metrics": self._get_risk_metrics(),
            "operational_status": self._get_operational_status(),
            "tripwire_status": self._get_tripwire_status(),
            "issues_actions": self._get_issues_actions()
        }
        
        for placeholder, value in replacements.items():
            template = template.replace(f"{{{placeholder}}}", value)
        
        return template
    
    def _get_overall_status(self) -> str:
        """Get overall status."""
        # Check if any critical issues
        critical_issues = [issue for issue in self.issues if issue.get("severity") == "critical"]
        if critical_issues:
            return "❌ FAIL"
        
        # Check if any warnings
        warning_issues = [issue for issue in self.issues if issue.get("severity") == "warning"]
        if warning_issues:
            return "⚠️ WARNING"
        
        # Check metrics
        sharpe = self.metrics.get("sharpe_ratio", 0)
        if sharpe < 0.8:
            return "⚠️ WARNING"
        
        return "✅ PASS"
    
    def _get_highlights(self) -> str:
        """Get key highlights."""
        highlights = []
        
        sharpe = self.metrics.get("sharpe_ratio", 0)
        if sharpe >= 1.0:
            highlights.append(f"Strong Sharpe ratio: {sharpe:.2f}")
        
        ir = self.metrics.get("information_ratio", 0)
        if ir >= 0.5:
            highlights.append(f"Good information ratio: {ir:.2f}")
        
        uptime = self.metrics.get("system_uptime", 0)
        if uptime >= 0.995:
            highlights.append(f"Excellent system uptime: {uptime:.1%}")
        
        if not highlights:
            highlights.append("No significant highlights")
        
        return "; ".join(highlights)
    
    def _get_critical_issues(self) -> str:
        """Get critical issues."""
        critical_issues = [issue for issue in self.issues if issue.get("severity") == "critical"]
        
        if not critical_issues:
            return "None"
        
        return "; ".join([issue.get("description", "Unknown issue") for issue in critical_issues])
    
    def _get_actions_required(self) -> str:
        """Get actions required."""
        actions = []
        
        # Check for critical issues
        critical_issues = [issue for issue in self.issues if issue.get("severity") == "critical"]
        if critical_issues:
            actions.append("Address critical issues immediately")
        
        # Check for performance issues
        sharpe = self.metrics.get("sharpe_ratio", 0)
        if sharpe < 0.8:
            actions.append("Investigate performance degradation")
        
        # Check for operational issues
        uptime = self.metrics.get("system_uptime", 0)
        if uptime < 0.99:
            actions.append("Investigate system stability")
        
        if not actions:
            actions.append("Continue monitoring")
        
        return "; ".join(actions)
    
    def _get_performance_summary(self) -> str:
        """Get performance summary table."""
        performance_metrics = [
            ("Sharpe Ratio", "sharpe_ratio", "≥1.0"),
            ("Information Ratio", "information_ratio", "≥0.5"),
            ("Max Drawdown", "max_drawdown", "≤10%"),
            ("Win Rate", "win_rate", "≥55%")
        ]
        
        table = "| Metric | Value | Target | Status |\n|--------|-------|--------|--------|\n"
        
        for name, key, target in performance_metrics:
            value = self.metrics.get(key, "N/A")
            status = self._get_metric_status(key, value)
            table += f"| {name} | {value} | {target} | {status} |\n"
        
        return table
    
    def _get_risk_metrics(self) -> str:
        """Get risk metrics table."""
        risk_metrics = [
            ("Volatility", "volatility", "15-25%"),
            ("Beta", "beta", "0.8-1.2"),
            ("Tracking Error", "tracking_error", "5-15%")
        ]
        
        table = "| Metric | Value | Target | Status |\n|--------|-------|--------|--------|\n"
        
        for name, key, target in risk_metrics:
            value = self.metrics.get(key, "N/A")
            status = self._get_metric_status(key, value)
            table += f"| {name} | {value} | {target} | {status} |\n"
        
        return table
    
    def _get_operational_status(self) -> str:
        """Get operational status table."""
        operational_metrics = [
            ("Signal Latency", "signal_latency", "≤5 min"),
            ("Data Freshness", "data_freshness", "≤1 hr"),
            ("System Uptime", "system_uptime", "≥99.5%")
        ]
        
        table = "| Metric | Value | Target | Status |\n|--------|-------|--------|--------|\n"
        
        for name, key, target in operational_metrics:
            value = self.metrics.get(key, "N/A")
            status = self._get_metric_status(key, value)
            table += f"| {name} | {value} | {target} | {status} |\n"
        
        return table
    
    def _get_tripwire_status(self) -> str:
        """Get tripwire status table."""
        tripwire_metrics = [
            ("Placebo IR", "placebo_ir", "≈0"),
            ("Extra-Lag IR", "extra_lag_ir", "→0"),
            ("Jackknife Variance", "jackknife_variance", "Bounded")
        ]
        
        table = "| Tripwire | Value | Target | Status |\n|----------|-------|--------|--------|\n"
        
        for name, key, target in tripwire_metrics:
            value = self.tripwires.get(key, "N/A")
            status = self._get_metric_status(key, value)
            table += f"| {name} | {value} | {target} | {status} |\n"
        
        return table
    
    def _get_issues_actions(self) -> str:
        """Get issues and actions section."""
        if not self.issues:
            return "No issues reported"
        
        section = "### Critical Issues\n"
        critical_issues = [issue for issue in self.issues if issue.get("severity") == "critical"]
        if critical_issues:
            for issue in critical_issues:
                section += f"- [ ] {issue.get('description', 'Unknown issue')} - {issue.get('action', 'No action specified')} - {issue.get('status', 'Open')}\n"
        else:
            section += "None\n"
        
        section += "\n### Warning Issues\n"
        warning_issues = [issue for issue in self.issues if issue.get("severity") == "warning"]
        if warning_issues:
            for issue in warning_issues:
                section += f"- [ ] {issue.get('description', 'Unknown issue')} - {issue.get('action', 'No action specified')} - {issue.get('status', 'Open')}\n"
        else:
            section += "None\n"
        
        return section
    
    def _get_metric_status(self, metric: str, value: Any) -> str:
        """Get metric status indicator."""
        if value == "N/A":
            return "❓"
        
        try:
            if isinstance(value, (int, float)):
                # Define thresholds for each metric
                thresholds = {
                    "sharpe_ratio": {"target": 1.0, "warning": 0.8, "critical": 0.5},
                    "information_ratio": {"target": 0.5, "warning": 0.3, "critical": 0.1},
                    "max_drawdown": {"target": 0.10, "warning": 0.12, "critical": 0.15},
                    "win_rate": {"target": 0.55, "warning": 0.50, "critical": 0.45},
                    "volatility": {"target_min": 0.15, "target_max": 0.25, "warning_min": 0.10, "warning_max": 0.30},
                    "beta": {"target_min": 0.8, "target_max": 1.2, "warning_min": 0.5, "warning_max": 1.5},
                    "tracking_error": {"target_min": 0.05, "target_max": 0.15, "warning_min": 0.03, "warning_max": 0.20},
                    "system_uptime": {"target": 0.995, "warning": 0.99, "critical": 0.95},
                    "placebo_ir": {"target": 0.0, "warning": 0.1, "critical": 0.2},
                    "extra_lag_ir": {"target": 0.0, "warning": 0.1, "critical": 0.2},
                    "jackknife_variance": {"target": 1.0, "warning": 2.0, "critical": 5.0}
                }
                
                if metric in thresholds:
                    thresh = thresholds[metric]
                    
                    if "critical" in thresh and value >= thresh["critical"]:
                        return "🔴"
                    elif "warning" in thresh and value >= thresh["warning"]:
                        return "🟡"
                    elif "target" in thresh and value >= thresh["target"]:
                        return "🟢"
                    elif "target_min" in thresh and "target_max" in thresh:
                        if thresh["target_min"] <= value <= thresh["target_max"]:
                            return "🟢"
                        else:
                            return "🟡"
                    else:
                        return "🟡"
                else:
                    return "❓"
            else:
                return "❓"
                
        except Exception:
            return "❓"
    
    def save_report(self, report: str, output_path: str) -> None:
        """Save the report to file."""
        try:
            with open(output_path, 'w') as f:
                f.write(report)
            logger.info(f"Report saved to {output_path}")
        except Exception as e:
            logger.error(f"Failed to save report: {e}")
            raise


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(description="Daily Pilot Report Generator")
    parser.add_argument("--date", required=True, help="Date in YYYYMMDD format")
    parser.add_argument("--output", help="Output file path")
    
    args = parser.parse_args()
    
    try:
        # Initialize generator
        generator = DailyReportGenerator(args.date)
        
        # Load data
        generator.load_data()
        
        # Generate report
        report = generator.generate_report()
        
        # Save report
        output_path = args.output or f"artifacts/daily_report_{args.date}.md"
        generator.save_report(report, output_path)
        
        # Print summary
        print(f"\n{'='*60}")
        print("DAILY PILOT REPORT GENERATED")
        print(f"{'='*60}")
        print(f"Date: {args.date}")
        print(f"Output: {output_path}")
        print(f"Status: {generator._get_overall_status()}")
        print(f"{'='*60}")
        
    except Exception as e:
        logger.error(f"Report generation failed: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
