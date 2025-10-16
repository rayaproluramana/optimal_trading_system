from __future__ import annotations
from pathlib import Path
import json
import pandas as pd
import numpy as np

def main():
    eq = pd.read_parquet("../reports/equity_curve.parquet")
    t = pd.read_parquet("../reports/trades.parquet")
    print("Equity curve rows:", len(eq))
    print(eq.head(), "\n", eq.tail(), "\n")
    if len(eq) > 1:
        print("Equity Δ:", float(eq.iloc[-1, 0] - eq.iloc[0, 0]))

    print("\nTrades schema:", t.columns.tolist())
    print(t.head(5))

    # qty sanity
    if "qty" in t.columns:
        print("Zero qty trades:", int((t["qty"] <= 0).sum()))
    if "price" in t.columns:
        print("Zero/NaN prices:", int((t["price"] <= 0).sum() + t["price"].isna().sum()))

    # Date coverage & price join hint
    if Path("../reports/pnl_debug_hints.json").exists():
        print("\nHints:", json.loads(Path("../reports/pnl_debug_hints.json").read_text()))

    # Daily trade cashflow summary (should not be all zeros)
    if {"exec_dt", "qty", "price", "side"}.issubset(t.columns):
        cf = t.assign(
            signed_qty=t["qty"] * np.where(t["side"].str.upper()=="BUY", 1, -1),
            cash_flow=lambda d: -(d["price"] * d["signed_qty"]) - d.get("fees", 0.0),
            exec_dt=pd.to_datetime(t["exec_dt"]).dt.tz_localize(None),
        ).groupby("exec_dt")["cash_flow"].sum()
        print("\nCash flow non-zero days:", int((cf != 0).sum()), " / ", len(cf))

if __name__ == "__main__":
    main()


















