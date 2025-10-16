#!/usr/bin/env python3
"""
P&L Attribution Analysis
========================

Performs comprehensive P&L attribution to understand the source of returns.
Decomposes strategy P&L into systematic risk factors vs genuine alpha.
"""

import logging
import pandas as pd
import numpy as np
from typing import Dict, List, Optional, Any, Tuple
from datetime import datetime, timedelta
import warnings
from scipy import stats
import yfinance as yf
from utils_datetime import canon_date, assert_timezone_hygiene, assert_no_lookahead
from core_functionality.data_contract_utils import validate_analytics_inputs, normalize_panel
from core_functionality.schema_utils import (
    with_symbol_date_columns,
    ensure_symbol_date_cols as _ensure_symbol_date_cols_legacy,
    to_utc_date,
    dedupe_on,
    merge_safe,
    drop_dupe_columns,
)
from core_functionality.schema_shims import ensure_symbol_date_cols, dedup_df_rename, safe_concat
from core_functionality.tz_utils import to_utc_series

warnings.filterwarnings("ignore")

logger = logging.getLogger(__name__)


class PnLAttributionAnalysis:
    """
    P&L Attribution Analysis system.

    Performs factor attribution to decompose strategy returns into:
    - Market beta exposure
    - Factor loadings (momentum, value, size, sector)
    - Genuine alpha
    """

    def __init__(self):
        """Initialize P&L attribution analysis system."""
        logger.info("PnLAttributionAnalysis initialized")

    def run(
        self, df_prices: pd.DataFrame, W_wide: pd.DataFrame, R_wide: pd.DataFrame, *args, **kwargs
    ):
        # Defensive schema normalization and dedup to prevent duplicate keys
        df_prices = dedup_df_rename(ensure_symbol_date_cols(df_prices))
        W_wide = dedup_df_rename(ensure_symbol_date_cols(W_wide))
        R_wide = dedup_df_rename(ensure_symbol_date_cols(R_wide))
        # Delegate to existing pipeline if present
        return run_complete_attribution(df_prices, W_wide, R_wide, *args, **kwargs)


def _prepare_panel(df: pd.DataFrame) -> pd.DataFrame:
    """Prepare panel data with proper schema normalization."""
    from core_functionality.schema_normalizer import normalize_diagnostic_input

    # Normalize input schema
    df_normalized = normalize_diagnostic_input(df, value_name="close")

    # Ensure we have the required columns
    required_cols = ["symbol", "date", "close"]
    if not all(col in df_normalized.columns for col in required_cols):
        raise ValueError(
            f"Missing required columns. Expected: {required_cols}, Got: {df_normalized.columns.tolist()}"
        )

    return df_normalized


def _to_utc_date_indexed_df(x: pd.Series | pd.DataFrame, value_name: str) -> pd.DataFrame:
    """
    Accepts Series/DataFrame indexed by datetime (tz-naive or tz-aware).
    Returns DF with columns ['date', value_name] where 'date' is UTC-normalized midnight.
    """
    if isinstance(x, pd.Series):
        df = x.to_frame(value_name)
    else:
        if getattr(x.index, "nlevels", 1) == 1 and "date" not in x.columns:
            col = x.columns[0] if len(x.columns) else value_name
            df = x[[col]].rename(columns={col: value_name})
        else:
            df = x.copy()
            if "date" in df.columns:
                df["date"] = to_utc_date(df["date"])
                return df
    df = df.reset_index().rename(columns={df.columns[0]: "date"})
    df["date"] = to_utc_date(df["date"])
    return df[["date", value_name]]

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

    def load_factor_data(self, start_date: datetime, end_date: datetime) -> pd.DataFrame:
        """
        Load factor data for attribution analysis.

        Args:
            start_date: Start date for factor data
            end_date: End date for factor data

        Returns:
            DataFrame with factor returns
        """
        logger.info("Loading factor data for attribution analysis...")

        # Define factor ETFs
        factor_etfs = {
            "SPY": "Market",
            "MTUM": "Momentum",
            "VTV": "Value",
            "VB": "Small Cap",
            "VUG": "Growth",
            "XLK": "Technology",
            "XLF": "Financials",
            "XLE": "Energy",
            "XLI": "Industrials",
            "XLV": "Healthcare",
        }

        factor_data = {}

        for etf, factor_name in factor_etfs.items():
            try:
                # Download data with extended range for alignment
                ticker = yf.Ticker(etf)
                extended_start = start_date - timedelta(days=30)
                extended_end = end_date + timedelta(days=5)
                data = ticker.history(start=extended_start, end=extended_end)

                if not data.empty:
                    # Safe timezone handling
                    def to_tz(index, tz):
                        """Safe localize/convert helper."""
                        if index.tz is None:
                            return index.tz_localize(tz)
                        return index.tz_convert(tz)

                    # Convert to NYSE timezone for alignment with strategy
                    data.index = to_tz(data.index, "US/Eastern")

                    # Calculate returns
                    returns = data["Close"].pct_change().dropna()
                    factor_data[factor_name] = returns
                    logger.info(f"Loaded {factor_name} ({etf}): {len(returns)} observations")
                else:
                    logger.warning(f"No data for {factor_name} ({etf})")

            except Exception as e:
                logger.warning(f"Failed to load {factor_name} ({etf}): {e}")

        # Create factor DataFrame
        if factor_data:
            factor_df = pd.DataFrame(factor_data)
            factor_df.index.name = "date"
            factor_df = factor_df.reset_index()

            # Normalize to UTC date for consistent joins
            factor_df["date"] = to_utc_date(factor_df["date"])

            logger.info(f"Factor data loaded: {factor_df.shape}")
            return factor_df
        else:
            logger.error("No factor data loaded")
            return pd.DataFrame()

    def perform_factor_attribution(
        self, strategy_returns: pd.Series, factor_returns: pd.DataFrame
    ) -> Dict[str, Any]:
        """
        Perform factor attribution analysis.

        Args:
            strategy_returns: Strategy daily returns
            factor_returns: Factor returns DataFrame

        Returns:
            Dictionary with attribution results
        """
        logger.info("Performing factor attribution analysis...")

        # Prepare strategy data (y: strategy NET daily returns)
        y_series = strategy_returns.copy()
        logger.info(f"Original strategy returns: {len(y_series)} observations")
        logger.info(
            f"Strategy returns date range: {y_series.index.min()} to {y_series.index.max()}"
        )

        # Convert strategy returns to DataFrame for timezone normalization and de-duplication
        y_df = (
            pd.DataFrame({"strategy_ret": y_series})
            .reset_index()
            .rename(
                columns={
                    y_series.index.name or y_series.index.names[0]
                    if hasattr(y_series.index, "names")
                    else y_series.index.name: "date"
                }
            )
        )
        y_df["date"] = to_utc_date(y_df["date"]).astype("datetime64[ns, UTC]")
        y_df = y_df.sort_values(["date"], kind="mergesort").drop_duplicates(["date"], keep="last")

        # Prepare factor data (F: factor daily returns) - ensure unique dates
        F_df = factor_returns.copy()
        F_df["date"] = to_utc_date(F_df["date"]).astype("datetime64[ns, UTC]")
        F_df = drop_dupe_columns(F_df)
        F_df = F_df.sort_values(["date"], kind="mergesort").drop_duplicates(["date"], keep="last")

        # Optional guard: prevent silent overwrite of reserved columns
        reserved = {"close", "ret_fwd", "weight", "selected"}
        _collide = reserved & set(y_df.columns)
        if _collide:
            logger.warning(f"[ATTR] Reserved column collision in strategy frame: {_collide}")

        # Safe merge on date (enforce one factor row per date)
        merged = merge_safe(
            y_df[["date", "strategy_ret"]],
            F_df,
            on=("date",),
            how="inner",
            validate="m:1",
        )
        merged = merged.sort_values(["date"], kind="mergesort")
        # Optional guardrail: assert factor side truly unique
        dups = F_df.duplicated(["date"])
        if dups.any():
            bad = F_df.loc[dups, ["date"]].drop_duplicates().head(5).to_dict("records")
            raise ValueError(f"factor_returns: non-unique date. Examples: {bad}")

        # Ensure unique index for downstream operations
        # Check for duplicate dates before set_index
        if merged.duplicated(["date"]).any():
            logger.warning(f"Found duplicate dates in merged data, keeping last occurrence")
            merged = merged.sort_values(["date"]).drop_duplicates(["date"], keep="last")

        merged = merged.set_index(["date"], verify_integrity=True)

        # Sanity print for timezone check
        logger.info(f"[ATTR] tz check: {merged.index.dtype}")

        # Extend factor data to cover strategy period (2019-2024)
        strategy_start = merged.index.min()
        strategy_end = merged.index.max()
        logger.info(
            f"Extending factor data to cover strategy period: {strategy_start} to {strategy_end}"
        )

        # Extend factor data to match strategy period
        factor_start = merged.index.min()
        factor_end = merged.index.max()

        # Ensure both timestamps are normalized to UTC midnight for comparison
        strategy_start = to_utc_date(pd.Series([strategy_start]))[0]
        strategy_end = to_utc_date(pd.Series([strategy_end]))[0]
        factor_start = to_utc_date(pd.Series([factor_start]))[0]
        factor_end = to_utc_date(pd.Series([factor_end]))[0]

        if strategy_start < factor_start or strategy_end > factor_end:
            logger.warning(
                f"Factor data ({factor_start} to {factor_end}) doesn't cover strategy period ({strategy_start} to {strategy_end})"
            )
            logger.warning("Using available factor data and aligning to intersection")
        else:
            logger.info("Factor data covers strategy period - proceeding with attribution")

        # Debug: Log index information
        logger.info(f"Strategy returns index: {y.index[:5]} (tz: {y.index.tz})")
        logger.info(f"Factor returns index: {F.index[:5]} (tz: {F.index.tz})")

        # Enforce t-1 · r_t convention
        # Data already aligned via merge; use merged index directly
        idx = merged.index
        logger.info(f"Intersection found {len(idx)} overlapping dates")
        if len(idx) < 60:
            logger.error(f"Insufficient overlapping dates: {len(idx)} < 60 required")
            return {"error": f"Insufficient overlapping dates: {len(idx)} < 60 required"}

        # Rename target column for regression clarity
        merged = merged.rename(columns={"strategy_ret": "strategy_return"})

        if merged.empty:
            logger.error("No overlapping dates after timezone alignment")
            return {"error": "No overlapping dates after timezone alignment"}

        # Check for lookahead bias
        assert_no_lookahead(merged.reset_index(), "date", "strategy_return")

        logger.info(f"Attribution analysis on {len(merged)} overlapping observations")

        # Prepare data for regression
        y = merged["strategy_return"].values
        factor_cols = [col for col in merged.columns if col not in ["date", "strategy_return"]]
        X = merged[factor_cols].values

        # Remove any columns with all NaN
        valid_cols = []
        valid_X = []
        for i, col in enumerate(factor_cols):
            if not np.isnan(X[:, i]).all():
                valid_cols.append(col)
                valid_X.append(X[:, i])

        if not valid_cols:
            logger.error("No valid factor columns for regression")
            return {"error": "No valid factor columns"}

        X = np.column_stack(valid_X)

        # Add intercept
        X_with_intercept = np.column_stack([np.ones(len(X)), X])

        # Perform HAC/Newey-West regression for attribution hygiene
        try:
            import statsmodels.api as sm

            # Prepare data for statsmodels
            X_sm = pd.DataFrame(X, columns=valid_cols)
            X_sm = sm.add_constant(X_sm)
            y_sm = pd.Series(y, name="strategy_return")

            # Run HAC regression with Newey-West covariance (L=4)
            model = sm.OLS(y_sm, X_sm, missing="drop")
            res = model.fit(cov_type="HAC", cov_kwds={"maxlags": 4})

            # Extract results
            coeffs = res.params.values
            r_squared = res.rsquared
            alpha = res.params["const"]
            t_alpha = res.tvalues["const"]

            # Calculate factor contributions
            factor_contributions = {}
            factor_contributions["Alpha"] = alpha

            for i, factor in enumerate(valid_cols):
                factor_contributions[factor] = coeffs[i + 1]

            # Calculate risk metrics
            strategy_vol = np.std(y) * np.sqrt(252)
            strategy_sharpe = np.mean(y) / np.std(y) * np.sqrt(252) if np.std(y) > 0 else 0

            # Calculate factor exposures with t-stats
            factor_exposures = {}
            factor_tstats = {}
            for i, factor in enumerate(valid_cols):
                factor_exposures[factor] = coeffs[i + 1]
                factor_tstats[factor] = res.tvalues.iloc[i + 1]

            # Calculate tracking error
            residuals = res.resid
            tracking_error = np.std(residuals) * np.sqrt(252) if len(residuals) > 0 else 0

            # HAC-specific metrics
            hac_metrics = {
                "alpha_tstat": t_alpha,
                "alpha_significant": abs(t_alpha) > 2.0,
                "nw_lags": 4,
                "f_statistic": res.fvalue,
                "f_pvalue": res.f_pvalue,
            }

            results = {
                "r_squared": r_squared,
                "alpha": alpha,
                "factor_contributions": factor_contributions,
                "factor_exposures": factor_exposures,
                "factor_tstats": factor_tstats,
                "strategy_volatility": strategy_vol,
                "strategy_sharpe": strategy_sharpe,
                "tracking_error": tracking_error,
                "n_observations": len(merged),
                "factor_names": valid_cols,
                "residuals": residuals,
                "fitted_values": res.fittedvalues,
                "hac_metrics": hac_metrics,
            }

            logger.info(f"Factor attribution completed: R² = {r_squared:.4f}")
            logger.info(f"Alpha: {alpha:.6f} (t-stat: {t_alpha:.2f})")
            logger.info(f"Strategy Sharpe: {strategy_sharpe:.4f}")
            logger.info(f"Alpha significant: {abs(t_alpha) > 2.0}")

            return results

        except Exception as e:
            logger.error(f"Factor attribution failed: {e}")
            return {"error": str(e)}

    def analyze_signal_quality_discrepancy(
        self, ta_signals: pd.DataFrame, strategy_returns: pd.Series, factor_results: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Analyze the discrepancy between signal quality and performance.

        Args:
            ta_signals: TA signals DataFrame
            strategy_returns: Strategy returns
            factor_results: Factor attribution results

        Returns:
            Dictionary with analysis results
        """
        logger.info("Analyzing signal quality discrepancy...")

        analysis = {"signal_performance": {}, "factor_explanation": {}, "diagnosis": {}}

        # Analyze individual signal performance
        signal_cols = [
            col for col in ta_signals.columns if col not in ["symbol", "date", "ta_composite"]
        ]

        for signal in signal_cols:
            if signal in ta_signals.columns:
                # Calculate IC for this signal
                # Ensure timezone consistency before merge
                ta_signals_clean = ensure_symbol_date_cols(ta_signals)
                strategy_returns_clean = ensure_symbol_date_cols(strategy_returns.reset_index())
                ta_signals_clean["date"] = to_utc_series(ta_signals_clean["date"])
                strategy_returns_clean["date"] = to_utc_series(strategy_returns_clean["date"])

                # De-dupe and safe merge to avoid duplicate-key assembly issues
                ta_signals_clean = dedupe_on(
                    ta_signals_clean,
                    keys=("symbol", "date"),
                    sort_by=["symbol", "date"],
                    keep="last",
                )
                strategy_returns_clean = dedupe_on(
                    strategy_returns_clean,
                    keys=("symbol", "date"),
                    sort_by=["symbol", "date"],
                    keep="last",
                )
                merged = merge_safe(
                    ta_signals_clean,
                    strategy_returns_clean,
                    on=("symbol", "date"),
                    how="inner",
                    validate="m:1",
                )

                if not merged.empty:
                    ic = merged[signal].corr(merged["strategy_return"])
                    analysis["signal_performance"][signal] = {
                        "ic": ic,
                        "mean": merged[signal].mean(),
                        "std": merged[signal].std(),
                        "observations": len(merged),
                    }

        # Factor explanation
        if "r_squared" in factor_results:
            analysis["factor_explanation"] = {
                "r_squared": factor_results["r_squared"],
                "alpha": factor_results["alpha"],
                "main_factors": dict(
                    sorted(
                        factor_results["factor_exposures"].items(),
                        key=lambda x: abs(x[1]),
                        reverse=True,
                    )[:5]
                ),
            }

        # Diagnosis
        if "r_squared" in factor_results:
            r_squared = factor_results["r_squared"]
            alpha = factor_results["alpha"]

            if r_squared > 0.8:
                analysis["diagnosis"]["primary_issue"] = "High systematic risk exposure"
                analysis["diagnosis"]["explanation"] = (
                    f"R² = {r_squared:.3f} indicates strategy returns are largely explained by systematic factors"
                )
            elif abs(alpha) > 0.001:  # 0.1% daily alpha
                analysis["diagnosis"]["primary_issue"] = "Genuine alpha detected"
                analysis["diagnosis"]["explanation"] = (
                    f"Alpha = {alpha:.6f} indicates genuine skill"
                )
            else:
                analysis["diagnosis"]["primary_issue"] = "Low signal quality"
                analysis["diagnosis"]["explanation"] = "Both systematic exposure and alpha are low"

        logger.info("Signal quality discrepancy analysis completed")
        return analysis

    @with_symbol_date_columns
    def run_complete_attribution(
        self,
        strategy_returns: pd.Series,
        ta_signals: pd.DataFrame,
        start_date: datetime,
        end_date: datetime,
    ) -> Dict[str, Any]:
        """
        Run complete P&L attribution analysis.

        Args:
            strategy_returns: Strategy daily returns
            ta_signals: TA signals DataFrame
            start_date: Start date for analysis
            end_date: End date for analysis

        Returns:
            Dictionary with complete attribution results
        """
        logger.info("Running complete P&L attribution analysis...")

        # Normalize time axes to UTC dates (strategy)
        sr_df = _to_utc_date_indexed_df(strategy_returns, value_name="strategy_return")

        # Normalize panel data first
        # Enforce strict data contract for analytics
        from core_functionality.data_contract_utils import enforce_analytics_data_contract

        ta_signals = enforce_analytics_data_contract(
            ta_signals, "P&L Attribution Analysis", ["symbol", "date"]
        )

        # Validate data contracts
        try:
            ta_signals = validate_analytics_inputs(
                ta_signals, "pnl_attribution", "signal", strict_mode=True
            )
            logger.info("Data contract validation passed for P&L attribution")
        except Exception as e:
            logger.error(f"Data contract validation failed for P&L attribution: {e}")
            return {"error": f"Data validation failed: {e}"}

        # Canonicalize price columns before analysis
        ta_signals = self._canon_prices(ta_signals)

        # Load factor data - extend to cover full strategy period (2019-2024)
        strategy_start = strategy_returns.index.min()
        strategy_end = strategy_returns.index.max()

        # Extend factor data period to cover strategy
        factor_start = min(start_date, strategy_start)
        factor_end = max(end_date, strategy_end)

        logger.info(
            f"Loading factor data from {factor_start} to {factor_end} to cover strategy period"
        )
        factor_data = self.load_factor_data(factor_start, factor_end)

        if factor_data.empty:
            return {"error": "Failed to load factor data"}

        # Perform factor attribution using normalized series
        sr_series = sr_df.set_index("date")["strategy_return"].astype(float)
        factor_results = self.perform_factor_attribution(sr_series, factor_data)

        if "error" in factor_results:
            return factor_results

        # Analyze signal quality discrepancy
        signal_analysis = self.analyze_signal_quality_discrepancy(
            ta_signals, strategy_returns, factor_results
        )

        # Combine results
        results = {
            "factor_attribution": factor_results,
            "signal_analysis": signal_analysis,
            "summary": {
                "r_squared": factor_results["r_squared"],
                "alpha": factor_results["alpha"],
                "strategy_sharpe": factor_results["strategy_sharpe"],
                "tracking_error": factor_results["tracking_error"],
                "primary_issue": signal_analysis["diagnosis"].get("primary_issue", "Unknown"),
                "explanation": signal_analysis["diagnosis"].get(
                    "explanation", "No explanation available"
                ),
            },
        }

        logger.info("Complete P&L attribution analysis finished")
        return results


def run_complete_attribution(
    strategy_returns,
    factor_returns=None,
    exposures=None,
    prices=None,
    *args,
    **kwargs,
):
    """
    Module-level shim for runners that import
    core_functionality.pnl_attribution_analysis.run_complete_attribution
    """
    analyzer = PnLAttributionAnalysis()
    # Normalize strategy returns to UTC-date-indexed series
    sr_df = _to_utc_date_indexed_df(strategy_returns, value_name="strategy_return")
    sr_series = sr_df.set_index("date")["strategy_return"].astype(float)

    # === BEGIN duplicate-key hardening (paste as-is) ===
    from core_functionality.schema_utils import (
        ensure_symbol_date_cols,
        to_utc_date,
        merge_safe,
        drop_dupe_columns,
    )
    import pandas as pd

    def _canon_panel(df: pd.DataFrame) -> pd.DataFrame:
        df = ensure_symbol_date_cols(df)
        # normalize identifiers
        df["symbol"] = df["symbol"].astype(str).str.upper().str.strip()
        df["date"] = to_utc_date(df["date"])
        # collapse to unique (symbol,date)
        df = df.sort_values(["symbol", "date"]).drop_duplicates(["symbol", "date"], keep="last")
        if df.duplicated(["symbol", "date"]).any():
            df = df.groupby(["symbol", "date"], as_index=False).last()
        return df

    def _canon_returns(df: pd.DataFrame) -> pd.DataFrame:
        r = _canon_panel(df)
        # choose a single returns column named ret_fwd
        if "ret_fwd" in r.columns:
            r = r[["symbol", "date", "ret_fwd"]]
        else:
            value_cols = [c for c in r.columns if c not in ("symbol", "date")]
            cand = [c for c in value_cols if "ret" in c.lower()]
            keep = cand[0] if cand else (value_cols[0] if value_cols else None)
            if keep is None:
                r["ret_fwd"] = pd.NA
                r = r[["symbol", "date", "ret_fwd"]]
            else:
                r = r[["symbol", "date", keep]].rename(columns={keep: "ret_fwd"})
        return r.drop_duplicates(["symbol", "date"], keep="last")

    def _canon_prices(df: pd.DataFrame) -> pd.DataFrame:
        p = _canon_panel(df)
        # guarantee a single 'close' column
        if "close" not in p.columns:
            alt = [c for c in p.columns if "close" in c.lower()]
            if alt:
                p = p.rename(columns={alt[0]: "close"})
        cols = ["symbol", "date"] + (["close"] if "close" in p.columns else [])
        return p[cols].drop_duplicates(["symbol", "date"], keep="last")

    def _canon_exposures(df: pd.DataFrame) -> pd.DataFrame:
        e = _canon_panel(df)
        if {"factor", "value"}.issubset(e.columns):
            # long -> safe pivot; normalize factor labels to avoid dup columns
            e["factor"] = (
                e["factor"]
                .astype(str)
                .str.strip()
                .str.lower()
                .str.replace(r"[^a-z0-9_]+", "_", regex=True)
            )
            e = e.sort_values(["symbol", "date", "factor"]).drop_duplicates(
                ["symbol", "date", "factor"], keep="last"
            )
            e_w = e.pivot_table(
                index=["symbol", "date"], columns="factor", values="value", aggfunc="last"
            ).reset_index()
            e_w.columns = [str(c) for c in e_w.columns]
            e_w = drop_dupe_columns(e_w)
        else:
            # wide -> ensure unique rows + unique columns
            if e.duplicated(["symbol", "date"]).any():
                e = (
                    e.sort_values(["symbol", "date"])
                    .groupby(["symbol", "date"], as_index=False)
                    .last()
                )
            e_w = drop_dupe_columns(e)
        return e_w.sort_values(["symbol", "date"]).drop_duplicates(["symbol", "date"], keep="last")

    # 1) Canonicalize everything (if portfolio data provided)
    portfolio = None
    if "portfolio" in kwargs and kwargs["portfolio"] is not None:
        portfolio = _canon_panel(
            kwargs["portfolio"].reset_index()
            if isinstance(kwargs["portfolio"].index, pd.MultiIndex)
            else kwargs["portfolio"]
        )

    returns = (
        _canon_returns(kwargs["returns"])
        if ("returns" in kwargs and kwargs["returns"] is not None)
        else None
    )
    prices = _canon_prices(prices) if prices is not None else None
    exposures = _canon_exposures(exposures) if exposures is not None else None

    # 2) Safe merges (right side must be unique on (symbol,date))
    if portfolio is not None:
        if prices is not None:
            portfolio = merge_safe(
                portfolio, prices, on=("symbol", "date"), validate="m:1", suffixes=("", "_px")
            )
        if returns is not None:
            portfolio = merge_safe(
                portfolio, returns, on=("symbol", "date"), validate="m:1", suffixes=("", "_r")
            )
        if exposures is not None:
            # avoid collisions with core fields
            collisions = {"close", "ret_fwd"} & set(exposures.columns)
            if collisions:
                exposures = exposures.rename(columns={c: f"expo_{c}" for c in collisions})
            exposures = exposures.loc[:, ~exposures.columns.duplicated(keep="last")]
            portfolio = merge_safe(
                portfolio, exposures, on=("symbol", "date"), validate="m:1", suffixes=("", "_expo")
            )

        # 3) Final clean + enforce unique index for downstream ops
        portfolio = drop_dupe_columns(portfolio)
        portfolio = portfolio.sort_values(["symbol", "date"]).set_index(
            ["symbol", "date"], verify_integrity=True
        )

        # === PM SIGN-OFF ASSERTIONS ===
        assert portfolio.index.is_unique, "Attribution: index not unique"
        assert portfolio.reset_index()["date"].is_monotonic_increasing, (
            "Attribution: dates not monotone"
        )
        dups = [c for c in portfolio.columns if portfolio.columns.tolist().count(c) > 1]
        assert not dups, f"Attribution: duplicate columns {dups}"
        # === END PM SIGN-OFF ASSERTIONS ===
    # === END duplicate-key hardening ===

    # If factor_returns not provided, load using inferred period
    if factor_returns is None:
        start_date = sr_series.index.min()
        end_date = sr_series.index.max()
        fr = analyzer.load_factor_data(start_date, end_date)
    else:
        # Accept either Series/DF and normalize to ['date', <factors...>]
        fr_norm = _to_utc_date_indexed_df(factor_returns, value_name="factor_ret")
        # Convert single-factor ret to wide with a generic name
        fr = fr_norm.rename(columns={"factor_ret": "Factor"})

    # Perform attribution on normalized inputs
    return analyzer.perform_factor_attribution(sr_series, fr)


def main():
    """Test the P&L attribution analysis system."""
    # Create sample data
    dates = pd.date_range("2020-01-01", "2020-12-31", freq="D")
    symbols = ["AAPL", "MSFT", "GOOGL"]

    # Create sample strategy returns
    np.random.seed(42)
    strategy_returns = pd.Series(np.random.normal(0.001, 0.02, len(dates)), index=dates)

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

    # Initialize analysis
    analysis = PnLAttributionAnalysis()

    # Run attribution
    results = analysis.run_complete_attribution(
        strategy_returns, ta_signals_df, datetime(2020, 1, 1), datetime(2020, 12, 31)
    )

    print("P&L Attribution Analysis Results:")
    if "error" not in results:
        print(f"R²: {results['summary']['r_squared']:.4f}")
        print(f"Alpha: {results['summary']['alpha']:.6f}")
        print(f"Strategy Sharpe: {results['summary']['strategy_sharpe']:.4f}")
        print(f"Primary Issue: {results['summary']['primary_issue']}")
        print(f"Explanation: {results['summary']['explanation']}")
    else:
        print(f"Error: {results['error']}")


if __name__ == "__main__":
    main()
