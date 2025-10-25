#!/usr/bin/env python3
"""
Three-Month TA-Only Backtest
Runs a focused 3-month backtest to evaluate recent performance.
"""

import contextlib
import logging
import os
import sys
from datetime import datetime, timedelta

import pandas as pd

# Add the current directory to Python path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from core_functionality.ta_only_backtest import TAOnlyBacktest

# Configure logging with UTF-8 encoding
logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

# Force UTF-8 encoding for console output
if hasattr(sys.stdout, "reconfigure"):
    with contextlib.suppress(Exception):
        sys.stdout.reconfigure(encoding="utf-8")


# --- TZ utilities (engine) ------------------------------------
def _to_utc(ts):
    """Convert timestamp to UTC timezone-aware."""
    t = pd.Timestamp(ts)
    return t.tz_localize("UTC") if t.tzinfo is None else t.tz_convert("UTC")


def _idx_to_utc(x):
    """Return a copy with UTC tz-aware DatetimeIndex."""
    if x is None:
        return None
    if hasattr(x, "index"):
        idx = x.index
        # Only apply timezone operations to DatetimeIndex
        if isinstance(idx, pd.DatetimeIndex):
            x = x.copy()
            if getattr(idx, "tz", None) is None:
                x.index = idx.tz_localize("UTC")
            else:
                x.index = idx.tz_convert("UTC")
    return x


def _idx_utc(df):
    """Normalize DataFrame/Series index to UTC timezone-aware."""
    if df is None or df.empty:
        return df

    idx = df.index
    # Only apply timezone operations to DatetimeIndex
    if isinstance(idx, pd.DatetimeIndex):
        if getattr(idx, "tz", None) is None:
            df.index = idx.tz_localize("UTC")
        else:
            df.index = idx.tz_convert("UTC")
    return df


def _to_utc_aware(ts):
    """Convert timestamp to UTC timezone-aware."""
    ts = pd.Timestamp(ts)
    return ts.tz_localize("UTC") if ts.tzinfo is None else ts.tz_convert("UTC")


def _align_index_utc(df_like):
    """Ensure DataFrame/Series index is UTC timezone-aware."""
    if df_like is None or df_like.empty:
        return df_like

    idx = df_like.index
    # Only apply timezone operations to DatetimeIndex
    if isinstance(idx, pd.DatetimeIndex):
        if getattr(idx, "tz", None) is None:
            df_like.index = idx.tz_localize("UTC")
        else:
            df_like.index = idx.tz_convert("UTC")
    return df_like


def _has_data(x):
    """Check if data structure has meaningful data."""
    try:
        return (x is not None) and (len(x) > 0)
    except Exception:
        return False


def _safe_attribution(portfolio_rets: pd.Series, bench_rets: pd.Series | None):
    """Robust P&L attribution that never fails the whole run."""
    out = {"status": "error", "reason": "not computed"}
    try:
        if portfolio_rets is None or portfolio_rets.empty:
            out["reason"] = "empty portfolio returns window"
            return out
        y = portfolio_rets.fillna(0.0).astype(float)

        if bench_rets is not None and not bench_rets.empty:
            x = bench_rets.reindex(y.index).fillna(0.0).astype(float)
            # simple OLS
            import numpy as np

            X = np.vstack([np.ones_like(x.values), x.values]).T
            beta = np.linalg.lstsq(X, y.values, rcond=None)[0]
            alpha = float(beta[0])
            mkt = float(beta[1])
            resid = y.values - X @ beta
            r2 = 1.0 - float((resid**2).sum() / ((y.values - y.values.mean()) ** 2).sum() + 1e-12)
        else:
            alpha = float(y.mean())
            mkt = float("nan")
            r2 = float("nan")

        # daily Sharpe (assume 252)
        import numpy as np

        mu, sd = float(y.mean()), float(y.std(ddof=1))
        strat_sharpe = float(np.sqrt(252.0) * mu / (sd + 1e-12))

        out = {
            "status": "ok",
            "alpha": alpha,
            "beta": mkt,
            "r_squared": r2,
            "strategy_sharpe": strat_sharpe,
        }
        return out
    except Exception as e:
        out["reason"] = f"{type(e).__name__}: {e}"
        return out


def _take(d, *candidates, default=None):
    """Get first available value from candidates in dict."""
    for k in candidates:
        if k in d and d[k] is not None:
            return d[k]
    return default


def run_configurable_backtest(config_name_or_object="3_month", debug_save_intermediates=False):
    """Run a configurable TA-only backtest.

    Args:
        config_name_or_object: Either a string config name or a BacktestConfig object
        debug_save_intermediates: Save intermediate series for debugging
    """
    # Initialize result structure
    result = {
        "status": "ok",
        "config_name": None,
        "eval_start": None,
        "eval_end": None,
        "total_return": 0.0,
        "sharpe_ratio": 0.0,
        "max_drawdown": 0.0,
        "win_rate": 0.0,
        "avg_turnover": 0.0,
        "net_gross_ratio": 0.0,
        "cost_bias_bps": 0.0,
        "effective_breadth": 0.0,
        "max_cluster_share": 0.0,
        "composite_ic": 0.0,
        "signal_stability": 0.0,
        "sector_metrics": {},
        "attribution": {},
        "guardrails": {},
        "kelly": {},
        "errors": [],
    }

    try:
        # Handle both string config names and BacktestConfig objects
        if isinstance(config_name_or_object, str):
            config_name = config_name_or_object
            logger.info(f"Starting configurable TA-only backtest with config: {config_name}")

            # Load configuration
            try:
                from core_functionality.backtest_config import BacktestConfigManager

                config_manager = BacktestConfigManager()
                config = config_manager.get_config(config_name)

                if not config:
                    logger.warning(f"Configuration '{config_name}' not found, using default")
                    config = config_manager.get_config("default")

                if not config:
                    raise RuntimeError("No valid configuration available")

            except ImportError:
                logger.warning("Configuration system not available, using hardcoded values")
                # Fallback to hardcoded configuration
                end_date = datetime.now(datetime.UTC)
                data_start_date = end_date - timedelta(days=180)
                eval_start_date = end_date - timedelta(days=90)
                symbols = [
                    "RELIANCE",
                    "TCS",
                    "HDFCBANK",
                    "INFY",
                    "HINDUNILVR",
                    "ICICIBANK",
                    "KOTAKBANK",
                    "ITC",
                    "SBIN",
                    "BHARTIARTL",
                ]
                calculated_dates = {
                    "start_date": data_start_date,
                    "end_date": end_date,
                    "eval_start_date": eval_start_date,
                    "eval_end_date": end_date,
                }

                # Create a minimal config object for compatibility
                class MinimalConfig:
                    def __init__(self):
                        self.config_name = "hardcoded"
                        self.description = "Hardcoded fallback configuration"
                        self.parameters = type(
                            "Params",
                            (),
                            {
                                "target_volatility": 0.0007,
                                "enable_vol_targeting": True,
                                "bps_cost": 5.0,
                            },
                        )()
                        self.universe = type("Universe", (), {"universe_type": "hardcoded"})()

                config = MinimalConfig()
        else:
            # Direct BacktestConfig object
            config = config_name_or_object
            logger.info(
                f"Starting configurable TA-only backtest with provided config: {config.config_name}"
            )

        # Set config name in result
        result["config_name"] = config.config_name

        # Validate configuration
        if hasattr(config, "validate") and not config.validate():
            raise RuntimeError("Configuration validation failed")

        # Calculate dates and get symbols
        if hasattr(config, "calculate_dates") and hasattr(config, "get_symbols"):
            calculated_dates = config.calculate_dates()
            symbols = config.get_symbols()

            logger.info(f"Using configuration: {config.config_name}")
            logger.info(f"Description: {config.description}")
            logger.info(f"Data period: {calculated_dates['data_period_days']} days")
            logger.info(f"Evaluation period: {calculated_dates['eval_period_days']} days")
            logger.info(f"Universe: {config.universe.universe_type} ({len(symbols)} symbols)")
        else:
            # Fallback for hardcoded config
            end_date = datetime.now(datetime.UTC)
            data_start_date = end_date - timedelta(days=180)
            eval_start_date = end_date - timedelta(days=90)
            symbols = [
                "RELIANCE",
                "TCS",
                "HDFCBANK",
                "INFY",
                "HINDUNILVR",
                "ICICIBANK",
                "KOTAKBANK",
                "ITC",
                "SBIN",
                "BHARTIARTL",
            ]
            calculated_dates = {
                "start_date": data_start_date,
                "end_date": end_date,
                "eval_start_date": eval_start_date,
                "eval_end_date": end_date,
            }

        # Normalize all dates to UTC timezone-aware
        start_dt = _to_utc(calculated_dates["start_date"])
        end_dt = _to_utc(calculated_dates["end_date"])
        eval_start_dt = _to_utc(calculated_dates["eval_start_date"])
        eval_end_dt = _to_utc(calculated_dates["eval_end_date"])

        result["eval_start"] = str(eval_start_dt)
        result["eval_end"] = str(eval_end_dt)

        # Initialize backtest with UTC timezone-aware dates
        backtest = TAOnlyBacktest(
            symbols=symbols,
            start_date=start_dt,
            end_date=end_dt,
            target_vol=config.parameters.target_volatility if "config" in locals() else 0.0007,
            enable_vol_targeting=config.parameters.enable_vol_targeting
            if "config" in locals()
            else True,
            bps_cost=config.parameters.bps_cost if "config" in locals() else 5.0,
            cluster_cap=config.parameters.cluster_cap if "config" in locals() else 0.25,
        )

        # CRITICAL: Apply comprehensive timezone normalization at engine entry point
        # This prevents all downstream timezone comparison errors
        logger.info("Applying comprehensive timezone normalization at engine entry point...")

        # Normalize all time inputs to UTC
        start_dt = _to_utc(start_dt)
        end_dt = _to_utc(end_dt)
        eval_start_dt = _to_utc(eval_start_dt)
        eval_end_dt = _to_utc(eval_end_dt)

        logger.info(f"Normalized dates to UTC: start={start_dt}, end={end_dt}")
        logger.info(f"Evaluation period: {eval_start_dt} to {eval_end_dt}")

        # Run backtest
        results = backtest.run_ta_backtest()

        # CRITICAL: Normalize all time-indexed data to UTC before any slicing/joins
        logger.info("Normalizing all time-indexed data to UTC...")

        # Ensure pandas is available in this scope
        import pandas as pd

        # Apply _idx_to_utc to all DataFrames/Series in results
        for key, value in results.items():
            if isinstance(value, (pd.DataFrame, pd.Series)):
                results[key] = _idx_to_utc(value)
                logger.debug(f"Normalized {key} index to UTC")

        # Normalize timezone for all time-indexed data
        logger.info("Normalizing timezone for all data...")

        # Filter portfolio to evaluation period with proper timezone handling
        portfolio = results.get("portfolio", pd.DataFrame())
        exposure_log = []  # Track exposure for debugging

        if _has_data(portfolio) and "date" in portfolio.columns:
            # Convert date column to UTC timezone-aware for comparison
            portfolio["date"] = pd.to_datetime(portfolio["date"])
            portfolio["date"] = (
                portfolio["date"].dt.tz_localize("UTC")
                if portfolio["date"].dt.tz is None
                else portfolio["date"].dt.tz_convert("UTC")
            )
            portfolio_eval = portfolio[portfolio["date"] >= eval_start_dt].copy()
            results["portfolio"] = portfolio_eval

            # Track exposure for each rebalance date
            if "weight" in portfolio_eval.columns:
                for date in portfolio_eval["date"].unique():
                    day_weights = portfolio_eval[portfolio_eval["date"] == date]["weight"]
                    gross = float(day_weights.abs().sum())
                    nonzero = int((day_weights.abs() > 1e-9).sum())
                    exposure_log.append({"date": date, "gross": gross, "names": nonzero})

            # Debug: save intermediate series if requested
            if debug_save_intermediates:
                portfolio_eval.to_csv("debug_portfolio.csv")
                logger.info("Saved debug portfolio to debug_portfolio.csv")

        # Filter TA signals to evaluation period with proper timezone handling
        ta_signals = results.get("ta_signals", pd.DataFrame())
        if _has_data(ta_signals) and "date" in ta_signals.columns:
            # Convert date column to UTC timezone-aware for comparison
            ta_signals["date"] = pd.to_datetime(ta_signals["date"])
            ta_signals["date"] = (
                ta_signals["date"].dt.tz_localize("UTC")
                if ta_signals["date"].dt.tz is None
                else ta_signals["date"].dt.tz_convert("UTC")
            )
            ta_signals_eval = ta_signals[ta_signals["date"] >= eval_start_dt].copy()
            results["ta_signals"] = ta_signals_eval

            # Debug: save intermediate series if requested
            if debug_save_intermediates:
                ta_signals_eval.to_csv("debug_signals.csv")
                logger.info("Saved debug signals to debug_signals.csv")

        # Recalculate signal analysis for evaluation period only
        if _has_data(ta_signals_eval):
            logger.info("Recalculating signal analysis for evaluation period...")
            signal_analysis_eval = backtest._analyze_signal_quality(
                ta_signals_eval, results.get("data", pd.DataFrame())
            )
            # Preserve both full-period and evaluation-period signal analysis
            results["signal_analysis_eval"] = signal_analysis_eval
            # Keep the original signal_analysis for the full period

        # Extract metrics with robust fallback handling
        metrics = results.get("metrics", {})
        signal_analysis = results.get("signal_analysis", {})

        # Calculate exposure summary
        exposure_summary = {"avg_gross": 0.0, "avg_names": 0.0, "zero_gross_days": 0}
        if exposure_log:
            import pandas as pd

            exp_df = pd.DataFrame(exposure_log).set_index("date")
            exposure_summary = {
                "avg_gross": float(exp_df["gross"].mean()) if not exp_df.empty else 0.0,
                "avg_names": float(exp_df["names"].mean()) if not exp_df.empty else 0.0,
                "zero_gross_days": int((exp_df["gross"] < 1e-9).sum()) if not exp_df.empty else 0,
            }

        # Safe P&L attribution
        portfolio_returns = results.get("portfolio_returns", pd.Series())
        benchmark_returns = results.get("benchmark_returns", pd.Series())

        # Fix timezone issues for attribution
        def _utc_index(x):
            if x is None or x.empty:
                return x
            if x.index.tz is None:
                x = x.copy()
                x.index = x.index.tz_localize("UTC")
            else:
                x = x.copy()
                x.index = x.index.tz_convert("UTC")
            return x

        portfolio_rets = _utc_index(portfolio_returns)
        benchmark_rets = _utc_index(benchmark_returns)

        try:
            attribution_dict = _safe_attribution(portfolio_rets, benchmark_rets)
        except Exception as e:
            attribution_dict = {"status": "error", "reason": f"{type(e).__name__}: {e}"}

        # IC Ablation Diagnostics (if data is available)
        ic_ablation_results = {}
        try:
            from core_functionality.ic_ablation_diagnostics import run_ic_ablation_on_backtest_data

            ic_ablation_results = run_ic_ablation_on_backtest_data(results)
            logger.info("IC ablation diagnostics completed")
        except Exception as e:
            logger.warning(f"IC ablation diagnostics failed: {e}")
            ic_ablation_results = {"error": str(e)}

        # Populate structured result with standardized keys
        result.update(
            {
                "status": "ok",
                "config_name": getattr(config, "config_name", "cli_custom"),
                "start_date": str(start_dt),
                "end_date": str(end_dt),
                # KPIs (decimals for % fields)
                "total_return": float(
                    _take(
                        metrics, "total_return", "portfolio_return", "total_return_pct", default=0.0
                    )
                ),
                "sharpe_ratio": float(
                    _take(metrics, "sharpe_ratio", "sharpe", "strategy_sharpe", default=0.0)
                ),
                "max_drawdown": float(_take(metrics, "max_drawdown", "max_dd", default=0.0)),
                "win_rate": float(_take(metrics, "win_rate", "winrate", default=0.0)),
                # Costs & risk
                "avg_turnover": float(_take(metrics, "avg_turnover", "turnover", default=0.0)),
                "net_gross_ratio": float(
                    _take(metrics, "net_gross_ratio", "net_gross", default=0.0)
                ),
                "cost_bias_bps": float(_take(metrics, "cost_bias", "cost_bias_bps", default=0.0)),
                "effective_breadth": float(
                    _take(metrics, "effective_breadth", "breadth", default=0.0)
                ),
                "max_cluster_share": (
                    float(_take(metrics, "max_cluster_share", "cluster_share", default=0.0))
                    if _take(metrics, "max_cluster_share", "cluster_share", default=None)
                    is not None
                    else None
                ),
                # Signals
                "composite_ic": float(_take(signal_analysis, "composite_ic", "ic", default=0.0)),
                "signal_stability": float(
                    _take(signal_analysis, "signal_stability", "stability", default=0.0)
                ),
                # Optional detail
                "attribution": attribution_dict,
                "sector_metrics": results.get("sector_metrics", {}),
                "exposure_summary": exposure_summary,
                "ic_ablation": ic_ablation_results,
                "errors": result.get("errors", []),
            }
        )

        # Degenerate run tripwire
        if exposure_summary.get("avg_gross", 0.0) < 1e-3:
            raise RuntimeError(
                f"Degenerate portfolio: avg gross < 0.1% — check masks/vol-scaling/alignments. Exposure summary: {exposure_summary}"
            )

        logger.info("3-month backtest completed successfully!")
        logger.info("=" * 80)
        logger.info("3-MONTH TA-ONLY BACKTEST RESULTS")
        logger.info("=" * 80)

        logger.info(
            f"Evaluation Period: {eval_start_dt.strftime('%Y-%m-%d')} to {eval_end_dt.strftime('%Y-%m-%d')}"
        )

        logger.info(
            f"Total Return: {result['total_return']:.4f} ({result['total_return'] * 100:.2f}%)"
        )
        logger.info(f"Sharpe Ratio: {result['sharpe_ratio']:.4f}")
        logger.info(
            f"Max Drawdown: {result['max_drawdown']:.4f} ({result['max_drawdown'] * 100:.2f}%)"
        )
        logger.info(f"Win Rate: {result['win_rate']:.4f} ({result['win_rate'] * 100:.2f}%)")
        logger.info(
            f"Average Turnover: {result['avg_turnover']:.4f} ({result['avg_turnover'] * 100:.2f}%)"
        )
        logger.info(f"Net/Gross Ratio: {result['net_gross_ratio']:.4f}")
        logger.info(f"Cost Bias: {result['cost_bias_bps']:.4f} bps")

        logger.info(f"Composite IC: {result['composite_ic']:.4f}")
        logger.info(f"Signal Stability: {result['signal_stability']:.4f}")
        logger.info(f"Effective Breadth: {result['effective_breadth']:.2f}")
        logger.info(f"Max Cluster Share: {result['max_cluster_share']:.4f}")

        # Top signals
        feature_ics = signal_analysis.get("feature_ics", {})
        if feature_ics:
            logger.info("Top 5 Signals by IC:")
            # Filter out NaN values and convert to float
            valid_ics = {k: float(v) if pd.notna(v) else 0.0 for k, v in feature_ics.items()}
            top_signals = sorted(valid_ics.items(), key=lambda x: abs(x[1]), reverse=True)[:5]
            for signal, ic in top_signals:
                logger.info(f"  {signal}: {ic:.4f}")

        # Risk management results
        risk_management = results.get("risk_management_results", {})
        if "metrics" in risk_management:
            risk_metrics = risk_management["metrics"]

            # Handle NaN values in risk metrics
            original_volatility = risk_metrics.get("original_volatility", 0)
            original_volatility = original_volatility if pd.notna(original_volatility) else 0.0

            new_volatility = risk_metrics.get("new_volatility", 0)
            new_volatility = new_volatility if pd.notna(new_volatility) else 0.0

            # Handle more NaN values in risk metrics
            volatility_reduction = risk_metrics.get("volatility_reduction", 0)
            volatility_reduction = volatility_reduction if pd.notna(volatility_reduction) else 0.0

            original_sharpe = risk_metrics.get("original_sharpe", 0)
            original_sharpe = original_sharpe if pd.notna(original_sharpe) else 0.0

            new_sharpe = risk_metrics.get("new_sharpe", 0)
            new_sharpe = new_sharpe if pd.notna(new_sharpe) else 0.0

            sharpe_improvement = risk_metrics.get("sharpe_improvement", 0)
            sharpe_improvement = sharpe_improvement if pd.notna(sharpe_improvement) else 0.0

            scale_ratio = risk_metrics.get("scale_ratio", 0)
            scale_ratio = scale_ratio if pd.notna(scale_ratio) else 0.0

            mean_ratio = risk_metrics.get("mean_ratio", 0)
            mean_ratio = mean_ratio if pd.notna(mean_ratio) else 0.0

            daily_sharpe_pre = risk_metrics.get("daily_sharpe_pre", 0)
            daily_sharpe_pre = daily_sharpe_pre if pd.notna(daily_sharpe_pre) else 0.0

            daily_sharpe_post = risk_metrics.get("daily_sharpe_post", 0)
            daily_sharpe_post = daily_sharpe_post if pd.notna(daily_sharpe_post) else 0.0

            logger.info("Risk Management Results:")
            logger.info(f"  Original Volatility: {original_volatility:.4f}")
            logger.info(f"  New Volatility: {new_volatility:.4f}")
            logger.info(f"  Volatility Reduction: {volatility_reduction:.2%}")
            logger.info(f"  Original Sharpe: {original_sharpe:.4f}")
            logger.info(f"  New Sharpe: {new_sharpe:.4f}")
            logger.info(f"  Sharpe Improvement: {sharpe_improvement:.4f}")
            logger.info(f"  Energy Conserved: {risk_metrics.get('energy_conserved', False)}")
            logger.info(f"  Scale Ratio: {scale_ratio:.4f}")
            logger.info(f"  Mean Ratio: {mean_ratio:.4f}")
            logger.info(f"  Daily Sharpe Pre: {daily_sharpe_pre:.4f}")
            logger.info(f"  Daily Sharpe Post: {daily_sharpe_post:.4f}")

        # P&L Attribution results
        attribution = results.get("attribution_results", {})
        if "summary" in attribution:
            attr_summary = attribution["summary"]

            # Handle NaN values in attribution summary
            r_squared = attr_summary.get("r_squared", 0)
            r_squared = r_squared if pd.notna(r_squared) else 0.0

            alpha = attr_summary.get("alpha", 0)
            alpha = alpha if pd.notna(alpha) else 0.0

            strategy_sharpe = attr_summary.get("strategy_sharpe", 0)
            strategy_sharpe = strategy_sharpe if pd.notna(strategy_sharpe) else 0.0

            logger.info("P&L Attribution Analysis:")
            logger.info(f"  R²: {r_squared:.4f}")
            logger.info(f"  Alpha: {alpha:.6f}")
            logger.info(f"  Strategy Sharpe: {strategy_sharpe:.4f}")
            logger.info(f"  Primary Issue: {attr_summary.get('primary_issue', 'Unknown')}")
            logger.info(f"  Explanation: {attr_summary.get('explanation', 'No explanation')}")

        # Time-series IC Diagnostics results
        timeseries = results.get("timeseries_results", {})
        if "summary" in timeseries:
            ts_summary = timeseries["summary"]

            # Handle NaN values in time-series summary
            best_timeseries_ic = ts_summary.get("best_timeseries_ic", 0)
            best_timeseries_ic = best_timeseries_ic if pd.notna(best_timeseries_ic) else 0.0

            best_hit_rate = ts_summary.get("best_hit_rate", 0)
            best_hit_rate = best_hit_rate if pd.notna(best_hit_rate) else 0.0

            best_selection_ic = ts_summary.get("best_selection_ic", 0)
            best_selection_ic = best_selection_ic if pd.notna(best_selection_ic) else 0.0

            logger.info("Time-Series IC Diagnostics:")
            logger.info(
                f"  Best Time-Series Signal: {ts_summary.get('best_timeseries_signal', 'N/A')}"
            )
            logger.info(f"  Best Time-Series IC: {best_timeseries_ic:.4f}")
            logger.info(f"  Best Hit Rate Signal: {ts_summary.get('best_hit_rate_signal', 'N/A')}")
            logger.info(f"  Best Hit Rate: {best_hit_rate:.2f}%")
            logger.info(
                f"  Best Selection Signal: {ts_summary.get('best_selection_signal', 'N/A')}"
            )
            logger.info(f"  Best Selection IC: {best_selection_ic:.4f}")
            logger.info(f"  Best Spread Signal: {ts_summary.get('best_spread_signal', 'N/A')}")

            best_spread = ts_summary.get("best_spread", 0)
            best_spread = best_spread if pd.notna(best_spread) else 0.0
            logger.info(f"  Best Spread: {best_spread:.4f}")

        # Sector Analysis Results (Phase 1)
        sector_analysis = results.get("sector_analysis", {})
        if "error" not in sector_analysis:
            logger.info("Sector Analysis Results (Phase 1):")
            logger.info("-" * 50)

            # Sector mapping summary
            sector_mapping = sector_analysis.get("sector_mapping", {})
            logger.info(f"Total Symbols: {sector_mapping.get('total_symbols', 0)}")
            logger.info(f"Sectors Covered: {sector_mapping.get('sectors_covered', 0)}")

            sector_dist = sector_mapping.get("sector_distribution", {})
            if sector_dist:
                logger.info("Sector Distribution:")
                for sector, count in sector_dist.items():
                    logger.info(f"  {sector}: {count} symbols")

            # Sector IC Analysis
            sector_ic = sector_analysis.get("sector_ic_analysis", {})
            if "error" not in sector_ic and sector_ic:
                logger.info("\nSector-wise IC Analysis:")
                for sector, data in sector_ic.items():
                    best_signal = data.get("best_signal", "N/A")
                    best_ic = data.get("signals", {}).get(best_signal, {}).get("ic", 0)
                    best_ic = best_ic if pd.notna(best_ic) else 0.0

                    avg_ic = data.get("avg_ic", 0)
                    avg_ic = avg_ic if pd.notna(avg_ic) else 0.0

                    logger.info(
                        f"  {sector}: Best={best_signal} (IC={best_ic:.4f}), Avg IC={avg_ic:.4f}"
                    )

            # Sector Metrics
            sector_metrics = sector_analysis.get("sector_metrics", {})
            if "error" not in sector_metrics and sector_metrics:
                logger.info("\nSector Performance Metrics:")
                for sector, metrics in sector_metrics.items():
                    sharpe = metrics.get("sharpe_ratio", 0)
                    sharpe = sharpe if pd.notna(sharpe) else 0.0

                    volatility = metrics.get("return_volatility", 0)
                    volatility = volatility if pd.notna(volatility) else 0.0

                    symbols = metrics.get("symbols", 0)
                    symbols = symbols if pd.notna(symbols) else 0

                    logger.info(
                        f"  {sector}: Sharpe={sharpe:.2f}, Vol={volatility:.2%}, Symbols={symbols}"
                    )

            # Rotation Analysis
            rotation = sector_analysis.get("rotation_analysis", {})
            if "error" not in rotation and "rotation_patterns" in rotation:
                patterns = rotation["rotation_patterns"]
                logger.info("\nSector Rotation Patterns:")
                logger.info(
                    f"  High Performing: {', '.join(patterns.get('high_performing_sectors', []))}"
                )
                logger.info(
                    f"  Low Performing: {', '.join(patterns.get('low_performing_sectors', []))}"
                )
                logger.info(
                    f"  High Volatility: {', '.join(patterns.get('high_volatility_sectors', []))}"
                )
        else:
            logger.info(f"Sector Analysis Failed: {sector_analysis.get('error', 'Unknown error')}")

        # Guardrails status
        logger.info("Guardrails Status:")

        # Get monitoring results from the backtest
        monitoring_results = {}
        try:
            # Access the production monitoring system from the backtest
            if hasattr(backtest, "production_monitoring") and backtest.production_monitoring:
                # Get the latest monitoring metrics and kill-switch state
                if (
                    hasattr(backtest.production_monitoring, "metrics_history")
                    and backtest.production_monitoring.metrics_history
                ):
                    latest_metrics = backtest.production_monitoring.metrics_history[-1]
                    kill_switch_state = backtest.production_monitoring.kill_switch_state

                    # Handle NaN values in production monitoring metrics
                    ic_20d = latest_metrics.ic_20d if pd.notna(latest_metrics.ic_20d) else 0.0
                    ic_60d = latest_metrics.ic_60d if pd.notna(latest_metrics.ic_60d) else 0.0
                    net_gross_ratio = (
                        latest_metrics.net_gross_ratio
                        if pd.notna(latest_metrics.net_gross_ratio)
                        else 0.0
                    )
                    effective_breadth = (
                        latest_metrics.effective_breadth
                        if pd.notna(latest_metrics.effective_breadth)
                        else 0.0
                    )
                    max_cluster_share = (
                        latest_metrics.max_cluster_share
                        if pd.notna(latest_metrics.max_cluster_share)
                        else 0.0
                    )
                    turnover_p95 = (
                        latest_metrics.turnover_p95
                        if pd.notna(latest_metrics.turnover_p95)
                        else 0.0
                    )
                    exposure_coverage = (
                        latest_metrics.exposure_coverage
                        if pd.notna(latest_metrics.exposure_coverage)
                        else 0.0
                    )
                    vol_target_scale = (
                        latest_metrics.vol_target_scale
                        if pd.notna(latest_metrics.vol_target_scale)
                        else 0.0
                    )

                    logger.info("  Production Monitoring Status:")
                    logger.info(f"    IC20d: {ic_20d:.4f}")
                    logger.info(f"    IC60d: {ic_60d:.4f}")
                    logger.info(f"    Net/Gross Ratio: {net_gross_ratio:.4f}")
                    logger.info(f"    Effective Breadth: {effective_breadth:.1f}")
                    logger.info(f"    Max Cluster Share: {max_cluster_share:.3f}")
                    logger.info(f"    Turnover P95: {turnover_p95:.3f}")
                    logger.info(f"    Exposure Coverage: {exposure_coverage:.1%}")
                    logger.info(f"    Vol Target Scale: {vol_target_scale:.3f}")

                    logger.info("  Kill-Switch Status:")
                    logger.info(f"    Drawdown: {kill_switch_state.drawdown_status.value}")
                    logger.info(
                        f"    Breadth: {kill_switch_state.breadth_status.value} (breach days: {kill_switch_state.breadth_breach_days})"
                    )
                    logger.info(
                        f"    IC Health: {kill_switch_state.ic_health_status.value} (breach days: {kill_switch_state.ic_breach_days})"
                    )
                    logger.info(f"    Leverage: {kill_switch_state.leverage_status.value}")
                    logger.info(f"    Turnover: {kill_switch_state.turnover_status.value}")

                    # Check if trading was halted
                    if hasattr(backtest.production_monitoring, "should_halt_trading"):
                        should_halt = backtest.production_monitoring.should_halt_trading(
                            kill_switch_state
                        )
                        logger.info(f"    Trading Halted: {should_halt}")

                    # Data quality metrics
                    logger.info("  Data Quality:")
                    logger.info(f"    NaN Count: {latest_metrics.nan_count}")
                    logger.info(f"    Inf Count: {latest_metrics.inf_count}")
                    logger.info(f"    Duplicate Rows: {latest_metrics.duplicate_rows}")
                    logger.info(f"    Late Data Lag: {latest_metrics.late_data_lag} days")

                else:
                    logger.info("  No monitoring metrics available")
            else:
                logger.info("  Production monitoring not available")

        except Exception as e:
            logger.warning(f"  Error retrieving guardrails status: {e}")

        # Kelly sizing status - only compute if we have meaningful data
        if _has_data(portfolio_eval):
            try:
                if hasattr(backtest, "kelly_sizing") and backtest.kelly_sizing:
                    kelly_state = backtest.kelly_sizing.kelly_state

                    # Handle NaN values in Kelly state
                    effective_fraction = (
                        kelly_state.effective_fraction
                        if pd.notna(kelly_state.effective_fraction)
                        else 0.0
                    )
                    portfolio_mean = (
                        kelly_state.portfolio_mean if pd.notna(kelly_state.portfolio_mean) else 0.0
                    )
                    portfolio_variance = (
                        kelly_state.portfolio_variance
                        if pd.notna(kelly_state.portfolio_variance)
                        else 0.0
                    )
                    kelly_fraction = (
                        kelly_state.kelly_fraction if pd.notna(kelly_state.kelly_fraction) else 0.0
                    )

                    result["kelly"] = {
                        "effective_fraction": effective_fraction,
                        "portfolio_mean": portfolio_mean,
                        "portfolio_variance": portfolio_variance,
                        "kelly_fraction": kelly_fraction,
                        "is_frozen": kelly_state.is_frozen,
                        "freeze_reason": kelly_state.freeze_reason,
                        "last_update": str(kelly_state.last_update),
                    }

                    logger.info("  Kelly Sizing Status:")
                    logger.info(f"    Effective Fraction: {effective_fraction:.4f}")
                    logger.info(f"    Portfolio Mean: {portfolio_mean:.6f}")
                    logger.info(f"    Portfolio Variance: {portfolio_variance:.6f}")
                    logger.info(f"    Kelly Fraction: {kelly_fraction:.4f}")
                    logger.info(f"    Is Frozen: {kelly_state.is_frozen}")
                    if kelly_state.freeze_reason:
                        logger.info(f"    Freeze Reason: {kelly_state.freeze_reason}")
                    logger.info(f"    Last Update: {kelly_state.last_update}")

                    # Kelly audit summary
                    if (
                        hasattr(backtest.kelly_sizing, "audit_log")
                        and backtest.kelly_sizing.audit_log
                    ):
                        recent_audit = (
                            backtest.kelly_sizing.audit_log[-5:]
                            if len(backtest.kelly_sizing.audit_log) >= 5
                            else backtest.kelly_sizing.audit_log
                        )
                        avg_fraction = (
                            sum(a["kelly_fraction"] for a in recent_audit) / len(recent_audit)
                            if recent_audit
                            else 0
                        )
                        avg_fraction = avg_fraction if pd.notna(avg_fraction) else 0.0

                        avg_exposure = (
                            sum(a["gross_exposure"] for a in recent_audit) / len(recent_audit)
                            if recent_audit
                            else 0
                        )
                        avg_exposure = avg_exposure if pd.notna(avg_exposure) else 0.0

                        freeze_days = sum(a["is_frozen"] for a in recent_audit)
                        logger.info(f"    Recent Avg Fraction: {avg_fraction:.4f}")
                        logger.info(f"    Recent Avg Exposure: {avg_exposure:.3f}")
                        logger.info(f"    Frozen Days (Last 5): {freeze_days}/{len(recent_audit)}")
                else:
                    result["kelly"] = {
                        "status": "not_available",
                        "reason": "kelly_sizing not initialized",
                    }
                    logger.info("  Kelly sizing not available")
            except Exception as e:
                result["kelly"] = {"status": "error", "reason": str(e)}
                logger.warning(f"  Error retrieving Kelly status: {e}")
        else:
            result["kelly"] = {"status": "skipped", "reason": "empty returns window"}
            logger.info("  Kelly sizing skipped - empty returns window")

        logger.info("=" * 80)

        return result

    except Exception as e:
        logger.exception("3-month backtest failed")

        # Return partial result with error information
        result["status"] = "error"
        result["errors"].append(f"{type(e).__name__}: {e}")

        return result


def main():
    """Main function."""
    try:
        run_configurable_backtest()
        logger.info("3-month backtest completed successfully!")
        return 0
    except Exception as e:
        logger.error(f"3-month backtest failed: {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
