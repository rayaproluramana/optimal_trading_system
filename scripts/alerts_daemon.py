#!/usr/bin/env python3
"""
Alerts Daemon - Real-time monitoring and alerting for dual-mode trading system
Monitors safety rails, performance metrics, and operational health.
"""

import argparse
import json
import logging
import pandas as pd
import numpy as np
from pathlib import Path
from typing import Dict, List, Any, Optional, Tuple
from dataclasses import dataclass
from enum import Enum
import warnings
warnings.filterwarnings('ignore')

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class AlertLevel(Enum):
    """Alert severity levels"""
    INFO = "INFO"
    WARN = "WARN"
    CRIT = "CRIT"

@dataclass
class Alert:
    """Alert data structure"""
    level: AlertLevel
    code: str
    message: str
    data: Dict[str, Any]

class AlertsDaemon:
    """Real-time alerts daemon for dual-mode trading system"""
    
    def __init__(self):
        self.alerts: List[Alert] = []
        self.thresholds = {
            'ev_quorum_min': 0.60,
            'tca_shortfall_max_bps': 10.0,
            'tca_impact_max_bps': 7.0,
            'beta_error_max': 0.10,
            'overlay_drawdown_warn_pct': -6.0,
            'overlay_drawdown_crit_pct': -10.0,
            'rolling_window_days': 20
        }
    
    def load_mode_uplift_report(self, file_path: str) -> Optional[Dict[str, Any]]:
        """Load mode uplift report"""
        try:
            if Path(file_path).exists():
                with open(file_path, 'r') as f:
                    return json.load(f)
            else:
                logger.warning(f"Mode uplift report not found: {file_path}")
                return None
        except Exception as e:
            logger.error(f"Failed to load mode uplift report: {e}")
            return None
    
    def load_today_settings(self, file_path: str) -> Optional[Dict[str, Any]]:
        """Load today's settings"""
        try:
            if Path(file_path).exists():
                with open(file_path, 'r') as f:
                    return json.load(f)
            else:
                logger.warning(f"Today settings not found: {file_path}")
                return None
        except Exception as e:
            logger.error(f"Failed to load today settings: {e}")
            return None
    
    def load_tca_data(self, file_path: str) -> Optional[pd.DataFrame]:
        """Load TCA data"""
        try:
            if Path(file_path).exists():
                df = pd.read_csv(file_path, parse_dates=['date'])
                logger.info(f"Loaded TCA data: {len(df)} rows")
                return df
            else:
                logger.warning(f"TCA data not found: {file_path}")
                return None
        except Exception as e:
            logger.error(f"Failed to load TCA data: {e}")
            return None
    
    def load_ev_data(self, file_path: str) -> Optional[pd.DataFrame]:
        """Load EV data"""
        try:
            if Path(file_path).exists():
                df = pd.read_csv(file_path)
                logger.info(f"Loaded EV data: {len(df)} rows")
                return df
            else:
                logger.warning(f"EV data not found: {file_path}")
                return None
        except Exception as e:
            logger.error(f"Failed to load EV data: {e}")
            return None
    
    def load_returns_data(self, file_path: str) -> Optional[pd.DataFrame]:
        """Load returns data for overlay drawdown calculation"""
        try:
            if Path(file_path).exists():
                df = pd.read_csv(file_path, parse_dates=['date'])
                logger.info(f"Loaded returns data: {len(df)} rows")
                return df
            else:
                logger.warning(f"Returns data not found: {file_path}")
                return None
        except Exception as e:
            logger.error(f"Failed to load returns data: {e}")
            return None
    
    def check_kill_switch(self, settings: Optional[Dict[str, Any]]) -> List[Alert]:
        """Check kill switch status"""
        alerts = []
        
        if settings is None:
            alerts.append(Alert(
                level=AlertLevel.WARN,
                code="KILL_SWITCH_UNKNOWN",
                message="Kill switch status unknown - settings not available",
                data={"settings_available": False}
            ))
            return alerts
        
        # In a real implementation, this would check actual kill switch status
        # For now, we'll assume it's in the settings or environment
        kill_state = settings.get('kill_state', 'UNKNOWN')
        
        if kill_state != 'GREEN':
            alerts.append(Alert(
                level=AlertLevel.CRIT,
                code="KILL_SWITCH_NOT_GREEN",
                message=f"Kill switch not GREEN: {kill_state}",
                data={"kill_state": kill_state}
            ))
        
        return alerts
    
    def check_ev_guard(self, ev_data: Optional[pd.DataFrame], settings: Optional[Dict[str, Any]]) -> List[Alert]:
        """Check EV guard status"""
        alerts = []
        
        if ev_data is None:
            alerts.append(Alert(
                level=AlertLevel.WARN,
                code="EV_DATA_MISSING",
                message="EV data not available for guard check",
                data={"ev_data_available": False}
            ))
            return alerts
        
        if 'ev' not in ev_data.columns:
            alerts.append(Alert(
                level=AlertLevel.WARN,
                code="EV_COLUMN_MISSING",
                message="EV column not found in EV data",
                data={"columns": list(ev_data.columns)}
            ))
            return alerts
        
        # Calculate positive EV quorum
        positive_ev_count = (ev_data['ev'] > 0).sum()
        total_signals = len(ev_data)
        positive_quorum = positive_ev_count / total_signals if total_signals > 0 else 0.0
        
        ev_guard_ok = settings.get('ev_guard_ok', True) if settings else True
        
        if not ev_guard_ok or positive_quorum < self.thresholds['ev_quorum_min']:
            alerts.append(Alert(
                level=AlertLevel.CRIT,
                code="EV_GUARD_FAILED",
                message=f"EV guard failed: quorum {positive_quorum:.1%} < {self.thresholds['ev_quorum_min']:.1%}",
                data={
                    "positive_quorum": positive_quorum,
                    "threshold": self.thresholds['ev_quorum_min'],
                    "ev_guard_ok": ev_guard_ok,
                    "positive_ev_count": positive_ev_count,
                    "total_signals": total_signals
                }
            ))
        
        return alerts
    
    def check_tca_compliance(self, tca_data: Optional[pd.DataFrame]) -> List[Alert]:
        """Check TCA compliance"""
        alerts = []
        
        if tca_data is None:
            alerts.append(Alert(
                level=AlertLevel.WARN,
                code="TCA_DATA_MISSING",
                message="TCA data not available for compliance check",
                data={"tca_data_available": False}
            ))
            return alerts
        
        # Check required columns
        required_cols = ['shortfall_bps', 'impact_bps']
        missing_cols = [col for col in required_cols if col not in tca_data.columns]
        
        if missing_cols:
            alerts.append(Alert(
                level=AlertLevel.WARN,
                code="TCA_COLUMNS_MISSING",
                message=f"TCA columns missing: {missing_cols}",
                data={"missing_columns": missing_cols, "available_columns": list(tca_data.columns)}
            ))
            return alerts
        
        # Calculate median TCA metrics
        median_shortfall = tca_data['shortfall_bps'].median()
        median_impact = tca_data['impact_bps'].median()
        
        # Check shortfall breach
        if median_shortfall > self.thresholds['tca_shortfall_max_bps']:
            alerts.append(Alert(
                level=AlertLevel.CRIT,
                code="TCA_SHORTFALL_BREACH",
                message=f"TCA shortfall breach: {median_shortfall:.1f} bps > {self.thresholds['tca_shortfall_max_bps']:.1f} bps",
                data={
                    "median_shortfall_bps": median_shortfall,
                    "threshold_bps": self.thresholds['tca_shortfall_max_bps']
                }
            ))
        
        # Check impact breach
        if median_impact > self.thresholds['tca_impact_max_bps']:
            alerts.append(Alert(
                level=AlertLevel.CRIT,
                code="TCA_IMPACT_BREACH",
                message=f"TCA impact breach: {median_impact:.1f} bps > {self.thresholds['tca_impact_max_bps']:.1f} bps",
                data={
                    "median_impact_bps": median_impact,
                    "threshold_bps": self.thresholds['tca_impact_max_bps']
                }
            ))
        
        return alerts
    
    def check_beta_error(self, uplift_report: Optional[Dict[str, Any]]) -> List[Alert]:
        """Check beta error"""
        alerts = []
        
        if uplift_report is None:
            alerts.append(Alert(
                level=AlertLevel.WARN,
                code="UPLIFT_REPORT_MISSING",
                message="Mode uplift report not available for beta error check",
                data={"uplift_report_available": False}
            ))
            return alerts
        
        beta_error = uplift_report.get('beta_error', 0.0)
        
        if abs(beta_error) > self.thresholds['beta_error_max']:
            alerts.append(Alert(
                level=AlertLevel.CRIT,
                code="BETA_ERROR_BREACH",
                message=f"Beta error breach: {beta_error:.3f} > {self.thresholds['beta_error_max']:.3f}",
                data={
                    "beta_error": beta_error,
                    "threshold": self.thresholds['beta_error_max']
                }
            ))
        
        return alerts
    
    def check_overlay_drawdown(self, returns_data: Optional[pd.DataFrame]) -> List[Alert]:
        """Check overlay drawdown"""
        alerts = []
        
        if returns_data is None:
            alerts.append(Alert(
                level=AlertLevel.WARN,
                code="RETURNS_DATA_MISSING",
                message="Returns data not available for overlay drawdown check",
                data={"returns_data_available": False}
            ))
            return alerts
        
        # For this implementation, we'll use portfolio returns as proxy for overlay
        # In a real system, you'd have separate overlay returns
        if 'ret_port' not in returns_data.columns:
            alerts.append(Alert(
                level=AlertLevel.WARN,
                code="PORTFOLIO_RETURNS_MISSING",
                message="Portfolio returns column not found",
                data={"columns": list(returns_data.columns)}
            ))
            return alerts
        
        # Calculate rolling drawdown
        returns_series = returns_data['ret_port'].tail(self.thresholds['rolling_window_days'])
        
        if len(returns_series) < self.thresholds['rolling_window_days']:
            alerts.append(Alert(
                level=AlertLevel.WARN,
                code="INSUFFICIENT_RETURNS_DATA",
                message=f"Insufficient returns data: {len(returns_series)} < {self.thresholds['rolling_window_days']}",
                data={
                    "available_days": len(returns_series),
                    "required_days": self.thresholds['rolling_window_days']
                }
            ))
            return alerts
        
        # Calculate cumulative returns and drawdown
        cumulative_returns = (1 + returns_series).cumprod()
        running_max = cumulative_returns.expanding().max()
        drawdown = (cumulative_returns / running_max - 1) * 100
        
        current_drawdown = drawdown.iloc[-1]
        
        if current_drawdown <= self.thresholds['overlay_drawdown_crit_pct']:
            alerts.append(Alert(
                level=AlertLevel.CRIT,
                code="OVERLAY_DRAWDOWN_CRITICAL",
                message=f"Overlay drawdown critical: {current_drawdown:.1f}% <= {self.thresholds['overlay_drawdown_crit_pct']:.1f}%",
                data={
                    "current_drawdown_pct": current_drawdown,
                    "critical_threshold_pct": self.thresholds['overlay_drawdown_crit_pct'],
                    "rolling_window_days": self.thresholds['rolling_window_days']
                }
            ))
        elif current_drawdown <= self.thresholds['overlay_drawdown_warn_pct']:
            alerts.append(Alert(
                level=AlertLevel.WARN,
                code="OVERLAY_DRAWDOWN_WARNING",
                message=f"Overlay drawdown warning: {current_drawdown:.1f}% <= {self.thresholds['overlay_drawdown_warn_pct']:.1f}%",
                data={
                    "current_drawdown_pct": current_drawdown,
                    "warning_threshold_pct": self.thresholds['overlay_drawdown_warn_pct'],
                    "rolling_window_days": self.thresholds['rolling_window_days']
                }
            ))
        
        return alerts
    
    def check_ic_cusum_alarm(self, uplift_report: Optional[Dict[str, Any]]) -> List[Alert]:
        """Check IC CUSUM alarm"""
        alerts = []
        
        if uplift_report is None:
            alerts.append(Alert(
                level=AlertLevel.WARN,
                code="UPLIFT_REPORT_MISSING",
                message="Mode uplift report not available for IC CUSUM check",
                data={"uplift_report_available": False}
            ))
            return alerts
        
        # Check for IC CUSUM alarm flag in uplift report
        ic_cusum_alarm = uplift_report.get('ic_cusum_alarm', False)
        
        if ic_cusum_alarm:
            alerts.append(Alert(
                level=AlertLevel.CRIT,
                code="IC_CUSUM_ALARM",
                message="IC CUSUM alarm detected - information coefficient change point",
                data={"ic_cusum_alarm": ic_cusum_alarm}
            ))
        
        return alerts
    
    def run_all_checks(self, 
                      uplift_report_path: str,
                      settings_path: str,
                      tca_path: Optional[str] = None,
                      ev_path: Optional[str] = None,
                      returns_path: Optional[str] = None) -> List[Alert]:
        """Run all alert checks"""
        
        logger.info("Starting alerts daemon checks...")
        
        # Load data
        uplift_report = self.load_mode_uplift_report(uplift_report_path)
        settings = self.load_today_settings(settings_path)
        tca_data = self.load_tca_data(tca_path) if tca_path else None
        ev_data = self.load_ev_data(ev_path) if ev_path else None
        returns_data = self.load_returns_data(returns_path) if returns_path else None
        
        # Run all checks
        all_alerts = []
        
        logger.info("Checking kill switch...")
        all_alerts.extend(self.check_kill_switch(settings))
        
        logger.info("Checking EV guard...")
        all_alerts.extend(self.check_ev_guard(ev_data, settings))
        
        logger.info("Checking TCA compliance...")
        all_alerts.extend(self.check_tca_compliance(tca_data))
        
        logger.info("Checking beta error...")
        all_alerts.extend(self.check_beta_error(uplift_report))
        
        logger.info("Checking overlay drawdown...")
        all_alerts.extend(self.check_overlay_drawdown(returns_data))
        
        logger.info("Checking IC CUSUM alarm...")
        all_alerts.extend(self.check_ic_cusum_alarm(uplift_report))
        
        self.alerts = all_alerts
        
        logger.info(f"Alert checks completed: {len(all_alerts)} alerts generated")
        
        return all_alerts
    
    def write_outputs(self, outdir: str):
        """Write alert outputs"""
        
        outdir_path = Path(outdir)
        outdir_path.mkdir(parents=True, exist_ok=True)
        
        # JSON output
        alerts_json = []
        for alert in self.alerts:
            alerts_json.append({
                'level': alert.level.value,
                'code': alert.code,
                'message': alert.message,
                'data': alert.data
            })
        
        with open(outdir_path / 'alerts_today.json', 'w') as f:
            json.dump(alerts_json, f, indent=2)
        
        # Markdown summary
        markdown_content = self.generate_markdown_summary()
        
        with open(outdir_path / 'ALERTS.md', 'w') as f:
            f.write(markdown_content)
        
        logger.info(f"Alert outputs written to {outdir_path}")
    
    def generate_markdown_summary(self) -> str:
        """Generate markdown summary of alerts"""
        
        if not self.alerts:
            return "# Alerts Summary\n\n✅ **No alerts** - All systems operational\n"
        
        # Group alerts by level
        crit_alerts = [a for a in self.alerts if a.level == AlertLevel.CRIT]
        warn_alerts = [a for a in self.alerts if a.level == AlertLevel.WARN]
        info_alerts = [a for a in self.alerts if a.level == AlertLevel.INFO]
        
        markdown = "# Alerts Summary\n\n"
        
        if crit_alerts:
            markdown += f"## 🚨 CRITICAL ALERTS ({len(crit_alerts)})\n\n"
            for alert in crit_alerts:
                markdown += f"**{alert.code}**: {alert.message}\n\n"
        
        if warn_alerts:
            markdown += f"## ⚠️ WARNINGS ({len(warn_alerts)})\n\n"
            for alert in warn_alerts:
                markdown += f"**{alert.code}**: {alert.message}\n\n"
        
        if info_alerts:
            markdown += f"## ℹ️ INFO ({len(info_alerts)})\n\n"
            for alert in info_alerts:
                markdown += f"**{alert.code}**: {alert.message}\n\n"
        
        # Summary
        total_alerts = len(self.alerts)
        crit_count = len(crit_alerts)
        warn_count = len(warn_alerts)
        
        markdown += "## Summary\n\n"
        markdown += f"- **Total Alerts**: {total_alerts}\n"
        markdown += f"- **Critical**: {crit_count}\n"
        markdown += f"- **Warnings**: {warn_count}\n"
        
        if crit_count > 0:
            markdown += "\n🚨 **CRITICAL ALERTS DETECTED** - Immediate attention required\n"
        elif warn_count > 0:
            markdown += "\n⚠️ **Warnings present** - Monitor closely\n"
        else:
            markdown += "\n✅ **All systems operational**\n"
        
        return markdown
    
    def get_exit_code(self) -> int:
        """Get process exit code based on alert levels"""
        crit_alerts = [a for a in self.alerts if a.level == AlertLevel.CRIT]
        return 1 if crit_alerts else 0

def main():
    """Main CLI function"""
    parser = argparse.ArgumentParser(description='Alerts Daemon')
    parser.add_argument('--uplift_report', 
                       default='outputs/mode/mode_uplift_report.json',
                       help='Path to mode uplift report')
    parser.add_argument('--settings', 
                       default='outputs/mode/today_settings.json',
                       help='Path to today settings')
    parser.add_argument('--tca_csv', 
                       help='Path to TCA CSV (optional)')
    parser.add_argument('--ev_csv', 
                       help='Path to EV CSV (optional)')
    parser.add_argument('--returns_csv', 
                       help='Path to returns CSV (optional)')
    parser.add_argument('--outdir', 
                       default='outputs/alerts',
                       help='Output directory')
    
    args = parser.parse_args()
    
    try:
        # Initialize daemon
        daemon = AlertsDaemon()
        
        # Run all checks
        alerts = daemon.run_all_checks(
            args.uplift_report,
            args.settings,
            args.tca_csv,
            args.ev_csv,
            args.returns_csv
        )
        
        # Write outputs
        daemon.write_outputs(args.outdir)
        
        # Log summary
        crit_count = len([a for a in alerts if a.level == AlertLevel.CRIT])
        warn_count = len([a for a in alerts if a.level == AlertLevel.WARN])
        
        logger.info(f"Alerts daemon completed: {len(alerts)} total alerts")
        logger.info(f"Critical: {crit_count}, Warnings: {warn_count}")
        
        # Exit with appropriate code
        exit_code = daemon.get_exit_code()
        if exit_code == 1:
            logger.error("CRITICAL alerts detected - exiting with code 1")
        else:
            logger.info("No critical alerts - exiting with code 0")
        
        exit(exit_code)
        
    except Exception as e:
        logger.error(f"Alerts daemon failed: {e}")
        exit(1)

if __name__ == '__main__':
    main()




