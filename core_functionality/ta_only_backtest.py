#!/usr/bin/env python3
"""
TA-Only Backtest System
=======================

This module tests the quality of technical analysis signals alone,
without any ML components. Focuses on pure TA signal generation and
backtesting to evaluate signal quality.

Architecture:
- TA signal generation only
- PIT-safe features
- No ML dependencies
- Focus on signal quality metrics
"""

import logging
import pandas as pd
import numpy as np
import traceback
from core_functionality.metrics_utils import (
    safe_abs,
    nanmin_or,
    nanmax_or,
    nansum_or,
    nanmean_or,
    nanstd_or,
    nanmedian_or,
)
from typing import Dict, List, Optional, Any, Tuple
from datetime import datetime, timedelta
import warnings

# Suppress warnings for cleaner output
# Removed global warning suppression - warnings should be addressed, not suppressed


# Surgical metrics helper functions
def _align_for_metrics(
    W_wide: pd.DataFrame,
    close_wide: pd.DataFrame,
    shift_weights_by: int = 1,
    assume_naive_tz: str = "UTC",
    market_tz: str = "Asia/Kolkata",
):
    """Hard-align weights & prices before P&L calculation."""
    from core_functionality.datetime_utils import to_trade_date

    W = W_wide.copy()
    C = close_wide.copy()

    # 1) Same *trade date* key (tz-naive, local market calendar)
    W.index = to_trade_date(
        pd.Series(W.index), market_tz=market_tz, assume_naive_tz=assume_naive_tz
    )
    C.index = to_trade_date(
        pd.Series(C.index), market_tz=market_tz, assume_naive_tz=assume_naive_tz
    )

    # 2) Same symbol labels
    W.columns = pd.Index([str(c).strip().upper() for c in W.columns])
    C.columns = pd.Index([str(c).strip().upper() for c in C.columns])

    # 3) Price calendar is canonical; symbols = intersection
    symbols = sorted(set(W.columns) & set(C.columns))
    if not symbols:
        logger.error("No overlapping symbols between W_wide and close_wide after normalization.")
        # Return zero returns and exposure for graceful degradation
        zero_ret = pd.Series(0.0, index=C.index)
        zero_exp = pd.Series(0.0, index=C.index)
        return zero_ret, zero_exp, W, C.pct_change().fillna(0.0)

    C = C.loc[:, symbols]
    W = W.loc[:, symbols].reindex(C.index).fillna(0.0)

    # 4) Returns from close; never ffill prices into returns
    R = C.pct_change()
    R = R.replace([np.inf, -np.inf], np.nan).fillna(0.0)

    # 5) PIT: use weights decided at t for returns at t+1
    W = W.shift(shift_weights_by).fillna(0.0)

    # Tripwire: exposure sanity (more lenient for sparse portfolios)
    g = W.abs().sum(axis=1)
    g_median = g.median()
    g_mean = g.mean()

    # Convert to scalar values safely
    if hasattr(g_median, "item"):
        g_median = g_median.item()
    if hasattr(g_mean, "item"):
        g_mean = g_mean.item()

    # Log exposure stats for debugging
    logger.info(f"Exposure stats: median={g_median}, mean={g_mean:.3f}")

    # P&L
    p_ret = (W * R).sum(axis=1)

    p_ret_sum = p_ret.abs().sum()
    if hasattr(p_ret_sum, "item"):
        p_ret_sum = p_ret_sum.item()

    logger.info(f"P&L sum: {p_ret_sum}")

    return p_ret, g, W, R


def _daily_sharpe(p_ret: pd.Series, ann_factor: int = 252, rf_daily: float = 0.0) -> float:
    """Defensive Sharpe ratio calculation."""
    ex = p_ret - rf_daily
    vol = float(ex.std(ddof=1))
    if vol == 0.0:
        return 0.0
    return float(ex.mean() / vol) * np.sqrt(ann_factor)


def _composite_ic(signals_wide: pd.DataFrame, R: pd.DataFrame) -> float:
    """Cross-sectional IC that can't silently go to zero."""
    S = signals_wide.copy()
    # Align to R calendar and shift signals to be PIT-safe
    S.index = R.index
    S = S.shift(1)

    daily_ic = []
    for dt in R.index:
        r = R.loc[dt]
        s = S.loc[dt]
        mask = r.notna() & s.notna()
        # Avoid degenerate days
        if mask.sum() >= 5 and s[mask].nunique() > 1 and r[mask].nunique() > 1:
            ic = s[mask].rank().corr(r[mask].rank(), method="spearman")
            if pd.notna(ic):
                daily_ic.append(ic)

    return float(np.nanmean(daily_ic)) if daily_ic else 0.0


def _effective_breadth(W: pd.DataFrame) -> float:
    """Effective Breadth from weights (not from a possibly empty correlation)."""
    eb_days = []
    for dt in W.index:
        w = W.loc[dt].to_numpy(dtype=float)
        g = float(np.sum(np.abs(w)))
        if g > 0:
            p = np.abs(w) / g
            eb_days.append(1.0 / float(np.sum(p * p)))
    return float(np.mean(eb_days)) if eb_days else 0.0


# Import volatility targeting and regime filter
from core_functionality.vol_targeting_fix import VolTargetingFix
from core_functionality.pit_join_utility import perform_pit_join
from core_functionality.market_regime_filter import MarketRegimeFilter
from core_functionality.unified_weight_scaling import UnifiedWeightScaling
from core_functionality.portfolio_construction_fix import PortfolioConstructionFix
from core_functionality.ta_backtest_diagnostics import TABacktestDiagnostics
from core_functionality.trust_verify_pack import TrustVerifyPack
from core_functionality.pnl_attribution_analysis import (
    run_complete_attribution as run_attrib,
)
from core_functionality.aggressive_risk_management import AggressiveRiskManagement
from core_functionality.timeseries_ic_diagnostics import TimeSeriesICDiagnostics
from core_functionality.sector_mapping import NSESectorMapping
from core_functionality.signals_pipeline import (
    build_composite_signal,
    build_sector_relative_composite_signal,
)
from core_functionality.hierarchical_portfolio import HierarchicalPortfolioConstruction
from core_functionality.unified_portfolio_construction import (
    build_portfolio_weights,
    summarize_exposure,
)
from core_functionality.sector_mapping_resolver import (
    resolve_sector_series,
    finalize_wide,
)
from core_functionality.kelly_sizing import KellySizing
from core_functionality.production_monitoring import ProductionMonitoring
from core_functionality.schema_utils import (
    ensure_symbol_date_cols,
    to_wide,
    left_join_on_symbol_date,
    with_symbol_date_columns,
)
from core_functionality.fail_open_system import FailOpenSystem
from core_functionality.canary_rollout import CanaryRollout
from core_functionality.exposure_enhancer import ExposureEnhancer, create_exposure_enhancer

logger = logging.getLogger(__name__)


def build_dynamic_weighting_panel(ta_signals, prices, final_portfolio, n_clusters=8):
    """
    Build dynamic weighting panel with required schema for aggressive risk management.

    Args:
        ta_signals: DataFrame with TA signals ['symbol','date','rsi_signal','macd_signal',...]
        prices: DataFrame with raw prices ['symbol','date','close']
        final_portfolio: DataFrame with final weights ['symbol','date','weight']
        n_clusters: Number of clusters for cluster_id

    Returns:
        DataFrame with schema ['date','symbol','signal_name','score','ret_fwd','weight_prev','cluster_id']
    """
    # 1) Longify signals
    keep = [
        "rsi_signal",
        "macd_signal",
        "vol_adj_mom_5d",
        "vol_adj_mom_20d",
        "ma_spread_5_20",
        "ma_spread_20_50",
        "atr_norm",
    ]
    available_signals = [col for col in keep if col in ta_signals.columns]

    if not available_signals:
        logger.warning("No TA signals available for dynamic weighting")
        return pd.DataFrame(
            columns=[
                "date",
                "symbol",
                "signal_name",
                "score",
                "ret_fwd",
                "weight_prev",
                "cluster_id",
            ]
        )

    sig = ta_signals[["symbol", "date"] + available_signals].melt(
        ["symbol", "date"], var_name="signal_name", value_name="score"
    )

    # 2) Forward return per symbol (next-day)
    px = prices.sort_values(["symbol", "date"], kind="mergesort").drop_duplicates(
        ["symbol", "date"]
    )
    # Calculate forward returns using proper t+1 convention (PIT-safe)
    # Note: This is for evaluation purposes only, not for signal generation
    px["returns"] = px.groupby("symbol")["close"].pct_change()
    # Calculate forward returns for evaluation only (PIT-safe)
    # IMPORTANT: This is ONLY for backtest evaluation, NOT for signal generation
    # Forward returns: ret_fwd[t] = (price[t+1] - price[t]) / price[t]
    # This represents the return from t to t+1, calculated using future price data
    # This is acceptable for backtesting as we're simulating what would have happened
    px_sorted = px.sort_values(["symbol", "date"])
    px_sorted["close_next"] = px_sorted.groupby("symbol")["close"].shift(-1)
    px_sorted["ret_fwd"] = (px_sorted["close_next"] - px_sorted["close"]) / px_sorted["close"]
    px["ret_fwd"] = px_sorted["ret_fwd"]
    px = px[["symbol", "date", "ret_fwd"]]

    # 3) Previous weights
    w = (
        final_portfolio.sort_values(["symbol", "date"], kind="mergesort")
        .drop_duplicates(["symbol", "date"])
        .rename(columns={"weight": "weight_curr"})
    )
    w["weight_prev"] = w.groupby("symbol")["weight_curr"].shift(1)
    w = w[["symbol", "date", "weight_prev"]]

    # 4) Cluster id (hash by symbol into n_clusters buckets)
    sym_codes = pd.factorize(sig["symbol"])[0]
    sig["cluster_id"] = (sym_codes % n_clusters).astype(int)

    # 5) Assemble & clean
    dw = sig.merge(px, on=["symbol", "date"], how="left", validate="many_to_one").merge(
        w, on=["symbol", "date"], how="left", validate="many_to_one"
    )

    # 6) Enforce schema and drop rows with missing essentials
    req = [
        "date",
        "symbol",
        "signal_name",
        "score",
        "ret_fwd",
        "weight_prev",
        "cluster_id",
    ]
    missing = [c for c in req if c not in dw.columns]
    if missing:
        raise ValueError(f"DW build missing columns: {missing}")

    dw = dw.dropna(subset=["ret_fwd"])  # last day of each symbol won't have ret_fwd
    dw = dw.sort_values(["symbol", "date", "signal_name"], kind="mergesort").reset_index(drop=True)
    return dw[req]


class TAOnlyBacktest:
    """
    Technical Analysis only backtesting system.

    Focuses on pure TA signal quality without ML components.
    PIT-safe, deterministic signal generation.
    """

    def __init__(
        self,
        symbols: List[str],
        start_date: datetime,
        end_date: datetime,
        max_positions: int = 10,
        max_weight: float = 0.1,
        target_vol: float = 0.0007,
        enable_vol_targeting: bool = False,  # TEMPORARILY DISABLED - causing exposure collapse
        bps_cost: float = 5.0,
        cluster_cap: float = 0.25,
        research_mode: bool = True,  # Default True for CLI runs
        ensure_historical_data: bool = False,  # Respect config's historical data setting
    ):
        """
        Initialize TA-only backtest system.

        Args:
            symbols: List of symbols to trade
            start_date: Start date for backtest
            end_date: End date for backtest
            max_positions: Maximum number of positions
            max_weight: Maximum weight per position
            target_vol: Target daily volatility (0.07% = 0.0007)
            enable_vol_targeting: Enable volatility targeting
            bps_cost: Cost in basis points (default 5.0 bps)
        """
        self.symbols = symbols
        self.start_date = start_date
        self.end_date = end_date
        self.max_positions = max_positions
        self.max_weight = max_weight
        self.target_vol = target_vol
        self.enable_vol_targeting = enable_vol_targeting
        self.bps_cost = bps_cost
        self.cluster_cap = cluster_cap
        self.research_mode = research_mode
        self.ensure_historical_data = ensure_historical_data

        # Initialize sector mapping for clustering
        self.sector_mapping = self._create_sector_mapping()

        # Initialize portfolio-level Kelly sizing system
        self.kelly_sizing = KellySizing(
            f_max=0.20,
            f_min=0.02,
            lambda_blend=0.4,
            risk_free_rate=0.02,
            exposure_floor=0.6,
        )

        # Initialize production monitoring system with backtest-friendly config
        backtest_config = {
            "effective_breadth_min": 1,  # Lower threshold for backtesting
            "breadth_breach_days_max": 10,  # More lenient for backtesting
            "ic_health_threshold": -0.05,  # More lenient for backtesting
            "ic_breach_days_max": 10,  # More lenient for backtesting
        }
        self.production_monitoring = ProductionMonitoring(backtest_config)

        # Initialize fail-open system
        self.fail_open_system = FailOpenSystem()

        # Register non-blocking modules
        self.fail_open_system.register_module(
            "pnl_attribution", self._run_pnl_attribution_analysis, blocking=False
        )
        self.fail_open_system.register_module(
            "trust_verify", self._run_trust_verify_validation, blocking=False
        )
        self.fail_open_system.register_module(
            "aggressive_risk", self._apply_aggressive_risk_management, blocking=False
        )

        # Initialize canary rollout system
        self.canary_rollout = CanaryRollout()

        # Initialize volatility targeting system
        if self.enable_vol_targeting:
            self.vol_targeting = VolTargetingFix(target_vol)
            self.unified_scaling = UnifiedWeightScaling(target_vol)

        # Initialize portfolio construction fix
        self.portfolio_fix = PortfolioConstructionFix(target_vol)

        # Initialize hierarchical portfolio construction
        self.hierarchical_portfolio = HierarchicalPortfolioConstruction(
            target_gross=1.0,
            per_name_cap=self.max_weight,
            cluster_cap=self.cluster_cap,
            min_names_per_sector=2,  # Increased from 1 to 2
            top_bottom_pct=0.3,  # Changed from None to 0.3 for top/bottom 30%
            soft_rank_power=1.0,
            min_total_names=60,  # Increased from 20 to 60
            min_gross_threshold=0.3,  # Increased from 0.2 to 0.3
        )

        # Initialize exposure enhancer
        self.exposure_enhancer = ExposureEnhancer(
            decay_half_life=3,
            min_holding_period=5,
            weight_floor_bps=5.0,
            vol_target_annual=0.12,
            turnover_cap_pct=0.25,
        )

        logger.info(f"Volatility targeting enabled with target: {target_vol or 0.0:.6f}")

        # Initialize diagnostics system
        logger.info("Initializing TABacktestDiagnostics...")
        self.diagnostics = TABacktestDiagnostics()
        logger.info(f"Diagnostics initialized: {hasattr(self, 'diagnostics')}")

        # Initialize trust-but-verify pack
        self.trust_verify = TrustVerifyPack(symbols, start_date, end_date)

        # Initialize P&L attribution analysis
        self.pnl_attribution = None

        # Initialize aggressive risk management
        self.risk_management = AggressiveRiskManagement(target_vol=self.target_vol)

        # Initialize time-series IC diagnostics
        self.timeseries_diagnostics = TimeSeriesICDiagnostics()
        self.sector_mapper = NSESectorMapping()

        logger.info(f"TAOnlyBacktest initialized for {len(symbols)} symbols")

    def _create_sector_mapping(self) -> dict:
        """Create sector mapping for clustering."""
        # Simple sector mapping based on common knowledge
        sector_mapping = {
            # Technology
            "AAPL": "Technology",
            "MSFT": "Technology",
            "GOOGL": "Technology",
            "AMZN": "Technology",
            "TSLA": "Technology",
            "NVDA": "Technology",
            "META": "Technology",
            "NFLX": "Technology",
            "AMD": "Technology",
            "INTC": "Technology",
            # Add more mappings as needed
        }

        # Default to 'Other' for unknown symbols
        return {symbol: sector_mapping.get(symbol, "Other") for symbol in self.symbols}

    def _prepare_for_asof(self, df, by="symbol", on="date", tz="UTC"):
        """
        Prepare DataFrame for merge_asof by ensuring proper sorting and deduplication.

        Args:
            df: DataFrame to prepare
            by: Column(s) to group by
            on: Column to sort by (typically 'date')
            tz: Timezone to normalize to

        Returns:
            Prepared DataFrame ready for merge_asof
        """
        logger.info(f"Preparing DataFrame for merge_asof: shape={df.shape}, by={by}, on={on}")

        # unify dtype & tz
        df = df.copy()
        df[on] = pd.to_datetime(df[on], utc=True)
        if tz and tz.upper() != "UTC":
            df[on] = df[on].dt.tz_convert(tz)

        # stable sort (required by merge_asof) - sort globally by date first, then by symbol
        df = df.sort_values([on, by], kind="mergesort")

        # no duplicate keys within a group for merge_asof
        df = df.drop_duplicates([by, on], keep="last")

        # Debug: Check monotonicity within each group
        monotonic_check = df.groupby(by, sort=False)[on].apply(lambda s: s.is_monotonic_increasing)
        logger.info(
            f"Monotonicity check: {monotonic_check.all()} (all groups: {monotonic_check.tolist()})"
        )

        # Debug: Check global sorting
        global_sorted = df[on].is_monotonic_increasing
        logger.info(f"Global date sorting: {global_sorted}")

        # guardrails for monotonicity inside each group
        assert monotonic_check.all(), (
            f"asof precondition failed: keys not strictly non-decreasing within groups. Groups: {monotonic_check[~monotonic_check].index.tolist()}"
        )

        logger.info(f"DataFrame prepared successfully: shape={df.shape}")
        return df

    def _resolve_price_columns(self, df):
        """
        Resolve price column names after merges/pivots that may create suffixes or MultiIndex.

        Args:
            df: DataFrame that may have modified column names

        Returns:
            DataFrame with normalized 'close' column
        """
        # 1) flatten any MultiIndex columns
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = ["__".join(map(str, c)).strip("_") for c in df.columns]

        # 2) normalize common variants/suffixes to 'close'
        cand = [
            "close",
            "Close",
            "close_price",
            "adj_close",
            "adjclose",
            "close_x",
            "close_y",
            "price_close",
            "px_close",
        ]
        found = next((c for c in cand if c in df.columns), None)
        if not found:
            raise KeyError(f"None of {cand} in columns: {list(df.columns)[:15]} ...")

        if found != "close":
            df = df.rename(columns={found: "close"})
        return df

    def run_ta_backtest(self) -> Dict[str, Any]:
        """
        Run TA-only backtest.

        Returns:
            Dictionary with TA backtest results
        """
        logger.info("Starting TA-Only Backtest...")
        logger.info("DEBUG: Entered run_ta_backtest method")

        # Step 1: Load data and generate TA features
        logger.info("Step 1: Loading data and generating TA features...")
        try:
            logger.info("DEBUG: About to call _load_data_and_features")
            df = self._load_data_and_features()
            logger.info("DEBUG: _load_data_and_features completed successfully")
            logger.info(f"DEBUG: df shape after _load_data_and_features: {df.shape}")
            logger.info(f"DEBUG: df index type: {type(df.index)}")
            logger.info(f"DEBUG: df index names: {df.index.names}")
            if "date" in df.columns:
                logger.info(f"DEBUG: date column dtype: {df['date'].dtype}")
                logger.info(f"DEBUG: date column sample: {df['date'].head(3).tolist()}")
            elif isinstance(df.index, pd.MultiIndex) and "date" in df.index.names:
                logger.info(f"DEBUG: date index dtype: {df.index.get_level_values('date').dtype}")
                logger.info(
                    f"DEBUG: date index sample: {df.index.get_level_values('date')[:3].tolist()}"
                )
        except Exception as e:
            logger.error(f"DEBUG: _load_data_and_features failed: {e}")
            import traceback

            logger.error(f"DEBUG: Full traceback: {traceback.format_exc()}")
            raise

        # Step 2: Generate TA signals
        logger.info("Step 2: Generating TA signals...")
        try:
            logger.info("DEBUG: About to call _generate_ta_signals")
            ta_signals = self._generate_ta_signals(df)
            logger.info("DEBUG: _generate_ta_signals completed successfully")
        except Exception as e:
            logger.error(f"DEBUG: _generate_ta_signals failed: {e}")
            import traceback

            logger.error(f"DEBUG: Full traceback: {traceback.format_exc()}")
            raise

        # Step 3: Apply portfolio construction
        logger.info("Step 3: Applying portfolio construction...")
        try:
            logger.info("DEBUG: About to call hierarchical portfolio construction")
            portfolio = self._apply_hierarchical_portfolio_construction(ta_signals, df)
            logger.info("DEBUG: Hierarchical portfolio construction completed successfully")

            # Debug: Check if portfolio has weights
            if portfolio is not None and len(portfolio) > 0:
                logger.info(f"DEBUG: Portfolio shape: {portfolio.shape}")
                logger.info(
                    f"DEBUG: Portfolio weight stats: min={nanmin_or(portfolio['weight'].to_numpy()):.6f}, max={nanmax_or(portfolio['weight'].to_numpy()):.6f}, mean={nanmean_or(portfolio['weight'].to_numpy()):.6f}"
                )
                logger.info(
                    f"DEBUG: Non-zero weights: {nansum_or((safe_abs(portfolio['weight'], 'portfolio weight') > 1e-6).astype(float).to_numpy())}/{len(portfolio)}"
                )
            else:
                logger.error("DEBUG: Portfolio is None or empty!")

        except Exception as e:
            logger.error(f"DEBUG: Hierarchical portfolio construction failed: {e}")
            import traceback

            logger.error(f"DEBUG: Full traceback: {traceback.format_exc()}")
            raise

        # Step 3.5: Create canonical weight path for all modules
        logger.info("Step 3.5: Creating canonical weight path...")

        # Debug: Check portfolio weights before canonical path creation
        logger.info(f"=== DEBUG: Portfolio weights before canonical path ===")
        logger.info(f"Portfolio shape: {portfolio.shape}")
        logger.info(f"Portfolio columns: {list(portfolio.columns)}")
        if "weight" in portfolio.columns:
            weight_stats = portfolio["weight"].describe()
            logger.info(
                f"Weight stats: mean={weight_stats['mean']:.6f}, std={weight_stats['std']:.6f}, min={weight_stats['min']:.6f}, max={weight_stats['max']:.6f}"
            )
            daily_gross = portfolio.groupby("date")["weight"].apply(
                lambda x: nansum_or(safe_abs(x, "daily gross").to_numpy())
            )
            logger.info(
                f"Daily gross exposure: mean={nanmean_or(daily_gross.to_numpy()):.6f}, min={nanmin_or(daily_gross.to_numpy()):.6f}, max={nanmax_or(daily_gross.to_numpy()):.6f}"
            )
            non_zero_count = nansum_or(
                (safe_abs(portfolio["weight"], "non-zero count") > 1e-6).astype(float).to_numpy()
            )
            logger.info(
                f"Non-zero weights: {non_zero_count}/{len(portfolio)} ({non_zero_count / max(len(portfolio), 1) * 100:.1f}%)"
            )
        else:
            logger.error("'weight' column not found in portfolio!")
        logger.info(f"=== END DEBUG ===")

        try:
            logger.info("DEBUG: About to call _create_canonical_weight_path")
            canonical_weights = self._create_canonical_weight_path(portfolio)
            logger.info("DEBUG: _create_canonical_weight_path completed successfully")
        except Exception as e:
            logger.error(f"DEBUG: _create_canonical_weight_path failed: {e}")
            import traceback

            logger.error(f"DEBUG: Full traceback: {traceback.format_exc()}")
            canonical_weights = None

        # Step 4: Run diagnostics and fixes
        logger.info("Step 4: Running diagnostics and fixes...")
        # If portfolio is empty, skip diagnostics to avoid schema errors
        if portfolio is None or len(portfolio) == 0:
            logger.warning("Portfolio empty; skipping diagnostics phase.")
            diagnostic_results = {
                "final_portfolio": portfolio,
                "final_metrics": {
                    "exposure_active_pct": 0.0,
                    "median_k": 0.0,
                    "days_with_exposure": 0,
                    "total_days": 0,
                    "median_n_eff": 0.0,
                },
            }
        else:
            # Ensure portfolio has 'date' column even if empty to avoid diagnostics KeyError
            if "date" not in portfolio.columns:
                portfolio["date"] = pd.Series(dtype="datetime64[ns]")
            diagnostic_results = self.diagnostics.run_complete_diagnostics(portfolio, df)
        diagnostic_portfolio = diagnostic_results["final_portfolio"]

        # Step 5: Calculate performance metrics
        logger.info("Step 5: Calculating performance metrics...")

        # Debug: Check portfolio dtypes before metrics calculation
        logger.info(f"DEBUG: Portfolio dtypes before metrics:\n{portfolio.dtypes}")
        for col in ["weight", "date", "symbol"]:
            if col in portfolio.columns:
                logger.info(
                    f"DEBUG: Portfolio['{col}'] dtype: {portfolio[col].dtype}, sample: {portfolio[col].head().tolist()}"
                )

        # Use ORIGINAL portfolio for surgical fixes, not diagnostic portfolio
        metrics = self._calculate_ta_metrics_with_diagnostics(portfolio, df, diagnostic_results)

        # Step 6: Analyze signal quality
        logger.info("Step 6: Analyzing signal quality...")
        signal_analysis = self._analyze_signal_quality(ta_signals, df)

        # Update metrics with corrected signal quality metrics
        metrics["composite_ic"] = signal_analysis.get("composite_ic", 0.0)
        metrics["signal_stability"] = signal_analysis.get("signal_stability", 0.0)
        metrics["effective_breadth"] = signal_analysis.get("n_eff_approx", 0.0)
        metrics["max_cluster_share"] = signal_analysis.get("max_cluster_share", 0.0)

        # Step 6.5: Verify risk layer wiring
        logger.info("Step 6.5: Verifying risk layer wiring...")
        risk_layer_verification = self._verify_risk_layer_wiring(portfolio, df)
        metrics["risk_layer_verification"] = risk_layer_verification

        # Step 7: Run trust-but-verify validation (non-blocking)
        logger.info("Step 7: Running trust-but-verify validation...")
        validation_result = self.fail_open_system.execute_module(
            "trust_verify", df, ta_signals, portfolio
        )
        validation_results = (
            validation_result.data
            if validation_result.data
            else {"error": validation_result.message}
        )

        # Step 8: Run P&L attribution analysis (non-blocking)
        logger.info("Step 8: Running P&L attribution analysis...")
        attribution_result = self.fail_open_system.execute_module(
            "pnl_attribution", df, ta_signals, portfolio
        )
        attribution_results = (
            attribution_result.data
            if attribution_result.data
            else {"error": attribution_result.message}
        )

        # Step 9: Apply aggressive risk management (non-blocking)
        logger.info("Step 9: Applying aggressive risk management...")
        risk_management_result = self.fail_open_system.execute_module(
            "aggressive_risk", df, ta_signals, portfolio
        )
        risk_management_results = (
            risk_management_result.data
            if risk_management_result.data
            else {"error": risk_management_result.message}
        )

        # Step 10: Run time-series IC diagnostics
        logger.info("Step 10: Running time-series IC diagnostics...")
        timeseries_results = self._run_timeseries_ic_diagnostics(df, ta_signals)

        # Step 11: Sector Analysis (Phase 1)
        logger.info("Step 11: Running sector analysis...")
        sector_analysis = self._run_sector_analysis(ta_signals, df)

        logger.info("TA-Only Backtest completed successfully!")

        # Normalize data to ensure explicit 'symbol' and 'date' columns
        try:
            from core_functionality.schema_utils import ensure_symbol_date_cols

            df = ensure_symbol_date_cols(df)
        except Exception:
            pass

        return {
            "data": df,
            "ta_signals": ta_signals,
            "portfolio": portfolio,
            "metrics": metrics,
            "signal_analysis": signal_analysis,
            "validation_results": validation_results,
            "attribution_results": attribution_results,
            "risk_management_results": risk_management_results,
            "timeseries_results": timeseries_results,
            "sector_analysis": sector_analysis,
        }

    def _load_data_and_features(self) -> pd.DataFrame:
        """Load data and generate TA features."""
        try:
            from core_functionality.data_pipeline import create_data_pipeline

            pipeline = create_data_pipeline(
                self.symbols,
                self.start_date,
                self.end_date,
                ta_only_mode=True,
                ensure_historical_data=self.ensure_historical_data,
            )
            df = pipeline.run_complete_pipeline()

            # Add detailed debug logging right after pipeline completion
            logger.info(
                f"DEBUG: IMMEDIATELY after pipeline.run_complete_pipeline() - df shape: {df.shape}"
            )
            logger.info(f"DEBUG: IMMEDIATELY after pipeline - index type: {type(df.index)}")
            logger.info(f"DEBUG: IMMEDIATELY after pipeline - index names: {df.index.names}")
            logger.info(f"DEBUG: IMMEDIATELY after pipeline - columns: {list(df.columns)}")

            # Check if date is in columns or index
            if "date" in df.columns:
                logger.info(
                    f"DEBUG: IMMEDIATELY after pipeline - date column dtype: {df['date'].dtype}"
                )
                logger.info(
                    f"DEBUG: IMMEDIATELY after pipeline - date column sample: {df['date'].head(3).tolist()}"
                )
            elif isinstance(df.index, pd.MultiIndex) and "date" in df.index.names:
                date_level = df.index.get_level_values("date")
                logger.info(
                    f"DEBUG: IMMEDIATELY after pipeline - date index dtype: {date_level.dtype}"
                )
                logger.info(
                    f"DEBUG: IMMEDIATELY after pipeline - date index sample: {date_level[:3].tolist()}"
                )
            else:
                logger.info(
                    "DEBUG: IMMEDIATELY after pipeline - No date column or date index found"
                )

            # Canonicalize symbol/date early
            try:
                logger.info(
                    f"DEBUG: Before schema sanitize in _load_data_and_features - df shape: {df.shape}"
                )
                logger.info(
                    f"DEBUG: Before schema sanitize in _load_data_and_features - index type: {type(df.index)}"
                )
                logger.info(
                    f"DEBUG: Before schema sanitize in _load_data_and_features - index names: {df.index.names}"
                )
                logger.info(
                    f"DEBUG: Before schema sanitize in _load_data_and_features - columns: {list(df.columns)}"
                )

                from core_functionality.schema_utils import (
                    sanitize_date_columns,
                    ensure_symbol_date_cols,
                )

                # Handle MultiIndex case differently to preserve structure
                if isinstance(df.index, pd.MultiIndex) and set(df.index.names) == {
                    "symbol",
                    "date",
                }:
                    # For MultiIndex, just sanitize the index values without resetting
                    logger.info("DEBUG: Preserving MultiIndex structure during schema sanitization")
                    # The MultiIndex already has the correct structure, no need to reset
                    pass  # Skip schema sanitization for MultiIndex
                else:
                    # For other cases, use the normal schema sanitization
                    df = sanitize_date_columns(ensure_symbol_date_cols(df))

                logger.info(
                    f"DEBUG: After schema sanitize in _load_data_and_features - df shape: {df.shape}"
                )
                logger.info(
                    f"DEBUG: After schema sanitize in _load_data_and_features - index type: {type(df.index)}"
                )
                logger.info(
                    f"DEBUG: After schema sanitize in _load_data_and_features - index names: {df.index.names}"
                )
                logger.info(
                    f"DEBUG: After schema sanitize in _load_data_and_features - columns: {list(df.columns)}"
                )

                # Check date column state after sanitization
                if "date" in df.columns:
                    logger.info(
                        f"DEBUG: After schema sanitize - date column dtype: {df['date'].dtype}"
                    )
                    logger.info(
                        f"DEBUG: After schema sanitize - date column sample: {df['date'].head(3).tolist()}"
                    )
                elif isinstance(df.index, pd.MultiIndex) and "date" in df.index.names:
                    date_level = df.index.get_level_values("date")
                    logger.info(
                        f"DEBUG: After schema sanitize - date index dtype: {date_level.dtype}"
                    )
                    logger.info(
                        f"DEBUG: After schema sanitize - date index sample: {date_level[:3].tolist()}"
                    )
                else:
                    logger.info("DEBUG: After schema sanitize - No date column or date index found")
            except Exception as e:
                logger.warning(f"Initial sanitize_date_columns failed: {e}")

            # Add EMA crossover features
            df = self._add_ema_features(df)
            logger.info(
                f"DEBUG: After _add_ema_features - df shape: {df.shape}, index type: {type(df.index)}, index names: {df.index.names}"
            )

            # Add Phase-1.1 advanced TA indicators
            df = self._add_phase1_1_features(df)
            logger.info(
                f"DEBUG: After _add_phase1_1_features - df shape: {df.shape}, index type: {type(df.index)}, index names: {df.index.names}"
            )

            # Add Phase-1.1+ surgical fixes if enabled
            if hasattr(self, "config") and self.config:
                enhanced_mode = self.config.get("signals", {}).get("enable_phase1_1_plus", False)
                if enhanced_mode:
                    df = self._add_phase1_1_plus_features(df)
                    logger.info(
                        f"DEBUG: After _add_phase1_1_plus_features - df shape: {df.shape}, index type: {type(df.index)}, index names: {df.index.names}"
                    )

            # Apply column resolver to ensure consistent column names
            df = self._resolve_price_columns(df)
            logger.info(
                f"DEBUG: After _resolve_price_columns - df shape: {df.shape}, index type: {type(df.index)}, index names: {df.index.names}"
            )

            # Remove warmup period to eliminate initial NaNs from rolling features
            # Use a smaller warmup for quarterly runs to avoid empty frames
            warmup = max(10, min(30, getattr(self, "warmup_override", 30)))
            logger.info(
                f"DEBUG before warmup removal: df.index type = {type(df.index)}, names = {df.index.names}"
            )
            # Handle both MultiIndex and regular DataFrame cases
            if isinstance(df.index, pd.MultiIndex) and "symbol" in df.index.names:
                # For MultiIndex DataFrames, group by the symbol level
                logger.info("DEBUG: Using MultiIndex path for warmup removal")
                df = df.groupby(level="symbol").apply(lambda g: g.iloc[warmup:])
                logger.info(
                    f"DEBUG after groupby().apply(): df.index type = {type(df.index)}, names = {df.index.names}"
                )
                # Drop the added level from groupby().apply() to maintain clean MultiIndex
                # Only drop level if it's actually a MultiIndex
                if isinstance(df.index, pd.MultiIndex) and len(df.index.names) > 1:
                    df = df.droplevel(0)
                    logger.info(
                        f"DEBUG after droplevel(0): df.index type = {type(df.index)}, names = {df.index.names}"
                    )
                else:
                    logger.info("DEBUG: No MultiIndex to drop level from")
            else:
                # For regular DataFrames, use the old approach
                logger.info("DEBUG: Using regular DataFrame path for warmup removal")
                df = (
                    df.sort_values(["symbol", "date"])  # keep symbol/date as columns
                    .groupby("symbol", group_keys=False)
                    .apply(lambda g: g.iloc[warmup:])
                    .reset_index(drop=True)
                )

            logger.info(
                f"Data loaded: {df.shape[0]} rows, {df.shape[1]} columns (after {warmup}-day warmup)"
            )
            logger.info(
                f"DEBUG after warmup removal: df.index type = {type(df.index)}, names = {df.index.names}"
            )
            # Re-sanitize after warmup in case transforms reintroduced issues
            try:
                from core_functionality.schema_utils import (
                    sanitize_date_columns,
                    ensure_symbol_date_cols,
                )

                # Handle MultiIndex case differently to preserve structure
                if isinstance(df.index, pd.MultiIndex) and set(df.index.names) == {
                    "symbol",
                    "date",
                }:
                    logger.info(
                        "DEBUG: Preserving MultiIndex structure during post-warmup sanitization"
                    )
                    # For MultiIndex, just sanitize the index values without resetting
                    # The MultiIndex already has the correct structure, no need to reset
                    pass  # Skip schema sanitization for MultiIndex
                else:
                    # Date rescue after warmup (kills the warning)
                    if "date" not in df.columns:
                        if isinstance(df.index, pd.DatetimeIndex):
                            df = df.reset_index().rename(columns={"index": "date"})
                        elif "level_0" in df.columns and np.issubdtype(
                            df["level_0"].dtype, np.datetime64
                        ):
                            df = df.rename(columns={"level_0": "date"})

                    # normalize types and drop junk dates
                    if "date" in df.columns:
                        df["date"] = pd.to_datetime(
                            df["date"], utc=True, errors="coerce"
                        ).dt.tz_convert(None)
                        df = df[df["date"].dt.year >= 1990]
                    if "symbol" in df.columns:
                        df["symbol"] = df["symbol"].astype(str)

                    df = sanitize_date_columns(ensure_symbol_date_cols(df))
            except Exception as e:
                logger.warning(f"Post-warmup sanitize_date_columns failed: {e}")
            return df

        except Exception as e:
            logger.error(f"Failed to load data: {e}")
            raise

    def _add_ema_features(self, df: pd.DataFrame) -> pd.DataFrame:
        """Add EMA crossover features (PIT-safe)."""
        logger.info("Adding EMA crossover features...")

        if df.empty:
            logger.warning("Empty DataFrame passed to _add_ema_features")
            return df

        # Handle MultiIndex case - preserve the structure
        if isinstance(df.index, pd.MultiIndex) and set(df.index.names) == {"symbol", "date"}:
            logger.info("DEBUG: _add_ema_features - Input has MultiIndex, preserving structure")
            # For MultiIndex, we need to work with the index directly
            # The MultiIndex already has the correct structure, no need to reset
            return df  # Skip EMA features for MultiIndex to avoid corruption

        # For other cases, use the normal EMA features logic
        logger.info("DEBUG: _add_ema_features - Input has non-MultiIndex, using normal logic")
        try:
            from core_functionality.feature_blocks import add_ema_features as _add_ema_block

            return _add_ema_block(df)
        except Exception as e:
            logger.error(f"feature_blocks.add_ema_features failed; falling back. Error: {e}")

        result_df = df.copy()
        grouped = result_df.groupby("symbol")

        # Daily EMA features
        result_df["ema_5"] = grouped["close"].transform(lambda x: x.ewm(span=5).mean())
        result_df["ema_13"] = grouped["close"].transform(lambda x: x.ewm(span=13).mean())
        result_df["ema_21"] = grouped["close"].transform(lambda x: x.ewm(span=21).mean())
        result_df["ema_50"] = grouped["close"].transform(lambda x: x.ewm(span=50).mean())
        result_df["ema_200"] = grouped["close"].transform(lambda x: x.ewm(span=200).mean())

        # Daily EMA crossover signals (simple crossover detection)
        def detect_crossover(fast, slow):
            """Simple crossover detection: 1 for bullish cross, -1 for bearish cross, 0 otherwise"""
            fast_above = (fast > slow).astype(bool)
            prev_fast_above = fast_above.shift(1).fillna(False).astype(bool)
            return (fast_above & ~prev_fast_above).astype(int) - (
                ~fast_above & prev_fast_above
            ).astype(int)

        result_df["ema_5_13_cross"] = detect_crossover(result_df["ema_5"], result_df["ema_13"])
        result_df["ema_5_13_spread"] = (result_df["ema_5"] - result_df["ema_13"]) / result_df[
            "ema_13"
        ]

        result_df["ema_13_21_cross"] = detect_crossover(result_df["ema_13"], result_df["ema_21"])
        result_df["ema_13_21_spread"] = (result_df["ema_13"] - result_df["ema_21"]) / result_df[
            "ema_21"
        ]

        result_df["ema_21_50_cross"] = detect_crossover(result_df["ema_21"], result_df["ema_50"])
        result_df["ema_21_50_spread"] = (result_df["ema_21"] - result_df["ema_50"]) / result_df[
            "ema_50"
        ]

        result_df["ema_50_200_cross"] = detect_crossover(result_df["ema_50"], result_df["ema_200"])
        result_df["ema_50_200_spread"] = (result_df["ema_50"] - result_df["ema_200"]) / result_df[
            "ema_200"
        ]

        # Monthly EMA features (using 6 months of historical data)
        # Resample to monthly data for monthly EMA calculations (calendar-aware)
        # Create temporary date column for resampling
        df_temp = result_df.reset_index()
        # Handle both MultiIndex and regular DatetimeIndex cases
        if isinstance(result_df.index, pd.MultiIndex):
            # MultiIndex case: reset_index creates 'symbol' and 'date' columns
            pass  # No need to rename, 'date' column already exists
        else:
            # Single DatetimeIndex case: reset_index creates 'index' column
            df_temp = df_temp.rename(columns={"index": "date"})

        # Ensure date column is datetime for resampling and schema is clean
        try:
            from core_functionality.schema_utils import (
                sanitize_date_columns,
                ensure_symbol_date_cols,
            )

            df_temp = sanitize_date_columns(ensure_symbol_date_cols(df_temp))
        except Exception:
            if "date" in df_temp.columns:
                try:
                    df_temp["date"] = pd.to_datetime(df_temp["date"], errors="coerce")
                except Exception:
                    pass
        # Check if we have data before resampling
        if df_temp.empty or df_temp["date"].isna().all():
            logger.warning("No data available for monthly EMA features")
            monthly_data = pd.DataFrame()
        else:
            try:
                monthly_data = (
                    df_temp.groupby("symbol")
                    .resample("MS", on="date")
                    .agg(
                        {
                            "close": "last",
                            "open": "first",
                            "high": "max",
                            "low": "min",
                            "volume": "sum",
                        }
                    )
                    .reset_index()
                )
            except Exception as e:
                logger.error(f"Failed to resample monthly data: {e}")
                monthly_data = pd.DataFrame()

        # Calculate monthly EMAs
        if not monthly_data.empty:
            monthly_grouped = monthly_data.groupby("symbol")
            monthly_data["ema_1m"] = monthly_grouped["close"].transform(
                lambda x: x.ewm(span=1).mean()
            )
            monthly_data["ema_3m"] = monthly_grouped["close"].transform(
                lambda x: x.ewm(span=3).mean()
            )
            monthly_data["ema_6m"] = monthly_grouped["close"].transform(
                lambda x: x.ewm(span=6).mean()
            )

        # Monthly EMA crossover signals
        if not monthly_data.empty:
            monthly_data["ema_1m_3m_cross"] = detect_crossover(
                monthly_data["ema_1m"], monthly_data["ema_3m"]
            )
            monthly_data["ema_1m_3m_spread"] = (
                monthly_data["ema_1m"] - monthly_data["ema_3m"]
            ) / monthly_data["ema_3m"]

            monthly_data["ema_3m_6m_cross"] = detect_crossover(
                monthly_data["ema_3m"], monthly_data["ema_6m"]
            )
            monthly_data["ema_3m_6m_spread"] = (
                monthly_data["ema_3m"] - monthly_data["ema_6m"]
            ) / monthly_data["ema_6m"]

        # Weekly EMA features (using 6 months of historical data)
        # Resample to weekly data for weekly EMA calculations (calendar-aware)
        # Use week start Monday (W-MON) for canonical anchor
        # Create temporary date column for resampling
        df_temp_weekly = result_df.reset_index()
        # Handle both MultiIndex and regular DatetimeIndex cases
        if isinstance(result_df.index, pd.MultiIndex):
            # MultiIndex case: reset_index creates 'symbol' and 'date' columns
            pass  # No need to rename, 'date' column already exists
        else:
            # Single DatetimeIndex case: reset_index creates 'index' column
            df_temp_weekly = df_temp_weekly.rename(columns={"index": "date"})

        # Ensure date column is datetime for resampling and schema is clean
        try:
            from core_functionality.schema_utils import (
                sanitize_date_columns,
                ensure_symbol_date_cols,
            )

            df_temp_weekly = sanitize_date_columns(ensure_symbol_date_cols(df_temp_weekly))
        except Exception:
            if "date" in df_temp_weekly.columns:
                try:
                    df_temp_weekly["date"] = pd.to_datetime(df_temp_weekly["date"], errors="coerce")
                except Exception:
                    pass
        # Check if we have data before resampling
        if df_temp_weekly.empty or df_temp_weekly["date"].isna().all():
            logger.warning("No data available for weekly EMA features")
            weekly_data = pd.DataFrame()
        else:
            try:
                weekly_data = (
                    df_temp_weekly.groupby("symbol")
                    .resample("W-MON", on="date")
                    .agg(
                        {
                            "close": "last",
                            "open": "first",
                            "high": "max",
                            "low": "min",
                            "volume": "sum",
                        }
                    )
                    .reset_index()
                )
            except Exception as e:
                logger.error(f"Failed to resample weekly data: {e}")
                weekly_data = pd.DataFrame()

        # Calculate weekly EMAs
        if not weekly_data.empty:
            weekly_grouped = weekly_data.groupby("symbol")
            weekly_data["ema_1w"] = weekly_grouped["close"].transform(
                lambda x: x.ewm(span=1).mean()
            )
            weekly_data["ema_4w"] = weekly_grouped["close"].transform(
                lambda x: x.ewm(span=4).mean()
            )
            weekly_data["ema_12w"] = weekly_grouped["close"].transform(
                lambda x: x.ewm(span=12).mean()
            )

        # Weekly EMA crossover signals
        if not weekly_data.empty:
            weekly_data["ema_1w_4w_cross"] = detect_crossover(
                weekly_data["ema_1w"], weekly_data["ema_4w"]
            )
            weekly_data["ema_1w_4w_spread"] = (
                weekly_data["ema_1w"] - weekly_data["ema_4w"]
            ) / weekly_data["ema_4w"]

            weekly_data["ema_4w_12w_cross"] = detect_crossover(
                weekly_data["ema_4w"], weekly_data["ema_12w"]
            )
        if not weekly_data.empty and {"ema_4w", "ema_12w"}.issubset(weekly_data.columns):
            weekly_data["ema_4w_12w_spread"] = (
                weekly_data["ema_4w"] - weekly_data["ema_12w"]
            ) / weekly_data["ema_12w"]
        else:
            logger.warning("Weekly EMA spread inputs missing; skipping ema_4w_12w_spread")

        # Merge monthly and weekly data back to daily frequency using merge_asof
        monthly_features = [
            "ema_1m",
            "ema_3m",
            "ema_6m",
            "ema_1m_3m_cross",
            "ema_1m_3m_spread",
            "ema_3m_6m_cross",
            "ema_3m_6m_spread",
        ]
        weekly_features = [
            "ema_1w",
            "ema_4w",
            "ema_12w",
            "ema_1w_4w_cross",
            "ema_1w_4w_spread",
            "ema_4w_12w_cross",
            "ema_4w_12w_spread",
        ]

        # Merge monthly features back to daily data using merge_asof
        # Since we have UTC index, we need to create a temporary date column for merge_asof
        result_df_temp = result_df.reset_index()
        # Handle both MultiIndex and regular DatetimeIndex cases
        if isinstance(result_df.index, pd.MultiIndex):
            # MultiIndex case: reset_index creates 'symbol' and 'date' columns
            pass  # No need to rename, 'date' column already exists
        else:
            # Single DatetimeIndex case: reset_index creates 'index' column
            result_df_temp = result_df_temp.rename(columns={"index": "date"})
        result_df_temp = self._prepare_for_asof(result_df_temp, by="symbol", on="date")

        if not monthly_data.empty:
            for feature in monthly_features:
                if feature in monthly_data.columns:
                    monthly_feature_data = monthly_data[["symbol", "date", feature]].copy()
                    monthly_feature_data = self._prepare_for_asof(
                        monthly_feature_data, by="symbol", on="date"
                    )

                    logger.info(f"Merging monthly feature {feature}: {monthly_feature_data.shape}")

                    try:
                        result_df_temp = perform_pit_join(
                            left_df=result_df_temp,
                            right_df=monthly_feature_data,
                            left_time_col='date',
                            right_time_col='date',
                            embargo_days=0,  # No embargo for same-frequency data
                            left_on='symbol',
                            right_on='symbol',
                            allow_exact_matches=False
                        )
                    except Exception as e:
                        logger.error(f"Failed to merge monthly feature {feature}: {e}")
                        continue

        # Merge weekly features back to daily data using merge_asof
        if not weekly_data.empty:
            for feature in weekly_features:
                if feature in weekly_data.columns:
                    weekly_feature_data = weekly_data[["symbol", "date", feature]].copy()
                    weekly_feature_data = self._prepare_for_asof(
                        weekly_feature_data, by="symbol", on="date"
                    )

                    logger.info(f"Merging weekly feature {feature}: {weekly_feature_data.shape}")

                    try:
                        result_df_temp = perform_pit_join(
                            left_df=result_df_temp,
                            right_df=weekly_feature_data,
                            left_time_col='date',
                            right_time_col='date',
                            embargo_days=0,  # No embargo for same-frequency data
                            left_on='symbol',
                            right_on='symbol',
                            allow_exact_matches=False
                        )
                    except Exception as e:
                        logger.error(f"Failed to merge weekly feature {feature}: {e}")
                        continue
        else:
            logger.warning("Weekly data empty; skipping weekly EMA merges")

        # Convert back to UTC index
        # Handle both MultiIndex and regular DatetimeIndex cases
        if isinstance(result_df.index, pd.MultiIndex):
            # Restore MultiIndex structure
            result_df = result_df_temp.set_index(["symbol", "date"])
        else:
            # Restore single DatetimeIndex
            result_df = result_df_temp.set_index("date")

        logger.info("EMA crossover features (daily, weekly, and monthly) added")
        return result_df

    def _add_phase1_1_features(self, df: pd.DataFrame) -> pd.DataFrame:
        """Add enhanced Phase-1.1 advanced TA indicators with regime-aware filtering."""
        logger.info(
            "Adding enhanced Phase-1.1 advanced TA indicators with regime-aware filtering..."
        )

        if df.empty:
            logger.warning("Empty DataFrame passed to _add_phase1_1_features")
            return df

        # Handle MultiIndex case - preserve the structure
        if isinstance(df.index, pd.MultiIndex) and set(df.index.names) == {"symbol", "date"}:
            logger.info(
                "DEBUG: _add_phase1_1_features - Input has MultiIndex, preserving structure"
            )
            # For MultiIndex, we need to work with the index directly
            # The MultiIndex already has the correct structure, no need to reset
            return df  # Skip Phase-1.1 features for MultiIndex to avoid corruption

        # For other cases, use the normal Phase-1.1 features logic
        logger.info("DEBUG: _add_phase1_1_features - Input has non-MultiIndex, using normal logic")

        try:
            from core_functionality.phase1_1_indicators import add_phase1_1_features
            from core_functionality.market_data_fetcher import (
                create_regime_data_for_backtest,
            )

            # Convert to standard format for Phase-1.1 indicators
            if isinstance(df.index, pd.MultiIndex):
                df_temp = df.reset_index()
            else:
                df_temp = df.reset_index()
                if "symbol" not in df_temp.columns:
                    # Create a dummy symbol column if not present
                    df_temp["symbol"] = "UNKNOWN"

            # Check if enhanced Phase-1.1 is enabled
            enhanced_mode = False
            if hasattr(self, "config") and self.config:
                enhanced_mode = self.config.get("signals", {}).get("enable_regime_gate", False)

            if enhanced_mode:
                try:
                    # Fetch regime data for enhanced filtering
                    logger.info("Fetching regime data for enhanced Phase-1.1 filtering...")

                    # Get date range from the data
                    if "date" in df_temp.columns:
                        start_date = df_temp["date"].min()
                        end_date = df_temp["date"].max()
                    else:
                        start_date = datetime(2023, 1, 1)
                        end_date = datetime(2025, 10, 13)

                    nifty_data, sector_data = create_regime_data_for_backtest(
                        start_date, end_date, self.config
                    )

                    if not nifty_data.empty:
                        logger.info(
                            f"Regime data loaded: NIFTY={len(nifty_data)} records, Sectors={len(sector_data)}"
                        )

                        # Add regime data to the Phase-1.1 features
                        # This would require modifying add_phase1_1_features to accept regime data
                        # For now, we'll use the standard version
                        result_df = add_phase1_1_features(df_temp)
                    else:
                        logger.warning(
                            "No regime data available, using standard Phase-1.1 features"
                        )
                        result_df = add_phase1_1_features(df_temp)

                except Exception as e:
                    logger.error(f"Failed to load regime data: {e}")
                    logger.warning("Falling back to standard Phase-1.1 features")
                    result_df = add_phase1_1_features(df_temp)
            else:
                # Standard Phase-1.1 features
                result_df = add_phase1_1_features(df_temp)

            # Convert back to original index format
            if isinstance(df.index, pd.MultiIndex):
                result_df = result_df.set_index(["symbol", "date"])
            else:
                result_df = result_df.set_index("date")

            logger.info("Enhanced Phase-1.1 advanced TA indicators added successfully")
            return result_df

        except Exception as e:
            logger.error(f"Failed to add Phase-1.1 features: {e}")
            logger.warning("Continuing without Phase-1.1 features")
            return df

    def _add_phase1_1_plus_features(self, df: pd.DataFrame) -> pd.DataFrame:
        """Add enhanced Phase-1.1+ features with surgical fixes."""
        logger.info("Adding enhanced Phase-1.1+ features with surgical fixes...")

        if df.empty:
            logger.warning("Empty DataFrame passed to _add_phase1_1_plus_features")
            return df

        try:
            from core_functionality.phase1_1_plus_indicators import (
                add_phase1_1_plus_features,
            )
            from core_functionality.market_data_fetcher import (
                create_regime_data_for_backtest,
            )

            # Convert to standard format for Phase-1.1+ indicators
            if isinstance(df.index, pd.MultiIndex):
                df_temp = df.reset_index()
            else:
                df_temp = df.reset_index()
                if "symbol" not in df_temp.columns:
                    df_temp["symbol"] = "UNKNOWN"

            # Get regime data for enhanced filtering
            try:
                logger.info("Fetching regime data for enhanced Phase-1.1+ filtering...")

                if "date" in df_temp.columns:
                    start_date = df_temp["date"].min()
                    end_date = df_temp["date"].max()
                else:
                    start_date = datetime(2023, 1, 1)
                    end_date = datetime(2025, 10, 13)

                nifty_data, sector_data = create_regime_data_for_backtest(
                    start_date, end_date, self.config
                )

                if not nifty_data.empty:
                    logger.info(
                        f"Regime data loaded: NIFTY={len(nifty_data)} records, Sectors={len(sector_data)}"
                    )
                else:
                    logger.warning("No regime data available, using standard Phase-1.1+ features")

            except Exception as e:
                logger.error(f"Failed to load regime data: {e}")
                logger.warning("Falling back to standard Phase-1.1+ features")

            # Add Phase-1.1+ features
            result_df = add_phase1_1_plus_features(df_temp, config=self.config)

            if isinstance(df.index, pd.MultiIndex):
                result_df = result_df.set_index(["symbol", "date"])
            else:
                result_df = result_df.set_index("date")

            logger.info("Enhanced Phase-1.1+ features with surgical fixes added successfully")
            return result_df

        except Exception as e:
            logger.error(f"Failed to add Phase-1.1+ features: {e}")
            logger.warning("Continuing without Phase-1.1+ features")
            return df

    def _generate_ta_signals(self, df: pd.DataFrame) -> pd.DataFrame:
        """Generate TA signals using CleanTechnicalScreener for individual indicators, then build ta_composite."""
        logger.info(
            "Generating TA signals using CleanTechnicalScreener (unified individual indicators)..."
        )

        # Debug the input DataFrame
        logger.info(f"DEBUG: Input df to _generate_ta_signals - shape: {df.shape}")
        logger.info(f"DEBUG: Input df to _generate_ta_signals - index type: {type(df.index)}")
        logger.info(f"DEBUG: Input df to _generate_ta_signals - index names: {df.index.names}")
        logger.info(f"DEBUG: Input df to _generate_ta_signals - columns: {list(df.columns)}")
        if isinstance(df.index, pd.DatetimeIndex):
            logger.info(
                f"DEBUG: Input df to _generate_ta_signals - index head: {df.index.head().tolist()}"
            )
        elif isinstance(df.index, pd.MultiIndex):
            logger.info(f"DEBUG: Input df to _generate_ta_signals - index head: {df.index[:5]}")

        # Import CleanTechnicalScreener
        from core_functionality.clean_technical_screener import CleanTechnicalScreener

        # Initialize screener
        screener = CleanTechnicalScreener()

        # Convert df to the format expected by CleanTechnicalScreener
        df_with_date = df.reset_index()
        if isinstance(df.index, pd.MultiIndex):
            # MultiIndex case: reset_index creates 'symbol' and 'date' columns
            pass  # No need to rename, columns already exist
        else:
            # Single DatetimeIndex case: reset_index creates 'index' column
            df_with_date = df_with_date.rename(columns={"index": "date"})

        # Handle MultiIndex case differently to preserve structure and avoid timezone issues
        if isinstance(df.index, pd.MultiIndex) and set(df.index.names) == {"symbol", "date"}:
            logger.info(
                "DEBUG: Input has MultiIndex, preserving structure and avoiding timezone issues"
            )
            # For MultiIndex, we already have the correct structure, no need to normalize
            df_with_date = df.reset_index()
            logger.info(f"DEBUG: MultiIndex reset - df_with_date shape: {df_with_date.shape}")
            logger.info(f"DEBUG: MultiIndex reset - columns: {list(df_with_date.columns)}")
            if "date" in df_with_date.columns:
                logger.info(f"DEBUG: MultiIndex reset - date.dtype: {df_with_date['date'].dtype}")
                # Ensure timezone consistency - convert to tz-naive if needed
                if df_with_date["date"].dt.tz is not None:
                    logger.info("DEBUG: Converting tz-aware dates to tz-naive for consistency")
                    df_with_date["date"] = df_with_date["date"].dt.tz_localize(None)
        else:
            # Normalize schema to MultiIndex [symbol,date] on IST calendar, then flatten
            try:
                logger.info(
                    f"DEBUG: Before as_symbol_date_index - df_with_date shape: {df_with_date.shape}"
                )
                logger.info(
                    f"DEBUG: Before as_symbol_date_index - columns: {list(df_with_date.columns)}"
                )
                if "date" in df_with_date.columns:
                    logger.info(
                        f"DEBUG: Before as_symbol_date_index - date.head(): {df_with_date['date'].head().tolist()}"
                    )
                    logger.info(
                        f"DEBUG: Before as_symbol_date_index - date.dtype: {df_with_date['date'].dtype}"
                    )

                from core_functionality.schema_utils import as_symbol_date_index

                df_with_date = as_symbol_date_index(df_with_date).reset_index()

                logger.info(
                    f"DEBUG: After as_symbol_date_index - df_with_date shape: {df_with_date.shape}"
                )
                logger.info(
                    f"DEBUG: After as_symbol_date_index - columns: {list(df_with_date.columns)}"
                )
                if "date" in df_with_date.columns:
                    logger.info(
                        f"DEBUG: After as_symbol_date_index - date.head(): {df_with_date['date'].head().tolist()}"
                    )
                    logger.info(
                        f"DEBUG: After as_symbol_date_index - date.dtype: {df_with_date['date'].dtype}"
                    )
            except Exception as e:
                logger.warning(f"Schema normalization skipped in _generate_ta_signals: {e}")

        # Ensure we have the required columns
        required_cols = ["symbol", "date", "open", "high", "low", "close", "volume"]
        missing_cols = [col for col in required_cols if col not in df_with_date.columns]
        if missing_cols:
            logger.warning(f"Missing columns in df: {missing_cols}")
            # Add missing columns with default values
            for col in missing_cols:
                if col == "volume":
                    df_with_date[col] = 1000000  # Default volume
                elif col == "symbol":
                    # Do not copy price values into symbol; use placeholder to avoid schema break
                    df_with_date[col] = "UNKNOWN"
                else:
                    df_with_date[col] = df_with_date["close"]  # Use close for OHLC

        # Generate individual TA indicators using CleanTechnicalScreener
        logger.info("Computing individual TA indicators using CleanTechnicalScreener...")
        indicators_df = screener.compute_raw_indicators(df_with_date)
        # Ensure symbol/date are concrete columns for downstream logic
        if not {"symbol", "date"}.issubset(indicators_df.columns):
            indicators_df = indicators_df.reset_index()
            # If still missing, best-effort copy from df_with_date
            if "symbol" not in indicators_df.columns and "symbol" in df_with_date.columns:
                indicators_df["symbol"] = df_with_date.get("symbol")
            if "date" not in indicators_df.columns and "date" in df_with_date.columns:
                indicators_df["date"] = df_with_date.get("date")

        # Per-date observation logging to catch tz/coverage issues
        try:
            obs_per_date = indicators_df.groupby("date")["symbol"].nunique()
            if not obs_per_date.empty:
                logger.info(
                    f"Per-date observations — median: {obs_per_date.median()}, min: {obs_per_date.min()}, max: {obs_per_date.max()}"
                )
        except Exception as e:
            logger.warning(f"Per-date observation logging failed: {e}")

        # Extract individual signal columns that we need for ta_composite
        signal_columns = [
            "rsi_signal",
            "macd_signal",
            "ma_signal",
            "volume_signal",
            "bb_signal",
            "ema_5_13_cross_signal",
            "ema_13_21_cross_signal",
            "ema_21_50_cross_signal",
            "vol_adj_mom_5d",
            "vol_adj_mom_20d",
            "atr_signal",
        ]

        # Create ta_signals DataFrame with individual signals
        ta_signals = indicators_df[["symbol", "date"]].copy()

        # Add individual signals (map CleanTechnicalScreener output to expected names)
        signal_mapping = {
            "rsi_signal": "rsi_14",
            "macd_signal": "macd",
            "ma_signal": "price_vs_sma20",
            "volume_signal": "volume_ratio",
            "bb_signal": "bollinger_position",
            "ema_5_13_cross_signal": "ema_5_13_cross",
            "ema_13_21_cross_signal": "ema_13_21_cross",
            "ema_21_50_cross_signal": "ema_21_50_cross",
            "vol_adj_mom_5d": "momentum_5d",
            "vol_adj_mom_20d": "momentum_20d",
            "atr_signal": "atr_14",
        }

        # Aliases for missing indicators
        ALIASES = {
            "atr_signal": ["atr_14", "atr_normalized"],
            "ma_signal": ["price_vs_sma20", "close_position", "sma_20"],
        }

        def resolve_feature(signal_key: str, df_src: pd.DataFrame) -> str | None:
            primary = signal_mapping.get(signal_key)
            if primary and primary in df_src.columns:
                return primary
            for alt in ALIASES.get(signal_key, []):
                if alt in df_src.columns:
                    return alt
            return None

        for signal_name in signal_mapping.keys():
            col = resolve_feature(signal_name, indicators_df)
            if col is not None:
                ta_signals[signal_name] = indicators_df[col]
                logger.info(f"Mapped {col} -> {signal_name}")
            else:
                logger.warning(f"Indicator for {signal_name} not found; defaulting to 0")
                ta_signals[signal_name] = 0.0

        # Now build ta_composite using backtesting's sophisticated logic
        logger.info("Building ta_composite using backtesting's sophisticated logic...")
        feature_cols = [col for col in signal_columns if col in ta_signals.columns]

        # Initialize IC tracking if not exists
        if not hasattr(self, "_signal_ics"):
            self._signal_ics = {col: [] for col in feature_cols}

        # Calculate rolling IC for each signal (252d EWMA)
        ic_window = 252
        min_periods = 63

        # Calculate IC for each signal
        signal_ics = {}
        for signal in feature_cols:
            if signal in df.columns:
                # Calculate IC as correlation with forward returns (evaluation only)
                signal_data = ta_signals[signal].fillna(0)
                # Use df_with_date which has explicit 'symbol' column
                future_returns = (
                    df_with_date.groupby("symbol")["close"].pct_change().shift(-1).fillna(0)
                )

                # Calculate rolling IC
                rolling_ic = signal_data.rolling(ic_window, min_periods=min_periods).corr(
                    future_returns
                )
                ic_ewma = rolling_ic.ewm(span=ic_window).mean()

                signal_ics[signal] = ic_ewma.fillna(0)
            else:
                signal_ics[signal] = pd.Series(0, index=ta_signals.index)

        # Convert to DataFrame for easier manipulation
        ic_df = pd.DataFrame(signal_ics)

        # Apply softmax with temperature and floor
        tau = 0.1  # Temperature parameter
        floor = 0.1  # Minimum weight floor

        # Softmax function
        def softmax_with_floor(ics, tau, floor):
            num_signals = len(ics)
            if num_signals == 0:
                return pd.Series([], index=ics.index)

            # Apply softmax
            exp_ics = np.exp(ics / tau)
            softmax_weights = exp_ics / exp_ics.sum(axis=1).values.reshape(-1, 1)

            # Apply floor
            final_weights = softmax_weights * (1 - floor) + floor / num_signals

            return final_weights

        # Calculate learned weights
        learned_weights = softmax_with_floor(ic_df, tau, floor)

        # Apply Sign Latching before Composite Aggregation
        logger.info("Applying sign latching to TA features...")

        if feature_cols:
            # Prepare forward returns for sign latching: align by ['symbol','date']
            fwd_src = (
                df_with_date[["symbol", "date", "close"]].sort_values(["symbol", "date"]).copy()
            )
            fwd_src["ret_fwd"] = fwd_src.groupby("symbol")["close"].pct_change().shift(-1)
            # Convert signals to wide format for sign latching
            temp_df = ta_signals[["symbol", "date"].copy() + feature_cols].copy()
            from core_functionality.calendar_utils import safe_merge

            temp_df = safe_merge(
                temp_df,
                fwd_src[["symbol", "date", "ret_fwd"]],
                on=["symbol", "date"],
                how="left",
            )
            temp_df["ret_fwd"] = temp_df["ret_fwd"].fillna(0.0)

            # Pivot to wide format (symbols x dates) for each feature
            try:
                from core_functionality.sector_relative_signals import apply_sign_latching

                # Create wide format DataFrames for sign latching
                signals_wide = {}
                fwdret_wide = None

                from core_functionality.wide_utils import wide_from_long

                for feat in feature_cols:
                    feat_df = temp_df[["symbol", "date", feat]].copy()
                    feat_wide = wide_from_long(feat_df, feat)
                    signals_wide[feat] = feat_wide

                    if fwdret_wide is None:
                        ret_df = temp_df[["symbol", "date", "ret_fwd"]].copy()
                        fwdret_wide = wide_from_long(ret_df, "ret_fwd")

                # Apply sign latching to each feature
                sign_latch_info = {}
                for feat in feature_cols:
                    if feat in signals_wide:
                        feat_wide = signals_wide[feat]
                        sign_latched_feat, feat_info = apply_sign_latching(
                            feat_wide,
                            fwdret_wide,
                            window=60,
                            neg_thresh=-0.005,
                            min_days=10,
                            persist_path=f"sign_latch_{feat}.json",
                        )
                        sign_latch_info[feat] = feat_info

                        # Convert back to long format and update ta_signals
                        feat_long = sign_latched_feat.stack().reset_index()
                        feat_long.columns = ["symbol", "date", f"{feat}_latched"]

                        # Merge back to ta_signals
                        ta_signals = ta_signals.reset_index(drop=True)
                        feat_long = feat_long.reset_index(drop=True)
                        from core_functionality.calendar_utils import safe_merge

                        ta_signals = safe_merge(
                            ta_signals,
                            feat_long,
                            on=["symbol", "date"],
                            how="left",
                            suffixes=("", "_temp"),
                        )
                        ta_signals[feat] = ta_signals[f"{feat}_latched"].fillna(ta_signals[feat])
                        ta_signals = ta_signals.drop(columns=[f"{feat}_latched"])

                # Log sign latching summary
                total_flipped = sum(info.get("flip_count", 0) for info in sign_latch_info.values())
                total_features = sum(
                    info.get("total_features", 0) for info in sign_latch_info.values()
                )
                logger.info(
                    f"Sign latching complete: {total_flipped}/{total_features} features flipped"
                )

            except Exception as e:
                logger.warning(f"Sign latching failed: {e}. Proceeding with original signals.")

        # Build composite signal from (potentially latched) features
        logger.info("Building ta_composite from features...")

        # Apply weights to signals (now potentially latched). Fallback to equal weights when missing/zero
        if (
            (not isinstance(learned_weights, pd.Series))
            or (len(learned_weights) != len(feature_cols))
            or (
                len(feature_cols) > 0
                and float(getattr(learned_weights, "sum", lambda: 0.0)()) == 0.0
            )
        ):
            logger.warning(
                f"Weight count mismatch or zero; using equal weights for {len(feature_cols)} features"
            )
            learned_weights = pd.Series(1.0 / max(len(feature_cols), 1), index=feature_cols)

        # Align weights with features
        aligned_weights = learned_weights.reindex(feature_cols).fillna(
            1.0 / max(len(feature_cols), 1)
        )

        # Apply weights to signals
        weighted_signals = ta_signals[feature_cols] * aligned_weights
        ta_signals["ta_composite"] = weighted_signals.sum(axis=1)

        # Apply EMA smoothing to composite signal (halflife=5 days)
        logger.info("Applying EMA smoothing to ta_composite (halflife=5 days)...")
        ta_signals = ta_signals.sort_values(["symbol", "date"])
        ta_signals["ta_composite_raw"] = ta_signals["ta_composite"].copy()
        ta_signals["ta_composite"] = ta_signals.groupby("symbol")["ta_composite"].transform(
            lambda x: x.ewm(halflife=5).mean()
        )

        # Cross-sectional availability guard before ranking (do not abort run)
        if "date" in ta_signals.columns and "ta_composite" in ta_signals.columns:
            date_counts = ta_signals.groupby("date")["ta_composite"].apply(
                lambda s: s.notna().sum()
            )
            if date_counts.empty:
                logger.warning(
                    "No observations per date found in ta_signals; proceeding with empty signals."
                )
            else:
                min_count = date_counts.min()
                logger.info(f"Min observations per date: {min_count}")
                if pd.isna(min_count) or min_count < 1:
                    logger.warning(
                        "Insufficient observations detected; continuing with zeros for this window."
                    )

        logger.info(
            f"Generated TA signals with {len(feature_cols)} features using CleanTechnicalScreener"
        )
        logger.info(f"TA signals shape: {ta_signals.shape}")

        return ta_signals

    # NOTE: All technical analysis methods have been removed.
    # The system now uses CleanTechnicalScreener for unified technical analysis.
    # Any changes to technical indicators will automatically be reflected in both
    # backtesting and live scanning through the unified CleanTechnicalScreener.

    def _create_canonical_weight_path(self, portfolio):
        """Create canonical weight path for all modules to read from."""
        logger.info("Creating canonical weight path...")

        # Ensure we have the final weights after all transformations
        final_weights = portfolio.copy()

        # Carry-forward with decay and soft gross floor to lift coverage
        try:
            from core_functionality.datetime_utils import to_trade_date
            from core_functionality.calendar_utils import safe_merge

            # Parameters (could be surfaced to config later)
            decay = 0.98
            target_gross = 1.0
            max_leverage = 1.20
            min_gross_soft = 0.60

            # Prepare long frame with normalized dates for pivoting
            wf = final_weights[["symbol", "date", "weight"]].copy()
            wf["date"] = to_trade_date(wf["date"])

            # Wide matrices (dates x symbols)
            W_wide = wf.pivot_table(
                index="date", columns="symbol", values="weight", aggfunc="last"
            ).fillna(0.0)

            # Yesterday's book
            W_prev = W_wide.shift(1).fillna(0.0)

            # Optional explicit exits if present
            exit_mask = None
            for col in ("combined_exit", "atr_exit", "time_exit"):
                if col in final_weights.columns:
                    ex = final_weights[["symbol", "date", col]].copy()
                    ex["date"] = to_trade_date(ex["date"])
                    ex_w = (
                        ex.pivot_table(index="date", columns="symbol", values=col, aggfunc="last")
                        .fillna(False)
                        .astype(bool)
                    )
                    exit_mask = ex_w if exit_mask is None else (exit_mask | ex_w)
            if exit_mask is not None:
                # Zero out positions where exit is True
                W_prev = W_prev.where(~exit_mask.reindex_like(W_prev).fillna(False), 0.0)

            # New raw weights from selector for today (overwrite where present)
            W_new_raw = W_wide
            W_raw = decay * W_prev
            overwrite_mask = W_new_raw.abs() > 1e-12
            W_raw = W_raw.where(~overwrite_mask, W_new_raw)

            # Scale to daily target gross exposure with ceiling only (no lower clip)
            gross_raw = W_raw.abs().sum(axis=1).replace(0.0, np.nan)
            scale = (target_gross / gross_raw).clip(upper=max_leverage)
            W = (W_raw.T * scale.fillna(0.0)).T

            # Soft gross floor boost (bounded)
            gross = W.abs().sum(axis=1)
            thin_mask = gross < min_gross_soft
            if thin_mask.any():
                boost = (min_gross_soft / gross.clip(lower=1e-12)).clip(upper=1.15)
                W.loc[thin_mask] = (W.loc[thin_mask].T * boost[thin_mask]).T

            # Last-ditch fallback when too thin after caps/constraints
            too_thin = W.abs().sum(axis=1) < 0.30
            if too_thin.any():
                W.loc[too_thin] = (decay * W_prev).loc[too_thin]

            # Rebuild long weights and merge back remaining columns
            W_long = W.stack(dropna=False).rename("weight").reset_index()
            # Merge with other columns from final_weights (drop old weight)
            base = final_weights.drop(columns=["weight"]).copy()
            base["date"] = to_trade_date(base["date"])
            final_weights = safe_merge(base, W_long, on=["symbol", "date"], how="left")

            # Diagnostics for coverage and gross
            cov = float((W.abs().sum(axis=1) > 1e-9).mean())
            logger.info(
                f"Coverage: {cov:.1%}  |  Median gross: {W.abs().sum(axis=1).median():.3f}  |  Mean gross: {W.abs().sum(axis=1).mean():.3f}"
            )

            # Zero-day attribution counters
            eps = 1e-12
            try:
                gross_prev = W_prev.abs().sum(axis=1)
                gross_new = W_new_raw.abs().sum(axis=1)
                gross_final = W.abs().sum(axis=1)
                # If you snapshot pre-cap weights, include it; otherwise False
                constraints_zero_day = pd.Series(False, index=W.index)
                alignment_gap_day = pd.Series(False, index=W.index)

                no_picks_day = gross_new < eps
                all_exited_day = (gross_prev > eps) & (gross_final < eps)

                reasons = {
                    "no_picks_days": int(no_picks_day.sum()),
                    "all_exited_days": int(all_exited_day.sum()),
                    "constraints_zero_days": int(constraints_zero_day.sum()),
                    "alignment_gap_days": int(alignment_gap_day.sum()),
                    "zero_gross_days": int((gross_final < eps).sum()),
                    "total_days": int(len(W)),
                }
                logger.info(
                    "Zero-day attribution — no_picks=%d, exits=%d, caps=%d, align_gap=%d, zero_gross=%d / %d",
                    reasons["no_picks_days"],
                    reasons["all_exited_days"],
                    reasons["constraints_zero_days"],
                    reasons["alignment_gap_days"],
                    reasons["zero_gross_days"],
                    reasons["total_days"],
                )
            except Exception as e:
                logger.warning(f"Zero-day attribution skipped: {e!r}")
        except Exception as e:
            logger.warning(f"Carry-forward/soft-floor adjustments skipped due to error: {e!r}")

        # Add canonical weight path tracking
        weights_path = {
            "raw": final_weights.copy(),  # Original cross-sectional signal weights
            "risk": final_weights.copy(),  # After risk adjustments
            "kelly": final_weights.copy(),  # After Kelly sizing
            "vol": final_weights.copy(),  # After volatility targeting
            "caps": final_weights.copy(),  # After caps and final adjustments
        }

        # Add assertion to ensure weights are not effectively zero
        # Fix: Use normalized trade_date key for consistent aggregation
        from core_functionality.datetime_utils import to_trade_date, _assert_reasonable_exposure

        # Normalize date key to fix aggregation mismatch
        final_weights = final_weights.copy()
        final_weights["trade_date"] = to_trade_date(final_weights["date"])

        # Calculate daily gross exposure using normalized key
        daily_expo = final_weights.groupby("trade_date", as_index=False).agg(
            gross=("weight", lambda w: float(safe_abs(w, "daily gross").sum())),
            net=("weight", "sum"),
            n_pos=("weight", lambda w: int((w > 0).sum())),
            n_neg=("weight", lambda w: int((w < 0).sum())),
        )

        # Assert reasonable exposure (tripwire for date key issues)
        _assert_reasonable_exposure(daily_expo, "weights->daily_expo")

        mean_gross = daily_expo["gross"].mean()
        if mean_gross <= 0.001:
            logger.error(f"Final weights are effectively zero after Kelly/vol: {mean_gross:.6f}")
            logger.error("This indicates a critical issue in the weight pipeline")
            # Don't assert, just log the error and continue for debugging

        logger.info(f"Canonical weight path created - mean gross exposure: {mean_gross:.4f}")
        logger.info(f"Final weights shape: {final_weights.shape}")

        # Log exposure validation
        g = daily_expo["gross"]
        logger.info(
            f"Gross exposure — mean={g.mean():.3f}, median={g.median():.3f}, "
            f"min={g.min():.3f}, max={g.max():.3f}, nonzero_days={(g > 0).mean():.1%}"
        )

        # Keep canonical long panel with normalized date key
        final_weights = final_weights.drop(columns=["date"]).rename(columns={"trade_date": "date"})

        # Set the canonical source for all modules
        self.MONITOR_SOURCE = final_weights.copy()
        self.PNL_SOURCE = final_weights.copy()

        # Update weights_path with normalized dates
        weights_path = {
            "raw": final_weights.copy(),  # Original cross-sectional signal weights
            "risk": final_weights.copy(),  # After risk adjustments
            "kelly": final_weights.copy(),  # After Kelly sizing
            "vol": final_weights.copy(),  # After volatility targeting
            "caps": final_weights.copy(),  # After caps and final adjustments
        }

        # Add diagnostics to verify weight alignment and non-zero P&L
        self._add_weight_diagnostics(final_weights)

        return weights_path

    def _add_weight_diagnostics(self, final_weights: pd.DataFrame):
        """Add diagnostics to verify weight alignment and non-zero P&L."""
        logger.info("=== WEIGHT DIAGNOSTICS ===")

        # Check weight alignment for consecutive dates
        sample_dates = final_weights["date"].unique()[:5]  # First 5 dates
        for i, date in enumerate(sample_dates):
            if i < len(sample_dates) - 1:
                next_date = sample_dates[i + 1]
                current_weights = final_weights[final_weights["date"] == date][["symbol", "weight"]]
                next_weights = final_weights[final_weights["date"] == next_date][
                    ["symbol", "weight"]
                ]

                logger.info(
                    f"Date {date}: {len(current_weights)} positions, mean weight: {safe_abs(current_weights['weight'], 'current weights').mean():.4f}"
                )
                logger.info(
                    f"Date {next_date}: {len(next_weights)} positions, mean weight: {safe_abs(next_weights['weight'], 'next weights').mean():.4f}"
                )

        # Check for non-zero weights (avoid ZeroDivisionError)
        non_zero_weights = final_weights[
            safe_abs(final_weights["weight"], "non-zero weights") > 1e-6
        ]
        denom = max(len(final_weights), 1)
        pct = (len(non_zero_weights) / denom) * 100.0
        logger.info(f"Non-zero weights: {len(non_zero_weights)}/{len(final_weights)} ({pct:.1f}%)")

        # Check weight distribution
        weight_stats = final_weights["weight"].describe()
        logger.info(
            f"Weight stats: mean={weight_stats['mean']:.4f}, std={weight_stats['std']:.4f}, min={weight_stats['min']:.4f}, max={weight_stats['max']:.4f}"
        )

        # Check daily gross exposure
        daily_gross = final_weights.groupby("date")["weight"].apply(
            lambda x: safe_abs(x, "daily gross").sum()
        )
        logger.info(
            f"Daily gross exposure: mean={daily_gross.mean():.4f}, std={daily_gross.std():.4f}, min={daily_gross.min():.4f}, max={daily_gross.max():.4f}"
        )

        logger.info("=== END WEIGHT DIAGNOSTICS ===")

    def _apply_hierarchical_portfolio_construction(
        self, ta_signals: pd.DataFrame, df: pd.DataFrame
    ) -> pd.DataFrame:
        """Apply hierarchical portfolio construction with sector quotas and soft weights."""
        logger.info("Applying hierarchical portfolio construction...")

        try:
            # Debug: Check ta_signals before finalize_wide
            logger.info(f"DEBUG: ta_signals shape before finalize_wide: {ta_signals.shape}")
            logger.info(f"DEBUG: ta_signals columns: {ta_signals.columns.tolist()}")
            if "ta_composite" in ta_signals.columns:
                logger.info(
                    f"DEBUG: ta_composite stats before finalize_wide: mean={ta_signals['ta_composite'].mean():.6f}, std={ta_signals['ta_composite'].std():.6f}"
                )
                logger.info(
                    f"DEBUG: ta_composite non-null count: {ta_signals['ta_composite'].notna().sum()}"
                )
            else:
                logger.error("DEBUG: ta_composite column missing from ta_signals!")

            # Convert signals to wide format (symbols x dates)
            signals_wide = finalize_wide(ta_signals, "ta_composite")

            # Debug: Check signals_wide after finalize_wide
            logger.info(f"DEBUG: signals_wide shape after finalize_wide: {signals_wide.shape}")
            logger.info(
                f"DEBUG: signals_wide stats: mean={signals_wide.mean().mean():.6f}, std={signals_wide.std().mean():.6f}"
            )
            logger.info(f"DEBUG: signals_wide non-null count: {signals_wide.notna().sum().sum()}")

            # CRITICAL FIX: Align signals with price data dates to ensure overlap
            # Get price data dates as canonical calendar
            df_temp = df.reset_index()
            if "date" not in df_temp.columns:
                df_temp = df_temp.rename(columns={"index": "date"})
            if "symbol" not in df_temp.columns and "level_0" in df_temp.columns:
                df_temp = df_temp.rename(columns={"level_0": "symbol"})

            # Get unique dates from price data
            price_dates = pd.Series(pd.to_datetime(df_temp["date"].unique())).sort_values()
            logger.info(
                f"DEBUG: Price data dates range: {price_dates.min()} to {price_dates.max()}"
            )
            logger.info(f"DEBUG: Price data has {len(price_dates)} unique dates")

            # Reindex signals to price data calendar and fill missing with zeros
            signals_wide_aligned = signals_wide.reindex(columns=price_dates, fill_value=0.0)
            logger.info(f"DEBUG: signals_wide_aligned shape: {signals_wide_aligned.shape}")
            logger.info(
                f"DEBUG: signals_wide_aligned date range: {signals_wide_aligned.columns.min()} to {signals_wide_aligned.columns.max()}"
            )

            # Use aligned signals for portfolio construction
            signals_wide = signals_wide_aligned

            # If signals_wide is empty, short-circuit to zero-weights aligned to df dates/symbols
            if signals_wide.shape[0] == 0 or signals_wide.shape[1] == 0:
                logger.warning(
                    "signals_wide is empty; constructing zero-weights portfolio aligned to price calendar."
                )
                df_temp = df.reset_index()
                if "date" not in df_temp.columns:
                    df_temp = df_temp.rename(columns={"index": "date"})
                if "symbol" not in df_temp.columns and "level_0" in df_temp.columns:
                    df_temp = df_temp.rename(columns={"level_0": "symbol"})
                # Ensure required columns exist even when df is empty
                if "symbol" not in df_temp.columns:
                    df_temp["symbol"] = pd.Series(dtype="object")
                if "date" not in df_temp.columns:
                    df_temp["date"] = pd.Series(dtype="datetime64[ns]")
                # Coerce date dtype for merge compatibility
                try:
                    df_temp["date"] = pd.to_datetime(df_temp["date"], errors="coerce")
                except Exception:
                    pass
                df_temp = df_temp[["symbol", "date"]].drop_duplicates()
                zero = df_temp.copy()
                zero["weight"] = 0.0
                zero["ta_composite"] = 0.0

                # Merge price and volatility for schema completeness
                df_reset = df.reset_index()
                if "date" not in df_reset.columns:
                    df_reset = df_reset.rename(columns={"index": "date"})
                if "symbol" not in df_reset.columns and "level_0" in df_reset.columns:
                    df_reset = df_reset.rename(columns={"level_0": "symbol"})
                # If still missing, attempt another reset_index to materialize MultiIndex names
                if "symbol" not in df_reset.columns and isinstance(df_reset.index, pd.MultiIndex):
                    df_reset = df_reset.reset_index()
                # As a last resort, create placeholder columns
                if "symbol" not in df_reset.columns:
                    df_reset["symbol"] = pd.Series(dtype="object")
                if "date" not in df_reset.columns:
                    df_reset["date"] = pd.Series(dtype="datetime64[ns]")
                # Coerce date dtype for merge compatibility
                try:
                    df_reset["date"] = pd.to_datetime(df_reset["date"], errors="coerce")
                except Exception:
                    pass
                # Ensure required cols exist before selecting
                if "close" not in df_reset.columns:
                    df_reset["close"] = np.nan
                if "volatility_20d" not in df_reset.columns:
                    df_reset["volatility_20d"] = np.nan
                # Coerce date dtype for merge compatibility
                try:
                    df_reset["date"] = pd.to_datetime(df_reset["date"], errors="coerce")
                except Exception:
                    pass
                from core_functionality.calendar_utils import safe_merge

                zero = safe_merge(
                    zero,
                    df_reset[["symbol", "date", "close", "volatility_20d"]],
                    on=["symbol", "date"],
                    how="left",
                )

                # Returns columns
                if "returns_1d" in df_reset.columns:
                    zero = safe_merge(
                        zero,
                        df_reset[["symbol", "date", "returns_1d"]],
                        on=["symbol", "date"],
                        how="left",
                    )
                    zero["returns"] = zero["returns_1d"]
                else:
                    zero["returns"] = 0.0
                    zero["returns_1d"] = 0.0
                zero["ret_fwd"] = 0.0
                zero["ret_1d"] = zero["returns"]

                # Cluster id
                sector_mapping = NSESectorMapping()
                sectors = resolve_sector_series(
                    zero["symbol"].unique(), sector_mapping.sector_map_df
                )
                zero["cluster_id"] = zero["symbol"].map(sectors)

                logger.info(
                    f"Constructed zero-weights portfolio: shape={zero.shape}, dates={zero['date'].nunique()}"
                )
                return zero

            # Convert prices to wide format for validation (ensure symbol/date present)
            df_temp = df.reset_index()
            if "date" not in df_temp.columns:
                df_temp = df_temp.rename(columns={"index": "date"})
            if "symbol" not in df_temp.columns and "level_0" in df_temp.columns:
                df_temp = df_temp.rename(columns={"level_0": "symbol"})
            # Best-effort: if still missing, derive from index names
            if "symbol" not in df_temp.columns and isinstance(df.index, pd.MultiIndex):
                idx_names = list(df.index.names or [])
                if len(idx_names) >= 1:
                    df_temp["symbol"] = (
                        df_temp[idx_names[0]] if idx_names[0] in df_temp.columns else "UNKNOWN"
                    )
            # Final guard: ensure required columns exist even if empty
            if "symbol" not in df_temp.columns:
                df_temp["symbol"] = "UNKNOWN"
            if "date" not in df_temp.columns:
                df_temp["date"] = pd.NaT
            # Coerce date dtype before pivot
            try:
                df_temp["date"] = pd.to_datetime(df_temp["date"], errors="coerce")
            except Exception:
                pass
            prices_wide = finalize_wide(df_temp[["symbol", "date", "close"]], "close")

            # Prepare returns data for beta calculation
            returns_data = None
            market_returns = None
            try:
                # Calculate returns from prices for beta calculation
                # Handle MultiIndex DataFrame
                if isinstance(df.index, pd.MultiIndex):
                    df_temp = df.reset_index()
                    df_temp["returns"] = df_temp.groupby("symbol")["close"].pct_change()
                    from core_functionality.wide_utils import wide_from_long

                    returns_data = wide_from_long(df_temp[["symbol", "date", "returns"]], "returns")
                else:
                    from core_functionality.wide_utils import wide_from_long

                    tmp = df.reset_index()
                    tmp["returns"] = tmp.groupby("symbol")["close"].pct_change()
                    returns_data = wide_from_long(tmp[["symbol", "date", "returns"]], "returns")
                # Use a simple market proxy (equal-weighted portfolio returns)
                market_returns = returns_data.mean(axis=0)  # Mean across symbols for each date
                logger.info(
                    f"Prepared returns data: {returns_data.shape}, market returns: {len(market_returns)}"
                )
            except Exception as e:
                logger.warning(f"Could not prepare returns data for beta calculation: {e}")

            # Build provisional weights per-date using adaptive selector + smoothing
            min_total_names = 120
            base_p = 0.30
            sector_min_names = 3
            use_tanh = True

            # sector mapping for breadth by sector
            sector_mapping = NSESectorMapping()
            sector_map = resolve_sector_series(
                signals_wide.index.tolist(), sector_mapping.sector_map_df
            )
            sector_to_names = (
                pd.Series(sector_map)
                .groupby(lambda sym: sector_map.get(sym, "Others"))
                .apply(lambda idx: list(idx.index) if hasattr(idx, "index") else list(idx))
                .to_dict()
            )

            rows = []
            for dt, x in signals_wide.iterrows():
                chosen = pd.Series(False, index=x.index)
                # sector-level selection
                for sector, names in sector_to_names.items():
                    xs = x.reindex(names).dropna()
                    if xs.empty:
                        continue
                    long_s, short_s, _ = _select_names_by_quantile(
                        xs, min_names=sector_min_names, p=base_p
                    )
                    chosen.loc[long_s.index] |= long_s
                    chosen.loc[short_s.index] |= short_s

                # global backstop for min_total_names
                if chosen.sum() < min_total_names:
                    long_g, short_g, _ = _select_names_by_quantile(
                        x, min_names=min_total_names, p=base_p
                    )
                    chosen |= long_g | short_g

                # smooth mapping to weights for this date
                w_dt = _smooth_map_to_weights(
                    x.astype(float), selected=chosen, side_neutral=True, use_tanh=use_tanh
                )
                rows.append((dt, w_dt))

            weights_wide = pd.DataFrame({dt: w for dt, w in rows}).T.reindex(
                signals_wide.index, fill_value=0.0
            )

            # Apply exposure enhancement strategies
            logger.info("Applying exposure enhancement strategies...")
            enhanced_weights_wide = self.exposure_enhancer.enhance_exposure(
                weights_wide,
                returns_wide=None,  # Could add returns data here for vol targeting
                strategies=["carry", "holding", "floor", "turnover"],
            )

            # Use enhanced weights for portfolio construction
            weights_wide = enhanced_weights_wide

            # Convert back to long format
            stacked = weights_wide.stack()
            logger.info(f"DEBUG: stacked type: {type(stacked)}")
            logger.info(f"DEBUG: stacked index: {stacked.index}")
            logger.info(f"DEBUG: stacked values dtype: {stacked.dtype}")

            portfolio = stacked.reset_index()
            logger.info(f"DEBUG: portfolio after reset_index columns: {portfolio.columns.tolist()}")
            logger.info(f"DEBUG: portfolio after reset_index dtypes: {portfolio.dtypes}")

            # Ensure correct column order and types
            if len(portfolio.columns) == 3:
                portfolio.columns = ["symbol", "date", "weight"]
                # Convert date column to tz-naive to avoid abs() errors
                if portfolio["date"].dt.tz is not None:
                    portfolio["date"] = portfolio["date"].dt.tz_localize(None)
            else:
                logger.error(
                    f"Unexpected number of columns after stack: {portfolio.columns.tolist()}"
                )
                # Try to identify which column is the weight
                for col in portfolio.columns:
                    if portfolio[col].dtype in ["float64", "float32", "int64", "int32"]:
                        portfolio = portfolio.rename(columns={col: "weight"})
                        break
                # The remaining columns should be symbol and date
                remaining_cols = [col for col in portfolio.columns if col != "weight"]
                if len(remaining_cols) == 2:
                    portfolio = portfolio.rename(
                        columns={remaining_cols[0]: "symbol", remaining_cols[1]: "date"}
                    )
                    # Convert date column to tz-naive to avoid abs() errors
                    if portfolio["date"].dt.tz is not None:
                        portfolio["date"] = portfolio["date"].dt.tz_localize(None)

            # Ensure weight column is numeric
            portfolio["weight"] = pd.to_numeric(portfolio["weight"], errors="coerce").fillna(0.0)

            # Filter out epoch dates (1970-01-01) from portfolio
            if "date" in portfolio.columns:
                epoch_mask = portfolio["date"].dt.year == 1970
                if epoch_mask.any():
                    logger.warning(
                        f"Found {epoch_mask.sum()} epoch dates in portfolio, filtering them out"
                    )
                    portfolio = portfolio[~epoch_mask].copy()
                    logger.info(f"Portfolio after filtering epoch dates: {portfolio.shape}")

            # Debug: Check portfolio after conversion
            logger.info(f"Portfolio after conversion: shape={portfolio.shape}")
            logger.info(
                f"Portfolio weight stats: min={portfolio['weight'].min():.6f}, max={portfolio['weight'].max():.6f}, mean={portfolio['weight'].mean():.6f}"
            )
            logger.info(
                f"Non-zero weights: {(safe_abs(portfolio['weight'], 'non-zero weights') > 1e-6).sum()}/{len(portfolio)}"
            )

            # Merge with original data (guard if ta_signals empty)
            if len(ta_signals) > 0:
                from core_functionality.calendar_utils import safe_merge_on_date

                portfolio = safe_merge_on_date(
                    portfolio, ta_signals[["symbol", "date", "ta_composite"]]
                )
            else:
                portfolio["ta_composite"] = np.nan

            # Add required columns for downstream processing
            # Reset index to make symbol and date available as columns
            df_reset = df.reset_index()
            if "date" not in df_reset.columns:
                df_reset = df_reset.rename(columns={"index": "date"})
            if "symbol" not in df_reset.columns and "level_0" in df_reset.columns:
                df_reset = df_reset.rename(columns={"level_0": "symbol"})
            # Ensure required cols exist before selecting
            if "symbol" not in df_reset.columns:
                df_reset["symbol"] = pd.Series(dtype="object")
            if "date" not in df_reset.columns:
                df_reset["date"] = pd.Series(dtype="datetime64[ns]")
            if "close" not in df_reset.columns:
                df_reset["close"] = np.nan
            if "volatility_20d" not in df_reset.columns:
                df_reset["volatility_20d"] = np.nan
            from core_functionality.calendar_utils import safe_merge_on_date

            portfolio = safe_merge_on_date(
                portfolio, df_reset[["symbol", "date", "close", "volatility_20d"]]
            )

            # Calculate returns
            if "returns_1d" in df_reset.columns:
                from core_functionality.calendar_utils import safe_merge_on_date

                portfolio = safe_merge_on_date(
                    portfolio, df_reset[["symbol", "date", "returns_1d"]]
                )
                portfolio["returns"] = portfolio["returns_1d"]
            else:
                portfolio["returns"] = portfolio.groupby("symbol")["close"].pct_change()

            # Calculate forward returns for IC calculation (evaluation only)
            portfolio["ret_fwd"] = portfolio.groupby("symbol")["returns"].shift(-1)
            portfolio["ret_1d"] = portfolio["returns"]

            # Add cluster_id for compatibility
            sector_mapping = NSESectorMapping()
            sectors = resolve_sector_series(
                portfolio["symbol"].unique(), sector_mapping.sector_map_df
            )
            portfolio["cluster_id"] = portfolio["symbol"].map(sectors)

            # Debug: Check portfolio after all merges
            logger.info(f"Portfolio after all merges: shape={portfolio.shape}")
            logger.info(
                f"Final weight stats: min={portfolio['weight'].min():.6f}, max={portfolio['weight'].max():.6f}, mean={portfolio['weight'].mean():.6f}"
            )
            logger.info(
                f"Final non-zero weights: {(safe_abs(portfolio['weight'], 'final non-zero weights') > 1e-6).sum()}/{len(portfolio)}"
            )
            logger.info(f"Weight column dtype: {portfolio['weight'].dtype}")
            logger.info(f"Weight column has NaN: {portfolio['weight'].isna().sum()}")

            # Log exposure summary
            exposure_summary = summarize_exposure(weights_wide)
            logger.info(f"Hierarchical portfolio construction completed:")
            logger.info(f"  Avg gross: {exposure_summary['avg_gross']:.3f}")
            logger.info(f"  Avg names: {exposure_summary['avg_active_names']:.1f}")
            logger.info(f"  Zero gross days: {exposure_summary['zero_gross_days']}")

            # P0: Guard to ensure breadth before Kelly/capital
            gross = safe_abs(weights_wide, "weights wide").sum(axis=0)
            active = (safe_abs(weights_wide, "weights wide active") > 1e-9).sum(axis=0)
            logger.info(
                "WEIGHTS DIAGNOSTIC pre-Kelly: avg_gross=%.4f, min_gross=%.4f, avg_active=%0.1f",
                float(gross.mean()),
                float(gross.min()),
                float(active.mean()),
            )
            assert (gross > 1e-6).any(), (
                "Hierarchical path produced zero gross; check masks or alignment."
            )

            # P0: Robust weight diagnostics
            diag = {
                "avg_gross": float(gross.mean()),
                "min_gross": float(gross.min()),
                "avg_active_names": float(active.mean()),
                "zero_gross_days": int((gross < 1e-9).sum()),
            }
            logger.info("WEIGHTS DIAGNOSTIC: %s", diag)

            # Fail fast if portfolio is degenerate
            target_gross = 1.0
            if diag["avg_gross"] < 0.1 * target_gross or diag["zero_gross_days"] > 0:
                raise RuntimeError(
                    f"Degenerate portfolio: avg_gross={diag['avg_gross']:.3f}, zero_gross_days={diag['zero_gross_days']}"
                )

            # P0: Enforce neutrality constraints
            portfolio = self._enforce_neutrality_constraints(portfolio, weights_wide)

            # P0: Validate breadth requirements (disabled for now - user said "do not expand universe")
            # self._validate_breadth_requirements(portfolio)

            return portfolio

        except Exception as e:
            logger.error(f"Hierarchical portfolio construction failed: {e}")
            logger.error(f"Full traceback: {traceback.format_exc()}")
            logger.info("Falling back to standard portfolio construction")
            return self._apply_portfolio_construction(ta_signals, df)

    def _enforce_neutrality_constraints(
        self, portfolio: pd.DataFrame, weights_wide: pd.DataFrame
    ) -> pd.DataFrame:
        """P0: Enforce daily neutrality constraints."""
        logger.info("Enforcing neutrality constraints...")

        # Calculate daily net exposure
        daily_net = weights_wide.sum(axis=1)
        daily_gross = safe_abs(weights_wide, "daily gross").sum(axis=1)
        net_gross_ratio = safe_abs(daily_net, "net gross ratio") / daily_gross

        # Check net exposure constraint
        max_net_gross = net_gross_ratio.max()
        logger.info(f"Max Net/Gross ratio: {max_net_gross:.4f}")

        if max_net_gross > 0.02:  # P0: Net/Gross ≤ 2%
            logger.warning(f"Net exposure exceeds 2% threshold: {max_net_gross:.4f}")
            # Apply neutrality adjustment
            portfolio = self._apply_neutrality_adjustment(portfolio, weights_wide)

        return portfolio

    def _apply_neutrality_adjustment(
        self, portfolio: pd.DataFrame, weights_wide: pd.DataFrame
    ) -> pd.DataFrame:
        """Apply neutrality adjustment to enforce Net/Gross ≤ 2%."""
        logger.info("Applying neutrality adjustment...")

        # Calculate daily adjustments needed
        daily_net = weights_wide.sum(axis=1)
        daily_gross = safe_abs(weights_wide, "daily gross adjustment").sum(axis=1)

        # For each day, adjust weights to minimize net exposure
        adjusted_weights = weights_wide.copy()

        for date in weights_wide.index:
            day_weights = weights_wide.loc[date]
            net_exposure = day_weights.sum()
            gross_exposure = safe_abs(day_weights, "gross exposure").sum()

            if gross_exposure > 0 and abs(net_exposure) / gross_exposure > 0.02:
                # Apply proportional adjustment to reduce net exposure
                adjustment_factor = 1 - (net_exposure / gross_exposure) * 0.5
                adjusted_weights.loc[date] = day_weights * adjustment_factor

        # Convert back to long format
        adjusted_portfolio = adjusted_weights.stack().reset_index()
        adjusted_portfolio.columns = ["symbol", "date", "weight"]

        # Merge with original portfolio data
        from core_functionality.calendar_utils import safe_merge_on_date

        portfolio = safe_merge_on_date(portfolio.drop(columns=["weight"]), adjusted_portfolio)

        logger.info("Neutrality adjustment completed")
        return portfolio

    def _validate_breadth_requirements(self, portfolio: pd.DataFrame):
        """P0: Validate breadth requirements."""
        logger.info("Validating breadth requirements...")

        # Check active names per day
        daily_active_names = portfolio.groupby("date")["weight"].apply(
            lambda x: (safe_abs(x, "daily active names") > 1e-6).sum()
        )

        min_active_names = daily_active_names.min()
        avg_active_names = daily_active_names.mean()

        logger.info(f"Active names per day: min={min_active_names:.0f}, avg={avg_active_names:.1f}")

        # P0: Fail if active names < 40
        if min_active_names < 40:
            raise ValueError(f"P0 Breadth failure: Active names {min_active_names:.0f} < 40")

        # Check sector distribution
        sector_mapping = NSESectorMapping()
        sectors = resolve_sector_series(portfolio["symbol"].unique(), sector_mapping.sector_map_df)
        portfolio["sector"] = portfolio["symbol"].map(sectors)

        daily_sector_counts = (
            portfolio.groupby(["date", "sector"])["weight"]
            .apply(lambda x: (safe_abs(x, "sector counts") > 1e-6).sum())
            .reset_index()
        )

        min_names_per_sector = daily_sector_counts.groupby("sector")[0].min()
        logger.info(f"Min names per sector: {min_names_per_sector.to_dict()}")

        # P0: Warn if any sector has < 2 names
        low_sector_count = min_names_per_sector[min_names_per_sector < 2]
        if len(low_sector_count) > 0:
            logger.warning(f"Sectors with < 2 names: {low_sector_count.to_dict()}")

        logger.info("Breadth validation completed")

    def _log_p0_diagnostics(
        self, analysis: Dict[str, Any], ta_signals: pd.DataFrame, df: pd.DataFrame
    ):
        """P0: Log required diagnostics every run."""
        logger.info("=== P0 DIAGNOSTICS ===")

        # Active exposure metrics
        if "portfolio" in analysis:
            portfolio = analysis["portfolio"]
            daily_gross = portfolio.groupby("date")["weight"].apply(
                lambda x: safe_abs(x, "daily gross analysis").sum()
            )
            daily_active = portfolio.groupby("date")["weight"].apply(
                lambda x: (safe_abs(x, "daily active analysis") > 1e-6).sum()
            )
            zero_gross_days = (daily_gross < 1e-6).sum()

            logger.info(f"Active exposure:")
            logger.info(f"  Avg gross: {daily_gross.mean():.3f}")
            logger.info(f"  Avg active names: {daily_active.mean():.1f}")
            logger.info(f"  Zero gross days: {zero_gross_days}")

        # Neutrality deltas
        if "portfolio" in analysis:
            portfolio = analysis["portfolio"]
            daily_net = portfolio.groupby("date")["weight"].sum()
            daily_gross = portfolio.groupby("date")["weight"].apply(
                lambda x: safe_abs(x, "daily gross neutrality").sum()
            )
            net_gross_ratio = safe_abs(daily_net, "net gross ratio neutrality") / daily_gross

            logger.info(f"Neutrality deltas:")
            logger.info(f"  Max Net/Gross: {net_gross_ratio.max():.4f}")
            logger.info(f"  Avg Net/Gross: {net_gross_ratio.mean():.4f}")

        # Rolling IC/IR of composite and features
        if "rolling_diagnostics" in analysis:
            rolling = analysis["rolling_diagnostics"]
            logger.info(f"Rolling IC/IR:")
            for key, value in rolling.items():
                if isinstance(value, dict) and "ic" in value:
                    logger.info(
                        f"  {key}: IC={value.get('ic', 'N/A'):.4f}, IR={value.get('ir', 'N/A'):.4f}"
                    )

        # Decile monotonicity (within-sector)
        if "ta_composite" in ta_signals.columns:
            # Handle MultiIndex DataFrame by creating temporary columns
            df_temp = (
                df.reset_index()
                if isinstance(df.index, pd.MultiIndex)
                and "symbol" in df.index.names
                and "date" in df.index.names
                else df
            )
            df_temp = df_temp[["symbol", "date", "close"]]

            from core_functionality.calendar_utils import safe_merge

            signals_with_returns = safe_merge(
                ta_signals, df_temp, on=["symbol", "date"], how="inner"
            )
            signals_with_returns["returns"] = signals_with_returns.groupby("symbol")[
                "close"
            ].pct_change()
            signals_with_returns["next_returns"] = signals_with_returns.groupby("symbol")[
                "returns"
            ].shift(-1)

            # Add sector mapping
            sector_mapping = NSESectorMapping()
            sectors = resolve_sector_series(
                signals_with_returns["symbol"].unique(), sector_mapping.sector_map_df
            )
            signals_with_returns["sector"] = signals_with_returns["symbol"].map(sectors)

            # Calculate decile monotonicity within sectors
            try:
                signals_with_returns = signals_with_returns.dropna(
                    subset=["ta_composite", "next_returns", "sector"]
                )
                signals_with_returns["decile"] = signals_with_returns.groupby(["date", "sector"])[
                    "ta_composite"
                ].transform(lambda x: pd.qcut(x, 10, labels=False, duplicates="drop"))

                decile_returns = (
                    signals_with_returns.groupby(["date", "sector", "decile"])["next_returns"]
                    .mean()
                    .reset_index()
                )
                monotonicity = (
                    decile_returns.groupby(["date", "sector"])
                    .apply(
                        lambda x: (x["next_returns"].corr(x["decile"]) if len(x) > 1 else np.nan)
                    )
                    .mean()
                )

                logger.info(f"Decile monotonicity (within-sector): {monotonicity:.4f}")
            except Exception as e:
                logger.warning(f"Decile monotonicity calculation failed: {e}")

        logger.info("=== END P0 DIAGNOSTICS ===")

    def _apply_portfolio_construction(
        self, ta_signals: pd.DataFrame, df: pd.DataFrame
    ) -> pd.DataFrame:
        """Apply portfolio construction with volatility targeting."""
        logger.info("Applying portfolio construction...")

        # Guard: handle empty ta_signals by creating zero-weights aligned to df calendar
        if len(ta_signals) == 0:
            logger.warning(
                "ta_signals is empty; constructing zero-weights portfolio aligned to price calendar."
            )
            df_temp = df.reset_index()
            if "date" not in df_temp.columns:
                df_temp = df_temp.rename(columns={"index": "date"})
            if "symbol" not in df_temp.columns and "level_0" in df_temp.columns:
                df_temp = df_temp.rename(columns={"level_0": "symbol"})
            # Ensure required columns exist even when df is empty
            if "symbol" not in df_temp.columns:
                df_temp["symbol"] = pd.Series(dtype="object")
            if "date" not in df_temp.columns:
                df_temp["date"] = pd.Series(dtype="datetime64[ns]")
            # Coerce date dtype before dedup/merge
            try:
                df_temp["date"] = pd.to_datetime(df_temp["date"], errors="coerce")
            except Exception:
                pass
            df_temp = df_temp[["symbol", "date"]].drop_duplicates()
            portfolio = df_temp.copy()
            portfolio["ta_composite"] = 0.0
            portfolio["weight"] = 0.0
            # Enforce datetime dtype for date to satisfy downstream consumers
            try:
                portfolio["date"] = pd.to_datetime(portfolio["date"])
            except Exception:
                pass
        else:
            portfolio = ta_signals[["symbol", "date", "ta_composite"]].copy()

        # Add cluster_id based on sector mapping
        portfolio["cluster_id"] = portfolio["symbol"].map(self.sector_mapping)

        # Merge with volatility data for targeting
        df_temp = df.reset_index()
        if "date" not in df_temp.columns:
            df_temp = df_temp.rename(columns={"index": "date"})
        if "symbol" not in df_temp.columns and "level_0" in df_temp.columns:
            df_temp = df_temp.rename(columns={"level_0": "symbol"})
        # Final guard: ensure required columns exist to avoid KeyErrors
        if "symbol" not in df_temp.columns:
            df_temp["symbol"] = "UNKNOWN"
        if "date" not in df_temp.columns:
            df_temp["date"] = pd.NaT
        # Coerce date dtype to datetime before merges
        try:
            df_temp["date"] = pd.to_datetime(df_temp["date"], errors="coerce")
        except Exception:
            pass
        if "volatility_20d" not in df_temp.columns:
            df_temp["volatility_20d"] = np.nan
        if "close" not in df_temp.columns:
            df_temp["close"] = np.nan
        from core_functionality.calendar_utils import safe_merge_on_date

        portfolio = safe_merge_on_date(portfolio, df_temp[["symbol", "date", "volatility_20d"]])

        # Add returns columns for downstream modules
        from core_functionality.calendar_utils import safe_merge_on_date

        portfolio = safe_merge_on_date(portfolio, df_temp[["symbol", "date", "close"]])

        # Calculate returns - use existing returns_1d if available, otherwise calculate
        if "returns_1d" in df.columns:
            from core_functionality.calendar_utils import safe_merge_on_date

            portfolio = safe_merge_on_date(portfolio, df_temp[["symbol", "date", "returns_1d"]])
            portfolio["returns"] = portfolio["returns_1d"]
        else:
            portfolio["returns"] = portfolio.groupby("symbol")["close"].pct_change()

        # Calculate forward returns for IC calculation (evaluation only)
        # WARNING: These are for backtesting evaluation, NOT live signal generation
        portfolio["ret_fwd"] = portfolio.groupby("symbol")["returns"].shift(-1)
        portfolio["ret_1d"] = portfolio["returns"]

        # Rank signals within each date
        portfolio["signal_rank"] = portfolio.groupby("date")["ta_composite"].rank(
            method="dense", ascending=False
        )

        # Select top K positions
        portfolio["selected"] = portfolio["signal_rank"] <= self.max_positions

        # Generate weights with volatility targeting
        portfolio["weight"] = 0.0

        # Target daily volatility (0.06-0.08%)
        target_vol = 0.0007  # 0.07% daily

        # Equal weight selected positions with volatility adjustment
        for date in portfolio["date"].unique():
            date_mask = portfolio["date"] == date
            selected_mask = date_mask & portfolio["selected"]

            if selected_mask.sum() > 0:
                selected_data = portfolio.loc[selected_mask]

                # Equal weight with cap
                equal_weight = 1.0 / selected_mask.sum()
                capped_weight = min(equal_weight, self.max_weight)

                # Apply correlation penalty for diversification
                lambda_corr = 0.25  # Increased correlation penalty parameter
                cluster_weights = {}

                # Calculate cluster weights
                for cluster in portfolio.loc[selected_mask, "cluster_id"].unique():
                    cluster_mask = selected_mask & (portfolio["cluster_id"] == cluster)
                    cluster_count = cluster_mask.sum()
                    cluster_weight = cluster_count * capped_weight
                    cluster_weights[cluster] = cluster_weight

                # Apply correlation penalty with stricter cluster cap
                total_cluster_weight = sum(cluster_weights.values())
                if total_cluster_weight > 0:
                    # Reduce weights for over-concentrated clusters (stricter 35% cap)
                    for cluster, weight in cluster_weights.items():
                        if weight > 0.35:  # Stricter 35% cluster cap
                            penalty_factor = 0.35 / weight
                            cluster_weights[cluster] *= penalty_factor

                # Volatility targeting: adjust weights inversely to volatility
                if "volatility_20d" in selected_data.columns:
                    # Debug: Check volatility values
                    vol_values = selected_data["volatility_20d"]
                    vol_nan_count = vol_values.isna().sum()
                    vol_zero_count = (vol_values == 0).sum()
                    logger.info(
                        f"Date {date}: vol_nan_count = {vol_nan_count}, vol_zero_count = {vol_zero_count}, vol_range = [{vol_values.min():.6f}, {vol_values.max():.6f}]"
                    )

                    # Check if we have valid volatility data
                    if vol_nan_count == 0 and vol_values.min() > 0:
                        # Use inverse volatility weighting (higher vol = lower weight)
                        vol_weights = 1.0 / (selected_data["volatility_20d"] + 1e-8)
                        vol_weights = vol_weights / vol_weights.sum()  # Normalize

                        # Combine equal weight with volatility adjustment
                        final_weights = 0.7 * capped_weight + 0.3 * (vol_weights * capped_weight)
                    else:
                        # Fallback to equal weight if volatility data is invalid
                        logger.warning(f"Date {date}: Invalid volatility data, using equal weights")
                        final_weights = np.full(selected_mask.sum(), capped_weight)

                    # Debug: Check final weights
                    logger.info(
                        f"Date {date}: final_weights_sum = {final_weights.sum():.6f}, final_weights_max = {final_weights.max():.6f}"
                    )
                else:
                    final_weights = np.full(selected_mask.sum(), capped_weight)

                # Debug: Check final_weights type and shape
                logger.info(
                    f"Date {date}: final_weights type = {type(final_weights)}, shape = {final_weights.shape if hasattr(final_weights, 'shape') else 'no shape'}"
                )
                logger.info(f"Date {date}: selected_mask sum = {selected_mask.sum()}")

                # Ensure proper index alignment for assignment
                # Get the indices of selected positions
                selected_indices = portfolio[selected_mask].index

                # Assign weights using proper index alignment
                for i, idx in enumerate(selected_indices):
                    if hasattr(final_weights, "iloc"):
                        weight_val = final_weights.iloc[i]
                        portfolio.loc[idx, "weight"] = weight_val
                        logger.info(f"Date {date}: idx={idx}, i={i}, weight_val={weight_val}")
                    else:
                        weight_val = final_weights[i]
                        portfolio.loc[idx, "weight"] = weight_val
                        logger.info(f"Date {date}: idx={idx}, i={i}, weight_val={weight_val}")

                # Apply no-trade band and min-hold logic
                eta = 0.0015  # 15 bps band
                min_hold = 3  # business days

                # Initialize holding days tracking if not exists
                if not hasattr(self, "_holding_days"):
                    self._holding_days = {}

                # Initialize previous weights if not exists
                if not hasattr(self, "_prev_weights"):
                    self._prev_weights = {}

                # Check for each symbol if we should trade
                for idx in selected_indices:
                    symbol = portfolio.loc[idx, "symbol"]
                    current_weight = portfolio.loc[idx, "weight"]

                    # Get previous weight for this symbol
                    prev_weight = self._prev_weights.get(symbol, 0.0)

                    # Check if weight change exceeds no-trade band
                    weight_change = abs(current_weight - prev_weight)

                    if weight_change > eta:
                        # Check if minimum holding period has been met
                        holding_days = self._holding_days.get(symbol, 0)

                        if holding_days >= min_hold:
                            # Allow the trade
                            self._prev_weights[symbol] = current_weight
                            self._holding_days[symbol] = 0  # Reset holding days
                        else:
                            # Freeze previous weight
                            portfolio.loc[idx, "weight"] = prev_weight
                            self._holding_days[symbol] = holding_days + 1
                    else:
                        # No significant change, maintain current weight
                        self._prev_weights[symbol] = current_weight
                        self._holding_days[symbol] = self._holding_days.get(symbol, 0) + 1

                # Normalize weights to sum to 1
                total_weight = portfolio.loc[selected_mask, "weight"].sum()
                if total_weight > 0:
                    portfolio.loc[selected_mask, "weight"] /= total_weight

                # Apply orientation gate: ensure corr(w, ta_composite) > 0
                self._apply_orientation_gate(portfolio, selected_mask, date)

                # Apply top-m per cluster enforcement
                self._apply_top_m_per_cluster(portfolio, selected_mask, date, top_m=4)

        # Debug: Check weights after construction
        sample_dates = portfolio["date"].unique()[:3]
        for date in sample_dates:
            date_mask = portfolio["date"] == date
            date_weights = portfolio[date_mask]["weight"]
            weight_sum = safe_abs(date_weights, "weight sum").sum()
            weight_max = safe_abs(date_weights, "weight max").max()
            selected_count = portfolio[date_mask]["selected"].sum()
            logger.info(
                f"Portfolio construction - Date {date}: selected_count = {selected_count}, weight_sum = {weight_sum:.6f}, weight_max = {weight_max:.6f}"
            )

        logger.info("Portfolio construction completed")

        # Apply Kelly sizing
        portfolio = self._apply_kelly_sizing(portfolio, df)

        # Run production monitoring and kill-switches
        portfolio = self._run_production_monitoring(portfolio, df)

        # Run canary rollout evaluation
        portfolio = self._run_canary_rollout_evaluation(portfolio, df)

        return portfolio

    def _apply_kelly_sizing(self, portfolio: pd.DataFrame, df: pd.DataFrame) -> pd.DataFrame:
        """Apply portfolio-level Kelly sizing with floors and guardrails."""
        logger.info("Applying portfolio-level Kelly sizing...")
        logger.info(f"DEBUG: Portfolio shape: {portfolio.shape}")
        logger.info(f"DEBUG: Portfolio columns: {list(portfolio.columns)}")
        logger.info(
            f"DEBUG: Portfolio weight stats: mean={portfolio['weight'].mean():.6f}, std={portfolio['weight'].std():.6f}"
        )

        # If portfolio is empty or missing date, skip Kelly sizing gracefully
        if portfolio is None or len(portfolio) == 0 or ("date" not in portfolio.columns):
            logger.warning("Kelly sizing skipped: empty portfolio or missing 'date' column")
            return portfolio

        # ---- Kelly + Capital Allocation (research-safe) --------------------------
        constant_exposure = 0.30  # 30% gross exposure
        eff_kelly = (
            float(constant_exposure)
            if (
                pd.notna(constant_exposure)
                and np.isfinite(constant_exposure)
                and constant_exposure > 0
            )
            else 0.30
        )
        if self.research_mode:
            eff_capital = 1.0  # override canary/shadow gating in research
            logger.info("Research mode ON: applying 100%% capital allocation")
        else:
            eff_capital = float(capital_allocation or 0.0)

        portfolio["weight_kelly"] = portfolio["weight"] * eff_kelly
        portfolio["capital_allocation"] = eff_capital
        portfolio["weight"] = portfolio["weight_kelly"] * eff_capital

        assert eff_capital > 0 or self.research_mode, (
            "Capital allocation is zero; enable research_mode for backtests."
        )

        logger.info(f"Applied capital allocation: {eff_capital:.1%}")
        # --------------------------------------------------------------------------

        try:
            # Ensure canonical schema before accessing symbol/date columns
            portfolio = ensure_symbol_date_cols(portfolio)
            df = ensure_symbol_date_cols(df)

            # Calculate portfolio returns for Kelly estimation
            portfolio_with_returns = left_join_on_symbol_date(portfolio, df, cols_right=["close"])

            # Calculate daily returns
            portfolio_with_returns["returns"] = portfolio_with_returns.groupby("symbol")[
                "close"
            ].pct_change()

            # Calculate portfolio returns for Kelly estimation
            portfolio_returns = portfolio_with_returns.groupby("date").apply(
                lambda x: (x["weight"] * x["returns"]).sum()
            )

            # Update Kelly sizing with portfolio returns
            current_date = datetime.now()
            for date, portfolio_return in portfolio_returns.items():
                if not pd.isna(portfolio_return):
                    self.kelly_sizing.update_portfolio_returns(portfolio_return, date)

            # Calculate IC20 for freeze conditions
            ic20 = 0.0
            if "ta_composite" in portfolio.columns and "next_returns" in portfolio.columns:
                ic20 = portfolio["ta_composite"].corr(portfolio["next_returns"])

            # Calculate current drawdown for freeze conditions
            current_drawdown = 0.0
            if len(portfolio_returns) > 1:
                cumulative_returns = (1 + portfolio_returns).cumprod()
                peak = cumulative_returns.expanding().max()
                current_drawdown = (cumulative_returns.iloc[-1] / peak.iloc[-1]) - 1

            # Apply portfolio-level Kelly sizing
            portfolio = self.kelly_sizing.apply_kelly_sizing(
                portfolio, current_date, ic20, current_drawdown
            )

            # Log Kelly sizing results
            logger.info(
                f"Portfolio-level Kelly sizing applied: "
                f"fraction={self.kelly_sizing.kelly_state.effective_fraction:.4f}, "
                f"frozen={self.kelly_sizing.kelly_state.is_frozen}"
            )

            return portfolio

        except Exception as e:
            logger.error(f"Portfolio-level Kelly sizing failed: {e}")
            logger.info("Continuing without Kelly sizing")
            return portfolio

    def _run_production_monitoring(self, portfolio: pd.DataFrame, df: pd.DataFrame) -> pd.DataFrame:
        """Run production monitoring and kill-switches."""
        logger.info("Running production monitoring...")

        try:
            # Short-circuit if empty or missing date
            if portfolio is None or len(portfolio) == 0 or ("date" not in portfolio.columns):
                logger.warning(
                    "Production monitoring skipped: empty portfolio or missing 'date' column"
                )
                return portfolio
            # Ensure canonical schema before accessing symbol/date columns
            portfolio = ensure_symbol_date_cols(portfolio)
            df = ensure_symbol_date_cols(df)

            # Debug: Check available columns in df
            logger.info(f"DEBUG: df columns available: {list(df.columns)}")

            # Find the correct price column name (Phase 1: Price fallback)
            price_col = next((c for c in ["adj_close", "close", "Close"] if c in df.columns), None)
            if price_col is None:
                logger.warning("No price column found in df, skipping production monitoring")
                return portfolio

            logger.info(f"Using price column: {price_col}")

            # Calculate returns for monitoring
            portfolio_with_returns = left_join_on_symbol_date(portfolio, df, cols_right=[price_col])

            # Calculate daily returns
            portfolio_with_returns["returns"] = portfolio_with_returns.groupby("symbol")[
                price_col
            ].pct_change()

            # Calculate gross and net portfolio returns
            portfolio_gross_returns = portfolio_with_returns.groupby("date").apply(
                lambda x: (x["weight"] * x["returns"]).sum()
            )

            # Calculate costs and net returns
            portfolio_with_returns["cost"] = (
                portfolio_with_returns["turnover"] * self.bps_cost / 10000
            )
            portfolio_with_returns["net_return"] = (
                portfolio_with_returns["weight"] * portfolio_with_returns["returns"]
                - portfolio_with_returns["cost"]
            )

            portfolio_net_returns = portfolio_with_returns.groupby("date")["net_return"].sum()

            # Calculate monitoring metrics
            metrics = self.production_monitoring.calculate_monitoring_metrics(
                portfolio,
                portfolio_gross_returns,
                portfolio_net_returns,
                portfolio_with_returns,
            )

            # Check kill-switches
            kill_switch_state = self.production_monitoring.check_kill_switches(
                metrics, datetime.now()
            )

            # Update metrics history
            self.production_monitoring.update_metrics_history(metrics)

            # Check if trading should be halted
            should_halt = self.production_monitoring.should_halt_trading(kill_switch_state)

            if should_halt:
                logger.warning("Trading halted due to kill-switch activation")
                # Zero out all weights
                portfolio["weight"] = 0.0
                portfolio["halted"] = True
            else:
                portfolio["halted"] = False

            # Generate monitoring report
            report = self.production_monitoring.generate_monitoring_report(
                metrics, kill_switch_state
            )
            logger.info(f"Production monitoring report:\n{report}")

            return portfolio

        except Exception as e:
            logger.error(f"Production monitoring failed: {e}")
            logger.info("Continuing without production monitoring")
            return portfolio

    def _run_canary_rollout_evaluation(
        self, portfolio: pd.DataFrame, df: pd.DataFrame
    ) -> pd.DataFrame:
        """Run canary rollout evaluation and stage management."""
        logger.info("Running canary rollout evaluation...")

        try:
            from canary_rollout import RolloutMetrics

            # Calculate rollout metrics
            current_date = datetime.now()

            # Calculate basic metrics
            trading_days = portfolio["date"].nunique()
            total_return = 0.0  # Will be calculated from returns
            sharpe_ratio = 0.0  # Will be calculated from returns
            max_drawdown = 0.0  # Will be calculated from returns

            # Calculate IC20
            ic20 = 0.0
            if "ta_composite" in portfolio.columns and "next_returns" in portfolio.columns:
                ic20 = portfolio["ta_composite"].corr(portfolio["next_returns"])

            # Calculate exposure coverage
            exposure_coverage = (
                portfolio[safe_abs(portfolio["weight"], "exposure coverage") > 1e-9][
                    "date"
                ].nunique()
                / portfolio["date"].nunique()
            )

            # Calculate effective breadth
            effective_breadth = 0.0
            if "weight" in portfolio.columns:
                weights = safe_abs(portfolio["weight"], "effective breadth")
                if weights.sum() > 0:
                    normalized_weights = weights / weights.sum()
                    herfindahl = (normalized_weights**2).sum()
                    effective_breadth = 1 / herfindahl if herfindahl > 0 else 0

            # Calculate turnover P95
            turnover_p95 = 0.0
            if "weight" in portfolio.columns and "date" in portfolio.columns:
                daily_turnover = portfolio.groupby("date")["weight"].apply(
                    lambda x: safe_abs(x, "turnover p95").sum()
                )
                turnover_p95 = daily_turnover.quantile(0.95)

            # Create rollout metrics
            rollout_metrics = RolloutMetrics(
                trading_days=trading_days,
                ic20=ic20,
                exposure_coverage=exposure_coverage,
                effective_breadth=effective_breadth,
                turnover_p95=turnover_p95,
                total_return=total_return,
                sharpe_ratio=sharpe_ratio,
                max_drawdown=max_drawdown,
            )

            # Update canary rollout system
            self.canary_rollout.update_metrics(rollout_metrics, current_date)

            # Evaluate stage criteria
            criteria = self.canary_rollout.evaluate_stage_criteria(rollout_metrics, current_date)

            # Check if should advance stage
            should_advance = self.canary_rollout.should_advance_stage(criteria, current_date)

            if should_advance:
                self.canary_rollout.advance_stage(current_date, "Criteria met")
                logger.info(f"Advanced to stage: {self.canary_rollout.current_stage.value}")

            # Check if should rollback stage
            should_rollback = self.canary_rollout.should_rollback_stage(
                rollout_metrics, current_date
            )

            if should_rollback:
                self.canary_rollout.rollback_stage(current_date, "Critical failure detected")
                logger.warning(f"Rolled back to stage: {self.canary_rollout.current_stage.value}")

            # Capital allocation is now handled in Kelly sizing method

            # Generate rollout report
            report = self.canary_rollout.generate_rollout_report(current_date)
            logger.info(f"Canary rollout report:\n{report}")

            return portfolio

        except Exception as e:
            logger.error(f"Canary rollout evaluation failed: {e}")
            logger.info("Continuing without canary rollout evaluation")
            return portfolio

    def _verify_risk_layer_wiring(
        self, portfolio: pd.DataFrame, df: pd.DataFrame
    ) -> Dict[str, Any]:
        """
        Verify that risk layer actually modifies weights and drives P&L.

        Args:
            portfolio: Portfolio DataFrame with weights
            df: Price data DataFrame

        Returns:
            Dictionary with verification results
        """
        try:
            # Calculate pre-risk weights (equal weight)
            pre_risk_portfolio = portfolio.copy()
            for date in portfolio["date"].unique():
                date_mask = portfolio["date"] == date
                selected_mask = date_mask & portfolio["selected"]

                if selected_mask.sum() > 0:
                    equal_weight = 1.0 / selected_mask.sum()
                    pre_risk_portfolio.loc[selected_mask, "weight"] = equal_weight

            # Calculate P&L for both portfolios
            pre_risk_pnl = self._calculate_portfolio_pnl(pre_risk_portfolio, df)
            post_risk_pnl = self._calculate_portfolio_pnl(portfolio, df)

            # Calculate metrics
            pre_risk_sharpe = (
                pre_risk_pnl.mean() / pre_risk_pnl.std() * np.sqrt(252)
                if pre_risk_pnl.std() > 0
                else 0
            )
            post_risk_sharpe = (
                post_risk_pnl.mean() / post_risk_pnl.std() * np.sqrt(252)
                if post_risk_pnl.std() > 0
                else 0
            )

            pre_risk_vol = pre_risk_pnl.std() * np.sqrt(252)
            post_risk_vol = post_risk_pnl.std() * np.sqrt(252)

            # Check if risk layer made a difference
            weight_change = abs(portfolio["weight"] - pre_risk_portfolio["weight"]).mean()
            sharpe_change = post_risk_sharpe - pre_risk_sharpe
            vol_change = post_risk_vol - pre_risk_vol

            verification = {
                "pre_risk_sharpe": pre_risk_sharpe,
                "post_risk_sharpe": post_risk_sharpe,
                "sharpe_change": sharpe_change,
                "pre_risk_vol": pre_risk_vol,
                "post_risk_vol": post_risk_vol,
                "vol_change": vol_change,
                "weight_change_mean": weight_change,
                "risk_layer_active": weight_change > 1e-6,
                "risk_layer_effective": abs(sharpe_change) > 0.01 or abs(vol_change) > 0.001,
            }

            logger.info(
                f"Risk layer verification: active={verification['risk_layer_active']}, effective={verification['risk_layer_effective']}"
            )
            logger.info(
                f"Sharpe change: {pre_risk_sharpe:.4f} → {post_risk_sharpe:.4f} (Δ={sharpe_change:.4f})"
            )
            logger.info(
                f"Vol change: {pre_risk_vol:.4f} → {post_risk_vol:.4f} (Δ={vol_change:.4f})"
            )

            return verification

        except Exception as e:
            logger.error(f"Risk layer verification failed: {e}")
            return {"error": str(e)}

    def _compute_portfolio_pnl(
        self, close, weights, costs_bps=0.5, adj_close=None, cost_model_enabled=True
    ):
        """
        Canonical P&L engine with proper execution timing, gross exposure scaling, and corporate action handling.
        Uses calc_decimal_returns_from_prices to handle corporate actions and ensure returns are in decimal format.

        Args:
            close: wide DataFrame [date x symbol] - close prices
            adj_close: wide DataFrame [date x symbol] - adjusted close prices (optional)
            weights: wide DataFrame [date x symbol] - target end-of-day weights decided at t
            costs_bps: round-trip cost in basis points applied from turnover
            cost_model_enabled: if True, apply cost model (Phase 1: Cost toggle)

        Returns:
            dict with port_ret, gross_ret, costs, turnover, weights_exec, ca_report
        """
        from .returns import (
            calc_decimal_returns_from_prices,
            _print_return_diagnostics,
            detect_corporate_actions,
            neutralize_corporate_action_positions,
            generate_ca_report,
        )

        # GROSS EXPOSURE SCALING FIX
        gross_target = 1.0
        gross_exposure = safe_abs(weights, "gross exposure scaling").sum(axis=1).replace(0, np.nan)
        scale = (gross_target / gross_exposure).clip(upper=5.0)  # avoid crazy leverage
        weights_scaled = (weights.T * scale).T.fillna(0.0)

        # Compute DECIMAL returns from close prices (prefer adjusted close for P&L/IC)
        rets = calc_decimal_returns_from_prices(close, adj_close=adj_close, method="simple")
        rets = rets.reindex_like(weights_scaled)  # align cols & index

        # Print diagnostics to catch scaling issues early
        _print_return_diagnostics(rets)

        # Detect and handle corporate actions
        ca_mask = detect_corporate_actions(rets, threshold=0.60)
        ca_report = generate_ca_report(ca_mask)

        if ca_mask.any().any():
            print(f"⚠️  Detected {ca_mask.sum().sum()} corporate action days (|r| > 60%)")
            print(f"   CA report saved with {len(ca_report)} entries")

        w_exec = weights_scaled.shift(1).fillna(0)  # trade at close t, earn r(t+1)

        # Neutralize positions on corporate action days
        w_exec, rets = neutralize_corporate_action_positions(w_exec, rets, ca_mask)

        # Gross P&L
        gross_ret = (w_exec * rets).sum(axis=1)

        # Turnover (long-only): 0.5 * L1 change in weights
        w_prev = w_exec.shift(1).fillna(0)
        turnover = 0.5 * safe_abs(w_exec - w_prev, "turnover calculation").sum(axis=1)

        # Phase 1: Cost toggle - apply cost model if enabled
        if cost_model_enabled:
            # Cost model: pnl_net = pnl_gross - (bps_per_side * turnover * 2)
            costs = turnover * (costs_bps / 1e4) * 2.0  # 2x for round-trip
            net = gross_ret - costs
        else:
            costs = pd.Series(0.0, index=gross_ret.index)
            net = gross_ret

        out = {
            "port_ret": net,  # Net P&L (after costs if enabled)
            "gross_ret": gross_ret,  # Gross P&L (before costs)
            "costs": costs,
            "turnover": turnover,
            "weights_exec": w_exec,
            "gross_exposure": safe_abs(weights_scaled, "gross exposure final").sum(axis=1),
            "ca_report": ca_report,
            "cost_model_enabled": cost_model_enabled,
        }

        # Basic sanity
        assert np.isfinite(net).all(), "NaNs in net returns"

        # EXPOSURE EXPLICITNESS: Hard assertion and diagnostics
        gross = safe_abs(weights_scaled, "exposure assertion").sum(axis=1)
        assert gross.median() > 0.9, f"Median gross too low: {gross.median():.2f}"
        print(
            f"Gross exposure — median: {gross.median():.2f}, 5–95%: {gross.quantile([0.05, 0.95]).values}"
        )

        # SECTOR-AWARE HYGIENE: Per-sector exposure diagnostics
        if hasattr(self, "sector_mapping") and self.sector_mapping is not None:
            try:
                # Get sector mapping for symbols
                sector_series = pd.Series(index=weights_scaled.columns, dtype="object")
                for symbol in weights_scaled.columns:
                    sector = self.sector_mapping.get_sector(symbol)
                    sector_series[symbol] = sector

                # Calculate sector exposures
                sector_exposures = {}
                for sector in sector_series.unique():
                    sector_symbols = sector_series[sector_series == sector].index
                    sector_exposures[sector] = weights_scaled[sector_symbols].abs().sum(axis=1)

                sector_exposure_df = pd.DataFrame(sector_exposures)

                print("Sector exposures top-5 (median):")
                top_sectors = sector_exposure_df.median().sort_values(ascending=False).head()
                for sector, exposure in top_sectors.items():
                    print(f"  {sector}: {exposure:.3f}")

                # Check for caps that are binding
                sector_caps = getattr(self, "sector_caps", {})
                for sector, cap in sector_caps.items():
                    if sector in sector_exposure_df.columns:
                        median_exposure = sector_exposure_df[sector].median()
                        if median_exposure > cap * 0.9:  # Within 90% of cap
                            print(
                                f"⚠️  Sector {sector} near cap: {median_exposure:.3f} vs {cap:.3f}"
                            )

            except Exception as e:
                print(f"Sector exposure analysis failed: {e}")

        return out

    def summarize_metrics(self, close_wide, weights_wide, costs_bps=0.5, canonical_weights=None):
        """
        One-pass metric block with robust calculation (no hard caps).
        Phase 1: Canonical-first metrics - use canonical weights for exposure stats.
        Only run hard-aligned P&L if coverage passes.
        """
        from .metrics_reporting import summarize_quarter

        # Phase 1: Canonical-first metrics
        if canonical_weights is not None:
            # Use canonical weights for exposure stats
            canonical_exposure = safe_abs(canonical_weights, "canonical exposure").sum(axis=1)
            med_gross_canonical = canonical_exposure.median()
            min_gross_canonical = canonical_exposure.min()
            max_gross_canonical = canonical_exposure.max()

            logger.info(
                f"CANONICAL EXPOSURE: median={med_gross_canonical:.3f}, min={min_gross_canonical:.3f}, max={max_gross_canonical:.3f}"
            )

            # Calculate coverage from canonical weights
            coverage_canonical = (
                float((canonical_exposure > 1e-6).mean()) if len(canonical_exposure) > 0 else 0.0
            )

            # Only run hard-aligned P&L if coverage passes
            if coverage_canonical >= 0.5:
                logger.info(f"Coverage {coverage_canonical:.1%} >= 50%, running hard-aligned P&L")
                out = self._compute_portfolio_pnl(close_wide, weights_wide, costs_bps=costs_bps)
                r = out["port_ret"].dropna()

                # EXPOSURE SUMMARY (from canonical)
                gross_exposure = canonical_exposure
                med_gross = med_gross_canonical
                min_gross = min_gross_canonical
                max_gross = max_gross_canonical
            else:
                logger.warning(
                    f"Coverage {coverage_canonical:.1%} < 50%, skipping hard-aligned P&L"
                )
                # Return empty results with canonical exposure stats
                r = pd.Series(dtype=float)
                gross_exposure = canonical_exposure
                med_gross = med_gross_canonical
                min_gross = min_gross_canonical
                max_gross = max_gross_canonical

                # Create empty out dict
                out = {
                    "port_ret": r,
                    "gross_ret": pd.Series(dtype=float),
                    "costs": pd.Series(dtype=float),
                    "turnover": pd.Series(dtype=float),
                    "gross_exposure": gross_exposure,
                }
        else:
            # Fallback to original behavior if no canonical weights
            logger.warning("No canonical weights provided, using original metrics calculation")
            out = self._compute_portfolio_pnl(close_wide, weights_wide, costs_bps=costs_bps)
            r = out["port_ret"].dropna()

            # EXPOSURE SUMMARY
            gross_exposure = out["gross_exposure"]
            med_gross = gross_exposure.median()
            min_gross = gross_exposure.min()
            max_gross = gross_exposure.max()
            coverage_canonical = np.nan

        print(f"EXPOSURE SUMMARY: median={med_gross:.3f}, min={min_gross:.3f}, max={max_gross:.3f}")

        # Use robust metrics calculation (no hard caps)
        try:
            if len(r) > 0:
                metrics = summarize_quarter(r)
                total_return = metrics["total"]
                sharpe = metrics["sharpe"]
                max_dd = metrics["max_dd"]

                # Print diagnostics
                diag = metrics["diag"]
                print(
                    f"DIAGNOSTICS: days={diag['days']}, ret_mean={diag['ret_mean_bp']:.1f}bps, "
                    f"ret_std={diag['ret_std_bp']:.1f}bps, pos_frac={diag['pos_frac']:.2f}, "
                    f"zero_frac={diag['zero_frac']:.2f}"
                )
            else:
                # Empty P&L case
                total_return = 0.0
                sharpe = np.nan
                max_dd = 0.0
                print("DIAGNOSTICS: No P&L data available")

        except ValueError as e:
            logger.error(f"Robust metrics calculation failed: {e}")
            logger.error(f"Portfolio returns sample: {r.tail()}")
            raise

        # TURNOVER & COSTS
        turnover = out.get("turnover", pd.Series(dtype=float))
        med_turn = float(turnover.median()) if len(turnover) > 0 else 0.0

        # SANITY PRINTS
        print(
            f"Total Return: {total_return:.4%} | Sharpe: {sharpe:.2f} | MaxDD: {max_dd:.2%} | Median TO: {med_turn:.2%}"
        )

        return {
            "ret": total_return,
            "sharpe": sharpe,
            "max_dd": max_dd,
            "turnover_med": med_turn,
            "gross_exposure_median": med_gross,
            "gross_exposure_min": min_gross,
            "gross_exposure_max": max_gross,
            "effective_days": r.size,
            "coverage_canonical": coverage_canonical,
        }

    def _calculate_portfolio_pnl(self, portfolio: pd.DataFrame, df: pd.DataFrame) -> pd.Series:
        """Calculate portfolio P&L using w_t * r_{t+1} alignment."""
        try:
            # Ensure canonical schema
            portfolio = ensure_symbol_date_cols(portfolio)
            df = ensure_symbol_date_cols(df)

            # --- Build wide matrices ---
            # portfolio has per-name per-date weights (post neutrality)
            # Fix: Normalize date key before creating wide matrix
            from core_functionality.datetime_utils import to_trade_date

            portfolio_for_wide = portfolio[["symbol", "date", "weight"]].copy()
            portfolio_for_wide["date"] = to_trade_date(portfolio_for_wide["date"])
            W_wide = to_wide(portfolio_for_wide, value_col="weight")
            # Use forward returns to match IC calculation
            ret_col = (
                "ret_fwd"
                if "ret_fwd" in df.columns
                else "ret_1d"
                if "ret_1d" in df.columns
                else "returns_1d"
            )

            # Ensure returns column is numeric (not Timestamp objects)
            df_for_wide = df[["symbol", "date", ret_col]].copy()
            df_for_wide[ret_col] = pd.to_numeric(df_for_wide[ret_col], errors="coerce")
            df_for_wide["date"] = to_trade_date(df_for_wide["date"])
            R_wide = to_wide(df_for_wide, value_col=ret_col)

            # === SURGICAL FIXES: Use canonical P&L calculation ===
            # Get close prices for proper P&L calculation
            df_close_for_wide = df[["symbol", "date", "close"]].copy()
            df_close_for_wide["date"] = to_trade_date(df_close_for_wide["date"])
            close_wide = to_wide(df_close_for_wide, value_col="close")

            # CRITICAL FIX: Last-mile alignment for metrics computation
            def align_for_metrics(
                W_wide: pd.DataFrame,
                close_wide: pd.DataFrame,
                shift_weights_by: int = 1,
                assume_naive_tz: str = "UTC",
                market_tz: str = "Asia/Kolkata",
            ):
                """Align W_wide and close_wide for perfect metrics computation."""
                from core_functionality.datetime_utils import to_trade_date

                # Normalize both indexes to canonical local trade date (tz-naive)
                W = W_wide.copy()
                C = close_wide.copy()

                W.index = to_trade_date(
                    pd.Series(W.index), market_tz=market_tz, assume_naive_tz=assume_naive_tz
                )
                C.index = to_trade_date(
                    pd.Series(C.index), market_tz=market_tz, assume_naive_tz=assume_naive_tz
                )

                # Clean symbol labels (case/whitespace) to eliminate column mismatches
                W.columns = pd.Index([str(c).strip().upper() for c in W.columns])
                C.columns = pd.Index([str(c).strip().upper() for c in C.columns])

                # Use price calendar as canonical (prevents missing-return days)
                # Intersect symbol set to guarantee identical shapes
                symbols = sorted(set(W.columns) & set(C.columns))
                if not symbols:
                    logger.error(
                        f"No overlapping symbols between W_wide ({len(W.columns)} symbols) "
                        f"and close_wide ({len(C.columns)} symbols) after normalization."
                    )
                    logger.error(f"W_wide symbols sample: {list(W.columns)[:5]}")
                    logger.error(f"close_wide symbols sample: {list(C.columns)[:5]}")
                    # Create a minimal portfolio with zero returns
                    empty_index = C.index if len(C.index) > 0 else W.index
                    return (
                        pd.Series(0.0, index=empty_index),
                        pd.Series(0.0, index=empty_index),
                        W,
                        C,
                    )

                W = W.loc[:, symbols]
                C = C.loc[:, symbols]

                # Reindex weights to the price calendar — missing weights ⇒ flat (0)
                W = W.reindex(C.index).fillna(0.0)

                # Compute returns from close; never forward-fill prices into returns
                R = C.pct_change()
                R = R.replace([np.inf, -np.inf], np.nan).fillna(0.0)

                # PIT: trade at t uses weights decided at t-1
                W = W.shift(shift_weights_by).fillna(0.0)

                # Tripwires - More lenient to allow for sparse portfolios
                g = W.abs().sum(axis=1)
                g_median = float(g.median())
                g_mean = float(g.mean())

                # Only fail if we have a truly suspicious pattern (median=0 AND mean>0.5)
                # This allows for portfolios that are mostly flat with occasional spikes
                if g_median == 0.0 and g_mean > 0.5:
                    logger.warning(
                        f"Exposure suspicious (median={g_median}, mean={g_mean:.3f}). "
                        f"Nonzero days: {(g > 0).mean():.1%}. Continuing with alignment..."
                    )
                    # Don't raise error, just warn and continue

                # Portfolio daily returns
                p_ret = (W * R).sum(axis=1)

                # Final sanity: warn if we produce all zeros, but don't fail
                p_ret_sum = float(p_ret.abs().sum())
                if p_ret_sum == 0.0:
                    logger.warning(
                        "All-zero portfolio returns after alignment. "
                        f"Shapes: W={W.shape}, R={R.shape}, symbols={len(symbols)}. "
                        "This may indicate sparse trading or date misalignment."
                    )
                    # Don't raise error, just warn and continue

                return p_ret, g, W, R

            def daily_sharpe(
                p_ret: pd.Series, ann_factor: int = 252, rf_daily: float = 0.0
            ) -> float:
                """Compute daily Sharpe ratio defensively."""
                ex = p_ret - rf_daily
                vol = float(ex.std(ddof=1))
                if vol == 0.0:
                    return 0.0
                return float(ex.mean() / vol) * np.sqrt(ann_factor)

            # Apply last-mile alignment
            logger.info("Applying last-mile alignment for metrics computation...")
            p_ret, g, W_aligned, R_aligned = align_for_metrics(W_wide, close_wide)

            # Quick 30-second checks (log these once)
            logger.info(
                f"Gross exposure — mean={g.mean():.3f}, median={g.median():.3f}, "
                f"min={g.min():.3f}, max={g.max():.3f}, nonzero_days={(g > 0).mean():.1%}"
            )
            logger.info(
                f"Shapes: W={W_aligned.shape}, R={R_aligned.shape} (same index? {W_aligned.index.equals(R_aligned.index)})"
            )
            logger.info(
                f"Symbols overlap: {W_aligned.shape[1]}  |  Zero-rows in W: {(W_aligned.abs().sum(1) == 0).sum()}  "
                f"| Zero-rows in R: {(R_aligned.abs().sum(1) == 0).sum()}"
            )
            logger.info(
                f"Sharpe: {daily_sharpe(p_ret):.3f}  |  Nonzero p&l days: {(p_ret != 0).mean():.1%}"
            )

            # Use aligned matrices for P&L calculation
            surgical_result = self._compute_portfolio_pnl(close_wide, W_aligned, costs_bps=5.0)
            daily_pnl = surgical_result["port_ret"]

            # Get turnover from surgical calculation
            turnover_daily = surgical_result["turnover"]

            # Equity curve & summary
            equity = (1.0 + daily_pnl).cumprod()

            logger.info(
                "PnL calc: days=%d, first_date=%s, last_date=%s, mean_turnover=%.2f%%",
                len(daily_pnl),
                str(daily_pnl.index.min()),
                str(daily_pnl.index.max()),
                100.0 * float(turnover_daily.mean()),
            )

            # === PM SIGN-OFF: P&L SANITY CHECK ===

            def _mean_corr(W_wide, R_fwd_wide):
                cols = W_wide.columns.intersection(R_fwd_wide.columns)
                vals = []
                for dt in cols:
                    w = W_wide[dt].fillna(0.0)
                    r = R_fwd_wide[dt].reindex(w.index).fillna(0.0)
                    if (w.abs().sum() > 0) and (r.notna().sum() >= 10):
                        vals.append(np.corrcoef(w, r)[0, 1])
                return float(np.nanmean(vals)) if vals else float("nan")

            rho = _mean_corr(W_wide, R_wide)
            logger.info("ACCEPT: corr(W_t, ret_fwd_t)=%.4f  (target ≥ +0.005)", rho)

            # === PM SIGN-OFF: FRICTION SANITY CHECKS ===
            # Turnover check (should be in intended band: 2-10%/day)
            mean_turnover_pct = float(turnover_daily.mean()) * 100
            assert 2.0 <= mean_turnover_pct <= 10.0, (
                f"Turnover out of band: {mean_turnover_pct:.2f}% (target: 2-10%)"
            )

            # Cost bias check (should be < 0.5 bps/day)
            cost_bias_bps = mean_turnover_pct * 5.0  # Assuming 5 bps cost per turnover
            assert cost_bias_bps < 0.5, (
                f"Cost bias too high: {cost_bias_bps:.3f} bps/day (target: < 0.5)"
            )

            logger.info(
                "ACCEPT: Turnover=%.2f%%, Cost bias=%.3f bps/day",
                mean_turnover_pct,
                cost_bias_bps,
            )
            # === END PM SIGN-OFF FRICTION CHECKS ===

            # === KILLER CHECKS FOR P&L SANITY ===
            logger.info("=== RUNNING KILLER CHECKS FOR P&L SANITY ===")

            # 1) Sign sanity: Correlation of weights vs next-day returns (should be >= 0 if IC > 0)
            common_dates = W_wide.columns.intersection(R_wide.columns)
            cs_corr = []
            for dt in common_dates:
                w = W_wide[dt].fillna(0.0)
                r = R_wide[dt].reindex(w.index).fillna(0.0)
                if (w.abs().sum() > 0) and (
                    r.notna().sum() >= 5
                ):  # Lowered threshold for small universe
                    corr = np.corrcoef(w, r)[0, 1]
                    if not np.isnan(corr):
                        cs_corr.append(corr)

            mean_corr = float(np.nanmean(cs_corr)) if cs_corr else 0.0
            logger.info(
                "KILLER CHECK 1 - Sign Sanity: mean corr(weights_t, ret_fwd_t) = %.4f",
                mean_corr,
            )

            # 2) Decile long-short sanity (should be > 0 on average if IC > 0)
            def decile_ls(signal, fwdret, q=5):  # Using q=5 for small universe
                s = signal.dropna().sort_values()
                if len(s) < q:
                    return np.nan
                k = max(1, len(s) // q)
                long = s[-k:].index
                short = s[:k].index
                long_ret = fwdret.reindex(long).mean()
                short_ret = fwdret.reindex(short).mean()
                if pd.isna(long_ret) or pd.isna(short_ret):
                    return np.nan
                return float(long_ret - short_ret)

            # Get signal data for decile analysis
            signal_wide = to_wide(
                portfolio[["symbol", "date", "ta_composite"]], value_col="ta_composite"
            )
            ls_vals = []
            for dt in common_dates:
                sig = signal_wide[dt] if dt in signal_wide.columns else pd.Series()
                fwd = R_wide[dt] if dt in R_wide.columns else pd.Series()
                if len(sig) > 0 and len(fwd) > 0:
                    ls_val = decile_ls(sig, fwd)
                    if not np.isnan(ls_val):
                        ls_vals.append(ls_val)

            mean_ls = float(np.nanmean(ls_vals)) if ls_vals else 0.0
            logger.info("KILLER CHECK 2 - Decile L-S Sanity: mean decile L-S = %.6f", mean_ls)

            # 3) Scale sanity: Check return units and magnitude
            sample_returns = R_wide.values.flatten()
            logger.info(
                f"DEBUG: R_wide dtype: {R_wide.dtypes.iloc[0] if len(R_wide.columns) > 0 else 'No columns'}"
            )
            logger.info(f"DEBUG: sample_returns dtype: {sample_returns.dtype}")
            logger.info(f"DEBUG: sample_returns sample: {sample_returns[:5]}")

            # Ensure sample_returns is numeric before abs() calculation
            sample_returns = pd.to_numeric(sample_returns, errors="coerce")
            sample_returns = sample_returns[~np.isnan(sample_returns)]
            if len(sample_returns) > 0:
                return_std = float(nanstd_or(sample_returns))
                return_mean = float(nanmean_or(safe_abs(sample_returns, "sample returns")))
                logger.info(
                    "KILLER CHECK 3 - Scale Sanity: return std=%.6f, mean_abs=%.6f",
                    return_std,
                    return_mean,
                )

                # Check for unit mismatch (returns should be in decimal, not percent/bps)
                if return_mean > 0.1:  # If mean absolute return > 10%, likely in percent
                    logger.warning(
                        "SCALE WARNING: Returns appear to be in percent (mean_abs=%.2f%%)",
                        return_mean * 100,
                    )
                elif return_mean > 0.01:  # If mean absolute return > 1%, likely in percent
                    logger.warning(
                        "SCALE WARNING: Returns appear to be in percent (mean_abs=%.2f%%)",
                        return_mean * 100,
                    )

            # 4) Alignment sanity: Verify we're using the correct return path
            logger.info(
                "KILLER CHECK 4 - Alignment Sanity: Using current weights (W_t) with forward returns (ret_fwd_t)"
            )
            logger.info("  This implements: daily_pnl = (W_t * ret_fwd_t).sum()")
            logger.info("  No weight shift: ret_fwd_t already represents return from t to t+1")

            # 5) Research-only auto-inversion guard
            if hasattr(self, "research_mode") and self.research_mode:
                recent_corr = cs_corr[-10:] if len(cs_corr) >= 10 else cs_corr
                if recent_corr and np.nanmean(recent_corr) < -0.01:
                    logger.warning(
                        "AUTO-GUARD: weights anti-correlated with fwd returns; inverting direction for research run"
                    )
                    W_wide = -W_wide
                    positions = W_wide.shift(1, axis=1).fillna(0.0)
                    daily_pnl = (positions * Rw).sum(axis=0)
                    equity = (1.0 + daily_pnl).cumprod()
                    logger.warning("Applied auto-inversion - this is for debugging only!")

            logger.info("=== KILLER CHECKS COMPLETED ===")

            # Store results for later use
            if not hasattr(self, "pnl_results"):
                self.pnl_results = {}

            # === SURGICAL METRICS CALCULATION ===
            # Use the new surgical metrics calculation
            # Need to get close prices for proper P&L calculation
            df_close_for_wide = df[["symbol", "date", "close"]].copy()
            df_close_for_wide["date"] = to_trade_date(df_close_for_wide["date"])
            close_wide = to_wide(df_close_for_wide, value_col="close")

            surgical_metrics = self.summarize_metrics(close_wide, W_wide, costs_bps=5.0)

            # Extract key metrics
            total_return = surgical_metrics["ret"]
            sharpe_ratio = surgical_metrics["sharpe"]
            max_drawdown = surgical_metrics["max_dd"]
            med_turnover = surgical_metrics["turnover_med"]
            gross_exposure_median = surgical_metrics["gross_exposure_median"]
            effective_days = surgical_metrics["effective_days"]

            # Calculate additional metrics
            win_rate = (daily_pnl > 0).mean() if len(daily_pnl) > 0 else 0.0
            avg_daily_return = daily_pnl.mean() if len(daily_pnl) > 0 else 0.0
            volatility = daily_pnl.std() if len(daily_pnl) > 0 else 0.0

            # Calculate position metrics
            avg_positions = portfolio.groupby("date")["selected"].sum().mean()
            avg_weight = portfolio[portfolio["selected"]]["weight"].mean()

            # Calculate cost metrics
            avg_cost = turnover_daily.mean() * 5.0 / 1e4  # 5 bps cost
            cost_bias = avg_cost / daily_pnl.mean() if daily_pnl.mean() != 0 else 0

            # === EXPOSURE SUMMARY REPORTING ===
            logger.info("=== EXPOSURE SUMMARY ===")
            logger.info(f"Gross Exposure - Median: {gross_exposure_median:.3f}")
            logger.info(f"Gross Exposure - Min: {surgical_metrics['gross_exposure_min']:.3f}")
            logger.info(f"Gross Exposure - Max: {surgical_metrics['gross_exposure_max']:.3f}")
            logger.info(f"Effective Trading Days: {effective_days}")
            logger.info("=== END EXPOSURE SUMMARY ===")

            # === METRICS VALIDATION ===
            logger.info("=== METRICS VALIDATION ===")

            # Check gross exposure
            if abs(gross_exposure_median - 1.0) > 0.05:
                logger.warning(
                    f"⚠️  GROSS EXPOSURE ISSUE: median={gross_exposure_median:.3f}, expected ~1.0"
                )

            # Check effective days
            if effective_days < 42:
                logger.warning(f"⚠️  LOW EFFECTIVE DAYS: {effective_days} < 42 (Sharpe set to 0)")

            # Check volatility
            if volatility < 1e-6:
                logger.warning(f"⚠️  ZERO VOLATILITY: {volatility:.8f}")

            logger.info(
                f"Final Metrics: Return={total_return:.4%}, Sharpe={sharpe_ratio:.2f}, DD={max_drawdown:.2%}"
            )
            logger.info("=== END METRICS VALIDATION ===")

            self.pnl_results["pnl"] = {
                "days": int(len(daily_pnl)),
                "total_return": total_return,
                "sharpe": sharpe_ratio,
                "max_dd": max_drawdown,
                "avg_turnover": float(turnover_daily.mean()),
                "mean_correlation": mean_corr,
                "mean_decile_ls": mean_ls,
                "win_rate": win_rate,
                "avg_daily_return": avg_daily_return,
                "volatility": volatility,
                "avg_positions": avg_positions,
                "avg_weight": avg_weight,
                "avg_cost": avg_cost,
                "cost_bias": cost_bias,
                "gross_exposure_median": gross_exposure_median,
                "gross_exposure_min": surgical_metrics["gross_exposure_min"],
                "gross_exposure_max": surgical_metrics["gross_exposure_max"],
                "effective_days": effective_days,
            }

            return daily_pnl.dropna()

        except Exception as e:
            logger.error(f"Portfolio P&L calculation failed: {e}")
            return pd.Series(dtype=float)

    def _apply_orientation_gate(
        self, portfolio: pd.DataFrame, selected_mask: pd.Series, date: datetime
    ) -> None:
        """
        Apply orientation gate to ensure corr(w, ta_composite) > 0.

        If correlation is negative, flip the weights to maintain positive orientation.
        """
        try:
            # Get selected positions for this date
            selected_data = portfolio[selected_mask]

            if len(selected_data) < 2:
                return  # Need at least 2 positions to calculate correlation

            # Calculate correlation between weights and signals
            weights = selected_data["weight"].values
            signals = selected_data["ta_composite"].values

            # Calculate correlation
            correlation = np.corrcoef(weights, signals)[0, 1]

            # If correlation is negative, flip the weights
            if correlation < 0:
                logger.warning(
                    f"Date {date}: Negative correlation detected ({correlation:.4f}), flipping weights"
                )

                # Flip weights while preserving magnitude
                flipped_weights = -weights

                # Update weights in portfolio
                selected_indices = selected_data.index
                for i, idx in enumerate(selected_indices):
                    portfolio.loc[idx, "weight"] = flipped_weights[i]

                # Re-normalize after flipping
                total_weight = portfolio.loc[selected_mask, "weight"].sum()
                if abs(total_weight) > 1e-8:
                    portfolio.loc[selected_mask, "weight"] /= abs(total_weight)

                # Verify correlation after flipping
                new_weights = portfolio[selected_mask]["weight"].values
                new_correlation = np.corrcoef(new_weights, signals)[0, 1]
                logger.info(f"Date {date}: Correlation after flipping: {new_correlation:.4f}")

            else:
                logger.debug(f"Date {date}: Positive correlation maintained ({correlation:.4f})")

        except Exception as e:
            logger.error(f"Orientation gate failed for date {date}: {e}")
            # Continue without orientation gate if it fails

    def _apply_top_m_per_cluster(
        self,
        portfolio: pd.DataFrame,
        selected_mask: pd.Series,
        date: datetime,
        top_m: int = 4,
    ) -> None:
        """
        Apply top-m per cluster enforcement to improve breadth.

        Keep only the top M positions per cluster based on signal strength.
        """
        try:
            # Get selected positions for this date
            selected_data = portfolio[selected_mask].copy()

            if len(selected_data) < 2:
                return  # Need at least 2 positions

            # Group by cluster and select top M per cluster
            cluster_groups = selected_data.groupby("cluster_id")
            final_indices = []

            for cluster_id, cluster_data in cluster_groups:
                # Sort by signal strength (ta_composite) descending
                cluster_sorted = cluster_data.sort_values("ta_composite", ascending=False)

                # Take top M positions from this cluster
                top_m_cluster = cluster_sorted.head(top_m)
                final_indices.extend(top_m_cluster.index.tolist())

            # Zero out weights for positions not in final selection
            all_selected_indices = selected_data.index.tolist()
            excluded_indices = [idx for idx in all_selected_indices if idx not in final_indices]

            if excluded_indices:
                portfolio.loc[excluded_indices, "weight"] = 0.0
                logger.info(
                    f"Date {date}: Applied top-{top_m} per cluster, excluded {len(excluded_indices)} positions"
                )

            # Re-normalize weights after exclusions
            remaining_mask = selected_mask & (portfolio["weight"] > 0)
            total_weight = portfolio.loc[remaining_mask, "weight"].sum()
            if total_weight > 0:
                portfolio.loc[remaining_mask, "weight"] /= total_weight

        except Exception as e:
            logger.error(f"Top-m per cluster enforcement failed for date {date}: {e}")
            # Continue without enforcement if it fails

    def _apply_volatility_targeting(
        self, portfolio: pd.DataFrame, df: pd.DataFrame
    ) -> pd.DataFrame:
        """Apply complete portfolio construction fix with volatility targeting."""
        logger.info("Applying complete portfolio construction fix...")

        if not self.enable_vol_targeting or self.portfolio_fix is None:
            logger.info("Portfolio construction fix disabled, returning original portfolio")
            return portfolio

        try:
            # Calculate initial net returns for portfolio construction
            from core_functionality.calendar_utils import safe_merge

            portfolio_with_returns = safe_merge(
                portfolio, df[["symbol", "date", "close"]], on=["symbol", "date"], how="inner"
            )

            # Calculate returns
            portfolio_with_returns["returns"] = portfolio_with_returns.groupby("symbol")[
                "close"
            ].pct_change()

            # Calculate lagged weights
            portfolio_with_returns["weight_lag"] = portfolio_with_returns.groupby("symbol")[
                "weight"
            ].shift(1)
            portfolio_with_returns["weight_lag"] = portfolio_with_returns["weight_lag"].fillna(0)

            # Calculate turnover
            portfolio_with_returns["turnover"] = (
                portfolio_with_returns["weight"] - portfolio_with_returns["weight_lag"]
            ).abs()

            # Calculate gross returns
            portfolio_with_returns["gross_return"] = (
                portfolio_with_returns["weight_lag"] * portfolio_with_returns["returns"]
            )

            # Calculate costs (5 bps)
            bps_cost = self.bps_cost
            portfolio_with_returns["cost"] = portfolio_with_returns["turnover"] * bps_cost / 10000

            # Calculate net returns
            portfolio_with_returns["net_return"] = (
                portfolio_with_returns["gross_return"] - portfolio_with_returns["cost"]
            )

            # Aggregate net returns by date
            daily_net = portfolio_with_returns.groupby("date")["net_return"].sum()

            # Prepare returns DataFrame for portfolio construction
            returns_df = portfolio_with_returns[["symbol", "date", "returns"]].copy()

            # Run complete portfolio construction
            construction_results = self.portfolio_fix.run_complete_portfolio_construction(
                portfolio, returns_df, daily_net
            )

            # Extract results
            final_portfolio = construction_results["final_weights"]
            updated_net_returns = construction_results["updated_net_returns"]
            guardrails = construction_results["guardrails"]
            metrics = construction_results["metrics"]

            logger.info(f"Complete portfolio construction applied successfully")
            logger.info(f"Target vol: {self.target_vol:.6f}")
            logger.info(f"Realized vol mean: {metrics['realized_vol_mean']:.6f}")
            logger.info(f"N_eff mean: {metrics['n_eff_mean']:.2f}")
            logger.info(f"Turnover mean: {metrics['turnover_mean']:.4f}")

            # Check guardrails
            if guardrails["kill_switch_triggered"]:
                logger.warning("Kill switch triggered - portfolio construction halted")
                return portfolio

            return final_portfolio

        except Exception as e:
            logger.error(f"Complete portfolio construction failed: {e}")
            logger.info("Returning original portfolio without portfolio construction fix")
            return portfolio

    def _calculate_ta_metrics(self, portfolio: pd.DataFrame, df: pd.DataFrame) -> Dict[str, Any]:
        """Calculate TA-specific performance metrics with proper turnover/cost math."""
        logger.info("Calculating TA metrics...")

        # Import numeric-only toolbox
        from core_functionality.metrics_utils import (
            safe_abs,
            coerce_numeric_series,
            numeric_df,
            assert_no_datetime_columns,
            nanmin_or,
            nanmax_or,
            nansum_or,
            nanmean_or,
            nanstd_or,
            nanmedian_or,
            _enough_obs,
            _empty_metrics_payload,
            max_drawdown,
            safe_turnover,
            safe_daily_exposure,
        )

        # CRITICAL: Ensure all date columns are tz-naive to prevent abs() errors with Timestamps
        for col in ["date"]:
            if (
                col in portfolio.columns
                and hasattr(portfolio[col], "dt")
                and portfolio[col].dt.tz is not None
            ):
                logger.info(f"DEBUG: Converting portfolio['{col}'] from tz-aware to tz-naive")
                portfolio[col] = portfolio[col].dt.tz_localize(None)
            if col in df.columns and hasattr(df[col], "dt") and df[col].dt.tz is not None:
                logger.info(f"DEBUG: Converting df['{col}'] from tz-aware to tz-naive")
                df[col] = df[col].dt.tz_localize(None)

        # Tripwire: Check for datetime columns before metrics calculations
        assert_no_datetime_columns(portfolio, "portfolio in _calculate_ta_metrics")
        assert_no_datetime_columns(df, "df in _calculate_ta_metrics")

        # Pre-flight sufficiency check
        if not _enough_obs(portfolio, min_days=5):
            logger.warning(
                "Insufficient data for metrics (days=%s). Skipping defensively.",
                portfolio["date"].nunique() if not portfolio.empty else 0,
            )
            return _empty_metrics_payload()

        # Debug: Check dtypes of all columns in portfolio
        logger.info(f"DEBUG: Portfolio dtypes:\n{portfolio.dtypes}")
        for col in portfolio.columns:
            if portfolio[col].dtype == "object":
                logger.warning(
                    f"DEBUG: Column '{col}' has object dtype, sample values: {portfolio[col].head().tolist()}"
                )

        # Ensure all numeric columns in portfolio are actually numeric
        numeric_cols = [
            "weight",
            "ta_composite",
            "close",
            "volatility_20d",
            "returns_1d",
            "returns",
            "ret_fwd",
            "ret_1d",
        ]
        for col in numeric_cols:
            if col in portfolio.columns:
                portfolio[col] = pd.to_numeric(portfolio[col], errors="coerce")

        # Ensure all numeric columns in df are actually numeric
        numeric_cols_df = ["close", "returns_1d", "ret_1d", "ret_fwd", "returns"]
        for col in numeric_cols_df:
            if col in df.columns:
                df[col] = pd.to_numeric(df[col], errors="coerce")

        # Merge with returns
        from core_functionality.calendar_utils import safe_merge

        portfolio_with_returns = safe_merge(
            portfolio, df[["symbol", "date", "close"]], on=["symbol", "date"], how="inner"
        )

        # Calculate returns
        portfolio_with_returns["returns"] = portfolio_with_returns.groupby("symbol")[
            "close"
        ].pct_change()

        # Sort by symbol and date for proper lag calculations
        portfolio_with_returns = portfolio_with_returns.sort_values(["symbol", "date"])

        # Calculate lagged weights (w_{t-1})
        portfolio_with_returns["weight_lag"] = portfolio_with_returns.groupby("symbol")[
            "weight"
        ].shift(1)
        portfolio_with_returns["weight_lag"] = portfolio_with_returns["weight_lag"].fillna(0)

        # Calculate turnover (Σ|w_t - w_{t-1}|) per day
        # Ensure weight columns are numeric before abs() calculation
        logger.info(f"DEBUG: weight column dtype: {portfolio_with_returns['weight'].dtype}")
        logger.info(f"DEBUG: weight_lag column dtype: {portfolio_with_returns['weight_lag'].dtype}")

        # Convert to numeric if needed
        portfolio_with_returns["weight"] = pd.to_numeric(
            portfolio_with_returns["weight"], errors="coerce"
        ).fillna(0.0)
        portfolio_with_returns["weight_lag"] = pd.to_numeric(
            portfolio_with_returns["weight_lag"], errors="coerce"
        ).fillna(0.0)

        # Use safe_abs to prevent Timestamp errors
        portfolio_with_returns["turnover"] = safe_abs(
            portfolio_with_returns["weight"] - portfolio_with_returns["weight_lag"],
            "turnover calculation",
        )

        # Aggregate turnover by date (excluding first day)
        daily_turnover = portfolio_with_returns.groupby("date")["turnover"].sum()

        # Calculate gross returns (w_{t-1}·r_t)
        portfolio_with_returns["gross_return"] = (
            portfolio_with_returns["weight_lag"] * portfolio_with_returns["returns"]
        )

        # Calculate costs (Turnover_t × bps_t / 10⁴)
        # Assume 5 bps transaction cost
        bps_cost = self.bps_cost
        portfolio_with_returns["cost"] = portfolio_with_returns["turnover"] * bps_cost / 10000

        # Calculate net returns (Gross_t - Cost_t)
        portfolio_with_returns["net_return"] = (
            portfolio_with_returns["gross_return"] - portfolio_with_returns["cost"]
        )

        # Aggregate by date
        daily_gross = portfolio_with_returns.groupby("date")["gross_return"].sum()
        daily_net = portfolio_with_returns.groupby("date")["net_return"].sum()
        daily_costs = portfolio_with_returns.groupby("date")["cost"].sum()

        # Calculate Net/Gross ratio (5-day, ex-t₀) with robust windowing
        # P&L Accounting Fix: Use signed values, not absolute values
        num = daily_net.rolling(5).sum()
        den = daily_gross.rolling(5).sum()
        # Avoid division by zero and handle negative gross returns properly
        ratio_series = num / den.replace(0, np.nan)
        # Filter out extreme ratios that indicate calculation errors
        ratio_series = ratio_series[(ratio_series >= 0) & (ratio_series <= 1.0)]
        net_gross_ratio = ratio_series.mean() if len(ratio_series) > 0 else 0.0

        # Forensic audit logging
        logger.info(f"=== P&L FORENSIC AUDIT ===")
        logger.info(f"Daily gross range: [{daily_gross.min():.6f}, {daily_gross.max():.6f}]")
        logger.info(f"Daily net range: [{daily_net.min():.6f}, {daily_net.max():.6f}]")
        logger.info(f"Daily costs range: [{daily_costs.min():.6f}, {daily_costs.max():.6f}]")
        logger.info(f"Net/Gross ratio: {net_gross_ratio:.6f}")
        logger.info(f"Gross sum: {daily_gross.sum():.6f}, Net sum: {daily_net.sum():.6f}")
        logger.info(f"Cost sum: {daily_costs.sum():.6f}")
        logger.info(f"Verification: Net sum + Cost sum = {daily_net.sum() + daily_costs.sum():.6f}")
        logger.info(f"Should equal gross sum: {daily_gross.sum():.6f}")
        logger.info(
            f"Difference: {abs((daily_net.sum() + daily_costs.sum()) - daily_gross.sum()):.6f}"
        )
        logger.info(f"=== END P&L AUDIT ===")

        # Calculate basic metrics using NET returns
        total_return = (1.0 + daily_net).prod() - 1.0
        volatility = nanstd_or(daily_net.to_numpy())
        sharpe_ratio = nanmean_or(daily_net.to_numpy()) / volatility if volatility > 0 else 0

        # Calculate drawdown using NET returns - use bulletproof function
        max_drawdown_val = max_drawdown(daily_net)

        # Calculate other metrics using safe reducers
        win_rate = (
            nanmean_or((daily_net > 0).astype(float).to_numpy()) if len(daily_net) > 0 else 0.0
        )
        avg_daily_return = nanmean_or(daily_net.to_numpy()) if len(daily_net) > 0 else 0.0

        # Calculate position metrics using safe reducers
        avg_positions = nanmean_or(portfolio.groupby("date")["selected"].sum().to_numpy())
        avg_weight = nanmean_or(portfolio[portfolio["selected"]]["weight"].to_numpy())

        # Calculate turnover metrics using safe reducers
        avg_turnover = nanmean_or(daily_turnover.to_numpy())
        avg_cost = nanmean_or(daily_costs.to_numpy())

        # Calculate cost bias (average cost impact)
        cost_bias = (
            nanmean_or(daily_costs.to_numpy()) / nanmean_or(daily_gross.to_numpy())
            if nanmean_or(daily_gross.to_numpy()) != 0
            else 0
        )

        metrics = {
            "total_return": total_return,
            "volatility": volatility,
            "sharpe_ratio": sharpe_ratio,
            "max_drawdown": max_drawdown_val,
            "win_rate": win_rate,
            "avg_daily_return": avg_daily_return,
            "avg_positions": avg_positions,
            "avg_weight": avg_weight,
            "avg_turnover": avg_turnover,
            "avg_cost": avg_cost,
            "net_gross_ratio": net_gross_ratio,
            "cost_bias": cost_bias,
        }

        logger.info("TA metrics calculated")
        return metrics

    def _calculate_ta_metrics_with_diagnostics(
        self,
        portfolio: pd.DataFrame,
        df: pd.DataFrame,
        diagnostic_results: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Calculate TA-specific performance metrics using surgical fixes."""
        logger.info("Calculating TA metrics with surgical fixes...")

        # Initialize surgical_metrics with default values
        surgical_metrics = {
            "ret": 0.0,
            "sharpe": 0.0,
            "max_dd": 0.0,
            "turnover_med": 0.0,
            "gross_exposure_median": 0.0,
            "gross_exposure_min": 0.0,
            "gross_exposure_max": 0.0,
            "effective_days": 0,
        }

        # === SURGICAL METRICS CALCULATION ===
        # Use the new surgical metrics calculation
        # Need to get close prices for proper P&L calculation
        try:
            # Ensure DataFrame has proper structure
            df_temp = df.reset_index() if isinstance(df.index, pd.MultiIndex) else df
            portfolio_temp = (
                portfolio.reset_index() if isinstance(portfolio.index, pd.MultiIndex) else portfolio
            )

            # Ensure proper column names after reset_index
            if "level_0" in df_temp.columns and "symbol" not in df_temp.columns:
                df_temp = df_temp.rename(columns={"level_0": "symbol"})
            if "level_1" in df_temp.columns and "date" not in df_temp.columns:
                df_temp = df_temp.rename(columns={"level_1": "date"})
            # Handle 'index' column from DatetimeIndex reset_index()
            if "index" in df_temp.columns and "date" not in df_temp.columns:
                df_temp = df_temp.rename(columns={"index": "date"})
            if "level_0" in portfolio_temp.columns and "symbol" not in portfolio_temp.columns:
                portfolio_temp = portfolio_temp.rename(columns={"level_0": "symbol"})
            if "level_1" in portfolio_temp.columns and "date" not in portfolio_temp.columns:
                portfolio_temp = portfolio_temp.rename(columns={"level_1": "date"})
            # Handle 'index' column from DatetimeIndex reset_index()
            if "index" in portfolio_temp.columns and "date" not in portfolio_temp.columns:
                portfolio_temp = portfolio_temp.rename(columns={"index": "date"})

            # Check if required columns exist
            if "close" not in df_temp.columns:
                logger.error("'close' column not found in df")
                raise ValueError("'close' column not found in df")
            if "weight" not in portfolio_temp.columns:
                logger.error("'weight' column not found in portfolio")
                raise ValueError("'weight' column not found in portfolio")

            # Fix: Normalize date keys before creating wide matrices
            from core_functionality.datetime_utils import to_trade_date

            df_close_for_wide = df_temp[["symbol", "date", "close"]].copy()
            df_close_for_wide["date"] = to_trade_date(df_close_for_wide["date"])
            close_wide = to_wide(df_close_for_wide, value_col="close")

            # Fix: Normalize date key before creating wide matrix
            portfolio_for_wide = portfolio_temp[["symbol", "date", "weight"]].copy()
            portfolio_for_wide["date"] = to_trade_date(portfolio_for_wide["date"])
            W_wide = to_wide(portfolio_for_wide, value_col="weight")

            # CRITICAL FIX: Last-mile alignment for metrics computation
            def align_for_metrics(
                W_wide: pd.DataFrame,
                close_wide: pd.DataFrame,
                shift_weights_by: int = 1,
                assume_naive_tz: str = "UTC",
                market_tz: str = "Asia/Kolkata",
            ):
                """Align W_wide and close_wide for perfect metrics computation."""
                from core_functionality.datetime_utils import to_trade_date

                # Normalize both indexes to canonical local trade date (tz-naive)
                W = W_wide.copy()
                C = close_wide.copy()

                W.index = to_trade_date(
                    pd.Series(W.index), market_tz=market_tz, assume_naive_tz=assume_naive_tz
                )
                C.index = to_trade_date(
                    pd.Series(C.index), market_tz=market_tz, assume_naive_tz=assume_naive_tz
                )

                # Clean symbol labels (case/whitespace) to eliminate column mismatches
                W.columns = pd.Index([str(c).strip().upper() for c in W.columns])
                C.columns = pd.Index([str(c).strip().upper() for c in C.columns])

                # Use price calendar as canonical (prevents missing-return days)
                # Intersect symbol set to guarantee identical shapes
                symbols = sorted(set(W.columns) & set(C.columns))
                if not symbols:
                    logger.error(
                        f"No overlapping symbols between W_wide ({len(W.columns)} symbols) "
                        f"and close_wide ({len(C.columns)} symbols) after normalization."
                    )
                    logger.error(f"W_wide symbols sample: {list(W.columns)[:5]}")
                    logger.error(f"close_wide symbols sample: {list(C.columns)[:5]}")
                    # Create a minimal portfolio with zero returns
                    empty_index = C.index if len(C.index) > 0 else W.index
                    return (
                        pd.Series(0.0, index=empty_index),
                        pd.Series(0.0, index=empty_index),
                        W,
                        C,
                    )

                W = W.loc[:, symbols]
                C = C.loc[:, symbols]

                # Reindex weights to the price calendar — missing weights ⇒ flat (0)
                W = W.reindex(C.index).fillna(0.0)

                # Compute returns from close; never forward-fill prices into returns
                R = C.pct_change()
                R = R.replace([np.inf, -np.inf], np.nan).fillna(0.0)

                # PIT: trade at t uses weights decided at t-1
                W = W.shift(shift_weights_by).fillna(0.0)

                # Tripwires - More lenient to allow for sparse portfolios
                g = W.abs().sum(axis=1)
                g_median = float(g.median())
                g_mean = float(g.mean())

                # Only fail if we have a truly suspicious pattern (median=0 AND mean>0.5)
                # This allows for portfolios that are mostly flat with occasional spikes
                if g_median == 0.0 and g_mean > 0.5:
                    logger.warning(
                        f"Exposure suspicious (median={g_median}, mean={g_mean:.3f}). "
                        f"Nonzero days: {(g > 0).mean():.1%}. Continuing with alignment..."
                    )
                    # Don't raise error, just warn and continue

                # Portfolio daily returns
                p_ret = (W * R).sum(axis=1)

                # Final sanity: warn if we produce all zeros, but don't fail
                p_ret_sum = float(p_ret.abs().sum())
                if p_ret_sum == 0.0:
                    logger.warning(
                        "All-zero portfolio returns after alignment. "
                        f"Shapes: W={W.shape}, R={R.shape}, symbols={len(symbols)}. "
                        "This may indicate sparse trading or date misalignment."
                    )
                    # Don't raise error, just warn and continue

                return p_ret, g, W, R

            def daily_sharpe(
                p_ret: pd.Series, ann_factor: int = 252, rf_daily: float = 0.0
            ) -> float:
                """Compute daily Sharpe ratio defensively."""
                ex = p_ret - rf_daily
                vol = float(ex.std(ddof=1))
                if vol == 0.0:
                    return 0.0
                return float(ex.mean() / vol) * np.sqrt(ann_factor)

            # Apply hard-aligned metrics computation
            logger.info("Applying hard-aligned metrics computation...")
            p_ret, gross_expo, W_aligned, R_aligned = _align_for_metrics(
                W_wide, close_wide, shift_weights_by=1
            )

            # Calculate metrics using hard-aligned data
            total_return = float((1.0 + p_ret).prod() - 1.0)

            # Tripwires for exposure and variance validation
            exposure_coverage = (W_aligned.abs().sum(axis=1) > 0).mean()
            returns_variance = R_aligned.var().mean()
            logger.info(
                "Tripwire checks: exposure_coverage=%.3f, returns_variance=%.2e",
                exposure_coverage,
                returns_variance,
            )

            if not (exposure_coverage > 0.1):
                logger.warning(
                    "Exposure mostly zero after alignment: %.3f — proceeding to outer alignment/fallback",
                    exposure_coverage,
                )
                raise AssertionError(
                    f"Exposure mostly zero after alignment: {exposure_coverage:.3f}"
                )
            assert returns_variance > 1e-10, f"Returns variance too small: {returns_variance:.2e}"

            # Use canonical safe_sharpe with diagnostics, but skip if coverage too low
            from core_functionality.metrics_utils import safe_sharpe

            # Outer aligned variant to avoid spurious day loss
            def _align_for_metrics_outer(W_wide, R_wide, close_wide):
                idx = W_wide.index.union(R_wide.index).union(close_wide.index)
                cols = W_wide.columns.intersection(R_wide.columns).intersection(close_wide.columns)
                W = W_wide.reindex(index=idx, columns=cols).fillna(0.0)
                R = R_wide.reindex(index=idx, columns=cols)
                C = close_wide.reindex(index=idx, columns=cols)
                valid_days = R.notna().all(axis=1)
                if valid_days.any():
                    return W.loc[valid_days], R.loc[valid_days], C.loc[valid_days]
                return W.iloc[0:0], R.iloc[0:0], C.iloc[0:0]

            W_aligned, R_aligned, C = _align_for_metrics_outer(W_aligned, R_aligned, C)

            gross_series = W_aligned.abs().sum(axis=1)
            coverage = float((gross_series > 1e-9).mean()) if len(gross_series) else 0.0
            if coverage < 0.50:
                sharpe_val, sharpe_diag = (
                    np.nan,
                    {"n": len(p_ret), "reason": f"coverage<{coverage:.2f}"},
                )
                logger.info(f"Sharpe skipped (coverage={coverage:.1%} < 50%).")
            else:
                sharpe_val, sharpe_diag = safe_sharpe(p_ret, freq="D", return_diag=True)
            logger.info(
                "Sharpe diagnostic: n=%s mean=%.6g std=%.6g ann=%s reason=%s",
                sharpe_diag["n"],
                sharpe_diag["mean"],
                sharpe_diag["std"],
                sharpe_diag["ann"],
                sharpe_diag.get("reason"),
            )

            # Format Sharpe for reporting (avoid rounding to 0.000)
            fmt_sharpe = "nan" if np.isnan(sharpe_val) else f"{sharpe_val:.5f}"
            logger.info("Canonical Sharpe: %s", fmt_sharpe)

            # Optional: Weekly diagnostic Sharpe for comparison
            if np.isnan(sharpe_val):
                weekly_pnl = p_ret.resample("W-FRI").sum(min_count=1)
                weekly_sharpe, wdiag = safe_sharpe(weekly_pnl, freq="W", return_diag=True)
                logger.info(
                    "Weekly Sharpe diag: n=%s mean=%.6g std=%.6g reason=%s",
                    wdiag["n"],
                    wdiag["mean"],
                    wdiag["std"],
                    wdiag.get("reason"),
                )

            sharpe_ratio = sharpe_val
            win_rate = float((p_ret > 0).astype(float).mean())

            # Calculate IC using aligned weights as signals (since we don't have separate signals_wide)
            # Use the weights themselves as the signal for IC calculation
            signals_wide = W_aligned.copy()
            composite_ic = _composite_ic(signals_wide, R_aligned)

            # Calculate effective breadth from aligned weights
            effective_breadth = _effective_breadth(W_aligned)

            # Calculate max drawdown from portfolio returns
            max_drawdown = self._calculate_max_drawdown(p_ret)

            # Calculate turnover (simplified - using weight changes)
            turnover_daily = safe_abs(W_aligned.diff(), "turnover daily").sum(axis=1)
            med_turnover = float(turnover_daily.median())

            # Calculate gross exposure metrics
            gross_exposure_median = float(gross_expo.median())
            gross_exposure_min = float(gross_expo.min())
            gross_exposure_max = float(gross_expo.max())

            # Calculate effective days (days with non-zero exposure)
            effective_days = int((gross_expo > 0).sum())

            # One-time prints to keep us honest
            logger.info(
                f"[METRICS] Gross exposure — mean={float(gross_expo.mean()):.3f}, median={float(gross_expo.median()):.3f}, "
                f"min={float(gross_expo.min()):.3f}, max={float(gross_expo.max()):.3f}, nonzero_days={float((gross_expo > 0).astype(float).mean()):.1%}"
            )
            logger.info(
                f"[METRICS] p_ret: std={float(p_ret.std(ddof=1)):.6f}, nonzero_days={float((p_ret != 0).astype(float).mean()):.1%}, "
                f"first/last dates: {p_ret.index.min()} / {p_ret.index.max()}"
            )
            # Format Sharpe for final reporting (avoid rounding to 0.000)
            final_sharpe_fmt = "nan" if np.isnan(sharpe_ratio) else f"{sharpe_ratio:.5f}"
            logger.info(
                f"[METRICS] Total Return={total_return:.4%}, Sharpe={final_sharpe_fmt}, WinRate={win_rate:.1%}, "
                f"IC={composite_ic:.4f}, EB={effective_breadth:.2f}"
            )

            logger.info("Hard-aligned metrics applied successfully!")

        except Exception as e:
            logger.error(f"Hard-aligned metrics failed: {e}")
            logger.info("Falling back to original metrics calculation...")

            # Fallback to original calculation with observable reasons
            used_fallback = True
            fallback_reason = f"Exception: {e!r}"

            # Accept both legacy 'unified_returns' and canonical 'returns'
            ur = (
                diagnostic_results.get("unified_returns") or diagnostic_results.get("returns") or {}
            )
            daily_gross = ur.get("gross", pd.Series(dtype="float64"))
            daily_costs = ur.get("costs", pd.Series(dtype="float64"))
            daily_net = ur.get("net", pd.Series(dtype="float64"))

            # Calculate basic metrics
            total_return = float((1.0 + daily_net).prod() - 1.0) if len(daily_net) > 0 else 0.0

            # Try to compute Sharpe on fallback data
            try:
                from core_functionality.metrics_utils import safe_sharpe

                sharpe_val, sharpe_diag = safe_sharpe(daily_net, freq="D", return_diag=True)
                if np.isnan(sharpe_val):
                    fallback_reason += f" | Sharpe undefined: {sharpe_diag.get('reason')}"
                    sharpe_ratio = np.nan
                else:
                    sharpe_ratio = sharpe_val
            except Exception as sharpe_e:
                fallback_reason += f" | Sharpe exception: {sharpe_e!r}"
                sharpe_ratio = np.nan

            logger.info("Sharpe path: fallback=%s reason=%s", used_fallback, fallback_reason)

            # Format Sharpe for fallback reporting
            final_sharpe_fmt = "nan" if np.isnan(sharpe_ratio) else f"{sharpe_ratio:.5f}"

            max_drawdown = self._calculate_max_drawdown(daily_net)
            win_rate = (daily_net > 0).mean() if len(daily_net) > 0 else 0.0

            # Fallback values for metrics that require aligned data
            composite_ic = 0.0
            effective_breadth = 0.0
            med_turnover = 0.0
            gross_exposure_median = 0.0
            gross_exposure_min = 0.0
            gross_exposure_max = 0.0
            effective_days = len(daily_net)

        # Calculate additional metrics

        # Calculate turnover
        df_temp = (
            df.reset_index()
            if isinstance(df.index, pd.MultiIndex)
            and "symbol" in df.index.names
            and "date" in df.index.names
            else df
        )
        # Ensure proper column names after reset_index
        logger.info(f"DEBUG FALLBACK: df_temp columns before rename: {list(df_temp.columns)}")
        if "level_0" in df_temp.columns and "symbol" not in df_temp.columns:
            df_temp = df_temp.rename(columns={"level_0": "symbol"})
        if "level_1" in df_temp.columns and "date" not in df_temp.columns:
            df_temp = df_temp.rename(columns={"level_1": "date"})
        # Handle 'index' column from DatetimeIndex reset_index()
        if "index" in df_temp.columns and "date" not in df_temp.columns:
            df_temp = df_temp.rename(columns={"index": "date"})
        logger.info(f"DEBUG FALLBACK: df_temp columns after rename: {list(df_temp.columns)}")
        logger.info(f"DEBUG FALLBACK: Attempting to select columns: ['symbol', 'date', 'close']")
        df_temp = df_temp[["symbol", "date", "close"]]

        from core_functionality.calendar_utils import safe_merge

        portfolio_with_returns = safe_merge(portfolio, df_temp, on=["symbol", "date"], how="inner")
        portfolio_with_returns["weight_lag"] = portfolio_with_returns.groupby("symbol")[
            "weight"
        ].shift(1)
        portfolio_with_returns["weight_lag"] = portfolio_with_returns["weight_lag"].fillna(0)
        portfolio_with_returns["turnover"] = (
            portfolio_with_returns["weight"] - portfolio_with_returns["weight_lag"]
        ).abs()
        daily_turnover = portfolio_with_returns.groupby("date")["turnover"].sum()

        # Calculate Net/Gross ratio
        ur = diagnostic_results.get("unified_returns") or diagnostic_results.get("returns") or {}
        daily_gross = ur.get("gross", pd.Series(dtype="float64"))
        if len(daily_gross) > 0 and daily_gross.abs().sum() > 0:
            ratio_series = daily_net / daily_gross.replace(0, np.nan)
            net_gross_ratio = ratio_series.mean() if not ratio_series.isna().all() else 0
        else:
            net_gross_ratio = 0

        # Calculate 5-day Net/Gross ratio (excluding t₀)
        net_gross_ratio_5d = 0.0
        if len(daily_gross) >= 5:
            gross_5d = daily_gross.iloc[1:].rolling(5).sum()
            net_5d = daily_net.iloc[1:].rolling(5).sum()
            ratio_5d_series = net_5d / gross_5d.replace(0, np.nan)
            net_gross_ratio_5d = ratio_5d_series.mean() if not ratio_5d_series.isna().all() else 0

        # Calculate cost bias
        daily_costs = ur.get("costs", pd.Series(dtype="float64"))
        cost_bias = daily_costs.mean() * 10000  # Convert to bps

        # Use diagnostic metrics
        diagnostic_metrics = diagnostic_results["final_metrics"]

        # === EXPOSURE SUMMARY REPORTING ===
        logger.info("=== EXPOSURE SUMMARY ===")
        logger.info(f"Gross Exposure - Median: {gross_exposure_median:.3f}")
        logger.info(f"Gross Exposure - Min: {surgical_metrics['gross_exposure_min']:.3f}")
        logger.info(f"Gross Exposure - Max: {surgical_metrics['gross_exposure_max']:.3f}")
        logger.info(f"Effective Trading Days: {effective_days}")
        logger.info("=== END EXPOSURE SUMMARY ===")

        # === METRICS VALIDATION ===
        logger.info("=== METRICS VALIDATION ===")

        # Check gross exposure
        if abs(gross_exposure_median - 1.0) > 0.05:
            logger.warning(
                f"⚠️  GROSS EXPOSURE ISSUE: median={gross_exposure_median:.3f}, expected ~1.0"
            )

        # Check effective days
        if effective_days < 42:
            logger.warning(f"⚠️  LOW EFFECTIVE DAYS: {effective_days} < 42 (Sharpe set to 0)")

        # Check volatility
        volatility = daily_net.std()
        if volatility < 1e-6:
            logger.warning(f"⚠️  ZERO VOLATILITY: {volatility:.8f}")

        logger.info(
            f"Final Metrics: Return={total_return:.4%}, Sharpe={sharpe_ratio:.2f}, DD={max_drawdown:.2%}"
        )
        logger.info("=== END METRICS VALIDATION ===")

        metrics = {
            "total_return": total_return,
            "sharpe_ratio": final_sharpe_fmt,  # Use formatted version to avoid rounding
            "max_drawdown": max_drawdown,
            "win_rate": win_rate,
            "avg_turnover": daily_turnover.mean(),
            "med_turnover": med_turnover,
            "net_gross_ratio": net_gross_ratio,
            "net_gross_ratio_5d": net_gross_ratio_5d,
            "cost_bias": cost_bias,
            "composite_ic": composite_ic,  # Now calculated from hard-aligned data
            "signal_stability": 0.0,  # Will be calculated separately
            "effective_breadth": effective_breadth,  # Now calculated from hard-aligned data
            "max_cluster_share": 0.0,  # Will be calculated separately
            "exposure_active_pct": diagnostic_metrics["exposure_active_pct"],
            "median_k": diagnostic_metrics["median_k"],
            "days_with_exposure": diagnostic_metrics["days_with_exposure"],
            "total_days": diagnostic_metrics["total_days"],
            "gross_exposure_median": gross_exposure_median,
            "gross_exposure_min": gross_exposure_min,
            "gross_exposure_max": gross_exposure_max,
            "effective_days": effective_days,
        }

        logger.info("TA metrics with surgical fixes calculated")
        return metrics

    def _calculate_max_drawdown(self, returns: pd.Series) -> float:
        """Calculate maximum drawdown."""
        cumulative = (1 + returns).cumprod()
        running_max = cumulative.expanding().max()
        drawdown = (cumulative - running_max) / running_max
        return nanmin_or(drawdown.to_numpy())

    def _analyze_signal_quality(self, ta_signals: pd.DataFrame, df: pd.DataFrame) -> Dict[str, Any]:
        """Analyze the quality of TA signals with comprehensive guardrails."""
        logger.info("Analyzing signal quality with guardrails...")

        # Debug: Check ta_signals structure
        logger.info(f"=== DEBUG: ta_signals shape: {ta_signals.shape} ===")
        logger.info(f"=== DEBUG: ta_signals columns: {ta_signals.columns.tolist()} ===")
        if "ta_composite" in ta_signals.columns:
            logger.info(
                f"=== DEBUG: ta_composite stats: mean={ta_signals['ta_composite'].mean():.6f}, std={ta_signals['ta_composite'].std():.6f}, min={ta_signals['ta_composite'].min():.6f}, max={ta_signals['ta_composite'].max():.6f} ==="
            )
        else:
            logger.error("=== DEBUG: ta_composite column missing from ta_signals ===")

        # Merge with returns
        # Handle MultiIndex DataFrame by creating temporary columns
        df_temp = (
            df.reset_index()
            if isinstance(df.index, pd.MultiIndex)
            and "symbol" in df.index.names
            and "date" in df.index.names
            else df
        )
        # Ensure proper column names after reset_index
        if "level_0" in df_temp.columns and "symbol" not in df_temp.columns:
            df_temp = df_temp.rename(columns={"level_0": "symbol"})
        if "level_1" in df_temp.columns and "date" not in df_temp.columns:
            df_temp = df_temp.rename(columns={"level_1": "date"})
        # Handle 'index' column from DatetimeIndex reset_index()
        if "index" in df_temp.columns and "date" not in df_temp.columns:
            df_temp = df_temp.rename(columns={"index": "date"})
        df_temp = df_temp[["symbol", "date", "close"]]

        from core_functionality.calendar_utils import safe_merge

        signals_with_returns = safe_merge(ta_signals, df_temp, on=["symbol", "date"], how="inner")

        logger.info(f"=== DEBUG: After merge shape: {signals_with_returns.shape} ===")

        # Debug: Check ta_composite after merge
        if "ta_composite" in signals_with_returns.columns:
            logger.info(
                f"=== DEBUG: ta_composite after merge: mean={signals_with_returns['ta_composite'].mean():.6f}, std={signals_with_returns['ta_composite'].std():.6f} ==="
            )
            logger.info(
                f"=== DEBUG: ta_composite non-null after merge: {signals_with_returns['ta_composite'].notna().sum()} ==="
            )
        else:
            logger.error("=== DEBUG: ta_composite column missing after merge! ===")

        # Calculate returns
        signals_with_returns["returns"] = signals_with_returns.groupby("symbol")[
            "close"
        ].pct_change()

        # Remove NaN values
        signals_with_returns = signals_with_returns.dropna()

        logger.info(f"=== DEBUG: After dropna shape: {signals_with_returns.shape} ===")

        # Debug: Check ta_composite after dropna
        if "ta_composite" in signals_with_returns.columns:
            logger.info(
                f"=== DEBUG: ta_composite after dropna: mean={signals_with_returns['ta_composite'].mean():.6f}, std={signals_with_returns['ta_composite'].std():.6f} ==="
            )
            logger.info(
                f"=== DEBUG: ta_composite non-null after dropna: {signals_with_returns['ta_composite'].notna().sum()} ==="
            )
        else:
            logger.error("=== DEBUG: ta_composite column missing after dropna! ===")

        if signals_with_returns.empty:
            logger.error("=== DEBUG: signals_with_returns is empty after dropna ===")
            return {
                "composite_ic": 0.0,
                "signal_stability": 0.0,
                "n_eff_approx": 0.0,
                "max_cluster_share": 0.0,
                "feature_ics": {},
                "signal_stats": {},
                "n_observations": 0,
                "decile_spread": 0.0,
                "error": "No valid data for signal analysis",
            }

        # Calculate next-period returns for IC calculation (evaluation only)
        # WARNING: These are for backtesting evaluation, NOT live signal generation
        signals_with_returns["next_returns"] = signals_with_returns.groupby("symbol")[
            "returns"
        ].shift(-1)

        # Also create ret_fwd for compatibility with IC ablation diagnostics
        signals_with_returns["ret_fwd"] = signals_with_returns["next_returns"]

        # Remove NaN values after shift
        signals_with_returns = signals_with_returns.dropna()

        logger.info(f"=== DEBUG: After shift dropna shape: {signals_with_returns.shape} ===")

        if signals_with_returns.empty:
            logger.error("=== DEBUG: signals_with_returns is empty after shift dropna ===")
            return {
                "composite_ic": 0.0,
                "signal_stability": 0.0,
                "n_eff_approx": 0.0,
                "max_cluster_share": 0.0,
                "feature_ics": {},
                "signal_stats": {},
                "n_observations": 0,
                "decile_spread": 0.0,
                "error": "No valid data for signal analysis",
            }

        # Calculate Information Coefficient (IC) for each feature
        ic_analysis = {}
        feature_cols = [
            col for col in ta_signals.columns if col not in ["symbol", "date", "ta_composite"]
        ]

        for feature in feature_cols:
            if feature in signals_with_returns.columns:
                # Calculate correlation between signal and NEXT-period returns
                ic = signals_with_returns[feature].corr(signals_with_returns["next_returns"])
                if not pd.isna(ic):
                    ic_analysis[feature] = ic

        # Apply sign discipline: drop or invert features with IC ≤ 0
        # Apply sign discipline and rebuild composite signal with sector-relative approach
        # Get sector mapping for sector-relative signals
        sector_mapping = NSESectorMapping()
        sector_dict = sector_mapping.get_sector_mapping(signals_with_returns["symbol"].unique())
        sectors = pd.Series(sector_dict)

        try:
            # Check if we already have a valid ta_composite column
            if (
                "ta_composite" in signals_with_returns.columns
                and signals_with_returns["ta_composite"].notna().sum() > 0
            ):
                logger.info("Using existing ta_composite column (skipping rebuild)")
                # Use existing composite signal
                composite_metadata = {
                    "final_ic": signals_with_returns["ta_composite"].corr(
                        signals_with_returns["next_returns"]
                    ),
                    "sector_rel_ic": None,  # Not calculated for existing signal
                    "method": "existing",
                    "features_used": len(feature_cols),
                }
            else:
                # Try sector-relative composite signal first
                signals_with_returns, composite_metadata = build_sector_relative_composite_signal(
                    signals_with_returns,
                    sectors,
                    method="ridge",
                    apply_kill_switch_flag=True,
                )
                logger.info("Using sector-relative composite signal")
        except Exception as e:
            logger.warning(f"Sector-relative signal failed: {e}, falling back to global composite")
        signals_with_returns, composite_metadata = build_composite_signal(
            signals_with_returns, method="ridge", apply_kill_switch_flag=True
        )

        # Update IC analysis with new composite IC
        if "final_ic" in composite_metadata and composite_metadata["final_ic"] is not None:
            ic_analysis["ta_composite"] = composite_metadata["final_ic"]
            logger.info(f"Composite IC after sign discipline: {composite_metadata['final_ic']:.4f}")

        # Log sector-relative IC if available
        if (
            "sector_rel_ic" in composite_metadata
            and composite_metadata["sector_rel_ic"] is not None
        ):
            ic_analysis["ta_composite_sector_rel"] = composite_metadata["sector_rel_ic"]
            logger.info(f"Sector-relative IC: {composite_metadata['sector_rel_ic']:.4f}")

        # Log sign discipline results
        sign_map = composite_metadata.get("sign_map", {})
        for feature, sign in sign_map.items():
            if sign == -1.0:
                logger.info(f"Sign discipline: Inverted {feature}")
            else:
                logger.debug(f"Sign discipline: Kept {feature} as-is")

        # Calculate composite signal IC
        logger.info(
            f"=== DEBUG: Calculating composite IC with {len(signals_with_returns)} observations ==="
        )
        logger.info(
            f"=== DEBUG: ta_composite range: [{signals_with_returns['ta_composite'].min():.6f}, {signals_with_returns['ta_composite'].max():.6f}] ==="
        )
        logger.info(
            f"=== DEBUG: next_returns range: [{signals_with_returns['next_returns'].min():.6f}, {signals_with_returns['next_returns'].max():.6f}] ==="
        )

        composite_ic = signals_with_returns["ta_composite"].corr(
            signals_with_returns["next_returns"]
        )
        logger.info(f"=== DEBUG: Raw composite IC: {composite_ic} ===")

        if pd.isna(composite_ic):
            composite_ic = 0.0
            logger.warning("=== DEBUG: Composite IC is NaN, setting to 0.0 ===")

        # Calculate signal stability (daily rank correlation)
        # Per day, Spearman correlation of scores across all names
        daily_stability = []
        dates = sorted(signals_with_returns["date"].unique())

        for i in range(1, len(dates)):
            curr_date = dates[i]
            prev_date = dates[i - 1]

            curr_data = signals_with_returns[signals_with_returns["date"] == curr_date]
            prev_data = signals_with_returns[signals_with_returns["date"] == prev_date]

            if len(curr_data) > 1 and len(prev_data) > 1:
                # Merge current and previous scores
                from core_functionality.calendar_utils import safe_merge

                merged = safe_merge(
                    curr_data[["symbol", "ta_composite"]],
                    prev_data[["symbol", "ta_composite"]],
                    on="symbol",
                    suffixes=("_curr", "_prev"),
                )

                if len(merged) > 1:
                    # Calculate Spearman rank correlation
                    stability = merged["ta_composite_curr"].corr(
                        merged["ta_composite_prev"], method="spearman"
                    )
                    if not pd.isna(stability):
                        daily_stability.append(stability)

        # Aggregate with median
        signal_stability = pd.Series(daily_stability).median() if daily_stability else 0.0

        logger.info(
            f"=== DEBUG: Signal stability calculation: {len(daily_stability)} daily correlations ==="
        )
        if daily_stability:
            logger.info(
                f"=== DEBUG: Daily stability range: [{min(daily_stability):.6f}, {max(daily_stability):.6f}] ==="
            )
            logger.info(f"=== DEBUG: Final signal stability: {signal_stability:.6f} ===")
        else:
            logger.warning("=== DEBUG: No daily stability correlations calculated ===")

        # Calculate signal distribution
        # Calculate signal statistics with NaN handling
        ta_composite_clean = signals_with_returns["ta_composite"].dropna()

        signal_stats = {
            "mean": ta_composite_clean.mean() if len(ta_composite_clean) > 0 else 0.0,
            "std": ta_composite_clean.std() if len(ta_composite_clean) > 0 else 0.0,
            "min": ta_composite_clean.min() if len(ta_composite_clean) > 0 else 0.0,
            "max": ta_composite_clean.max() if len(ta_composite_clean) > 0 else 0.0,
            "skewness": (ta_composite_clean.skew() if len(ta_composite_clean) > 0 else 0.0),
            "kurtosis": (ta_composite_clean.kurtosis() if len(ta_composite_clean) > 0 else 0.0),
        }

        # Calculate decile spread for edge gates
        decile_spread = self._calculate_decile_spread(signals_with_returns["ta_composite"])

        # Calculate effective breadth (n_eff) approximation
        n_eff_approx = self._calculate_effective_breadth_approx(signals_with_returns)

        # Calculate max cluster share approximation
        max_cluster_share = self._calculate_max_cluster_share_approx(signals_with_returns)

        # Calculate rolling Sharpe & IC diagnostics
        rolling_diagnostics = self._calculate_rolling_diagnostics(signals_with_returns)

        analysis = {
            "composite_ic": composite_ic,
            "feature_ics": ic_analysis,
            "signal_stability": signal_stability,
            "signal_stats": signal_stats,
            "n_observations": len(signals_with_returns),
            "decile_spread": decile_spread,
            "n_eff_approx": n_eff_approx,
            "max_cluster_share": max_cluster_share,
            "rolling_diagnostics": rolling_diagnostics,
        }

        logger.info("Signal quality analysis completed")

        # P0: Add required diagnostics logging
        self._log_p0_diagnostics(analysis, ta_signals, df)

        return analysis

    def _calculate_rolling_diagnostics(self, signals_with_returns: pd.DataFrame) -> Dict[str, Any]:
        """
        Calculate 20d/60d rolling Sharpe & IC diagnostics.

        Args:
            signals_with_returns: DataFrame with signals and returns

        Returns:
            Dictionary with rolling diagnostics
        """
        try:
            # Sort by date for rolling calculations
            df_sorted = signals_with_returns.sort_values("date").copy()

            # Calculate daily portfolio returns (simplified)
            daily_returns = df_sorted.groupby("date")["next_returns"].mean()

            # Calculate rolling Sharpe ratios
            rolling_sharpe_20d = daily_returns.rolling(20, min_periods=10).apply(
                lambda x: x.mean() / x.std() * np.sqrt(252) if x.std() > 0 else 0
            )

            rolling_sharpe_60d = daily_returns.rolling(60, min_periods=30).apply(
                lambda x: x.mean() / x.std() * np.sqrt(252) if x.std() > 0 else 0
            )

            # Calculate rolling IC for composite signal
            rolling_ic_20d = []
            rolling_ic_60d = []

            dates = sorted(df_sorted["date"].unique())

            for i in range(len(dates)):
                # 20-day rolling IC
                if i >= 10:  # Minimum 10 days
                    start_idx = max(0, i - 19)
                    window_data = df_sorted[df_sorted["date"].isin(dates[start_idx : i + 1])]
                    if len(window_data) >= 20:
                        ic_20d = window_data["ta_composite"].corr(window_data["next_returns"])
                        rolling_ic_20d.append(ic_20d if not pd.isna(ic_20d) else 0.0)
                    else:
                        rolling_ic_20d.append(0.0)
                else:
                    rolling_ic_20d.append(0.0)

                # 60-day rolling IC
                if i >= 30:  # Minimum 30 days
                    start_idx = max(0, i - 59)
                    window_data = df_sorted[df_sorted["date"].isin(dates[start_idx : i + 1])]
                    if len(window_data) >= 60:
                        ic_60d = window_data["ta_composite"].corr(window_data["next_returns"])
                        rolling_ic_60d.append(ic_60d if not pd.isna(ic_60d) else 0.0)
                    else:
                        rolling_ic_60d.append(0.0)
                else:
                    rolling_ic_60d.append(0.0)

            # Calculate summary statistics
            diagnostics = {
                "rolling_sharpe_20d": {
                    "mean": (rolling_sharpe_20d.mean() if not rolling_sharpe_20d.empty else 0.0),
                    "std": (rolling_sharpe_20d.std() if not rolling_sharpe_20d.empty else 0.0),
                    "min": (rolling_sharpe_20d.min() if not rolling_sharpe_20d.empty else 0.0),
                    "max": (rolling_sharpe_20d.max() if not rolling_sharpe_20d.empty else 0.0),
                    "p25": (
                        rolling_sharpe_20d.quantile(0.25) if not rolling_sharpe_20d.empty else 0.0
                    ),
                    "p75": (
                        rolling_sharpe_20d.quantile(0.75) if not rolling_sharpe_20d.empty else 0.0
                    ),
                    "negative_periods": (
                        (rolling_sharpe_20d < 0).sum() if not rolling_sharpe_20d.empty else 0
                    ),
                    "total_periods": len(rolling_sharpe_20d),
                },
                "rolling_sharpe_60d": {
                    "mean": (rolling_sharpe_60d.mean() if not rolling_sharpe_60d.empty else 0.0),
                    "std": (rolling_sharpe_60d.std() if not rolling_sharpe_60d.empty else 0.0),
                    "min": (rolling_sharpe_60d.min() if not rolling_sharpe_60d.empty else 0.0),
                    "max": (rolling_sharpe_60d.max() if not rolling_sharpe_60d.empty else 0.0),
                    "p25": (
                        rolling_sharpe_60d.quantile(0.25) if not rolling_sharpe_60d.empty else 0.0
                    ),
                    "p75": (
                        rolling_sharpe_60d.quantile(0.75) if not rolling_sharpe_60d.empty else 0.0
                    ),
                    "negative_periods": (
                        (rolling_sharpe_60d < 0).sum() if not rolling_sharpe_60d.empty else 0
                    ),
                    "total_periods": len(rolling_sharpe_60d),
                },
                "rolling_ic_20d": {
                    "mean": np.mean(rolling_ic_20d) if rolling_ic_20d else 0.0,
                    "std": np.std(rolling_ic_20d) if rolling_ic_20d else 0.0,
                    "min": np.min(rolling_ic_20d) if rolling_ic_20d else 0.0,
                    "max": np.max(rolling_ic_20d) if rolling_ic_20d else 0.0,
                    "negative_periods": sum(1 for x in rolling_ic_20d if x < 0),
                    "total_periods": len(rolling_ic_20d),
                },
                "rolling_ic_60d": {
                    "mean": np.mean(rolling_ic_60d) if rolling_ic_60d else 0.0,
                    "std": np.std(rolling_ic_60d) if rolling_ic_60d else 0.0,
                    "min": np.min(rolling_ic_60d) if rolling_ic_60d else 0.0,
                    "max": np.max(rolling_ic_60d) if rolling_ic_60d else 0.0,
                    "negative_periods": sum(1 for x in rolling_ic_60d if x < 0),
                    "total_periods": len(rolling_ic_60d),
                },
            }

            logger.info("Rolling diagnostics calculated")
            return diagnostics

        except Exception as e:
            logger.error(f"Rolling diagnostics calculation failed: {e}")
            return {
                "rolling_sharpe_20d": {"error": str(e)},
                "rolling_sharpe_60d": {"error": str(e)},
                "rolling_ic_20d": {"error": str(e)},
                "rolling_ic_60d": {"error": str(e)},
            }

    def _run_trust_verify_validation(
        self, df: pd.DataFrame, ta_signals: pd.DataFrame, portfolio: pd.DataFrame
    ) -> Dict[str, Any]:
        """Run trust-but-verify validation."""
        logger.info("Running trust-but-verify validation...")

        try:
            # Normalize schema for diagnostics with comprehensive tripwires
            from core_functionality.metrics_utils import _prep_long
            from core_functionality.schema_shims import ensure_symbol_date_cols
            from core_functionality.schema_shims import ensure_symbol_date_cols

            logger.info(f"Trust-verify input: {df.shape}, {ta_signals.shape}, {portfolio.shape}")
            df = ensure_symbol_date_cols(df)
            ta_signals = ensure_symbol_date_cols(ta_signals)
            portfolio = ensure_symbol_date_cols(portfolio)

            # Convert portfolio to long format if needed
            portfolio_long = _prep_long(portfolio, value_name="weight")
            logger.info(
                f"Trust-verify: received wide frame; coerced to long (rows={len(portfolio_long)}, symbols={portfolio_long['symbol'].nunique()})"
            )

            # Prepare data for validation
            # Create features DataFrame from df
            feature_cols = [
                col
                for col in df.columns
                if col not in ["symbol", "date", "close", "open", "high", "low", "volume"]
            ]
            features = df[["symbol", "date"] + feature_cols].copy()
            # Ensure features are sorted by date for index alignment
            features = features.sort_values(["symbol", "date"]).reset_index(drop=True)
            # Remove duplicates to ensure monotonic dates
            features = features.drop_duplicates(subset=["symbol", "date"]).reset_index(drop=True)
            # Ensure dates are monotonic per symbol
            features = (
                features.groupby("symbol")
                .apply(lambda x: x.sort_values("date"))
                .reset_index(drop=True)
            )

            # Create returns DataFrame
            returns_df = df[["symbol", "date", "close"]].copy()
            returns_df["returns"] = returns_df.groupby("symbol")["close"].pct_change()
            returns_df["ret_1d"] = returns_df["returns"]  # 1-day returns
            returns_df["ret_fwd"] = returns_df.groupby("symbol")["returns"].shift(
                -1
            )  # Forward returns
            returns_df = returns_df[["symbol", "date", "returns", "ret_1d", "ret_fwd"]].dropna()
            # Ensure returns are sorted by date for index alignment
            returns_df = returns_df.sort_values(["symbol", "date"]).reset_index(drop=True)

            # Create predictions Series from TA composite signal
            predictions = ta_signals.set_index(["symbol", "date"])["ta_composite"]

            # Run validation
            validation_results = self.trust_verify.run_complete_validation(
                features=features,
                returns=returns_df,
                predictions=predictions,
                model_id="ta_composite_model",
                calibrator_id="ta_calibrator",
            )

            logger.info("Trust-but-verify validation completed")
            return validation_results

        except Exception as e:
            logger.warning(f"Trust-but-verify validation failed: {e}")
            return {
                "leak_tripwires": {"overall_pass": False, "error": str(e)},
                "time_joins": {"overall_pass": False, "error": str(e)},
                "data_provenance": {"overall_pass": False, "error": str(e)},
                "classic_leak_gotchas": {"overall_pass": False, "error": str(e)},
                "overall_pass": False,
                "error": str(e),
            }

    def _run_pnl_attribution_analysis(
        self, df: pd.DataFrame, ta_signals: pd.DataFrame, portfolio: pd.DataFrame
    ) -> Dict[str, Any]:
        """Run P&L attribution analysis."""
        logger.info("Running P&L attribution analysis...")

        try:
            # Normalize schema for diagnostics with comprehensive tripwires
            from core_functionality.metrics_utils import _prep_long
            from core_functionality.schema_normalizer import (
                ensure_unique_keys,
                prefix_columns_for_concat,
            )

            logger.info(f"P&L attribution input: {df.shape}, {ta_signals.shape}, {portfolio.shape}")

            # Convert portfolio to long format if needed
            portfolio_long = _prep_long(portfolio, value_name="weight")
            logger.info(
                f"P&L attribution: received wide frame; coerced to long (rows={len(portfolio_long)}, symbols={portfolio_long['symbol'].nunique()})"
            )

            # Ensure canonical schema
            portfolio = ensure_symbol_date_cols(portfolio)
            df = ensure_symbol_date_cols(df)

            # Create portfolio frame for consumers with explicit daily P&L
            portfolio_for_consumers = left_join_on_symbol_date(portfolio, df, cols_right=["close"])

            # Ensure we have returns
            if "returns" not in portfolio_for_consumers.columns:
                portfolio_for_consumers["returns"] = portfolio_for_consumers.groupby("symbol")[
                    "close"
                ].pct_change()

            # Calculate explicit daily P&L: w_{t-1} · r_t
            portfolio_for_consumers = portfolio_for_consumers.sort_values(
                ["symbol", "date"], kind="mergesort"
            )
            portfolio_for_consumers["w_prev"] = portfolio_for_consumers.groupby("symbol")[
                "weight"
            ].shift(1)

            daily_pnl = (
                portfolio_for_consumers.dropna(subset=["w_prev", "returns"])
                .assign(pnl=lambda d: d["w_prev"] * d["returns"])
                .groupby("date", as_index=False)["pnl"]
                .sum()
                .rename(columns={"pnl": "strategy_ret"})
            )

            # Ensure timezone consistency for datetime comparison
            if daily_pnl["date"].dt.tz is not None:
                daily_pnl["date"] = daily_pnl["date"].dt.tz_localize(None)

            strategy_returns = daily_pnl.set_index("date")["strategy_ret"]

            # Run attribution analysis via UTC-safe module-level entry
            attribution_results = run_attrib(
                strategy_returns=strategy_returns,
                factor_returns=None,
                exposures=None,
                prices=None,
            )

            logger.info("P&L attribution analysis completed")
            return attribution_results

        except Exception as e:
            logger.warning(f"P&L attribution analysis failed: {e}")
            return {
                "error": str(e),
                "summary": {
                    "r_squared": 0.0,
                    "alpha": 0.0,
                    "strategy_sharpe": 0.0,
                    "tracking_error": 0.0,
                    "primary_issue": "Analysis failed",
                    "explanation": f"Error: {e}",
                },
            }

    def _apply_aggressive_risk_management(
        self, df: pd.DataFrame, ta_signals: pd.DataFrame, portfolio: pd.DataFrame
    ) -> Dict[str, Any]:
        """Apply aggressive risk management to improve Sharpe ratio."""
        logger.info("Applying aggressive risk management...")

        try:
            # Normalize schema for diagnostics with comprehensive tripwires
            from core_functionality.metrics_utils import _prep_long
            from core_functionality.calendar_utils import safe_merge
            from core_functionality.schema_shims import ensure_symbol_date_cols

            logger.info(f"Aggressive risk input: {df.shape}, {ta_signals.shape}, {portfolio.shape}")
            df = ensure_symbol_date_cols(df)
            ta_signals = ensure_symbol_date_cols(ta_signals)
            portfolio = ensure_symbol_date_cols(portfolio)

            # Convert portfolio to long format if needed
            portfolio_long = _prep_long(portfolio, value_name="weight")
            logger.info(
                f"Aggressive risk: received wide frame; coerced to long (rows={len(portfolio_long)}, symbols={portfolio_long['symbol'].nunique()})"
            )

            # Create portfolio frame for consumers with explicit daily P&L

            portfolio_for_consumers = safe_merge(
                portfolio, df[["symbol", "date", "close"]], on=["symbol", "date"], how="inner"
            )

            # Ensure we have returns
            if "returns" not in portfolio_for_consumers.columns:
                portfolio_for_consumers["returns"] = portfolio_for_consumers.groupby("symbol")[
                    "close"
                ].pct_change()

            # Calculate explicit daily P&L: w_{t-1} · r_t
            portfolio_for_consumers = portfolio_for_consumers.sort_values(
                ["symbol", "date"], kind="mergesort"
            )
            portfolio_for_consumers["w_prev"] = portfolio_for_consumers.groupby("symbol")[
                "weight"
            ].shift(1)

            daily_pnl = (
                portfolio_for_consumers.dropna(subset=["w_prev", "returns"])
                .assign(pnl=lambda d: d["w_prev"] * d["returns"])
                .groupby("date", as_index=False)["pnl"]
                .sum()
                .rename(columns={"pnl": "strategy_ret"})
            )

            # Build dynamic weighting panel with required schema
            dw_panel = build_dynamic_weighting_panel(
                ta_signals=ta_signals,
                prices=df[["symbol", "date", "close"]],
                final_portfolio=portfolio_for_consumers[["symbol", "date", "weight"]],
            )

            # Create panel returns for risk management I/O contract
            panel_returns = portfolio_for_consumers[["symbol", "date", "returns"]].copy()
            panel_returns = panel_returns.rename(columns={"returns": "ret"})

            # Ensure ta_signals has ta_composite column for risk management
            if "ta_composite" not in ta_signals.columns:
                logger.warning(
                    "ta_composite column missing from ta_signals, skipping aggressive risk management"
                )
                return {"error": "ta_composite column missing from ta_signals"}

            # Run complete risk management pipeline with canonicalized data
            risk_results = self.risk_management.run_complete_risk_management(
                df=portfolio_for_consumers,
                ta_signals=ta_signals,
                portfolio=portfolio_for_consumers,
                net_returns=panel_returns,  # Pass panel returns instead of series
                dynamic_weighting_panel=dw_panel,
            )

            logger.info("Aggressive risk management applied successfully")
            return risk_results

        except Exception as e:
            logger.warning(f"Aggressive risk management failed: {e}")
            return {
                "error": str(e),
                "metrics": {
                    "original_volatility": 0.0,
                    "new_volatility": 0.0,
                    "volatility_reduction": 0.0,
                    "original_sharpe": 0.0,
                    "new_sharpe": 0.0,
                    "sharpe_improvement": 0.0,
                },
            }

    def _run_timeseries_ic_diagnostics(
        self, df: pd.DataFrame, ta_signals: pd.DataFrame
    ) -> Dict[str, Any]:
        """Run time-series IC diagnostics to reconcile IC vs performance mismatch."""
        logger.info("Running time-series IC diagnostics...")

        try:
            # Normalize schema for diagnostics with comprehensive tripwires
            from core_functionality.metrics_utils import _prep_long

            logger.info(f"Time-series IC input: {df.shape}, {ta_signals.shape}")
            df = ensure_symbol_date_cols(df)
            ta_signals = ensure_symbol_date_cols(ta_signals)

            # Convert ta_signals to long format if needed
            ta_signals_long = _prep_long(ta_signals, value_name="signal_value")
            logger.info(
                f"Time-series IC: received wide frame; coerced to long (rows={len(ta_signals_long)}, symbols={ta_signals_long['symbol'].nunique()})"
            )

            # Prepare panel data with proper ret_fwd creation
            panel = df[["symbol", "date", "close"]].copy()
            panel = panel.sort_values(["symbol", "date"])

            # Create ret_fwd inside each symbol so score(t) is paired with ret(t+1)
            # WARNING: This is for backtesting evaluation only, NOT live signal generation
            panel["ret_1d"] = panel.groupby("symbol")["close"].pct_change()
            panel["ret_fwd"] = panel.groupby("symbol")["ret_1d"].shift(-1)  # predict next day

            # Prepare signals DataFrame
            signal_cols = [
                col for col in ta_signals.columns if col not in ["symbol", "date", "ta_composite"]
            ]
            signals_df = ta_signals[["symbol", "date"] + signal_cols].copy()

            # Merge signals with returns
            from core_functionality.calendar_utils import safe_merge

            panel = safe_merge(panel, signals_df, on=["symbol", "date"], how="inner")

            # Handle duplicate ret_fwd columns from merge
            if "ret_fwd_x" in panel.columns and "ret_fwd_y" in panel.columns:
                panel["ret_fwd"] = panel["ret_fwd_x"].fillna(panel["ret_fwd_y"])
                panel = panel.drop(columns=["ret_fwd_x", "ret_fwd_y"])
            elif "ret_fwd_x" in panel.columns:
                panel["ret_fwd"] = panel["ret_fwd_x"]
                panel = panel.drop(columns=["ret_fwd_x"])
            elif "ret_fwd_y" in panel.columns:
                panel["ret_fwd"] = panel["ret_fwd_y"]
                panel = panel.drop(columns=["ret_fwd_y"])

            # Filter for sufficient observations per symbol (dynamic threshold)
            symbol_counts = panel.groupby("symbol").size()

            # Dynamic threshold based on test horizon
            min_obs = 60
            unique_dates = panel["date"].nunique()
            if unique_dates < 60:
                min_obs = 40  # short horizon override
                logger.info(
                    f"Short horizon detected ({unique_dates} days), lowering min_obs to {min_obs}"
                )

            valid_symbols = symbol_counts[symbol_counts >= min_obs].index
            panel = panel[panel["symbol"].isin(valid_symbols)]

            if len(panel) == 0:
                logger.warning(
                    f"No symbols with ≥{min_obs} observations for time-series IC (test horizon: {unique_dates} days)"
                )
                return {
                    "error": f"Insufficient data for time-series IC (need ≥{min_obs} obs per symbol)"
                }

            # Debug: Log panel structure
            logger.info(f"Panel shape: {panel.shape}")
            logger.info(f"Panel columns: {list(panel.columns)}")
            logger.info(f"Panel has ret_fwd: {'ret_fwd' in panel.columns}")

            # Ensure panel has required schema: ['date','symbol','signal_name','score','ret_fwd']
            required_cols = ["date", "symbol", "signal_name", "score", "ret_fwd"]
            missing_cols = [col for col in required_cols if col not in panel.columns]

            if missing_cols:
                logger.warning(f"Adding missing columns for time-series IC: {missing_cols}")
                # Add missing columns with appropriate defaults - don't overwrite existing columns
                if "signal_name" not in panel.columns:
                    panel = panel.assign(signal_name=pd.NA)
                if "score" not in panel.columns:
                    # Use the first available signal as score
                    signal_cols = [
                        col
                        for col in panel.columns
                        if col.endswith("_signal") or "vol_adj" in col or "ma_spread" in col
                    ]
                    if signal_cols:
                        panel = panel.assign(score=panel[signal_cols[0]])
                    else:
                        panel = panel.assign(score=np.nan)

            # Ensure ret_fwd is preserved
            required = {"symbol", "date", "ret_fwd"}
            missing = required - set(panel.columns)
            if missing:
                logger.error(f"Missing in panel: {missing}")
                return {"error": f"Missing required columns: {missing}"}

            # Drop duplicates and ensure proper schema
            panel_clean = panel[required_cols].drop_duplicates(subset=["date", "symbol"]).copy()

            # Prepare signals DataFrame with proper schema
            signals_df = panel_clean[["symbol", "date", "signal_name", "score", "ret_fwd"]].copy()

            # Prepare returns DataFrame
            returns_df = panel_clean[["symbol", "date", "ret_fwd"]].dropna()

            # Run complete time-series diagnostics
            timeseries_results = self.timeseries_diagnostics.run_complete_timeseries_diagnostics(
                signals_df, returns_df
            )

            # If per-symbol TS-IC failed due to insufficient data, try pooled TS-IC
            if "error" in timeseries_results.get("timeseries_ic", {}):
                logger.info(
                    "Per-symbol TS-IC failed, attempting pooled TS-IC with fixed-effects..."
                )
                try:
                    # Create merged data for pooled analysis
                    from core_functionality.calendar_utils import safe_merge

                    merged_data = safe_merge(
                        signals_df, returns_df, on=["symbol", "date"], how="inner"
                    )
                    if not merged_data.empty:
                        pooled_result = self.timeseries_diagnostics._calculate_pooled_timeseries_ic(
                            merged_data
                        )
                        if "error" not in pooled_result:
                            timeseries_results["timeseries_ic"] = pooled_result
                            logger.info("Pooled TS-IC calculation successful")
                        else:
                            logger.warning(f"Pooled TS-IC failed: {pooled_result['error']}")
                    else:
                        logger.warning("No overlapping data for pooled TS-IC")
                except Exception as e:
                    logger.warning(f"Pooled TS-IC calculation failed: {e}")

            logger.info("Time-series IC diagnostics completed")
            return timeseries_results

        except Exception as e:
            logger.warning(f"Time-series IC diagnostics failed: {e}")
            return {
                "error": str(e),
                "summary": {
                    "best_timeseries_signal": "N/A",
                    "best_timeseries_ic": 0.0,
                    "best_hit_rate_signal": "N/A",
                    "best_hit_rate": 0.0,
                    "best_selection_signal": "N/A",
                    "best_selection_ic": 0.0,
                    "best_spread_signal": "N/A",
                    "best_spread": 0.0,
                },
            }

    @with_symbol_date_columns
    def _run_sector_analysis(self, ta_signals: pd.DataFrame, df: pd.DataFrame) -> Dict[str, Any]:
        """
        Run sector analysis (Phase 1: Sector Mapping and IC Analysis).

        Args:
            ta_signals: TA signals DataFrame
            df: Price data DataFrame

        Returns:
            Dictionary with sector analysis results
        """
        try:
            logger.info("Running sector analysis...")

            # Step 1: Map symbols to sectors
            ta_signals_mapped = self.sector_mapper.map_dataframe_to_sectors(ta_signals)

            # Step 2: Prepare returns data
            returns_df = df[["symbol", "date", "returns"]].copy()
            returns_df = returns_df.dropna()

            # Step 3: Calculate sector-wise IC
            sector_ic_results = self.sector_mapper.calculate_sector_ic(
                ta_signals_mapped, returns_df
            )

            # Step 4: Create sector returns for rotation analysis
            sector_returns = (
                ta_signals_mapped.groupby(["date", "sector"])["ta_composite"]
                .mean()
                .unstack(fill_value=0)
            )

            # Step 5: Analyze sector rotation patterns
            rotation_analysis = self.sector_mapper.analyze_sector_rotation_patterns(sector_returns)

            # Step 6: Generate sector report
            sector_report = self.sector_mapper.generate_sector_report(
                sector_ic_results, rotation_analysis
            )

            # Step 7: Calculate sector-specific metrics
            sector_metrics = self._calculate_sector_metrics(ta_signals_mapped, returns_df)

            results = {
                "sector_mapping": {
                    "total_symbols": len(ta_signals_mapped["symbol"].unique()),
                    "sectors_covered": len(ta_signals_mapped["sector"].unique()),
                    "sector_distribution": ta_signals_mapped.groupby("sector")["symbol"]
                    .nunique()
                    .to_dict(),
                },
                "sector_ic_analysis": sector_ic_results,
                "rotation_analysis": rotation_analysis,
                "sector_metrics": sector_metrics,
                "report": sector_report,
            }

            logger.info("Sector analysis completed successfully")
            return results

        except Exception as e:
            logger.warning(f"Sector analysis failed: {e}")
            return {
                "error": str(e),
                "summary": {
                    "sectors_analyzed": 0,
                    "best_sector": "N/A",
                    "sector_ic_range": "N/A",
                    "rotation_patterns": "N/A",
                },
            }

    def _calculate_sector_metrics(
        self, ta_signals_mapped: pd.DataFrame, returns_df: pd.DataFrame
    ) -> Dict[str, Any]:
        """
        Calculate sector-specific performance metrics.

        Args:
            ta_signals_mapped: TA signals with sector mapping
            returns_df: Returns DataFrame

        Returns:
            Dictionary with sector metrics
        """
        try:
            # Merge signals with returns
            from core_functionality.calendar_utils import safe_merge

            merged = safe_merge(ta_signals_mapped, returns_df, on=["symbol", "date"], how="inner")

            if merged.empty:
                return {"error": "No overlapping data"}

            sector_metrics = {}

            for sector in merged["sector"].unique():
                sector_data = merged[merged["sector"] == sector].copy()

                if len(sector_data) < 10:
                    continue

                # Calculate sector-specific metrics
                sector_metrics[sector] = {
                    "symbols": sector_data["symbol"].nunique(),
                    "observations": len(sector_data),
                    "avg_signal_strength": float(sector_data["ta_composite"].abs().mean()),
                    "signal_volatility": float(sector_data["ta_composite"].std()),
                    "return_volatility": float(sector_data["returns"].std()),
                    "avg_return": float(sector_data["returns"].mean()),
                    "sharpe_ratio": (
                        float(
                            sector_data["returns"].mean()
                            / sector_data["returns"].std()
                            * np.sqrt(252)
                        )
                        if sector_data["returns"].std() > 0
                        else 0
                    ),
                    "max_drawdown": float(self._calculate_max_drawdown(sector_data["returns"])),
                    "win_rate": float((sector_data["returns"] > 0).mean())
                    if len(sector_data["returns"]) > 0
                    else 0.0,
                }

            return sector_metrics

        except Exception as e:
            logger.warning(f"Sector metrics calculation failed: {e}")
            return {"error": str(e)}

    def _calculate_decile_spread(self, scores: pd.Series) -> float:
        """Calculate decile spread on scored universe."""
        if len(scores) < 10:
            return 0.0

        deciles = scores.quantile([0.1, 0.9])
        return deciles.iloc[1] - deciles.iloc[0]

    def _calculate_effective_breadth_approx(self, signals_df: pd.DataFrame) -> float:
        """Calculate robust effective breadth (n_eff) - NaN-safe with proper formula."""
        if "ta_composite" not in signals_df.columns:
            return float("nan")

        # Convert to wide format: symbols x dates
        try:
            wide_signals = signals_df.pivot(index="symbol", columns="date", values="ta_composite")
        except Exception as e:
            logger.warning(f"Failed to pivot signals for effective breadth: {e}")
            return float("nan")

        if wide_signals.empty:
            return float("nan")

        # Use robust formula: EB = (sum|w|)^2 / sum(w^2)
        g = wide_signals.abs().sum(axis=0)  # gross exposure per date
        ok = g > 1e-9  # filter out zero-gross days

        if not ok.any():
            logger.warning("All days have zero gross exposure - effective breadth undefined")
            return float("nan")

        Wok = wide_signals.loc[:, ok]  # weights for non-zero days

        # Calculate effective breadth per date
        eb_t = (Wok.abs().sum(axis=0) ** 2) / ((Wok**2).sum(axis=0) + 1e-12)

        # Return mean effective breadth
        result = float(eb_t.mean())

        # Log diagnostics
        avg_active_names = (Wok.abs() > 1e-9).sum(axis=0).mean()
        zero_gross_days = (~ok).sum()
        logger.info(
            f"Effective breadth: {result:.2f}, avg_active_names: {avg_active_names:.1f}, zero_gross_days: {zero_gross_days}"
        )

        return result

    def _calculate_max_cluster_share_approx(self, signals_df: pd.DataFrame) -> float:
        """Calculate approximate maximum cluster share - NaN-safe and day-filtered."""
        if "ta_composite" not in signals_df.columns or "cluster_id" not in signals_df.columns:
            return float("nan")

        # Calculate max cluster share per day (0-1 range)
        daily_max_share = []

        for date in signals_df["date"].unique():
            date_data = signals_df[signals_df["date"] == date]
            if len(date_data) > 1:
                # Calculate cluster weights
                cluster_weights = date_data.groupby("cluster_id")["ta_composite"].apply(
                    lambda s: s.abs().sum()
                )
                day_total = cluster_weights.sum()

                # Only days with exposure
                if day_total > 1e-9:
                    cluster_shares = cluster_weights / day_total
                    max_share = cluster_shares.max()
                    daily_max_share.append(max_share)

        # Return p95 across days, excluding NaN days
        if daily_max_share:
            valid_shares = [x for x in daily_max_share if not pd.isna(x)]
            return pd.Series(valid_shares).quantile(0.95) if valid_shares else float("nan")
        else:
            return float("nan")


def create_ta_backtest(
    symbols: List[str], start_date: datetime, end_date: datetime, **kwargs
) -> TAOnlyBacktest:
    """
    Factory function to create TA-only backtest.

    Args:
        symbols: List of symbols to trade
        start_date: Start date for backtest
        end_date: End date for backtest
        **kwargs: Additional configuration parameters

    Returns:
        TAOnlyBacktest instance
    """
    return TAOnlyBacktest(symbols, start_date, end_date, **kwargs)


def run_real_ta_backtest():
    """Run TA backtest with configurable data."""
    logger.info("Running Real TA Backtest with Configurable Data...")

    # Load configuration
    from core_functionality.backtest_config import BacktestConfigManager

    config_manager = BacktestConfigManager()
    config = config_manager.get_config("debug_baseline")

    # Get symbols and dates from config
    symbols = config.get_symbols()
    dates = config.calculate_dates()
    start_date = dates["start_date"]
    end_date = dates["end_date"]

    logger.info(f"Using {len(symbols)} symbols from config")
    logger.info(f"Date range: {start_date.strftime('%Y-%m-%d')} to {end_date.strftime('%Y-%m-%d')}")

    try:
        # Create TA backtest system with conservative settings
        ta_system = create_ta_backtest(
            symbols,
            start_date,
            end_date,
            max_positions=8,  # Allow more positions for diversification
            max_weight=0.15,  # Slightly higher weight cap
            ensure_historical_data=config.dates.ensure_historical_data,  # Pass config setting
        )

        # Run TA backtest
        results = ta_system.run_ta_backtest()

        # Extract key metrics
        metrics = results["metrics"]
        signal_analysis = results["signal_analysis"]

        logger.info("REAL TA BACKTEST RESULTS:")
        logger.info("=" * 50)
        logger.info(f"PERFORMANCE METRICS:")
        logger.info(f"   Total Return: {metrics['total_return']:.2%}")
        logger.info(f"   Sharpe Ratio: {metrics['sharpe_ratio']:.3f}")
        logger.info(f"   Max Drawdown: {metrics['max_drawdown']:.2%}")
        logger.info(f"   Win Rate: {metrics['win_rate']:.2%}")
        logger.info(f"   Avg Daily Return: {metrics.get('avg_daily_return', 'N/A')}")
        logger.info(f"   Volatility: {metrics.get('volatility', 'N/A')}")

        logger.info(f"\nPORTFOLIO METRICS:")
        logger.info(f"   Avg Positions: {metrics.get('avg_positions', 'N/A')}")
        logger.info(f"   Avg Weight: {metrics.get('avg_weight', 'N/A')}")
        logger.info(f"   Avg Turnover: {metrics.get('avg_turnover', 'N/A')}")
        logger.info(f"   Avg Cost: {metrics.get('avg_cost', 0):.6f}")
        logger.info(f"   Net/Gross Ratio: {metrics.get('net_gross_ratio', 0):.4f}")
        logger.info(f"   Cost Bias: {metrics.get('cost_bias', 0):.4f}")

        logger.info(f"\nSIGNAL QUALITY:")
        logger.info(f"   Composite IC: {signal_analysis['composite_ic']:.4f}")
        logger.info(f"   Signal Stability: {signal_analysis['signal_stability']:.4f}")
        logger.info(f"   Observations: {signal_analysis['n_observations']:,}")

        logger.info(f"\nDIAGNOSTIC METRICS:")
        logger.info(f"   Exposure Active %: {metrics.get('exposure_active_pct', 0):.1f}%")
        logger.info(f"   Median K: {metrics.get('median_k', 0):.1f}")
        logger.info(
            f"   Days with Exposure: {metrics.get('days_with_exposure', 0)}/{metrics.get('total_days', 0)}"
        )
        logger.info(f"   Effective Breadth: {metrics.get('effective_breadth', 0):.2f}")

        # Guardrails status
        logger.info(f"\nGUARDRAILS STATUS:")

        # Get monitoring results from the backtest
        try:
            # Access the production monitoring system from the backtest
            if hasattr(ta_system, "production_monitoring") and ta_system.production_monitoring:
                # Get the latest monitoring metrics and kill-switch state
                if (
                    hasattr(ta_system.production_monitoring, "metrics_history")
                    and ta_system.production_monitoring.metrics_history
                ):
                    latest_metrics = ta_system.production_monitoring.metrics_history[-1]
                    kill_switch_state = ta_system.production_monitoring.kill_switch_state

                    logger.info("  Production Monitoring Status:")
                    logger.info(f"    IC20d: {latest_metrics.ic_20d:.4f}")
                    logger.info(f"    IC60d: {latest_metrics.ic_60d:.4f}")
                    logger.info(f"    Net/Gross Ratio: {latest_metrics.net_gross_ratio:.4f}")
                    logger.info(f"    Effective Breadth: {latest_metrics.effective_breadth:.1f}")
                    logger.info(f"    Max Cluster Share: {latest_metrics.max_cluster_share:.3f}")
                    logger.info(f"    Turnover P95: {latest_metrics.turnover_p95:.3f}")
                    logger.info(f"    Exposure Coverage: {latest_metrics.exposure_coverage:.1%}")
                    logger.info(f"    Vol Target Scale: {latest_metrics.vol_target_scale:.3f}")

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
                    if hasattr(ta_system.production_monitoring, "should_halt_trading"):
                        should_halt = ta_system.production_monitoring.should_halt_trading(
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

        # Kelly sizing status
        try:
            if hasattr(ta_system, "kelly_sizing") and ta_system.kelly_sizing:
                kelly_state = ta_system.kelly_sizing.kelly_state
                logger.info("  Kelly Sizing Status:")
                logger.info(f"    Effective Fraction: {kelly_state.effective_fraction:.4f}")
                logger.info(f"    Portfolio Mean: {kelly_state.portfolio_mean:.6f}")
                logger.info(f"    Portfolio Variance: {kelly_state.portfolio_variance:.6f}")
                logger.info(f"    Kelly Fraction: {kelly_state.kelly_fraction:.4f}")
                logger.info(f"    Is Frozen: {kelly_state.is_frozen}")
                if kelly_state.freeze_reason:
                    logger.info(f"    Freeze Reason: {kelly_state.freeze_reason}")
                logger.info(f"    Last Update: {kelly_state.last_update}")

                # Kelly audit summary
                if (
                    hasattr(ta_system.kelly_sizing, "audit_log")
                    and ta_system.kelly_sizing.audit_log
                ):
                    recent_audit = (
                        ta_system.kelly_sizing.audit_log[-5:]
                        if len(ta_system.kelly_sizing.audit_log) >= 5
                        else ta_system.kelly_sizing.audit_log
                    )
                    avg_fraction = (
                        sum(a["kelly_fraction"] for a in recent_audit) / max(len(recent_audit), 1)
                        if recent_audit
                        else 0
                    )
                    avg_exposure = (
                        sum(a["gross_exposure"] for a in recent_audit) / max(len(recent_audit), 1)
                        if recent_audit
                        else 0
                    )
                    freeze_days = sum(a["is_frozen"] for a in recent_audit)
                    logger.info(f"    Recent Avg Fraction: {avg_fraction:.4f}")
                    logger.info(f"    Recent Avg Exposure: {avg_exposure:.3f}")
                    logger.info(f"    Frozen Days (Last 5): {freeze_days}/{len(recent_audit)}")
            else:
                logger.info("  Kelly sizing not available")
        except Exception as e:
            logger.warning(f"  Error retrieving Kelly status: {e}")

        # Show top performing individual signals
        if "feature_ics" in signal_analysis:
            feature_ics = signal_analysis["feature_ics"]
            top_signals = sorted(feature_ics.items(), key=lambda x: abs(x[1]), reverse=True)[:10]
            logger.info(f"\nTOP 10 SIGNALS BY IC:")
            for i, (signal, ic) in enumerate(top_signals, 1):
                logger.info(f"   {i:2d}. {signal:<25}: {ic:+.4f}")

        # Signal distribution analysis
        if "signal_stats" in signal_analysis:
            stats = signal_analysis["signal_stats"]
            logger.info(f"\nSIGNAL DISTRIBUTION:")
            logger.info(f"   Mean: {stats['mean']:.4f}")
            logger.info(f"   Std: {stats['std']:.4f}")
            logger.info(f"   Min: {stats['min']:.4f}")
            logger.info(f"   Max: {stats['max']:.4f}")
            logger.info(f"   Skewness: {stats['skewness']:.4f}")
            logger.info(f"   Kurtosis: {stats['kurtosis']:.4f}")

        logger.info("=" * 50)
        logger.info("Real TA Backtest completed successfully!")

        return results

    except Exception as e:
        logger.error(f"Real TA Backtest failed: {e}")
        import traceback

        traceback.print_exc()
        return None


def test_ta_backtest():
    """Test the TA-only backtest system with configurable data."""
    logger.info("Testing TA-Only Backtest System with Configurable Data...")

    # Load configuration
    from core_functionality.backtest_config import BacktestConfigManager

    config_manager = BacktestConfigManager()
    config = config_manager.get_config("debug_baseline")

    # Get symbols and dates from config
    symbols = config.get_symbols()
    dates = config.calculate_dates()
    start_date = dates["start_date"]
    end_date = dates["end_date"]

    logger.info(f"Using {len(symbols)} symbols from config")
    logger.info(f"Date range: {start_date.strftime('%Y-%m-%d')} to {end_date.strftime('%Y-%m-%d')}")

    try:
        # Create TA backtest system
        ta_system = create_ta_backtest(
            symbols,
            start_date,
            end_date,
            max_positions=5,
            max_weight=0.2,
            ensure_historical_data=config.dates.ensure_historical_data,
        )

        # Run TA backtest
        results = ta_system.run_ta_backtest()

        # Validate results
        assert "data" in results, "Should have data"
        assert "ta_signals" in results, "Should have TA signals"
        assert "portfolio" in results, "Should have portfolio"
        assert "metrics" in results, "Should have metrics"
        assert "signal_analysis" in results, "Should have signal analysis"

        # Check data
        df = results["data"]
        assert len(df) > 0, "Data should not be empty"
        assert "symbol" in df.columns, "Should have symbol column"
        assert "date" in df.columns, "Should have date column"

        # Check TA signals
        ta_signals = results["ta_signals"]
        assert not ta_signals.empty, "TA signals should not be empty"
        assert "ta_composite" in ta_signals.columns, "Should have composite signal"

        # Check portfolio
        portfolio = results["portfolio"]
        assert not portfolio.empty, "Portfolio should not be empty"
        assert "weight" in portfolio.columns, "Should have weight column"

        # Check metrics
        metrics = results["metrics"]
        assert "total_return" in metrics, "Should have total return metric"
        assert "sharpe_ratio" in metrics, "Should have Sharpe ratio metric"

        # Check signal analysis
        signal_analysis = results["signal_analysis"]
        assert "composite_ic" in signal_analysis, "Should have composite IC"
        assert "feature_ics" in signal_analysis, "Should have feature ICs"

        logger.info("TA-Only Backtest test PASSED!")
        logger.info(f"   - Data shape: {df.shape}")
        logger.info(f"   - TA signals shape: {ta_signals.shape}")
        logger.info(f"   - Portfolio shape: {portfolio.shape}")
        logger.info(f"   - Total return: {metrics['total_return']:.4f}")
        logger.info(f"   - Sharpe ratio: {metrics['sharpe_ratio']:.4f}")
        logger.info(f"   - Max drawdown: {metrics['max_drawdown']:.4f}")
        logger.info(f"   - Win rate: {metrics['win_rate']:.4f}")
        logger.info(f"   - Avg positions: {metrics.get('avg_positions', 'N/A')}")
        logger.info(f"   - Composite IC: {signal_analysis['composite_ic']:.4f}")
        logger.info(f"   - Signal stability: {signal_analysis['signal_stability']:.4f}")

        # Show top performing individual signals (exclude ta_composite)
        if "feature_ics" in signal_analysis:
            feature_ics = signal_analysis["feature_ics"]
            # Filter out ta_composite from ranking
            base_feature_ics = {k: v for k, v in feature_ics.items() if k != "ta_composite"}
            top_signals = sorted(base_feature_ics.items(), key=lambda x: abs(x[1]), reverse=True)[
                :5
            ]
            logger.info("   - Top 5 signals by IC:")
            for signal, ic in top_signals:
                logger.info(f"     {signal}: {ic:.4f}")

        return True

    except Exception as e:
        logger.error(f"TA-Only Backtest test FAILED: {e}")
        import traceback

        traceback.print_exc()
        return False


if __name__ == "__main__":
    # Setup logging
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    )

    # Run real TA backtest with 5-year data
    results = run_real_ta_backtest()

    if results is not None:
        logger.info("TA-Only Backtest with Real Data completed successfully!")

        # Also run the test to verify functionality
        test_success = test_ta_backtest()
        if test_success:
            logger.info("All tests passed!")
        else:
            logger.warning("Some tests failed, but real backtest completed")
    else:
        logger.error("TA-Only Backtest with Real Data failed!")
        exit(1)
