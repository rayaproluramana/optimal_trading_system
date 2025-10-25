#!/usr/bin/env python3
"""
Stoplight Tracker
================

7-column stoplight tracker per day (PASS/FAIL/INCOMPLETE).
Aims for ≥ 80% daily and 100% critical (tripwires, PIT, manifest).
"""

import json
import logging
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, Any, List, Optional

logger = logging.getLogger(__name__)


class StoplightTracker:
    """7-gate stoplight tracker for pilot monitoring."""
    
    def __init__(self, pilot_tag: str):
        """Initialize with pilot tag."""
        self.pilot_tag = pilot_tag
        self.tracker_dir = Path("artifacts/pilot/phase1/stoplight_tracker")
        self.tracker_dir.mkdir(parents=True, exist_ok=True)
        
        # Define gates
        self.gates = [
            "tripwires",
            "pit_audit", 
            "manifest",
            "offset_variability",
            "cost_monotonicity",
            "capacity",
            "determinism"
        ]
        
        # Critical gates (must be 100%)
        self.critical_gates = ["tripwires", "pit_audit", "manifest"]
        
        # Load existing tracker data
        self.tracker_data = self._load_tracker_data()
        
        logger.info(f"Stoplight Tracker initialized for {pilot_tag}")
        logger.info(f"Gates: {', '.join(self.gates)}")
        logger.info(f"Critical gates: {', '.join(self.critical_gates)}")
    
    def _load_tracker_data(self) -> List[Dict[str, Any]]:
        """Load existing tracker data."""
        tracker_file = self.tracker_dir / "stoplight_tracker.json"
        if tracker_file.exists():
            try:
                with open(tracker_file, 'r') as f:
                    return json.load(f)
            except Exception as e:
                logger.warning(f"Failed to load tracker data: {e}")
        return []
    
    def _save_tracker_data(self) -> None:
        """Save tracker data."""
        try:
            tracker_file = self.tracker_dir / "stoplight_tracker.json"
            with open(tracker_file, 'w') as f:
                json.dump(self.tracker_data, f, indent=2)
        except Exception as e:
            logger.error(f"Failed to save tracker data: {e}")
    
    def add_daily_entry(self, date: str, gate_results: Dict[str, Any]) -> Dict[str, Any]:
        """
        Add daily entry to stoplight tracker.
        
        Args:
            date: Trading date (YYYY-MM-DD)
            gate_results: Results from all gates
            
        Returns:
            Daily tracker entry with status
        """
        logger.info(f"📊 Adding daily stoplight entry for {date}")
        
        # Create daily entry
        daily_entry = {
            "date": date,
            "pilot_tag": self.pilot_tag,
            "gates": {},
            "overall_status": "UNKNOWN",
            "daily_pass_rate": 0.0,
            "critical_pass_rate": 0.0,
            "added_at": datetime.now().isoformat()
        }
        
        # Process each gate
        gate_statuses = []
        critical_statuses = []
        
        for gate_name in self.gates:
            gate_result = gate_results.get(gate_name, {})
            
            # Determine status
            if gate_result.get("passed", False):
                status = "PASS"
            elif gate_result.get("incomplete", False):
                status = "INCOMPLETE"
            else:
                status = "FAIL"
            
            daily_entry["gates"][gate_name] = {
                "status": status,
                "passed": gate_result.get("passed", False),
                "incomplete": gate_result.get("incomplete", False),
                "details": gate_result
            }
            
            gate_statuses.append(status)
            
            if gate_name in self.critical_gates:
                critical_statuses.append(status)
        
        # Calculate pass rates
        daily_pass_count = sum(1 for status in gate_statuses if status == "PASS")
        daily_pass_rate = daily_pass_count / len(self.gates)
        
        critical_pass_count = sum(1 for status in critical_statuses if status == "PASS")
        critical_pass_rate = critical_pass_count / len(self.critical_gates) if self.critical_gates else 1.0
        
        daily_entry["daily_pass_rate"] = daily_pass_rate
        daily_entry["critical_pass_rate"] = critical_pass_rate
        
        # Determine overall status
        if critical_pass_rate == 1.0 and daily_pass_rate >= 0.8:
            daily_entry["overall_status"] = "GO"
        elif critical_pass_rate == 1.0 and daily_pass_rate >= 0.6:
            daily_entry["overall_status"] = "INVESTIGATE"
        else:
            daily_entry["overall_status"] = "STOP"
        
        # Add to tracker data
        self.tracker_data.append(daily_entry)
        self._save_tracker_data()
        
        logger.info(f"✅ Daily entry added: {daily_entry['overall_status']} (Daily: {daily_pass_rate:.1%}, Critical: {critical_pass_rate:.1%})")
        return daily_entry
    
    def get_tracker_summary(self, days: int = 7) -> Dict[str, Any]:
        """Get tracker summary for last N days."""
        logger.info(f"📈 Getting tracker summary for last {days} days")
        
        # Get last N days
        recent_entries = self.tracker_data[-days:] if len(self.tracker_data) >= days else self.tracker_data
        
        if not recent_entries:
            return {
                "status": "no_data",
                "message": "No tracker data available",
                "days_analyzed": 0
            }
        
        # Calculate statistics
        daily_pass_rates = [entry["daily_pass_rate"] for entry in recent_entries]
        critical_pass_rates = [entry["critical_pass_rate"] for entry in recent_entries]
        
        overall_statuses = [entry["overall_status"] for entry in recent_entries]
        
        # Gate-level statistics
        gate_stats = {}
        for gate_name in self.gates:
            gate_statuses = [entry["gates"][gate_name]["status"] for entry in recent_entries]
            gate_stats[gate_name] = {
                "pass_count": sum(1 for status in gate_statuses if status == "PASS"),
                "fail_count": sum(1 for status in gate_statuses if status == "FAIL"),
                "incomplete_count": sum(1 for status in gate_statuses if status == "INCOMPLETE"),
                "pass_rate": sum(1 for status in gate_statuses if status == "PASS") / len(gate_statuses),
                "is_critical": gate_name in self.critical_gates
            }
        
        summary = {
            "days_analyzed": len(recent_entries),
            "date_range": {
                "start": recent_entries[0]["date"],
                "end": recent_entries[-1]["date"]
            },
            "overall_stats": {
                "avg_daily_pass_rate": sum(daily_pass_rates) / len(daily_pass_rates),
                "avg_critical_pass_rate": sum(critical_pass_rates) / len(critical_pass_rates),
                "go_days": sum(1 for status in overall_statuses if status == "GO"),
                "investigate_days": sum(1 for status in overall_statuses if status == "INVESTIGATE"),
                "stop_days": sum(1 for status in overall_statuses if status == "STOP")
            },
            "gate_stats": gate_stats,
            "recent_entries": recent_entries,
            "generated_at": datetime.now().isoformat()
        }
        
        logger.info(f"📊 Tracker summary: {summary['overall_stats']['avg_daily_pass_rate']:.1%} daily, {summary['overall_stats']['avg_critical_pass_rate']:.1%} critical")
        return summary
    
    def get_stoplight_matrix(self) -> List[List[str]]:
        """Get stoplight matrix (rows=days, columns=gates)."""
        logger.info("🔍 Generating stoplight matrix")
        
        matrix = []
        
        # Header row
        header = ["Date"] + [gate.replace("_", " ").title() for gate in self.gates]
        matrix.append(header)
        
        # Data rows
        for entry in self.tracker_data:
            row = [entry["date"]]
            for gate_name in self.gates:
                status = entry["gates"][gate_name]["status"]
                # Use emoji for visual clarity
                if status == "PASS":
                    row.append("🟢")
                elif status == "FAIL":
                    row.append("🔴")
                else:  # INCOMPLETE
                    row.append("🟡")
            matrix.append(row)
        
        return matrix
    
    def check_trends(self) -> Dict[str, Any]:
        """Check for concerning trends."""
        logger.info("📈 Checking stoplight trends")
        
        if len(self.tracker_data) < 3:
            return {"status": "insufficient_data", "message": "Need at least 3 days of data"}
        
        # Get last 3 days
        last_3_days = self.tracker_data[-3:]
        
        trends = {
            "status": "stable",
            "concerns": [],
            "improvements": []
        }
        
        # Check for declining daily pass rate
        daily_rates = [entry["daily_pass_rate"] for entry in last_3_days]
        if daily_rates[0] > daily_rates[1] > daily_rates[2]:
            trends["concerns"].append({
                "type": "declining_daily_pass_rate",
                "message": f"Daily pass rate declining: {daily_rates[0]:.1%} → {daily_rates[2]:.1%}"
            })
        
        # Check for critical gate failures
        critical_failures = 0
        for entry in last_3_days:
            for gate_name in self.critical_gates:
                if entry["gates"][gate_name]["status"] == "FAIL":
                    critical_failures += 1
        
        if critical_failures > 0:
            trends["concerns"].append({
                "type": "critical_gate_failures",
                "message": f"{critical_failures} critical gate failures in last 3 days"
            })
        
        # Check for improvements
        if daily_rates[0] < daily_rates[1] < daily_rates[2]:
            trends["improvements"].append({
                "type": "improving_daily_pass_rate",
                "message": f"Daily pass rate improving: {daily_rates[0]:.1%} → {daily_rates[2]:.1%}"
            })
        
        # Determine overall trend status
        if trends["concerns"]:
            trends["status"] = "concerning"
        elif trends["improvements"]:
            trends["status"] = "improving"
        
        logger.info(f"📊 Trend analysis: {trends['status']}")
        return trends


def main():
    """Test the stoplight tracker."""
    tracker = StoplightTracker("pilot-20251017")
    
    # Create sample gate results
    sample_gate_results = {
        "tripwires": {"passed": True},
        "pit_audit": {"passed": True},
        "manifest": {"passed": True},
        "offset_variability": {"passed": True},
        "cost_monotonicity": {"passed": True},
        "capacity": {"passed": True},
        "determinism": {"passed": True}
    }
    
    # Add daily entry
    entry = tracker.add_daily_entry("2025-10-17", sample_gate_results)
    
    print(f"Daily Entry Status: {entry['overall_status']}")
    print(f"Daily Pass Rate: {entry['daily_pass_rate']:.1%}")
    print(f"Critical Pass Rate: {entry['critical_pass_rate']:.1%}")
    
    # Get summary
    summary = tracker.get_tracker_summary(7)
    print(f"Average Daily Pass Rate: {summary['overall_stats']['avg_daily_pass_rate']:.1%}")


if __name__ == "__main__":
    main()


















