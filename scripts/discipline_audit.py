#!/usr/bin/env python3
"""
Discipline Audit Script
=======================

Implements the four invariants to detect analytics drift:
1. Object identity (EB vs returns path)
2. Coverage sanity (nonzero weight days)
3. IC alignment (IC on traded signal)
4. Win-rate definition consistency
"""

import sys
import logging
import pandas as pd
import numpy as np
from pathlib import Path
from datetime import datetime, timezone
from typing import Dict, Any, Tuple

# Add project root to path
sys.path.append(str(Path(__file__).parent.parent))

from core_functionality.backtest_config import BacktestConfigManager
from core_functionality.ta_only_backtest import create_ta_backtest

# Setup logging
logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


def audit_object_identity(portfolio_df: pd.DataFrame, returns_series: pd.Series) -> Dict[str, Any]:
    """
    Invariant 1: Object Identity
    Verify EB and returns are computed on the same weight path.
    """
    logger.info("=== AUDIT 1: Object Identity ===")

    # Get non-zero weight days from portfolio
    nonzero_days = portfolio_df[portfolio_df["weight"] != 0]["date"].nunique()
    total_days = portfolio_df["date"].nunique()

    # Get returns days
    returns_days = len(returns_series.dropna())

    # Check consistency
    identity_check = {
        "portfolio_nonzero_days": nonzero_days,
        "portfolio_total_days": total_days,
        "returns_days": returns_days,
        "coverage_pct": (nonzero_days / total_days * 100) if total_days > 0 else 0,
        "days_match": nonzero_days == returns_days,
        "pass": nonzero_days == returns_days and nonzero_days > 0,
    }

    logger.info(f"Portfolio nonzero days: {nonzero_days}")
    logger.info(f"Portfolio total days: {total_days}")
    logger.info(f"Returns days: {returns_days}")
    logger.info(f"Coverage: {identity_check['coverage_pct']:.1f}%")
    logger.info(f"Days match: {identity_check['days_match']}")
    logger.info(f"PASS: {identity_check['pass']}")

    return identity_check


def audit_coverage_sanity(portfolio_df: pd.DataFrame) -> Dict[str, Any]:
    """
    Invariant 2: Coverage Sanity
    Verify nonzero_weight_days ≥ 90% of trading days.
    """
    logger.info("=== AUDIT 2: Coverage Sanity ===")

    # Calculate daily coverage
    daily_coverage = portfolio_df.groupby("date").apply(lambda x: (x["weight"] != 0).sum() > 0)

    nonzero_weight_days = daily_coverage.sum()
    total_trading_days = len(daily_coverage)
    coverage_pct = (nonzero_weight_days / total_trading_days * 100) if total_trading_days > 0 else 0

    # Check if EB is NaN but we have returns
    effective_breadth = portfolio_df.groupby("date").apply(
        lambda x: 1 / (x["weight"] ** 2).sum() if (x["weight"] ** 2).sum() > 0 else np.nan
    )

    eb_nan_days = effective_breadth.isna().sum()

    coverage_check = {
        "nonzero_weight_days": nonzero_weight_days,
        "total_trading_days": total_trading_days,
        "coverage_pct": coverage_pct,
        "eb_nan_days": eb_nan_days,
        "pass": coverage_pct >= 90.0,
    }

    logger.info(f"Nonzero weight days: {nonzero_weight_days}/{total_trading_days}")
    logger.info(f"Coverage: {coverage_pct:.1f}%")
    logger.info(f"EB NaN days: {eb_nan_days}")
    logger.info(f"PASS: {coverage_check['pass']}")

    return coverage_check


def audit_ic_alignment(portfolio_df: pd.DataFrame, df_features: pd.DataFrame) -> Dict[str, Any]:
    """
    Invariant 3: IC Alignment
    Compute IC on the traded signal (after transforms).
    """
    logger.info("=== AUDIT 3: IC Alignment ===")

    # Get the traded signal (ta_composite after all transforms)
    if "ta_composite" not in portfolio_df.columns:
        logger.warning("No ta_composite column found in portfolio")
        return {"pass": False, "error": "Missing ta_composite column"}

    # Calculate IC on traded signal
    ic_data = portfolio_df[["symbol", "date", "ta_composite", "ret_fwd"]].dropna()

    if len(ic_data) == 0:
        logger.warning("No valid IC data after dropping NaN")
        return {"pass": False, "error": "No valid IC data"}

    # Calculate IC
    ic_values = []
    for date in ic_data["date"].unique():
        date_data = ic_data[ic_data["date"] == date]
        if len(date_data) >= 2:  # Need at least 2 observations
            ic = date_data["ta_composite"].corr(date_data["ret_fwd"])
            if not np.isnan(ic):
                ic_values.append(ic)

    if len(ic_values) == 0:
        logger.warning("No valid IC calculations")
        return {"pass": False, "error": "No valid IC calculations"}

    mean_ic = np.mean(ic_values)
    ic_std = np.std(ic_values)
    ic_observations = len(ic_values)

    ic_check = {
        "mean_ic": mean_ic,
        "ic_std": ic_std,
        "ic_observations": ic_observations,
        "pass": not np.isnan(mean_ic),
    }

    logger.info(f"Mean IC: {mean_ic:.4f}")
    logger.info(f"IC std: {ic_std:.4f}")
    logger.info(f"IC observations: {ic_observations}")
    logger.info(f"PASS: {ic_check['pass']}")

    return ic_check


def audit_winrate_definition(
    portfolio_df: pd.DataFrame, returns_series: pd.Series
) -> Dict[str, Any]:
    """
    Invariant 4: Win-rate Definition Consistency
    Log both day-level and name-day win rates.
    """
    logger.info("=== AUDIT 4: Win-rate Definition ===")

    # Day-level win rate (portfolio returns)
    day_returns = returns_series.dropna()
    day_wins = (day_returns > 0).sum()
    day_total = len(day_returns)
    day_winrate = (day_wins / day_total * 100) if day_total > 0 else 0

    # Name-day win rate (individual position returns)
    name_day_returns = portfolio_df[portfolio_df["weight"] != 0].copy()
    if "ret_fwd" in name_day_returns.columns:
        name_day_returns["position_return"] = (
            name_day_returns["weight"] * name_day_returns["ret_fwd"]
        )
        name_day_wins = (name_day_returns["position_return"] > 0).sum()
        name_day_total = len(name_day_returns)
        name_day_winrate = (name_day_wins / name_day_total * 100) if name_day_total > 0 else 0
    else:
        name_day_wins = 0
        name_day_total = 0
        name_day_winrate = 0

    winrate_check = {
        "day_winrate": day_winrate,
        "day_wins": day_wins,
        "day_total": day_total,
        "name_day_winrate": name_day_winrate,
        "name_day_wins": name_day_wins,
        "name_day_total": name_day_total,
        "pass": True,  # Always pass if we can calculate both
    }

    logger.info(f"Day-level win rate: {day_winrate:.1f}% ({day_wins}/{day_total})")
    logger.info(f"Name-day win rate: {name_day_winrate:.1f}% ({name_day_wins}/{name_day_total})")
    logger.info(f"PASS: {winrate_check['pass']}")

    return winrate_check


def run_discipline_audit(
    quarter_name: str, start_date_str: str, end_date_str: str
) -> Dict[str, Any]:
    """Run complete discipline audit for a quarter."""
    logger.info(f"Running discipline audit for {quarter_name}...")

    try:
        # Load configuration and run backtest
        config_manager = BacktestConfigManager()
        config = config_manager.get_config("debug_baseline")
        symbols = config.get_symbols()

        from datetime import datetime

        start_date = datetime.fromisoformat(start_date_str)
        end_date = datetime.fromisoformat(end_date_str)

        # Create and run backtest
        ta_system = create_ta_backtest(
            symbols,
            start_date,
            end_date,
            max_positions=5,
            max_weight=0.2,
            ensure_historical_data=config.dates.ensure_historical_data,
        )

        # Disable cache
        if hasattr(ta_system, "data_pipeline") and hasattr(ta_system.data_pipeline, "config"):
            ta_system.data_pipeline.config.cache_enabled = False

        # Run backtest
        results = ta_system.run_ta_backtest()

        # Extract data for audit
        portfolio_df = results.get("portfolio", pd.DataFrame())
        df_features = results.get("df", pd.DataFrame())

        if portfolio_df.empty:
            logger.error("Empty portfolio DataFrame")
            return {"pass": False, "error": "Empty portfolio"}

        # Calculate returns for audit
        if "ret_fwd" in portfolio_df.columns and "weight" in portfolio_df.columns:
            daily_returns = portfolio_df.groupby("date").apply(
                lambda x: (x["weight"] * x["ret_fwd"]).sum()
            )
        else:
            logger.error("Missing ret_fwd or weight columns")
            return {"pass": False, "error": "Missing required columns"}

        # Run all audits
        audit_results = {
            "quarter": quarter_name,
            "object_identity": audit_object_identity(portfolio_df, daily_returns),
            "coverage_sanity": audit_coverage_sanity(portfolio_df),
            "ic_alignment": audit_ic_alignment(portfolio_df, df_features),
            "winrate_definition": audit_winrate_definition(portfolio_df, daily_returns),
        }

        # Overall pass/fail
        audit_results["overall_pass"] = all(
            audit_results[key].get("pass", False)
            for key in ["object_identity", "coverage_sanity", "ic_alignment", "winrate_definition"]
        )

        logger.info(f"=== AUDIT SUMMARY FOR {quarter_name} ===")
        logger.info(f"Overall PASS: {audit_results['overall_pass']}")

        return audit_results

    except Exception as e:
        logger.error(f"Audit failed for {quarter_name}: {e}")
        return {"pass": False, "error": str(e)}


def main():
    """Run discipline audit for all quarters."""
    logger.info("Starting Discipline Audit...")

    # Define quarters
    quarters = [
        ("Q1 2024 (Jan-Mar)", "2024-01-01T00:00:00+00:00", "2024-03-31T23:59:59+00:00"),
        ("Q2 2024 (Apr-Jun)", "2024-04-01T00:00:00+00:00", "2024-06-30T23:59:59+00:00"),
        ("Q3 2024 (Jul-Sep)", "2024-07-01T00:00:00+00:00", "2024-09-30T23:59:59+00:00"),
        ("Q4 2024 (Oct-Dec)", "2024-10-01T00:00:00+00:00", "2024-12-31T23:59:59+00:00"),
    ]

    all_results = []

    for quarter_name, start_date, end_date in quarters:
        logger.info(f"\n{'=' * 60}")
        logger.info(f"AUDITING {quarter_name}")
        logger.info(f"{'=' * 60}")

        result = run_discipline_audit(quarter_name, start_date, end_date)
        all_results.append(result)

        logger.info(f"\n{quarter_name} audit completed")
        logger.info("-" * 60)

    # Summary
    logger.info("\n" + "=" * 80)
    logger.info("DISCIPLINE AUDIT SUMMARY")
    logger.info("=" * 80)

    for result in all_results:
        quarter = result.get("quarter", "Unknown")
        overall_pass = result.get("overall_pass", False)
        logger.info(f"{quarter}: {'PASS' if overall_pass else 'FAIL'}")

        if not overall_pass:
            for audit_name, audit_result in result.items():
                if isinstance(audit_result, dict) and not audit_result.get("pass", True):
                    logger.info(f"  - {audit_name}: FAIL")

    logger.info("\nDiscipline audit completed!")


if __name__ == "__main__":
    main()
