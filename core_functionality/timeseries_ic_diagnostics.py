#!/usr/bin/env python3
"""
Time-Series IC Diagnostics
=========================

Adds time-series IC diagnostics to reconcile IC vs performance mismatch.
For TA sleeves that are more time-series/trend than cross-sectional rank.

Implements:
1. Time-series IC per symbol: corr(signal_t, ret_{t+1}) within each name
2. Hit-rate on signed positions
3. Selection IC (on the traded subset)
4. Decile spread on the scored universe
"""

import logging
import pandas as pd
import numpy as np
from typing import Dict, List, Optional, Any, Tuple
from scipy import stats
import warnings
from core_functionality.schema_utils import with_symbol_date_columns

warnings.filterwarnings("ignore")

logger = logging.getLogger(__name__)


class TimeSeriesICDiagnostics:
    """
    Time-series IC diagnostics for TA sleeves.

    Addresses the mismatch between cross-sectional IC and performance
    by focusing on time-series patterns rather than cross-sectional ranking.
    """

    def __init__(self):
        """Initialize time-series IC diagnostics system."""
        logger.info("TimeSeriesICDiagnostics initialized")

    def calculate_timeseries_ic_per_symbol(
        self, signals: pd.DataFrame, returns: pd.DataFrame
    ) -> Dict[str, Any]:
        """
        Calculate time-series IC per symbol: corr(signal_t, ret_{t+1}) within each name.
        Falls back to pooled TS-IC with name fixed-effects for short horizons.

        Args:
            signals: DataFrame with columns ['symbol', 'date', 'signal_name', 'score']
            returns: DataFrame with columns ['symbol', 'date', 'ret_fwd']

        Returns:
            Dictionary with time-series IC results
        """
        logger.info("Calculating time-series IC per symbol...")

        # Merge signals with forward returns
        merged = signals.merge(returns, on=["symbol", "date"], how="inner")

        if merged.empty:
            logger.warning("No overlapping data for time-series IC calculation")
            return {"error": "No overlapping data"}

        # Check if we have sufficient data for per-symbol analysis
        min_obs_per_symbol = 60
        symbols_with_sufficient_data = []

        for symbol in merged["symbol"].unique():
            symbol_data = merged[merged["symbol"] == symbol]
            if len(symbol_data) >= min_obs_per_symbol:
                symbols_with_sufficient_data.append(symbol)

        if len(symbols_with_sufficient_data) == 0:
            logger.info(
                f"No symbols with ≥{min_obs_per_symbol} observations. Using pooled TS-IC with fixed-effects."
            )
            return self._calculate_pooled_timeseries_ic(merged)

        # Calculate IC per symbol for symbols with sufficient data
        symbol_ics = {}
        signal_cols = [col for col in signals.columns if col not in ["symbol", "date"]]

        for signal in signal_cols:
            if signal in merged.columns:
                symbol_ic_data = []

                for symbol in symbols_with_sufficient_data:
                    symbol_data = merged[merged["symbol"] == symbol].copy()

                    # Calculate correlation within this symbol
                    ic = symbol_data[signal].corr(symbol_data["ret_fwd"], method="pearson")
                    if not pd.isna(ic):
                        symbol_ic_data.append(
                            {"symbol": symbol, "ic": ic, "observations": len(symbol_data)}
                        )

                if symbol_ic_data:
                    symbol_ic_df = pd.DataFrame(symbol_ic_data)
                    symbol_ics[signal] = {
                        "mean_ic": symbol_ic_df["ic"].mean(),
                        "median_ic": symbol_ic_df["ic"].median(),
                        "std_ic": symbol_ic_df["ic"].std(),
                        "positive_ic_pct": (symbol_ic_df["ic"] > 0).mean() * 100,
                        "symbol_count": len(symbol_ic_df),
                        "symbol_details": symbol_ic_df,
                        "method": "per_symbol",
                    }

        logger.info(
            f"Time-series IC calculated for {len(symbol_ics)} signals using per-symbol method"
        )
        return symbol_ics

    def _calculate_pooled_timeseries_ic(self, merged: pd.DataFrame) -> Dict[str, Any]:
        """
        Calculate pooled time-series IC with name fixed-effects for short horizons.

        Args:
            merged: DataFrame with columns ['symbol', 'date', 'signal_name', 'score', 'ret_fwd']

        Returns:
            Dictionary with pooled time-series IC results
        """
        logger.info("Calculating pooled time-series IC with name fixed-effects...")

        # Ensure we have the required columns
        required_cols = ["symbol", "date", "signal_name", "score", "ret_fwd"]
        if not all(col in merged.columns for col in required_cols):
            logger.warning(
                f"Missing required columns for pooled TS-IC. Available: {merged.columns.tolist()}"
            )
            return {"error": "Missing required columns"}

        df = merged[required_cols].copy()

        # Calculate de-meaned scores and returns within each symbol
        df["score_dm"] = df.groupby("symbol")["score"].transform(lambda s: s - s.mean())
        df["ret_dm"] = df.groupby("symbol")["ret_fwd"].transform(lambda s: s - s.mean())

        # Calculate daily IC by de-meaned correlation within each signal
        daily_ic_data = []

        for signal_name in df["signal_name"].unique():
            signal_data = df[df["signal_name"] == signal_name].copy()

            if len(signal_data) > 10:  # Need sufficient data
                # Calculate Spearman correlation on de-meaned data
                ic = signal_data["score_dm"].corr(signal_data["ret_dm"], method="spearman")

                if not pd.isna(ic):
                    daily_ic_data.append(
                        {
                            "signal_name": signal_name,
                            "ic": ic,
                            "observations": len(signal_data),
                            "symbols": signal_data["symbol"].nunique(),
                        }
                    )

        if daily_ic_data:
            ic_df = pd.DataFrame(daily_ic_data)
            pooled_ts_ic = {
                "mean_ic": ic_df["ic"].mean(),
                "median_ic": ic_df["ic"].median(),
                "std_ic": ic_df["ic"].std(),
                "positive_ic_pct": (ic_df["ic"] > 0).mean() * 100,
                "signal_count": len(ic_df),
                "method": "pooled_fixed_effects",
                "signal_details": ic_df,
            }

            logger.info(f"Pooled TS-IC calculated for {len(ic_df)} signals")
            return pooled_ts_ic
        else:
            logger.warning("No valid pooled TS-IC calculations")
            return {"error": "No valid calculations"}

    def calculate_hit_rate_on_signed_positions(
        self, signals: pd.DataFrame, returns: pd.DataFrame
    ) -> Dict[str, Any]:
        """
        Calculate hit-rate on signed positions.

        Args:
            signals: DataFrame with columns ['symbol', 'date', 'signal_name', 'score']
            returns: DataFrame with columns ['symbol', 'date', 'ret_fwd']

        Returns:
            Dictionary with hit-rate results
        """
        logger.info("Calculating hit-rate on signed positions...")

        # Merge signals with forward returns
        merged = signals.merge(returns, on=["symbol", "date"], how="inner")

        if merged.empty:
            logger.warning("No overlapping data for hit-rate calculation")
            return {"error": "No overlapping data"}

        hit_rate_results = {}
        signal_cols = [col for col in signals.columns if col not in ["symbol", "date"]]

        for signal in signal_cols:
            if signal in merged.columns:
                # Create signed positions based on signal direction
                merged["position"] = np.sign(merged[signal])

                # Calculate hit rate: correct direction prediction
                merged["hit"] = (merged["position"] * merged["ret_fwd"]) > 0

                hit_rate = merged["hit"].mean() * 100

                # Calculate hit rate by position type
                long_hits = (
                    merged[merged["position"] > 0]["hit"].mean() * 100
                    if (merged["position"] > 0).any()
                    else 0
                )
                short_hits = (
                    merged[merged["position"] < 0]["hit"].mean() * 100
                    if (merged["position"] < 0).any()
                    else 0
                )

                hit_rate_results[signal] = {
                    "overall_hit_rate": hit_rate,
                    "long_hit_rate": long_hits,
                    "short_hit_rate": short_hits,
                    "total_positions": len(merged),
                    "long_positions": (merged["position"] > 0).sum(),
                    "short_positions": (merged["position"] < 0).sum(),
                    "neutral_positions": (merged["position"] == 0).sum(),
                }

        logger.info(f"Hit-rate calculated for {len(hit_rate_results)} signals")
        return hit_rate_results

    def calculate_selection_ic(
        self, signals: pd.DataFrame, returns: pd.DataFrame, top_k: int = 5
    ) -> Dict[str, Any]:
        """
        Calculate selection IC on the traded subset.

        Args:
            signals: DataFrame with columns ['symbol', 'date', 'signal_name', 'score']
            returns: DataFrame with columns ['symbol', 'date', 'ret_fwd']
            top_k: Number of top positions to consider

        Returns:
            Dictionary with selection IC results
        """
        logger.info("Calculating selection IC on traded subset...")

        # Merge signals with forward returns
        merged = signals.merge(returns, on=["symbol", "date"], how="inner")

        if merged.empty:
            logger.warning("No overlapping data for selection IC calculation")
            return {"error": "No overlapping data"}

        selection_ic_results = {}
        signal_cols = [col for col in signals.columns if col not in ["symbol", "date"]]

        for signal in signal_cols:
            if signal in merged.columns:
                daily_selection_ic = []

                for date in merged["date"].unique():
                    date_data = merged[merged["date"] == date].copy()

                    if len(date_data) >= top_k:
                        # Select top K positions
                        top_positions = date_data.nlargest(top_k, signal)

                        # Calculate IC for selected positions
                        if len(top_positions) > 1:
                            ic = top_positions[signal].corr(
                                top_positions["ret_fwd"], method="spearman"
                            )
                            if not pd.isna(ic):
                                daily_selection_ic.append(ic)

                if daily_selection_ic:
                    selection_ic_results[signal] = {
                        "mean_selection_ic": np.mean(daily_selection_ic),
                        "median_selection_ic": np.median(daily_selection_ic),
                        "std_selection_ic": np.std(daily_selection_ic),
                        "positive_ic_days": sum(1 for ic in daily_selection_ic if ic > 0),
                        "total_days": len(daily_selection_ic),
                        "daily_ics": daily_selection_ic,
                    }

        logger.info(f"Selection IC calculated for {len(selection_ic_results)} signals")
        return selection_ic_results

    def calculate_decile_spread_on_scored_universe(
        self, signals: pd.DataFrame, returns: pd.DataFrame
    ) -> Dict[str, Any]:
        """
        Calculate decile spread on the scored universe (not just winners).

        Args:
            signals: DataFrame with columns ['symbol', 'date', 'signal_name', 'score']
            returns: DataFrame with columns ['symbol', 'date', 'ret_fwd']

        Returns:
            Dictionary with decile spread results
        """
        logger.info("Calculating decile spread on scored universe...")

        # Merge signals with forward returns
        merged = signals.merge(returns, on=["symbol", "date"], how="inner")

        if merged.empty:
            logger.warning("No overlapping data for decile spread calculation")
            return {"error": "No overlapping data"}

        decile_spread_results = {}
        signal_cols = [col for col in signals.columns if col not in ["symbol", "date"]]

        for signal in signal_cols:
            if signal in merged.columns:
                daily_spreads = []

                for date in merged["date"].unique():
                    date_data = merged[merged["date"] == date].copy()

                    if len(date_data) >= 20:  # Need sufficient data for deciles
                        # Calculate deciles
                        date_data["decile"] = pd.qcut(
                            date_data[signal], q=10, labels=False, duplicates="drop"
                        )

                        # Calculate returns by decile
                        decile_returns = date_data.groupby("decile")["ret_fwd"].mean()

                        if len(decile_returns) >= 2:
                            # Calculate spread between top and bottom deciles
                            spread = decile_returns.max() - decile_returns.min()
                            daily_spreads.append(spread)

                if daily_spreads:
                    decile_spread_results[signal] = {
                        "mean_spread": np.mean(daily_spreads),
                        "median_spread": np.median(daily_spreads),
                        "std_spread": np.std(daily_spreads),
                        "positive_spread_days": sum(1 for spread in daily_spreads if spread > 0),
                        "total_days": len(daily_spreads),
                        "daily_spreads": daily_spreads,
                    }

        logger.info(f"Decile spread calculated for {len(decile_spread_results)} signals")
        return decile_spread_results

    @with_symbol_date_columns
    def run_complete_timeseries_diagnostics(
        self, signals: pd.DataFrame, returns: pd.DataFrame
    ) -> Dict[str, Any]:
        """
        Run complete time-series IC diagnostics.

        Args:
            signals: DataFrame with columns ['symbol', 'date', 'signal_name', 'score']
            returns: DataFrame with columns ['symbol', 'date', 'ret_fwd']

        Returns:
            Dictionary with all time-series diagnostics
        """
        logger.info("Running complete time-series IC diagnostics...")

        # Two-line normalize guard at actual entrypoint
        from core_functionality.schema_utils import ensure_symbol_date_cols, to_utc_date
        signals = ensure_symbol_date_cols(signals); signals["date"] = to_utc_date(signals["date"])
        returns = ensure_symbol_date_cols(returns); returns["date"] = to_utc_date(returns["date"])

        results = {}

        try:
            # 1. Time-series IC per symbol
            results["timeseries_ic"] = self.calculate_timeseries_ic_per_symbol(signals, returns)

            # 2. Hit-rate on signed positions
            results["hit_rate"] = self.calculate_hit_rate_on_signed_positions(signals, returns)

            # 3. Selection IC
            results["selection_ic"] = self.calculate_selection_ic(signals, returns)

            # 4. Decile spread
            results["decile_spread"] = self.calculate_decile_spread_on_scored_universe(
                signals, returns
            )

            # 5. Summary metrics
            summary = self._create_summary_metrics(results)
            results["summary"] = summary

            logger.info("Complete time-series diagnostics finished")
            return results

        except Exception as e:
            logger.error(f"Time-series diagnostics failed: {e}")
            return {"error": str(e)}

    def _create_summary_metrics(self, results: Dict[str, Any]) -> Dict[str, Any]:
        """Create summary metrics from all diagnostic results."""
        summary = {}

        # Extract key metrics
        if "timeseries_ic" in results and "error" not in results["timeseries_ic"]:
            signal_ics = results["timeseries_ic"]
            if signal_ics:
                # Handle both per-symbol and pooled TS-IC results
                if "method" in signal_ics and signal_ics["method"] == "pooled_fixed_effects":
                    # Pooled TS-IC results
                    summary["best_timeseries_signal"] = "pooled_ts_ic"
                    summary["best_timeseries_ic"] = signal_ics["mean_ic"]
                    summary["timeseries_method"] = "pooled_fixed_effects"
                    summary["signal_count"] = signal_ics["signal_count"]
                else:
                    # Per-symbol TS-IC results
                    if isinstance(signal_ics, dict) and any(
                        isinstance(v, dict) and "mean_ic" in v for v in signal_ics.values()
                    ):
                        best_signal = max(signal_ics.keys(), key=lambda x: signal_ics[x]["mean_ic"])
                        summary["best_timeseries_signal"] = best_signal
                        summary["best_timeseries_ic"] = signal_ics[best_signal]["mean_ic"]
                        summary["timeseries_method"] = "per_symbol"
                    else:
                        # Handle case where signal_ics is the pooled result directly
                        summary["best_timeseries_signal"] = "pooled_ts_ic"
                        summary["best_timeseries_ic"] = signal_ics.get("mean_ic", 0.0)
                        summary["timeseries_method"] = signal_ics.get("method", "unknown")

        if "hit_rate" in results and "error" not in results["hit_rate"]:
            hit_rates = results["hit_rate"]
            if hit_rates:
                best_hit_signal = max(
                    hit_rates.keys(), key=lambda x: hit_rates[x]["overall_hit_rate"]
                )
                summary["best_hit_rate_signal"] = best_hit_signal
                summary["best_hit_rate"] = hit_rates[best_hit_signal]["overall_hit_rate"]

        if "selection_ic" in results and "error" not in results["selection_ic"]:
            selection_ics = results["selection_ic"]
            if selection_ics:
                best_selection_signal = max(
                    selection_ics.keys(), key=lambda x: selection_ics[x]["mean_selection_ic"]
                )
                summary["best_selection_signal"] = best_selection_signal
                summary["best_selection_ic"] = selection_ics[best_selection_signal][
                    "mean_selection_ic"
                ]

        if "decile_spread" in results and "error" not in results["decile_spread"]:
            spreads = results["decile_spread"]
            if spreads:
                best_spread_signal = max(spreads.keys(), key=lambda x: spreads[x]["mean_spread"])
                summary["best_spread_signal"] = best_spread_signal
                summary["best_spread"] = spreads[best_spread_signal]["mean_spread"]

        return summary


def main():
    """Test the time-series IC diagnostics system."""
    # Create sample data
    dates = pd.date_range("2020-01-01", "2020-12-31", freq="D")
    symbols = ["AAPL", "MSFT", "GOOGL", "AMZN", "TSLA"]

    # Create sample signals
    signals_data = []
    for date in dates:
        for symbol in symbols:
            signals_data.append(
                {
                    "symbol": symbol,
                    "date": date,
                    "rsi_signal": np.random.normal(0, 1),
                    "momentum_signal": np.random.normal(0, 1),
                    "ta_composite": np.random.normal(0, 1),
                }
            )

    signals = pd.DataFrame(signals_data)

    # Create sample returns
    returns_data = []
    for date in dates:
        for symbol in symbols:
            returns_data.append(
                {"symbol": symbol, "date": date, "ret_fwd": np.random.normal(0.001, 0.02)}
            )

    returns = pd.DataFrame(returns_data)

    # Initialize diagnostics
    diagnostics = TimeSeriesICDiagnostics()

    # Run diagnostics
    results = diagnostics.run_complete_timeseries_diagnostics(signals, returns)

    print("Time-Series IC Diagnostics Results:")
    if "error" not in results:
        summary = results.get("summary", {})
        print(f"Best Time-Series Signal: {summary.get('best_timeseries_signal', 'N/A')}")
        print(f"Best Time-Series IC: {summary.get('best_timeseries_ic', 0):.4f}")
        print(f"Best Hit Rate Signal: {summary.get('best_hit_rate_signal', 'N/A')}")
        print(f"Best Hit Rate: {summary.get('best_hit_rate', 0):.2f}%")
        print(f"Best Selection Signal: {summary.get('best_selection_signal', 'N/A')}")
        print(f"Best Selection IC: {summary.get('best_selection_ic', 0):.4f}")
        print(f"Best Spread Signal: {summary.get('best_spread_signal', 'N/A')}")
        print(f"Best Spread: {summary.get('best_spread', 0):.4f}")
    else:
        print(f"Error: {results['error']}")


if __name__ == "__main__":
    main()
