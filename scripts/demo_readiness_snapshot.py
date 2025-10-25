#!/usr/bin/env python3
"""
Complete Readiness Snapshot Demo
================================

Demonstrates the complete readiness snapshot with all components.
"""

import logging
import pandas as pd
import numpy as np
import argparse
import sys
from pathlib import Path
import warnings

# Add the project root to the path
sys.path.append(str(Path(__file__).parent.parent))

from core_functionality.baseline_config import get_baseline_config, validate_baseline_config
from core_functionality.paper_trading_protocol import run_paper_trading_protocol, generate_paper_trading_summary
from core_functionality.one_week_pressure_tests import run_one_week_pressure_tests
from core_functionality.go_nogo_gates import run_go_nogo_gates, generate_deployment_dashboard
from core_functionality.readiness_snapshot import run_readiness_snapshot

warnings.filterwarnings("ignore")
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def create_mock_data():
    """Create mock data for demonstration."""
    logger.info("Creating mock data for demonstration")
    
    # Create mock signals
    dates = pd.date_range('2024-01-01', periods=20, freq='D')
    symbols = ['STOCK1', 'STOCK2', 'STOCK3', 'STOCK4', 'STOCK5']
    
    signals_df = pd.DataFrame({
        'date': np.repeat(dates, len(symbols)),
        'symbol': np.tile(symbols, len(dates)),
        'breakout_up_score': np.random.uniform(0, 1, len(dates) * len(symbols)),
        'passed_gates': np.random.choice([True, False], len(dates) * len(symbols), p=[0.15, 0.85]),
        'market_regime': np.random.choice(['uptrend', 'downtrend'], len(dates) * len(symbols)),
        'true_breakout': np.random.choice([True, False], len(dates) * len(symbols), p=[0.1, 0.9]),
        'near_breakout': np.random.choice([True, False], len(dates) * len(symbols), p=[0.1, 0.9]),
        'ref_high': np.random.uniform(100, 200, len(dates) * len(symbols)),
        'donchian_high': np.random.uniform(100, 200, len(dates) * len(symbols))
    })
    
    # Create mock price panel
    price_panel = pd.DataFrame(
        np.random.uniform(100, 200, (len(dates), len(symbols))),
        index=dates,
        columns=symbols
    )
    
    # Create mock portfolio outputs
    class MockPortfolioOutputs:
        def __init__(self):
            self.weights_final = pd.DataFrame(
                np.random.uniform(0, 0.1, (len(dates), len(symbols))),
                index=dates,
                columns=symbols
            )
            self.returns_panel = pd.DataFrame(
                np.random.normal(0, 0.01, (len(dates), len(symbols))),
                index=dates,
                columns=symbols
            )
            self.costs_realized = pd.Series(
                np.random.uniform(0.05, 0.10, len(dates)),
                index=dates
            )
    
    portfolio_outputs = MockPortfolioOutputs()
    
    return signals_df, price_panel, portfolio_outputs


def demonstrate_baseline_config():
    """Demonstrate baseline configuration."""
    logger.info("Demonstrating baseline configuration")
    
    # Load baseline configuration
    config = get_baseline_config()
    
    # Validate configuration
    is_valid = validate_baseline_config(config)
    
    print(f"Baseline Configuration Validation: {'PASSED' if is_valid else 'FAILED'}")
    print(f"Breakout: ref_window={config.breakout.ref_window}, up_thr={config.breakout.up_thr}")
    print(f"Portfolio: top_k_cap={config.portfolio.top_k_cap}, min_hold_days={config.portfolio.min_hold_days}")
    print(f"Risk: vol_target={config.risk.vol_target:.1%}, per_name_cap={config.risk.per_name_cap:.1%}")
    
    return config


def demonstrate_paper_trading_protocol():
    """Demonstrate paper trading protocol."""
    logger.info("Demonstrating paper trading protocol")
    
    # Run 2-week paper trading protocol
    start_date = "2024-01-01"
    end_date = "2024-01-14"
    
    results = run_paper_trading_protocol(start_date, end_date)
    
    # Generate summary
    summary = generate_paper_trading_summary(results)
    print(summary)
    
    return results


def demonstrate_pressure_tests(signals_df, price_panel):
    """Demonstrate one-week pressure tests."""
    logger.info("Demonstrating one-week pressure tests")
    
    # Run pressure tests
    results = run_one_week_pressure_tests(signals_df, price_panel)
    
    print(f"Pressure Tests Completed: {len(results.get('tests', {}))} tests")
    print(f"Overall Recommendations: {len(results.get('overall_recommendations', []))}")
    
    # Print key recommendations
    recommendations = results.get('overall_recommendations', [])
    if recommendations:
        print("Key Recommendations:")
        for i, rec in enumerate(recommendations[:3], 1):  # Show first 3
            print(f"  {i}. {rec}")
    
    return results


def demonstrate_go_nogo_gates(portfolio_outputs):
    """Demonstrate Go/No-Go gates."""
    logger.info("Demonstrating Go/No-Go gates")
    
    # Run Go/No-Go gates
    go_nogo_results = run_go_nogo_gates({}, portfolio_outputs)
    
    print(f"Go/No-Go Gates: {go_nogo_results.get('passed_gates', 0)}/{go_nogo_results.get('total_gates', 0)} passed")
    print(f"Overall Pass: {'YES' if go_nogo_results.get('overall_pass', False) else 'NO'}")
    
    # Print gate results
    gates = go_nogo_results.get('gates', {})
    for gate_name, (passed, message) in gates.items():
        status = "PASS" if passed else "FAIL"
        print(f"  {gate_name}: {status} - {message}")
    
    return go_nogo_results


def demonstrate_readiness_snapshot(signals_df, portfolio_outputs, diagnostic_results, go_nogo_results):
    """Demonstrate readiness snapshot."""
    logger.info("Demonstrating readiness snapshot")
    
    # Run readiness snapshot
    snapshot = run_readiness_snapshot(signals_df, portfolio_outputs, diagnostic_results, go_nogo_results)
    
    print(f"Readiness Snapshot: {snapshot.get('overall_status', 'UNKNOWN')}")
    print(f"Recommendations: {len(snapshot.get('recommendations', []))}")
    
    # Print assessment summary
    assessments = snapshot.get('assessments', {})
    print("Assessment Summary:")
    for assessment_name, assessment in assessments.items():
        status = assessment.get('overall_status', assessment.get('status', 'UNKNOWN'))
        print(f"  {assessment_name.replace('_', ' ').title()}: {status}")
    
    return snapshot


def main():
    """Main demonstration function."""
    print("COMPLETE READINESS SNAPSHOT DEMONSTRATION")
    print("=" * 50)
    
    try:
        # Create mock data
        signals_df, price_panel, portfolio_outputs = create_mock_data()
        
        # 1. Demonstrate baseline configuration
        print("\n1. BASELINE CONFIGURATION")
        print("-" * 30)
        config = demonstrate_baseline_config()
        
        # 2. Demonstrate paper trading protocol
        print("\n2. PAPER TRADING PROTOCOL")
        print("-" * 30)
        paper_results = demonstrate_paper_trading_protocol()
        
        # 3. Demonstrate pressure tests
        print("\n3. ONE-WEEK PRESSURE TESTS")
        print("-" * 30)
        pressure_results = demonstrate_pressure_tests(signals_df, price_panel)
        
        # 4. Demonstrate Go/No-Go gates
        print("\n4. GO/NO-GO GATES")
        print("-" * 30)
        go_nogo_results = demonstrate_go_nogo_gates(portfolio_outputs)
        
        # 5. Demonstrate readiness snapshot
        print("\n5. READINESS SNAPSHOT")
        print("-" * 30)
        diagnostic_results = {
            'signal_trace': {},
            'calibration_analysis': pressure_results,
            'rejected_signal_analysis': {},
            'deployment_dashboard': {},
            'exported_files': []
        }
        
        snapshot = demonstrate_readiness_snapshot(signals_df, portfolio_outputs, diagnostic_results, go_nogo_results)
        
        # Final summary
        print("\n" + "=" * 50)
        print("DEMONSTRATION COMPLETE")
        print("=" * 50)
        print(f"Overall Readiness: {snapshot.get('overall_status', 'UNKNOWN')}")
        print(f"Baseline Config: {'VALIDATED' if validate_baseline_config(config) else 'FAILED'}")
        print(f"Paper Trading: {paper_results.get('trading_days', 0)} days")
        print(f"Pressure Tests: {len(pressure_results.get('tests', {}))} tests")
        print(f"Go/No-Go Gates: {go_nogo_results.get('passed_gates', 0)}/{go_nogo_results.get('total_gates', 0)} passed")
        
        print("\n🎯 NEXT STEPS:")
        recommendations = snapshot.get('recommendations', [])
        for i, rec in enumerate(recommendations[:5], 1):  # Show first 5
            print(f"  {i}. {rec}")
        
        print("\n✅ All components demonstrated successfully!")
        
    except Exception as e:
        logger.error(f"Demonstration failed: {e}")
        print(f"\n❌ Demonstration failed: {e}")


if __name__ == "__main__":
    main()

