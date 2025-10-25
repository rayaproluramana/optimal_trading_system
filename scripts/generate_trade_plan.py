#!/usr/bin/env python3
"""
Trade Plan Generator
====================

Annotates next_day_candidates.csv into a detailed trade plan with tiers,
entry triggers, stops, and targets.
"""

import pandas as pd
import os

def generate_trade_plan():
    """Generate trade plan from candidates."""
    try:
        # Load candidates
        cand = pd.read_csv("results/next_day_candidates.csv", encoding="utf-8")
        
        # Create column mapping (case-insensitive)
        cols = {c.lower(): c for c in cand.columns}
        def has(col): return col in cols
        def C(col): return cols[col]
        
        # Initialize trade plan columns
        cand["tier"] = "WATCH_ONLY"
        cand["entry_type"] = ""
        cand["entry_stop"] = ""
        cand["initial_stop"] = ""
        cand["target1"] = ""
        cand["target2"] = ""
        
        def ok(row, thr=0.40, vthr=1.20, rthr=0.60):
            """Check if candidate meets quality thresholds."""
            return (row.get(C("breakout_up_score"),0)>=thr and
                    row.get(C("volume_multiple"),0)>=vthr and
                    row.get(C("regime_strength"),0)>=rthr and
                    (not has("weekly_ok") or bool(row[C("weekly_ok")])))
        
        # Process each candidate
        for i, row in cand.iterrows():
            score = row.get(C("breakout_up_score"),0)
            vol   = row.get(C("volume_multiple"),0)
            reg   = row.get(C("regime_strength"),0)
            weekly= bool(row.get(C("weekly_ok"), True))
            
            # Tier A if near-breakout & quality is decent
            if score >= 0.22 and vol >= 1.20 and reg >= 0.60 and weekly:
                cand.at[i,"tier"] = "TIER_A_STOP"
                cand.at[i,"entry_type"] = "STOP_ABOVE_REF"
                
                # Calculate entry levels (using available data)
                ref = row.get("ref_high", None)
                atr = row.get("atr_14", None)  # Use ATR_14 from our data
                
                if ref is not None and atr is not None:
                    cand.at[i,"entry_stop"]   = round(ref + 0.10*atr, 4)
                    cand.at[i,"initial_stop"] = round((ref + 0.10*atr) - 1.0*atr, 4)
                    cand.at[i,"target1"]      = round((ref + 0.10*atr) + 1.5*atr, 4)
                    cand.at[i,"target2"]      = round((ref + 0.10*atr) + 2.0*atr, 4)
                else:
                    # Fallback: use close price as reference
                    close = row.get("close", 0)
                    if atr is not None:
                        cand.at[i,"entry_stop"]   = round(close + 0.10*atr, 4)
                        cand.at[i,"initial_stop"] = round(close - 0.90*atr, 4)
                        cand.at[i,"target1"]      = round(close + 1.60*atr, 4)
                        cand.at[i,"target2"]      = round(close + 2.10*atr, 4)
            else:
                cand.at[i,"tier"] = "WATCH_ONLY"
                cand.at[i,"entry_type"] = "ALERTS_ONLY"
        
        # Save trade plan
        os.makedirs("results", exist_ok=True)
        cand.to_csv("results/next_day_tradeplan.csv", index=False, encoding="utf-8")
        
        print("="*80)
        print("TRADE PLAN GENERATED")
        print("="*80)
        print(f"Total candidates: {len(cand)}")
        print()
        
        # Show tier breakdown
        tier_counts = cand["tier"].value_counts()
        print("TIER BREAKDOWN:")
        for tier, count in tier_counts.items():
            print(f"  {tier}: {count}")
        print()
        
        # Show detailed plan
        print("DETAILED TRADE PLAN:")
        display_cols = ["symbol", "tier", "entry_type", "breakout_up_score", "volume_multiple", "regime_strength"]
        if "entry_stop" in cand.columns:
            display_cols.extend(["entry_stop", "initial_stop", "target1", "target2"])
        
        available_cols = [col for col in display_cols if col in cand.columns]
        print(cand[available_cols].to_string(index=False))
        print()
        
        print("Saved results/next_day_tradeplan.csv")
        print("="*80)
        
        return cand
        
    except Exception as e:
        print(f"Error generating trade plan: {e}")
        return None

if __name__ == "__main__":
    generate_trade_plan()


