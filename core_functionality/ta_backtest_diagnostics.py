#!/usr/bin/env python3
"""
TA Backtest Diagnostics
========================

Comprehensive diagnostics and monitoring for TA-only backtests.
"""

import logging
import numpy as np
import pandas as pd
from typing import Dict, Any

from core_functionality.schema_utils import (
    sanitize_date_columns,
    ensure_symbol_date_cols,
)

logger = logging.getLogger(__name__)


class TABacktestDiagnostics:
    """Diagnostics and monitoring for TA-only backtests."""

    def __init__(self):
        self.logger = logging.getLogger(__name__)

    def _date_key(self, series: pd.Series, assume_local_tz: str = "Asia/Kolkata") -> pd.Series:
        """
        Return a UTC-naive, daily-normalized key for merging.
        - tz-aware -> convert to UTC -> strip tz -> normalize to midnight
        - tz-naive -> assume exchange local tz -> convert to UTC -> strip tz -> normalize
        """
        s = pd.to_datetime(series, errors="coerce")
        has_tz = getattr(s.dt, "tz", None) is not None

        if has_tz:
            s = s.dt.tz_convert("UTC").dt.tz_localize(None)
        else:
            # Treat naive timestamps as exchange local (NSE => IST)
            s = s.dt.tz_localize(assume_local_tz).dt.tz_convert("UTC").dt.tz_localize(None)

        return s.dt.normalize()

    def _prep_for_diag(
        self, df: pd.DataFrame, assume_local_tz: str = "Asia/Kolkata"
    ) -> pd.DataFrame:
        """
        Make diagnostics inputs schema- and tz-consistent:
        - ensure 'symbol','date' columns exist
        - create 'date_key' for joins (UTC-naive midnight)
        - cast symbol to str to avoid category/int surprises
        """
        out = df.copy()

        # rescue common cases if 'date' is index
        if "date" not in out.columns:
            if isinstance(out.index, pd.DatetimeIndex):
                out = out.reset_index().rename(columns={"index": "date"})
            elif "level_0" in out.columns:
                out = out.rename(columns={"level_0": "date"})
            else:
                # If no date column found, create one with NaT
                logger.warning("No 'date' column found in DataFrame, creating one with NaT")
                out["date"] = pd.NaT

        # rescue 'symbol' if it's an index level
        if "symbol" not in out.columns and isinstance(out.index, pd.MultiIndex):
            if "symbol" in out.index.names:
                out = out.reset_index(level="symbol")
            else:
                # If no symbol column found, create one with 'UNKNOWN'
                logger.warning("No 'symbol' column found in DataFrame, creating one with 'UNKNOWN'")
                out["symbol"] = "UNKNOWN"

        if "symbol" in out.columns:
            out["symbol"] = out["symbol"].astype(str)

        # Handle empty or all-NaT date columns
        if out["date"].isna().all():
            logger.warning("All dates are NaT, creating dummy date for diagnostics")
            out["date"] = pd.Timestamp("2024-01-01")

        out["date"] = pd.to_datetime(out["date"], errors="coerce")
        out["date_key"] = self._date_key(out["date"], assume_local_tz=assume_local_tz)
        return out

    def log_daily_exposure_sanity(self, portfolio: pd.DataFrame, df: pd.DataFrame) -> pd.DataFrame:
        """
        Log per-day exposure sanity checks.

        Args:
            portfolio: Portfolio weights DataFrame
            df: Main data DataFrame

        Returns:
            DataFrame with daily exposure metrics
        """
        logger.info("Logging daily exposure sanity...")

        # Use the new helper functions to prepare DataFrames for diagnostics
        portfolio = self._prep_for_diag(portfolio)
        df = self._prep_for_diag(df)

        # Ensure we keep using the same object we debug-print
        df = self._resolve_price_columns(df)

        # Sanity assert right before accessing close
        assert "close" in df.columns, f"close missing; columns={df.columns.tolist()[:20]}..."

        # Merge portfolio with data using date_key for timezone-safe joining
        portfolio_with_data = portfolio.merge(
            df[["symbol", "date_key", "close"]], on=["symbol", "date_key"], how="left"
        )

        # Calculate daily metrics
        daily_metrics = []

        for date_key in portfolio_with_data["date_key"].unique():
            date_mask = portfolio_with_data["date_key"] == date_key
            date_portfolio = portfolio_with_data[date_mask]

            # Calculate metrics
            k_final = len(date_portfolio[date_portfolio["weight"].abs() > 1e-6])
            sum_abs_w = date_portfolio["weight"].abs().sum()
            n_eff_day = self._calculate_n_eff_day(date_portfolio["weight"])

            # Calculate margin (simplified) - should be in 1-10 bps range
            median_margin_bps = 0.0
            if len(date_portfolio) > 0:
                # Calculate margin as signal strength, not weight magnitude
                # Use a more realistic margin calculation based on signal dispersion
                if "ta_composite" in date_portfolio.columns:
                    signal_std = date_portfolio["ta_composite"].std()
                    median_margin_bps = signal_std * 10000  # Convert to bps
                else:
                    median_margin_bps = 0.0

            scored_count = len(date_portfolio)

            daily_metrics.append(
                {
                    "date": date_key,
                    "k_final": k_final,
                    "sum_abs_w": sum_abs_w,
                    "n_eff_day": n_eff_day,
                    "median_margin_bps": median_margin_bps,
                    "scored_count": scored_count,
                }
            )

        daily_df = pd.DataFrame(daily_metrics)

        # Log summary statistics
        logger.info("Daily Exposure Sanity Summary:")
        if len(daily_df) == 0:
            logger.warning(
                "No daily metrics found - portfolio and data may not have matching dates"
            )
            logger.info(
                "Portfolio date range: %s to %s",
                portfolio["date_key"].min(),
                portfolio["date_key"].max(),
            )
            logger.info("Data date range: %s to %s", df["date_key"].min(), df["date_key"].max())
            logger.info("Portfolio unique dates: %d", portfolio["date_key"].nunique())
            logger.info("Data unique dates: %d", df["date_key"].nunique())
            return pd.DataFrame()  # Return empty DataFrame

        logger.info(f"Days with sum_abs_w > 0: {(daily_df['sum_abs_w'] > 0).sum()}/{len(daily_df)}")
        logger.info(f"Median K_final: {daily_df['k_final'].median():.1f}")
        logger.info(f"Median sum_abs_w: {daily_df['sum_abs_w'].median():.4f}")
        logger.info(f"Median n_eff_day: {daily_df['n_eff_day'].median():.1f}")
        logger.info(f"Median margin (bps): {daily_df['median_margin_bps'].median():.1f}")

        return daily_df

    def _calculate_n_eff_day(self, weights: pd.Series) -> float:
        """Calculate effective number of positions."""
        abs_weights = weights.abs()
        sum_abs = abs_weights.sum()
        if sum_abs == 0:
            return 0.0
        normalized = abs_weights / sum_abs
        return 1.0 / (normalized**2).sum()

    def _resolve_price_columns(self, df):
        """Resolve price columns for diagnostics."""
        if "close" in df.columns:
            return df
        elif "price" in df.columns:
            return df.rename(columns={"price": "close"})
        else:
            logger.warning("No price column found, using first numeric column")
            numeric_cols = df.select_dtypes(include=[np.number]).columns
            if len(numeric_cols) > 0:
                return df.rename(columns={numeric_cols[0]: "close"})
            else:
                raise ValueError("No numeric columns found for price data")

    def run_complete_diagnostics(self, portfolio: pd.DataFrame, df: pd.DataFrame) -> Dict[str, Any]:
        """
        Run complete diagnostics and fixes.

        Args:
            portfolio: Portfolio weights DataFrame
            df: Main data DataFrame

        Returns:
            Dictionary with diagnostic results
        """
        logger.info("Running complete TA backtest diagnostics...")

        results = {}

        try:
            # Check if portfolio is empty or has no data
            if portfolio is None or len(portfolio) == 0:
                logger.warning("Portfolio is empty, skipping diagnostics")
                results["daily_metrics"] = pd.DataFrame()
                results["final_portfolio"] = portfolio
                results["final_metrics"] = {
                    "exposure_active_pct": 0.0,
                    "median_k": 0.0,
                    "days_with_exposure": 0,
                    "total_days": 0,
                    "median_n_eff": 0.0,
                }
                return results

            # Step 1: Daily exposure sanity
            logger.info("=== DEBUG: Starting step 1 - log_daily_exposure_sanity ===")
            daily_metrics = self.log_daily_exposure_sanity(portfolio, df)
            results["daily_metrics"] = daily_metrics
            results["final_portfolio"] = portfolio

            # Create final_metrics from daily_metrics
            if len(daily_metrics) > 0:
                results["final_metrics"] = {
                    "exposure_active_pct": (daily_metrics["sum_abs_w"] > 0).mean() * 100,
                    "median_k": daily_metrics["k_final"].median(),
                    "days_with_exposure": (daily_metrics["sum_abs_w"] > 0).sum(),
                    "total_days": len(daily_metrics),
                    "median_n_eff": daily_metrics["n_eff_day"].median(),
                }
            else:
                results["final_metrics"] = {
                    "exposure_active_pct": 0.0,
                    "median_k": 0.0,
                    "days_with_exposure": 0,
                    "total_days": 0,
                    "median_n_eff": 0.0,
                }

            logger.info("Diagnostics completed successfully!")
            return results

        except Exception as e:
            logger.error(f"Diagnostics failed: {e}")
            logger.error(f"Portfolio shape: {portfolio.shape if portfolio is not None else 'None'}")
            logger.error(
                f"Portfolio columns: {portfolio.columns.tolist() if portfolio is not None else 'None'}"
            )
            results["error"] = str(e)
            results["final_portfolio"] = portfolio
            results["final_metrics"] = {
                "exposure_active_pct": 0.0,
                "median_k": 0.0,
                "days_with_exposure": 0,
                "total_days": 0,
                "median_n_eff": 0.0,
            }
            return results


if __name__ == "__main__":
    # Test the diagnostics
    diagnostics = TABacktestDiagnostics()
    print("TABacktestDiagnostics created successfully!")
