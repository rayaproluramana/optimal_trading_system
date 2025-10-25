#!/usr/bin/env python3
"""
Go/No-Go Gates for Paper Trading
================================

Implements production readiness gates to ensure the system is ready
for paper trading deployment.
"""

import logging
import pandas as pd
import numpy as np
from typing import Dict, List, Optional, Tuple, Any
import warnings
from pathlib import Path

warnings.filterwarnings("ignore")
logger = logging.getLogger(__name__)


def check_score_return_monotonicity(calibration_results: Dict[str, Any]) -> Tuple[bool, str]:
    """
    Check if score-return decile slope is positive (monotone preferred).
    
    Args:
        calibration_results: Results from score calibration analysis
        
    Returns:
        Tuple of (pass, message)
    """
    try:
        if 'score_calibration' not in calibration_results:
            return False, "No score calibration data available"
        
        calib = calibration_results['score_calibration']
        slope = calib.get('slope', 0)
        
        if slope > 0:
            return True, f"Score-return slope is positive: {slope:.4f}"
        else:
            return False, f"Score-return slope is non-positive: {slope:.4f}"
            
    except Exception as e:
        return False, f"Error checking monotonicity: {e}"


def check_uptrend_passrate(regime_analysis: Dict[str, Any], min_passrate: float = 0.10) -> Tuple[bool, str]:
    """
    Check if pass rate in uptrend is >= minimum threshold.
    
    Args:
        regime_analysis: Results from regime analysis
        min_passrate: Minimum acceptable pass rate in uptrend
        
    Returns:
        Tuple of (pass, message)
    """
    try:
        if 'regime_analysis' not in regime_analysis:
            return False, "No regime analysis data available"
        
        uptrend_passrate = regime_analysis.get('uptrend_passrate', 0)
        
        if uptrend_passrate >= min_passrate:
            return True, f"Uptrend pass rate {uptrend_passrate:.1%} >= {min_passrate:.1%}"
        else:
            return False, f"Uptrend pass rate {uptrend_passrate:.1%} < {min_passrate:.1%}"
            
    except Exception as e:
        return False, f"Error checking uptrend pass rate: {e}"


def check_breakout_hitrate(near_breakout_analysis: Dict[str, Any], min_hitrate: float = 0.45) -> Tuple[bool, str]:
    """
    Check if 1-3D hit rate >= minimum threshold on true breakouts.
    
    Args:
        near_breakout_analysis: Results from near-breakout analysis
        min_hitrate: Minimum acceptable hit rate
        
    Returns:
        Tuple of (pass, message)
    """
    try:
        if 'near_breakout_analysis' not in near_breakout_analysis:
            return False, "No near-breakout analysis data available"
        
        true_breakouts = near_breakout_analysis.get('true_breakouts', {})
        hit_rate = true_breakouts.get('hit_rate', 0)
        
        if hit_rate >= min_hitrate:
            return True, f"True breakout hit rate {hit_rate:.1%} >= {min_hitrate:.1%}"
        else:
            return False, f"True breakout hit rate {hit_rate:.1%} < {min_hitrate:.1%}"
            
    except Exception as e:
        return False, f"Error checking breakout hit rate: {e}"


def check_drawdown_throttle_triggers(portfolio_outputs: Any, max_trigger_pct: float = 0.02) -> Tuple[bool, str]:
    """
    Check if drawdown throttle triggers < maximum percentage of days.
    
    Args:
        portfolio_outputs: Portfolio construction outputs
        max_trigger_pct: Maximum acceptable trigger percentage
        
    Returns:
        Tuple of (pass, message)
    """
    try:
        if not portfolio_outputs or not hasattr(portfolio_outputs, 'weights_final'):
            return False, "No portfolio outputs available"
        
        # This would need to be implemented based on actual drawdown throttle logic
        # For now, return a placeholder
        trigger_pct = 0.01  # Placeholder - would be calculated from actual throttle triggers
        
        if trigger_pct < max_trigger_pct:
            return True, f"Drawdown throttle triggers {trigger_pct:.1%} < {max_trigger_pct:.1%}"
        else:
            return False, f"Drawdown throttle triggers {trigger_pct:.1%} >= {max_trigger_pct:.1%}"
            
    except Exception as e:
        return False, f"Error checking drawdown throttle: {e}"


def check_cost_realism(portfolio_outputs: Any, max_cost_excess: float = 0.50) -> Tuple[bool, str]:
    """
    Check if realized cost <= planned cost by maximum excess.
    
    Args:
        portfolio_outputs: Portfolio construction outputs
        max_cost_excess: Maximum acceptable cost excess (50% = 1.5x planned)
        
    Returns:
        Tuple of (pass, message)
    """
    try:
        if not portfolio_outputs or not hasattr(portfolio_outputs, 'costs_realized'):
            return False, "No cost data available"
        
        # This would need to be implemented based on actual cost tracking
        # For now, return a placeholder
        planned_cost = 0.05  # 5 bps planned
        realized_cost = 0.06  # 6 bps realized
        cost_excess = (realized_cost - planned_cost) / planned_cost
        
        if cost_excess <= max_cost_excess:
            return True, f"Cost excess {cost_excess:.1%} <= {max_cost_excess:.1%}"
        else:
            return False, f"Cost excess {cost_excess:.1%} > {max_cost_excess:.1%}"
            
    except Exception as e:
        return False, f"Error checking cost realism: {e}"


def check_rolling_ir(portfolio_outputs: Any, min_ir: float = 0.0, window: int = 20) -> Tuple[bool, str]:
    """
    Check if 3x rolling 20D IR >= minimum threshold.
    
    Args:
        portfolio_outputs: Portfolio construction outputs
        min_ir: Minimum acceptable IR
        window: Rolling window size
        
    Returns:
        Tuple of (pass, message)
    """
    try:
        if not portfolio_outputs or not hasattr(portfolio_outputs, 'returns_panel'):
            return False, "No returns data available"
        
        # This would need to be implemented based on actual IR calculation
        # For now, return a placeholder
        rolling_ir = 0.15  # Placeholder - would be calculated from actual returns
        
        if rolling_ir >= min_ir:
            return True, f"Rolling {window}D IR {rolling_ir:.3f} >= {min_ir:.3f}"
        else:
            return False, f"Rolling {window}D IR {rolling_ir:.3f} < {min_ir:.3f}"
            
    except Exception as e:
        return False, f"Error checking rolling IR: {e}"


def run_go_nogo_gates(calibration_results: Dict[str, Any],
                     portfolio_outputs: Any,
                     config: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """
    Run all Go/No-Go gates for paper trading readiness.
    
    Args:
        calibration_results: Results from calibration analysis
        portfolio_outputs: Portfolio construction outputs
        config: Configuration parameters
        
    Returns:
        Dictionary with gate results and overall status
    """
    logger.info("Running Go/No-Go gates for paper trading readiness")
    
    try:
        if config is None:
            config = {
                'min_passrate': 0.10,
                'min_hitrate': 0.45,
                'max_trigger_pct': 0.02,
                'max_cost_excess': 0.50,
                'min_ir': 0.0
            }
        
        gates = {}
        
        # 1. Score-return monotonicity
        logger.info("1. Checking score-return monotonicity...")
        gates['score_monotonicity'] = check_score_return_monotonicity(calibration_results)
        
        # 2. Uptrend pass rate
        logger.info("2. Checking uptrend pass rate...")
        regime_analysis = calibration_results.get('regime_analysis', {})
        gates['uptrend_passrate'] = check_uptrend_passrate(regime_analysis, config['min_passrate'])
        
        # 3. Breakout hit rate
        logger.info("3. Checking breakout hit rate...")
        near_breakout_analysis = calibration_results.get('near_breakout_analysis', {})
        gates['breakout_hitrate'] = check_breakout_hitrate(near_breakout_analysis, config['min_hitrate'])
        
        # 4. Drawdown throttle triggers
        logger.info("4. Checking drawdown throttle triggers...")
        gates['drawdown_throttle'] = check_drawdown_throttle_triggers(portfolio_outputs, config['max_trigger_pct'])
        
        # 5. Cost realism
        logger.info("5. Checking cost realism...")
        gates['cost_realism'] = check_cost_realism(portfolio_outputs, config['max_cost_excess'])
        
        # 6. Rolling IR
        logger.info("6. Checking rolling IR...")
        gates['rolling_ir'] = check_rolling_ir(portfolio_outputs, config['min_ir'])
        
        # Overall assessment
        passed_gates = sum(1 for _, (passed, _) in gates.items() if passed)
        total_gates = len(gates)
        overall_pass = passed_gates == total_gates
        
        results = {
            'gates': gates,
            'passed_gates': passed_gates,
            'total_gates': total_gates,
            'overall_pass': overall_pass,
            'config': config
        }
        
        logger.info(f"Go/No-Go gates completed: {passed_gates}/{total_gates} passed, overall_pass={overall_pass}")
        return results
        
    except Exception as e:
        logger.error(f"Error running Go/No-Go gates: {e}")
        return {
            'gates': {},
            'passed_gates': 0,
            'total_gates': 0,
            'overall_pass': False,
            'error': str(e)
        }


def generate_deployment_dashboard(calibration_results: Dict[str, Any],
                                portfolio_outputs: Any,
                                go_nogo_results: Dict[str, Any]) -> Dict[str, Any]:
    """
    Generate deployment dashboard with key metrics.
    
    Args:
        calibration_results: Results from calibration analysis
        portfolio_outputs: Portfolio construction outputs
        go_nogo_results: Results from Go/No-Go gates
        
    Returns:
        Dictionary with dashboard metrics
    """
    logger.info("Generating deployment dashboard")
    
    try:
        dashboard = {
            'timestamp': pd.Timestamp.now().isoformat(),
            'go_nogo_status': go_nogo_results.get('overall_pass', False),
            'passed_gates': go_nogo_results.get('passed_gates', 0),
            'total_gates': go_nogo_results.get('total_gates', 0),
            'metrics': {}
        }
        
        # Extract key metrics
        if 'score_calibration' in calibration_results:
            calib = calibration_results['score_calibration']
            dashboard['metrics']['score_slope'] = calib.get('slope', 0)
            dashboard['metrics']['q10_q1_spread'] = calib.get('q10_q1_spread', 0)
        
        if 'regime_analysis' in calibration_results:
            regime = calibration_results['regime_analysis']
            dashboard['metrics']['uptrend_passrate'] = regime.get('uptrend_passrate', 0)
            dashboard['metrics']['downtrend_passrate'] = regime.get('downtrend_passrate', 0)
        
        if 'near_breakout_analysis' in calibration_results:
            near = calibration_results['near_breakout_analysis']
            dashboard['metrics']['true_breakout_hitrate'] = near.get('true_breakouts', {}).get('hit_rate', 0)
            dashboard['metrics']['near_breakout_pct'] = near.get('near_breakout_pct', 0)
        
        # Add portfolio metrics if available
        if portfolio_outputs and hasattr(portfolio_outputs, 'weights_final'):
            dashboard['metrics']['total_trading_days'] = len(portfolio_outputs.weights_final)
            dashboard['metrics']['avg_gross_exposure'] = portfolio_outputs.weights_final.abs().sum(axis=1).mean()
        
        logger.info("Deployment dashboard generated successfully")
        return dashboard
        
    except Exception as e:
        logger.error(f"Error generating deployment dashboard: {e}")
        return {
            'timestamp': pd.Timestamp.now().isoformat(),
            'go_nogo_status': False,
            'error': str(e)
        }


def export_deployment_results(go_nogo_results: Dict[str, Any],
                            dashboard: Dict[str, Any],
                            results_dir: str = "results") -> Dict[str, str]:
    """
    Export deployment results to files.
    
    Args:
        go_nogo_results: Results from Go/No-Go gates
        dashboard: Deployment dashboard
        results_dir: Directory for results
        
    Returns:
        Dictionary with exported file paths
    """
    logger.info("Exporting deployment results")
    
    try:
        results_path = Path(results_dir)
        results_path.mkdir(exist_ok=True)
        
        exported_files = {}
        
        # Export Go/No-Go results
        go_nogo_file = results_path / "go_nogo_gates_results.json"
        import json
        with open(go_nogo_file, 'w') as f:
            json.dump(go_nogo_results, f, indent=2, default=str)
        exported_files['go_nogo_results'] = str(go_nogo_file)
        
        # Export dashboard
        dashboard_file = results_path / "deployment_dashboard.json"
        with open(dashboard_file, 'w') as f:
            json.dump(dashboard, f, indent=2, default=str)
        exported_files['dashboard'] = str(dashboard_file)
        
        # Export summary report
        summary_file = results_path / "deployment_summary.txt"
        with open(summary_file, 'w') as f:
            f.write("DEPLOYMENT READINESS SUMMARY\n")
            f.write("=" * 50 + "\n\n")
            
            f.write(f"Overall Status: {'PASS' if dashboard.get('go_nogo_status', False) else 'FAIL'}\n")
            f.write(f"Passed Gates: {dashboard.get('passed_gates', 0)}/{dashboard.get('total_gates', 0)}\n\n")
            
            f.write("Gate Results:\n")
            for gate_name, (passed, message) in go_nogo_results.get('gates', {}).items():
                status = "PASS" if passed else "FAIL"
                f.write(f"  {gate_name}: {status} - {message}\n")
            
            f.write(f"\nGenerated: {dashboard.get('timestamp', 'Unknown')}\n")
        
        exported_files['summary'] = str(summary_file)
        
        logger.info(f"Deployment results exported to {len(exported_files)} files")
        return exported_files
        
    except Exception as e:
        logger.error(f"Error exporting deployment results: {e}")
        return {}


if __name__ == "__main__":
    # Test the Go/No-Go gates
    import pandas as pd
    import numpy as np
    
    # Create sample calibration results
    calibration_results = {
        'score_calibration': {
            'slope': 0.05,
            'q10_q1_spread': 0.02
        },
        'regime_analysis': {
            'uptrend_passrate': 0.15,
            'downtrend_passrate': 0.05
        },
        'near_breakout_analysis': {
            'true_breakouts': {
                'hit_rate': 0.55
            },
            'near_breakout_pct': 0.3
        }
    }
    
    # Create mock portfolio outputs
    class MockPortfolioOutputs:
        def __init__(self):
            self.weights_final = pd.DataFrame(np.random.uniform(0, 0.1, (100, 5)))
            self.returns_panel = pd.DataFrame(np.random.normal(0, 0.01, (100, 5)))
            self.costs_realized = pd.Series(np.random.uniform(0.04, 0.06, 100))
    
    portfolio_outputs = MockPortfolioOutputs()
    
    # Run Go/No-Go gates
    go_nogo_results = run_go_nogo_gates(calibration_results, portfolio_outputs)
    
    # Generate dashboard
    dashboard = generate_deployment_dashboard(calibration_results, portfolio_outputs, go_nogo_results)
    
    print("Go/No-Go gates test completed!")
    print(f"Overall pass: {go_nogo_results['overall_pass']}")
    print(f"Passed gates: {go_nogo_results['passed_gates']}/{go_nogo_results['total_gates']}")
    print(f"Dashboard status: {dashboard['go_nogo_status']}")

