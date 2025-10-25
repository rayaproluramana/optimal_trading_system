#!/usr/bin/env python3
"""
Candidate Count Alert System
Monitors flow and alerts when candidate count is outside expected range
"""

import pandas as pd
import numpy as np
import json
import logging
from pathlib import Path
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional, Tuple
from dataclasses import dataclass
from enum import Enum

# Setup logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class AlertSeverity(Enum):
    INFO = "INFO"
    WARNING = "WARNING"
    CRITICAL = "CRITICAL"

@dataclass
class CandidateAlert:
    timestamp: datetime
    severity: AlertSeverity
    message: str
    candidate_count: int
    expected_range: Tuple[int, int]
    context: Dict[str, Any]

class CandidateAlertSystem:
    def __init__(self, results_dir: Path = Path("results"), 
                 k_threshold: int = 3, max_multiplier: float = 2.0):
        self.results_dir = results_dir
        self.k_threshold = k_threshold
        self.max_multiplier = max_multiplier
        self.alert_history_file = results_dir / "candidate_alerts.json"
        self.alert_history = self._load_alert_history()
    
    def _load_alert_history(self) -> List[Dict[str, Any]]:
        """Load alert history"""
        if self.alert_history_file.exists():
            with open(self.alert_history_file, 'r', encoding='utf-8') as f:
                return json.load(f)
        return []
    
    def _save_alert_history(self):
        """Save alert history"""
        with open(self.alert_history_file, 'w', encoding='utf-8') as f:
            json.dump(self.alert_history, f, indent=2, ensure_ascii=True, default=str)
    
    def check_candidate_count(self, candidate_count: int, 
                            signal_data: Dict[str, Any]) -> Optional[CandidateAlert]:
        """
        Check candidate count and generate alert if needed.
        
        Args:
            candidate_count: Number of candidates generated
            signal_data: Additional signal data for context
            
        Returns:
            CandidateAlert if alert needed, None otherwise
        """
        # Calculate expected range
        expected_min = self.k_threshold
        expected_max = int(self.k_threshold * self.max_multiplier)
        expected_range = (expected_min, expected_max)
        
        # Determine alert severity and message
        alert = None
        
        if candidate_count < expected_min:
            # Too few candidates
            severity = AlertSeverity.CRITICAL if candidate_count == 0 else AlertSeverity.WARNING
            message = f"Candidate count {candidate_count} below minimum threshold {expected_min}"
            
            alert = CandidateAlert(
                timestamp=datetime.now(),
                severity=severity,
                message=message,
                candidate_count=candidate_count,
                expected_range=expected_range,
                context=signal_data
            )
            
        elif candidate_count > expected_max:
            # Too many candidates
            severity = AlertSeverity.WARNING
            message = f"Candidate count {candidate_count} exceeds maximum threshold {expected_max}"
            
            alert = CandidateAlert(
                timestamp=datetime.now(),
                severity=severity,
                message=message,
                candidate_count=candidate_count,
                expected_range=expected_range,
                context=signal_data
            )
        
        # Save alert to history if generated
        if alert:
            self._save_alert(alert)
            logger.warning(f"Candidate Alert [{alert.severity.value}]: {alert.message}")
        
        return alert
    
    def _save_alert(self, alert: CandidateAlert):
        """Save alert to history"""
        alert_data = {
            "timestamp": alert.timestamp.isoformat(),
            "severity": alert.severity.value,
            "message": alert.message,
            "candidate_count": alert.candidate_count,
            "expected_range": alert.expected_range,
            "context": alert.context
        }
        
        self.alert_history.append(alert_data)
        self._save_alert_history()
    
    def analyze_candidate_trends(self, days: int = 7) -> Dict[str, Any]:
        """Analyze candidate count trends over recent days"""
        logger.info(f"Analyzing candidate trends over last {days} days...")
        
        # Load recent ops snapshots
        snapshot_files = list(self.results_dir.glob("ops_snapshot_*.json"))
        if len(snapshot_files) < days:
            return {"error": f"Insufficient data: only {len(snapshot_files)} snapshots available"}
        
        # Get recent snapshots
        recent_snapshots = sorted(snapshot_files)[-days:]
        
        candidate_counts = []
        dates = []
        
        for snapshot_file in recent_snapshots:
            with open(snapshot_file, 'r', encoding='utf-8') as f:
                snapshot = json.load(f)
            
            signal_metrics = snapshot.get("signal_metrics", {})
            candidate_count = signal_metrics.get("candidates_count", 0)
            candidate_counts.append(candidate_count)
            dates.append(snapshot.get("date", "unknown"))
        
        # Analyze trends
        if not candidate_counts:
            return {"error": "No candidate count data found"}
        
        candidate_array = np.array(candidate_counts)
        
        analysis = {
            "period_days": days,
            "dates": dates,
            "candidate_counts": candidate_counts,
            "statistics": {
                "mean": float(candidate_array.mean()),
                "median": float(np.median(candidate_array)),
                "std": float(candidate_array.std()),
                "min": int(candidate_array.min()),
                "max": int(candidate_array.max()),
                "below_threshold": int((candidate_array < self.k_threshold).sum()),
                "above_max": int((candidate_array > self.k_threshold * self.max_multiplier).sum())
            },
            "trends": {
                "increasing": self._detect_trend(candidate_counts, "increasing"),
                "decreasing": self._detect_trend(candidate_counts, "decreasing"),
                "stable": self._detect_trend(candidate_counts, "stable")
            },
            "alerts_generated": self._count_recent_alerts(days)
        }
        
        return analysis
    
    def _detect_trend(self, values: List[int], trend_type: str) -> bool:
        """Detect if values show a specific trend"""
        if len(values) < 3:
            return False
        
        values_array = np.array(values)
        
        if trend_type == "increasing":
            return np.all(np.diff(values_array) >= 0)
        elif trend_type == "decreasing":
            return np.all(np.diff(values_array) <= 0)
        elif trend_type == "stable":
            return np.std(values_array) < 1.0  # Low variance
        else:
            return False
    
    def _count_recent_alerts(self, days: int) -> int:
        """Count alerts generated in recent days"""
        cutoff_date = datetime.now() - timedelta(days=days)
        
        count = 0
        for alert in self.alert_history:
            alert_time = datetime.fromisoformat(alert["timestamp"])
            if alert_time >= cutoff_date:
                count += 1
        
        return count
    
    def get_flow_health_score(self) -> Dict[str, Any]:
        """Calculate overall flow health score"""
        # Analyze recent trends
        trend_analysis = self.analyze_candidate_trends(days=7)
        
        if "error" in trend_analysis:
            return {"error": trend_analysis["error"]}
        
        stats = trend_analysis["statistics"]
        
        # Calculate health score (0-100)
        health_score = 100
        
        # Penalize for counts below threshold
        below_threshold_pct = stats["below_threshold"] / trend_analysis["period_days"]
        health_score -= below_threshold_pct * 30
        
        # Penalize for counts above max
        above_max_pct = stats["above_max"] / trend_analysis["period_days"]
        health_score -= above_max_pct * 20
        
        # Penalize for high variance
        if stats["std"] > 2.0:
            health_score -= 20
        
        # Bonus for stable trend
        if trend_analysis["trends"]["stable"]:
            health_score += 10
        
        health_score = max(0, min(100, health_score))
        
        # Determine health status
        if health_score >= 80:
            status = "EXCELLENT"
        elif health_score >= 60:
            status = "GOOD"
        elif health_score >= 40:
            status = "FAIR"
        else:
            status = "POOR"
        
        return {
            "health_score": health_score,
            "status": status,
            "trend_analysis": trend_analysis,
            "recommendations": self._generate_recommendations(stats, trend_analysis)
        }
    
    def _generate_recommendations(self, stats: Dict[str, Any], 
                                trend_analysis: Dict[str, Any]) -> List[str]:
        """Generate recommendations based on analysis"""
        recommendations = []
        
        if stats["below_threshold"] > 0:
            recommendations.append("Consider lowering breakout score threshold or volume threshold")
            recommendations.append("Check if adaptive volume gate is needed for chop markets")
        
        if stats["above_max"] > 0:
            recommendations.append("Consider tightening quality gates to reduce candidate count")
            recommendations.append("Review regime strength threshold for better filtering")
        
        if stats["std"] > 2.0:
            recommendations.append("High variance in candidate count - investigate market regime changes")
        
        if trend_analysis["trends"]["decreasing"]:
            recommendations.append("Declining trend detected - monitor for potential system degradation")
        
        if not recommendations:
            recommendations.append("Flow health is good - continue monitoring")
        
        return recommendations
    
    def create_flow_report(self) -> str:
        """Create comprehensive flow health report"""
        health_score = self.get_flow_health_score()
        
        if "error" in health_score:
            return f"Error generating flow report: {health_score['error']}"
        
        report = []
        report.append("="*60)
        report.append("CANDIDATE FLOW HEALTH REPORT")
        report.append("="*60)
        report.append(f"Report Time: {datetime.now().isoformat()}")
        report.append(f"K Threshold: {self.k_threshold}")
        report.append(f"Max Multiplier: {self.max_multiplier}")
        
        # Health Score
        report.append(f"\nFlow Health Score: {health_score['health_score']:.1f}/100")
        report.append(f"Status: {health_score['status']}")
        
        # Statistics
        stats = health_score["trend_analysis"]["statistics"]
        report.append(f"\nRecent Statistics (7 days):")
        report.append(f"  Mean Candidates: {stats['mean']:.1f}")
        report.append(f"  Median Candidates: {stats['median']:.1f}")
        report.append(f"  Std Deviation: {stats['std']:.1f}")
        report.append(f"  Range: {stats['min']}-{stats['max']}")
        report.append(f"  Below Threshold: {stats['below_threshold']} days")
        report.append(f"  Above Max: {stats['above_max']} days")
        
        # Trends
        trends = health_score["trend_analysis"]["trends"]
        report.append(f"\nTrends:")
        report.append(f"  Increasing: {trends['increasing']}")
        report.append(f"  Decreasing: {trends['decreasing']}")
        report.append(f"  Stable: {trends['stable']}")
        
        # Alerts
        report.append(f"\nRecent Alerts: {health_score['trend_analysis']['alerts_generated']}")
        
        # Recommendations
        report.append(f"\nRecommendations:")
        for rec in health_score["recommendations"]:
            report.append(f"  - {rec}")
        
        report.append("="*60)
        
        return "\n".join(report)
    
    def print_recent_alerts(self, days: int = 7):
        """Print recent alerts"""
        cutoff_date = datetime.now() - timedelta(days=days)
        
        recent_alerts = [
            alert for alert in self.alert_history
            if datetime.fromisoformat(alert["timestamp"]) >= cutoff_date
        ]
        
        if not recent_alerts:
            print(f"No alerts in the last {days} days")
            return
        
        print(f"\nRecent Alerts (last {days} days):")
        print("-" * 40)
        
        for alert in recent_alerts[-10:]:  # Show last 10
            print(f"[{alert['severity']}] {alert['timestamp']}")
            print(f"  {alert['message']}")
            print(f"  Count: {alert['candidate_count']}, Expected: {alert['expected_range']}")
            print()

def main():
    import sys
    
    alert_system = CandidateAlertSystem()
    
    if len(sys.argv) > 1:
        command = sys.argv[1]
        
        if command == "check":
            candidate_count = int(sys.argv[2]) if len(sys.argv) > 2 else 0
            signal_data = {"total_signals": 100, "pass_rate": 0.1}  # Mock data
            alert = alert_system.check_candidate_count(candidate_count, signal_data)
            if alert:
                print(f"Alert: {alert.message}")
            else:
                print("No alert needed")
        
        elif command == "analyze":
            days = int(sys.argv[2]) if len(sys.argv) > 2 else 7
            analysis = alert_system.analyze_candidate_trends(days)
            print(json.dumps(analysis, indent=2, ensure_ascii=True, default=str))
        
        elif command == "health":
            health = alert_system.get_flow_health_score()
            print(json.dumps(health, indent=2, ensure_ascii=True, default=str))
        
        elif command == "report":
            report = alert_system.create_flow_report()
            print(report)
        
        elif command == "alerts":
            days = int(sys.argv[2]) if len(sys.argv) > 2 else 7
            alert_system.print_recent_alerts(days)
        
        else:
            print("Usage: python candidate_alert_system.py [check|analyze|health|report|alerts] [args]")
    else:
        # Default: show flow report
        report = alert_system.create_flow_report()
        print(report)

if __name__ == "__main__":
    main()
