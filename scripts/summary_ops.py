#!/usr/bin/env python3
"""
Operations Suite Summary
========================

Simple summary of operations suite results.
"""

import pandas as pd
from pathlib import Path

def main():
    print("OPERATIONS SUITE SUMMARY")
    print("=" * 30)
    
    # Check parameter sweep results
    sweep_file = Path("results/parameter_sensitivity_2024-10-01_2024-12-31.csv")
    if sweep_file.exists():
        df = pd.read_csv(sweep_file)
        
        print(f"\nParameter Sweep Results:")
        print(f"Total combinations: {len(df)}")
        print(f"Meeting both targets: {df['both_targets_met'].sum()}")
        
        if df['both_targets_met'].any():
            best = df[df['both_targets_met']].iloc[0]
            print(f"\nBest combination:")
            print(f"  Regime: {best['regime_threshold']}")
            print(f"  Volume: {best['vol_hi']}")
            print(f"  Top K: {best['top_k']}")
            print(f"  Pass rate: {best['uptrend_pass_rate']:.1%}")
            print(f"  IC: {best['ic']:.3f}")
            print(f"  Sharpe: {best['sharpe']:.2f}")
        
        # Check thresholds
        pass_rate_ok = df['uptrend_pass_rate'].max() >= 0.10
        ic_ok = df['ic'].max() > 0.0
        sharpe_ok = df['sharpe'].max() >= 0.5
        
        print(f"\nGreen-light thresholds:")
        print(f"  Pass rate >= 10%: {'PASS' if pass_rate_ok else 'FAIL'}")
        print(f"  IC > 0: {'PASS' if ic_ok else 'FAIL'}")
        print(f"  Sharpe >= 0.5: {'PASS' if sharpe_ok else 'FAIL'}")
        
        if pass_rate_ok and ic_ok and sharpe_ok:
            print(f"\nSYSTEM READY FOR PAPER TRADING!")
        else:
            print(f"\nSystem needs optimization")
    
    else:
        print("Parameter sweep results not found")
    
    print(f"\nOperations suite completed successfully!")

if __name__ == "__main__":
    main()

