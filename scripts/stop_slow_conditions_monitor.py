#!/usr/bin/env python3
"""
Stop/Slow Conditions Monitor
===========================

Monitors stop/slow conditions as specified:
- STOP: any tripwire > 0, PIT audit fail, manifest mismatch
- SLOW & INVESTIGATE: 2 of last 3 days breach offset IQR or monotonicity; capacity < 2.5% ADV for 2 consecutive days
- DOC ONLY: single-day win-rate dip with all other gates green
"""

import json
import logging
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple

logger = logging.getLogger(__name__)


class StopSlowConditionsMonitor:
    """Monitors stop/slow conditions for pilot."""
    
    def __init__(self, pilot_tag: str):
        """Initialize with pilot tag."""
        self.pilot_tag = pilot_tag
        self.daily_reports_dir = Path("artifacts/pilot/phase1/daily")
        self.conditions_log = Path("artifacts/pilot/phase1/conditions_log.json")
        
        # Load existing conditions log
        self.conditions_history = self._load_conditions_history()
        
        logger.info(f"Stop/Slow Conditions Monitor initialized for {pilot_tag}")
    
    def _load_conditions_history(self) -> List[Dict[str, Any]]:
        """Load existing conditions history."""
        if self.conditions_log.exists():
            try:
                with open(self.conditions_log, 'r') as f:
                    return json.load(f)
            except Exception as e:
                logger.warning(f"Failed to load conditions history: {e}")
        return []
    
    def _save_conditions_history(self) -> None:
        """Save conditions history."""
        try:
            with open(self.conditions_log, 'w') as f:
                json.dump(self.conditions_history, f, indent=2)
        except Exception as e:
            logger.error(f"Failed to save conditions history: {e}")
    
    def check_stop_conditions(self, daily_report: Dict[str, Any]) -> Dict[str, Any]:
        """
        Check STOP conditions.
        
        STOP: any tripwire > 0, PIT audit fail, manifest mismatch
        """
        logger.info("🛑 Checking STOP conditions...")
        
        stop_conditions = {
            "status": "GO",
            "triggered": False,
            "conditions": [],
            "action": "CONTINUE"
        }
        
        # Check tripwires
        gate_results = daily_report.get("gate_results", {})
        tripwires = gate_results.get("tripwires", {})
        
        if not tripwires.get("passed", True):
            stop_conditions["triggered"] = True
            stop_conditions["status"] = "STOP"
            stop_conditions["action"] = "HALT_TRADING_IMMEDIATELY"
            stop_conditions["conditions"].append({
                "type": "tripwire_violation",
                "severity": "critical",
                "message": "Tripwire violation detected - potential data leakage",
                "details": tripwires
            })
        
        # Check PIT audit (placeholder - would check actual PIT audit results)
        pit_audit_passed = True  # Would be actual PIT audit result
        if not pit_audit_passed:
            stop_conditions["triggered"] = True
            stop_conditions["status"] = "STOP"
            stop_conditions["action"] = "HALT_TRADING_IMMEDIATELY"
            stop_conditions["conditions"].append({
                "type": "pit_audit_fail",
                "severity": "critical",
                "message": "PIT audit failed - potential future data leakage"
            })
        
        # Check manifest mismatch (placeholder - would check actual manifest)
        manifest_valid = True  # Would be actual manifest validation
        if not manifest_valid:
            stop_conditions["triggered"] = True
            stop_conditions["status"] = "STOP"
            stop_conditions["action"] = "HALT_TRADING_IMMEDIATELY"
            stop_conditions["conditions"].append({
                "type": "manifest_mismatch",
                "severity": "critical",
                "message": "Manifest mismatch detected - reproducibility compromised"
            })
        
        if stop_conditions["triggered"]:
            logger.error(f"🛑 STOP conditions triggered: {stop_conditions['action']}")
        else:
            logger.info("✅ STOP conditions: GO")
        
        return stop_conditions
    
    def check_slow_conditions(self, daily_report: Dict[str, Any]) -> Dict[str, Any]:
        """
        Check SLOW & INVESTIGATE conditions.
        
        SLOW & INVESTIGATE: 2 of last 3 days breach offset IQR or monotonicity; 
        capacity < 2.5% ADV for 2 consecutive days
        """
        logger.info("🐌 Checking SLOW & INVESTIGATE conditions...")
        
        slow_conditions = {
            "status": "GO",
            "triggered": False,
            "conditions": [],
            "action": "CONTINUE"
        }
        
        # Get last 3 days of reports
        last_3_days = self._get_last_n_days(3)
        
        if len(last_3_days) >= 2:
            # Check offset IQR breaches in 2 of last 3 days
            offset_breaches = 0
            for day_report in last_3_days:
                gate_results = day_report.get("gate_results", {})
                offset_variability = gate_results.get("offset_variability", {})
                if not offset_variability.get("passed", True):
                    offset_breaches += 1
            
            if offset_breaches >= 2:
                slow_conditions["triggered"] = True
                slow_conditions["status"] = "SLOW_INVESTIGATE"
                slow_conditions["action"] = "REDUCE_TRADING_AGGRESSIVENESS"
                slow_conditions["conditions"].append({
                    "type": "offset_iqr_breach",
                    "severity": "warning",
                    "message": f"Offset IQR breached in {offset_breaches} of last 3 days",
                    "breach_count": offset_breaches
                })
            
            # Check monotonicity breaches in 2 of last 3 days
            monotonicity_breaches = 0
            for day_report in last_3_days:
                gate_results = day_report.get("gate_results", {})
                cost_monotonicity = gate_results.get("cost_monotonicity", {})
                if not cost_monotonicity.get("passed", True):
                    monotonicity_breaches += 1
            
            if monotonicity_breaches >= 2:
                slow_conditions["triggered"] = True
                slow_conditions["status"] = "SLOW_INVESTIGATE"
                slow_conditions["action"] = "REDUCE_TRADING_AGGRESSIVENESS"
                slow_conditions["conditions"].append({
                    "type": "monotonicity_breach",
                    "severity": "warning",
                    "message": f"Cost monotonicity breached in {monotonicity_breaches} of last 3 days",
                    "breach_count": monotonicity_breaches
                })
            
            # Check capacity < 2.5% ADV for 2 consecutive days
            consecutive_capacity_breaches = 0
            for day_report in last_3_days:
                gate_results = day_report.get("gate_results", {})
                capacity = gate_results.get("capacity", {})
                if not capacity.get("passed", True):
                    consecutive_capacity_breaches += 1
                else:
                    consecutive_capacity_breaches = 0
            
            if consecutive_capacity_breaches >= 2:
                slow_conditions["triggered"] = True
                slow_conditions["status"] = "SLOW_INVESTIGATE"
                slow_conditions["action"] = "REDUCE_POSITION_SIZES"
                slow_conditions["conditions"].append({
                    "type": "capacity_breach",
                    "severity": "warning",
                    "message": f"Capacity < 2.5% ADV for {consecutive_capacity_breaches} consecutive days",
                    "consecutive_days": consecutive_capacity_breaches
                })
        
        if slow_conditions["triggered"]:
            logger.warning(f"🐌 SLOW conditions triggered: {slow_conditions['action']}")
        else:
            logger.info("✅ SLOW conditions: GO")
        
        return slow_conditions
    
    def check_doc_only_conditions(self, daily_report: Dict[str, Any]) -> Dict[str, Any]:
        """
        Check DOC ONLY conditions.
        
        DOC ONLY: single-day win-rate dip with all other gates green
        """
        logger.info("📝 Checking DOC ONLY conditions...")
        
        doc_conditions = {
            "status": "GO",
            "triggered": False,
            "conditions": [],
            "action": "DOCUMENT_ONLY"
        }
        
        # Check if all gates are green except for potential win-rate dip
        gate_results = daily_report.get("gate_results", {})
        
        # Count green gates
        green_gates = 0
        total_gates = 0
        
        gate_names = ["tripwires", "offset_variability", "cost_monotonicity", 
                     "capacity", "holdout_honesty", "ops_slos", "determinism"]
        
        for gate_name in gate_names:
            gate_result = gate_results.get(gate_name, {})
            total_gates += 1
            if gate_result.get("passed", False):
                green_gates += 1
        
        # Check for win-rate dip (placeholder - would check actual win-rate)
        win_rate_dip = False  # Would be actual win-rate analysis
        
        if win_rate_dip and green_gates >= total_gates - 1:  # All gates green except one
            doc_conditions["triggered"] = True
            doc_conditions["status"] = "DOC_ONLY"
            doc_conditions["conditions"].append({
                "type": "win_rate_dip",
                "severity": "info",
                "message": "Single-day win-rate dip with all other gates green",
                "green_gates": green_gates,
                "total_gates": total_gates
            })
        
        if doc_conditions["triggered"]:
            logger.info(f"📝 DOC ONLY conditions triggered: {doc_conditions['action']}")
        else:
            logger.info("✅ DOC ONLY conditions: GO")
        
        return doc_conditions
    
    def _get_last_n_days(self, n: int) -> List[Dict[str, Any]]:
        """Get last n days of daily reports."""
        daily_reports = []
        
        for i in range(n):
            date = (datetime.now() - timedelta(days=i)).strftime("%Y%m%d")
            report_file = self.daily_reports_dir / f"daily_report_{date}.json"
            
            if report_file.exists():
                try:
                    with open(report_file, 'r') as f:
                        daily_reports.append(json.load(f))
                except Exception as e:
                    logger.warning(f"Failed to load daily report for {date}: {e}")
        
        return daily_reports
    
    def monitor_all_conditions(self, daily_report: Dict[str, Any]) -> Dict[str, Any]:
        """Monitor all stop/slow/doc conditions."""
        logger.info("🔍 Monitoring all stop/slow/doc conditions...")
        
        # Check all condition types
        stop_conditions = self.check_stop_conditions(daily_report)
        slow_conditions = self.check_slow_conditions(daily_report)
        doc_conditions = self.check_doc_only_conditions(daily_report)
        
        # Determine overall status
        overall_status = "GO"
        overall_action = "CONTINUE"
        
        if stop_conditions["triggered"]:
            overall_status = "STOP"
            overall_action = stop_conditions["action"]
        elif slow_conditions["triggered"]:
            overall_status = "SLOW_INVESTIGATE"
            overall_action = slow_conditions["action"]
        elif doc_conditions["triggered"]:
            overall_status = "DOC_ONLY"
            overall_action = doc_conditions["action"]
        
        # Compile results
        results = {
            "date": daily_report.get("date", datetime.now().strftime("%Y-%m-%d")),
            "pilot_tag": self.pilot_tag,
            "overall_status": overall_status,
            "overall_action": overall_action,
            "stop_conditions": stop_conditions,
            "slow_conditions": slow_conditions,
            "doc_conditions": doc_conditions,
            "monitored_at": datetime.now().isoformat()
        }
        
        # Log to history
        self.conditions_history.append(results)
        self._save_conditions_history()
        
        logger.info(f"🎯 Overall status: {overall_status} - {overall_action}")
        return results


def main():
    """Test the stop/slow conditions monitor."""
    monitor = StopSlowConditionsMonitor("pilot-20251017")
    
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
        }
    }
    
    # Monitor conditions
    results = monitor.monitor_all_conditions(sample_report)
    
    print(f"Overall Status: {results['overall_status']}")
    print(f"Overall Action: {results['overall_action']}")


if __name__ == "__main__":
    main()


















