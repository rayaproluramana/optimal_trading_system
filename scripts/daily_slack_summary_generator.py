#!/usr/bin/env python3
"""
Daily Slack Summary Generator
============================

Auto-generates daily Slack summaries with status, KPIs, gates, and artifacts.
"""

import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, Optional

logger = logging.getLogger(__name__)


class DailySlackSummaryGenerator:
    """Generates daily Slack summaries for pilot monitoring."""
    
    def __init__(self, pilot_tag: str):
        """Initialize with pilot tag."""
        self.pilot_tag = pilot_tag
        self.summaries_dir = Path("artifacts/pilot/phase1/slack_summaries")
        self.summaries_dir.mkdir(parents=True, exist_ok=True)
        
        logger.info(f"Daily Slack Summary Generator initialized for {pilot_tag}")
    
    def generate_daily_summary(self, daily_report: Dict[str, Any]) -> Dict[str, Any]:
        """
        Generate daily Slack summary.
        
        Format:
        Status: GO / INVESTIGATE / STOP
        Sharpe/IR (IS/OOS): 1.2 / 0.5 • MaxDD: 8% • Turnover: 25%
        Gates: Tripwires 0/0/0 • Offset IQR PASS • Cost PASS • Capacity PASS • OOS PASS • Determinism PASS
        Artifacts: manifest.json | metrics.json | tripwire.json | capacity_curve.csv | cost_sweep.csv
        """
        logger.info("📱 Generating daily Slack summary...")
        
        # Extract data from daily report
        date = daily_report.get("date", datetime.now().strftime("%Y-%m-%d"))
        gate_results = daily_report.get("gate_results", {})
        metrics = daily_report.get("metrics", {})
        artifacts = daily_report.get("artifacts", {})
        
        # Determine overall status
        overall_status = self._determine_overall_status(gate_results)
        
        # Extract KPIs
        is_sharpe = metrics.get("is_sharpe_ratio", 0.0)
        oos_sharpe = metrics.get("oos_sharpe_ratio", 0.0)
        information_ratio = metrics.get("information_ratio", 0.0)
        max_drawdown = metrics.get("max_drawdown", 0.0)
        turnover = metrics.get("turnover", 0.0)
        
        # Format KPIs
        kpi_line = f"Sharpe/IR (IS/OOS): {is_sharpe:.1f} / {oos_sharpe:.1f} • MaxDD: {max_drawdown:.0%} • Turnover: {turnover:.0%}"
        
        # Extract gate statuses
        gates_line = self._format_gates_line(gate_results)
        
        # Extract artifacts
        artifacts_line = self._format_artifacts_line(artifacts)
        
        # Generate summary
        summary = {
            "date": date,
            "pilot_tag": self.pilot_tag,
            "status": overall_status,
            "kpi_line": kpi_line,
            "gates_line": gates_line,
            "artifacts_line": artifacts_line,
            "full_summary": f"Status: {overall_status}\n{kpi_line}\nGates: {gates_line}\nArtifacts: {artifacts_line}",
            "generated_at": datetime.now().isoformat()
        }
        
        # Save summary
        summary_file = self.summaries_dir / f"slack_summary_{date.replace('-', '')}.json"
        with open(summary_file, 'w') as f:
            json.dump(summary, f, indent=2)
        
        logger.info(f"✅ Daily Slack summary generated: {overall_status}")
        return summary
    
    def _determine_overall_status(self, gate_results: Dict[str, Any]) -> str:
        """Determine overall status from gate results."""
        # Check for critical failures first
        tripwires = gate_results.get("tripwires", {})
        if not tripwires.get("passed", True):
            return "STOP"
        
        # Check for any failures
        failed_gates = []
        gate_names = ["offset_variability", "cost_monotonicity", "capacity", "holdout_honesty", "ops_slos", "determinism"]
        
        for gate_name in gate_names:
            gate_result = gate_results.get(gate_name, {})
            if not gate_result.get("passed", True):
                failed_gates.append(gate_name)
        
        if len(failed_gates) >= 2:
            return "INVESTIGATE"
        elif len(failed_gates) == 1:
            return "INVESTIGATE"
        else:
            return "GO"
    
    def _format_gates_line(self, gate_results: Dict[str, Any]) -> str:
        """Format gates line for Slack summary."""
        # Tripwires
        tripwires = gate_results.get("tripwires", {})
        tripwire_status = "0/0/0" if tripwires.get("passed", True) else "1/1/1"
        
        # Other gates
        gate_statuses = []
        gate_names = ["offset_variability", "cost_monotonicity", "capacity", "holdout_honesty", "determinism"]
        
        for gate_name in gate_names:
            gate_result = gate_results.get(gate_name, {})
            status = "PASS" if gate_result.get("passed", True) else "FAIL"
            gate_statuses.append(f"{gate_name.replace('_', ' ').title()} {status}")
        
        return f"Tripwires {tripwire_status} • {' • '.join(gate_statuses)}"
    
    def _format_artifacts_line(self, artifacts: Dict[str, Any]) -> str:
        """Format artifacts line for Slack summary."""
        required_artifacts = ["manifest.json", "metrics.json", "tripwire.json", "capacity_curve.csv", "cost_sweep.csv"]
        
        artifact_statuses = []
        for artifact_name in required_artifacts:
            if artifact_name in artifacts:
                artifact_statuses.append(artifact_name)
            else:
                artifact_statuses.append(f"❌{artifact_name}")
        
        return " | ".join(artifact_statuses)
    
    def post_to_slack(self, summary: Dict[str, Any], webhook_url: Optional[str] = None) -> bool:
        """Post summary to Slack (placeholder implementation)."""
        logger.info("📤 Posting to Slack...")
        
        if webhook_url:
            # Would implement actual Slack posting here
            logger.info(f"Would post to Slack: {summary['full_summary']}")
            return True
        else:
            logger.info("No Slack webhook configured, summary saved locally")
            return True


def main():
    """Test the daily Slack summary generator."""
    generator = DailySlackSummaryGenerator("pilot-20251017")
    
    # Create sample daily report
    sample_report = {
        "date": "2025-10-17",
        "pilot_tag": "pilot-20251017",
        "gate_results": {
            "tripwires": {"passed": True},
            "offset_variability": {"passed": True},
            "cost_monotonicity": {"passed": True},
            "capacity": {"passed": True},
            "holdout_honesty": {"passed": True},
            "ops_slos": {"passed": True},
            "determinism": {"passed": True}
        },
        "metrics": {
            "is_sharpe_ratio": 1.2,
            "oos_sharpe_ratio": 0.8,
            "information_ratio": 0.5,
            "max_drawdown": 0.08,
            "turnover": 0.25
        },
        "artifacts": {
            "manifest.json": {"status": "created"},
            "metrics.json": {"status": "created"},
            "tripwire.json": {"status": "created"},
            "capacity_curve.csv": {"status": "created"},
            "cost_sweep.csv": {"status": "created"}
        }
    }
    
    # Generate summary
    summary = generator.generate_daily_summary(sample_report)
    
    print("Daily Slack Summary:")
    print(summary["full_summary"])


if __name__ == "__main__":
    main()


















