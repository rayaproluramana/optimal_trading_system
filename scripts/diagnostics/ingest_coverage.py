#!/usr/bin/env python3
import sys, pandas as pd, numpy as np


def main():
    if len(sys.argv) < 2:
        print("Usage: ingest_coverage.py <input.{csv|parquet}>")
        sys.exit(2)
    path = sys.argv[1]
    if path.endswith(".parquet"):
        df = pd.read_parquet(path)
    else:
        df = pd.read_csv(path)

    # Ensure date is datetime for grouping
    if "date" in df.columns and not pd.api.types.is_datetime64_any_dtype(df["date"]):
        df["date"] = pd.to_datetime(df["date"], errors="coerce")

    by_day = df.groupby("date").agg(
        n_syms=("symbol", "nunique"),
        miss_close=("close", lambda s: float(s.isna().mean())),
        miss_vol=("volume", lambda s: float(s.isna().mean())),
    )
    print(by_day.tail(20).to_string())
    print()
    print("Overall coverage close:", 1.0 - float(df["close"].isna().mean()))
    dups = int(df.duplicated(["symbol", "date"]).sum())
    print("Dup (symbol,date):", dups)


if __name__ == "__main__":
    main()
