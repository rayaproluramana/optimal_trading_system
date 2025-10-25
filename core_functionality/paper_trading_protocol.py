#!/usr/bin/env python3
"""
Paper Trading Protocol
======================

2-4 week paper trading protocol with daily monitoring and kill-switch mechanisms.
"""

import logging
import pandas as pd
import numpy as np
from typing import Dict, List, Optional, Tuple, Any
from datetime import datetime, timedelta
from pathlib import Path
import json
import warnings

from core_functionality.baseline_config import get_baseline_config, validate_baseline_config

warnings.filterwarnings("ignore")
logger = logging.getLogger(__name__)


class PaperTradingMonitor:
    """Paper trading monitor with kill-switch mechanisms."""
    
    def __init__(self, config: Optional[Dict[str, Any]] = None, results_dir: str = "paper_trading"):
        """
        Initialize paper trading monitor.
        
        Args:
            config: Configuration dictionary
            results_dir: Directory for results
        """
        self.config = config or get_baseline_config().to_dict()
        self.results_dir = Path(results_dir)
        self.results_dir.mkdir(exist_ok=True)
        
        # Initialize tracking
        self.daily_metrics = []
        self.kill_switch_triggers = []
        self.rolling_ir_history = []
        
        # Kill-switch parameters
        self.ir_threshold = 0.0
        self.ir_window = 20
        self.ir_failures_threshold = 3
        self.cost_excess_threshold = 0.50  # 50% excess
        
        logger.info("Paper trading monitor initialized")
    
    def record_daily_metrics(self, date: str, metrics: Dict[str, Any]) -> None:
        """
        Record daily metrics for monitoring.
        
        Args:
            date: Trading date
            metrics: Daily metrics dictionary
        """
        daily_record = {
            'date': date,
            'timestamp': datetime.now().isoformat(),
            **metrics
        }
        
        self.daily_metrics.append(daily_record)
        
        # Persist to file
        self._persist_daily_metrics()
        
        logger.info(f"Daily metrics recorded for {date}")
    
    def check_kill_switch(self, current_ir: float, realized_cost: float, planned_cost: float) -> Tuple[bool, str]:
        """
        Check if kill-switch should be triggered.
        
        Args:
            current_ir: Current Information Ratio
            realized_cost: Realized cost
            planned_cost: Planned cost
            
        Returns:
            Tuple of (should_kill, reason)
        """
        should_kill = False
        reason = ""
        
        # Check rolling IR
        self.rolling_ir_history.append(current_ir)
        if len(self.rolling_ir_history) > self.ir_window:
            self.rolling_ir_history.pop(0)
        
        if len(self.rolling_ir_history) >= self.ir_window:
            rolling_ir = np.mean(self.rolling_ir_history[-self.ir_window:])
            
            if rolling_ir < self.ir_threshold:
                consecutive_failures = self._count_consecutive_ir_failures()
                if consecutive_failures >= self.ir_failures_threshold:
                    should_kill = True
                    reason = f"Rolling {self.ir_window}D IR < {self.ir_threshold} for {consecutive_failures} consecutive periods"
        
        # Check cost excess
        if realized_cost > 0 and planned_cost > 0:
            cost_excess = (realized_cost - planned_cost) / planned_cost
            if cost_excess > self.cost_excess_threshold:
                should_kill = True
                reason = f"Realized cost {cost_excess:.1%} > planned by {self.cost_excess_threshold:.1%}"
        
        if should_kill:
            self.kill_switch_triggers.append({
                'date': datetime.now().strftime('%Y-%m-%d'),
                'reason': reason,
                'current_ir': current_ir,
                'realized_cost': realized_cost,
                'planned_cost': planned_cost
            })
            logger.warning(f"Kill-switch triggered: {reason}")
        
        return should_kill, reason
    
    def _count_consecutive_ir_failures(self) -> int:
        """Count consecutive IR failures."""
        count = 0
        for ir in reversed(self.rolling_ir_history):
            if ir < self.ir_threshold:
                count += 1
            else:
                break
        return count
    
    def _persist_daily_metrics(self) -> None:
        """Persist daily metrics to file."""
        try:
            metrics_file = self.results_dir / "daily_metrics.json"
            with open(metrics_file, 'w') as f:
                json.dump(self.daily_metrics, f, indent=2, default=str)
        except Exception as e:
            logger.error(f"Error persisting daily metrics: {e}")
    
    def generate_daily_report(self, date: str) -> Dict[str, Any]:
        """
        Generate daily report.
        
        Args:
            date: Trading date
            
        Returns:
            Dictionary with daily report
        """
        report = {
            'date': date,
            'timestamp': datetime.now().isoformat(),
            'config': self.config,
            'kill_switch_status': 'ACTIVE' if not self.kill_switch_triggers else 'TRIGGERED',
            'metrics_summary': self._get_metrics_summary(),
            'recommendations': self._get_daily_recommendations()
        }
        
        # Persist report
        report_file = self.results_dir / f"daily_report_{date}.json"
        with open(report_file, 'w') as f:
            json.dump(report, f, indent=2, default=str)
        
        return report
    
    def _get_metrics_summary(self) -> Dict[str, Any]:
        """Get metrics summary."""
        if not self.daily_metrics:
            return {}
        
        recent_metrics = self.daily_metrics[-7:]  # Last 7 days
        
        summary = {
            'total_days': len(self.daily_metrics),
            'recent_days': len(recent_metrics),
            'avg_passers': np.mean([m.get('passers_count', 0) for m in recent_metrics]),
            'avg_pass_rate': np.mean([m.get('pass_rate', 0) for m in recent_metrics]),
            'avg_turnover': np.mean([m.get('turnover', 0) for m in recent_metrics]),
            'avg_costs': np.mean([m.get('realized_costs', 0) for m in recent_metrics])
        }
        
        return summary
    
    def _get_daily_recommendations(self) -> List[str]:
        """Get daily recommendations."""
        recommendations = []
        
        if not self.daily_metrics:
            return ["No data available for recommendations"]
        
        recent_metrics = self.daily_metrics[-7:]  # Last 7 days
        
        # Check pass rate
        avg_pass_rate = np.mean([m.get('pass_rate', 0) for m in recent_metrics])
        if avg_pass_rate < 0.05:
            recommendations.append("Pass rate < 5% - consider loosening breakout thresholds")
        elif avg_pass_rate > 0.25:
            recommendations.append("Pass rate > 25% - consider tightening breakout thresholds")
        
        # Check turnover
        avg_turnover = np.mean([m.get('turnover', 0) for m in recent_metrics])
        if avg_turnover > 0.5:
            recommendations.append("High turnover - consider increasing min_hold_days")
        
        # Check costs
        avg_costs = np.mean([m.get('realized_costs', 0) for m in recent_metrics])
        if avg_costs > 0.15:  # 15 bps
            recommendations.append("High costs - consider tightening ADV caps")
        
        if not recommendations:
            recommendations.append("No immediate recommendations - system performing within normal ranges")
        
        return recommendations


def run_paper_trading_protocol(start_date: str, end_date: str, 
                             config: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """
    Run paper trading protocol for specified period.
    
    Args:
        start_date: Start date (YYYY-MM-DD)
        end_date: End date (YYYY-MM-DD)
        config: Configuration dictionary
        
    Returns:
        Dictionary with protocol results
    """
    logger.info(f"Starting paper trading protocol: {start_date} to {end_date}")
    
    try:
        # Initialize monitor
        monitor = PaperTradingMonitor(config)
        
        # Validate configuration
        baseline_config = get_baseline_config()
        if not validate_baseline_config(baseline_config):
            raise ValueError("Baseline configuration validation failed")
        
        # Generate date range
        start_dt = pd.to_datetime(start_date)
        end_dt = pd.to_datetime(end_date)
        date_range = pd.date_range(start_dt, end_dt, freq='D')
        
        protocol_results = {
            'start_date': start_date,
            'end_date': end_date,
            'total_days': len(date_range),
            'trading_days': 0,
            'kill_switch_triggers': [],
            'daily_reports': [],
            'final_summary': {}
        }
        
        # Simulate daily trading (placeholder - would integrate with actual backtest)
        for date in date_range:
            date_str = date.strftime('%Y-%m-%d')
            
            # Skip weekends (placeholder logic)
            if date.weekday() >= 5:
                continue
            
            protocol_results['trading_days'] += 1
            
            # Mock daily metrics (would come from actual backtest)
            daily_metrics = {
                'passers_count': np.random.randint(1, 10),
                'pass_rate': np.random.uniform(0.05, 0.20),
                'regime_pass_rate': np.random.uniform(0.10, 0.25),
                'median_gap_to_ref_high_atr': np.random.uniform(0.1, 0.5),
                'score_decile_returns_1d': np.random.uniform(-0.02, 0.02),
                'score_decile_returns_3d': np.random.uniform(-0.03, 0.03),
                'score_decile_returns_5d': np.random.uniform(-0.04, 0.04),
                'turnover': np.random.uniform(0.1, 0.4),
                'realized_costs': np.random.uniform(0.05, 0.12),
                'planned_costs': 0.075,
                'sector_mix': {'Technology': 0.3, 'Financials': 0.25, 'Healthcare': 0.2, 'Others': 0.25}
            }
            
            # Record metrics
            monitor.record_daily_metrics(date_str, daily_metrics)
            
            # Check kill-switch
            current_ir = np.random.uniform(-0.1, 0.2)  # Mock IR
            should_kill, reason = monitor.check_kill_switch(
                current_ir, daily_metrics['realized_costs'], daily_metrics['planned_costs']
            )
            
            if should_kill:
                protocol_results['kill_switch_triggers'].append({
                    'date': date_str,
                    'reason': reason
                })
                logger.warning(f"Kill-switch triggered on {date_str}: {reason}")
                break
            
            # Generate daily report
            daily_report = monitor.generate_daily_report(date_str)
            protocol_results['daily_reports'].append(daily_report)
        
        # Generate final summary
        protocol_results['final_summary'] = {
            'total_trading_days': protocol_results['trading_days'],
            'kill_switch_triggered': len(protocol_results['kill_switch_triggers']) > 0,
            'avg_pass_rate': np.mean([m.get('pass_rate', 0) for m in monitor.daily_metrics]),
            'avg_turnover': np.mean([m.get('turnover', 0) for m in monitor.daily_metrics]),
            'avg_costs': np.mean([m.get('realized_costs', 0) for m in monitor.daily_metrics]),
            'config_used': monitor.config
        }
        
        # Persist protocol results
        results_file = monitor.results_dir / "protocol_results.json"
        with open(results_file, 'w') as f:
            json.dump(protocol_results, f, indent=2, default=str)
        
        logger.info(f"Paper trading protocol completed: {protocol_results['trading_days']} trading days")
        return protocol_results
        
    except Exception as e:
        logger.error(f"Error running paper trading protocol: {e}")
        return {
            'error': str(e),
            'start_date': start_date,
            'end_date': end_date
        }


def generate_paper_trading_summary(protocol_results: Dict[str, Any]) -> str:
    """
    Generate paper trading summary report.
    
    Args:
        protocol_results: Results from paper trading protocol
        
    Returns:
        Formatted summary string
    """
    if 'error' in protocol_results:
        return f"Paper trading protocol failed: {protocol_results['error']}"
    
    summary = f"""
PAPER TRADING PROTOCOL SUMMARY
==============================

Period: {protocol_results['start_date']} to {protocol_results['end_date']}
Total Trading Days: {protocol_results['trading_days']}
Kill-Switch Triggered: {'YES' if protocol_results['kill_switch_triggers'] else 'NO'}

Performance Summary:
  Average Pass Rate: {protocol_results['final_summary']['avg_pass_rate']:.1%}
  Average Turnover: {protocol_results['final_summary']['avg_turnover']:.1%}
  Average Costs: {protocol_results['final_summary']['avg_costs']:.3f}

Kill-Switch Triggers: {len(protocol_results['kill_switch_triggers'])}
"""
    
    if protocol_results['kill_switch_triggers']:
        summary += "\nKill-Switch Details:\n"
        for trigger in protocol_results['kill_switch_triggers']:
            summary += f"  {trigger['date']}: {trigger['reason']}\n"
    
    summary += "\nConfiguration Used:\n"
    config = protocol_results['final_summary']['config_used']
    summary += f"  Breakout: ref_window={config['breakout']['ref_window']}, up_thr={config['breakout']['up_thr']}\n"
    summary += f"  Portfolio: top_k_cap={config['portfolio']['top_k_cap']}, min_hold_days={config['portfolio']['min_hold_days']}\n"
    summary += f"  Risk: vol_target={config['risk']['vol_target']:.1%}, per_name_cap={config['risk']['per_name_cap']:.1%}\n"
    
    return summary


if __name__ == "__main__":
    # Test paper trading protocol
    print("Testing paper trading protocol...")
    
    # Run 2-week protocol
    start_date = "2024-01-01"
    end_date = "2024-01-14"
    
    results = run_paper_trading_protocol(start_date, end_date)
    
    # Generate summary
    summary = generate_paper_trading_summary(results)
    print(summary)
    
    print("Paper trading protocol test completed!")

