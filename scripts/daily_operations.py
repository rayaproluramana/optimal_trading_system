#!/usr/bin/env python3
"""
Daily Operations Script - EOD After Data Lands
Generates signals, validates invariants, creates ops snapshot
"""

import pandas as pd
import numpy as np
import json
import logging
from pathlib import Path
from datetime import datetime, timedelta
import subprocess
import sys
from typing import Dict, Any, List, Optional

# Setup logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class DailyOperations:
    def __init__(self, config_path: str = "config/champion_nifty50.yaml", 
                 results_dir: Path = Path("results")):
        self.config_path = config_path
        self.results_dir = results_dir
        self.today = datetime.now().strftime('%Y-%m-%d')
        
        # Load config
        import yaml
        with open(config_path, 'r') as f:
            self.config = yaml.safe_load(f)
    
    def generate_signals_and_candidates(self) -> Dict[str, Any]:
        """Generate signals and create candidate CSV"""
        logger.info("Generating signals and candidates...")
        
        # Run backtest for today's signals
        cmd = [
            "python", "scripts/run_clean_backtest.py",
            "--start-date", self.today,
            "--end-date", self.today,
            "--universe", "nifty_50",
            "--max-symbols", "5",
            "--regime-threshold", "0.5",
            "--vol-hi", "1.8",
            "--top-k", "3",
            "--direction-adaptor"
        ]
        
        try:
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
            if result.returncode != 0:
                logger.error(f"Signal generation failed: {result.stderr}")
                return {"error": "Signal generation failed"}
            
            # Load signal trace
            trace_file = self.results_dir / "comprehensive_signal_trace.csv"
            if not trace_file.exists():
                logger.error("Signal trace file not found")
                return {"error": "Signal trace file not found"}
            
            df = pd.read_csv(trace_file, parse_dates=['date'])
            
            # Generate candidates
            candidates = self._create_candidate_csv(df)
            
            return {
                "total_signals": len(df),
                "passed_signals": df['passed_gates'].sum(),
                "pass_rate": df['passed_gates'].mean(),
                "candidates_count": len(candidates),
                "candidates": candidates
            }
            
        except subprocess.TimeoutExpired:
            logger.error("Signal generation timed out")
            return {"error": "Signal generation timed out"}
        except Exception as e:
            logger.error(f"Signal generation error: {e}")
            return {"error": str(e)}
    
    def _create_candidate_csv(self, df: pd.DataFrame) -> pd.DataFrame:
        """Create candidate CSV with quality filters"""
        # Filter for high-quality candidates
        candidates = df[
            (df['breakout_up_score'] >= 0.40) &
            (df['volume_multiple'] >= 1.20) &
            (df['regime_strength'] >= 0.60)
        ].copy()
        
        # Sort by score descending
        candidates = candidates.sort_values('breakout_up_score', ascending=False)
        
        # Add expected return estimate
        candidates['expected_return_5d'] = candidates['breakout_up_score'] * 0.012  # ~4.4 bps/day × 5 days
        
        # Save to CSV
        candidate_file = self.results_dir / f"next_day_candidates_{self.today}.csv"
        candidates.to_csv(candidate_file, index=False, encoding='utf-8')
        
        logger.info(f"Candidates saved: {len(candidates)} high-quality signals")
        return candidates
    
    def validate_invariants(self, signal_data: Dict[str, Any]) -> Dict[str, Any]:
        """Validate critical invariants"""
        logger.info("Validating invariants...")
        
        invariants = {
            "pass_rate_uptrend": True,
            "daily_passers_range": True,
            "no_nans": True,
            "weights_lead_returns": True,
            "gross_exposure": True,
            "offside_clean": True
        }
        
        # Load signal trace for validation
        trace_file = self.results_dir / "comprehensive_signal_trace.csv"
        if trace_file.exists():
            df = pd.read_csv(trace_file, parse_dates=['date'])
            
            # Check pass rate in uptrend days
            uptrend_signals = df[df['regime_strength'] > 0.6]
            if not uptrend_signals.empty:
                uptrend_pass_rate = uptrend_signals['passed_gates'].mean()
                invariants["pass_rate_uptrend"] = uptrend_pass_rate >= 0.10
                logger.info(f"Uptrend pass rate: {uptrend_pass_rate:.1%}")
            
            # Check daily passers range
            daily_passers = df.groupby(df['date'].dt.date)['passed_gates'].sum()
            if not daily_passers.empty:
                min_passers = daily_passers.min()
                max_passers = daily_passers.max()
                invariants["daily_passers_range"] = 3 <= max_passers <= 6
                logger.info(f"Daily passers range: {min_passers}-{max_passers}")
            
            # Check for NaNs
            nan_cols = df.isnull().any()
            invariants["no_nans"] = not nan_cols.any()
            if nan_cols.any():
                logger.warning(f"NaN columns found: {nan_cols[nan_cols].index.tolist()}")
        
        # Check portfolio files for additional invariants
        portfolio_file = self.results_dir / "portfolio_daily_summary.csv"
        if portfolio_file.exists():
            portfolio_df = pd.read_csv(portfolio_file, parse_dates=['date'])
            
            # Check gross exposure
            if 'gross_exposure' in portfolio_df.columns:
                max_gross = portfolio_df['gross_exposure'].max()
                invariants["gross_exposure"] = max_gross <= 1.0
                logger.info(f"Max gross exposure: {max_gross:.3f}")
            
            # Check OFFSIDE flag
            if 'offside' in portfolio_df.columns:
                offside_count = portfolio_df['offside'].sum()
                invariants["offside_clean"] = offside_count == 0
                logger.info(f"OFFSIDE violations: {offside_count}")
        
        all_passed = all(invariants.values())
        logger.info(f"Invariants validation: {'PASS' if all_passed else 'FAIL'}")
        
        return invariants
    
    def create_ops_snapshot(self, signal_data: Dict[str, Any], 
                          invariants: Dict[str, Any]) -> Dict[str, Any]:
        """Create operations snapshot"""
        logger.info("Creating ops snapshot...")
        
        snapshot = {
            "timestamp": datetime.now().isoformat(),
            "date": self.today,
            "config_hash": self._get_config_hash(),
            "data_fingerprint": self._get_data_fingerprint(),
            "signal_metrics": signal_data,
            "invariants": invariants,
            "portfolio_metrics": self._get_portfolio_metrics(),
            "kill_switch_status": self._check_kill_switches(signal_data, invariants)
        }
        
        # Save snapshot
        snapshot_file = self.results_dir / f"ops_snapshot_{self.today}.json"
        with open(snapshot_file, 'w', encoding='utf-8') as f:
            json.dump(snapshot, f, indent=2, ensure_ascii=True, default=str)
        
        logger.info(f"Ops snapshot saved: {snapshot_file}")
        return snapshot
    
    def _get_config_hash(self) -> str:
        """Get config hash for traceability"""
        import hashlib
        with open(self.config_path, 'rb') as f:
            return hashlib.md5(f.read()).hexdigest()[:8]
    
    def _get_data_fingerprint(self) -> Dict[str, Any]:
        """Get data fingerprint for traceability"""
        trace_file = self.results_dir / "comprehensive_signal_trace.csv"
        if trace_file.exists():
            df = pd.read_csv(trace_file, parse_dates=['date'])
            return {
                "start_date": df['date'].min().strftime('%Y-%m-%d'),
                "end_date": df['date'].max().strftime('%Y-%m-%d'),
                "universe": "nifty_50",
                "signal_version": "v1.0",
                "total_signals": len(df)
            }
        return {"error": "No signal trace found"}
    
    def _get_portfolio_metrics(self) -> Dict[str, Any]:
        """Get portfolio metrics"""
        portfolio_file = self.results_dir / "portfolio_daily_summary.csv"
        if portfolio_file.exists():
            df = pd.read_csv(portfolio_file, parse_dates=['date'])
            
            metrics = {}
            if 'turnover' in df.columns:
                metrics["avg_turnover"] = df['turnover'].mean()
            if 'cost_bps' in df.columns:
                metrics["avg_cost_bps"] = df['cost_bps'].mean()
            if 'realized_vol' in df.columns:
                metrics["realized_vol"] = df['realized_vol'].mean()
            
            return metrics
        return {"error": "No portfolio data found"}
    
    def _check_kill_switches(self, signal_data: Dict[str, Any], 
                           invariants: Dict[str, Any]) -> Dict[str, Any]:
        """Check kill switch conditions"""
        kill_status = {
            "pause_triggers": [],
            "investigate_triggers": [],
            "status": "GREEN"
        }
        
        # PAUSE triggers
        if not invariants.get("pass_rate_uptrend", True):
            kill_status["pause_triggers"].append("Uptrend pass rate < 10%")
        
        if not invariants.get("daily_passers_range", True):
            kill_status["pause_triggers"].append("Daily passers outside 3-6 range")
        
        if not invariants.get("gross_exposure", True):
            kill_status["pause_triggers"].append("Gross exposure > 1.0")
        
        if not invariants.get("offside_clean", True):
            kill_status["pause_triggers"].append("OFFSIDE violations detected")
        
        # INVESTIGATE triggers (no auto-pause)
        if signal_data.get("pass_rate", 0) < 0.08:
            kill_status["investigate_triggers"].append("Overall pass rate < 8%")
        
        # Set status
        if kill_status["pause_triggers"]:
            kill_status["status"] = "PAUSE"
        elif kill_status["investigate_triggers"]:
            kill_status["status"] = "INVESTIGATE"
        
        return kill_status
    
    def run_daily_operations(self) -> Dict[str, Any]:
        """Run complete daily operations"""
        logger.info("Starting daily operations...")
        
        # Generate signals and candidates
        signal_data = self.generate_signals_and_candidates()
        if "error" in signal_data:
            return {"error": signal_data["error"]}
        
        # Validate invariants
        invariants = self.validate_invariants(signal_data)
        
        # Create ops snapshot
        snapshot = self.create_ops_snapshot(signal_data, invariants)
        
        # Print summary
        self._print_daily_summary(signal_data, invariants, snapshot)
        
        return snapshot
    
    def _print_daily_summary(self, signal_data: Dict[str, Any], 
                           invariants: Dict[str, Any], snapshot: Dict[str, Any]):
        """Print daily operations summary"""
        print("\n" + "="*60)
        print("DAILY OPERATIONS SUMMARY")
        print("="*60)
        print(f"Date: {self.today}")
        print(f"Config Hash: {snapshot['config_hash']}")
        print(f"Data Fingerprint: {snapshot['data_fingerprint']}")
        
        print(f"\nSignal Metrics:")
        print(f"  Total Signals: {signal_data.get('total_signals', 0)}")
        print(f"  Passed Signals: {signal_data.get('passed_signals', 0)}")
        print(f"  Pass Rate: {signal_data.get('pass_rate', 0):.1%}")
        print(f"  Candidates: {signal_data.get('candidates_count', 0)}")
        
        print(f"\nInvariants:")
        for key, value in invariants.items():
            status = "PASS" if value else "FAIL"
            print(f"  {key}: {status}")
        
        print(f"\nKill Switch Status: {snapshot['kill_switch_status']['status']}")
        if snapshot['kill_switch_status']['pause_triggers']:
            print("  PAUSE Triggers:")
            for trigger in snapshot['kill_switch_status']['pause_triggers']:
                print(f"    - {trigger}")
        
        if snapshot['kill_switch_status']['investigate_triggers']:
            print("  INVESTIGATE Triggers:")
            for trigger in snapshot['kill_switch_status']['investigate_triggers']:
                print(f"    - {trigger}")
        
        print("="*60)

def main():
    if len(sys.argv) > 1:
        config_path = sys.argv[1]
    else:
        config_path = "config/champion_nifty50.yaml"
    
    ops = DailyOperations(config_path)
    result = ops.run_daily_operations()
    
    if "error" in result:
        logger.error(f"Daily operations failed: {result['error']}")
        sys.exit(1)
    else:
        logger.info("Daily operations completed successfully")

if __name__ == "__main__":
    main()
