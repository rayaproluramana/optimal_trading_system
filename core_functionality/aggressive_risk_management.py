#!/usr/bin/env python3
"""
Aggressive Risk Management System
=================================

Implements aggressive risk management techniques to improve Sharpe ratio:
1. Volatility targeting with rolling 60-day window
2. Market regime filter (risk-off periods)
3. Long/short portfolio construction
4. Dynamic signal weighting
5. Mean-reversion signal integration
"""

import logging
import pandas as pd
import numpy as np
from typing import Dict, List, Optional, Any, Tuple, Union
from datetime import datetime, timedelta
import warnings
import yfinance as yf
from core_functionality.data_contract_utils import validate_analytics_inputs, normalize_panel
from core_functionality.schema_utils import with_symbol_date_columns, ensure_symbol_date_cols
from core_functionality.tz_utils import to_utc_series

warnings.filterwarnings("ignore")

logger = logging.getLogger(__name__)

# Global schema definitions
REQ_RET_PANEL = ["date", "symbol", "ret"]
REQ_DYN_PANEL = ["date", "symbol", "signal_name", "score", "ret_fwd", "weight_prev", "cluster_id"]


def _assert_cols(df: pd.DataFrame, cols: list[str], name: str):
    """Validate DataFrame has required columns."""
    missing = set(cols) - set(df.columns)
    if missing:
        raise ValueError(f"{name} missing columns: {missing} | required={cols}")


class AggressiveRiskManagement:
    """
    Aggressive risk management system for improving Sharpe ratio.

    Implements:
    - Volatility targeting with rolling 60-day window
    - Market regime filter
    - Long/short portfolio construction
    - Dynamic signal weighting
    - Mean-reversion signals
    """

    def __init__(self, target_vol: float = 0.0007):
        """
        Initialize aggressive risk management system.

        Args:
            target_vol: Target daily volatility (default 0.07%)
        """
        self.target_vol = target_vol
        self.vol_window = 60  # Rolling window for volatility calculation
        self.regime_window = 200  # Window for market regime detection

        logger.info(
            f"AggressiveRiskManagement initialized with target vol: {target_vol or 0.0:.6f}"
        )

    def _canon_prices(
        self, df, price_aliases=("close", "Close", "close_x", "close_y", "close__mean")
    ):
        """
        Canonicalize price columns after joins/aggregations that may re-label them.

        Args:
            df: DataFrame that may have modified column names
            price_aliases: Possible names for the price column

        Returns:
            DataFrame with normalized 'close' and 'returns' columns
        """
        df = df.copy()

        # flatten MultiIndex columns -> 'close__mean'
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = ["__".join(str(x) for x in c).strip("_") for c in df.columns]

        # normalize 'close'
        if "close" not in df.columns:
            for a in price_aliases:
                if a in df.columns:
                    df = df.rename(columns={a: "close"})
                    break
        assert "close" in df.columns, "Column not found: close"

        # ensure required basics exist
        req = {"symbol", "date", "close"}
        missing = req - set(df.columns)
        if missing:
            raise ValueError(f"Missing required columns: {missing}")

        # stable ordering for any asof/rolling ops
        df = df.sort_values(["symbol", "date"], kind="mergesort").drop_duplicates(
            ["symbol", "date"]
        )

        # compute returns if absent
        if "returns" not in df.columns:
            df["returns"] = df.groupby("symbol")["close"].pct_change()

        return df

    @with_symbol_date_columns
    def apply_volatility_targeting(
        self, portfolio: pd.DataFrame, net_returns: pd.Series
    ) -> pd.DataFrame:
        """
        Apply aggressive volatility targeting with EWMA smoothing and weekly rebalancing.

        Args:
            portfolio: Portfolio DataFrame with weights
            net_returns: Daily net returns series

        Returns:
            Portfolio DataFrame with volatility-targeted weights
        """
        logger.info("Applying aggressive volatility targeting with EWMA smoothing...")

        targeted_portfolio = portfolio.copy()

        # Calculate rolling realized volatility (60-day window)
        realized_vol = net_returns.rolling(window=60, min_periods=30).std()

        # Apply EWMA smoothing to realized volatility (alpha=0.2)
        ewma_alpha = 0.2
        smoothed_vol = realized_vol.ewm(alpha=ewma_alpha, adjust=False).mean()

        # Calculate scaling factor with clipping
        scaling_factor = np.clip(self.target_vol / (smoothed_vol + 1e-8), 0.2, 1.5)

        # Apply weekly rebalancing (only update on Mondays)
        portfolio_dates = pd.to_datetime(targeted_portfolio["date"])
        monday_mask = portfolio_dates.dt.dayofweek == 0  # Monday = 0

        # Track last applied scaling factor for non-Monday days
        last_scaling_factor = None

        for date in targeted_portfolio["date"].unique():
            date_mask = targeted_portfolio["date"] == date
            date_dt = pd.to_datetime(date)

            # Check if it's Monday or if we don't have a scaling factor yet
            if date_dt.dayofweek == 0 or last_scaling_factor is None:
                if date in scaling_factor.index and not pd.isna(scaling_factor[date]):
                    last_scaling_factor = scaling_factor[date]
                    logger.debug(
                        f"Monday {date}: realized_vol={realized_vol.get(date, 0):.6f}, "
                        f"smoothed_vol={smoothed_vol.get(date, 0):.6f}, scale={last_scaling_factor:.4f}"
                    )

            # Apply the scaling factor (either new Monday value or carry forward)
            if last_scaling_factor is not None:
                targeted_portfolio.loc[date_mask, "weight"] *= last_scaling_factor

        logger.info("Volatility targeting with EWMA smoothing applied successfully")
        return targeted_portfolio

    @with_symbol_date_columns
    def apply_market_regime_filter(
        self, portfolio: pd.DataFrame, market_index: str = "^NSEI"
    ) -> pd.DataFrame:
        """
        Apply market regime filter to reduce exposure during risk-off periods.

        Args:
            portfolio: Portfolio DataFrame with weights
            market_index: Market index symbol (default: NIFTY 50)

        Returns:
            Portfolio DataFrame with regime-filtered weights
        """
        logger.info("Applying market regime filter...")

        try:
            # Download market index data
            ticker = yf.Ticker(market_index)
            end_date = portfolio["date"].max()
            start_date = end_date - timedelta(days=self.regime_window + 50)

            market_data = ticker.history(start=start_date, end=end_date)

            if market_data.empty:
                logger.warning("No market data available, skipping regime filter")
                return portfolio

            # Calculate 200-day moving average
            market_data["ma_200"] = market_data["Close"].rolling(window=self.regime_window).mean()

            # Create regime filter
            market_data["risk_off"] = market_data["Close"] < market_data["ma_200"]

            # Merge with portfolio
            market_df = market_data.reset_index()
            market_df.columns = [
                "date",
                "open",
                "high",
                "low",
                "close",
                "volume",
                "ma_200",
                "risk_off",
            ]
            market_df = market_df[["date", "risk_off"]]

            # Convert date to datetime if needed
            if not pd.api.types.is_datetime64_any_dtype(market_df["date"]):
                market_df["date"] = pd.to_datetime(market_df["date"])

            # Ensure portfolio dates are also datetime
            portfolio_copy = portfolio.copy()
            if not pd.api.types.is_datetime64_any_dtype(portfolio_copy["date"]):
                portfolio_copy["date"] = pd.to_datetime(portfolio_copy["date"])

            # Align timezones if needed
            if portfolio_copy["date"].dt.tz is not None:
                portfolio_copy["date"] = portfolio_copy["date"].dt.tz_localize(None)
            if market_df["date"].dt.tz is not None:
                market_df["date"] = market_df["date"].dt.tz_localize(None)

            # Check for date alignment before merge
            portfolio_dates = set(portfolio_copy["date"].dt.date)
            market_dates = set(market_df["date"].dt.date)
            overlap_dates = portfolio_dates.intersection(market_dates)

            if len(overlap_dates) == 0:
                logger.warning("No overlapping dates between portfolio and market data")
                return portfolio

            logger.info(
                f"Date overlap: {len(overlap_dates)}/{len(portfolio_dates)} portfolio dates"
            )

            # Ensure market_df has only unique dates to avoid length mismatch
            market_df_unique = market_df.drop_duplicates("date").copy()

            # Merge with validation to prevent length mismatch
            filtered_portfolio = portfolio_copy.merge(
                market_df_unique[["date", "risk_off"]],
                on="date",
                how="left",
                validate="many_to_one",  # Many portfolio rows to one market row per date
            )
            filtered_portfolio["risk_off"] = filtered_portfolio["risk_off"].fillna(False)

            # Verify merge didn't cause length mismatch
            if len(filtered_portfolio) != len(portfolio_copy):
                logger.warning(
                    f"Length mismatch after merge: {len(filtered_portfolio)} vs {len(portfolio_copy)}"
                )
                return portfolio

            # Apply regime filter: reduce exposure by 75% during risk-off periods
            risk_off_mask = filtered_portfolio["risk_off"].fillna(False)
            # Use vectorized operation to avoid length mismatch
            filtered_portfolio["weight"] = np.where(
                risk_off_mask, filtered_portfolio["weight"] * 0.25, filtered_portfolio["weight"]
            )

            # Log regime statistics
            risk_off_days = risk_off_mask.sum()
            total_days = len(filtered_portfolio["date"].unique())
            logger.info(
                f"Risk-off days: {risk_off_days}/{total_days} "
                f"({risk_off_days / total_days * 100:.1f}%)"
            )

            logger.info("Market regime filter applied successfully")
            return filtered_portfolio[["symbol", "date", "weight"]]

        except Exception as e:
            logger.warning(f"Market regime filter failed: {e}")
            return portfolio

    def implement_long_short_structure(self, ta_signals: pd.DataFrame) -> pd.DataFrame:
        """
        Implement long/short portfolio structure.

        Args:
            ta_signals: TA signals DataFrame

        Returns:
            DataFrame with long/short weights
        """
        logger.info("Implementing long/short portfolio structure...")

        long_short_signals = ta_signals.copy()

        # Calculate quintiles for each signal
        signal_cols = [
            col for col in ta_signals.columns if col not in ["symbol", "date", "ta_composite"]
        ]

        for signal in signal_cols:
            if signal in ta_signals.columns:
                # Calculate quintiles
                quintiles = ta_signals.groupby("date")[signal].transform(
                    lambda x: pd.qcut(x, q=5, labels=False, duplicates="drop")
                )

                # Create long/short signal
                # Long: top quintile (4), Short: bottom quintile (0)
                long_short_signals[f"{signal}_long_short"] = 0.0
                long_short_signals.loc[quintiles == 4, f"{signal}_long_short"] = 1.0
                long_short_signals.loc[quintiles == 0, f"{signal}_long_short"] = -1.0

        # Create composite long/short signal
        long_short_cols = [col for col in long_short_signals.columns if col.endswith("_long_short")]
        if long_short_cols:
            long_short_signals["ta_composite_long_short"] = long_short_signals[
                long_short_cols
            ].mean(axis=1)
        else:
            long_short_signals["ta_composite_long_short"] = 0.0

        logger.info("Long/short structure implemented successfully")
        return long_short_signals

    def implement_dynamic_signal_weighting(
        self,
        ta_signals: pd.DataFrame,
        returns: pd.Series,
        dynamic_weighting_panel: Optional[pd.DataFrame] = None,
    ) -> pd.DataFrame:
        """
        Implement dynamic signal weighting based on recent performance with explicit schema.

        Args:
            ta_signals: TA signals DataFrame with schema ['date','symbol','signal_name','score',...]
            returns: Returns series for IC calculation (expected: returns_panel[['date','symbol','ret']])
            dynamic_weighting_panel: Optional pre-built dynamic weighting panel

        Returns:
            DataFrame with dynamically weighted signals
        """
        logger.info("Implementing dynamic signal weighting...")

        # Validate returns schema - must be panel format
        if isinstance(returns, pd.Series):
            logger.warning("Returns provided as Series, but panel format expected")
            logger.warning("Expected: returns_panel[['date','symbol','ret']]")
            logger.warning("Cannot compute per-symbol IC without symbol information")
            return ta_signals

        # Validate returns panel schema
        if isinstance(returns, pd.DataFrame):
            _assert_cols(returns, REQ_RET_PANEL, "returns_panel")
            logger.info("Returns panel schema validated")

        # Use provided dynamic weighting panel if available
        if dynamic_weighting_panel is not None:
            logger.info("Using provided dynamic weighting panel")
            df = dynamic_weighting_panel.copy()
        else:
            # Ensure explicit schema: ['date','symbol','signal_name','score','ret_fwd','weight_prev','cluster_id']
            _assert_cols(ta_signals, REQ_DYN_PANEL, "ta_signals")
            logger.info(
                f"Dynamic weighting schema validated. Required columns present: {REQ_DYN_PANEL}"
            )

            # Prepare data with explicit schema validation
            df = ta_signals.copy()

        # Create ret_fwd from returns panel if not present (evaluation only)
        if "ret_fwd" not in df.columns and isinstance(returns, pd.DataFrame):
            logger.warning(
                "Creating ret_fwd from returns panel - EVALUATION ONLY, NOT FOR LIVE TRADING"
            )
            ret_fwd = returns.groupby("symbol")["ret"].shift(-1)
            df = df.merge(
                ret_fwd.rename("ret_fwd").to_frame(),
                left_on=["date", "symbol"],
                right_index=True,
                how="left",
            )

        # Merge with returns to get ret_fwd
        if isinstance(returns, pd.Series):
            returns_df = returns.reset_index()
            if len(returns_df.columns) == 2:
                returns_df.columns = ["date", "ret_fwd"]
            else:
                logger.warning("Returns series format unclear, creating ret_fwd column")
                returns_df = pd.DataFrame({"date": returns.index, "ret_fwd": returns.values})
        else:
            returns_df = returns.copy()

        # Ensure returns has symbol column for merge
        if "symbol" not in returns_df.columns:
            logger.warning("No symbol column in returns, cannot compute per-symbol IC")
            return ta_signals

        # Merge returns into main dataframe
        df = df.merge(returns_df, on=["date", "symbol"], how="inner")

        # Validate schema after merge
        _assert_cols(df, REQ_DYN_PANEL, "merged_df")

        # EWMA IC per signal with proper schema
        signal_cols = [
            col
            for col in df.columns
            if col not in REQ_DYN_PANEL and df[col].dtype in ["float64", "int64"]
        ]

        dynamic_signals = df.copy()

        # Calculate EWMA IC per signal with proper schema
        for signal in signal_cols:
            if signal in df.columns:
                try:
                    # Calculate rolling IC per signal: ic_s(t) = Spearman(score_s(·,t), ret_fwd(·,t+1))
                    ic_roll = (
                        df.groupby("symbol")
                        .apply(lambda g: g[signal].rolling(60).corr(g["ret_fwd"]))
                        .rename("ic")
                    )

                    # Apply EWMA smoothing: IĈ_s,τ = EWMA_t(ic_s; τ=20d)
                    w_sig = ic_roll.groupby(level=0).apply(
                        lambda s: np.clip(
                            np.log1p(np.exp(s.ewm(alpha=0.2).mean().fillna(0))), 0.1, 2.0
                        )
                    )

                    # Softmax-like normalize per day
                    w_sig = w_sig.groupby(level=0).transform(lambda x: x / x.sum())

                    # Join signal weights back to main dataframe
                    dynamic_signals = dynamic_signals.join(w_sig.rename(f"{signal}_weight"))

                    # Apply dynamic weighting
                    dynamic_signals[f"{signal}_weighted"] = (
                        dynamic_signals[signal] * dynamic_signals[f"{signal}_weight"]
                    )

                except Exception as e:
                    logger.warning(f"Failed to compute dynamic weight for signal {signal}: {e}")
                    dynamic_signals[f"{signal}_weight"] = 1.0
                    dynamic_signals[f"{signal}_weighted"] = dynamic_signals[signal]

        # Broadcast mix to each name
        weighted_cols = [col for col in dynamic_signals.columns if col.endswith("_weighted")]
        if weighted_cols:
            dynamic_signals["mixed_score"] = dynamic_signals[weighted_cols].sum(axis=1)

            # Create composite score by date and symbol
            mix = (
                dynamic_signals.groupby(["date", "symbol"])["mixed_score"]
                .sum()
                .rename("composite_score")
                .reset_index()
            )

            # Tripwire: within each date, mix["symbol"] count should match scored universe
            daily_counts = mix.groupby("date")["symbol"].count()
            min_coverage = daily_counts.min()
            if min_coverage < 20:
                logger.warning(f"Low daily coverage: min {min_coverage} symbols per day")

            # Merge composite scores back
            dynamic_signals = dynamic_signals.merge(mix, on=["date", "symbol"], how="left")
            dynamic_signals["ta_composite_dynamic"] = dynamic_signals["composite_score"].fillna(
                dynamic_signals["ta_composite"]
            )
        else:
            dynamic_signals["ta_composite_dynamic"] = dynamic_signals["ta_composite"]

        logger.info("Dynamic signal weighting implemented successfully")
        return dynamic_signals

    def add_mean_reversion_signal(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Add mean-reversion signal to provide orthogonal alpha source.

        Args:
            df: DataFrame with price data

        Returns:
            DataFrame with mean-reversion signal added
        """
        logger.info("Adding mean-reversion signal...")

        df_with_reversion = df.copy()

        # Calculate 5-day reversal signal
        df_with_reversion["mean_reversion_5d"] = -1 * df_with_reversion.groupby("symbol")[
            "close"
        ].pct_change(5)

        # Calculate 20-day reversal signal
        df_with_reversion["mean_reversion_20d"] = -1 * df_with_reversion.groupby("symbol")[
            "close"
        ].pct_change(20)

        # Combine reversal signals
        df_with_reversion["mean_reversion_composite"] = (
            0.6 * df_with_reversion["mean_reversion_5d"]
            + 0.4 * df_with_reversion["mean_reversion_20d"]
        )

        logger.info("Mean-reversion signal added successfully")
        return df_with_reversion

    @with_symbol_date_columns
    def run_complete_risk_management(
        self,
        df: pd.DataFrame,
        ta_signals: pd.DataFrame,
        portfolio: pd.DataFrame,
        net_returns: Union[pd.Series, pd.DataFrame],
        dynamic_weighting_panel: Optional[pd.DataFrame] = None,
    ) -> Dict[str, Any]:
        """
        Run complete aggressive risk management pipeline.

        Args:
            df: Price data DataFrame
            ta_signals: TA signals DataFrame
            portfolio: Portfolio DataFrame
            net_returns: Net returns series
            dynamic_weighting_panel: Optional dynamic weighting panel with schema
                ['date','symbol','signal_name','score','ret_fwd','weight_prev','cluster_id']

        Returns:
            Dictionary with risk-managed portfolio and metrics
        """
        logger.info("Running complete aggressive risk management...")

        # Normalize panel data first
        # Enforce strict data contract for analytics
        from core_functionality.data_contract_utils import enforce_analytics_data_contract

        df = enforce_analytics_data_contract(df, "Aggressive Risk Management", ["symbol", "date"])
        ta_signals = enforce_analytics_data_contract(
            ta_signals, "Aggressive Risk Management", ["symbol", "date"]
        )
        portfolio = enforce_analytics_data_contract(
            portfolio, "Aggressive Risk Management", ["symbol", "date", "weight"]
        )

        # Validate data contracts
        try:
            df = validate_analytics_inputs(df, "aggressive_risk", "general", strict_mode=True)
            ta_signals = validate_analytics_inputs(
                ta_signals, "aggressive_risk", "signal", strict_mode=True
            )
            portfolio = validate_analytics_inputs(
                portfolio, "aggressive_risk", "portfolio", strict_mode=True
            )
            logger.info("Data contract validation passed for aggressive risk management")
        except Exception as e:
            logger.error(f"Data contract validation failed for aggressive risk management: {e}")
            return {"error": f"Data validation failed: {e}"}

        # Canonicalize price columns before analysis
        df = self._canon_prices(df)

        results = {}

        try:
            # Step 1: Add mean-reversion signals
            df_with_reversion = self.add_mean_reversion_signal(df)
            results["df_with_reversion"] = df_with_reversion

            # Step 2: Implement long/short structure
            long_short_signals = self.implement_long_short_structure(ta_signals)
            results["long_short_signals"] = long_short_signals

            # Step 3: Implement dynamic signal weighting
            dynamic_signals = self.implement_dynamic_signal_weighting(
                ta_signals, net_returns, dynamic_weighting_panel
            )
            results["dynamic_signals"] = dynamic_signals

            # Step 4: Apply volatility targeting
            vol_targeted_portfolio = self.apply_volatility_targeting(portfolio, net_returns)
            results["vol_targeted_portfolio"] = vol_targeted_portfolio

            # Step 5: Apply market regime filter
            regime_filtered_portfolio = self.apply_market_regime_filter(vol_targeted_portfolio)
            results["regime_filtered_portfolio"] = regime_filtered_portfolio

            # Calculate risk management metrics with proper energy conservation
            def sharpe_daily(r):
                """Calculate daily Sharpe ratio (not annualized)."""
                m, s = np.nanmean(r), np.nanstd(r, ddof=1)
                return m / s if s > 0 else np.nan

            # Original metrics (pre-risk management)
            r_pre = net_returns
            S_pre = sharpe_daily(r_pre)
            original_vol = r_pre.std() * np.sqrt(252)
            original_sharpe = S_pre * np.sqrt(252) if not pd.isna(S_pre) else 0

            # Calculate post-risk management returns properly
            # Extract scaling factors from volatility targeting
            scaling_factors = {}
            for date in regime_filtered_portfolio["date"].unique():
                date_mask = regime_filtered_portfolio["date"] == date
                original_weight_sum = portfolio[portfolio["date"] == date]["weight"].sum()
                new_weight_sum = regime_filtered_portfolio[date_mask]["weight"].sum()

                if abs(original_weight_sum) > 1e-8:
                    scaling_factors[date] = new_weight_sum / original_weight_sum
                else:
                    scaling_factors[date] = 1.0

            # Apply scaling to returns (energy conservation)
            r_post = r_pre.copy()
            for date, scale in scaling_factors.items():
                if date in r_post.index:
                    r_post[date] = r_post[date] * scale

            # Post-risk management metrics
            S_post = sharpe_daily(r_post)
            new_vol = r_post.std() * np.sqrt(252)
            new_sharpe = S_post * np.sqrt(252) if not pd.isna(S_post) else 0

            # Energy conservation checks
            scale_ratio = r_pre.std() / max(r_post.std(), 1e-12)
            mean_ratio = r_post.mean() / max(r_pre.mean(), 1e-12)

            # Tripwires
            energy_conserved = True
            if not np.isfinite(S_post):
                logger.warning("Post-risk Sharpe is not finite")
                energy_conserved = False

            if mean_ratio <= 0:
                logger.warning("Sign flip or zero mean after scaling")
                energy_conserved = False

            if S_post > 5.0 and len(r_post) <= 250:
                logger.warning("Sharpe > 5 over short sample is suspicious")
                energy_conserved = False

            results["metrics"] = {
                "original_volatility": original_vol,
                "new_volatility": new_vol,
                "volatility_reduction": (original_vol - new_vol) / original_vol
                if original_vol > 0
                else 0,
                "original_sharpe": original_sharpe,
                "new_sharpe": new_sharpe,
                "sharpe_improvement": new_sharpe - original_sharpe,
                "energy_conserved": energy_conserved,
                "scale_ratio": scale_ratio,
                "mean_ratio": mean_ratio,
                "daily_sharpe_pre": S_pre,
                "daily_sharpe_post": S_post,
            }

            logger.info("Complete aggressive risk management finished")
            return results

        except Exception as e:
            logger.error(f"Aggressive risk management failed: {e}")
            return {"error": str(e)}


def main():
    """Test the aggressive risk management system."""
    # Create sample data
    dates = pd.date_range("2020-01-01", "2020-12-31", freq="D")
    symbols = ["AAPL", "MSFT", "GOOGL"]

    # Create sample portfolio
    portfolio_data = []
    for date in dates:
        for symbol in symbols:
            portfolio_data.append(
                {"symbol": symbol, "date": date, "weight": np.random.normal(0, 0.1)}
            )

    portfolio = pd.DataFrame(portfolio_data)

    # Create sample returns
    net_returns = pd.Series(np.random.normal(0.001, 0.02, len(dates)), index=dates)

    # Create sample TA signals
    ta_signals = []
    for date in dates:
        for symbol in symbols:
            ta_signals.append(
                {
                    "symbol": symbol,
                    "date": date,
                    "rsi_signal": np.random.normal(0, 1),
                    "macd_signal": np.random.normal(0, 1),
                    "ta_composite": np.random.normal(0, 1),
                }
            )

    ta_signals_df = pd.DataFrame(ta_signals)

    # Create sample price data
    price_data = []
    for date in dates:
        for symbol in symbols:
            price_data.append(
                {"symbol": symbol, "date": date, "close": 100 + np.random.normal(0, 10)}
            )

    df = pd.DataFrame(price_data)

    # Initialize risk management
    risk_mgmt = AggressiveRiskManagement()

    # Run risk management
    results = risk_mgmt.run_complete_risk_management(df, ta_signals_df, portfolio, net_returns)

    print("Aggressive Risk Management Results:")
    if "error" not in results:
        metrics = results["metrics"]
        print(f"Original Volatility: {metrics['original_volatility']:.4f}")
        print(f"New Volatility: {metrics['new_volatility']:.4f}")
        print(f"Volatility Reduction: {metrics['volatility_reduction']:.2%}")
        print(f"Original Sharpe: {metrics['original_sharpe']:.4f}")
        print(f"New Sharpe: {metrics['new_sharpe']:.4f}")
        print(f"Sharpe Improvement: {metrics['sharpe_improvement']:.4f}")
    else:
        print(f"Error: {results['error']}")


if __name__ == "__main__":
    main()
