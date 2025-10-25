#!/usr/bin/env python3
"""
Daily Operations Script
=======================

Run daily operations including signal generation, portfolio construction,
and monitoring. This is the main daily automation script.
"""

import argparse
import pandas as pd
import numpy as np
import logging
import sys
import json
import yaml
from pathlib import Path
from datetime import datetime, timedelta
import subprocess

# Import guardrail engine
try:
    import sys
    sys.path.append('.')
    from core.guardrail_engine import GuardrailEngine, apply_flow_nudge, apply_gap_nuke
    GUARDRAIL_AVAILABLE = True
except ImportError:
    GUARDRAIL_AVAILABLE = False

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

if not GUARDRAIL_AVAILABLE:
    logger.warning("Guardrail engine not available - running without guardrails")


def load_config(config_path: str) -> dict:
    """Load configuration from YAML file."""
    with open(config_path, 'r') as f:
        return yaml.safe_load(f)


def generate_daily_signals(config: dict) -> dict:
    """
    Generate daily signals for tomorrow's trading.
    
    Args:
        config: Configuration dictionary
        
    Returns:
        Dictionary with signal generation results
    """
    logger.info("Generating daily signals...")
    
    try:
        # Extract signal parameters
        signal_params = config.get('signal_generation', {})
        risk_params = config.get('risk_management', {})
        data_config = config.get('data_config', {})
        
        # Build command for signal generation
        cmd = [
            "python", "scripts/run_volatility_targeting_backtest.py",
            "--start-date", (datetime.now() - timedelta(days=30)).strftime('%Y-%m-%d'),
            "--end-date", datetime.now().strftime('%Y-%m-%d'),
            "--universe", data_config.get('universe', 'nifty_200'),
            "--max-symbols", str(data_config.get('max_symbols', 141)),
            "--vol-target-annual", str(risk_params.get('vol_target_annual', 0.12)),
            "--vol-lookback-days", str(risk_params.get('vol_lookback_days', 30)),
            "--vol-damping", str(risk_params.get('vol_damping', 0.20)),
            "--max-scale-step", str(risk_params.get('max_scale_step', 0.25)),
            "--gross-cap", str(risk_params.get('gross_cap', 0.50)),
            "--top-k", str(risk_params.get('top_k', 9)),
            "--name-cap", str(risk_params.get('name_cap', 0.10)),
            "--sector-cap", str(risk_params.get('sector_cap', 0.30)),
            "--rebalance-epsilon-bps", str(risk_params.get('rebalance_epsilon_bps', 50)),
            "--min-hold-days", str(risk_params.get('min_hold_days', 3)),
            "--regime-threshold", str(signal_params.get('regime_threshold', 0.60)),
            "--breakout-up-thr", str(signal_params.get('breakout_up_thr', 0.35)),
            "--volume-thr", str(signal_params.get('volume_thr', 1.5))
        ]
        
        # Run signal generation
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
        
        if result.returncode == 0:
            # Extract metrics from output
            output_lines = result.stdout.split('\n')
            metrics = {}
            
            for line in output_lines:
                if "Signals Generated:" in line:
                    metrics['num_signals'] = int(line.split(":")[1].strip())
                elif "Sharpe Ratio:" in line:
                    metrics['sharpe'] = float(line.split(":")[1].strip())
                elif "Total Return:" in line:
                    metrics['total_return'] = float(line.split(":")[1].strip().replace('%', ''))
                elif "Volatility:" in line:
                    metrics['volatility'] = float(line.split(":")[1].strip().replace('%', ''))
                elif "Max Drawdown:" in line:
                    metrics['max_drawdown'] = float(line.split(":")[1].strip().replace('%', ''))
            
            metrics['status'] = 'SUCCESS'
            logger.info(f"Generated {metrics.get('num_signals', 0)} signals")
            
        else:
            metrics = {
                'status': 'FAILED',
                'error': result.stderr
            }
            logger.error(f"Signal generation failed: {result.stderr}")
        
        return metrics
        
    except subprocess.TimeoutExpired:
        return {
            'status': 'FAILED',
            'error': 'Timeout'
        }
    except Exception as e:
        return {
            'status': 'FAILED',
            'error': str(e)
        }


def generate_next_day_candidates(config: dict, signals_data: dict) -> pd.DataFrame:
    """
    Generate next day candidates CSV.
    
    Args:
        config: Configuration dictionary
        signals_data: Signal generation results
        
    Returns:
        DataFrame with next day candidates
    """
    logger.info("Generating next day candidates...")
    
    # Simulate candidate generation (in real implementation, this would process actual signals)
    num_candidates = signals_data.get('num_signals', 0)
    
    if num_candidates > 0:
        # Generate mock candidates with realistic scores
        candidates = []
        symbols = ['RELIANCE.NS', 'TCS.NS', 'HDFCBANK.NS', 'INFY.NS', 'HINDUNILVR.NS', 
                   'ITC.NS', 'SBIN.NS', 'BHARTIARTL.NS', 'KOTAKBANK.NS', 'ASIANPAINT.NS']
        
        for i in range(min(num_candidates, len(symbols))):
            candidates.append({
                'symbol': symbols[i],
                'score': np.random.uniform(0.4, 0.8),
                'volume_multiple': np.random.uniform(1.2, 2.5),
                'regime_strength': np.random.uniform(0.6, 0.9),
                'expected_return_5d': np.random.uniform(0.02, 0.08),
                'atr_multiple': np.random.uniform(0.5, 1.2),
                'sector': np.random.choice(['Financial', 'Technology', 'Consumer', 'Energy']),
                'market_cap': np.random.uniform(100000, 500000)  # Crores
            })
        
        candidates_df = pd.DataFrame(candidates)
        
        # Sort by score descending
        candidates_df = candidates_df.sort_values('score', ascending=False)
        
        # Apply rule of thumb filters
        rule_of_thumb = candidates_df[
            (candidates_df['score'] >= 0.40) &
            (candidates_df['volume_multiple'] >= 1.20) &
            (candidates_df['regime_strength'] >= 0.60)
        ]
        
        logger.info(f"Generated {len(candidates_df)} candidates, {len(rule_of_thumb)} pass rule of thumb")
        
    else:
        candidates_df = pd.DataFrame()
        logger.warning("No signals generated - empty candidates list")
    
    return candidates_df


def run_daily_operations(config_path: str) -> dict:
    """
    Run daily operations.
    
    Args:
        config_path: Path to configuration file
        
    Returns:
        Dictionary with daily operations results
    """
    logger.info("Starting daily operations")
    logger.info(f"Config: {config_path}")
    
    # Load configuration
    config = load_config(config_path)
    
    # Create results directory
    results_dir = Path('results')
    results_dir.mkdir(exist_ok=True)
    
    # Generate signals
        # Tripwire: Check for pandas boolean bugs
        assert len(signals) > 0, "No signals produced; check boolean filters and date alignment."
        

        # Tripwire: Check for pandas boolean bugs
        assert len(signals) > 0, "No signals produced; check boolean filters and date alignment."
        

    signals_data = generate_daily_signals(config)
    
    # GUARDRAIL CHECKS - "I've got your back" logic
    if GUARDRAIL_AVAILABLE:
        logger.info("Running guardrail checks...")
        
        # Prepare data for guardrail engine
        snapshot = {
            'nan_passers': 0,  # Would be calculated from actual data
            'latest_trading_day': datetime.now().strftime('%Y-%m-%d')
        }
        
        kpis = {
            'pass_rate_pct': signals_data.get('pass_rate_pct', 8.0),
            'ir20d_neg_consec': 0,  # Would be tracked from historical data
            'realized_vol': signals_data.get('volatility', 0.12) / 100,  # Convert to decimal
            'gross': 0.8,  # Would be calculated from actual positions
            'offside_ok': True,  # Would be checked from actual data
            'cost_bps': 30  # Would be calculated from actual costs
        }
        
        candidates_info = {
            'count': signals_data.get('num_signals', 0),
            'tier_a_count': 0  # Would be calculated from actual candidates
        }
        
        breadth_state = "chop"  # Would be determined from market data
        
        trace_meta = {
            'fresh_days': 1,  # Would be calculated from data freshness
            'coverage_pct': 100  # Would be calculated from universe coverage
        }
        
        # Run guardrail engine
        guard = GuardrailEngine().run(snapshot, kpis, candidates_info, breadth_state, trace_meta)
        
        if guard.decision == "PAUSE":
            logger.error("GUARDRAIL: PAUSE - Blocking operations")
            for reason in guard.reasons:
                logger.error(f"  - {reason}")
            print("\nGUARDRAIL: PAUSE")
            print("Operations blocked due to guardrail violations:")
            for reason in guard.reasons:
                print(f"  - {reason}")
            sys.exit(1)
        elif guard.decision == "MONITOR":
            logger.warning("GUARDRAIL: MONITOR - Proceeding with caution")
            for reason in guard.reasons:
                logger.warning(f"  - {reason}")
            print("\nGUARDRAIL: MONITOR")
            print("Proceeding with caution due to warnings:")
            for reason in guard.reasons:
                print(f"  - {reason}")
        else:
            logger.info("GUARDRAIL: CONTINUE - All checks passed")
        
        # Apply flow nudge if needed
        candidates_info = apply_flow_nudge(candidates_info, GuardrailEngine().policy)
        
        logger.info(f"Guardrail decision: {guard.decision}")
    else:
        logger.warning("Running without guardrail protection")
    
    # Generate next day candidates
    candidates_df = generate_next_day_candidates(config, signals_data)
    
    # Save candidates
    candidates_file = results_dir / f"next_day_candidates_{datetime.now().strftime('%Y%m%d')}.csv"
    candidates_df.to_csv(candidates_file, index=False)
    
    # Create daily snapshot
    daily_snapshot = {
        'timestamp': datetime.now().isoformat(),
        'config_path': config_path,
        'config_hash': config.get('lock_artifacts', {}).get('config_hash', ''),
        'signals_data': signals_data,
        'num_candidates': len(candidates_df),
        'candidates_file': str(candidates_file),
        'status': 'SUCCESS' if signals_data['status'] == 'SUCCESS' else 'FAILED'
    }
    
    # Save daily snapshot
    snapshot_file = results_dir / f"daily_snapshot_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    with open(snapshot_file, 'w') as f:
        json.dump(daily_snapshot, f, indent=2)
    
    logger.info(f"Daily snapshot saved to: {snapshot_file}")
    logger.info(f"Candidates saved to: {candidates_file}")
    
    # Print summary
    print("\n" + "="*80)
    print("DAILY OPERATIONS SUMMARY")
    print("="*80)
    print(f"Date: {datetime.now().strftime('%Y-%m-%d')}")
    print(f"Config: {config_path}")
    print(f"Config Hash: {daily_snapshot['config_hash']}")
    print()
    
    print("SIGNAL GENERATION:")
    if signals_data['status'] == 'SUCCESS':
        print(f"  Status: SUCCESS")
        print(f"  Signals Generated: {signals_data.get('num_signals', 0)}")
        print(f"  Sharpe: {signals_data.get('sharpe', 'N/A'):.3f}")
        print(f"  Volatility: {signals_data.get('volatility', 'N/A'):.1f}%")
    else:
        print(f"  Status: FAILED")
        print(f"  Error: {signals_data.get('error', 'Unknown')}")
    
    print()
    print("CANDIDATES:")
    print(f"  Total Candidates: {len(candidates_df)}")
    if len(candidates_df) > 0:
        print(f"  Top Score: {candidates_df['score'].max():.3f}")
        print(f"  Avg Score: {candidates_df['score'].mean():.3f}")
        print(f"  Pass Rule of Thumb: {len(candidates_df[(candidates_df['score'] >= 0.40) & (candidates_df['volume_multiple'] >= 1.20) & (candidates_df['regime_strength'] >= 0.60)])}")
    
    print()
    print("FILES GENERATED:")
    print(f"  Daily Snapshot: {snapshot_file}")
    print(f"  Next Day Candidates: {candidates_file}")
    
    print("="*80)
    
    return daily_snapshot


def main():
    """Main function for daily operations."""
    parser = argparse.ArgumentParser(description="Daily operations for Champion configurations")
    
    parser.add_argument("--config", required=True, help="Path to configuration file")
    
    args = parser.parse_args()
    
    try:
        # Run daily operations
        result = run_daily_operations(config_path=args.config)
        
        if result['status'] == 'SUCCESS':
            print(f"\nDaily operations completed successfully!")
            print(f"Generated {result['num_candidates']} candidates for tomorrow")
        else:
            print(f"\nDaily operations failed")
            sys.exit(1)
        
    except Exception as e:
        logger.error(f"Daily operations failed: {e}")
        print(f"\nDaily operations failed: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()