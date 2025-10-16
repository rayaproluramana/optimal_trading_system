#!/usr/bin/env python3
"""
Daily "greenline" triage - quick readiness check for production metrics.
"""

import json
import sys
import pathlib
from pathlib import Path
import click
import pandas as pd
from analytics.services.coverage import min_daily_symbols

@click.command()
@click.option("--wf", help="Walk-forward results JSON file (overrides default path)")
@click.option("--gate", help="Gate summary markdown file (overrides default path)")
@click.option("--scores", help="Scores parquet file for coverage calculation")
def main(wf: str, gate: str, scores: str):
    """Run quick readiness check on pipeline outputs."""
    
    # Use provided paths or defaults
    if wf:
        wf_file = Path(wf)
    else:
        p = Path("outputs/safe_fund_combo")
        wf_file = p / "wf" / "aggregated_results.json"
    
    if gate:
        gate_file = Path(gate)
    else:
        p = Path("outputs/safe_fund_combo")
        gate_file = p / "GATE_SUMMARY.md"
    
    if not wf_file.exists():
        print(f"❌ Walk-forward results not found: {wf_file}")
        sys.exit(1)
    
    if not gate_file.exists():
        print(f"❌ Gate summary not found: {gate_file}")
        sys.exit(1)
    
    # Load walk-forward results
    try:
        wf = json.loads(wf_file.read_text())
    except Exception as e:
        print(f"❌ Failed to load WF results: {e}")
        sys.exit(1)
    
    # Load gate summary
    try:
        gate = gate_file.read_text()
    except Exception as e:
        print(f"❌ Failed to load gate summary: {e}")
        sys.exit(1)
    
    # Calculate min_daily_symbols from scores if provided
    if scores:
        try:
            scores_df = pd.read_parquet(scores)
            min_daily = min_daily_symbols(scores_df, "date", "symbol")
            print(f"min_daily_symbols = {min_daily}")
        except Exception as e:
            print(f"Warning: Could not calculate min_daily_symbols from scores: {e}")
            min_daily = wf.get("aggregated_metrics", {}).get("min_symbols_daily", {}).get("mean", 0)
    else:
        min_daily = wf.get("aggregated_metrics", {}).get("min_symbols_daily", {}).get("mean", 0)
    
    # Extract other key metrics
    ic_ir = wf.get("aggregated_metrics", {}).get("ic_ir_60", {}).get("mean", 
                wf.get("aggregated_metrics", {}).get("ic_ir", {}).get("mean", 0))
    p_at_k = wf.get("aggregated_metrics", {}).get("precision_at_k7", {}).get("mean", 0)
    dsharpe = wf.get("aggregated_metrics", {}).get("deflated_sharpe", {}).get("mean", 0)
    
    # Print metrics
    print(f"min_daily_symbols={min_daily:.0f}  ic_ir_60={ic_ir:.3f}  P@K7={p_at_k:.3f}  dSharpe={dsharpe:.3f}")
    
    # Print gate summary tail
    print("\n--- Gate summary (tail) ---")
    gate_lines = gate.strip().splitlines()
    print("\n".join(gate_lines[-20:]))
    
    # Hard fail checks
    hard_fail = []
    if min_daily < 100: 
        hard_fail.append("min_daily_symbols<100")
    if ic_ir < 0.50:    
        hard_fail.append("ic_ir_60<0.50 (staging target)")
    if dsharpe < 0.20:  
        hard_fail.append("deflated_sharpe<0.20 (staging target)")
    
    # Exit with appropriate code
    if hard_fail:
        print(f"\n❌ FAIL: {', '.join(hard_fail)}")
        sys.exit(1)
    else:
        print("\n✅ OK: staging-quality metrics in range")
        sys.exit(0)

if __name__ == "__main__":
    main()
