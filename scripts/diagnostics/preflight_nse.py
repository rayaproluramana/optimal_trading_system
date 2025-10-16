#!/usr/bin/env python3
"""
NSE Data Preflight Checks
========================
Validate data quality before running backtests to fail fast on bad data.
"""

import sys
import pandas as pd
from pathlib import Path
from datetime import datetime, timedelta


def preflight_nse_data(data_path: str) -> dict:
    """
    Run preflight checks on NSE data.

    Args:
        data_path: Path to parquet data file

    Returns:
        Dict with check results
    """
    results = {"ok": True, "checks": [], "warnings": []}

    try:
        # Load data
        df = pd.read_parquet(data_path)
        results["checks"].append(f"Loaded {len(df)} rows from {data_path}")

        # Check 1: Required columns
        required_cols = ["symbol", "date", "open", "high", "low", "close", "volume"]
        missing_cols = [col for col in required_cols if col not in df.columns]
        if missing_cols:
            results["ok"] = False
            results["checks"].append(f"FAIL: Missing required columns: {missing_cols}")
        else:
            results["checks"].append("PASS: All required columns present")

        # Check 2: Date integrity
        if "date" in df.columns:
            df["date"] = pd.to_datetime(df["date"])
            date_range = f"{df['date'].min().date()} to {df['date'].max().date()}"
            results["checks"].append(f"Date range: {date_range}")

            # Check for future dates
            today = datetime.now().date()
            future_dates = df[df["date"].dt.date > today]
            if not future_dates.empty:
                results["warnings"].append(f"WARN: {len(future_dates)} rows with future dates")

        # Check 3: As-of integrity (if column exists)
        if "asof" in df.columns:
            df["asof"] = pd.to_datetime(df["asof"])
            asof_after_date = df[df["asof"] > df["date"]]
            if not asof_after_date.empty:
                results["ok"] = False
                results["checks"].append(f"FAIL: {len(asof_after_date)} rows with asof after date")
            else:
                results["checks"].append("PASS: As-of dates are valid")

        # Check 4: Spread coverage
        if "spread_bps" in df.columns:
            spread_coverage = df["spread_bps"].notna().mean()
            if spread_coverage < 0.95:
                results["ok"] = False
                results["checks"].append(f"FAIL: Spread coverage too low: {spread_coverage:.1%}")
            else:
                results["checks"].append(f"PASS: Spread coverage: {spread_coverage:.1%}")

        # Check 5: Price integrity
        if all(col in df.columns for col in ["open", "high", "low", "close"]):
            invalid_prices = df[
                (df["high"] < df["low"])
                | (df["high"] < df["open"])
                | (df["high"] < df["close"])
                | (df["low"] > df["open"])
                | (df["low"] > df["close"])
            ]
            if not invalid_prices.empty:
                results["ok"] = False
                results["checks"].append(
                    f"FAIL: {len(invalid_prices)} rows with invalid OHLC prices"
                )
            else:
                results["checks"].append("PASS: OHLC price integrity valid")

        # Check 6: Volume integrity
        if "volume" in df.columns:
            negative_volume = df[df["volume"] < 0]
            if not negative_volume.empty:
                results["warnings"].append(
                    f"WARN: {len(negative_volume)} rows with negative volume"
                )
            else:
                results["checks"].append("PASS: Volume data valid")

        # Check 7: Forward returns (if exists)
        if "forward_return" in df.columns:
            fwd_ret_coverage = df["forward_return"].notna().mean()
            results["checks"].append(f"Forward return coverage: {fwd_ret_coverage:.1%}")

            # Check for extreme returns
            extreme_returns = df[abs(df["forward_return"]) > 0.5]  # >50% daily return
            if not extreme_returns.empty:
                results["warnings"].append(f"WARN: {len(extreme_returns)} extreme returns (>50%)")

        # Check 8: Symbol coverage
        if "symbol" in df.columns:
            n_symbols = df["symbol"].nunique()
            results["checks"].append(f"Symbols: {n_symbols}")

            # Check for missing symbols
            missing_symbols = df["symbol"].isna().sum()
            if missing_symbols > 0:
                results["warnings"].append(f"WARN: {missing_symbols} rows with missing symbols")

        # Check 9: Recent data freshness
        if "date" in df.columns:
            latest_date = df["date"].max().date()
            days_old = (datetime.now().date() - latest_date).days
            if days_old > 7:
                results["warnings"].append(f"WARN: Data is {days_old} days old")
            else:
                results["checks"].append(f"PASS: Data is fresh ({days_old} days old)")

    except Exception as e:
        results["ok"] = False
        results["checks"].append(f"FAIL: Error loading data: {e}")

    return results


def main():
    """Main function for command-line usage."""
    if len(sys.argv) < 2:
        print("Usage: python scripts/diagnostics/preflight_nse.py <data.parquet>")
        sys.exit(1)

    data_path = sys.argv[1]
    if not Path(data_path).exists():
        print(f"Error: Data file not found: {data_path}")
        sys.exit(1)

    # Run preflight checks
    results = preflight_nse_data(data_path)

    # Print results
    print("NSE Data Preflight Check")
    print("=" * 30)

    for check in results["checks"]:
        print(check)

    for warning in results["warnings"]:
        print(warning)

    print("\n" + "=" * 30)
    if results["ok"]:
        print("PASS: PREFLIGHT OK - Data ready for backtesting")
        sys.exit(0)
    else:
        print("FAIL: PREFLIGHT FAILED - Fix data issues before backtesting")
        sys.exit(1)


if __name__ == "__main__":
    main()
