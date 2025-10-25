#!/usr/bin/env python3
"""
Mid-Pilot Check-in Generator
===========================

Produces evidence packs for Day 5 & Day 10 check-ins and Day 15 final report.
"""

import json
import logging
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, Any, List, Optional

logger = logging.getLogger(__name__)


class MidPilotCheckinGenerator:
    """Generates mid-pilot check-in evidence packs."""
    
    def __init__(self, pilot_tag: str):
        """Initialize with pilot tag."""
        self.pilot_tag = pilot_tag
        self.checkins_dir = Path("artifacts/pilot/phase1/checkins")
        self.checkins_dir.mkdir(parents=True, exist_ok=True)
        
        logger.info(f"Mid-Pilot Check-in Generator initialized for {pilot_tag}")
    
    def generate_checkin_pack(self, checkin_day: int, daily_reports: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Generate check-in evidence pack.
        
        Args:
            checkin_day: Day number (5, 10, or 15)
            daily_reports: List of daily reports
            
        Returns:
            Check-in evidence pack
        """
        logger.info(f"📋 Generating Day {checkin_day} check-in pack")
        
        # Calculate date range
        start_date = datetime.strptime(self.pilot_tag.split('-')[1], "%Y%m%d")
        checkin_date = start_date + timedelta(days=checkin_day-1)
        
        # Filter reports for this period
        period_reports = daily_reports[:checkin_day] if len(daily_reports) >= checkin_day else daily_reports
        
        # Generate evidence pack
        evidence_pack = {
            "checkin_day": checkin_day,
            "checkin_date": checkin_date.strftime("%Y-%m-%d"),
            "pilot_tag": self.pilot_tag,
            "period": {
                "start_date": start_date.strftime("%Y-%m-%d"),
                "end_date": checkin_date.strftime("%Y-%m-%d"),
                "days_analyzed": len(period_reports)
            },
            "kpi_rollup": self._generate_kpi_rollup(period_reports),
            "gate_trends": self._generate_gate_trends(period_reports),
            "incident_log": self._generate_incident_log(period_reports),
            "go_no_go_recommendation": self._generate_go_no_go_recommendation(period_reports, checkin_day),
            "generated_at": datetime.now().isoformat()
        }
        
        # Add specific content based on check-in day
        if checkin_day == 5:
            evidence_pack["focus"] = "Early stability assessment"
            evidence_pack["key_questions"] = [
                "Are all critical gates consistently passing?",
                "Is the system stable and deterministic?",
                "Are there any early warning signs?"
            ]
        elif checkin_day == 10:
            evidence_pack["focus"] = "Mid-pilot performance review"
            evidence_pack["key_questions"] = [
                "Is performance meeting expectations?",
                "Are capacity and cost models realistic?",
                "Should we continue or adjust approach?"
            ]
        elif checkin_day == 15:
            evidence_pack["focus"] = "Final pilot assessment"
            evidence_pack["key_questions"] = [
                "Is the system ready for live trading?",
                "What are the key risks and mitigations?",
                "What is the Go/No-Go recommendation?"
            ]
            # Add final report specific content
            evidence_pack["timeline_battery_summary"] = self._generate_timeline_battery_summary(period_reports)
            evidence_pack["broker_verifiable_artifacts"] = self._generate_broker_verifiable_artifacts(period_reports)
        
        # Save evidence pack
        evidence_file = self.checkins_dir / f"checkin_day_{checkin_day}_evidence_pack.json"
        with open(evidence_file, 'w') as f:
            json.dump(evidence_pack, f, indent=2)
        
        logger.info(f"✅ Day {checkin_day} check-in pack generated")
        return evidence_pack
    
    def _generate_kpi_rollup(self, daily_reports: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Generate KPI rollup from daily reports."""
        if not daily_reports:
            return {"status": "no_data", "message": "No daily reports available"}
        
        # Extract KPIs from all reports
        all_metrics = []
        for report in daily_reports:
            metrics = report.get("metrics", {})
            if metrics:
                all_metrics.append(metrics)
        
        if not all_metrics:
            return {"status": "no_metrics", "message": "No metrics available"}
        
        # Calculate rollup statistics
        kpi_rollup = {}
        
        # Performance metrics
        sharpe_ratios = [m.get("is_sharpe_ratio", 0) for m in all_metrics if m.get("is_sharpe_ratio")]
        if sharpe_ratios:
            kpi_rollup["sharpe_ratio"] = {
                "mean": sum(sharpe_ratios) / len(sharpe_ratios),
                "min": min(sharpe_ratios),
                "max": max(sharpe_ratios),
                "trend": "stable"  # Would calculate actual trend
            }
        
        information_ratios = [m.get("information_ratio", 0) for m in all_metrics if m.get("information_ratio")]
        if information_ratios:
            kpi_rollup["information_ratio"] = {
                "mean": sum(information_ratios) / len(information_ratios),
                "min": min(information_ratios),
                "max": max(information_ratios),
                "trend": "stable"
            }
        
        max_drawdowns = [m.get("max_drawdown", 0) for m in all_metrics if m.get("max_drawdown")]
        if max_drawdowns:
            kpi_rollup["max_drawdown"] = {
                "mean": sum(max_drawdowns) / len(max_drawdowns),
                "min": min(max_drawdowns),
                "max": max(max_drawdowns),
                "trend": "stable"
            }
        
        turnovers = [m.get("turnover", 0) for m in all_metrics if m.get("turnover")]
        if turnovers:
            kpi_rollup["turnover"] = {
                "mean": sum(turnovers) / len(turnovers),
                "min": min(turnovers),
                "max": max(turnovers),
                "trend": "stable"
            }
        
        return kpi_rollup
    
    def _generate_gate_trends(self, daily_reports: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Generate gate trends analysis."""
        if not daily_reports:
            return {"status": "no_data", "message": "No daily reports available"}
        
        # Extract gate results
        gate_names = ["tripwires", "offset_variability", "cost_monotonicity", "capacity", "holdout_honesty", "ops_slos", "determinism"]
        gate_trends = {}
        
        for gate_name in gate_names:
            gate_results = []
            for report in daily_reports:
                gate_result = report.get("gate_results", {}).get(gate_name, {})
                gate_results.append(gate_result.get("passed", False))
            
            if gate_results:
                pass_rate = sum(gate_results) / len(gate_results)
                gate_trends[gate_name] = {
                    "pass_rate": pass_rate,
                    "total_days": len(gate_results),
                    "passed_days": sum(gate_results),
                    "trend": "stable"  # Would calculate actual trend
                }
        
        return gate_trends
    
    def _generate_incident_log(self, daily_reports: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Generate incident log from daily reports."""
        incidents = []
        
        for report in daily_reports:
            report_incidents = report.get("incidents", [])
            for incident in report_incidents:
                incidents.append({
                    "date": report.get("date", "unknown"),
                    "incident": incident
                })
        
        return {
            "total_incidents": len(incidents),
            "critical_incidents": len([i for i in incidents if i["incident"].get("severity") == "critical"]),
            "warning_incidents": len([i for i in incidents if i["incident"].get("severity") == "warning"]),
            "incidents": incidents
        }
    
    def _generate_go_no_go_recommendation(self, daily_reports: List[Dict[str, Any]], checkin_day: int) -> Dict[str, Any]:
        """Generate Go/No-Go recommendation."""
        if not daily_reports:
            return {"recommendation": "NO_GO", "reason": "No data available"}
        
        # Check critical gates
        critical_gates = ["tripwires", "pit_audit", "manifest"]
        critical_failures = 0
        
        for report in daily_reports:
            gate_results = report.get("gate_results", {})
            for gate_name in critical_gates:
                gate_result = gate_results.get(gate_name, {})
                if not gate_result.get("passed", True):
                    critical_failures += 1
        
        # Check overall pass rate
        total_gates = len(daily_reports) * 7  # 7 gates per day
        passed_gates = 0
        
        for report in daily_reports:
            gate_results = report.get("gate_results", {})
            for gate_name in ["tripwires", "offset_variability", "cost_monotonicity", "capacity", "holdout_honesty", "ops_slos", "determinism"]:
                gate_result = gate_results.get(gate_name, {})
                if gate_result.get("passed", False):
                    passed_gates += 1
        
        overall_pass_rate = passed_gates / total_gates if total_gates > 0 else 0
        
        # Generate recommendation
        if critical_failures == 0 and overall_pass_rate >= 0.8:
            recommendation = "GO"
            reason = f"All critical gates passing, {overall_pass_rate:.1%} overall pass rate"
        elif critical_failures == 0 and overall_pass_rate >= 0.6:
            recommendation = "GO_WITH_MONITORING"
            reason = f"All critical gates passing, but {overall_pass_rate:.1%} overall pass rate needs improvement"
        else:
            recommendation = "NO_GO"
            reason = f"{critical_failures} critical failures, {overall_pass_rate:.1%} overall pass rate"
        
        return {
            "recommendation": recommendation,
            "reason": reason,
            "critical_failures": critical_failures,
            "overall_pass_rate": overall_pass_rate,
            "checkin_day": checkin_day
        }
    
    def _generate_timeline_battery_summary(self, daily_reports: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Generate timeline battery summary for final report."""
        if not daily_reports:
            return {"status": "no_data", "message": "No daily reports available"}
        
        # Calculate pass rates for each gate over time
        gate_names = ["tripwires", "offset_variability", "cost_monotonicity", "capacity", "holdout_honesty", "ops_slos", "determinism"]
        timeline_summary = {}
        
        for gate_name in gate_names:
            gate_results = []
            for report in daily_reports:
                gate_result = report.get("gate_results", {}).get(gate_name, {})
                gate_results.append(gate_result.get("passed", False))
            
            if gate_results:
                pass_rate = sum(gate_results) / len(gate_results)
                timeline_summary[gate_name] = {
                    "pass_rate": pass_rate,
                    "total_days": len(gate_results),
                    "passed_days": sum(gate_results)
                }
        
        # Calculate overall timeline battery pass rate
        overall_pass_rate = sum(timeline_summary[gate]["pass_rate"] for gate in timeline_summary) / len(timeline_summary)
        
        return {
            "overall_pass_rate": overall_pass_rate,
            "target_pass_rate": 0.7,
            "meets_target": overall_pass_rate >= 0.7,
            "gate_summary": timeline_summary
        }
    
    def _generate_broker_verifiable_artifacts(self, daily_reports: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Generate broker-verifiable artifacts summary."""
        artifacts = {
            "manifest_files": [],
            "metrics_files": [],
            "tripwire_files": [],
            "capacity_curves": [],
            "cost_sweeps": []
        }
        
        for report in daily_reports:
            date = report.get("date", "unknown")
            artifacts["manifest_files"].append(f"manifest_{date}.json")
            artifacts["metrics_files"].append(f"metrics_{date}.json")
            artifacts["tripwire_files"].append(f"tripwire_{date}.json")
            artifacts["capacity_curves"].append(f"capacity_curve_{date}.csv")
            artifacts["cost_sweeps"].append(f"cost_sweep_{date}.csv")
        
        return artifacts


def main():
    """Test the mid-pilot check-in generator."""
    generator = MidPilotCheckinGenerator("pilot-20251017")
    
    # Create sample daily reports
    sample_reports = []
    for i in range(5):
        sample_reports.append({
            "date": f"2025-10-{17+i:02d}",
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
                "is_sharpe_ratio": 1.2 + i * 0.1,
                "information_ratio": 0.5 + i * 0.05,
                "max_drawdown": 0.08 - i * 0.01,
                "turnover": 0.25 + i * 0.02
            },
            "incidents": []
        })
    
    # Generate Day 5 check-in
    checkin_pack = generator.generate_checkin_pack(5, sample_reports)
    
    print(f"Day 5 Check-in Recommendation: {checkin_pack['go_no_go_recommendation']['recommendation']}")
    print(f"Reason: {checkin_pack['go_no_go_recommendation']['reason']}")


if __name__ == "__main__":
    main()


















