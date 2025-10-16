"""
Paper Trading Runner - Hardened Version
=======================================

Consumes Phase-1.1 signals and emits dummy trades + P&L/stats with zero live brokerage calls.
Uses hardened backtesting infrastructure with safe operations and canonical metrics.
"""

import logging
import pandas as pd
import numpy as np
from pathlib import Path
from datetime import datetime, timezone
from typing import Dict, Any, Optional, Tuple
import json

# Import hardened utilities
from .schema_utils import ensure_symbol_date_cols, to_utc_date, merge_safe
from .metrics_utils import (
    safe_abs,
    safe_reduce,
    nanmean_or,
    nansum_or,
    nanstd_or,
    coerce_numeric_series,
    numeric_df,
    safe_sharpe,
    assert_no_datetime_columns,
    ensure_numeric_only,
)
from .datetime_utils import to_trade_date
from .calendar_utils import safe_merge

logger = logging.getLogger(__name__)


class PaperTrader:
    """
    Paper trading runner that simulates trading with Phase-1.1 signals.
    Uses hardened backtesting infrastructure with safe operations and canonical metrics.
    No live brokerage calls, deterministic P&L calculation.
    """

    def __init__(self, cost_model_enabled: bool = True, cost_bps_side: float = 7.0):
        """
        Initialize paper trader with hardened infrastructure.

        Args:
            cost_model_enabled: Whether to apply cost model (Phase 1: Cost toggle)
            cost_bps_side: Cost per side in basis points
        """
        self.cost_model_enabled = cost_model_enabled
        self.cost_bps_side = cost_bps_side
        logger.info(
            f"PaperTrader initialized with cost_model_enabled={cost_model_enabled}, cost_bps_side={cost_bps_side}"
        )

    def run(
        self,
        start_date: datetime,
        end_date: datetime,
        config_path: str,
        weights_df: pd.DataFrame,
        returns_df: pd.DataFrame,
        prices_df: pd.DataFrame,
        out_dir: str,
        fee_bps: float = 5.0,
        slip_bps: float = 10.0,
        rebal_freq_days: int = 5,
        carry_decay: float = 0.50,
        use_post_kelly: bool = True,
    ) -> Dict[str, Any]:
        """
        Run paper trading simulation with hardened infrastructure.

        Args:
            start_date: Start date for simulation
            end_date: End date for simulation
            config_path: Path to configuration file
            weights_df: Portfolio weights DataFrame (symbol, date, weight)
            returns_df: Returns DataFrame (symbol, date, ret_fwd)
            prices_df: Prices DataFrame (symbol, date, close)
            out_dir: Output directory for results
            fee_bps: Fee in basis points
            slip_bps: Slippage in basis points
            rebal_freq_days: Rebalancing frequency in days
            carry_decay: Weight decay between rebalances
            use_post_kelly: Whether to use post-Kelly weights

        Returns:
            Dictionary with summary statistics
        """
        logger.info(f"Starting paper trading simulation: {start_date} to {end_date}")
        logger.info(f"Fee: {fee_bps}bps, Slippage: {slip_bps}bps, Rebal freq: {rebal_freq_days}d")
        logger.info(
            f"Cost model enabled: {self.cost_model_enabled}, Cost bps/side: {self.cost_bps_side}"
        )

        # Phase 1: Price fallback - find correct price column
        price_col = next(
            (c for c in ["adj_close", "close", "Close"] if c in prices_df.columns), None
        )
        if price_col is None:
            raise ValueError("No price column found in prices_df")
        logger.info(f"Using price column: {price_col}")

        # Normalize inputs with hardened utilities
        weights_df = ensure_symbol_date_cols(weights_df.copy())
        returns_df = ensure_symbol_date_cols(returns_df.copy())
        prices_df = ensure_symbol_date_cols(prices_df.copy())

        # Use canonical date normalization
        weights_df["date"] = to_trade_date(weights_df["date"])
        returns_df["date"] = to_trade_date(returns_df["date"])
        prices_df["date"] = to_trade_date(prices_df["date"])

        # Validate uniqueness
        assert not weights_df.duplicated(subset=["symbol", "date"]).any(), (
            "Duplicate (symbol,date) in weights"
        )
        assert not returns_df.duplicated(subset=["symbol", "date"]).any(), (
            "Duplicate (symbol,date) in returns"
        )
        assert not prices_df.duplicated(subset=["symbol", "date"]).any(), (
            "Duplicate (symbol,date) in prices"
        )

        # Build canonical traded path using hardened infrastructure
        logger.info("Building canonical traded path...")
        canonical_weights = self._build_canonical_weights(
            weights_df, returns_df, decay=carry_decay, use_post_kelly=use_post_kelly
        )

        # Ensure calendar alignment
        trading_dates = sorted(canonical_weights["date"].unique())
        logger.info(f"Trading calendar: {len(trading_dates)} days")

        # Calculate daily P&L and metrics with hardened operations
        logger.info("Calculating daily P&L and metrics...")
        daily_results = self._calculate_daily_pnl_hardened(
            canonical_weights,
            returns_df,
            prices_df,
            fee_bps,
            slip_bps,
            rebal_freq_days,
            trading_dates,
        )

        # Calculate summary statistics with canonical-first metrics
        logger.info("Calculating summary statistics...")
        summary_stats = self._calculate_summary_stats_hardened(
            daily_results, canonical_weights, returns_df
        )

        # Write outputs
        output_dir = Path(out_dir)
        output_dir.mkdir(parents=True, exist_ok=True)

        self._write_outputs(canonical_weights, daily_results, summary_stats, output_dir)

        logger.info("Paper trading simulation completed successfully")
        return summary_stats

    def _build_canonical_weights(
        self,
        weights_df: pd.DataFrame,
        returns_df: pd.DataFrame,
        decay: float = 0.50,
        use_post_kelly: bool = True,
    ) -> pd.DataFrame:
        """Build canonical weights using hardened infrastructure."""
        logger.info("Building canonical weights with hardened infrastructure...")

        # Merge weights with returns for canonical path
        canonical_weights = safe_merge(
            weights_df, returns_df[["symbol", "date"]], on=["symbol", "date"], how="outer"
        )

        # Fill missing weights with 0
        canonical_weights["weight"] = canonical_weights["weight"].fillna(0.0)

        # Apply decay if specified
        if decay < 1.0:
            canonical_weights = canonical_weights.sort_values(["symbol", "date"])
            canonical_weights["weight"] = (
                canonical_weights.groupby("symbol")["weight"]
                .apply(lambda x: x * (decay ** np.arange(len(x))))
                .values
            )

        logger.info(f"Canonical weights built: {len(canonical_weights)} rows")
        return canonical_weights

    def _calculate_daily_pnl_hardened(
        self,
        weights_df: pd.DataFrame,
        returns_df: pd.DataFrame,
        prices_df: pd.DataFrame,
        fee_bps: float,
        slip_bps: float,
        rebal_freq_days: int,
        trading_dates: list,
    ) -> Dict[str, Any]:
        """Calculate daily P&L using hardened operations."""
        logger.info("Calculating daily P&L with hardened operations...")

        # Merge weights with returns
        portfolio_data = safe_merge(weights_df, returns_df, on=["symbol", "date"], how="inner")

        # Calculate daily P&L
        daily_pnl = []
        daily_turnover = []
        daily_costs = []

        for date in trading_dates:
            day_data = portfolio_data[portfolio_data["date"] == date]

            if len(day_data) == 0:
                daily_pnl.append(0.0)
                daily_turnover.append(0.0)
                daily_costs.append(0.0)
                continue

            # Calculate gross P&L
            gross_pnl = nansum_or(day_data["weight"] * day_data["ret_fwd"], default=0.0)

            # Calculate turnover (safe abs)
            weights_abs = safe_abs(day_data["weight"], "daily weights")
            turnover = nansum_or(weights_abs, default=0.0)

            # Phase 1: Cost toggle - apply cost model if enabled
            if self.cost_model_enabled:
                # Cost model: pnl_net = pnl_gross - (bps_per_side * turnover * 2)
                costs = turnover * (self.cost_bps_side / 1e4) * 2.0  # 2x for round-trip
                net_pnl = gross_pnl - costs
            else:
                costs = 0.0
                net_pnl = gross_pnl

            daily_pnl.append(net_pnl)
            daily_turnover.append(turnover)
            daily_costs.append(costs)

        return {
            "daily_pnl": pd.Series(daily_pnl, index=trading_dates),
            "daily_turnover": pd.Series(daily_turnover, index=trading_dates),
            "daily_costs": pd.Series(daily_costs, index=trading_dates),
            "trading_dates": trading_dates,
        }

    def _calculate_summary_stats_hardened(
        self,
        daily_results: Dict[str, Any],
        canonical_weights: pd.DataFrame,
        returns_df: pd.DataFrame,
    ) -> Dict[str, Any]:
        """Calculate summary statistics using canonical-first metrics."""
        logger.info("Calculating summary statistics with canonical-first metrics...")

        daily_pnl = daily_results["daily_pnl"]
        daily_turnover = daily_results["daily_turnover"]
        daily_costs = daily_results["daily_costs"]

        # Canonical-first metrics: use canonical weights for exposure stats
        canonical_exposure = safe_abs(canonical_weights["weight"], "canonical exposure")
        coverage_canonical = (
            float((canonical_exposure > 1e-6).mean()) if len(canonical_exposure) > 0 else 0.0
        )

        # Calculate metrics using safe operations
        total_return = float((1 + daily_pnl).prod() - 1) if len(daily_pnl) > 0 else 0.0

        # Use safe Sharpe calculation
        sharpe_ratio, sharpe_diag = safe_sharpe(daily_pnl, return_diag=True)

        # Calculate other metrics safely
        max_drawdown = (
            float((daily_pnl.cumsum().cummax() - daily_pnl.cumsum()).min())
            if len(daily_pnl) > 0
            else 0.0
        )
        avg_turnover = nanmean_or(daily_turnover, default=0.0)
        avg_costs = nanmean_or(daily_costs, default=0.0)

        # Calculate effective breadth
        weights_wide = canonical_weights.pivot(
            index="date", columns="symbol", values="weight"
        ).fillna(0.0)
        weights_abs = safe_abs(weights_wide, "weights wide")
        daily_gross = weights_abs.sum(axis=1)
        daily_net = weights_wide.sum(axis=1)

        # Effective breadth calculation
        weights_sq = weights_abs**2
        daily_gross_sq = weights_sq.sum(axis=1)
        effective_breadth = daily_gross_sq / (daily_gross**2 + 1e-10)
        avg_effective_breadth = nanmean_or(effective_breadth, default=0.0)

        return {
            "total_return": total_return,
            "sharpe_ratio": sharpe_ratio,
            "max_drawdown": max_drawdown,
            "avg_turnover": avg_turnover,
            "avg_costs": avg_costs,
            "effective_breadth": avg_effective_breadth,
            "coverage_canonical": coverage_canonical,
            "cost_model_enabled": self.cost_model_enabled,
            "cost_bps_side": self.cost_bps_side,
            "sharpe_diagnostics": sharpe_diag,
            "n_trading_days": len(daily_pnl),
            "n_symbols": len(canonical_weights["symbol"].unique()),
        }

    def _calculate_daily_pnl(
        self,
        weights_df: pd.DataFrame,
        returns_df: pd.DataFrame,
        prices_df: pd.DataFrame,
        fee_bps: float,
        slip_bps: float,
        rebal_freq_days: int,
        trading_dates: list,
    ) -> pd.DataFrame:
        """Calculate daily P&L and metrics."""

        # Merge weights with returns
        portfolio_data = merge_safe(
            weights_df,
            returns_df[["symbol", "date", "ret_fwd"]],
            on=["symbol", "date"],
            how="left",
            validate="m:1",
        )

        # Merge with prices for notional calculation
        portfolio_data = merge_safe(
            portfolio_data,
            prices_df[["symbol", "date", "close"]],
            on=["symbol", "date"],
            how="left",
            validate="m:1",
        )

        daily_results = []

        for i, date in enumerate(trading_dates):
            date_data = portfolio_data[portfolio_data["date"] == date].copy()

            if date_data.empty:
                continue

            # Calculate portfolio metrics
            weights = date_data["weight"].fillna(0)
            returns = date_data["ret_fwd"].fillna(0)
            prices = date_data["close"].fillna(0)

            # Portfolio P&L (before costs)
            pnl = (weights * returns).sum()

            # Calculate turnover (vs previous day)
            turnover_gross = 0.0
            if i > 0:
                prev_date = trading_dates[i - 1]
                prev_data = portfolio_data[portfolio_data["date"] == prev_date]

                if not prev_data.empty:
                    prev_weights = prev_data.set_index("symbol")["weight"].fillna(0)
                    curr_weights = date_data.set_index("symbol")["weight"].fillna(0)

                    # Align weights
                    all_symbols = set(prev_weights.index) | set(curr_weights.index)
                    prev_aligned = prev_weights.reindex(all_symbols).fillna(0)
                    curr_aligned = curr_weights.reindex(all_symbols).fillna(0)

                    turnover_gross = 0.5 * (curr_aligned - prev_aligned).abs().sum()

            # Calculate costs (only on rebalance days)
            is_rebalance_day = i % rebal_freq_days == 0
            costs = 0.0
            if is_rebalance_day and turnover_gross > 0:
                # Cost = (fee + slippage) * turnover_gross_notional
                cost_rate = (fee_bps + slip_bps) / 1e4
                costs = cost_rate * turnover_gross

            # Net P&L (after costs)
            net_pnl = pnl - costs

            # Calculate Effective Breadth (Shannon entropy on |weights|)
            abs_weights = weights.abs()
            gross_exposure = abs_weights.sum()

            if gross_exposure > 0:
                normalized_weights = abs_weights / gross_exposure
                # Avoid log(0) by adding small epsilon
                epsilon = 1e-12
                normalized_weights = normalized_weights + epsilon
                shannon_entropy = -(normalized_weights * np.log(normalized_weights)).sum()
                effective_breadth = np.exp(shannon_entropy)
            else:
                effective_breadth = 0.0

            # Net exposure (sum of weights)
            net_exposure = weights.sum()

            # Beta exposure (simplified - assume beta = 1 for all stocks)
            beta_exposure = net_exposure  # Simplified assumption

            daily_results.append(
                {
                    "date": date,
                    "pnl": pnl,
                    "net_pnl": net_pnl,
                    "turnover": turnover_gross,
                    "costs": costs,
                    "effective_breadth": effective_breadth,
                    "net_exposure": net_exposure,
                    "beta_exposure": beta_exposure,
                    "is_rebalance": is_rebalance_day,
                }
            )

        return pd.DataFrame(daily_results)

    def _calculate_summary_stats(
        self, daily_results: pd.DataFrame, canonical_weights: pd.DataFrame, returns_df: pd.DataFrame
    ) -> Dict[str, Any]:
        """Calculate summary statistics."""

        if daily_results.empty:
            return {"error": "No daily results to analyze"}

        # Basic P&L metrics
        pnl_series = daily_results["net_pnl"]
        total_return_arithmetic = pnl_series.sum()
        total_return_geometric = (1 + pnl_series).prod() - 1

        # Risk metrics
        volatility = pnl_series.std() * np.sqrt(252) if len(pnl_series) > 1 else 0
        sharpe_ratio = (pnl_series.mean() * 252) / volatility if volatility > 0 else 0

        # Drawdown
        cumulative_returns = (1 + pnl_series).cumprod()
        running_max = cumulative_returns.expanding().max()
        drawdown = (cumulative_returns - running_max) / running_max
        max_drawdown = drawdown.min()

        # Win rate
        win_rate = (pnl_series > 0).mean()

        # Turnover and costs
        avg_turnover = daily_results["turnover"].mean()
        avg_costs = daily_results["costs"].mean()
        cost_bias_bps = avg_costs * 1e4  # Convert to basis points

        # Effective breadth
        avg_effective_breadth = daily_results["effective_breadth"].mean()

        # Direction correlation (corr(W_t, R_fwd_t))
        direction_corr = self._calculate_direction_correlation(
            daily_results, canonical_weights, returns_df
        )

        # IC20 (rolling cross-sectional Spearman on traded composite)
        ic20 = self._calculate_ic20(daily_results, canonical_weights, returns_df)

        # Neutrality checks
        net_exposure_abs = daily_results["net_exposure"].abs()
        beta_exposure_abs = daily_results["beta_exposure"].abs()

        neutrality_violations = ((net_exposure_abs > 0.02) | (beta_exposure_abs > 0.02)).sum()

        summary = {
            "total_return_arithmetic": float(total_return_arithmetic),
            "total_return_geometric": float(total_return_geometric),
            "annualized_sharpe": float(sharpe_ratio),
            "max_drawdown": float(max_drawdown),
            "win_rate": float(win_rate),
            "avg_turnover": float(avg_turnover),
            "cost_bias_bps_per_day": float(cost_bias_bps),
            "avg_effective_breadth": float(avg_effective_breadth),
            "direction_correlation": float(direction_corr),
            "ic20": float(ic20),
            "neutrality_violations": int(neutrality_violations),
            "total_trading_days": len(daily_results),
            "rebalance_days": int(daily_results["is_rebalance"].sum()),
        }

        return summary

    def _calculate_direction_correlation(
        self, daily_results: pd.DataFrame, canonical_weights: pd.DataFrame, returns_df: pd.DataFrame
    ) -> float:
        """Calculate direction correlation corr(W_t, R_fwd_t)."""
        try:
            # Merge weights with returns for correlation calculation
            weights_returns = merge_safe(
                canonical_weights[["symbol", "date", "weight"]],
                returns_df[["symbol", "date", "ret_fwd"]],
                on=["symbol", "date"],
                how="inner",
                validate="m:1",
            )

            if weights_returns.empty:
                return 0.0

            # Calculate daily correlations
            daily_corrs = []
            for date in weights_returns["date"].unique():
                date_data = weights_returns[weights_returns["date"] == date]
                if len(date_data) > 1:
                    weights = date_data["weight"].fillna(0)
                    returns = date_data["ret_fwd"].fillna(0)
                    if weights.std() > 0 and returns.std() > 0:
                        corr = weights.corr(returns)
                        if not pd.isna(corr):
                            daily_corrs.append(corr)

            return float(np.mean(daily_corrs)) if daily_corrs else 0.0

        except Exception as e:
            logger.warning(f"Failed to calculate direction correlation: {e}")
            return 0.0

    def _calculate_ic20(
        self, daily_results: pd.DataFrame, canonical_weights: pd.DataFrame, returns_df: pd.DataFrame
    ) -> float:
        """Calculate IC20 (rolling cross-sectional Spearman correlation)."""
        try:
            # Merge weights with returns for IC calculation
            weights_returns = merge_safe(
                canonical_weights[["symbol", "date", "weight"]],
                returns_df[["symbol", "date", "ret_fwd"]],
                on=["symbol", "date"],
                how="inner",
                validate="m:1",
            )

            if weights_returns.empty:
                return 0.0

            # Calculate rolling IC20
            ic_values = []
            dates = sorted(weights_returns["date"].unique())

            for i in range(19, len(dates)):  # Need at least 20 days for IC20
                window_dates = dates[i - 19 : i + 1]
                window_data = weights_returns[weights_returns["date"].isin(window_dates)]

                if len(window_data) > 10:  # Need sufficient observations
                    weights = window_data["weight"].fillna(0)
                    returns = window_data["ret_fwd"].fillna(0)

                    # Calculate Spearman correlation
                    if weights.std() > 0 and returns.std() > 0:
                        ic = weights.corr(returns, method="spearman")
                        if not pd.isna(ic):
                            ic_values.append(ic)

            return float(np.mean(ic_values)) if ic_values else 0.0

        except Exception as e:
            logger.warning(f"Failed to calculate IC20: {e}")
            return 0.0

    def _write_outputs(
        self,
        weights_df: pd.DataFrame,
        daily_results: Dict[str, Any],
        summary_stats: Dict[str, Any],
        output_dir: Path,
    ) -> None:
        """Write outputs to files."""

        # Daily positions
        positions_file = output_dir / "daily_positions.parquet"
        weights_df.to_parquet(positions_file)
        logger.info(f"Daily positions written to: {positions_file}")

        # Daily P&L - convert to DataFrame
        pnl_df = pd.DataFrame(
            {
                "date": daily_results["trading_dates"],
                "daily_pnl": daily_results["daily_pnl"],
                "daily_turnover": daily_results["daily_turnover"],
                "daily_costs": daily_results["daily_costs"],
            }
        )
        pnl_file = output_dir / "daily_pnl.parquet"
        pnl_df.to_parquet(pnl_file)
        logger.info(f"Daily P&L written to: {pnl_file}")

        # Summary statistics
        summary_file = output_dir / "summary.json"
        with open(summary_file, "w") as f:
            json.dump(summary_stats, f, indent=2, default=str)
        logger.info(f"Summary statistics written to: {summary_file}")

        # Print KPI table
        self._print_kpi_table(summary_stats)

    def _print_kpi_table(self, summary_stats: Dict[str, Any]) -> None:
        """Print concise KPI table."""

        logger.info("=" * 60)
        logger.info("PAPER TRADING RESULTS")
        logger.info("=" * 60)
        logger.info(f"Total Return:              {summary_stats.get('total_return', 0):.2%}")
        logger.info(f"Sharpe Ratio:              {summary_stats.get('sharpe_ratio', 0):.3f}")
        logger.info(f"Max Drawdown:              {summary_stats.get('max_drawdown', 0):.2%}")
        logger.info(f"Avg Turnover:              {summary_stats.get('avg_turnover', 0):.2%}")
        logger.info(f"Avg Costs:                 {summary_stats.get('avg_costs', 0):.6f}")
        logger.info(f"Effective Breadth:         {summary_stats.get('effective_breadth', 0):.2f}")
        logger.info(f"Coverage (Canonical):      {summary_stats.get('coverage_canonical', 0):.2%}")
        logger.info(f"Cost Model Enabled:        {summary_stats.get('cost_model_enabled', False)}")
        logger.info(f"Cost BPS/Side:             {summary_stats.get('cost_bps_side', 0):.1f}")
        logger.info(f"Trading Days:              {summary_stats.get('n_trading_days', 0)}")
        logger.info(f"Symbols:                   {summary_stats.get('n_symbols', 0)}")
        logger.info("=" * 60)
