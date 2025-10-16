# scripts/subset_universe_debug.py
from __future__ import annotations
import argparse
from pathlib import Path
import pandas as pd

RPT = Path("reports"); RPT.mkdir(parents=True, exist_ok=True)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--symbols", type=str, required=True, help="Comma-separated symbols, e.g., SBIN,INFY")
    ap.add_argument("--start", type=str, default="")
    ap.add_argument("--end", type=str, default="")
    args = ap.parse_args()
    syms = [s.strip() for s in args.symbols.split(",") if s.strip()]

    prices_cand = [RPT/"prices.parquet", Path("data")/"prices.parquet", Path("data")/"prices"/"prices.parquet"]
    for p in prices_cand:
        if p.exists():
            prices = pd.read_parquet(p)
            break
    else:
        raise FileNotFoundError("prices parquet not found; expected long table ['date','symbol','adj_close']")

    trades_path = RPT/"trades.parquet"
    if not trades_path.exists():
        raise FileNotFoundError("reports/trades.parquet not found (run your ML backtest first)")

    prices["date"] = pd.to_datetime(prices["date"])
    trades = pd.read_parquet(trades_path)
    trades["exec_dt"] = pd.to_datetime(trades["exec_dt"])
    trades["date"] = pd.to_datetime(trades.get("date", trades["exec_dt"]))

    # subset
    p = prices[prices["symbol"].isin(syms)].copy()
    t = trades[trades["symbol"].isin(syms)].copy()
    if args.start: 
        start = pd.to_datetime(args.start)
        p = p[p["date"] >= start]; t = t[t["date"] >= start]
    if args.end:   
        end = pd.to_datetime(args.end)
        p = p[p["date"] <= end]; t = t[t["date"] <= end]

    # join for manual review (nearest previous price) using PIT utility
    from core_functionality.pit_join_utility import perform_pit_join
    j = perform_pit_join(
        left_df=t.sort_values("date"),
        right_df=p.sort_values("date")[["date","symbol","adj_close"]],
        left_time_col="date",
        right_time_col="date",
        embargo_days=0,
        left_on="symbol",
        right_on="symbol",
        allow_exact_matches=False
    )
    outdir = RPT/"debug"; outdir.mkdir(parents=True, exist_ok=True)
    j.sort_values(["symbol","date"]).to_csv(outdir/"trades_with_prices.csv", index=False)
    print("[OK] wrote reports/debug/trades_with_prices.csv")

if __name__ == "__main__":
    main()


















