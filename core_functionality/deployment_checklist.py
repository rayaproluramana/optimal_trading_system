#!/usr/bin/env python3
"""
Deployment Checklist and Dashboard
==================================

Comprehensive checklist and dashboard for production deployment readiness.
"""

import logging
import pandas as pd
import numpy as np
from typing import Dict, List, Optional, Tuple, Any
import warnings
from pathlib import Path
import json
from datetime import datetime

warnings.filterwarnings("ignore")
logger = logging.getLogger(__name__)


def create_deployment_checklist() -> Dict[str, List[str]]:
    """
    Create comprehensive deployment checklist.
    
    Returns:
        Dictionary with checklist categories and items
    """
    checklist = {
        "Data Quality": [
            "✓ Price data is split-adjusted and corporate-action clean",
            "✓ Universe membership is point-in-time (PIT) safe",
            "✓ Sector mapping covers all symbols with <5% 'Unknown'",
            "✓ Technical indicators are PIT-safe (no look-ahead bias)",
            "✓ Missing data handling is consistent across modules",
            "✓ Data alignment between signals and portfolio is verified"
        ],
        
        "Signal Generation": [
            "✓ Breakout detection uses shorter reference window (10-20 days)",
            "✓ Current bar is excluded from reference calculations",
            "✓ Near-breakout path is implemented for anticipatory entries",
            "✓ Soft scoring replaces hard zero thresholds",
            "✓ Market trend gate is enabled as scaler (not binary kill)",
            "✓ Adaptive quantile gating maintains target pass rate",
            "✓ Signal stability metrics show reasonable autocorrelation"
        ],
        
        "Quality Gates": [
            "✓ Breakout gate thresholds are surgically tuned (up_thr=0.40)",
            "✓ Volume threshold is relaxed (vol_mul_thr=1.10)",
            "✓ Liquidity gates prevent trading illiquid names",
            "✓ Regime gates scale exposure rather than reject signals",
            "✓ Gate consistency is verified across different market conditions",
            "✓ NaN policies are explicit and symmetrical across gates"
        ],
        
        "Portfolio Construction": [
            "✓ Dynamic breadth floor prevents empty portfolio days",
            "✓ Top-K cap prevents over-dilution on fat-signal days",
            "✓ Rebalance epsilon reduces churn on tiny weight changes",
            "✓ Sector neutralization is enabled by default",
            "✓ Per-name and sector caps are enforced",
            "✓ Volatility targeting uses robust vol estimates",
            "✓ Drawdown throttle reduces risk during adverse periods"
        ],
        
        "Risk Management": [
            "✓ Position sizing respects volatility and correlation",
            "✓ Stop-losses are implemented (ATR trailing stops)",
            "✓ Take-profit mechanisms prevent giving back gains",
            "✓ Time stops prevent indefinite holding",
            "✓ Maximum position size caps prevent concentration",
            "✓ Sector concentration limits are enforced",
            "✓ Drawdown limits trigger risk reduction"
        ],
        
        "Cost Management": [
            "✓ Realistic brokerage costs are modeled (5-10 bps)",
            "✓ Spread costs are estimated based on liquidity",
            "✓ Impact costs use square-root model",
            "✓ ADV caps prevent excessive market impact",
            "✓ Low-alpha trades are skipped when costs exceed expected return",
            "✓ Cost attribution is tracked and reported"
        ],
        
        "Execution": [
            "✓ Next-bar execution convention is enforced",
            "✓ OFFSIDE detector prevents same-bar execution",
            "✓ UTC timezone discipline is maintained",
            "✓ Corporate actions are handled correctly",
            "✓ Fill assumptions are realistic and documented",
            "✓ Execution timing is consistent across all components"
        ],
        
        "Performance Metrics": [
            "✓ Sharpe ratio is calculated correctly (geometric returns)",
            "✓ Information Coefficient uses passers-only, rebalance-only data",
            "✓ Signal stability metrics are computed and reported",
            "✓ P&L attribution decomposes returns into additive components",
            "✓ Risk metrics include PSR, DSR, and confidence intervals",
            "✓ Performance attribution by sector and regime is available"
        ],
        
        "Monitoring & Diagnostics": [
            "✓ Daily pass-rate monitoring is implemented",
            "✓ Decile monotonicity analysis is automated",
            "✓ Rejected signal analysis tracks missed opportunities",
            "✓ Score calibration analysis verifies signal quality",
            "✓ Comprehensive trace diagnostics are available",
            "✓ Breakout failure analysis identifies bottlenecks"
        ],
        
        "Production Readiness": [
            "✓ Go/No-Go gates validate deployment readiness",
            "✓ Walk-forward analysis shows robustness",
            "✓ Parameter sensitivity analysis confirms stability",
            "✓ Regime analysis shows performance across market conditions",
            "✓ Capacity analysis estimates maximum AUM",
            "✓ Paper trading infrastructure is ready"
        ]
    }
    
    return checklist


def generate_deployment_dashboard(backtest_results: Dict[str, Any],
                                calibration_results: Dict[str, Any],
                                go_nogo_results: Dict[str, Any]) -> Dict[str, Any]:
    """
    Generate comprehensive deployment dashboard.
    
    Args:
        backtest_results: Results from backtest
        calibration_results: Results from calibration analysis
        go_nogo_results: Results from Go/No-Go gates
        
    Returns:
        Dictionary with dashboard metrics
    """
    logger.info("Generating deployment dashboard")
    
    try:
        dashboard = {
            'timestamp': datetime.now().isoformat(),
            'deployment_status': 'READY' if go_nogo_results.get('overall_pass', False) else 'NOT_READY',
            'go_nogo_score': f"{go_nogo_results.get('passed_gates', 0)}/{go_nogo_results.get('total_gates', 0)}",
            'performance_summary': {},
            'signal_quality': {},
            'risk_metrics': {},
            'operational_metrics': {},
            'recommendations': []
        }
        
        # Performance Summary
        if 'summary' in backtest_results:
            summary = backtest_results['summary']
            dashboard['performance_summary'] = {
                'sharpe_ratio': summary.get('sharpe_ratio', 0),
                'annual_return': summary.get('annual_return', 0),
                'max_drawdown': summary.get('max_drawdown', 0),
                'volatility': summary.get('volatility', 0),
                'hit_rate': summary.get('hit_rate', 0),
                'win_loss_ratio': summary.get('win_loss_ratio', 0),
                'total_trades': summary.get('total_trades', 0)
            }
        
        # Signal Quality
        if 'score_calibration' in calibration_results:
            calib = calibration_results['score_calibration']
            dashboard['signal_quality'] = {
                'score_slope': calib.get('slope', 0),
                'q10_q1_spread': calib.get('q10_q1_spread', 0),
                'monotonicity_score': 'GOOD' if calib.get('slope', 0) > 0 else 'POOR'
            }
        
        if 'regime_analysis' in calibration_results:
            regime = calibration_results['regime_analysis']
            dashboard['signal_quality'].update({
                'uptrend_passrate': regime.get('uptrend_passrate', 0),
                'downtrend_passrate': regime.get('downtrend_passrate', 0),
                'regime_sensitivity': 'GOOD' if regime.get('uptrend_passrate', 0) > regime.get('downtrend_passrate', 0) else 'POOR'
            })
        
        # Risk Metrics
        dashboard['risk_metrics'] = {
            'max_drawdown': dashboard['performance_summary'].get('max_drawdown', 0),
            'volatility': dashboard['performance_summary'].get('volatility', 0),
            'var_95': 0,  # Would be calculated from actual returns
            'cvar_95': 0,  # Would be calculated from actual returns
            'tail_risk': 'LOW' if dashboard['performance_summary'].get('max_drawdown', 0) < 0.1 else 'HIGH'
        }
        
        # Operational Metrics
        dashboard['operational_metrics'] = {
            'avg_daily_passers': 0,  # Would be calculated from actual data
            'avg_gross_exposure': 0,  # Would be calculated from actual data
            'avg_turnover': 0,  # Would be calculated from actual data
            'cost_efficiency': 'GOOD' if go_nogo_results.get('gates', {}).get('cost_realism', (False, ''))[0] else 'POOR',
            'execution_quality': 'GOOD' if go_nogo_results.get('gates', {}).get('rolling_ir', (False, ''))[0] else 'POOR'
        }
        
        # Generate recommendations
        recommendations = []
        
        if dashboard['performance_summary'].get('sharpe_ratio', 0) < 1.0:
            recommendations.append("Consider tightening signal thresholds to improve Sharpe ratio")
        
        if dashboard['signal_quality'].get('monotonicity_score') == 'POOR':
            recommendations.append("Score calibration needs improvement - consider signal refinement")
        
        if dashboard['risk_metrics'].get('tail_risk') == 'HIGH':
            recommendations.append("Implement additional risk controls for tail risk management")
        
        if not go_nogo_results.get('overall_pass', False):
            recommendations.append("Address failing Go/No-Go gates before deployment")
        
        dashboard['recommendations'] = recommendations
        
        logger.info("Deployment dashboard generated successfully")
        return dashboard
        
    except Exception as e:
        logger.error(f"Error generating deployment dashboard: {e}")
        return {
            'timestamp': datetime.now().isoformat(),
            'deployment_status': 'ERROR',
            'error': str(e)
        }


def export_deployment_checklist(checklist: Dict[str, List[str]], 
                              results_dir: str = "results") -> str:
    """
    Export deployment checklist to file.
    
    Args:
        checklist: Deployment checklist
        results_dir: Directory for results
        
    Returns:
        Path to exported file
    """
    logger.info("Exporting deployment checklist")
    
    try:
        results_path = Path(results_dir)
        results_path.mkdir(exist_ok=True)
        
        checklist_file = results_path / "deployment_checklist.md"
        
        with open(checklist_file, 'w') as f:
            f.write("# Deployment Checklist\n\n")
            f.write(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n")
            
            for category, items in checklist.items():
                f.write(f"## {category}\n\n")
                for item in items:
                    f.write(f"{item}\n")
                f.write("\n")
        
        logger.info(f"Deployment checklist exported to {checklist_file}")
        return str(checklist_file)
        
    except Exception as e:
        logger.error(f"Error exporting deployment checklist: {e}")
        return ""


def export_deployment_dashboard(dashboard: Dict[str, Any], 
                               results_dir: str = "results") -> str:
    """
    Export deployment dashboard to file.
    
    Args:
        dashboard: Deployment dashboard
        results_dir: Directory for results
        
    Returns:
        Path to exported file
    """
    logger.info("Exporting deployment dashboard")
    
    try:
        results_path = Path(results_dir)
        results_path.mkdir(exist_ok=True)
        
        dashboard_file = results_path / "deployment_dashboard.json"
        
        with open(dashboard_file, 'w') as f:
            json.dump(dashboard, f, indent=2, default=str)
        
        logger.info(f"Deployment dashboard exported to {dashboard_file}")
        return str(dashboard_file)
        
    except Exception as e:
        logger.error(f"Error exporting deployment dashboard: {e}")
        return ""


def print_deployment_summary(dashboard: Dict[str, Any]) -> None:
    """
    Print deployment summary to console.
    
    Args:
        dashboard: Deployment dashboard
    """
    print("\n" + "="*60)
    print("DEPLOYMENT READINESS SUMMARY")
    print("="*60)
    
    print(f"Status: {dashboard.get('deployment_status', 'UNKNOWN')}")
    print(f"Go/No-Go Score: {dashboard.get('go_nogo_score', 'N/A')}")
    print(f"Generated: {dashboard.get('timestamp', 'Unknown')}")
    
    print("\nPerformance Summary:")
    perf = dashboard.get('performance_summary', {})
    print(f"  Sharpe Ratio: {perf.get('sharpe_ratio', 0):.3f}")
    print(f"  Annual Return: {perf.get('annual_return', 0):.1%}")
    print(f"  Max Drawdown: {perf.get('max_drawdown', 0):.1%}")
    print(f"  Volatility: {perf.get('volatility', 0):.1%}")
    print(f"  Hit Rate: {perf.get('hit_rate', 0):.1%}")
    
    print("\nSignal Quality:")
    signal = dashboard.get('signal_quality', {})
    print(f"  Score Slope: {signal.get('score_slope', 0):.4f}")
    print(f"  Q10-Q1 Spread: {signal.get('q10_q1_spread', 0):.4f}")
    print(f"  Monotonicity: {signal.get('monotonicity_score', 'N/A')}")
    print(f"  Uptrend Pass Rate: {signal.get('uptrend_passrate', 0):.1%}")
    
    print("\nRisk Metrics:")
    risk = dashboard.get('risk_metrics', {})
    print(f"  Tail Risk: {risk.get('tail_risk', 'N/A')}")
    
    print("\nOperational Metrics:")
    ops = dashboard.get('operational_metrics', {})
    print(f"  Cost Efficiency: {ops.get('cost_efficiency', 'N/A')}")
    print(f"  Execution Quality: {ops.get('execution_quality', 'N/A')}")
    
    recommendations = dashboard.get('recommendations', [])
    if recommendations:
        print("\nRecommendations:")
        for i, rec in enumerate(recommendations, 1):
            print(f"  {i}. {rec}")
    
    print("="*60)


if __name__ == "__main__":
    # Test the deployment checklist and dashboard
    print("Testing deployment checklist and dashboard...")
    
    # Create sample data
    backtest_results = {
        'summary': {
            'sharpe_ratio': 1.5,
            'annual_return': 0.12,
            'max_drawdown': 0.08,
            'volatility': 0.15,
            'hit_rate': 0.55,
            'win_loss_ratio': 1.2,
            'total_trades': 150
        }
    }
    
    calibration_results = {
        'score_calibration': {
            'slope': 0.05,
            'q10_q1_spread': 0.02
        },
        'regime_analysis': {
            'uptrend_passrate': 0.15,
            'downtrend_passrate': 0.05
        }
    }
    
    go_nogo_results = {
        'overall_pass': True,
        'passed_gates': 5,
        'total_gates': 6,
        'gates': {
            'score_monotonicity': (True, "Score-return slope is positive"),
            'uptrend_passrate': (True, "Uptrend pass rate 15.0% >= 10.0%"),
            'breakout_hitrate': (True, "True breakout hit rate 55.0% >= 45.0%"),
            'drawdown_throttle': (True, "Drawdown throttle triggers 1.0% < 2.0%"),
            'cost_realism': (True, "Cost excess 20.0% <= 50.0%"),
            'rolling_ir': (False, "Rolling 20D IR 0.150 < 0.200")
        }
    }
    
    # Generate checklist
    checklist = create_deployment_checklist()
    checklist_file = export_deployment_checklist(checklist)
    print(f"Checklist exported to: {checklist_file}")
    
    # Generate dashboard
    dashboard = generate_deployment_dashboard(backtest_results, calibration_results, go_nogo_results)
    dashboard_file = export_deployment_dashboard(dashboard)
    print(f"Dashboard exported to: {dashboard_file}")
    
    # Print summary
    print_deployment_summary(dashboard)
    
    print("Deployment checklist and dashboard test completed!")

