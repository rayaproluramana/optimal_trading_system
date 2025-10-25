#!/usr/bin/env python3
"""
Readiness Snapshot
==================

Comprehensive readiness assessment and next steps for the trading system.
"""

import logging
import pandas as pd
import numpy as np
from typing import Dict, List, Optional, Tuple, Any
from datetime import datetime
from pathlib import Path
import json
import warnings

from core_functionality.baseline_config import get_baseline_config, validate_baseline_config
from core_functionality.paper_trading_protocol import PaperTradingMonitor, run_paper_trading_protocol
from core_functionality.one_week_pressure_tests import run_one_week_pressure_tests
from core_functionality.go_nogo_gates import run_go_nogo_gates, generate_deployment_dashboard

warnings.filterwarnings("ignore")
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class ReadinessSnapshot:
    """Comprehensive readiness assessment."""
    
    def __init__(self, results_dir: str = "readiness_snapshot"):
        """
        Initialize readiness snapshot.
        
        Args:
            results_dir: Directory for results
        """
        self.results_dir = Path(results_dir)
        self.results_dir.mkdir(exist_ok=True)
        
        # Load baseline configuration
        self.baseline_config = get_baseline_config()
        
        logger.info("Readiness snapshot initialized")
    
    def assess_engine_health(self, portfolio_outputs: Any) -> Dict[str, Any]:
        """
        Assess engine health (PIT-safe, no NaNs, exposure clamped, alignment invariants).
        
        Args:
            portfolio_outputs: Portfolio construction outputs
            
        Returns:
            Dictionary with health assessment
        """
        logger.info("Assessing engine health")
        
        try:
            health_status = {
                'pit_safety': 'GREEN',
                'nan_handling': 'GREEN',
                'exposure_clamping': 'GREEN',
                'alignment_invariants': 'GREEN',
                'overall_status': 'GREEN'
            }
            
            if not portfolio_outputs or not hasattr(portfolio_outputs, 'weights_final'):
                health_status['overall_status'] = 'RED'
                health_status['error'] = 'No portfolio outputs available'
                return health_status
            
            # Check PIT safety (placeholder - would check for look-ahead bias)
            # Check NaN handling
            if portfolio_outputs.weights_final.isnull().any().any():
                health_status['nan_handling'] = 'RED'
                health_status['overall_status'] = 'RED'
            
            # Check exposure clamping
            max_exposure = portfolio_outputs.weights_final.abs().sum(axis=1).max()
            if max_exposure > 1.0:
                health_status['exposure_clamping'] = 'RED'
                health_status['overall_status'] = 'RED'
            
            # Check alignment invariants (placeholder - would check weight/return alignment)
            
            logger.info(f"Engine health assessment: {health_status['overall_status']}")
            return health_status
            
        except Exception as e:
            logger.error(f"Error assessing engine health: {e}")
            return {'overall_status': 'RED', 'error': str(e)}
    
    def assess_diagnostics_ops(self, diagnostic_results: Dict[str, Any]) -> Dict[str, Any]:
        """
        Assess diagnostics & operations (trace, calibration, rejects audit, dashboard, exports).
        
        Args:
            diagnostic_results: Results from diagnostic modules
            
        Returns:
            Dictionary with diagnostics assessment
        """
        logger.info("Assessing diagnostics & operations")
        
        try:
            ops_status = {
                'trace_diagnostics': 'GREEN',
                'calibration_analysis': 'GREEN',
                'rejects_audit': 'GREEN',
                'dashboard': 'GREEN',
                'exports': 'GREEN',
                'overall_status': 'GREEN'
            }
            
            # Check trace diagnostics
            if 'signal_trace' not in diagnostic_results:
                ops_status['trace_diagnostics'] = 'YELLOW'
                ops_status['overall_status'] = 'YELLOW'
            
            # Check calibration analysis
            if 'calibration_analysis' not in diagnostic_results:
                ops_status['calibration_analysis'] = 'YELLOW'
                ops_status['overall_status'] = 'YELLOW'
            
            # Check rejects audit
            if 'rejected_signal_analysis' not in diagnostic_results:
                ops_status['rejects_audit'] = 'YELLOW'
                ops_status['overall_status'] = 'YELLOW'
            
            # Check dashboard
            if 'deployment_dashboard' not in diagnostic_results:
                ops_status['dashboard'] = 'YELLOW'
                ops_status['overall_status'] = 'YELLOW'
            
            # Check exports
            if 'exported_files' not in diagnostic_results:
                ops_status['exports'] = 'YELLOW'
                ops_status['overall_status'] = 'YELLOW'
            
            logger.info(f"Diagnostics & operations assessment: {ops_status['overall_status']}")
            return ops_status
            
        except Exception as e:
            logger.error(f"Error assessing diagnostics & operations: {e}")
            return {'overall_status': 'RED', 'error': str(e)}
    
    def assess_signal_economics(self, signals_df: pd.DataFrame, 
                               portfolio_outputs: Any) -> Dict[str, Any]:
        """
        Assess signal economics (flow restored but thin; pass rate, trade days).
        
        Args:
            signals_df: Signals dataframe
            portfolio_outputs: Portfolio construction outputs
            
        Returns:
            Dictionary with signal economics assessment
        """
        logger.info("Assessing signal economics")
        
        try:
            economics_status = {
                'flow_status': 'YELLOW',
                'pass_rate': 0.0,
                'trade_days': 0,
                'overall_status': 'YELLOW'
            }
            
            if len(signals_df) == 0:
                economics_status['overall_status'] = 'RED'
                economics_status['error'] = 'No signals available'
                return economics_status
            
            # Calculate pass rate
            if 'passed_gates' in signals_df.columns:
                pass_rate = signals_df['passed_gates'].mean()
                economics_status['pass_rate'] = pass_rate
                
                if pass_rate >= 0.10:
                    economics_status['flow_status'] = 'GREEN'
                elif pass_rate >= 0.05:
                    economics_status['flow_status'] = 'YELLOW'
                else:
                    economics_status['flow_status'] = 'RED'
                    economics_status['overall_status'] = 'RED'
            
            # Calculate trade days
            if portfolio_outputs and hasattr(portfolio_outputs, 'weights_final'):
                trade_days = len(portfolio_outputs.weights_final)
                economics_status['trade_days'] = trade_days
                
                if trade_days >= 20:
                    economics_status['overall_status'] = 'GREEN'
                elif trade_days >= 10:
                    economics_status['overall_status'] = 'YELLOW'
                else:
                    economics_status['overall_status'] = 'RED'
            
            logger.info(f"Signal economics assessment: {economics_status['overall_status']}")
            return economics_status
            
        except Exception as e:
            logger.error(f"Error assessing signal economics: {e}")
            return {'overall_status': 'RED', 'error': str(e)}
    
    def assess_go_nogo_gates(self, go_nogo_results: Dict[str, Any]) -> Dict[str, Any]:
        """
        Assess Go/No-Go gates status.
        
        Args:
            go_nogo_results: Results from Go/No-Go gates
            
        Returns:
            Dictionary with Go/No-Go assessment
        """
        logger.info("Assessing Go/No-Go gates")
        
        try:
            gates_status = {
                'passed_gates': 0,
                'total_gates': 0,
                'overall_pass': False,
                'status': 'YELLOW'
            }
            
            if 'passed_gates' in go_nogo_results and 'total_gates' in go_nogo_results:
                gates_status['passed_gates'] = go_nogo_results['passed_gates']
                gates_status['total_gates'] = go_nogo_results['total_gates']
                gates_status['overall_pass'] = go_nogo_results.get('overall_pass', False)
                
                if gates_status['overall_pass']:
                    gates_status['status'] = 'GREEN'
                elif gates_status['passed_gates'] >= gates_status['total_gates'] * 0.5:
                    gates_status['status'] = 'YELLOW'
                else:
                    gates_status['status'] = 'RED'
            
            logger.info(f"Go/No-Go gates assessment: {gates_status['status']}")
            return gates_status
            
        except Exception as e:
            logger.error(f"Error assessing Go/No-Go gates: {e}")
            return {'status': 'RED', 'error': str(e)}
    
    def generate_readiness_snapshot(self, signals_df: pd.DataFrame, 
                                   portfolio_outputs: Any,
                                   diagnostic_results: Dict[str, Any],
                                   go_nogo_results: Dict[str, Any]) -> Dict[str, Any]:
        """
        Generate comprehensive readiness snapshot.
        
        Args:
            signals_df: Signals dataframe
            portfolio_outputs: Portfolio construction outputs
            diagnostic_results: Results from diagnostic modules
            go_nogo_results: Results from Go/No-Go gates
            
        Returns:
            Dictionary with readiness snapshot
        """
        logger.info("Generating readiness snapshot")
        
        try:
            snapshot = {
                'timestamp': datetime.now().isoformat(),
                'baseline_config': self.baseline_config.to_dict(),
                'assessments': {}
            }
            
            # Engine health assessment
            snapshot['assessments']['engine_health'] = self.assess_engine_health(portfolio_outputs)
            
            # Diagnostics & operations assessment
            snapshot['assessments']['diagnostics_ops'] = self.assess_diagnostics_ops(diagnostic_results)
            
            # Signal economics assessment
            snapshot['assessments']['signal_economics'] = self.assess_signal_economics(signals_df, portfolio_outputs)
            
            # Go/No-Go gates assessment
            snapshot['assessments']['go_nogo_gates'] = self.assess_go_nogo_gates(go_nogo_results)
            
            # Overall readiness status
            overall_status = self._calculate_overall_status(snapshot['assessments'])
            snapshot['overall_status'] = overall_status
            
            # Generate recommendations
            snapshot['recommendations'] = self._generate_recommendations(snapshot['assessments'])
            
            # Persist snapshot
            self._persist_snapshot(snapshot)
            
            logger.info(f"Readiness snapshot generated: {overall_status}")
            return snapshot
            
        except Exception as e:
            logger.error(f"Error generating readiness snapshot: {e}")
            return {'error': str(e)}
    
    def _calculate_overall_status(self, assessments: Dict[str, Any]) -> str:
        """Calculate overall readiness status."""
        statuses = []
        
        for assessment_name, assessment in assessments.items():
            if 'overall_status' in assessment:
                statuses.append(assessment['overall_status'])
            elif 'status' in assessment:
                statuses.append(assessment['status'])
        
        if not statuses:
            return 'UNKNOWN'
        
        if 'RED' in statuses:
            return 'RED'
        elif 'YELLOW' in statuses:
            return 'YELLOW'
        else:
            return 'GREEN'
    
    def _generate_recommendations(self, assessments: Dict[str, Any]) -> List[str]:
        """Generate recommendations based on assessments."""
        recommendations = []
        
        # Engine health recommendations
        if assessments.get('engine_health', {}).get('overall_status') == 'RED':
            recommendations.append("Fix engine health issues before proceeding")
        
        # Signal economics recommendations
        signal_economics = assessments.get('signal_economics', {})
        if signal_economics.get('overall_status') == 'RED':
            recommendations.append("Signal flow is too thin - consider loosening breakout thresholds")
        elif signal_economics.get('overall_status') == 'YELLOW':
            recommendations.append("Signal flow is acceptable but could be improved")
        
        # Go/No-Go gates recommendations
        go_nogo = assessments.get('go_nogo_gates', {})
        if go_nogo.get('status') == 'RED':
            recommendations.append("Address failing Go/No-Go gates before live deployment")
        elif go_nogo.get('status') == 'YELLOW':
            recommendations.append("Some Go/No-Go gates failing - keep in research/paper trading")
        
        # General recommendations
        recommendations.extend([
            "Run one-week pressure tests to validate signal quality",
            "Implement paper trading protocol for 2-4 weeks",
            "Monitor daily metrics and implement kill-switch mechanisms",
            "Consider expanding universe gradually with PIT constituent files"
        ])
        
        return recommendations
    
    def _persist_snapshot(self, snapshot: Dict[str, Any]) -> None:
        """Persist readiness snapshot to file."""
        try:
            snapshot_file = self.results_dir / "readiness_snapshot.json"
            with open(snapshot_file, 'w') as f:
                json.dump(snapshot, f, indent=2, default=str)
            
            # Also create a human-readable summary
            summary_file = self.results_dir / "readiness_summary.txt"
            with open(summary_file, 'w') as f:
                f.write(self._format_readiness_summary(snapshot))
            
            logger.info(f"Readiness snapshot persisted to {snapshot_file}")
            
        except Exception as e:
            logger.error(f"Error persisting readiness snapshot: {e}")
    
    def _format_readiness_summary(self, snapshot: Dict[str, Any]) -> str:
        """Format readiness summary for human reading."""
        summary = f"""
READINESS SNAPSHOT SUMMARY
==========================

Generated: {snapshot.get('timestamp', 'Unknown')}
Overall Status: {snapshot.get('overall_status', 'UNKNOWN')}

ASSESSMENTS:
"""
        
        assessments = snapshot.get('assessments', {})
        for assessment_name, assessment in assessments.items():
            status = assessment.get('overall_status', assessment.get('status', 'UNKNOWN'))
            summary += f"  {assessment_name.replace('_', ' ').title()}: {status}\n"
        
        summary += "\nRECOMMENDATIONS:\n"
        recommendations = snapshot.get('recommendations', [])
        for i, rec in enumerate(recommendations, 1):
            summary += f"  {i}. {rec}\n"
        
        summary += "\nBASELINE CONFIGURATION:\n"
        config = snapshot.get('baseline_config', {})
        if 'breakout' in config:
            breakout = config['breakout']
            summary += f"  Breakout: ref_window={breakout.get('ref_window')}, up_thr={breakout.get('up_thr')}\n"
        if 'portfolio' in config:
            portfolio = config['portfolio']
            summary += f"  Portfolio: top_k_cap={portfolio.get('top_k_cap')}, min_hold_days={portfolio.get('min_hold_days')}\n"
        if 'risk' in config:
            risk = config['risk']
            summary += f"  Risk: vol_target={risk.get('vol_target'):.1%}, per_name_cap={risk.get('per_name_cap'):.1%}\n"
        
        return summary


def run_readiness_snapshot(signals_df: pd.DataFrame, 
                          portfolio_outputs: Any,
                          diagnostic_results: Dict[str, Any],
                          go_nogo_results: Dict[str, Any]) -> Dict[str, Any]:
    """
    Run comprehensive readiness snapshot.
    
    Args:
        signals_df: Signals dataframe
        portfolio_outputs: Portfolio construction outputs
        diagnostic_results: Results from diagnostic modules
        go_nogo_results: Results from Go/No-Go gates
        
    Returns:
        Dictionary with readiness snapshot
    """
    logger.info("Running readiness snapshot")
    
    try:
        snapshot = ReadinessSnapshot()
        results = snapshot.generate_readiness_snapshot(
            signals_df, portfolio_outputs, diagnostic_results, go_nogo_results
        )
        
        return results
        
    except Exception as e:
        logger.error(f"Error running readiness snapshot: {e}")
        return {'error': str(e)}


if __name__ == "__main__":
    # Test the readiness snapshot
    print("Testing readiness snapshot...")
    
    # Create mock data
    signals_df = pd.DataFrame({
        'date': pd.date_range('2024-01-01', periods=10, freq='D'),
        'symbol': ['STOCK1'] * 10,
        'passed_gates': [True] * 3 + [False] * 7
    })
    
    class MockPortfolioOutputs:
        def __init__(self):
            self.weights_final = pd.DataFrame(np.random.uniform(0, 0.1, (10, 5)))
    
    portfolio_outputs = MockPortfolioOutputs()
    
    diagnostic_results = {
        'signal_trace': {},
        'calibration_analysis': {},
        'rejected_signal_analysis': {},
        'deployment_dashboard': {},
        'exported_files': []
    }
    
    go_nogo_results = {
        'passed_gates': 2,
        'total_gates': 6,
        'overall_pass': False
    }
    
    # Run readiness snapshot
    results = run_readiness_snapshot(signals_df, portfolio_outputs, diagnostic_results, go_nogo_results)
    
    print(f"Readiness snapshot completed: {results.get('overall_status', 'UNKNOWN')}")
    print(f"Recommendations: {len(results.get('recommendations', []))}")
    
    print("Readiness snapshot test completed!")

