#!/usr/bin/env python3
"""
P&L Diagnostics - Analyze where returns are coming from
"""
import pandas as pd
import json
import numpy as np

def run_pnl_diagnostics():
    print("=== P&L DIAGNOSTICS ===")
    
    # Load data
    try:
        t = pd.read_parquet("../reports/trades.parquet")
        eq = pd.read_parquet("../reports/equity_curve.parquet")
        print(f"Loaded {len(t)} trades and {len(eq)} equity points")
    except Exception as e:
        print(f"Error loading data: {e}")
        return
    
    # 1) Per-trade return analysis
    print("\n1) TRADE RETURN ANALYSIS")
    print(f"Trade columns: {t.columns.tolist()}")
    
    # Check if we have PnL data
    if "pnl" in t.columns:
        print("Using stored PnL data")
        t["ret"] = t["pnl"] / (t["price"] * t["qty"]).abs()
    else:
        print("Computing simple returns from price movements")
        # For now, use a simple approximation based on side and fees
        t["ret"] = np.where(t["side"] == "BUY", -t["fees"] / (t["price"] * t["qty"]), 
                           t["fees"] / (t["price"] * t["qty"]))
    
    print(f"Return stats: mean={t['ret'].mean():.6f}, std={t['ret'].std():.6f}")
    print(f"Return range: {t['ret'].min():.6f} to {t['ret'].max():.6f}")
    
    # 2) Confidence deciles
    print("\n2) CONFIDENCE DECILE ANALYSIS")
    if "confidence" in t.columns:
        # Create deciles, handling duplicates
        t["conf_decile"] = pd.qcut(t["confidence"].rank(method="first"), 10, labels=False, duplicates="drop")
        decile_stats = t.groupby("conf_decile").agg({
            "ret": ["mean", "std", "count"],
            "confidence": "mean"
        }).round(6)
        print("Return by confidence decile:")
        print(decile_stats)
        
        # Check monotonicity
        decile_returns = t.groupby("conf_decile")["ret"].mean()
        print(f"\nDecile returns: {decile_returns.tolist()}")
        is_monotonic = all(decile_returns.iloc[i] <= decile_returns.iloc[i+1] for i in range(len(decile_returns)-1))
        print(f"Monotonic (↑): {is_monotonic}")
    else:
        print("No confidence column found")
    
    # 3) Side analysis
    print("\n3) SIDE ANALYSIS")
    side_stats = t.groupby("side").agg({
        "ret": ["mean", "std", "count"],
        "qty": "sum",
        "fees": "sum"
    }).round(6)
    print("Returns by side:")
    print(side_stats)
    
    # 4) Symbol analysis
    print("\n4) TOP SYMBOLS BY VOLUME")
    symbol_stats = t.groupby("symbol").agg({
        "ret": ["mean", "count"],
        "qty": "sum",
        "fees": "sum"
    }).round(6)
    symbol_stats = symbol_stats.sort_values(("qty", "sum"), ascending=False)
    print("Top 10 symbols by volume:")
    print(symbol_stats.head(10))
    
    # 5) Time analysis
    print("\n5) TIME ANALYSIS")
    if "exec_dt" in t.columns:
        t["exec_dt"] = pd.to_datetime(t["exec_dt"])
        t["month"] = t["exec_dt"].dt.to_period("M")
        monthly_stats = t.groupby("month").agg({
            "ret": ["mean", "count"],
            "fees": "sum"
        }).round(6)
        print("Monthly returns:")
        print(monthly_stats)
    
    # 6) Gross vs Net analysis
    print("\n6) GROSS VS NET ANALYSIS")
    total_fees = t["fees"].sum()
    total_notional = (t["price"] * t["qty"]).sum()
    fee_bps = (total_fees / total_notional) * 10000 if total_notional > 0 else 0
    
    print(f"Total fees: {total_fees:.2f}")
    print(f"Total notional: {total_notional:.2f}")
    print(f"Effective fee rate: {fee_bps:.2f} bps")
    
    # 7) Regime analysis (if available)
    print("\n7) REGIME ANALYSIS")
    try:
        with open("../reports/regime_summary.json", "r") as f:
            regime_data = json.load(f)
        print("Regime summary:")
        print(json.dumps(regime_data, indent=2))
    except:
        print("No regime summary found")
    
    # 8) Summary recommendations
    print("\n8) QUICK RECOMMENDATIONS")
    
    if "confidence" in t.columns:
        profitable_deciles = t.groupby("conf_decile")["ret"].mean()
        first_profitable = profitable_deciles[profitable_deciles > 0].index.min()
        if pd.notna(first_profitable):
            print(f"First profitable decile: {first_profitable}")
            print(f"Suggested min_confidence: {t[t['conf_decile'] == first_profitable]['confidence'].min():.3f}")
    
    buy_ret = t[t["side"] == "BUY"]["ret"].mean()
    sell_ret = t[t["side"] == "SELL"]["ret"].mean()
    print(f"BUY vs SELL returns: {buy_ret:.6f} vs {sell_ret:.6f}")
    
    if buy_ret < sell_ret:
        print("→ Consider long-only strategy")
    elif abs(buy_ret - sell_ret) < 0.001:
        print("→ Strategy appears market-neutral")
    
    print(f"Fee drag: {fee_bps:.2f} bps")
    if fee_bps > 20:
        print("→ High fee drag - consider reducing turnover")

if __name__ == "__main__":
    run_pnl_diagnostics()
