#!/usr/bin/env python3
"""
Intraday Monitoring Script
Real-time monitoring with alerts and kill-switch checks.
"""

import argparse
import json
import logging
import time
import subprocess
import sys
from pathlib import Path
from datetime import datetime, timezone
from typing import Dict, Any, List

# Setup logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class IntradayMonitor:
    """Intraday monitoring with real-time alerts."""
    
    def __init__(self, config_hash: str = None, alert_threshold: float = 0.0):
        self.config_hash = config_hash
        self.alert_threshold = alert_threshold
        self.results_dir = Path("results")
        self.alerts_triggered = []
        
    def run_intraday_monitoring(self, duration_minutes: int = 60) -> Dict[str, Any]:
        """Run intraday monitoring for specified duration."""
        logger.info(f"Starting intraday monitoring for {duration_minutes} minutes...")
        
        start_time = datetime.now(timezone.utc)
        end_time = start_time + timedelta(minutes=duration_minutes)
        
        monitoring_results = {
            "start_time": start_time.isoformat(),
            "end_time": end_time.isoformat(),
            "config_hash": self.config_hash or "unknown",
            "alerts": [],
            "kill_switches": [],
            "metrics": []
        }
        
        while datetime.now(timezone.utc) < end_time:
            try:
                # Run monitoring checks
                checks = self._run_monitoring_checks()
                
                # Check for alerts
                alerts = self._check_alerts(checks)
                monitoring_results["alerts"].extend(alerts)
                
                # Check kill switches
                kill_switches = self._check_kill_switches(checks)
                monitoring_results["kill_switches"].extend(kill_switches)
                
                # Record metrics
                monitoring_results["metrics"].append({
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                    "checks": checks
                })
                
                # If kill switch triggered, break
                if any(ks["triggered"] for ks in kill_switches):
                    logger.error("KILL SWITCH TRIGGERED - STOPPING MONITORING")
                    break
                
                # Wait before next check
                time.sleep(30)  # Check every 30 seconds
                
            except KeyboardInterrupt:
                logger.info("Monitoring interrupted by user")
                break
            except Exception as e:
                logger.error(f"Monitoring error: {e}")
                time.sleep(10)  # Wait before retry
        
        # Save results
        self._save_monitoring_results(monitoring_results)
        
        return monitoring_results
    
    def _run_monitoring_checks(self) -> Dict[str, Any]:
        """Run all monitoring checks."""
        checks = {
            "zero_passers_alert": self._check_zero_passers(),
            "order_health": self._check_order_health(),
            "cost_drift": self._check_cost_drift(),
            "latency": self._check_latency(),
            "position_drift": self._check_position_drift(),
            "calendar_guard": self._check_calendar_guard()
        }
        
        return checks
    
    def _check_zero_passers(self) -> Dict[str, Any]:
        """Check for zero passers on uptrend days."""
        try:
            # Mock check - in real implementation, would check actual signal generation
            current_passers = 3  # Mock value
            is_uptrend_day = True  # Mock - would check actual market regime
            
            zero_passers = current_passers == 0 and is_uptrend_day
            
            return {
                "current_passers": current_passers,
                "is_uptrend_day": is_uptrend_day,
                "zero_passers": zero_passers,
                "alert": zero_passers
            }
            
        except Exception as e:
            logger.error(f"Zero passers check failed: {e}")
            return {"error": str(e), "alert": True}
    
    def _check_order_health(self) -> Dict[str, Any]:
        """Check order health metrics."""
        try:
            # Mock order health data
            reject_ratio = 0.015  # 1.5%
            partial_fill_rate = 0.05  # 5%
            avg_slippage = 0.002  # 0.2%
            
            # Thresholds
            reject_threshold = 0.02  # 2%
            partial_fill_threshold = 0.10  # 10%
            slippage_threshold = 0.005  # 0.5%
            
            reject_alert = reject_ratio > reject_threshold
            partial_fill_alert = partial_fill_rate > partial_fill_threshold
            slippage_alert = avg_slippage > slippage_threshold
            
            alert = reject_alert or partial_fill_alert or slippage_alert
            
            return {
                "reject_ratio": reject_ratio,
                "partial_fill_rate": partial_fill_rate,
                "avg_slippage": avg_slippage,
                "reject_alert": reject_alert,
                "partial_fill_alert": partial_fill_alert,
                "slippage_alert": slippage_alert,
                "alert": alert
            }
            
        except Exception as e:
            logger.error(f"Order health check failed: {e}")
            return {"error": str(e), "alert": True}
    
    def _check_cost_drift(self) -> Dict[str, Any]:
        """Check cost drift."""
        try:
            # Mock cost data
            rolling_5d_median = 8.5  # Mock
            baseline_bps = 7.5
            cost_drift_ratio = rolling_5d_median / baseline_bps
            
            # Threshold: +25% over baseline
            drift_threshold = 1.25
            drift_alert = cost_drift_ratio > drift_threshold
            
            return {
                "rolling_5d_median": rolling_5d_median,
                "baseline_bps": baseline_bps,
                "cost_drift_ratio": cost_drift_ratio,
                "drift_threshold": drift_threshold,
                "drift_alert": drift_alert,
                "alert": drift_alert
            }
            
        except Exception as e:
            logger.error(f"Cost drift check failed: {e}")
            return {"error": str(e), "alert": True}
    
    def _check_latency(self) -> Dict[str, Any]:
        """Check signal to order latency."""
        try:
            # Mock latency data
            signal_to_order_time = 0.5  # seconds
            latency_budget = 2.0  # seconds
            
            latency_alert = signal_to_order_time > latency_budget
            
            return {
                "signal_to_order_time": signal_to_order_time,
                "latency_budget": latency_budget,
                "latency_alert": latency_alert,
                "alert": latency_alert
            }
            
        except Exception as e:
            logger.error(f"Latency check failed: {e}")
            return {"error": str(e), "alert": True}
    
    def _check_position_drift(self) -> Dict[str, Any]:
        """Check broker reconciliation diff."""
        try:
            # Mock position data
            broker_notional = 0.15
            internal_notional = 0.148
            position_diff = abs(broker_notional - internal_notional)
            
            # Threshold: 0.5% notional
            diff_threshold = 0.005
            position_alert = position_diff > diff_threshold
            
            return {
                "broker_notional": broker_notional,
                "internal_notional": internal_notional,
                "position_diff": position_diff,
                "diff_threshold": diff_threshold,
                "position_alert": position_alert,
                "alert": position_alert
            }
            
        except Exception as e:
            logger.error(f"Position drift check failed: {e}")
            return {"error": str(e), "alert": True}
    
    def _check_calendar_guard(self) -> Dict[str, Any]:
        """Check holiday/calendar guard."""
        try:
            # Mock calendar check
            expected_trading_days_this_week = 5
            actual_trading_days_this_week = 5
            
            calendar_alert = actual_trading_days_this_week != expected_trading_days_this_week
            
            return {
                "expected_trading_days": expected_trading_days_this_week,
                "actual_trading_days": actual_trading_days_this_week,
                "calendar_alert": calendar_alert,
                "alert": calendar_alert
            }
            
        except Exception as e:
            logger.error(f"Calendar guard check failed: {e}")
            return {"error": str(e), "alert": True}
    
    def _check_alerts(self, checks: Dict[str, Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Check for alerts and return alert list."""
        alerts = []
        
        for check_name, check_result in checks.items():
            if check_result.get("alert", False):
                alert = {
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                    "check": check_name,
                    "severity": "HIGH" if check_name in ["zero_passers_alert", "position_drift"] else "MEDIUM",
                    "details": check_result
                }
                alerts.append(alert)
                
                # Log alert
                logger.warning(f"ALERT: {check_name} - {check_result}")
        
        return alerts
    
    def _check_kill_switches(self, checks: Dict[str, Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Check kill switches."""
        kill_switches = []
        
        # Check 20D IR
        ir_20d = 0.15  # Mock - would calculate from actual data
        ir_threshold = 0.0
        ir_triggered = ir_20d < ir_threshold
        
        if ir_triggered:
            kill_switch = {
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "switch": "IR_20D",
                "value": ir_20d,
                "threshold": ir_threshold,
                "triggered": True,
                "action": "PAUSE"
            }
            kill_switches.append(kill_switch)
            logger.error(f"KILL SWITCH TRIGGERED: IR_20D = {ir_20d} < {ir_threshold}")
        
        # Check cost overrun
        cost_overrun = 0.1  # Mock - would calculate from actual data
        cost_threshold = 0.5
        cost_triggered = cost_overrun > cost_threshold
        
        if cost_triggered:
            kill_switch = {
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "switch": "COST_OVERRUN",
                "value": cost_overrun,
                "threshold": cost_threshold,
                "triggered": True,
                "action": "PAUSE"
            }
            kill_switches.append(kill_switch)
            logger.error(f"KILL SWITCH TRIGGERED: COST_OVERRUN = {cost_overrun} > {cost_threshold}")
        
        # Check invariants
        invariant_fail = False  # Mock - would check actual invariants
        
        if invariant_fail:
            kill_switch = {
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "switch": "INVARIANT_FAIL",
                "value": "FAIL",
                "threshold": "PASS",
                "triggered": True,
                "action": "PAUSE"
            }
            kill_switches.append(kill_switch)
            logger.error("KILL SWITCH TRIGGERED: INVARIANT_FAIL")
        
        return kill_switches
    
    def _save_monitoring_results(self, results: Dict[str, Any]):
        """Save monitoring results."""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        results_file = self.results_dir / f"intraday_monitoring_{timestamp}.json"
        
        with open(results_file, 'w', encoding='utf-8') as f:
            json.dump(results, f, indent=2, ensure_ascii=True)
        
        logger.info(f"Monitoring results saved: {results_file}")
    
    def print_summary(self, results: Dict[str, Any]):
        """Print monitoring summary."""
        print("\n" + "="*60)
        print("INTRADAY MONITORING SUMMARY")
        print("="*60)
        print(f"Start Time: {results['start_time']}")
        print(f"End Time: {results['end_time']}")
        print(f"Config Hash: {results['config_hash']}")
        print(f"Total Alerts: {len(results['alerts'])}")
        print(f"Kill Switches Triggered: {len([ks for ks in results['kill_switches'] if ks['triggered']])}")
        
        if results['alerts']:
            print("\nAlerts:")
            for alert in results['alerts']:
                print(f"  {alert['timestamp']}: {alert['check']} ({alert['severity']})")
        
        if results['kill_switches']:
            print("\nKill Switches:")
            for ks in results['kill_switches']:
                if ks['triggered']:
                    print(f"  {ks['timestamp']}: {ks['switch']} = {ks['value']} ({ks['action']})")
        
        print("="*60)

def main():
    parser = argparse.ArgumentParser(description="Intraday Monitoring")
    parser.add_argument("--config-hash", help="Config hash for monitoring")
    parser.add_argument("--duration", type=int, default=60, help="Monitoring duration in minutes")
    parser.add_argument("--alert-threshold", type=float, default=0.0, help="Alert threshold")
    
    args = parser.parse_args()
    
    # Initialize monitor
    monitor = IntradayMonitor(
        config_hash=args.config_hash,
        alert_threshold=args.alert_threshold
    )
    
    # Run monitoring
    results = monitor.run_intraday_monitoring(duration_minutes=args.duration)
    
    # Print summary
    monitor.print_summary(results)
    
    # Exit with appropriate code
    kill_switches_triggered = any(ks["triggered"] for ks in results["kill_switches"])
    if kill_switches_triggered:
        logger.error("KILL SWITCHES TRIGGERED - DEPLOYMENT PAUSED")
        sys.exit(1)
    elif results["alerts"]:
        logger.warning("ALERTS TRIGGERED - MONITOR CLOSELY")
        sys.exit(2)
    else:
        logger.info("Intraday monitoring completed successfully")

if __name__ == "__main__":
    main()
