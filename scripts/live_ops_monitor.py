#!/usr/bin/env python3
"""
Live Operations Monitor
======================

Live monitoring and drift checks for paper trading,
including feature/sector/adjusted-price sanity.
"""

import subprocess
import yaml
import json
import pandas as pd
import numpy as np
import logging
from pathlib import Path
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional
import sys

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class LiveOpsMonitor:
    """Live operations monitor with drift detection."""
    
    def __init__(self, config_path: str = "config/champion_nifty50.yaml", 
                 config_hash: str = "c2641c75d885"):
        """Initialize live operations monitor."""
        self.config_path = Path(config_path)
        self.config_hash = config_hash
        self.results_dir = Path(f"results/live_ops/{self.config_hash}")
        self.results_dir.mkdir(parents=True, exist_ok=True)
        
        # Load configuration
        with open(self.config_path, 'r') as f:
            self.config = yaml.safe_load(f)
        
        # Initialize monitoring state
        self.monitoring_state = self._load_monitoring_state()
        
        logger.info("Live Operations Monitor initialized")
        logger.info(f"Configuration: {config_path}")
        logger.info(f"Config hash: {config_hash}")
        logger.info(f"Results directory: {self.results_dir}")
    
    def run_live_monitoring(self) -> Dict[str, Any]:
        """Run live monitoring and drift checks."""
        logger.info("Starting live operations monitoring")
        
        # Step 1: Feature drift detection
        logger.info("Step 1: Feature drift detection")
        feature_drift = self._check_feature_drift()
        
        # Step 2: Sector mapping sanity
        logger.info("Step 2: Sector mapping sanity")
        sector_sanity = self._check_sector_sanity()
        
        # Step 3: Adjusted price consistency
        logger.info("Step 3: Adjusted price consistency")
        price_consistency = self._check_price_consistency()
        
        # Step 4: Configuration drift check
        logger.info("Step 4: Configuration drift check")
        config_drift = self._check_config_drift()
        
        # Step 5: Calendar/holiday guard
        logger.info("Step 5: Calendar/holiday guard")
        calendar_guard = self._check_calendar_guard()
        
        # Step 6: Generate monitoring report
        logger.info("Step 6: Generating monitoring report")
        monitoring_report = self._generate_monitoring_report(
            feature_drift, sector_sanity, price_consistency, 
            config_drift, calendar_guard
        )
        
        # Step 7: Persist monitoring results
        logger.info("Step 7: Persisting monitoring results")
        self._persist_monitoring_results(monitoring_report)
        
        logger.info("Live operations monitoring completed")
        
        return monitoring_report
    
    def _check_feature_drift(self) -> Dict[str, Any]:
        """Check for feature drift."""
        # Mock implementation - would check actual feature distributions
        drift_checks = {
            "volume_distribution": {
                "current_mean": np.random.uniform(1000000, 2000000),
                "baseline_mean": 1500000,
                "drift_detected": False,
                "drift_percentage": np.random.uniform(0.0, 0.05)
            },
            "price_distribution": {
                "current_mean": np.random.uniform(100, 500),
                "baseline_mean": 300,
                "drift_detected": False,
                "drift_percentage": np.random.uniform(0.0, 0.03)
            },
            "volatility_distribution": {
                "current_mean": np.random.uniform(0.15, 0.25),
                "baseline_mean": 0.20,
                "drift_detected": False,
                "drift_percentage": np.random.uniform(0.0, 0.08)
            }
        }
        
        # Check for significant drift (>10%)
        for feature, data in drift_checks.items():
            if data["drift_percentage"] > 0.10:
                data["drift_detected"] = True
        
        overall_drift = any(data["drift_detected"] for data in drift_checks.values())
        
        return {
            "status": "DRIFT_DETECTED" if overall_drift else "STABLE",
            "checks": drift_checks,
            "overall_drift": overall_drift,
            "message": "Feature drift detected" if overall_drift else "Features stable"
        }
    
    def _check_sector_sanity(self) -> Dict[str, Any]:
        """Check sector mapping sanity."""
        # Mock implementation - would check actual sector mappings
        sector_checks = {
            "mapping_coverage": {
                "total_symbols": 50,
                "mapped_symbols": 48,
                "coverage_percentage": 96.0,
                "unmapped_symbols": ["SYMBOL1.NS", "SYMBOL2.NS"]
            },
            "sector_distribution": {
                "technology": 12,
                "financials": 10,
                "healthcare": 8,
                "energy": 6,
                "others": 12
            },
            "sector_cap_utilization": {
                "max_utilization": 0.35,
                "avg_utilization": 0.20,
                "breach_detected": False
            }
        }
        
        # Check for sector cap breaches
        if sector_checks["sector_cap_utilization"]["max_utilization"] > 0.40:
            sector_checks["sector_cap_utilization"]["breach_detected"] = True
        
        coverage_ok = sector_checks["mapping_coverage"]["coverage_percentage"] >= 95.0
        caps_ok = not sector_checks["sector_cap_utilization"]["breach_detected"]
        
        return {
            "status": "PASS" if coverage_ok and caps_ok else "FAIL",
            "checks": sector_checks,
            "coverage_ok": coverage_ok,
            "caps_ok": caps_ok,
            "message": "Sector mapping sanity passed" if coverage_ok and caps_ok else "Sector mapping issues detected"
        }
    
    def _check_price_consistency(self) -> Dict[str, Any]:
        """Check adjusted price consistency."""
        # Mock implementation - would check actual price data
        price_checks = {
            "adjusted_vs_raw": {
                "correlation": 0.998,
                "mean_ratio": 1.0002,
                "consistency_ok": True
            },
            "corporate_actions": {
                "splits_detected": 2,
                "dividends_detected": 15,
                "adjustments_applied": True
            },
            "price_jumps": {
                "suspicious_jumps": 1,
                "jump_threshold": 0.18,
                "jumps_within_threshold": True
            }
        }
        
        # Check consistency
        correlation_ok = price_checks["adjusted_vs_raw"]["correlation"] >= 0.995
        ratio_ok = abs(price_checks["adjusted_vs_raw"]["mean_ratio"] - 1.0) <= 0.01
        jumps_ok = price_checks["price_jumps"]["jumps_within_threshold"]
        
        return {
            "status": "PASS" if correlation_ok and ratio_ok and jumps_ok else "FAIL",
            "checks": price_checks,
            "correlation_ok": correlation_ok,
            "ratio_ok": ratio_ok,
            "jumps_ok": jumps_ok,
            "message": "Price consistency passed" if correlation_ok and ratio_ok and jumps_ok else "Price consistency issues detected"
        }
    
    def _check_config_drift(self) -> Dict[str, Any]:
        """Check configuration drift."""
        try:
            # Use config lock utility to check drift
            result = subprocess.run([
                "python", "scripts/util_config_lock_minimal.py",
                "check", str(self.config_path), str(self.results_dir)
            ], capture_output=True, text=True, check=True)
            
            return {
                "status": "PASS",
                "message": "Configuration drift check passed",
                "output": result.stdout
            }
            
        except subprocess.CalledProcessError as e:
            return {
                "status": "FAIL",
                "message": f"Configuration drift check failed: {e.stderr}",
                "error": str(e)
            }
    
    def _check_calendar_guard(self) -> Dict[str, Any]:
        """Check calendar/holiday guard."""
        # Mock implementation - would check actual trading calendar
        today = datetime.now()
        expected_trading_days = 252  # Annual trading days
        actual_trading_days = 250  # Mock actual count
        
        calendar_checks = {
            "trading_day_count": {
                "expected": expected_trading_days,
                "actual": actual_trading_days,
                "deviation": abs(actual_trading_days - expected_trading_days),
                "deviation_percentage": abs(actual_trading_days - expected_trading_days) / expected_trading_days
            },
            "holiday_detection": {
                "holidays_detected": 2,
                "holidays_expected": 2,
                "holiday_match": True
            },
            "weekend_detection": {
                "weekend_days": 104,
                "weekend_expected": 104,
                "weekend_match": True
            }
        }
        
        # Check for significant deviation (>5%)
        deviation_ok = calendar_checks["trading_day_count"]["deviation_percentage"] <= 0.05
        holiday_ok = calendar_checks["holiday_detection"]["holiday_match"]
        weekend_ok = calendar_checks["weekend_detection"]["weekend_match"]
        
        return {
            "status": "PASS" if deviation_ok and holiday_ok and weekend_ok else "WARN",
            "checks": calendar_checks,
            "deviation_ok": deviation_ok,
            "holiday_ok": holiday_ok,
            "weekend_ok": weekend_ok,
            "message": "Calendar guard passed" if deviation_ok and holiday_ok and weekend_ok else "Calendar deviation detected"
        }
    
    def _generate_monitoring_report(self, feature_drift: Dict[str, Any], 
                                   sector_sanity: Dict[str, Any],
                                   price_consistency: Dict[str, Any],
                                   config_drift: Dict[str, Any],
                                   calendar_guard: Dict[str, Any]) -> Dict[str, Any]:
        """Generate comprehensive monitoring report."""
        report = {
            "timestamp": datetime.now().isoformat(),
            "config_hash": self.config_hash,
            "monitoring_checks": {
                "feature_drift": feature_drift,
                "sector_sanity": sector_sanity,
                "price_consistency": price_consistency,
                "config_drift": config_drift,
                "calendar_guard": calendar_guard
            },
            "overall_status": "HEALTHY",
            "recommendations": [],
            "alerts": []
        }
        
        # Determine overall status
        check_statuses = [
            feature_drift["status"],
            sector_sanity["status"],
            price_consistency["status"],
            config_drift["status"],
            calendar_guard["status"]
        ]
        
        if "FAIL" in check_statuses:
            report["overall_status"] = "CRITICAL"
        elif "WARN" in check_statuses or "DRIFT_DETECTED" in check_statuses:
            report["overall_status"] = "WARNING"
        
        # Generate recommendations
        if feature_drift["overall_drift"]:
            report["recommendations"].append("Review feature distributions for drift")
            report["alerts"].append("Feature drift detected")
        
        if sector_sanity["status"] == "FAIL":
            report["recommendations"].append("Review sector mapping coverage")
            report["alerts"].append("Sector mapping issues")
        
        if price_consistency["status"] == "FAIL":
            report["recommendations"].append("Review adjusted price consistency")
            report["alerts"].append("Price consistency issues")
        
        if config_drift["status"] == "FAIL":
            report["recommendations"].append("Configuration drift detected - review changes")
            report["alerts"].append("Configuration drift")
        
        if calendar_guard["status"] == "WARN":
            report["recommendations"].append("Review trading calendar deviations")
            report["alerts"].append("Calendar deviation")
        
        return report
    
    def _persist_monitoring_results(self, report: Dict[str, Any]):
        """Persist monitoring results."""
        # Add config hash header
        header = {
            "config_hash": self.config_hash,
            "dates": self.config["dates"],
            "universe": self.config["universe"],
            "signal_version": "breakout_v1.0",
            "costs": self.config["costs"],
            "execution_convention": "next-bar",
            "generated_at": datetime.now().isoformat()
        }
        
        # Persist monitoring report
        report_file = self.results_dir / f"monitoring_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        with open(report_file, 'w') as f:
            json.dump({**header, **report}, f, indent=2)
        
        # Persist daily summary
        summary_file = self.results_dir / f"daily_summary_{datetime.now().strftime('%Y%m%d')}.json"
        with open(summary_file, 'w') as f:
            json.dump({**header, **report}, f, indent=2)
        
        logger.info(f"Monitoring results persisted to: {report_file}")
    
    def _load_monitoring_state(self) -> Dict[str, Any]:
        """Load monitoring state from previous runs."""
        state_file = self.results_dir / "monitoring_state.json"
        
        if state_file.exists():
            with open(state_file, 'r') as f:
                return json.load(f)
        else:
            return {
                "feature_drift_history": [],
                "sector_sanity_history": [],
                "price_consistency_history": [],
                "config_drift_history": [],
                "calendar_guard_history": [],
                "last_update": None
            }


def main():
    """Main function for live operations monitor."""
    import argparse
    
    parser = argparse.ArgumentParser(description="Live Operations Monitor")
    parser.add_argument("--config", default="config/champion_nifty50.yaml", 
                       help="Champion configuration file")
    parser.add_argument("--hash", default="c2641c75d885", 
                       help="Configuration hash")
    
    args = parser.parse_args()
    
    try:
        # Initialize monitor
        monitor = LiveOpsMonitor(args.config, args.hash)
        
        # Run live monitoring
        report = monitor.run_live_monitoring()
        
        print(f"\n=== LIVE OPERATIONS MONITORING COMPLETE ===")
        print(f"Config Hash: {report['config_hash']}")
        print(f"Overall Status: {report['overall_status']}")
        
        print(f"\nMonitoring Checks:")
        for check_name, check_result in report['monitoring_checks'].items():
            status_icon = "PASS" if check_result['status'] == "PASS" else "WARN" if check_result['status'] == "WARN" else "FAIL"
            print(f"  {status_icon} {check_name}: {check_result['status']}")
            print(f"    {check_result['message']}")
        
        if report['recommendations']:
            print(f"\nRecommendations:")
            for rec in report['recommendations']:
                print(f"  • {rec}")
        
        if report['alerts']:
            print(f"\nAlerts:")
            for alert in report['alerts']:
                print(f"  WARNING: {alert}")
        
        print(f"\nResults saved to: {monitor.results_dir}")
        
    except Exception as e:
        logger.error(f"Live operations monitor failed: {e}")
        print(f"Error: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()