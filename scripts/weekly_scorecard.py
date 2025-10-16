#!/usr/bin/env python3
"""
Weekly Scorecard - Go-Live Scorecard for dual-mode trading system
Single page for weekly sign-off across SAFE/RISK-ON, overlay ramp, rails, costs, and capacity.
"""

import argparse
import json
import logging
import pandas as pd
import numpy as np
from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple
from dataclasses import dataclass
from datetime import datetime, timedelta
import warnings
warnings.filterwarnings('ignore')

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

@dataclass
class WeeklyScorecard:
    """Weekly scorecard data"""
    window_days: int
    safe_metrics: Dict[str, float]
    risk_on_metrics: Dict[str, float]
    overlay_metrics: Dict[str, float]
    beta_metrics: Dict[str, Any]
    tca_metrics: Dict[str, Any]
    rails_status: Dict[str, Any]
    ramp_status: Dict[str, Any]
    capacity_status: Dict[str, Any]
    overall_status: str
    summary: Dict[str, Any]
    timestamp: str

class WeeklyScorecardGenerator:
    """Weekly scorecard generator"""
    
    def __init__(self):
        self.thresholds = {
            'min_ir': 0.5,
            'max_te': 0.25,
            'min_cagr': 0.05,
            'max_drawdown': -0.15,
            'max_beta_error': 0.10,
            'max_tca_shortfall': 10.0,
            'max_tca_impact': 7.0
        }
    
    def load_daily_files(self, 
                        base_dir: str,
                        file_pattern: str,
                        window_days: int) -> List[Dict[str, Any]]:
        """Load daily files for the specified window"""
        
        base_path = Path(base_dir)
        daily_files = []
        
        # Look for files matching the pattern
        for i in range(window_days):
            date_str = (datetime.now() - timedelta(days=i)).strftime('%Y-%m-%d')
            file_path = base_path / file_pattern.replace('{date}', date_str)
            
            if file_path.exists():
                try:
                    with open(file_path, 'r') as f:
                        data = json.load(f)
                    daily_files.append(data)
                except Exception as e:
                    logger.warning(f"Failed to load {file_path}: {e}")
        
        # If no date-specific files found, try to load the latest file
        if not daily_files:
            latest_file = base_path / file_pattern.replace('{date}', 'today')
            if latest_file.exists():
                try:
                    with open(latest_file, 'r') as f:
                        data = json.load(f)
                    daily_files.append(data)
                except Exception as e:
                    logger.warning(f"Failed to load {latest_file}: {e}")
        
        logger.info(f"Loaded {len(daily_files)} daily files from {base_dir}")
        return daily_files
    
    def load_mode_uplift_reports(self, window_days: int) -> List[Dict[str, Any]]:
        """Load mode uplift reports"""
        return self.load_daily_files(
            'outputs/mode',
            'mode_uplift_report.json',
            window_days
        )
    
    def load_alerts(self, window_days: int) -> List[Dict[str, Any]]:
        """Load daily alerts"""
        return self.load_daily_files(
            'outputs/alerts',
            'alerts_today.json',
            window_days
        )
    
    def load_ramp_decisions(self, window_days: int) -> List[Dict[str, Any]]:
        """Load ramp decisions"""
        return self.load_daily_files(
            'outputs/mode',
            'ramp_decision.json',
            window_days
        )
    
    def load_aum_report(self) -> Optional[Dict[str, Any]]:
        """Load AUM report"""
        try:
            aum_path = Path('outputs/guards/AUM_REPORT.json')
            if aum_path.exists():
                with open(aum_path, 'r') as f:
                    return json.load(f)
            else:
                logger.warning("AUM report not found")
                return None
        except Exception as e:
            logger.error(f"Failed to load AUM report: {e}")
            return None
    
    def load_capacity_report(self) -> Optional[Dict[str, Any]]:
        """Load capacity report"""
        try:
            capacity_path = Path('outputs/guards/capacity_report.json')
            if capacity_path.exists():
                with open(capacity_path, 'r') as f:
                    return json.load(f)
            else:
                logger.warning("Capacity report not found")
                return None
        except Exception as e:
            logger.error(f"Failed to load capacity report: {e}")
            return None
    
    def calculate_mode_metrics(self, uplift_reports: List[Dict[str, Any]]) -> Tuple[Dict[str, float], Dict[str, float], Dict[str, float]]:
        """Calculate SAFE vs RISK-ON metrics"""
        
        if not uplift_reports:
            return {}, {}, {}
        
        # Extract metrics from uplift reports
        safe_metrics = {
            'ir_20d': 0.0,
            'te_ann': 0.0,
            'cagr': 0.0,
            'max_dd': 0.0
        }
        
        risk_on_metrics = {
            'ir_20d': 0.0,
            'te_ann': 0.0,
            'cagr': 0.0,
            'max_dd': 0.0
        }
        
        overlay_metrics = {
            'ir_20d': 0.0,
            'te_ann': 0.0,
            'cagr': 0.0,
            'max_dd': 0.0
        }
        
        # Use the latest report for metrics
        latest_report = uplift_reports[0]
        
        if 'stats' in latest_report:
            stats = latest_report['stats']
            
            # Core metrics (proxy for SAFE)
            if 'core' in stats:
                core_stats = stats['core']
                safe_metrics.update({
                    'ir_20d': core_stats.get('ir', 0.0),
                    'te_ann': core_stats.get('te_ann', 0.0),
                    'cagr': core_stats.get('cagr', 0.0),
                    'max_dd': core_stats.get('max_dd', 0.0)
                })
            
            # Portfolio metrics (proxy for RISK-ON)
            if 'portfolio' in stats:
                portfolio_stats = stats['portfolio']
                risk_on_metrics.update({
                    'ir_20d': portfolio_stats.get('ir', 0.0),
                    'te_ann': portfolio_stats.get('te_ann', 0.0),
                    'cagr': portfolio_stats.get('cagr', 0.0),
                    'max_dd': portfolio_stats.get('max_dd', 0.0)
                })
            
            # Overlay metrics
            if 'overlay' in stats:
                overlay_stats = stats['overlay']
                overlay_metrics.update({
                    'ir_20d': overlay_stats.get('ir', 0.0),
                    'te_ann': overlay_stats.get('te_ann', 0.0),
                    'cagr': overlay_stats.get('cagr', 0.0),
                    'max_dd': overlay_stats.get('max_dd', 0.0)
                })
        
        return safe_metrics, risk_on_metrics, overlay_metrics
    
    def calculate_beta_metrics(self, uplift_reports: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Calculate beta metrics and trends"""
        
        if not uplift_reports:
            return {}
        
        # Extract beta data from reports
        beta_data = []
        for report in uplift_reports:
            if 'beta_target' in report and 'beta_realized' in report:
                beta_data.append({
                    'target': report['beta_target'],
                    'realized': report['beta_realized'],
                    'error': report.get('beta_error', 0.0)
                })
        
        if not beta_data:
            return {}
        
        # Calculate metrics
        latest_beta = beta_data[0]
        beta_trend = 'stable'
        
        if len(beta_data) > 1:
            # Simple trend calculation
            recent_errors = [d['error'] for d in beta_data[:3]]
            if len(recent_errors) >= 2:
                if recent_errors[0] > recent_errors[1]:
                    beta_trend = 'improving'
                elif recent_errors[0] < recent_errors[1]:
                    beta_trend = 'deteriorating'
        
        return {
            'target': latest_beta['target'],
            'realized': latest_beta['realized'],
            'error': latest_beta['error'],
            'trend': beta_trend,
            'data_points': len(beta_data)
        }
    
    def calculate_tca_metrics(self, uplift_reports: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Calculate TCA metrics"""
        
        if not uplift_reports:
            return {}
        
        # Extract TCA data from reports
        tca_data = []
        for report in uplift_reports:
            if 'tca_summary' in report:
                tca_summary = report['tca_summary']
                tca_data.append({
                    'shortfall_bps': tca_summary.get('median_shortfall_bps', 0.0),
                    'impact_bps': tca_summary.get('median_impact_bps', 0.0)
                })
        
        if not tca_data:
            return {}
        
        # Calculate metrics
        latest_tca = tca_data[0]
        
        return {
            'shortfall_bps': latest_tca['shortfall_bps'],
            'impact_bps': latest_tca['impact_bps'],
            'shortfall_breach': latest_tca['shortfall_bps'] > self.thresholds['max_tca_shortfall'],
            'impact_breach': latest_tca['impact_bps'] > self.thresholds['max_tca_impact'],
            'data_points': len(tca_data)
        }
    
    def calculate_rails_status(self, alerts: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Calculate rails status"""
        
        if not alerts:
            return {'warn_count': 0, 'crit_count': 0, 'green_days': 0}
        
        # Count alerts by level
        warn_count = 0
        crit_count = 0
        
        for alert_set in alerts:
            if isinstance(alert_set, list):
                for alert in alert_set:
                    if alert.get('level') == 'WARN':
                        warn_count += 1
                    elif alert.get('level') == 'CRIT':
                        crit_count += 1
        
        # Calculate green days (days with no CRIT alerts)
        green_days = len(alerts) - crit_count
        
        return {
            'warn_count': warn_count,
            'crit_count': crit_count,
            'green_days': green_days,
            'total_days': len(alerts)
        }
    
    def calculate_ramp_status(self, ramp_decisions: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Calculate ramp status"""
        
        if not ramp_decisions:
            return {}
        
        latest_ramp = ramp_decisions[0]
        
        return {
            'current_beta_cap': latest_ramp.get('beta_cap_next', 0.0),
            'reason': latest_ramp.get('reason', 'unknown'),
            'consecutive_pass_days': latest_ramp.get('stats', {}).get('consecutive_pass_days', 0),
            'pass_rate': latest_ramp.get('stats', {}).get('pass_rate', 0.0),
            'data_points': len(ramp_decisions)
        }
    
    def calculate_capacity_status(self, aum_report: Optional[Dict[str, Any]], capacity_report: Optional[Dict[str, Any]]) -> Dict[str, Any]:
        """Calculate capacity status"""
        
        status = {}
        
        if aum_report:
            status.update({
                'aum_max': aum_report.get('aum_max', 0.0),
                'aum_safe': aum_report.get('aum_safe', 0.0),
                'portfolio_turnover': aum_report.get('portfolio_turnover', 0.0),
                'turnover_breach': aum_report.get('summary', {}).get('turnover_breach', False)
            })
        
        if capacity_report:
            status.update({
                'capacity_breaches': capacity_report.get('symbol_metrics', {}).get('breached_symbols', 0),
                'breach_rate': capacity_report.get('symbol_metrics', {}).get('breach_rate', 0.0),
                'top_violators': capacity_report.get('top_violators', [])[:3]
            })
        
        return status
    
    def determine_overall_status(self, 
                                safe_metrics: Dict[str, float],
                                risk_on_metrics: Dict[str, float],
                                beta_metrics: Dict[str, Any],
                                tca_metrics: Dict[str, Any],
                                rails_status: Dict[str, Any]) -> str:
        """Determine overall status"""
        
        # Check key metrics
        issues = []
        
        # Check IR
        if safe_metrics.get('ir_20d', 0) < self.thresholds['min_ir']:
            issues.append("Low SAFE IR")
        
        if risk_on_metrics.get('ir_20d', 0) < self.thresholds['min_ir']:
            issues.append("Low RISK-ON IR")
        
        # Check TE
        if safe_metrics.get('te_ann', 0) > self.thresholds['max_te']:
            issues.append("High SAFE TE")
        
        if risk_on_metrics.get('te_ann', 0) > self.thresholds['max_te']:
            issues.append("High RISK-ON TE")
        
        # Check drawdown
        if safe_metrics.get('max_dd', 0) < self.thresholds['max_drawdown']:
            issues.append("High SAFE drawdown")
        
        if risk_on_metrics.get('max_dd', 0) < self.thresholds['max_drawdown']:
            issues.append("High RISK-ON drawdown")
        
        # Check beta error
        if beta_metrics.get('error', 0) > self.thresholds['max_beta_error']:
            issues.append("High beta error")
        
        # Check TCA
        if tca_metrics.get('shortfall_breach', False):
            issues.append("TCA shortfall breach")
        
        if tca_metrics.get('impact_breach', False):
            issues.append("TCA impact breach")
        
        # Check rails
        if rails_status.get('crit_count', 0) > 0:
            issues.append("Critical alerts")
        
        # Determine status
        if not issues:
            return "GREEN"
        elif len(issues) <= 2:
            return "AMBER"
        else:
            return "RED"
    
    def generate_weekly_scorecard(self, window_days: int = 5) -> WeeklyScorecard:
        """Generate weekly scorecard"""
        
        logger.info(f"Generating weekly scorecard for {window_days} days...")
        
        # Load data
        uplift_reports = self.load_mode_uplift_reports(window_days)
        alerts = self.load_alerts(window_days)
        ramp_decisions = self.load_ramp_decisions(window_days)
        aum_report = self.load_aum_report()
        capacity_report = self.load_capacity_report()
        
        # Calculate metrics
        safe_metrics, risk_on_metrics, overlay_metrics = self.calculate_mode_metrics(uplift_reports)
        beta_metrics = self.calculate_beta_metrics(uplift_reports)
        tca_metrics = self.calculate_tca_metrics(uplift_reports)
        rails_status = self.calculate_rails_status(alerts)
        ramp_status = self.calculate_ramp_status(ramp_decisions)
        capacity_status = self.calculate_capacity_status(aum_report, capacity_report)
        
        # Determine overall status
        overall_status = self.determine_overall_status(
            safe_metrics, risk_on_metrics, beta_metrics, tca_metrics, rails_status
        )
        
        # Create summary
        summary = {
            'window_days': window_days,
            'data_availability': {
                'uplift_reports': len(uplift_reports),
                'alerts': len(alerts),
                'ramp_decisions': len(ramp_decisions),
                'aum_report': aum_report is not None,
                'capacity_report': capacity_report is not None
            },
            'overall_status': overall_status,
            'key_metrics': {
                'safe_ir': safe_metrics.get('ir_20d', 0),
                'risk_on_ir': risk_on_metrics.get('ir_20d', 0),
                'beta_error': beta_metrics.get('error', 0),
                'tca_shortfall': tca_metrics.get('shortfall_bps', 0),
                'crit_alerts': rails_status.get('crit_count', 0)
            }
        }
        
        # Create scorecard
        scorecard = WeeklyScorecard(
            window_days=window_days,
            safe_metrics=safe_metrics,
            risk_on_metrics=risk_on_metrics,
            overlay_metrics=overlay_metrics,
            beta_metrics=beta_metrics,
            tca_metrics=tca_metrics,
            rails_status=rails_status,
            ramp_status=ramp_status,
            capacity_status=capacity_status,
            overall_status=overall_status,
            summary=summary,
            timestamp=datetime.now().isoformat()
        )
        
        # Write outputs
        self.write_outputs(scorecard, 'outputs/scorecard')
        
        logger.info(f"Weekly scorecard generated: {overall_status}")
        
        return scorecard
    
    def write_outputs(self, scorecard: WeeklyScorecard, outdir: str):
        """Write scorecard outputs"""
        
        outdir_path = Path(outdir)
        outdir_path.mkdir(parents=True, exist_ok=True)
        
        # JSON output
        scorecard_dict = {
            'window_days': scorecard.window_days,
            'safe_metrics': scorecard.safe_metrics,
            'risk_on_metrics': scorecard.risk_on_metrics,
            'overlay_metrics': scorecard.overlay_metrics,
            'beta_metrics': scorecard.beta_metrics,
            'tca_metrics': scorecard.tca_metrics,
            'rails_status': scorecard.rails_status,
            'ramp_status': scorecard.ramp_status,
            'capacity_status': scorecard.capacity_status,
            'overall_status': scorecard.overall_status,
            'summary': scorecard.summary,
            'timestamp': scorecard.timestamp
        }
        
        with open(outdir_path / 'WEEKLY_SCORECARD.json', 'w') as f:
            json.dump(scorecard_dict, f, indent=2)
        
        # Markdown summary
        markdown_content = self.generate_markdown_summary(scorecard)
        
        with open(outdir_path / 'WEEKLY_SCORECARD.md', 'w') as f:
            f.write(markdown_content)
        
        logger.info(f"Weekly scorecard outputs written to {outdir_path}")
    
    def generate_markdown_summary(self, scorecard: WeeklyScorecard) -> str:
        """Generate markdown summary of weekly scorecard"""
        
        # Status emoji
        status_emoji = {
            'GREEN': '🟢',
            'AMBER': '🟡',
            'RED': '🔴'
        }
        
        markdown = f"""# Weekly Go-Live Scorecard

## Overall Status
**{status_emoji.get(scorecard.overall_status, '⚪')} {scorecard.overall_status}** | **Window**: {scorecard.window_days} days

## Mode Performance

### SAFE Mode
- **IR (20d)**: {scorecard.safe_metrics.get('ir_20d', 0):.2f}
- **TE (ann)**: {scorecard.safe_metrics.get('te_ann', 0):.1%}
- **CAGR**: {scorecard.safe_metrics.get('cagr', 0):.1%}
- **Max DD**: {scorecard.safe_metrics.get('max_dd', 0):.1%}

### RISK-ON Mode
- **IR (20d)**: {scorecard.risk_on_metrics.get('ir_20d', 0):.2f}
- **TE (ann)**: {scorecard.risk_on_metrics.get('te_ann', 0):.1%}
- **CAGR**: {scorecard.risk_on_metrics.get('cagr', 0):.1%}
- **Max DD**: {scorecard.risk_on_metrics.get('max_dd', 0):.1%}

### Overlay Performance
- **IR (20d)**: {scorecard.overlay_metrics.get('ir_20d', 0):.2f}
- **TE (ann)**: {scorecard.overlay_metrics.get('te_ann', 0):.1%}
- **CAGR**: {scorecard.overlay_metrics.get('cagr', 0):.1%}
- **Max DD**: {scorecard.overlay_metrics.get('max_dd', 0):.1%}

## Beta Management
- **Target**: {scorecard.beta_metrics.get('target', 0):.3f}
- **Realized**: {scorecard.beta_metrics.get('realized', 0):.3f}
- **Error**: {scorecard.beta_metrics.get('error', 0):.3f}
- **Trend**: {scorecard.beta_metrics.get('trend', 'unknown')}

## Transaction Costs
- **Shortfall**: {scorecard.tca_metrics.get('shortfall_bps', 0):.1f} bps
- **Impact**: {scorecard.tca_metrics.get('impact_bps', 0):.1f} bps
- **Shortfall Breach**: {'Yes' if scorecard.tca_metrics.get('shortfall_breach', False) else 'No'}
- **Impact Breach**: {'Yes' if scorecard.tca_metrics.get('impact_breach', False) else 'No'}

## Safety Rails
- **Warnings**: {scorecard.rails_status.get('warn_count', 0)}
- **Critical Alerts**: {scorecard.rails_status.get('crit_count', 0)}
- **Green Days**: {scorecard.rails_status.get('green_days', 0)}/{scorecard.rails_status.get('total_days', 0)}

## Ramp Status
- **Current β Cap**: {scorecard.ramp_status.get('current_beta_cap', 0):.3f}
- **Consecutive Pass Days**: {scorecard.ramp_status.get('consecutive_pass_days', 0)}
- **Pass Rate**: {scorecard.ramp_status.get('pass_rate', 0):.1%}
- **Reason**: {scorecard.ramp_status.get('reason', 'unknown')}

## Capacity Management
- **AUM Max**: ₹{scorecard.capacity_status.get('aum_max', 0):,.0f}
- **AUM Safe**: ₹{scorecard.capacity_status.get('aum_safe', 0):,.0f}
- **Portfolio Turnover**: {scorecard.capacity_status.get('portfolio_turnover', 0):.1%}
- **Capacity Breaches**: {scorecard.capacity_status.get('capacity_breaches', 0)}

## Data Availability
- **Uplift Reports**: {scorecard.summary['data_availability']['uplift_reports']}/{scorecard.window_days}
- **Alerts**: {scorecard.summary['data_availability']['alerts']}/{scorecard.window_days}
- **Ramp Decisions**: {scorecard.summary['data_availability']['ramp_decisions']}/{scorecard.window_days}
- **AUM Report**: {'✅' if scorecard.summary['data_availability']['aum_report'] else '❌'}
- **Capacity Report**: {'✅' if scorecard.summary['data_availability']['capacity_report'] else '❌'}

## Go-Live Recommendation
**Status**: {scorecard.overall_status}
**Timestamp**: {scorecard.timestamp}
"""
        
        return markdown

def main():
    """Main CLI function"""
    parser = argparse.ArgumentParser(description='Weekly Scorecard')
    parser.add_argument('--window', type=int, default=5, help='Window days for analysis')
    parser.add_argument('--outdir', default='outputs/scorecard', help='Output directory')
    
    args = parser.parse_args()
    
    try:
        # Initialize generator
        generator = WeeklyScorecardGenerator()
        
        # Generate weekly scorecard
        scorecard = generator.generate_weekly_scorecard(args.window)
        
        logger.info("Weekly scorecard completed successfully")
        
    except Exception as e:
        logger.error(f"Weekly scorecard failed: {e}")
        raise

if __name__ == '__main__':
    main()




