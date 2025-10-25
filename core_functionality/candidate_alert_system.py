"""
Candidate Alert System for Live Paper Trading
Monitors candidate count and generates alerts for unusual patterns
"""

import logging
import json
import io
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Any
from dataclasses import dataclass

logger = logging.getLogger(__name__)

def load_json(path: str) -> Any:
    """Load JSON with strict UTF-8 encoding."""
    with io.open(path, "r", encoding="utf-8") as f:
        return json.load(f)

def safe_load_json(path: str) -> Any:
    """Load JSON with lenient encoding (handles BOM/odd chars)."""
    with open(path, "rb") as f:
        raw = f.read().decode("utf-8", errors="replace")
    return json.loads(raw)

def save_json(obj: Any, path: str):
    """Save JSON with proper encoding."""
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)

@dataclass
class CandidateAlert:
    """Represents a candidate alert."""
    timestamp: str
    alert_type: str
    message: str
    severity: str
    candidate_count: int
    threshold: int
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert alert to dictionary for JSON serialization."""
        return {
            "timestamp": self.timestamp,
            "alert_type": self.alert_type,
            "message": self.message,
            "severity": self.severity,
            "candidate_count": self.candidate_count,
            "threshold": self.threshold
        }

class CandidateAlertSystem:
    """Monitors candidate count and generates alerts."""
    
    def __init__(self, results_dir: Path = Path("results")):
        self.results_dir = results_dir
        self.results_dir.mkdir(parents=True, exist_ok=True)
        self.alerts_file = self.results_dir / "candidate_alerts.json"
        
        # Alert thresholds
        self.MIN_CANDIDATES = 3  # Minimum expected candidates (K=5, but allow some flexibility)
        self.MAX_CANDIDATES = 10  # Maximum expected candidates (2x K=5)
        
        # Load existing alerts
        self.alerts = self._load_alerts()
    
    def _load_alerts(self) -> List[CandidateAlert]:
        """Load existing alerts from file with safe JSON parsing."""
        if not self.alerts_file.exists():
            return []
        
        try:
            alerts_data = load_json(str(self.alerts_file))
        except (FileNotFoundError, json.JSONDecodeError) as e:
            logger.warning(f"Failed to load alerts with strict parsing: {e}")
            try:
                alerts_data = safe_load_json(str(self.alerts_file))
            except Exception as e2:
                logger.error(f"Failed to load alerts with lenient parsing: {e2}")
                return []
        
        alerts = []
        for alert_data in alerts_data:
            try:
                alert = CandidateAlert(
                    timestamp=alert_data["timestamp"],
                    alert_type=alert_data["alert_type"],
                    message=alert_data["message"],
                    severity=alert_data["severity"],
                    candidate_count=alert_data["candidate_count"],
                    threshold=alert_data["threshold"]
                )
                alerts.append(alert)
            except KeyError as e:
                logger.warning(f"Skipping malformed alert: missing field {e}")
                continue
            
        return alerts
    
    def _save_alerts(self):
        """Save alerts to file with proper encoding."""
        try:
            alerts_data = [alert.to_dict() for alert in self.alerts]
            save_json(alerts_data, str(self.alerts_file))
        except Exception as e:
            logger.error(f"Failed to save alerts: {e}")
    
    def check_candidate_count(self, signal_data: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Check candidate count and generate alerts if needed.
        
        Args:
            signal_data: List of signal data dictionaries
            
        Returns:
            dict: Alert check results
        """
        candidate_count = len(signal_data)
        alerts_generated = []
        
        # Check for low candidate count
        if candidate_count < self.MIN_CANDIDATES:
            alert = CandidateAlert(
                timestamp=datetime.now().isoformat(),
                alert_type="low_candidates",
                message=f"Candidate count ({candidate_count}) below minimum threshold ({self.MIN_CANDIDATES})",
                severity="WARNING",
                candidate_count=candidate_count,
                threshold=self.MIN_CANDIDATES
            )
            alerts_generated.append(alert)
            self.alerts.append(alert)
            logger.warning(f"LOW CANDIDATES ALERT: {alert.message}")
        
        # Check for high candidate count
        elif candidate_count > self.MAX_CANDIDATES:
            alert = CandidateAlert(
                timestamp=datetime.now().isoformat(),
                alert_type="high_candidates",
                message=f"Candidate count ({candidate_count}) above maximum threshold ({self.MAX_CANDIDATES})",
                severity="WARNING",
                candidate_count=candidate_count,
                threshold=self.MAX_CANDIDATES
            )
            alerts_generated.append(alert)
            self.alerts.append(alert)
            logger.warning(f"HIGH CANDIDATES ALERT: {alert.message}")
        
        # Check for zero candidates (critical)
        if candidate_count == 0:
            alert = CandidateAlert(
                timestamp=datetime.now().isoformat(),
                alert_type="zero_candidates",
                message="No candidates generated - potential system failure",
                severity="CRITICAL",
                candidate_count=candidate_count,
                threshold=1
            )
            alerts_generated.append(alert)
            self.alerts.append(alert)
            logger.critical(f"ZERO CANDIDATES ALERT: {alert.message}")
        
        # Save alerts if any were generated
        if alerts_generated:
            self._save_alerts()
        
        # Generate summary
        result = {
            "candidate_count": candidate_count,
            "min_threshold": self.MIN_CANDIDATES,
            "max_threshold": self.MAX_CANDIDATES,
            "alerts_generated": len(alerts_generated),
            "status": "OK" if not alerts_generated else "ALERT",
            "alerts": [alert.to_dict() for alert in alerts_generated]
        }
        
        return result
    
    def get_recent_alerts(self, hours: int = 24) -> List[CandidateAlert]:
        """Get alerts from the last N hours."""
        cutoff_time = datetime.now().timestamp() - (hours * 3600)
        
        recent_alerts = []
        for alert in self.alerts:
            alert_time = datetime.fromisoformat(alert.timestamp).timestamp()
            if alert_time >= cutoff_time:
                recent_alerts.append(alert)
        
        return recent_alerts
    
    def clear_alerts(self, alert_type: str = None):
        """Clear alerts, optionally filtered by type."""
        if alert_type:
            self.alerts = [alert for alert in self.alerts if alert.alert_type != alert_type]
        else:
            self.alerts = []
        
        self._save_alerts()
        logger.info(f"Cleared alerts (type: {alert_type or 'all'})")
    
    def get_alert_summary(self) -> Dict[str, Any]:
        """Get summary of all alerts."""
        if not self.alerts:
            return {
                "total_alerts": 0,
                "by_type": {},
                "by_severity": {},
                "recent_alerts_24h": 0
            }
        
        # Count by type
        by_type = {}
        for alert in self.alerts:
            by_type[alert.alert_type] = by_type.get(alert.alert_type, 0) + 1
        
        # Count by severity
        by_severity = {}
        for alert in self.alerts:
            by_severity[alert.severity] = by_severity.get(alert.severity, 0) + 1
        
        # Count recent alerts
        recent_alerts = self.get_recent_alerts(24)
        
        return {
            "total_alerts": len(self.alerts),
            "by_type": by_type,
            "by_severity": by_severity,
            "recent_alerts_24h": len(recent_alerts)
        }

if __name__ == "__main__":
    # Test the candidate alert system
    alert_system = CandidateAlertSystem()
    
    # Test with different candidate counts
    test_cases = [
        [],  # Zero candidates
        [{"symbol": "A"}, {"symbol": "B"}],  # Low candidates
        [{"symbol": f"S{i}"} for i in range(3)],  # Normal candidates
        [{"symbol": f"S{i}"} for i in range(12)],  # High candidates
    ]
    
    print("Testing Candidate Alert System:")
    print("=" * 50)
    
    for i, test_data in enumerate(test_cases):
        print(f"\nTest Case {i+1}: {len(test_data)} candidates")
        result = alert_system.check_candidate_count(test_data)
        print(f"  Status: {result['status']}")
        print(f"  Alerts Generated: {result['alerts_generated']}")
        if result['alerts']:
            for alert in result['alerts']:
                print(f"    - {alert['severity']}: {alert['message']}")
    
    # Show alert summary
    print(f"\nAlert Summary:")
    summary = alert_system.get_alert_summary()
    print(f"  Total Alerts: {summary['total_alerts']}")
    print(f"  By Type: {summary['by_type']}")
    print(f"  By Severity: {summary['by_severity']}")
    print(f"  Recent (24h): {summary['recent_alerts_24h']}")
