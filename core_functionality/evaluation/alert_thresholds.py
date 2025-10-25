"""
Alert thresholds for monitoring system health and performance degradation.

This module provides automated monitoring of key metrics with configurable
thresholds for alerts and automatic risk management actions.
"""

import pandas as pd
import numpy as np
from typing import Dict, Any, Optional, List, Tuple
import logging
from dataclasses import dataclass
from enum import Enum

logger = logging.getLogger(__name__)

class AlertLevel(Enum):
    """Alert severity levels."""
    INFO = "INFO"
    WARNING = "WARNING"
    CRITICAL = "CRITICAL"

@dataclass
class AlertThreshold:
    """Configuration for alert thresholds."""
    metric_name: str
    threshold_value: float
    comparison: str  # "lt", "gt", "eq", "ne"
    alert_level: AlertLevel
    action: Optional[str] = None  # Action to take when threshold is breached

class MonitoringConfig:
    """Configuration for monitoring system."""
    
    def __init__(self):
        # Performance thresholds
        self.psr_threshold = 0.9  # Probabilistic Sharpe Ratio
        self.dsr_threshold = 0.5  # Deflated Sharpe Ratio
        self.nw_sr_threshold = 0.0  # Newey-West Sharpe Ratio
        
        # Calibration thresholds
        self.ece_threshold = 0.08  # Expected Calibration Error
        self.brier_increase_threshold = 0.25  # Brier score increase vs backtest
        
        # Data freshness thresholds
        self.data_freshness_minutes = 5  # Maximum age of feature/signal snapshots
        
        # Drift detection thresholds
        self.psi_threshold = 0.2  # Population Stability Index
        self.drift_consecutive_days = 3  # Days of consecutive drift before alert
        
        # Risk management actions
        self.leverage_cut_pct = 0.5  # Cut leverage by this percentage
        self.paper_mode_threshold = 0.0  # Switch to paper mode below this SR

class PerformanceMonitor:
    """Monitor performance metrics and trigger alerts."""
    
    def __init__(self, config: Optional[MonitoringConfig] = None):
        self.config = config or MonitoringConfig()
        self.alert_history: List[Dict[str, Any]] = []
        self.metric_history: List[Dict[str, Any]] = []
    
    def check_performance_thresholds(self, metrics: Dict[str, float], 
                                   lookback_days: int = 20) -> List[Dict[str, Any]]:
        """
        Check performance metrics against thresholds.
        
        Args:
            metrics: Dictionary of current metrics
            lookback_days: Days to look back for rolling calculations
            
        Returns:
            List of triggered alerts
        """
        alerts = []
        
        # Check PSR threshold
        psr = metrics.get("psr", 0.0)
        if psr < self.config.psr_threshold:
            alerts.append({
                "level": AlertLevel.WARNING,
                "metric": "PSR",
                "value": psr,
                "threshold": self.config.psr_threshold,
                "message": f"PSR ({psr:.3f}) below threshold ({self.config.psr_threshold})",
                "action": f"Cut leverage by {self.config.leverage_cut_pct*100:.0f}%"
            })
        
        # Check DSR threshold
        dsr = metrics.get("dsr", 0.0)
        if dsr < self.config.dsr_threshold:
            alerts.append({
                "level": AlertLevel.WARNING,
                "metric": "DSR",
                "value": dsr,
                "threshold": self.config.dsr_threshold,
                "message": f"DSR ({dsr:.3f}) below threshold ({self.config.dsr_threshold})",
                "action": f"Cut leverage by {self.config.leverage_cut_pct*100:.0f}%"
            })
        
        # Check Newey-West Sharpe Ratio
        nw_sr = metrics.get("nw_sharpe", 0.0)
        if nw_sr < self.config.nw_sr_threshold:
            alerts.append({
                "level": AlertLevel.CRITICAL,
                "metric": "NW_Sharpe",
                "value": nw_sr,
                "threshold": self.config.nw_sr_threshold,
                "message": f"Newey-West SR ({nw_sr:.3f}) below threshold ({self.config.nw_sr_threshold})",
                "action": "Switch to paper mode"
            })
        
        return alerts
    
    def check_calibration_thresholds(self, calibration_metrics: Dict[str, float]) -> List[Dict[str, Any]]:
        """
        Check calibration metrics against thresholds.
        
        Args:
            calibration_metrics: Dictionary of calibration metrics
            
        Returns:
            List of triggered alerts
        """
        alerts = []
        
        # Check Expected Calibration Error
        ece = calibration_metrics.get("ece", 0.0)
        if ece > self.config.ece_threshold:
            alerts.append({
                "level": AlertLevel.WARNING,
                "metric": "ECE",
                "value": ece,
                "threshold": self.config.ece_threshold,
                "message": f"ECE ({ece:.3f}) above threshold ({self.config.ece_threshold})",
                "action": "Refit isotonic calibration"
            })
        
        # Check Brier score increase
        brier_increase = calibration_metrics.get("brier_increase", 0.0)
        if brier_increase > self.config.brier_increase_threshold:
            alerts.append({
                "level": AlertLevel.WARNING,
                "metric": "Brier_Increase",
                "value": brier_increase,
                "threshold": self.config.brier_increase_threshold,
                "message": f"Brier increase ({brier_increase:.3f}) above threshold ({self.config.brier_increase_threshold})",
                "action": "Refit isotonic calibration"
            })
        
        return alerts
    
    def check_data_freshness(self, data_timestamps: Dict[str, pd.Timestamp]) -> List[Dict[str, Any]]:
        """
        Check data freshness against thresholds.
        
        Args:
            data_timestamps: Dictionary of data source -> timestamp
            
        Returns:
            List of triggered alerts
        """
        alerts = []
        current_time = pd.Timestamp.now(tz="UTC")
        
        for source, timestamp in data_timestamps.items():
            age_minutes = (current_time - timestamp).total_seconds() / 60
            
            if age_minutes > self.config.data_freshness_minutes:
                alerts.append({
                    "level": AlertLevel.CRITICAL,
                    "metric": "Data_Freshness",
                    "value": age_minutes,
                    "threshold": self.config.data_freshness_minutes,
                    "message": f"{source} data is {age_minutes:.1f} minutes old",
                    "action": "Halt trading until data is refreshed"
                })
        
        return alerts
    
    def check_feature_drift(self, feature_psi: Dict[str, float], 
                          consecutive_days: int = 0) -> List[Dict[str, Any]]:
        """
        Check feature drift using Population Stability Index.
        
        Args:
            feature_psi: Dictionary of feature -> PSI value
            consecutive_days: Number of consecutive days with drift
            
        Returns:
            List of triggered alerts
        """
        alerts = []
        
        # Check top 10 features for drift
        top_features = sorted(feature_psi.items(), key=lambda x: x[1], reverse=True)[:10]
        
        for feature, psi in top_features:
            if psi > self.config.psi_threshold:
                if consecutive_days >= self.config.drift_consecutive_days:
                    alerts.append({
                        "level": AlertLevel.WARNING,
                        "metric": "Feature_Drift",
                        "value": psi,
                        "threshold": self.config.psi_threshold,
                        "message": f"Feature {feature} PSI ({psi:.3f}) above threshold for {consecutive_days} days",
                        "action": "Review quality gates and feature engineering"
                    })
        
        return alerts
    
    def process_alerts(self, alerts: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Process alerts and determine actions to take.
        
        Args:
            alerts: List of triggered alerts
            
        Returns:
            Dictionary with recommended actions
        """
        actions = {
            "leverage_adjustment": 1.0,  # No adjustment by default
            "paper_mode": False,
            "halt_trading": False,
            "refit_calibration": False,
            "review_gates": False
        }
        
        critical_alerts = [a for a in alerts if a["level"] == AlertLevel.CRITICAL]
        warning_alerts = [a for a in alerts if a["level"] == AlertLevel.WARNING]
        
        # Process critical alerts first
        for alert in critical_alerts:
            if alert["metric"] == "NW_Sharpe":
                actions["paper_mode"] = True
            elif alert["metric"] == "Data_Freshness":
                actions["halt_trading"] = True
        
        # Process warning alerts
        for alert in warning_alerts:
            if alert["metric"] in ["PSR", "DSR"]:
                actions["leverage_adjustment"] *= (1 - self.config.leverage_cut_pct)
            elif alert["metric"] in ["ECE", "Brier_Increase"]:
                actions["refit_calibration"] = True
            elif alert["metric"] == "Feature_Drift":
                actions["review_gates"] = True
        
        # Store alerts in history
        self.alert_history.extend(alerts)
        
        return actions
    
    def generate_monitoring_report(self, metrics: Dict[str, float], 
                                 actions: Dict[str, Any]) -> str:
        """
        Generate a monitoring report.
        
        Args:
            metrics: Current metrics
            actions: Recommended actions
            
        Returns:
            Formatted report string
        """
        report = ["=" * 60]
        report.append("MONITORING REPORT")
        report.append("=" * 60)
        
        # Performance metrics
        report.append("PERFORMANCE METRICS:")
        report.append(f"  PSR:           {metrics.get('psr', 'N/A'):.3f}")
        report.append(f"  DSR:           {metrics.get('dsr', 'N/A'):.3f}")
        report.append(f"  NW Sharpe:     {metrics.get('nw_sharpe', 'N/A'):.3f}")
        
        # Recommended actions
        report.append("\nRECOMMENDED ACTIONS:")
        if actions["leverage_adjustment"] != 1.0:
            report.append(f"  Leverage:      {actions['leverage_adjustment']:.1%}")
        if actions["paper_mode"]:
            report.append("  Mode:          Switch to paper trading")
        if actions["halt_trading"]:
            report.append("  Trading:       HALT")
        if actions["refit_calibration"]:
            report.append("  Calibration:   Refit required")
        if actions["review_gates"]:
            report.append("  Gates:         Review required")
        
        # Recent alerts
        recent_alerts = self.alert_history[-5:]  # Last 5 alerts
        if recent_alerts:
            report.append("\nRECENT ALERTS:")
            for alert in recent_alerts:
                level = alert["level"].value
                report.append(f"  [{level}] {alert['message']}")
        
        report.append("=" * 60)
        return "\n".join(report)

# Example usage and testing
def test_monitoring_system():
    """Test monitoring system functionality."""
    
    monitor = PerformanceMonitor()
    
    # Sample metrics
    metrics = {
        "psr": 0.85,  # Below threshold
        "dsr": 0.45,  # Below threshold
        "nw_sharpe": 1.2,  # Above threshold
        "ece": 0.12,  # Above threshold
        "brier_increase": 0.30  # Above threshold
    }
    
    # Check thresholds
    perf_alerts = monitor.check_performance_thresholds(metrics)
    calib_alerts = monitor.check_calibration_thresholds(metrics)
    
    all_alerts = perf_alerts + calib_alerts
    
    # Process alerts
    actions = monitor.process_alerts(all_alerts)
    
    # Generate report
    report = monitor.generate_monitoring_report(metrics, actions)
    print(report)
    
    print("✅ Monitoring system tests completed")

if __name__ == "__main__":
    test_monitoring_system()

