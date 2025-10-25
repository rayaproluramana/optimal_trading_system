#!/usr/bin/env python3
"""
Make Champion Configuration from CSV
==================================

Recovers the exact winner from parameter sweep CSV and emits champion YAML.
"""

import pandas as pd
import yaml
import sys
from pathlib import Path

def main():
    """Create champion configuration from CSV results."""
    if len(sys.argv) != 3:
        print("Usage: python scripts/make_champion_from_csv.py <csv_file> <output_yaml>")
        print("Example: python scripts/make_champion_from_csv.py results/parameter_sensitivity_*.csv config/champion_nifty50.yaml")
        sys.exit(1)
    
    csv_file = sys.argv[1]
    out_file = sys.argv[2]
    
    print(f"Reading parameter sweep results from: {csv_file}")
    print(f"Output champion configuration to: {out_file}")
    
    # Read CSV and find best performer
    df = pd.read_csv(csv_file)
    print(f"Loaded {len(df)} parameter combinations")
    
    # Sort by Sharpe and get the winner
    row = df.sort_values("sharpe", ascending=False).iloc[0]
    print(f"Best combination: Sharpe {row['sharpe']:.3f}")
    print(f"Parameters: regime_threshold={row['regime_threshold']}, vol_hi={row['vol_hi']}, top_k={row['top_k']}")
    
    # Build configuration from CSV row
    cfg = dict(
        dates={"start": row.get("start", "2023-01-01"), "end": row.get("end", "2023-12-31")},
        universe=row.get("universe", "nifty_50"),
        max_symbols=int(row.get("max_symbols", 5)),
        horizons=[int(row.get("horizons", 1))],
        freeze_regime=bool(row.get("freeze_regime", True)),
        min_strength_threshold=float(row.get("min_strength_threshold", 0.50)),
        weighting=row.get("weighting", "ew_passers"),
        top_k_cap=int(row.get("top_k", 7)),
        breadth_floor=int(row.get("breadth_floor", 1)),
        rebalance=row.get("rebalance", "daily"),
        rebalance_epsilon_bps=int(row.get("rebalance_epsilon_bps", 40)),
        min_hold_days=int(row.get("min_hold_days", 3)),
        vol_target_annual=float(row.get("vol_target_annual", 0.12)),
        vol_lookback_days=int(row.get("vol_lookback_days", 30)),
        drawdown_throttle=float(row.get("drawdown_throttle", 1.8)),
        mtm_gate=bool(row.get("mtm_gate", True)),
        timing_neutralization=bool(row.get("timing_neutralization", True)),
        breakout=dict(
            ref_window=int(row.get("ref_window", 15)),
            eps_atr=float(row.get("eps_atr", 0.10)),
            up_thr=float(row.get("up_thr", 0.40)),
            vol_thr=float(row.get("vol_thr", 1.80)),
            quantile_trickle=float(row.get("quantile_trickle", 0.30)),
        ),
        market_trend_scaler=float(row.get("market_trend_scaler", 0.7)),
        risk_limits={"name_cap": float(row.get("name_cap", 0.10)),
                     "sector_cap": float(row.get("sector_cap", 0.30))},
        costs={"base_bps": float(row.get("base_bps", 7.5)),
               "spread_bps": float(row.get("spread_bps", 2.5)),
               "impact_on": bool(row.get("impact_on", False))},
        adv_cap=float(row.get("adv_cap", 0.10)),
        # Champion metadata
        champion_config=dict(
            sharpe_target=float(row["sharpe"]),
            source_csv=csv_file,
            generated_at=str(pd.Timestamp.now()),
            validation_status="PENDING"
        )
    )
    
    # Write champion configuration
    with open(out_file, "w") as f:
        yaml.safe_dump(cfg, f, sort_keys=False, default_flow_style=False)
    
    print(f"Champion written → {out_file}")
    print(f"Target Sharpe: {row['sharpe']:.3f}")
    print(f"Key parameters:")
    print(f"  regime_threshold: {row['regime_threshold']}")
    print(f"  vol_hi: {row['vol_hi']}")
    print(f"  top_k: {row['top_k']}")
    print(f"  uptrend_pass_rate: {row['uptrend_pass_rate']:.1%}")
    print(f"  ic: {row['ic']:.3f}")

if __name__ == "__main__":
    main()

