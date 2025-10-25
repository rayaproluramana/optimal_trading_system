#!/usr/bin/env python3
"""
Operations Suite Orchestrator
=============================

One-shot orchestrator that stitches baseline + A/B + rejected/decile reads
and prints a compact summary. Executes the complete operational testing suite.
"""

import subprocess
import json
import sys
import glob
import os
from pathlib import Path
import logging

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Configuration from environment variables
START = os.getenv("OPS_START", "2024-10-01")
END = os.getenv("OPS_END", "2024-12-31")
UNI = os.getenv("OPS_UNI", "nifty_50")
OUT = Path("results")
OUT.mkdir(exist_ok=True)

def run(cmd):
    """Run a command and check for success."""
    print("->", " ".join(cmd))
    try:
        result = subprocess.run(cmd, check=True, capture_output=True, text=True)
        logger.info(f"Command succeeded: {' '.join(cmd)}")
        return result
    except subprocess.CalledProcessError as e:
        logger.error(f"Command failed: {' '.join(cmd)}")
        logger.error(f"Error: {e.stderr}")
        raise

def latest(pattern):
    """Find the latest file matching the pattern."""
    files = sorted(glob.glob(str(OUT / pattern)))
    return files[-1] if files else None

def check_green_light_thresholds():
    """Check green-light thresholds and report status."""
    print("\n=== GREEN-LIGHT THRESHOLDS CHECK ===")
    
    thresholds = {
        "uptrend_pass_rate": {"target": 0.10, "status": "UNKNOWN"},
        "days_with_positions": {"target": 0.60, "status": "UNKNOWN"},
        "q10_q1_spread": {"target": 0.0, "status": "UNKNOWN"},
        "true_break_hit_rate": {"target": 0.45, "status": "UNKNOWN"},
        "rolling_20d_ir": {"target": 0.0, "status": "UNKNOWN"},
        "drawdown_throttle_triggers": {"target": 0.02, "status": "UNKNOWN"}
    }
    
    # Check trace file for pass rates
    trace_file = latest("comprehensive_signal_trace*.csv")
    if trace_file and Path(trace_file).exists():
        try:
            import pandas as pd
            trace_df = pd.read_csv(trace_file)
            
            # Calculate uptrend pass rate
            if 'market_regime' in trace_df.columns and 'passed_gates' in trace_df.columns:
                uptrend_data = trace_df[trace_df['market_regime'] == 'uptrend']
                if len(uptrend_data) > 0:
                    uptrend_pass_rate = uptrend_data['passed_gates'].mean()
                    thresholds["uptrend_pass_rate"]["status"] = "PASS" if uptrend_pass_rate >= thresholds["uptrend_pass_rate"]["target"] else "FAIL"
                    print(f"Uptrend Pass Rate: {uptrend_pass_rate:.1%} (target ≥{thresholds['uptrend_pass_rate']['target']:.1%})")
            
            # Calculate days with positions
            if 'date' in trace_df.columns:
                unique_dates = trace_df['date'].nunique()
                total_days = len(pd.date_range(START, END, freq='D'))
                days_with_positions = unique_dates / total_days
                thresholds["days_with_positions"]["status"] = "PASS" if days_with_positions >= thresholds["days_with_positions"]["target"] else "FAIL"
                print(f"Days with Positions: {days_with_positions:.1%} (target ≥{thresholds['days_with_positions']['target']:.1%})")
                
        except Exception as e:
            logger.warning(f"Could not analyze trace file: {e}")
    
    # Check decile metrics
    decile_file = latest("decile_metrics*.csv")
    if decile_file and Path(decile_file).exists():
        try:
            import pandas as pd
            decile_df = pd.read_csv(decile_file)
            
            if 'q10_q1_spread' in decile_df.columns:
                q10_q1 = decile_df['q10_q1_spread'].iloc[-1] if len(decile_df) > 0 else 0
                thresholds["q10_q1_spread"]["status"] = "PASS" if q10_q1 > thresholds["q10_q1_spread"]["target"] else "FAIL"
                print(f"Q10-Q1 Spread: {q10_q1:.4f} (target >{thresholds['q10_q1_spread']['target']:.4f})")
                
        except Exception as e:
            logger.warning(f"Could not analyze decile file: {e}")
    
    # Check Go/No-Go gates
    go_file = latest("go_nogo_summary*.json")
    if go_file and Path(go_file).exists():
        try:
            with open(go_file, "r") as f:
                go_data = json.load(f)
            
            if isinstance(go_data, dict):
                passed_gates = sum(1 for k, v in go_data.items() if isinstance(v, dict) and v.get('status') == 'PASS')
                total_gates = len(go_data)
                pass_rate = passed_gates / total_gates if total_gates > 0 else 0
                print(f"Go/No-Go Gates: {passed_gates}/{total_gates} PASS ({pass_rate:.1%})")
                
        except Exception as e:
            logger.warning(f"Could not analyze Go/No-Go file: {e}")
    
    # Summary
    passed_thresholds = sum(1 for t in thresholds.values() if t["status"] == "PASS")
    total_thresholds = len(thresholds)
    
    print(f"\nGreen-Light Status: {passed_thresholds}/{total_thresholds} thresholds met")
    
    if passed_thresholds >= total_thresholds * 0.8:
        print("SYSTEM READY FOR PAPER TRADING")
    elif passed_thresholds >= total_thresholds * 0.6:
        print("SYSTEM READY FOR RESEARCH/PAPER TRADING")
    else:
        print("SYSTEM NEEDS FURTHER OPTIMIZATION")
    
    return thresholds

def main():
    """Main orchestrator function."""
    import argparse
    
    parser = argparse.ArgumentParser(description="Operations Suite Orchestrator")
    parser.add_argument("--action", choices=["full_suite", "replay", "champion_validate"], 
                       default="full_suite", help="Action to perform")
    parser.add_argument("replay", nargs="?", help="Replay action (positional)")
    parser.add_argument("--config", help="Configuration file for replay/validation")
    parser.add_argument("--start-date", help="Start date override")
    parser.add_argument("--end-date", help="End date override")
    parser.add_argument("--universe", help="Universe override")
    
    args = parser.parse_args()
    
    # Override defaults if provided
    global START, END, UNI
    if args.start_date:
        START = args.start_date
    if args.end_date:
        END = args.end_date
    if args.universe:
        UNI = args.universe
    
    print("OPERATIONS SUITE ORCHESTRATOR")
    print("=" * 50)
    print(f"Action: {args.action}")
    print(f"Period: {START} to {END}")
    print(f"Universe: {UNI}")
    print(f"Output Directory: {OUT}")
    print()
    
    try:
        # Handle positional replay argument
        if args.replay == "replay" or args.action == "replay":
            # Replay specific configuration
            print("Running Configuration Replay")
            print("-" * 40)
            if not args.config:
                print("Error: --config required for replay action")
                sys.exit(1)
            
            # Load configuration and run replay
            import yaml
            with open(args.config, 'r') as f:
                config = yaml.safe_load(f)
            
            # Run backtest with configuration parameters (use command line overrides if provided)
            cmd = [
                "python", "scripts/run_clean_backtest.py",
                "--start-date", args.start_date or config["dates"]["start"],
                "--end-date", args.end_date or config["dates"]["end"],
                "--universe", args.universe or config["universe"],
                "--max-symbols", str(config["max_symbols"]),
                "--regime-threshold", str(config["min_strength_threshold"]),
                "--vol-hi", str(config["breakout"]["vol_thr"]),
                "--top-k", str(config["top_k_cap"])
            ]
            
            if config.get("timing_neutralization"):
                cmd.append("--direction-adaptor")
            
            run(cmd)
            
            print(f"\nConfiguration replay completed for: {args.config}")
            
        elif args.action == "champion_validate":
            # Run champion validation
            print("Running Champion Validation")
            print("-" * 40)
            
            champion_config = args.config or "config/champion_nifty50.yaml"
            run([
                "python", "scripts/champion_validator.py",
                "--champion-config", champion_config,
                "--action", "validate"
            ])
            
            print(f"\nChampion validation completed for: {champion_config}")
            
        else:
            # Full operations suite
            # 1) Baseline + full diagnostics
            print("1. Running Baseline + Full Diagnostics")
            print("-" * 40)
            run([
                "python", "scripts/run_clean_backtest.py",
                "--start-date", START,
                "--end-date", END,
                "--universe", UNI,
                "--max-symbols", "50"
            ])
        
        # 2) Parameter variations A/B
        print("\n2. Running Parameter Variations A/B")
        print("-" * 40)
        
        # A: Conservative parameters
        print("2A. Conservative Parameters")
        run([
            "python", "scripts/run_clean_backtest.py",
            "--start-date", START,
            "--end-date", END,
            "--universe", UNI,
            "--max-symbols", "50",
            "--regime-threshold", "0.6",
            "--vol-hi", "1.5"
        ])
        
        # B: Aggressive parameters
        print("2B. Aggressive Parameters")
        run([
            "python", "scripts/run_clean_backtest.py",
            "--start-date", START,
            "--end-date", END,
            "--universe", UNI,
            "--max-symbols", "50",
            "--regime-threshold", "0.4",
            "--vol-hi", "1.2"
        ])
        
        # 3) Direction adaptor A/B
        print("\n3. Running Direction Adaptor A/B")
        print("-" * 40)
        
        # A: Without direction adaptor
        print("3A. Without Direction Adaptor")
        run([
            "python", "scripts/run_clean_backtest.py",
            "--start-date", START,
            "--end-date", END,
            "--universe", UNI,
            "--max-symbols", "50"
        ])
        
        # B: With direction adaptor
        print("3B. With Direction Adaptor")
        run([
            "python", "scripts/run_clean_backtest.py",
            "--start-date", START,
            "--end-date", END,
            "--universe", UNI,
            "--max-symbols", "50",
            "--direction-adaptor"
        ])
        
        # 4) Parameter micro-sweep (thin, surgical)
        print("\n4. Running Parameter Micro-Sweep")
        print("-" * 40)
        sweep_output = str(OUT / f"parameter_sensitivity_{START}_{END}.csv")
        run([
            "python", "scripts/parameter_sweep.py",
            "--start-date", START,
            "--end-date", END,
            "--universe", UNI,
            "--regime-threshold", "0.4", "0.5", "0.6",
            "--vol-hi", "1.2", "1.5", "1.8",
            "--top-k", "3", "5", "7",
            "--out", sweep_output
        ])
        
        # 5) Walk-forward (rolling quarters, 1-month step)
        print("\n5. Running Walk-Forward Analysis")
        print("-" * 40)
        run([
            "python", "scripts/run_walkforward.py",
            "--start-date", "2024-01-01",
            "--end-date", "2024-12-31",
            "--window", "63",
            "--step", "21",
            "--universe", UNI,
            "--out-dir", str(OUT)
        ])
        
        # Summarize key diagnostics
        print("\n=== OPS SUMMARY ===")
        print("-" * 20)
        
        trace = latest("comprehensive_signal_trace*.csv")
        choke = latest("daily_chokepoints_analysis*.json")
        go = latest("go_nogo_summary*.json")
        rej1 = latest("rejected_vs_passed_forward_returns_1*.csv")
        dec = latest("decile_metrics*.csv")
        
        print("Key Files Generated:")
        print(f"  Trace: {trace or 'missing'}")
        print(f"  Chokepoints: {choke or 'missing'}")
        print(f"  Go/No-Go: {go or 'missing'}")
        print(f"  Rejected fwd 1D: {rej1 or 'missing'}")
        print(f"  Deciles: {dec or 'missing'}")
        
        # Analyze Go/No-Go gates
        if go and Path(go).exists():
            try:
                with open(go, "r") as f:
                    go_data = json.load(f)
                
                if isinstance(go_data, dict):
                    passed = sum(1 for k, v in go_data.items() 
                               if isinstance(v, dict) and v.get('status') == 'PASS')
                    total = len(go_data)
                    print(f"Go/No-Go Gates: {passed}/{total} PASS")
                else:
                    print(f"Go/No-Go Gates: {go_data}")
                    
            except Exception as e:
                logger.warning(f"Could not parse Go/No-Go file: {e}")
        
        # Check green-light thresholds
        thresholds = check_green_light_thresholds()
        
        print("\n=== OPERATIONS SUITE COMPLETE ===")
        print("All tests executed successfully!")
        print(f"Results saved to: {OUT}")
        print("Next: Review results and proceed with paper trading protocol")
        
    except Exception as e:
        logger.error(f"Operations suite failed: {e}")
        print(f"\nOperations suite failed: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()
