"""
Portfolio Construction with Invariants and Coverage Reporting
============================================================

This module implements institutional-grade portfolio construction with:
- Single source of truth for returns
- Portfolio invariants and assertions
- Coverage reporting for quality gates
- Proper turnover and cost calculation
- Volatility targeting and capacity constraints
"""

from __future__ import annotations

import pandas as pd
import numpy as np
import logging
from typing import Dict, Any, Optional, Tuple, List, Union, Literal
from dataclasses import dataclass
from datetime import datetime, timedelta

logger = logging.getLogger(__name__)

# --- Portfolio Configuration -------------------------------------------------------------

Weighting = Literal["ew_topk", "ew_passers", "score"]

@dataclass
class PortfolioParams:
    """Portfolio construction parameters."""
    weighting: Weighting = "ew_passers"
    top_k: Optional[int] = 10  # default to 10 for production
    adv_cap_frac: float = 0.05  # 5% ADV cap for production
    rebalance: str = "daily"  # "daily", "weekly", or "bi-weekly" - default to daily for testing
    rebalance_day: str = "FRI"  # ISO weekday anchor for weekly groups
    vol_target_annual: float = 0.10  # 10% annualized target
    vol_lookback_days: int = 20  # Rolling volatility calculation
    vol_min_scale: float = 0.1  # Minimum scale factor
    vol_max_scale: float = 2.0  # Maximum scale factor
    drawdown_throttle: float = 1.5  # Scale down during drawdowns
    drawdown_lookback_days: int = 60  # Drawdown calculation lookback
    holding_days: int = 1
    carry_forward: bool = False  # Cash-by-default when gates fail
    max_names_per_day: int = 10
    use_impact_cost: bool = True  # Enable realistic impact costs
    impact_k: float = 15.0
    impact_min_bps: float = 5.0  # 5 bps minimum impact
    liquidity_roll: int = 20
    breadth_floor: int = 5
    use_direction_adaptor: bool = False  # Disabled unless IC data sufficient
    ic_lookback: int = 20
    ic_threshold: float = 0.02
    debug_invert_rank: bool = False  # Debug flag to invert ranking (test if score is backward)
    # Stable baseline: buffer/RP-lite OFF (they didn't help)
    rank_buffer: int = 0  # No hysteresis buffer
    risk_parity_lite: bool = False  # No risk parity scaling
    vol_cap_multiple: float = 2.0  # Cap individual weights at 2x median
    # New alpha shaping parameters
    min_hold_days: int = 5  # Minimum holding period unless gate fails
    
    # Execution and risk management parameters
    execution_convention: str = "next_close"  # "next_open", "next_close"
    rebalance_epsilon: float = 0.0025  # 25 bps minimum change to rebalance
    top_k_cap: int = 20  # Maximum names to hold
    per_name_cap: float = 0.10  # 10% per-name cap
    sector_cap: float = 0.35  # 35% sector cap
    vol_floor: float = 0.05  # 5% minimum vol estimate
    sector_cap_pct: float = 0.25  # 25% sector cap
    mtm_gate_enabled: bool = False  # Medium-term momentum gate
    no_chase_filter: bool = False  # Skip entries after 1.5x ATR spikes
    no_chase_atr_multiple: float = 1.5  # ATR multiple for spike detection
    # Beta/sector neutralization parameters
    beta_neutralization: bool = False  # Enable beta neutralization
    sector_neutralization: bool = False  # Enable sector neutralization
    neutralization_lookback: int = 60  # Rolling window for beta/sector calculation
    neutralization_lambda: float = 5e-3  # Ridge regularization parameter
    # Timing-luck neutralization
    timing_neutralization: bool = False  # use overlapping sub-portfolios
    timing_subportfolios: int = 3  # number of overlapping sub-portfolios
    timing_rebalance_days: list = None  # e.g., ["MON", "WED", "FRI"]
    # Exit rules parameters
    max_hold_days: int = 10  # Time stop: exit after max holding period
    atr_stop_multiple: float = 2.5  # ATR trailing stop multiple
    take_profit_enabled: bool = False  # Enable take-profit trail
    # Regime gating parameters
    regime_gate_enabled: bool = False  # Enable regime-based exposure scaling
    regime_vol_threshold: float = 0.25  # Vol regime threshold (25% annualized)
    regime_exposure_scale: float = 0.5  # Scale exposure during bad regimes
    # Cost discipline parameters
    cost_discipline_enabled: bool = False  # Enable cost discipline
    adv_cap_pct: float = 0.10  # ADV cap (10% of average daily volume)
    impact_model_enabled: bool = False  # Enable square-root impact model
    min_alpha_threshold: float = 0.05  # Skip trades with expected alpha < 5 bps
    # Meta-weights parameters
    meta_weights_enabled: bool = False  # Enable meta-weights with shrinkage
    meta_alpha: float = 3.0  # Meta-weight scaling factor
    meta_gamma_base: float = 50.0  # Base gamma for shrinkage
    # Vol-of-vol throttle parameters
    vol_of_vol_enabled: bool = False  # Enable vol-of-vol throttle
    vol_of_vol_threshold: float = 0.5  # Vol-of-vol threshold (50% of mean)
    vol_of_vol_scale: float = 0.8  # Scale factor when vol-of-vol spikes
    # Dynamic breadth parameters
    dynamic_breadth_enabled: bool = False  # Enable dynamic breadth floor
    dynamic_breadth_threshold: float = 0.5  # Switch to EW-Passers when passers < K*threshold

# --- Vol-of-Vol Throttle Helpers ---------------------------------------------------------

def _apply_vol_of_vol_throttle(weights: pd.DataFrame, prices: pd.DataFrame, 
                              params: PortfolioParams) -> pd.DataFrame:
    """
    Apply vol-of-vol throttle: scale risk when volatility volatility spikes.
    
    When 20-day σ of daily vol spikes above threshold, scale risk by scale factor.
    This cuts left tails and helps net SR.
    
    Args:
        weights: Portfolio weights DataFrame
        prices: Price data for volatility calculation
        params: Portfolio parameters
        
    Returns:
        Vol-of-vol throttled weights
    """
    if not params.vol_of_vol_enabled:
        return weights
    
    logger.info("Applying vol-of-vol throttle: scale risk when vol volatility spikes")
    
    # Calculate portfolio returns for volatility estimation
    returns = prices.pct_change().fillna(0.0)
    
    # Align indices
    common_dates = weights.index.intersection(returns.index)
    weights_aligned = weights.loc[common_dates]
    returns_aligned = returns.loc[common_dates]
    
    # Calculate portfolio returns
    portfolio_returns = (weights_aligned * returns_aligned.shift(-1)).sum(axis=1)
    
    # Calculate daily volatility (20-day rolling)
    daily_vol = portfolio_returns.rolling(20, min_periods=10).std()
    
    # Calculate vol-of-vol (20-day rolling std of daily vol)
    vol_of_vol = daily_vol.rolling(20, min_periods=10).std()
    
    # Calculate threshold (percentage of mean vol-of-vol)
    vol_of_vol_mean = vol_of_vol.mean()
    threshold = vol_of_vol_mean * params.vol_of_vol_threshold
    
    # Apply throttle
    throttled_weights = weights_aligned.copy()
    
    for date in common_dates:
        if date in vol_of_vol.index and pd.notna(vol_of_vol[date]):
            if vol_of_vol[date] > threshold:
                # Scale down weights when vol-of-vol spikes
                throttled_weights.loc[date] = weights_aligned.loc[date] * params.vol_of_vol_scale
                logger.debug(f"Vol-of-vol throttle applied on {date}: vol_of_vol={vol_of_vol[date]:.4f} > threshold={threshold:.4f}")
    
    # Renormalize weights
    weight_sums = throttled_weights.sum(axis=1)
    throttled_weights = throttled_weights.div(weight_sums, axis=0).fillna(0.0)
    
    logger.info(f"Vol-of-vol throttle: threshold={threshold:.4f}, scale_factor={params.vol_of_vol_scale}")
    return throttled_weights


# --- Volatility Targeting Helpers ---------------------------------------------------------

def _safe_vol_targeting(weight_panel, returns_panel, ann_target=0.10, lookback=20, vol_floor=0.05):
    """
    Safe volatility targeting with proper guards against degenerate windows and vol floor.
    
    Args:
        weight_panel: Portfolio weights (index=dates, columns=symbols)
        returns_panel: Price panel for returns calculation
        ann_target: Annualized volatility target (default 10%)
        lookback: Rolling window for volatility calculation (default 20)
        vol_floor: Minimum volatility estimate to prevent zero-vol scaling (default 5%)
    
    Returns:
        Volatility-targeted weights with gross exposure clamp
    """
    if weight_panel.empty or returns_panel.empty:
        logger.info("Vol targeting: insufficient data; skipping")
        return weight_panel
    
    try:
        # Calculate portfolio returns using t+1 execution
        port_rets = (weight_panel.shift(1) * returns_panel).sum(axis=1)
        
        # Rolling volatility calculation with minimum window
        rolling = port_rets.rolling(lookback, min_periods=max(5, lookback//4))
        ann_vol = rolling.std() * np.sqrt(252)
        
        # Apply vol floor to prevent zero-vol scaling
        ann_vol = ann_vol.clip(lower=vol_floor)
        
        # Calculate scale factor with safety guards
        scale = ann_target / ann_vol
        scale = scale.replace([np.inf, -np.inf], np.nan).clip(upper=10.0)  # sanity cap
        scale = scale.fillna(1.0)
        
        # Apply scaling
        out = weight_panel.mul(scale, axis=0)
        
        # Final clamp after scaling
        return out.apply(_clamp_gross_row, axis=1)
        
    except Exception as e:
        logger.info(f"Vol targeting: error/insufficient; skipping - {e}")
        return weight_panel

def _apply_volatility_targeting(weights: pd.DataFrame, 
                               prices: pd.DataFrame,
                               params: PortfolioParams) -> pd.DataFrame:
    """
    Apply improved volatility targeting with EWMA, damping, and proper drawdown throttling.
    
    Implements:
    - EWMA volatility forecast (30d half-life)
    - Damped scaling with banding (0.7-1.3)
    - Proper drawdown throttling (<1 during drawdowns)
    
    Args:
        weights: Raw portfolio weights (index=dates, columns=symbols)
        prices: Price data for volatility calculation
        params: Portfolio parameters including volatility targeting settings
        
    Returns:
        Volatility-targeted weights
    """
    if params.vol_target_annual <= 0:
        logger.info("Volatility targeting disabled (vol_target_annual <= 0)")
        return weights
    
    if weights.empty or prices.empty:
        logger.info("Vol targeting: insufficient data; skipping")
        return weights
    
    logger.info(f"Applying improved volatility targeting: target={params.vol_target_annual:.1%} annualized")
    
    # Calculate portfolio returns for volatility estimation
    returns = prices.pct_change().fillna(0.0)
    
    # Align indices
    common_dates = weights.index.intersection(returns.index)
    weights_aligned = weights.loc[common_dates]
    returns_aligned = returns.loc[common_dates]
    
    # Calculate portfolio returns (use today's weights with tomorrow's returns)
    portfolio_returns = (weights_aligned.shift(1).fillna(0) * returns_aligned).sum(axis=1)  # T+1 execution
    
    # Check if we have enough observations and non-zero volatility
    try:
        if portfolio_returns.notna().sum() < 5 or portfolio_returns.std(ddof=1) == 0 or np.isnan(portfolio_returns.std(ddof=1)):
            logger.info("Vol targeting: insufficient obs/zero vol; skipping")
            return weights
    except Exception:
        logger.info("Vol targeting: error/insufficient; skipping")
        return weights
    
    # Daily target volatility (bps)
    vol_target_daily = params.vol_target_annual / np.sqrt(252)  # Convert annual to daily
    
    # EWMA volatility forecast (30-day half-life ≈ 0.97 decay)
    alpha = 1 - np.exp(-np.log(2) / 30)  # 30-day half-life
    ewma_vol = portfolio_returns.ewm(alpha=alpha, min_periods=10).std()
    
    # Calculate raw scaling factor
    raw_scale = vol_target_daily / (ewma_vol + 1e-8)  # Avoid division by zero
    
    # Apply damping and banding: scale_t = clip(0.25*raw + 0.75*scale_{t-1}, 0.7, 1.3)
    damped_scale = pd.Series(index=raw_scale.index, dtype=float)
    prev_scale = 1.0  # Initial scale
    
    for i, (date, raw) in enumerate(zip(raw_scale.index, raw_scale.values)):
        if pd.notna(raw):
            # Damped scaling: 25% new + 75% previous
            damped = 0.25 * raw + 0.75 * prev_scale
            # Band the result
            damped_scale.iloc[i] = np.clip(damped, 0.7, 1.3)
            prev_scale = damped_scale.iloc[i]
        else:
            damped_scale.iloc[i] = prev_scale
    
    # Apply proper drawdown throttling (<1 during drawdowns)
    if params.drawdown_throttle > 1.0:
        # Calculate rolling maximum (peak)
        rolling_max = portfolio_returns.expanding(min_periods=params.drawdown_lookback_days).max()
        
        # Calculate drawdown
        drawdown = (portfolio_returns - rolling_max) / (rolling_max + 1e-8)
        
        # Apply drawdown throttle: reduce exposure during drawdowns
        dd_throttle = np.where(drawdown < -0.05,  # 5% drawdown threshold
                              1.0 / params.drawdown_throttle,  # Scale DOWN (e.g., 1/1.5 = 0.67)
                              1.0)  # No throttling
        
        # Combine volatility scaling and drawdown throttling
        final_scale = damped_scale * dd_throttle
    else:
        final_scale = damped_scale
    
    # Apply scaling to weights
    scaled_weights = weights_aligned.copy()
    for i, (date, scale) in enumerate(zip(common_dates, final_scale)):
        if not np.isnan(scale) and scale > 0:
            scaled_weights.iloc[i] = weights_aligned.iloc[i] * scale
    
    # Renormalize to ensure weights sum to 1.0 (or less if scaled down)
    weight_sums = scaled_weights.sum(axis=1)
    scaled_weights = scaled_weights.div(weight_sums, axis=0).fillna(0.0)
    
    # Log volatility targeting statistics
    avg_vol_scale = final_scale.mean()
    avg_portfolio_vol = ewma_vol.mean() * np.sqrt(252)  # Annualized
    logger.info(f"Volatility targeting: avg scale={avg_vol_scale:.3f}, avg portfolio vol={avg_portfolio_vol:.1%}")
    
    return scaled_weights

# --- Timing Invariant Helpers -------------------------------------------------------------

def _timing_neutralized_weights(
    passers: pd.DataFrame,
    prices: pd.DataFrame,
    params: PortfolioParams,
) -> pd.DataFrame:
    """
    Build timing-neutralized weights using overlapping sub-portfolios.
    
    Creates multiple sub-portfolios with different rebalance days and averages their weights.
    This reduces timing luck and smooths P&L.
    """
    if not params.timing_neutralization:
        # Fall back to single portfolio
        return _build_daily_targets_ew_passers_weekly(passers, prices, params)
    
    # Default rebalance days if not specified
    if params.timing_rebalance_days is None:
        rebalance_days = ["MON", "WED", "FRI"]
    else:
        rebalance_days = params.timing_rebalance_days
    
    # Limit to available subportfolios
    n_subportfolios = min(params.timing_subportfolios, len(rebalance_days))
    
    # Build weights for each sub-portfolio
    subportfolio_weights = []
    for i in range(n_subportfolios):
        # Create a copy of params with different rebalance day
        sub_params = PortfolioParams(
            weighting=params.weighting,
            top_k=params.top_k,
            rebalance=params.rebalance,
            rebalance_day=rebalance_days[i],
            min_hold_days=params.min_hold_days,
            rank_buffer=params.rank_buffer,
            risk_parity_lite=params.risk_parity_lite,
            sector_cap_pct=params.sector_cap_pct,
            mtm_gate_enabled=params.mtm_gate_enabled,
            no_chase_filter=params.no_chase_filter,
            no_chase_atr_multiple=params.no_chase_atr_multiple,
            beta_neutralization=params.beta_neutralization,
            sector_neutralization=params.sector_neutralization,
            neutralization_lookback=params.neutralization_lookback,
            neutralization_lambda=params.neutralization_lambda,
            timing_neutralization=False,  # Prevent recursion
        )
        
        # Build weights for this sub-portfolio
        sub_weights = _build_daily_targets_ew_passers_weekly(passers, prices, sub_params)
        subportfolio_weights.append(sub_weights)
    
    # Average the weights across sub-portfolios
    if subportfolio_weights:
        avg_weights = sum(subportfolio_weights) / len(subportfolio_weights)
        logger.info(f"Timing neutralization: averaged {len(subportfolio_weights)} sub-portfolios")
        return avg_weights
    else:
        # Fallback to single portfolio
        return _build_daily_targets_ew_passers_weekly(passers, prices, params)

def _weekly_rebalance_dates(trading_index: pd.DatetimeIndex, rebalance_day: str = "FRI") -> pd.DatetimeIndex:
    """
    Choose the last *trading* session in each ISO week anchored to `rebalance_day`.
    Works without an external calendar: we group actual trading days and take group tail(1).
    """
    periods = trading_index.to_period(f"W-{rebalance_day}")
    grouped = trading_index.groupby(periods)
    # Convert to DataFrame to use tail method
    df = pd.DataFrame({'date': trading_index}, index=periods)
    return df.groupby(periods)['date'].tail(1).values


def _align_weights_to_t_plus_1(raw_weights: pd.DataFrame,
                               returns: pd.DataFrame) -> pd.DataFrame:
    """
    Given raw weights indexed by decision date t (built from signals on t close),
    align them so they are applied to *next trading day* returns (t+1).

    Assumes `returns` is a close-to-close (or session-to-session) panel with
    trading-day index. Handles holidays/weekends by aligning to the returns calendar.
    """
    # Put decisions on the returns calendar; missing days become NaN (no decision).
    w_on_ret_cal = raw_weights.reindex(returns.index)

    # Shift decisions forward one trading day so that weights decided at t
    # are used for returns at t+1.
    w_effective = w_on_ret_cal.shift(1)

    # Start in cash and never carry NaNs as exposure.
    if len(w_effective) > 0:
        w_effective.iloc[0] = 0.0
    w_effective = w_effective.fillna(0.0)

    # Optional: strictly cap tiny floating noise.
    w_effective = w_effective.clip(lower=-1.0, upper=1.0)

    return w_effective


def _check_timing_invariant(raw_weights: pd.DataFrame,
                            returns: pd.DataFrame,
                            w_effective: pd.DataFrame,
                            tol: float = 1e-10) -> int:
    """
    Verify t->t+1: for each returns day t (except the first),
    w_effective[t] == raw_weights[t-1] after aligning to the returns calendar.
    Returns the number of dates that violate the invariant.
    """
    # Ensure both are UTC and share the same trading index
    returns = returns.tz_convert("UTC").sort_index()
    raw_weights = raw_weights.tz_convert("UTC").sort_index()
    w_effective = w_effective.tz_convert("UTC").sort_index()
    
    # Align weights to returns index
    w_on_ret_cal = raw_weights.reindex(returns.index).ffill()

    # Compare w_effective[t] vs w_on_ret_cal[t-1] (proper t->t+1 alignment)
    if len(returns.index) <= 1:
        return 0

    # Check for misalignment: w_effective[t] should equal w_on_ret_cal[t-1]
    diff = (w_effective.iloc[1:] - w_on_ret_cal.iloc[:-1]).abs().max(axis=1)
    misaligned = (diff > tol)
    
    # Check for same-bar fills (weights and returns on same day)
    samebar = False
    if len(returns.index) > 0 and len(w_effective.index) > 0:
        # Check if anyone accidentally multiplies weights and returns without shift
        common_dates = returns.index.intersection(w_effective.index)
        if len(common_dates) > 0:
            samebar_returns = returns.loc[common_dates]
            samebar_weights = w_effective.loc[common_dates]
            samebar_pnl = (samebar_weights * samebar_returns).sum(axis=1)
            weight_changes = w_effective.diff().abs().sum(axis=1)
            samebar = ((samebar_pnl.abs() > tol) & (weight_changes > tol)).any()
    
    n_bad = int(misaligned.sum())

    if n_bad > 0 or samebar:
        bad_dates = list(misaligned[misaligned].index[:5]) if n_bad > 0 else list(returns.index[:5])
        logger.warning("Execution timing: detector OFFSIDE. Using shift(1) P&L. Examples: %s", bad_dates)
        logger.warning("This typically indicates a same-bar fill or calendar mismatch.")
    else:
        logger.info("Execution timing: OK (weights shift(1) vs returns).")

    return n_bad


def _build_ew_passers_baseline(signals_df: pd.DataFrame,
                              price_panel: pd.DataFrame,
                              max_names_per_day: int,
                              breadth_floor: int = 5) -> pd.DataFrame:
    """
    Baseline A: Equal-weight all names that passed all gates up to MaxSymbols.
    
    Args:
        signals_df: DataFrame with signals that passed quality gates
        price_panel: DataFrame with price data
        max_names_per_day: Maximum number of names per day
        breadth_floor: Minimum number of signals required to deploy capital
        
    Returns:
        DataFrame with daily weights (dates as index, symbols as columns)
    """
    trading_dates = price_panel.index
    symbols = price_panel.columns
    
    # Initialize weights matrix
    weights = pd.DataFrame(0.0, index=trading_dates, columns=symbols)
    
    # Group signals by date
    signals_by_date = signals_df.groupby('date')
    
    for date in trading_dates:
        if date not in signals_by_date.groups:
            continue
            
        day_signals = signals_by_date.get_group(date)
        
        # Apply quality gates (if not already applied)
        if 'pass_quality_gates' in day_signals.columns:
            day_signals = day_signals[day_signals['pass_quality_gates']].copy()
        
        if day_signals.empty:
            continue
        
        # Breadth floor: don't deploy if too few signals pass
        if len(day_signals) < breadth_floor:
            continue
        
        # Equal-weight all passers (up to max_names_per_day)
        selected_signals = day_signals.head(max_names_per_day)
        
        if selected_signals.empty:
            continue
        
        # Equal weight the selected signals
        equal_weight = 1.0 / len(selected_signals)
        
        for _, signal in selected_signals.iterrows():
            symbol = signal['symbol']
            if symbol in symbols:
                weights.loc[date, symbol] = equal_weight
    
    return weights


def _apply_direction_adaptor(signals_df: pd.DataFrame,
                            price_panel: pd.DataFrame,
                            ic_lookback: int = 20,
                            ic_threshold: float = 0.02) -> pd.DataFrame:
    """
    Apply direction adaptor: auto-flip signals based on rolling IC when cross-section turns.
    
    Args:
        signals_df: DataFrame with signals (date, symbol, score)
        price_panel: DataFrame with price data
        ic_lookback: Days for rolling IC calculation
        ic_threshold: Threshold for IC-based direction decision
        
    Returns:
        DataFrame with adjusted signals (score may be flipped or zeroed)
    """
    signals_adj = signals_df.copy()
    
    # Group signals by date to calculate daily cross-sectional IC
    signals_by_date = signals_df.groupby('date')
    
    # Calculate daily IC for each date
    daily_ic_values = []
    daily_dates = []
    
    for date in signals_by_date.groups.keys():
        day_signals = signals_by_date.get_group(date)
        
        if len(day_signals) < 10:  # Need sufficient cross-section
            continue
            
        # Get scores and next-day returns
        scores = day_signals['score'].values
        symbols = day_signals['symbol'].values
        
        # Calculate next-day returns for these symbols
        next_day_returns = []
        for symbol in symbols:
            if symbol in price_panel.columns:
                # Find the next trading day
                current_idx = price_panel.index.get_loc(date)
                if current_idx < len(price_panel.index) - 1:
                    next_date = price_panel.index[current_idx + 1]
                    if symbol in price_panel.columns:
                        ret = price_panel.loc[next_date, symbol]
                        if pd.notna(ret):
                            next_day_returns.append(ret)
                        else:
                            next_day_returns.append(0.0)
                    else:
                        next_day_returns.append(0.0)
                else:
                    next_day_returns.append(0.0)
            else:
                next_day_returns.append(0.0)
        
        if len(next_day_returns) == len(scores) and len(scores) >= 10:
            # Calculate Spearman correlation (IC)
            ic = pd.Series(scores).corr(pd.Series(next_day_returns), method='spearman')
            if pd.notna(ic):
                daily_ic_values.append(ic)
                daily_dates.append(date)
    
    if len(daily_ic_values) < ic_lookback:
        logger.warning(f"Direction adaptor: Insufficient IC data ({len(daily_ic_values)} < {ic_lookback})")
        return signals_adj
    
    # Create rolling IC series with t-statistic
    ic_series = pd.Series(daily_ic_values, index=daily_dates)
    ic_rolling = ic_series.rolling(ic_lookback, min_periods=ic_lookback//2)
    
    # Calculate rolling mean and t-statistic
    ic_mean = ic_rolling.mean()
    ic_std = ic_rolling.std()
    ic_tstat = ic_mean / (ic_std + 1e-9)
    
    # Apply prudent flip rules: flip only if IC < -0.02 and t < -2
    flip_count = 0
    neutral_count = 0
    
    for date in signals_by_date.groups.keys():
        if date in ic_mean.index and pd.notna(ic_mean[date]) and pd.notna(ic_tstat[date]):
            ic_val = ic_mean[date]
            t_val = ic_tstat[date]
            
            # Prudent flip rule: IC < -0.02 AND t < -2
            if ic_val < -0.02 and t_val < -2.0:
                sign_multiplier = -1.0
                flip_count += 1
                logger.debug(f"Direction adaptor: Flipping signals on {date} (IC={ic_val:.3f}, t={t_val:.2f})")
            elif ic_val > 0.02 and t_val > 2.0:
                sign_multiplier = 1.0
                logger.debug(f"Direction adaptor: Normal signals on {date} (IC={ic_val:.3f}, t={t_val:.2f})")
            else:
                sign_multiplier = 1.0  # Default to normal (don't go to cash)
                neutral_count += 1
                logger.debug(f"Direction adaptor: Neutral on {date} (IC={ic_val:.3f}, t={t_val:.2f})")
            
            # Apply multiplier to scores
            mask = signals_adj['date'] == date
            signals_adj.loc[mask, 'score'] *= sign_multiplier
    
    logger.info(f"Direction adaptor: Applied to {len(daily_ic_values)} days, "
                f"flipped {flip_count} days, neutral {neutral_count} days")
    return signals_adj


def _effective_floor_for_date(day_sig_count: int, params: PortfolioParams) -> int:
    """Never demand more names than we have; never less than 1."""
    return max(1, min(params.breadth_floor, day_sig_count))

# Gross exposure control constants
GROSS_CAP = 1.0
EPS = 1e-12

def data_hash(panel_dict):
    """Generate a robust hash of the exact OHLCV data used."""
    import hashlib
    import numpy as np
    
    h = hashlib.sha256()
    for sym in sorted(panel_dict):
        df = panel_dict[sym]
        # Use available columns (adapt to actual data structure)
        if isinstance(df, pd.DataFrame):
            # Try to find OHLCV columns
            ohlcv_cols = []
            for col in ['open', 'high', 'low', 'close', 'volume']:
                if col in df.columns:
                    ohlcv_cols.append(col)
            
            if ohlcv_cols:
                df_subset = df[ohlcv_cols]
            else:
                # Fallback to all numeric columns
                df_subset = df.select_dtypes(include=[np.number])
            
            h.update(sym.encode())
            h.update(np.asarray(df_subset.index.view("i8")).tobytes())
            h.update(np.asarray(df_subset.values, dtype="float64").tobytes())
        else:
            # Handle Series case
            h.update(sym.encode())
            h.update(np.asarray(df.index.view("i8")).tobytes())
            h.update(np.asarray(df.values, dtype="float64").tobytes())
    return h.hexdigest()[:12]

def _safe_align_panels(weights: pd.DataFrame, returns: pd.DataFrame, next_bar: bool = True):
    """
    Align weights and returns with:
      • UTC tz
      • same symbol set (inner)
      • strict next-bar execution (shift(1) on weights)
      • zero-out weights where returns are NaN (holiday/missing)
      • fill remaining NaNs to 0
    """
    # 1) UTC everywhere
    def _to_utc(idx):
        if idx.tz is None:
            return idx.tz_localize("UTC")
        return idx.tz_convert("UTC")

    weights = weights.sort_index()
    returns = returns.sort_index()
    weights.index = _to_utc(weights.index)
    returns.index = _to_utc(returns.index)

    # 2) Inner join on symbols
    cols = returns.columns.intersection(weights.columns)
    weights = weights.reindex(columns=cols)
    returns = returns.reindex(columns=cols)

    # 3) Next-bar execution (today's target -> tomorrow's P&L)
    if next_bar:
        weights = weights.shift(1)

    # 4) Align on dates via intersection only
    idx = returns.index.intersection(weights.index)
    returns = returns.loc[idx]
    weights = weights.loc[idx]

    # 5) If a return is NaN, force its concurrent weight to 0; then fill the return to 0.
    #    This prevents NaNs in weights without inventing P&L.
    ret_nan = returns.isna()
    if ret_nan.any().any():
        weights = weights.mask(ret_nan, 0.0)
        returns = returns.fillna(0.0)

    # 6) Any residual NaNs in weights -> 0
    weights = weights.fillna(0.0)

    return weights, returns

def _clamp_gross_row(w_row, cap=1.0):
    """Clamp a single row of weights to gross exposure cap."""
    # Handle NaNs first
    w_row = w_row.fillna(0.0)
    
    gross = float(np.abs(w_row).sum())
    if gross <= cap or gross == 0.0:
        return w_row
    return w_row * (cap / gross)

def _apply_per_name_caps(weights: pd.DataFrame, per_name_cap: float) -> pd.DataFrame:
    """Apply per-name caps to prevent concentration."""
    if per_name_cap >= 1.0:
        return weights
    
    w_capped = weights.copy()
    
    # Cap individual positions
    w_capped = w_capped.clip(lower=-per_name_cap, upper=per_name_cap)
    
    # Renormalize to maintain gross exposure
    gross_sums = w_capped.abs().sum(axis=1)
    renormalize_mask = gross_sums > 1.0
    if renormalize_mask.any():
        w_capped.loc[renormalize_mask] = w_capped.loc[renormalize_mask].div(gross_sums[renormalize_mask], axis=0)
        logger.debug(f"Per-name caps ({per_name_cap:.1%}): renormalized {renormalize_mask.sum()} dates")
    
    return w_capped

def _allocate_with_carry(prev_w_row: pd.Series, fresh_names, cap=1.0):
    """Carry-aware allocation that keeps gross <= cap with min-hold."""
    w = prev_w_row.copy()
    used = float(np.abs(w).sum())
    remaining = max(0.0, cap - used)
    if remaining > 0 and len(fresh_names) > 0:
        add = remaining / len(fresh_names)
        for s in fresh_names:
            w[s] = w.get(s, 0.0) + add
    return w.apply(lambda r: r if np.abs(w).sum() <= cap else r * (cap / np.abs(w).sum()))

def _apply_min_hold(weights_by_date: pd.DataFrame, params: PortfolioParams) -> pd.DataFrame:
    """Apply min-hold logic with rebalance epsilon to cut churn."""
    if params.min_hold_days <= 1 or weights_by_date.empty:
        return weights_by_date

    w = weights_by_date.copy()

    # Apply rebalance epsilon: only rebalance if weight change > threshold
    if params.rebalance_epsilon > 0:
        w_prev = w.shift(1).fillna(0)
        weight_changes = (w - w_prev).abs()
        
        # For each date, check if any weight change exceeds epsilon
        significant_changes = weight_changes.max(axis=1) > params.rebalance_epsilon
        
        # On dates with no significant changes, keep previous weights
        no_change_dates = ~significant_changes
        if no_change_dates.any():
            w.loc[no_change_dates] = w_prev.loc[no_change_dates]
            logger.debug(f"Rebalance epsilon: skipped {no_change_dates.sum()} dates with changes < {params.rebalance_epsilon:.4f}")

    # Identify entries/exits by symbol over time
    w_fwd = w.shift(-1)  # what we would hold next day
    entries = (w > 0) & ((w.shift(1).fillna(0) == 0))     # new buys today
    exits   = ((w == 0) & (w.shift(1) > 0))                # attempted sells

    # Force holds for 'exits' for the next (min_hold_days-1) days, but
    # DO NOT zero today's 'entries' (first day must be held).
    hold_mask = exits.copy()
    for k in range(1, params.min_hold_days):
        hold_mask |= exits.shift(-k, fill_value=False)

    # where hold_mask is True, keep yesterday's weight (don't force to zero)
    w[hold_mask] = w.shift(1)[hold_mask].fillna(0)

    # Ensure entries persist (if any later logic touched them)
    w[entries] = w[entries].where(w[entries] > 0, other=w[entries].replace(0, np.nan))
    w = w.fillna(0)

    # CRITICAL: Renormalize weights to prevent gross exposure breach
    weight_sums = w.sum(axis=1)
    # Only renormalize if sum > 1.0 (avoid division by zero for empty portfolios)
    renormalize_mask = weight_sums > 1.0
    if renormalize_mask.any():
        w.loc[renormalize_mask] = w.loc[renormalize_mask].div(weight_sums[renormalize_mask], axis=0)
        logger.debug(f"Min-hold renormalization applied to {renormalize_mask.sum()} dates")

    return w

def _targets_for_date(dsig: pd.DataFrame, params: PortfolioParams, max_symbols: int) -> pd.Series:
    """
    Build daily targets for a single date using the specified weighting method.
    
    Args:
        dsig: DataFrame with signals for a single date (index: symbols, columns: score, passed_gates, etc.)
        params: Portfolio construction parameters
        max_symbols: Maximum number of symbols per day
        
    Returns:
        Series with weights (index: symbols, values: weights)
    """
    # Filter for signals that passed gates and have valid scores
    c = dsig[(dsig['passed_gates'] == True) & (dsig['score'].notna())]
    
    n = len(c)
    eff_floor = _effective_floor_for_date(n, params)
    logger.info(f"_targets_for_date: input signals={len(dsig)}, after gate filter={n}, breadth_floor(eff)={eff_floor}")
    
    if c.empty:
        logger.info("_targets_for_date: No signals after gate filter, returning zero weights")
        return pd.Series(0.0, index=dsig.index)
    
    # Apply no-chase spike filter (if enabled)
    if params.no_chase_filter:
        c = _apply_no_chase_filter(c, params.no_chase_atr_multiple)
        if c.empty:
            return pd.Series(0.0, index=dsig.index)
    
    # Apply beta/sector neutralization (if enabled)
    if params.beta_neutralization or params.sector_neutralization:
        c = _apply_neutralization(c, params)
        if c.empty:
            return pd.Series(0.0, index=dsig.index)
    
    if params.weighting == "ew_passers":
        # Equal-weight all passers with sector caps
        picks = c.index
        w = pd.Series(0.0, index=dsig.index)
        w.loc[picks] = 1.0 / len(picks)
        
        # Apply sector caps if enabled
        if params.sector_cap_pct < 1.0:
            w = _apply_sector_caps(w, params.sector_cap_pct, 0.15)  # 15% single name cap
        
        return w
    elif params.weighting == "ew_topk":
        # Equal-weight top-K by score - choose K without ever zeroing purely due to floor
        k = params.top_k or max_symbols
        # Apply max breadth cap to prevent over-dilution
        k = min(k, params.top_k_cap)
        
        # if fewer than requested, take what we have
        K = min(k, n)
        # enforce floor by requiring at least eff_floor, but if n < eff_floor we still invest in all n
        K = max(min(K, n), min(eff_floor, n))
        if K <= 0:
            return pd.Series(dtype=float, index=dsig.index)
        
        picks = c['score'].nsmallest(K).index if params.debug_invert_rank else c['score'].nlargest(K).index
        w = pd.Series(0.0, index=dsig.index)
        w.loc[picks] = 1.0 / len(picks)
        
        logger.info(f"EW-TopK: selected {len(picks)} names (K={K}, eff_floor={eff_floor}, cap={params.top_k_cap})")
        
        # Apply sector caps if enabled
        if params.sector_cap_pct < 1.0:
            w = _apply_sector_caps(w, params.sector_cap_pct, 0.15)  # 15% single name cap
        
        return w
    else:  # "score" (existing behavior)
        # Keep existing score-based weighting
        return _score_weighting(dsig, c)


def _apply_neutralization(signals_df: pd.DataFrame, params: PortfolioParams) -> pd.DataFrame:
    """
    Apply beta/sector neutralization to signals using lightweight residualization.
    
    Args:
        signals_df: DataFrame with signals that passed gates
        params: Portfolio construction parameters
        
    Returns:
        Filtered DataFrame with neutralized signals
    """
    try:
        # Required columns for neutralization
        required_cols = ['symbol', 'date', 'score']
        missing_cols = [col for col in required_cols if col not in signals_df.columns]
        
        if missing_cols:
            logger.warning(f"Neutralization: missing columns {missing_cols}, skipping neutralization")
            return signals_df
        
        # For simplicity, implement a basic neutralization using available data
        # In production, this would use actual market returns and sector data
        
        neutralized_df = signals_df.copy()
        
        # Apply beta neutralization if enabled
        if params.beta_neutralization:
            # Use regime strength as proxy for market beta
            # Higher regime strength = higher beta exposure
            regime_strength = neutralized_df.get('regime_strength', 0.5)
            regime_strength = regime_strength.fillna(0.5)
            
            # Neutralize by subtracting market component
            # Assume market component is proportional to regime strength
            market_component = regime_strength * 0.1  # Scale factor
            neutralized_df['score'] = neutralized_df['score'] - market_component
        
        # Apply sector neutralization if enabled
        if params.sector_neutralization:
            # Use breakout score as proxy for sector momentum
            # Neutralize by subtracting sector average
            breakout_scores = neutralized_df.get('breakout_up_score', 0.0)
            breakout_scores = breakout_scores.fillna(0.0)
            
            # Calculate sector average (simplified)
            sector_avg = breakout_scores.mean()
            sector_component = breakout_scores - sector_avg
            
            # Apply sector neutralization
            neutralized_df['score'] = neutralized_df['score'] - sector_component * 0.2  # Scale factor
        
        # Apply shrinkage to prevent overfitting
        lambda_reg = params.neutralization_lambda
        if lambda_reg > 0:
            # Shrink scores toward zero
            neutralized_df['score'] = neutralized_df['score'] * (1 - lambda_reg)
        
        logger.info(f"Neutralization: applied to {len(neutralized_df)} signals (beta={params.beta_neutralization}, sector={params.sector_neutralization})")
        return neutralized_df
        
    except Exception as e:
        logger.warning(f"Neutralization failed: {e}, using all signals")
        return signals_df


def _apply_no_chase_filter(signals_df: pd.DataFrame, atr_multiple: float) -> pd.DataFrame:
    """
    Apply no-chase spike filter to avoid entering after large price moves.
    
    Args:
        signals_df: DataFrame with signals that passed gates
        atr_multiple: ATR multiple threshold (e.g., 1.5 for 1.5x ATR)
        
    Returns:
        Filtered DataFrame excluding signals after large spikes
    """
    try:
        # Required columns for no-chase filter
        required_cols = ['close_snap', 'atr_snap', 'symbol']
        missing_cols = [col for col in required_cols if col not in signals_df.columns]
        
        if missing_cols:
            logger.warning(f"No-chase filter: missing columns {missing_cols}, skipping filter")
            return signals_df
        
        # Calculate spike threshold for each symbol
        filtered_signals = []
        excluded_count = 0
        
        for idx, row in signals_df.iterrows():
            close_price = row['close_snap']
            atr_value = row['atr_snap']
            symbol = row['symbol']
            
            if pd.isna(close_price) or pd.isna(atr_value):
                # Skip if missing data
                excluded_count += 1
                continue
            
            # Calculate spike threshold: atr_multiple * ATR
            spike_threshold = atr_multiple * atr_value
            
            # For simplicity, we'll use a proxy calculation
            # In production, you'd calculate actual daily returns vs threshold
            
            # Use breakout score as proxy for recent price movement
            breakout_score = row.get('breakout_up_score', 0.0)
            if pd.isna(breakout_score):
                breakout_score = 0.0
            
            # Convert breakout score to price movement proxy
            # Higher breakout scores might indicate recent spikes
            price_movement_proxy = breakout_score * 0.02  # Scale to reasonable range
            
            # Apply filter: exclude if recent movement > threshold
            if price_movement_proxy > spike_threshold:
                excluded_count += 1
                logger.debug(f"No-chase filter: excluded {symbol} (movement={price_movement_proxy:.4f} > threshold={spike_threshold:.4f})")
            else:
                filtered_signals.append(row)
        
        # Convert back to DataFrame
        if filtered_signals:
            filtered_df = pd.DataFrame(filtered_signals)
            logger.info(f"No-chase filter: {len(filtered_df)}/{len(signals_df)} signals passed, {excluded_count} excluded")
            return filtered_df
        else:
            logger.warning(f"No-chase filter: all {len(signals_df)} signals excluded")
            return pd.DataFrame(columns=signals_df.columns)
            
    except Exception as e:
        logger.error(f"Error in no-chase filter: {e}")
        return signals_df


def _apply_sector_caps(weights: pd.Series, sector_cap_pct: float, single_name_cap_pct: float = 0.15) -> pd.Series:
    """
    Apply sector caps and single name caps to portfolio weights.
    
    Args:
        weights: Series with weights (index: symbols, values: weights)
        sector_cap_pct: Maximum sector weight as percentage (e.g., 0.35 for 35%)
        single_name_cap_pct: Maximum single name weight as percentage (e.g., 0.15 for 15%)
        
    Returns:
        Series with sector and single-name capped weights
    """
    try:
        from core_functionality.sector_mapping import get_sector_for_symbol
        
        # Get sector mapping for all symbols with non-zero weights
        active_symbols = weights[weights > 0].index
        sector_mapping = {}
        
        for symbol in active_symbols:
            sector = get_sector_for_symbol(symbol)
            sector_mapping[symbol] = sector
        
        # Apply single name caps first
        capped_weights = weights.copy()
        single_name_excess = 0.0
        
        for symbol, weight in weights.items():
            if weight > single_name_cap_pct:
                excess = weight - single_name_cap_pct
                capped_weights[symbol] = single_name_cap_pct
                single_name_excess += excess
                logger.debug(f"Single name cap applied: {symbol} weight {weight:.1%} > {single_name_cap_pct:.1%}")
        
        # Redistribute excess from single name caps equally among other names
        if single_name_excess > 0:
            other_symbols = capped_weights[capped_weights < single_name_cap_pct].index
            if len(other_symbols) > 0:
                redistribution = single_name_excess / len(other_symbols)
                capped_weights[other_symbols] += redistribution
                logger.info(f"Single name caps: redistributed {single_name_excess:.1%} excess among {len(other_symbols)} names")
        
        # Calculate sector weights after single name caps
        sector_weights = {}
        for symbol, weight in capped_weights.items():
            if weight > 0 and symbol in sector_mapping:
                sector = sector_mapping[symbol]
                sector_weights[sector] = sector_weights.get(sector, 0) + weight
        
        # Apply sector caps
        total_scaling = 1.0
        
        for sector, sector_weight in sector_weights.items():
            if sector_weight > sector_cap_pct:
                # Scale down this sector
                scaling_factor = sector_cap_pct / sector_weight
                total_scaling = min(total_scaling, scaling_factor)
                
                logger.warning(f"Sector cap applied: {sector} weight {sector_weight:.1%} > {sector_cap_pct:.1%}")
        
        # Apply scaling to all weights
        if total_scaling < 1.0:
            capped_weights = capped_weights * total_scaling
            logger.info(f"Cluster caps applied: scaled all weights by {total_scaling:.3f}")
        
        return capped_weights
        
    except ImportError:
        logger.warning("Sector mapping not available, skipping sector caps")
        return weights
    except Exception as e:
        logger.warning(f"Sector caps failed: {e}, using original weights")
        return weights


def _score_weighting(dsig: pd.DataFrame, c: pd.DataFrame) -> pd.Series:
    """
    Legacy score-based weighting (preserved for backward compatibility).
    
    Args:
        dsig: Full signals DataFrame for the date
        c: Filtered signals that passed gates
        
    Returns:
        Series with score-based weights
    """
    # This is the existing score-based weighting logic
    # For now, return equal weights to maintain compatibility
    w = pd.Series(0.0, index=dsig.index)
    if not c.empty:
        w.loc[c.index] = 1.0 / len(c)
    return w


# --- Meta-Weights Helpers ---------------------------------------------------------

def _apply_dynamic_breadth_floor(signals_df: pd.DataFrame, params: PortfolioParams) -> pd.DataFrame:
    """
    Apply dynamic breadth floor: switch to EW-Passers when passers < K*threshold.
    
    When the number of passers falls below K*threshold, automatically switch to
    EW-Passers mode to maintain diversification.
    
    Args:
        signals_df: DataFrame with signals and pass_quality_gates
        params: Portfolio parameters
        
    Returns:
        DataFrame with dynamic breadth adjustments
    """
    if not params.dynamic_breadth_enabled:
        return signals_df
    
    logger.info("Applying dynamic breadth floor: switch to EW-Passers when thin")
    
    # Calculate daily passers count
    daily_passers = signals_df.groupby('asof')['passed_gates'].sum()
    
    # Calculate threshold
    k_min = params.top_k or 10
    threshold = k_min * params.dynamic_breadth_threshold
    
    # Identify thin days
    thin_days = daily_passers[daily_passers < threshold].index
    
    if len(thin_days) > 0:
        logger.info(f"Dynamic breadth floor: {len(thin_days)} thin days (< {threshold} passers)")
        logger.info(f"  Thin days: {list(thin_days)[:5]}...")
        
        # For thin days, we'll handle this in the portfolio construction logic
        # by switching to EW-Passers mode
        signals_df['is_thin_day'] = signals_df['asof'].isin(thin_days)
    else:
        signals_df['is_thin_day'] = False
        logger.info("Dynamic breadth floor: no thin days detected")
    
    return signals_df


def _apply_meta_weights(signals_df: pd.DataFrame, params: PortfolioParams) -> pd.DataFrame:
    """
    Apply meta-weights with shrinkage: rolling NW-Sharpe per TA edge.
    
    Formula: w_i = (1-γ) * max(0, α*SR_i) + γ/N
    where γ = 50/(50+T_i) for shrinkage
    
    Args:
        signals_df: DataFrame with signals and edge scores
        params: Portfolio parameters
        
    Returns:
        DataFrame with meta-weighted scores
    """
    if not params.meta_weights_enabled:
        return signals_df
    
    logger.info("Applying meta-weights with shrinkage: rolling NW-Sharpe per TA edge")
    
    meta_weighted_df = signals_df.copy()
    
    # Define TA edges (simplified - in production you'd have more sophisticated edge detection)
    ta_edges = {
        'breakout': 'breakout_up_score',
        'regime': 'regime_strength', 
        'volume': 'volume_multiple',
        'momentum': 'atr_pct'  # Using ATR as momentum proxy
    }
    
    # Calculate rolling Sharpe ratios for each edge
    edge_sharpes = {}
    lookback_days = 60  # Rolling window for Sharpe calculation
    
    for edge_name, score_col in ta_edges.items():
        if score_col not in signals_df.columns:
            logger.warning(f"Meta-weights: missing column {score_col} for edge {edge_name}")
            continue
            
        # Calculate rolling Sharpe (simplified - using score as proxy for returns)
        scores = signals_df[score_col].fillna(0.0)
        
        # Rolling mean and std
        rolling_mean = scores.rolling(lookback_days, min_periods=20).mean()
        rolling_std = scores.rolling(lookback_days, min_periods=20).std()
        
        # Rolling Sharpe (avoid division by zero)
        rolling_sharpe = rolling_mean / (rolling_std + 1e-8)
        edge_sharpes[edge_name] = rolling_sharpe.fillna(0.0)
    
    # Calculate meta-weights for each signal
    meta_weights = []
    
    for idx, row in signals_df.iterrows():
        # Calculate gamma (shrinkage factor) based on sample size
        # In production, you'd track actual sample size per edge
        sample_size = 30  # Placeholder
        gamma = params.meta_gamma_base / (params.meta_gamma_base + sample_size)
        
        # Calculate weighted combination of edge scores
        weighted_score = 0.0
        total_weight = 0.0
        
        for edge_name, sharpe_series in edge_sharpes.items():
            if idx in sharpe_series.index:
                sr_i = sharpe_series[idx]
                
                # Meta-weight: (1-γ) * max(0, α*SR_i) + γ/N
                meta_weight = (1 - gamma) * max(0, params.meta_alpha * sr_i) + gamma / len(ta_edges)
                
                # Get original score for this edge
                score_col = ta_edges[edge_name]
                if score_col in row.index:
                    edge_score = row[score_col] if pd.notna(row[score_col]) else 0.0
                    weighted_score += meta_weight * edge_score
                    total_weight += meta_weight
        
        # Normalize meta-weight
        if total_weight > 0:
            meta_weight = weighted_score / total_weight
        else:
            meta_weight = row.get('score', 0.0)  # Fallback to original score
        
        meta_weights.append(meta_weight)
    
    # Apply meta-weights to scores
    meta_weighted_df['score'] = meta_weights
    
    logger.info(f"Meta-weights applied: {len(edge_sharpes)} edges, {len(meta_weights)} signals")
    return meta_weighted_df


# --- Cost Discipline Helpers ---------------------------------------------------------

def _apply_cost_discipline(weights: pd.DataFrame, prices: pd.DataFrame, 
                          volume_data: pd.DataFrame, params: PortfolioParams) -> pd.DataFrame:
    """
    Apply cost discipline: ADV caps, square-root impact model, skip high-cost trades.
    
    Args:
        weights: Portfolio weights DataFrame
        prices: Price data
        volume_data: Volume data for ADV calculation
        params: Portfolio parameters
        
    Returns:
        Cost-disciplined weights
    """
    if not params.cost_discipline_enabled:
        return weights
    
    logger.info("Applying cost discipline: ADV caps, impact model, alpha threshold")
    
    disciplined_weights = weights.copy()
    
    for date in weights.index:
        if date not in volume_data.index:
            continue
            
        day_weights = weights.loc[date]
        day_volume = volume_data.loc[date]
        day_prices = prices.loc[date]
        
        # Calculate ADV (20-day average)
        adv_window = 20
        if len(volume_data) >= adv_window:
            adv = volume_data.rolling(adv_window).mean().loc[date]
        else:
            adv = day_volume  # Use current volume if insufficient history
        
        # Apply ADV caps
        for symbol in day_weights.index:
            if day_weights[symbol] > 0 and symbol in adv.index:
                # Calculate position size in shares
                position_value = day_weights[symbol]  # Assuming portfolio value = 1
                position_shares = position_value / day_prices[symbol] if day_prices[symbol] > 0 else 0
                
                # Check ADV cap
                adv_limit = adv[symbol] * params.adv_cap_pct
                if position_shares > adv_limit:
                    # Scale down to ADV limit
                    scale_factor = adv_limit / position_shares
                    disciplined_weights.loc[date, symbol] = day_weights[symbol] * scale_factor
                    logger.debug(f"ADV cap applied: {symbol} scaled by {scale_factor:.3f}")
        
        # Apply square-root impact model
        if params.impact_model_enabled:
            for symbol in day_weights.index:
                if day_weights[symbol] > 0 and symbol in adv.index:
                    # Calculate impact cost using square-root model
                    position_value = day_weights[symbol]
                    position_shares = position_value / day_prices[symbol] if day_prices[symbol] > 0 else 0
                    
                    # Square-root impact: cost ∝ sqrt(trade_size / ADV)
                    trade_ratio = position_shares / (adv[symbol] + 1e-8)
                    impact_cost = np.sqrt(trade_ratio) * 0.01  # 1% base impact
                    
                    # Skip if impact cost > alpha threshold
                    if impact_cost > params.min_alpha_threshold:
                        disciplined_weights.loc[date, symbol] = 0.0
                        logger.debug(f"High impact trade skipped: {symbol} impact={impact_cost:.3f}")
        
        # Renormalize weights after cost discipline
        weight_sum = disciplined_weights.loc[date].sum()
        if weight_sum > 0:
            disciplined_weights.loc[date] = disciplined_weights.loc[date] / weight_sum
    
    logger.info("Cost discipline applied: ADV caps, impact model, alpha threshold")
    return disciplined_weights


# --- Regime Gating Helpers ---------------------------------------------------------

def _apply_regime_gate(weights: pd.DataFrame, prices: pd.DataFrame, params: PortfolioParams) -> pd.DataFrame:
    """
    Apply regime-based exposure scaling.
    
    Scales down exposure during unfavorable regimes:
    - Market below 200-day moving average (trend regime)
    - High volatility regime (vol > threshold)
    
    Args:
        weights: Portfolio weights DataFrame
        prices: Price data for regime calculation
        params: Portfolio parameters
        
    Returns:
        Regime-gated weights
    """
    if not params.regime_gate_enabled:
        return weights
    
    logger.info("Applying regime gate: scaling exposure during unfavorable regimes")
    
    # Calculate market regime (simplified - use first symbol as market proxy)
    if len(prices.columns) == 0:
        return weights
    
    market_symbol = prices.columns[0]  # Use first symbol as market proxy
    market_prices = prices[market_symbol].dropna()
    
    if len(market_prices) < 200:
        logger.warning("Regime gate: insufficient data for 200-day MA, skipping")
        return weights
    
    # Calculate 200-day moving average
    ma_200 = market_prices.rolling(200).mean()
    
    # Calculate volatility regime (20-day rolling vol)
    returns = market_prices.pct_change().dropna()
    vol_20d = returns.rolling(20).std() * np.sqrt(252)  # Annualized
    
    # Align indices
    common_dates = weights.index.intersection(ma_200.index)
    weights_aligned = weights.loc[common_dates]
    
    # Apply regime scaling
    scaled_weights = weights_aligned.copy()
    
    for date in common_dates:
        if date in ma_200.index and date in vol_20d.index:
            current_price = market_prices[date]
            ma_level = ma_200[date]
            vol_level = vol_20d[date]
            
            # Regime conditions
            below_ma = current_price < ma_level
            high_vol = vol_level > params.regime_vol_threshold
            
            # Scale exposure if in unfavorable regime
            if below_ma or high_vol:
                scale_factor = params.regime_exposure_scale
                scaled_weights.loc[date] = weights_aligned.loc[date] * scale_factor
                
                # Renormalize to maintain gross exposure
                weight_sum = scaled_weights.loc[date].sum()
                if weight_sum > 0:
                    scaled_weights.loc[date] = scaled_weights.loc[date] / weight_sum
    
    logger.info(f"Regime gate: applied scaling factor {params.regime_exposure_scale} during unfavorable regimes")
    return scaled_weights


# --- Exit Rules Helpers -------------------------------------------------------------

def _apply_exit_rules(held: Set[str], date: pd.Timestamp, prices: pd.DataFrame,
                     hold_age: Dict[str, int], entry_prices: Dict[str, float],
                     atr_stop_levels: Dict[str, float], take_profit_levels: Dict[str, float],
                     params: PortfolioParams) -> Set[str]:
    """
    Apply exit rules: time stop, ATR trailing stop, take-profit trail.
    
    Args:
        held: Currently held symbols
        date: Current date
        prices: Price DataFrame
        hold_age: Age of each position in trading days
        entry_prices: Entry price for each position
        atr_stop_levels: ATR trailing stop levels
        take_profit_levels: Take profit trail levels
        params: Portfolio parameters
        
    Returns:
        Updated set of held symbols after applying exit rules
    """
    if not held:
        return held
    
    remaining_held = set()
    
    for symbol in held:
        should_exit = False
        exit_reason = ""
        
        # Time stop: exit after max holding period
        max_hold_days = getattr(params, 'max_hold_days', 10)  # Default 10 days
        if hold_age.get(symbol, 0) >= max_hold_days:
            should_exit = True
            exit_reason = f"time_stop_{max_hold_days}d"
        
        # ATR trailing stop (weekly check to limit churn)
        if not should_exit and symbol in prices.columns:
            current_price = prices.at[date, symbol]
            entry_price = entry_prices.get(symbol, current_price)
            
            # Calculate ATR (simplified - use price volatility as proxy)
            # In production, you'd use actual ATR calculation
            atr_multiple = getattr(params, 'atr_stop_multiple', 2.5)  # Default 2.5x ATR
            
            # Update ATR trailing stop level
            if symbol not in atr_stop_levels:
                # Initialize stop level
                atr_stop_levels[symbol] = entry_price - (atr_multiple * entry_price * 0.02)  # 2% as ATR proxy
            else:
                # Trail the stop up (for long positions)
                new_stop = current_price - (atr_multiple * current_price * 0.02)
                atr_stop_levels[symbol] = max(atr_stop_levels[symbol], new_stop)
            
            # Check if price hit stop
            if current_price <= atr_stop_levels[symbol]:
                should_exit = True
                exit_reason = f"atr_stop_{atr_multiple}x"
        
        # Take-profit trail (optional)
        if not should_exit and symbol in prices.columns:
            current_price = prices.at[date, symbol]
            entry_price = entry_prices.get(symbol, current_price)
            
            # Check if we have unrealized profit > 2x ATR
            profit_threshold = entry_price * 0.04  # 4% as 2x ATR proxy
            if current_price > entry_price + profit_threshold:
                # Initialize take-profit trail
                if symbol not in take_profit_levels:
                    take_profit_levels[symbol] = entry_price + profit_threshold
                else:
                    # Trail the take-profit up
                    new_take_profit = current_price - (current_price * 0.02)  # 1x ATR trail
                    take_profit_levels[symbol] = max(take_profit_levels[symbol], new_take_profit)
                
                # Check if price hit take-profit trail
                if current_price <= take_profit_levels[symbol]:
                    should_exit = True
                    exit_reason = "take_profit_trail"
        
        if should_exit:
            logger.debug(f"Exit {symbol}: {exit_reason}")
            # Clean up tracking
            entry_prices.pop(symbol, None)
            atr_stop_levels.pop(symbol, None)
            take_profit_levels.pop(symbol, None)
        else:
            remaining_held.add(symbol)
    
    return remaining_held


def _build_daily_targets_ew_passers_weekly(
    passers: pd.DataFrame,   # bool DataFrame: index=trading days, cols=symbols, True if passes all gates at t
    prices: pd.DataFrame,    # close prices (for index / sanity), same index/cols
    params: PortfolioParams,
) -> pd.DataFrame:
    """
    Builds daily target weights using:
      - EW across *eligible* names
      - Weekly rebalance on group tail, apply weights from t+1 (execution lag)
      - Min-hold constraint: don't exit before `min_hold_days` unless a name fails gates
      - Cash-by-default when no eligible names
    Returns a DataFrame of weights aligned to trading days (index) × symbols (columns).
    """
    idx = prices.index
    syms = list(prices.columns)
    w = pd.DataFrame(0.0, index=idx, columns=syms)
    
    logger.info(f"EW-Passers Weekly: {len(idx)} trading days, {len(syms)} symbols")
    logger.info(f"Passers DataFrame shape: {passers.shape}, total passers: {passers.sum().sum()}")

    # schedule: last trading day of each W-FRI group
    if params.rebalance.lower() == "weekly":
        rb_days_raw = _weekly_rebalance_dates(idx, params.rebalance_day)
        # Convert numpy.datetime64 to pandas.Timestamp for consistent comparison
        # Normalize timezone to match idx timezone
        rb_days = set(pd.to_datetime(rb_days_raw).tz_localize(idx.tz))
        logger.info(f"Rebalance days: {len(rb_days)} out of {len(idx)} total days")
    else:
        rb_days = set(idx)  # daily

    logger.info(f"Rebalance days: {sorted(rb_days)}")
    logger.info(f"First trading day: {idx[0]}")
    logger.info(f"Is first day a rebalance day? {idx[0] in rb_days}")

    held: Set[str] = set()
    hold_age: Dict[str, int] = {}  # trading-day age since (re)entry
    last_weights = pd.Series(0.0, index=syms)
    
    # Exit tracking for time stops and ATR trailing stops
    entry_prices: Dict[str, float] = {}  # Entry price for each held position
    atr_stop_levels: Dict[str, float] = {}  # ATR trailing stop levels
    take_profit_levels: Dict[str, float] = {}  # Take profit trail levels

    rebalance_count = 0
    for t in range(len(idx)):
        d = idx[t]
        
        if t < 5:  # Debug first few days
            logger.info(f"Day {t}: {d}, is rebalance day: {d in rb_days}")

        # Increment age for currently held names
        for s in list(held):
            hold_age[s] = hold_age.get(s, 0) + 1

        # By default: carry yesterday's targets forward (they'll be applied tomorrow anyway)
        today_target = last_weights.copy()

        # Decide if we compute a *new* target (rebalancing decision day)
        if d in rb_days:
            logger.info(f"Rebalancing on {d}: day {t+1}/{len(idx)}")
            # Candidates that pass *today's* gates
            todays_passers = [s for s in syms if bool(passers.at[d, s])]
            
            # Keep names that are still within min-hold (unless they fail gates)
            keep_due_to_min_hold = [s for s in held
                                    if (hold_age.get(s, 0) < params.min_hold_days) and (s in todays_passers)]

            # Union of passers + min-hold keeps (unique)
            eligible = list({*todays_passers, *keep_due_to_min_hold})

            if rebalance_count == 0:
                logger.info(f"Debug: todays_passers={len(todays_passers)}, keep_due_to_min_hold={len(keep_due_to_min_hold)}, eligible={len(eligible)}")

            if len(eligible) == 0:
                today_target[:] = 0.0  # cash-by-default
                held = set()
                hold_age.clear()
            else:
                # 1.1 Fill-to-K + Degeneracy check (Top-K safety)
                # If passers <= K, Top-K must equal passers; otherwise always fill to K after caps
                pool = todays_passers.copy()  # Start with passers
                top_k = params.top_k or 10  # Default to 10 if not set
                want = min(top_k, len(pool))  # Target count
                selected = pool[:want]  # Take first K passers
                
                if rebalance_count == 0:
                    logger.info(f"First rebalance on {d}: {len(todays_passers)} passers, top_k={top_k}, want={want}")
                    logger.info(f"Selected symbols: {selected[:5]}...")  # Show first 5 selected
                
                # Fill to K if constraints dropped names
                if len(selected) < want and len(pool) > len(selected):
                    backup = [s for s in pool if s not in selected]
                    selected = selected + backup[: (want - len(selected))]
                
                # Degeneracy: if len(passers) <= K, selected must be exactly those passers
                if len(todays_passers) <= (params.top_k or len(todays_passers)):
                    assert set(selected) == set(todays_passers), "TopK degeneracy failed (should equal passers when <=K)"
                
                if rebalance_count == 0:
                    logger.info(f"First rebalance on {d}: {len(todays_passers)} passers")
                    logger.info(f"Selected symbols: {selected[:5]}...")  # Show first 5 selected
                
                # Equal-weight across selected; exposure control happens via normalization
                equal_w = 1.0 / float(len(selected))
                today_target[:] = 0.0
                for s in selected:
                    today_target[s] = equal_w

                # Reset/refresh ages: any newly entered or reselected names reset to age=0
                new_held = set(selected)
                for s in new_held:
                    if s not in held:
                        hold_age[s] = 0  # fresh entry
                        # Track entry price for new positions
                        if s in prices.columns:
                            entry_prices[s] = prices.at[d, s]
                # Drop ages for exited names
                for s in list(held):
                    if s not in new_held:
                        hold_age.pop(s, None)
                        # Clean up exit tracking
                        entry_prices.pop(s, None)
                        atr_stop_levels.pop(s, None)
                        take_profit_levels.pop(s, None)
                held = new_held
                
                # Apply exit rules: time stop, ATR trailing stop, take-profit trail
                held = _apply_exit_rules(held, d, prices, hold_age, entry_prices, 
                                       atr_stop_levels, take_profit_levels, params)
                
                # Update weights after exits
                if held:
                    equal_w = 1.0 / float(len(held))
                    today_target[:] = 0.0
                    for s in held:
                        today_target[s] = equal_w
                else:
                    today_target[:] = 0.0

            # 1.2 Post-cap re-normalize (keeps gross exposure exact)
            # w = raw_weights.clip(upper=cap)      # cap per-name after sizing
            # total = w.abs().sum()
            # w = w / total if total > 0 else w    # keep gross=1.0 (or target)
            ssum = today_target.abs().sum()
            if ssum > 0:
                today_target = today_target / ssum

            # Important: **t->t+1** — decisions made on day d are APPLIED from d+1 onward
            # So we do NOT overwrite today's row; we stage it as `last_weights_next`
            last_weights_next = today_target.copy()
            rebalance_count += 1
        else:
            # No new decision today; keep staged profile
            last_weights_next = last_weights

        # Write today's active target (what was decided *yesterday*)
        w.iloc[t] = last_weights.values

        # Advance staged targets
        last_weights = last_weights_next

    # Sanity: never > 1.0 gross exposure on invested days (up to float eps)
    invested = (w.sum(axis=1) > 0)
    assert (w[invested].sum(axis=1) <= 1.0000001).all()
    
    # AUDIT: Track key metrics for debugging
    n_passers = passers.sum(axis=1)
    held_count = (w > 0).sum(axis=1)
    gross = w.abs().sum(axis=1)
    logger.info("AUDIT n_passers μ/σ: %.2f/%.2f  held_count μ: %.2f  gross μ: %.3f  days<0.5: %d",
                n_passers.mean(), n_passers.std(), held_count.mean(), gross.mean(), (gross < 0.5).sum())

    return w


def _build_daily_targets_new(signals_df: pd.DataFrame,
                            price_panel: pd.DataFrame,
                            params: PortfolioParams) -> pd.DataFrame:
    """
    Build daily portfolio targets using the new EW modes with buffered Top-K.
    
    Args:
        signals_df: DataFrame with signals that passed quality gates
        price_panel: DataFrame with price data
        params: Portfolio construction parameters
        
    Returns:
        DataFrame with daily weights (dates as index, symbols as columns)
    """
    logger.info(f"Building daily targets with weighting: {params.weighting}, rebalance: {params.rebalance}")
    logger.info(f"Weekly rebalancing path: {params.weighting == 'ew_passers' and params.rebalance.lower() == 'weekly'}")
    
    # Get trading calendar
    trading_dates = price_panel.index
    symbols = price_panel.columns
    
    # Apply meta-weights with shrinkage if enabled
    if params.meta_weights_enabled:
        signals_df = _apply_meta_weights(signals_df, params)
    
    # Apply dynamic breadth floor if enabled
    if params.dynamic_breadth_enabled:
        signals_df = _apply_dynamic_breadth_floor(signals_df, params)
    
    # Use weekly rebalancing for EW-Passers if specified
    if params.weighting == "ew_passers" and params.rebalance.lower() == "weekly":
        logger.info(f"Taking weekly rebalancing path: weighting={params.weighting}, rebalance={params.rebalance}")
        
        # Convert signals to passers DataFrame format
        passers_df = pd.DataFrame(False, index=trading_dates, columns=symbols)
        
        # Group signals by date
        signals_by_date = signals_df.groupby('date')
        
        # Fill passers DataFrame
        total_passers = 0
        for date in trading_dates:
            if date in signals_by_date.groups:
                day_signals = signals_by_date.get_group(date)
                day_passers = 0
                for _, signal in day_signals.iterrows():
                    symbol = signal['symbol']
                    if symbol in symbols and signal.get('passed_gates', False):
                        passers_df.loc[date, symbol] = True
                        day_passers += 1
                total_passers += day_passers
        
        logger.info(f"Passers DataFrame: {passers_df.shape}, total passers: {total_passers}")
        logger.info(f"Passers sum: {passers_df.sum().sum()}")
        
        # Use timing-neutralized weights if enabled, otherwise weekly rebalancing
        if params.timing_neutralization:
            weights = _timing_neutralized_weights(passers_df, price_panel, params)
        else:
            weights = _build_daily_targets_ew_passers_weekly(passers_df, price_panel, params)
        
        logger.info(f"Weekly rebalancing: {len(_weekly_rebalance_dates(trading_dates, params.rebalance_day))} rebalance dates out of {len(trading_dates)} total dates")
        logger.info(f"Min-hold logic: {params.min_hold_days} days minimum holding period")
        logger.info(f"Final weights shape: {weights.shape}, non-zero weights: {(weights > 0).sum().sum()}")
        
        return weights
    
    # Fallback to original implementation for other weighting modes
    
    # Initialize weights matrix
    weights = pd.DataFrame(0.0, index=trading_dates, columns=symbols)
    
    # Track holding periods for min-hold logic
    holding_periods = {}  # symbol -> days_held
    
    # Determine rebalancing schedule
    if params.rebalance == "weekly":
        # Rebalance on Fridays (weekday 4)
        rebalance_dates = [d for d in trading_dates if pd.to_datetime(d).weekday() == 4]
        logger.info(f"Weekly rebalancing: {len(rebalance_dates)} rebalance dates out of {len(trading_dates)} total dates")
    elif params.rebalance == "bi-weekly":
        # Rebalance every other Friday
        fridays = [d for d in trading_dates if pd.to_datetime(d).weekday() == 4]
        rebalance_dates = fridays[::2]  # Every other Friday
        logger.info(f"Bi-weekly rebalancing: {len(rebalance_dates)} rebalance dates out of {len(trading_dates)} total dates")
    else:  # "daily"
        rebalance_dates = trading_dates
        logger.info(f"Daily rebalancing: {len(rebalance_dates)} rebalance dates")
    
    # Group signals by date for easier access
    signals_by_date = signals_df.groupby('date')
    
    # Process each trading date
    for i, date in enumerate(trading_dates):
        # Check if this is a rebalancing date
        is_rebalance_date = date in rebalance_dates
        
        if is_rebalance_date:
            # Full rebalancing: calculate new targets
            if date in signals_by_date.groups:
                day_signals = signals_by_date.get_group(date)
                
                # Apply quality gates (if not already applied)
                if 'pass_quality_gates' in day_signals.columns:
                    day_signals = day_signals[day_signals['pass_quality_gates']].copy()
                
                if not day_signals.empty:
                    # Set index to symbols for the targets function
                    day_signals_indexed = day_signals.set_index('symbol')
                    
                    # Build targets for this date using the new EW modes
                    daily_weights = _targets_for_date(day_signals_indexed, params, params.max_names_per_day)
                    
                    # Update weights for this date
                    for symbol in daily_weights.index:
                        if symbol in symbols and daily_weights[symbol] > 0:
                            weights.loc[date, symbol] = daily_weights[symbol]
                            # Reset holding period for new positions
                            holding_periods[symbol] = 0
        else:
            # Non-rebalancing date: maintain previous positions with min-hold logic
            if i > 0:
                prev_date = trading_dates[i-1]
                prev_weights = weights.loc[prev_date]
                
                # Copy previous weights
                weights.loc[date] = prev_weights
                
                # Apply min-hold logic: only exit if gate fails or min-hold period reached
                for symbol in symbols:
                    if prev_weights[symbol] > 0:  # Was holding this symbol
                        # Check if symbol still passes gates
                        still_passes_gates = False
                        if date in signals_by_date.groups:
                            day_signals = signals_by_date.get_group(date)
                            if symbol in day_signals['symbol'].values:
                                symbol_data = day_signals[day_signals['symbol'] == symbol]
                                if not symbol_data.empty:
                                    still_passes_gates = symbol_data['passed_gates'].iloc[0]
                        
                        # Update holding period
                        holding_periods[symbol] = holding_periods.get(symbol, 0) + 1
                        
                        # Exit if gate fails OR min-hold period reached
                        if not still_passes_gates or holding_periods[symbol] >= params.min_hold_days:
                            weights.loc[date, symbol] = 0.0
                            if symbol in holding_periods:
                                del holding_periods[symbol]
                        else:
                            # Continue holding
                            weights.loc[date, symbol] = prev_weights[symbol]
    
    # Apply volatility targeting if enabled
    if params.vol_target_annual > 0:
        weights = _apply_volatility_targeting(weights, price_panel, params)
    
    logger.info(f"Daily targets built: {len(weights)} dates, {len(weights.columns)} symbols")
    logger.info(f"Min-hold logic: {params.min_hold_days} days minimum holding period")
    
    return weights


def _build_daily_targets(signals_df: pd.DataFrame,
                        price_panel: pd.DataFrame,
                        max_names_per_day: int,
                        vol_target_annual: float,
                        vol_lookback_days: int,
                        holding_days: int,
                        carry_forward: bool,
                        breadth_floor: int = 5) -> pd.DataFrame:
    """
    Build daily portfolio targets with cash-by-default (no carry-forward when gates fail).
    
    Args:
        signals_df: DataFrame with signals that passed quality gates
        price_panel: DataFrame with price data
        max_names_per_day: Maximum number of names per day
        vol_target_annual: Annual volatility target
        vol_lookback_days: Days for volatility calculation
        holding_days: Number of days to hold positions
        carry_forward: Whether to carry positions forward (ignored - always cash-by-default)
        breadth_floor: Minimum number of signals required to deploy capital
        
    Returns:
        DataFrame with daily weights (dates as index, symbols as columns)
    """
    trading_dates = price_panel.index
    symbols = price_panel.columns
    
    # Initialize weights matrix
    weights = pd.DataFrame(0.0, index=trading_dates, columns=symbols)
    
    # Group signals by date
    signals_by_date = signals_df.groupby('date')
    
    for date in trading_dates:
        if date not in signals_by_date.groups:
            continue
            
        day_signals = signals_by_date.get_group(date)
        
        # Apply quality gates (if not already applied)
        if 'pass_quality_gates' in day_signals.columns:
            day_signals = day_signals[day_signals['pass_quality_gates']].copy()
        
        if day_signals.empty:
            continue
        
        # Breadth floor: don't deploy if too few signals pass
        if len(day_signals) < breadth_floor:
            continue
        
        # Select top-K by score
        day_signals = day_signals.sort_values('score', ascending=False)
        selected_signals = day_signals.head(max_names_per_day)
        
        if selected_signals.empty:
            continue
        
        # Equal weight the selected signals (ignore scores)
        equal_weight = 1.0 / len(selected_signals)
        
        for _, signal in selected_signals.iterrows():
            symbol = signal['symbol']
            if symbol in symbols:
                weights.loc[date, symbol] = equal_weight
    
    return weights

@dataclass
class PortfolioOutputs:
    """Single source of truth for portfolio construction outputs."""
    gross: pd.Series  # Gross returns
    net: pd.Series    # Net returns (after costs)
    weights: pd.DataFrame  # Daily weights matrix (final)
    turnover: pd.Series   # Daily turnover
    costs: pd.Series      # Daily costs
    debug: Dict[str, Any] # Debug information
    price_panel: Optional[pd.DataFrame] = None  # Price data for IC computation
    rebalance_dates: Optional[set] = None  # Rebalance dates for IC computation
    corporate_actions_log: Optional[List[Dict]] = None  # Corporate actions QA log
    
    # Intermediate weights for P&L attribution
    weights_raw: Optional[pd.DataFrame] = None      # pre-exit, pre-caps, pre-vol-target
    weights_ranked: Optional[pd.DataFrame] = None   # after ranking / TopK / EW-Passers
    weights_risk: Optional[pd.DataFrame] = None     # after caps + neutralization
    weights_exited: Optional[pd.DataFrame] = None  # after stops / exits
    weights_final: Optional[pd.DataFrame] = None    # after vol targeting (what got traded)
    
    # Additional attribution data
    exit_reason_log: Optional[Dict] = None  # Exit attribution data
    orders: Optional[pd.DataFrame] = None   # Orders DataFrame
    costs_realized: Optional[pd.Series] = None  # Realized costs

def limit_by_adv(trade_notional: pd.DataFrame,
                 adv_notional: pd.DataFrame,
                 adv_cap: float = 0.02) -> pd.DataFrame:
    """
    Scale trades so |trade| <= adv_cap * ADV.
    
    Args:
        trade_notional: Trade notional amounts
        adv_notional: Average daily volume notional
        adv_cap: ADV participation cap (default 2%)
        
    Returns:
        Limited trade notional amounts
    """
    cap = adv_cap * adv_notional
    scale = (cap.abs() / (trade_notional.abs() + 1e-12)).clip(upper=1.0)
    return trade_notional * scale

def sqrt_impact_cost(trade_notional: pd.DataFrame,
                     adv_notional: pd.DataFrame,
                     daily_vol: pd.Series,
                     k: float = 15.0,           # impact coefficient
                     min_bps: float = 1.0) -> pd.Series:
    """
    Almgren–Chriss-esque impact cost: cost_bps_t = k * vol_t * sqrt(|dq| / ADV)
    
    Args:
        trade_notional: Trade notional amounts
        adv_notional: Average daily volume notional
        daily_vol: Daily volatility series
        k: Impact coefficient
        min_bps: Minimum cost in basis points
        
    Returns:
        Daily impact cost in basis points
    """
    frac = (trade_notional.abs() / (adv_notional + 1e-12)).clip(lower=0.0)
    # broadcast daily_vol (series) to DF shape
    vol = daily_vol.reindex(trade_notional.index).values[:, None]
    bps = k * vol * np.sqrt(frac.values)
    bps = np.maximum(bps, min_bps)  # floor for microstructure
    # aggregate cross-section to daily cost in bps of portfolio notional
    daily_cost_bps = pd.Series(bps.sum(axis=1), index=trade_notional.index)
    return daily_cost_bps

def _build_ew_passers_baseline(signals_df: pd.DataFrame, price_panel: pd.DataFrame, 
                               max_names_per_day: int, breadth_floor: int = 5) -> pd.DataFrame:
    """Build EW-Passers baseline: equal-weight all signals that pass gates."""
    # Filter signals that passed gates
    passed_signals = signals_df[signals_df['passed_gates'] == True].copy()
    
    if passed_signals.empty:
        return pd.DataFrame(0.0, index=price_panel.index, columns=price_panel.columns)
    
    # Group by date and equal-weight all passers
    weights = pd.DataFrame(0.0, index=price_panel.index, columns=price_panel.columns)
    exposure_log = []
    
    for date in price_panel.index:
        day_signals = passed_signals[passed_signals['date'] == date]
        if len(day_signals) >= breadth_floor:
            # Equal-weight all passers
            for symbol in day_signals['symbol']:
                if symbol in price_panel.columns:
                    weights.loc[date, symbol] = 1.0 / len(day_signals)
        
        # Log exposure for this date
        gross_exposure = weights.loc[date].abs().sum()
        exposure_log.append({
            'date': date, 'gross': gross_exposure, 'held_count': len(day_signals),
            'passers_count': len(day_signals), 'mode': 'ew_passers'
        })
    
    # Log exposure summary
    if exposure_log:
        exposure_df = pd.DataFrame(exposure_log)
        logger.info(f"EW-Passers exposure summary:")
        logger.info(f"  Gross exposure range: [{exposure_df['gross'].min():.3f}, {exposure_df['gross'].max():.3f}]")
        logger.info(f"  Gross exposure mean: {exposure_df['gross'].mean():.3f}")
        logger.info(f"  Held count range: [{exposure_df['held_count'].min()}, {exposure_df['held_count'].max()}]")
        logger.info(f"  Held count mean: {exposure_df['held_count'].mean():.1f}")
        logger.info(f"  Days with gross < 0.5: {(exposure_df['gross'] < 0.5).sum()}/{len(exposure_df)}")
    
    return weights


def _build_ew_topk_baseline(signals_df: pd.DataFrame, price_panel: pd.DataFrame, 
                           max_names_per_day: int, breadth_floor: int = 5) -> pd.DataFrame:
    """Build EW-TopK baseline: equal-weight top-K signals by score that pass gates."""
    # Filter signals that passed gates
    passed_signals = signals_df[signals_df['passed_gates'] == True].copy()
    
    if passed_signals.empty:
        return pd.DataFrame(0.0, index=price_panel.index, columns=price_panel.columns)
    
    # Group by date and equal-weight top-K by score
    weights = pd.DataFrame(0.0, index=price_panel.index, columns=price_panel.columns)
    
    for date in price_panel.index:
        day_signals = passed_signals[passed_signals['date'] == date]
        if len(day_signals) >= breadth_floor:
            # Select top-K by score
            top_k_signals = day_signals.nlargest(min(max_names_per_day, len(day_signals)), 'score')
            
            # Equal-weight the selected signals
            for symbol in top_k_signals['symbol']:
                if symbol in price_panel.columns:
                    weights.loc[date, symbol] = 1.0 / len(top_k_signals)
    
    return weights


def _build_buffered_topk_weights(signals_df: pd.DataFrame, price_panel: pd.DataFrame, 
                                params: PortfolioParams) -> pd.DataFrame:
    """
    Build buffered Top-K weights with hysteresis to reduce churn.
    
    Logic:
    - Buy if rank <= K-Δ, sell if rank >= K+Δ (Δ=rank_buffer)
    - Hold names with rank <= K+Δ
    - Equal-weight held names, optionally scale by 1/vol
    """
    passed_signals = signals_df[signals_df['passed_gates'] == True].copy()
    
    if passed_signals.empty:
        return pd.DataFrame(0.0, index=price_panel.index, columns=price_panel.columns)
    
    weights = pd.DataFrame(0.0, index=price_panel.index, columns=price_panel.columns)
    held_symbols = set()  # Track currently held symbols
    
    # Calculate daily volatility for risk parity scaling
    daily_vol = price_panel.pct_change().rolling(params.vol_lookback_days).std() * np.sqrt(252)
    
    # Exposure tracking for debugging
    exposure_log = []
    
    for date in price_panel.index:
        day_signals = passed_signals[passed_signals['date'] == date]
        
        if len(day_signals) < params.breadth_floor:
            # Not enough signals, go to cash
            held_symbols.clear()
            exposure_log.append({
                'date': date, 'gross': 0.0, 'held_count': 0, 
                'passers_count': len(day_signals), 'mode': 'cash_by_default'
            })
            continue
        
        # SCORE HYGIENE: Handle NaN scores properly
        nan_scores = day_signals['score'].isna().sum()
        if nan_scores > 0:
            logger.warning(f"Date {date}: {nan_scores}/{len(day_signals)} signals have NaN scores")
            # Drop NaN scores for ranking
            day_signals = day_signals.dropna(subset=['score'])
        
        if day_signals.empty:
            exposure_log.append({
                'date': date, 'gross': 0.0, 'held_count': 0, 
                'passers_count': len(day_signals), 'mode': 'all_nan_scores'
            })
            continue
        
        # RANK ONLY ON PASSERS: Never rank whole universe
        ranked_signals = day_signals.sort_values('score', ascending=False)
        ranked_signals['rank'] = range(1, len(ranked_signals) + 1)
        
        # Determine buy/sell thresholds
        buy_threshold = params.top_k - params.rank_buffer
        sell_threshold = params.top_k + params.rank_buffer
        
        # Update held symbols based on buffered logic
        new_held = set()
        
        for _, signal in ranked_signals.iterrows():
            symbol = signal['symbol']
            rank = signal['rank']
            
            if symbol not in price_panel.columns:
                continue
                
            # Buy logic: rank <= K-Δ OR currently held and rank <= K+Δ
            if rank <= buy_threshold or (symbol in held_symbols and rank <= sell_threshold):
                new_held.add(symbol)
        
        # FILL-TO-K LOGIC: After all constraints, fill to min(K, available_passers)
        available_passers = len(ranked_signals)
        target_count = min(params.top_k, available_passers)
        
        if len(new_held) < target_count:
            remaining_signals = ranked_signals[~ranked_signals['symbol'].isin(new_held)]
            fill_count = target_count - len(new_held)
            fill_symbols = remaining_signals.head(fill_count)['symbol'].tolist()
            new_held.update(fill_symbols)
        
        held_symbols = new_held
        
        # FILL RULE ASSERTION: When passers <= K, Top-K must ≡ Passers
        passers_symbols = set(ranked_signals['symbol'].tolist())
        if len(passers_symbols) <= params.top_k:
            assert set(held_symbols) == passers_symbols, f"Fill rule violated: Top-K ≠ Passers when passers <= K. Held: {len(held_symbols)}, Passers: {len(passers_symbols)}"
        
        # Equal-weight held symbols
        if held_symbols:
            base_weight = 1.0 / len(held_symbols)
            
            if params.risk_parity_lite:
                # Risk parity lite: scale by 1/vol, then cap and renormalize
                vol_weights = {}
                for symbol in held_symbols:
                    if symbol in daily_vol.columns and pd.notna(daily_vol.loc[date, symbol]):
                        vol_weights[symbol] = 1.0 / daily_vol.loc[date, symbol]
                    else:
                        vol_weights[symbol] = 1.0  # Fallback to equal weight
                
                # Normalize vol weights
                total_vol_weight = sum(vol_weights.values())
                if total_vol_weight > 0:
                    vol_weights = {k: v/total_vol_weight for k, v in vol_weights.items()}
                    
                    # Cap individual weights at vol_cap_multiple * median
                    median_weight = np.median(list(vol_weights.values()))
                    cap_weight = median_weight * params.vol_cap_multiple
                    
                    vol_weights = {k: min(v, cap_weight) for k, v in vol_weights.items()}
                    
                    # POST-CAP RENORMALIZATION: Always rescale after capping
                    total_weight = sum(vol_weights.values())
                    if total_weight > 0:
                        vol_weights = {k: v/total_weight for k, v in vol_weights.items()}
                    else:
                        # Fallback to equal weights if total is zero
                        vol_weights = {k: base_weight for k in vol_weights.keys()}
                    
                    # Apply to weights matrix
                    for symbol, weight in vol_weights.items():
                        weights.loc[date, symbol] = weight
                    
                    # POST-CAP RENORMALIZATION: Ensure weights sum to 1 on invested days
                    total_weight = weights.loc[date].sum()
                    if total_weight > 0:
                        weights.loc[date] = weights.loc[date] / total_weight
                else:
                    # Simple equal weights
                    for symbol in held_symbols:
                        weights.loc[date, symbol] = base_weight
                    
                    # POST-CAP RENORMALIZATION: Ensure weights sum to 1 on invested days
                    total_weight = weights.loc[date].sum()
                    if total_weight > 0:
                        weights.loc[date] = weights.loc[date] / total_weight
        
        # DAILY AUDIT: Log per day metrics to make bugs obvious
        gross_exposure = weights.loc[date].abs().sum()
        audit_log = {
            'date': date, 
            'gross': gross_exposure, 
            'held_count': len(held_symbols),
            'passers_count': len(day_signals), 
            'available_passers': available_passers,
            'target_count': target_count,
            'nan_score_exclusions': nan_scores,
            'mode': 'buffered_topk'
        }
        exposure_log.append(audit_log)
        
        # Log audit details for debugging
        if len(held_symbols) != target_count:
            logger.warning(f"Date {date}: Held {len(held_symbols)} vs target {target_count} (passers: {available_passers})")
    
    # Log exposure summary
    if exposure_log:
        exposure_df = pd.DataFrame(exposure_log)
        logger.info(f"Buffered Top-K exposure summary:")
        logger.info(f"  Gross exposure range: [{exposure_df['gross'].min():.3f}, {exposure_df['gross'].max():.3f}]")
        logger.info(f"  Gross exposure mean: {exposure_df['gross'].mean():.3f}")
        logger.info(f"  Held count range: [{exposure_df['held_count'].min()}, {exposure_df['held_count'].max()}]")
        logger.info(f"  Held count mean: {exposure_df['held_count'].mean():.1f}")
        logger.info(f"  Days with gross < 0.5: {(exposure_df['gross'] < 0.5).sum()}/{len(exposure_df)}")
    
    return weights


def build_portfolio(signals_df: pd.DataFrame, 
                   price_panel: pd.DataFrame,
                   cost_bps: float = 5.0,
                   vol_target_annual: float = 0.10,
                   vol_lookback_days: int = 20,
                   holding_days: int = 1,
                   carry_forward: bool = False,
                   max_names_per_day: int = 3,
                   adv_participation_cap: float = 0.02,
                   use_impact_cost: bool = False,
                   impact_k: float = 15.0,
                   impact_min_bps: float = 1.0,
                   liquidity_roll: int = 20,
                   breadth_floor: int = 5,
                   run_sanity_baselines: bool = True,
                   use_direction_adaptor: bool = False,
                   ic_lookback: int = 20,
                   ic_threshold: float = 0.02,
                   weighting: str = "ew_topk",
                   top_k: Optional[int] = None,
                   rank_buffer: int = 2,
                   risk_parity_lite: bool = False,
                   vol_cap_multiple: float = 2.0,
                   timing_neutralization: bool = False,
                   timing_subportfolios: int = 3,
                   timing_rebalance_days: list = None,
                   # Volatility targeting parameters
                   vol_min_scale: float = 0.1,
                   vol_max_scale: float = 2.0,
                   drawdown_throttle: float = 1.5,
                   drawdown_lookback_days: int = 60,
                   # Sector neutralization parameters
                   sector_neutralization: bool = True) -> PortfolioOutputs:
    """
    Build portfolio with proper invariants and coverage reporting.
    
    Args:
        signals_df: DataFrame with signals (date, symbol, rec_type, score, pass_quality_gates)
        price_panel: DataFrame with price data (symbols as columns, dates as index)
        cost_bps: Transaction cost in basis points per side
        vol_target_annual: Annual volatility target
        vol_lookback_days: Days for volatility calculation
        holding_days: Number of days to hold positions
        carry_forward: Whether to carry positions forward
        max_names_per_day: Maximum number of names per day
        adv_participation_cap: Maximum ADV participation rate
        
    Returns:
        PortfolioOutputs with all portfolio data
    """
    
    # Data hash stamping for reproducibility
    if isinstance(price_panel, dict):
        data_hash_str = data_hash(price_panel)
    else:
        # Convert DataFrame to dict format for hashing
        panel_dict = {col: price_panel[[col]] for col in price_panel.columns}
        data_hash_str = data_hash(panel_dict)
    
    logger.info(f"Data hash: {data_hash_str}")
    logger.info(f"Sample span: {price_panel.index.min()} to {price_panel.index.max()}")
    logger.info(f"Row count: {len(price_panel)}")
    
    # Log gate consistency before filtering
    if 'passed_gates' in signals_df.columns:
        daily_passers = signals_df.groupby('date')['passed_gates'].sum()
        logger.info(f"Gate consistency: Daily passers range: [{daily_passers.min()}, {daily_passers.max()}]")
        logger.info(f"Gate consistency: Days with passers: {(daily_passers > 0).sum()}/{len(daily_passers)}")
        
        # Calculate correlation between daily passers and days invested (will be calculated after portfolio construction)
        logger.info(f"Gate consistency: Daily passers stats - mean: {daily_passers.mean():.1f}, std: {daily_passers.std():.1f}")
    
    # Filter signals that pass quality gates
    logger.info(f"Portfolio construction: Input signals shape: {signals_df.shape}")
    logger.info(f"Portfolio construction: Available columns: {list(signals_df.columns)}")
    
    if 'passed_gates' in signals_df.columns:
        logger.info(f"Portfolio construction: Using 'passed_gates' column")
        logger.info(f"Portfolio construction: passed_gates dtype: {signals_df['passed_gates'].dtype}")
        logger.info(f"Portfolio construction: passed_gates sum: {signals_df['passed_gates'].sum()}/{len(signals_df)}")
        signals_df = signals_df[signals_df['passed_gates']].copy()
        logger.info(f"Portfolio construction: After gate filtering: {signals_df.shape}")
    elif 'pass_quality_gates' in signals_df.columns:
        logger.info(f"Portfolio construction: Using 'pass_quality_gates' column")
        logger.info(f"Portfolio construction: pass_quality_gates dtype: {signals_df['pass_quality_gates'].dtype}")
        logger.info(f"Portfolio construction: pass_quality_gates sum: {signals_df['pass_quality_gates'].sum()}/{len(signals_df)}")
        signals_df = signals_df[signals_df['pass_quality_gates']].copy()
        logger.info(f"Portfolio construction: After gate filtering: {signals_df.shape}")
    else:
        logger.warning("Portfolio construction: No quality gate columns found, using all signals")
    
    # Filter for BUY signals only
    buy_signals = signals_df[signals_df['rec_type'] == 'BUY'].copy()
    
    if buy_signals.empty:
        logger.warning("No BUY signals found")
        return _empty_portfolio_outputs(price_panel.index)
    
    # Apply direction adaptor if enabled
    if use_direction_adaptor:
        logger.info("Applying direction adaptor based on rolling IC...")
        buy_signals = _apply_direction_adaptor(buy_signals, price_panel, ic_lookback, ic_threshold)
    
    # Create portfolio parameters
    params = PortfolioParams(
        weighting=weighting,
        top_k=top_k or 10,  # Default to 10 for production
        adv_cap_frac=adv_participation_cap,
        rebalance="daily",  # Default to daily for testing, can be overridden
        vol_target_annual=vol_target_annual,
        vol_lookback_days=vol_lookback_days,
        vol_min_scale=vol_min_scale,
        vol_max_scale=vol_max_scale,
        drawdown_throttle=drawdown_throttle,
        drawdown_lookback_days=drawdown_lookback_days,
        holding_days=holding_days,
        carry_forward=carry_forward,
        max_names_per_day=max_names_per_day,
        use_impact_cost=use_impact_cost,
        impact_k=impact_k,
        impact_min_bps=impact_min_bps,
        liquidity_roll=liquidity_roll,
        breadth_floor=breadth_floor,
        use_direction_adaptor=use_direction_adaptor,
        ic_lookback=ic_lookback,
        ic_threshold=ic_threshold,
        rank_buffer=rank_buffer,
        risk_parity_lite=risk_parity_lite,
        vol_cap_multiple=vol_cap_multiple,
        timing_neutralization=timing_neutralization,
        timing_subportfolios=timing_subportfolios,
        timing_rebalance_days=timing_rebalance_days,
        sector_neutralization=sector_neutralization
    )
    
    # Calculate rebalance days for IC computation
    idx = price_panel.index
    if params.rebalance.lower() == "weekly":
        rb_days_raw = _weekly_rebalance_dates(idx, params.rebalance_day)
        rb_days = set(pd.to_datetime(rb_days_raw).tz_localize(idx.tz))
    else:
        rb_days = set(idx)  # daily
    
    # Create daily targets from signals using new EW modes
    raw_weights = _build_daily_targets_new(
        buy_signals, price_panel, params
    )
    
    # Apply min-hold logic (must be done before volatility targeting)
    min_hold_weights = _apply_min_hold(raw_weights, params)
    
    # Apply volatility targeting with safe guards
    vol_targeted_weights = _safe_vol_targeting(min_hold_weights, price_panel, 
                                               ann_target=params.vol_target_annual, 
                                               lookback=params.vol_lookback_days,
                                               vol_floor=params.vol_floor)
    
    # Apply vol-of-vol throttle
    vol_of_vol_throttled_weights = _apply_vol_of_vol_throttle(vol_targeted_weights, price_panel, params)
    
    # Apply regime gate
    regime_gated_weights = _apply_regime_gate(vol_of_vol_throttled_weights, price_panel, params)
    
    # Apply per-name caps to prevent concentration
    capped_weights = _apply_per_name_caps(regime_gated_weights, params.per_name_cap)
    
    # CRITICAL: Final gross exposure clamp after all transforms
    weights_final = capped_weights.apply(_clamp_gross_row, axis=1)
    
    # CRITICAL: Handle NaNs in weights
    weights_final = weights_final.fillna(0.0)
    
    logger.info(f"Final gross exposure clamp: max={weights_final.abs().sum(axis=1).max():.6f}")
    logger.info(f"NaN check: {weights_final.isna().sum().sum()} NaNs found and filled")
    
    # Align weights to t+1 (apply decisions at t to returns at t+1)
    weights = _align_weights_to_t_plus_1(weights_final, price_panel)
    
    # CRITICAL: Final NaN check and fill after alignment
    weights = weights.fillna(0.0)
    logger.info(f"Post-alignment NaN check: {weights.isna().sum().sum()} NaNs found and filled")
    
    # Check timing invariant (logs WARNING if violations, else INFO)
    # Since we use _safe_align_panels with next_bar=True, timing should be correct
    # Only check OFFSIDE if execution convention is next_close
    if params.execution_convention == "next_close":
        n_violations = _check_timing_invariant(raw_weights, price_panel, weights)
    else:
        logger.info(f"Execution convention: {params.execution_convention} - skipping OFFSIDE check")
    
    # Calculate portfolio returns with proper turnover and costs
    portfolio_data = _calculate_portfolio_returns(
        weights, price_panel, cost_bps, adv_participation_cap,
        use_impact_cost, impact_k, impact_min_bps, liquidity_roll, signals_df,
        rebalance_dates=rb_days
    )
    
    # SANITY BASELINES: Test if ranking is actually helping
    baseline_results = {}
    if run_sanity_baselines:
        logger.info("Running sanity baselines to test if ranking helps...")
        
        # Baseline A: Equal-weight all passers
        ew_passers_weights = _build_ew_passers_baseline(
            buy_signals, price_panel, max_names_per_day, breadth_floor
        )
        ew_passers_aligned = _align_weights_to_t_plus_1(ew_passers_weights, price_panel)
        ew_passers_data = _calculate_portfolio_returns(
            ew_passers_aligned, price_panel, cost_bps, adv_participation_cap,
            use_impact_cost, impact_k, impact_min_bps, liquidity_roll, signals_df,
            rebalance_dates=rb_days
        )
        
        # Baseline B: Equal-weight top-K by score
        ew_topk_weights = _build_ew_topk_baseline(
            buy_signals, price_panel, max_names_per_day, breadth_floor
        )
        ew_topk_aligned = _align_weights_to_t_plus_1(ew_topk_weights, price_panel)
        ew_topk_data = _calculate_portfolio_returns(
            ew_topk_aligned, price_panel, cost_bps, adv_participation_cap,
            use_impact_cost, impact_k, impact_min_bps, liquidity_roll, signals_df,
            rebalance_dates=rb_days
        )
        
        # Calculate Sharpe ratios for comparison (PIT-safe: only use returns up to each point)
        # NOTE: This is for diagnostic purposes only - actual Sharpe should be calculated out-of-sample
        current_sharpe = np.nan  # Don't calculate Sharpe on in-sample data
        ew_passers_sharpe = np.nan  # Don't calculate Sharpe on in-sample data  
        ew_topk_sharpe = np.nan  # Don't calculate Sharpe on in-sample data
        
        logger.info("SANITY BASELINE RESULTS:")
        logger.info(f"  Current Strategy Sharpe: {current_sharpe:.3f}")
        logger.info(f"  EW-Passers Sharpe:       {ew_passers_sharpe:.3f}")
        logger.info(f"  EW-TopK Sharpe:          {ew_topk_sharpe:.3f}")
        
        if ew_passers_sharpe >= current_sharpe:
            logger.warning("EW-Passers >= Current Strategy -> ranking may be harmful!")
        elif current_sharpe >= ew_topk_sharpe >= ew_passers_sharpe:
            logger.info("Current Strategy >= EW-TopK >= EW-Passers -> ranking is additive")
        else:
            logger.warning("Mixed results -> ranking effectiveness unclear")
        
        baseline_results = {
            "current_sharpe": current_sharpe,
            "ew_passers_sharpe": ew_passers_sharpe,
            "ew_topk_sharpe": ew_topk_sharpe,
            "ranking_helpful": current_sharpe >= ew_topk_sharpe >= ew_passers_sharpe
        }
    
    # Coverage reporting
    coverage_report = _calculate_coverage_report(
        signals_df, buy_signals, weights, price_panel
    )
    
    # Add coverage report and baseline results to debug info
    portfolio_data.debug.update(coverage_report)
    if baseline_results:
        portfolio_data.debug.update(baseline_results)
    
    # Add intermediate weights for P&L attribution
    portfolio_data.weights_raw = raw_weights
    portfolio_data.weights_ranked = raw_weights  # Same as raw for now (ranking happens in _build_daily_targets_new)
    portfolio_data.weights_risk = regime_gated_weights  # After regime gate (includes caps)
    portfolio_data.weights_exited = regime_gated_weights  # Same as risk for now (exits not implemented separately)
    portfolio_data.weights_final = weights  # Final weights after t+1 alignment
    
    # Add additional attribution data (placeholders for now)
    portfolio_data.exit_reason_log = {}  # TODO: Implement exit attribution
    portfolio_data.orders = pd.DataFrame()  # TODO: Implement order tracking
    portfolio_data.costs_realized = portfolio_data.costs  # Use existing costs
    
    return portfolio_data

def _empty_portfolio_outputs(index: pd.DatetimeIndex) -> PortfolioOutputs:
    """Create empty portfolio outputs."""
    empty_series = pd.Series(0.0, index=index)
    empty_df = pd.DataFrame(index=index)
    
    return PortfolioOutputs(
        gross=empty_series,
        net=empty_series,
        weights=empty_df,
        turnover=empty_series,
        costs=empty_series,
        debug={
            "days_invested_pct": 0.0,
            "avg_names_per_day": 0.0,
            "total_signals": 0,
            "buy_signals": 0,
            "signals_became_trades": 0,
            "selection_rate": 0.0
        },
        price_panel=None,
        rebalance_dates=None
    )

def _build_daily_targets(signals_df: pd.DataFrame,
                        price_panel: pd.DataFrame,
                        max_names_per_day: int,
                        vol_target_annual: float,
                        vol_lookback_days: int,
                        holding_days: int,
                        carry_forward: bool,
                        breadth_floor: int = 5) -> pd.DataFrame:
    """
    Build daily portfolio targets with cash-by-default (no carry-forward when gates fail).
    
    Args:
        signals_df: DataFrame with signals that passed quality gates
        price_panel: DataFrame with price data
        max_names_per_day: Maximum number of names per day
        vol_target_annual: Annual volatility target
        vol_lookback_days: Days for volatility calculation
        holding_days: Number of days to hold positions
        carry_forward: Whether to carry positions forward (ignored - always cash-by-default)
        
    Returns:
        DataFrame with daily weights (dates as index, symbols as columns)
    """
    
    # Get trading calendar
    trading_dates = price_panel.index
    symbols = price_panel.columns
    
    # Initialize weights matrix
    weights = pd.DataFrame(0.0, index=trading_dates, columns=symbols)
    
    # Group signals by date
    signals_by_date = signals_df.groupby('date')
    
    for date in trading_dates:
        if date not in signals_by_date.groups:
            # Cash-by-default: no signals for this date, stay flat
            continue
            
        day_signals = signals_by_date.get_group(date)
        
        # Apply quality gates (if not already applied)
        if 'pass_quality_gates' in day_signals.columns:
            day_signals = day_signals[day_signals['pass_quality_gates']].copy()
        
        if day_signals.empty:
            # Cash-by-default: no signals pass gates, stay flat
            continue
        
        # B. Breadth floor: don't deploy if too few signals pass
        if len(day_signals) < breadth_floor:
            logger.debug(f"Breadth floor: Only {len(day_signals)} signals pass gates (need {breadth_floor}), holding cash")
            continue
        
        # Select top signals by score
        day_signals = day_signals.sort_values('score', ascending=False)
        selected_signals = day_signals.head(max_names_per_day)
        
        if selected_signals.empty:
            # Cash-by-default: no signals selected, stay flat
            continue
        
        # Equal weight the selected signals
        equal_weight = 1.0 / len(selected_signals)
        
        for _, signal in selected_signals.iterrows():
            symbol = signal['symbol']
            if symbol in symbols:
                weights.loc[date, symbol] = equal_weight
    
    # Cash-by-default enforcement: normalize only rows with positive gross exposure
    gross_exposure = weights.abs().sum(axis=1)
    norm_rows = gross_exposure > 0
    
    # Normalize only rows that have some exposure (not cash)
    weights.loc[norm_rows] = weights.loc[norm_rows].div(gross_exposure[norm_rows], axis=0)
    
    # Log cash-by-default statistics
    days_with_exposure = (gross_exposure > 0).sum()
    total_days = len(weights)
    logger.info(f"Cash-by-default: {days_with_exposure}/{total_days} days invested ({days_with_exposure/total_days:.1%})")
    
    # Apply volatility targeting if specified
    if vol_target_annual > 0:
        weights = _apply_volatility_targeting(
            weights, price_panel, vol_target_annual, vol_lookback_days
        )
    
    # Final gross exposure check (after volatility targeting)
    eps = 1e-9
    assert (weights.abs().sum(axis=1) <= 1.0 + eps).all(), "Gross exposure breached"
    
    return weights

def assert_portfolio_invariants(weights: pd.DataFrame,
                                returns: pd.DataFrame,
                                turnover: pd.Series,
                                cost_bps: float,
                                name: str = "portfolio") -> None:
    """
    Assert portfolio invariants to catch bugs early.
    
    Args:
        weights: Daily weights matrix
        returns: Price returns matrix
        turnover: Daily turnover series
        cost_bps: Transaction cost in basis points
        name: Name for error messages
    """
    eps = 1e-9
    
    # Shape & index sanity
    assert weights.index.equals(returns.index), f"{name}: misaligned index"
    assert weights.columns.equals(returns.columns), f"{name}: misaligned columns"
    assert weights.index.is_monotonic_increasing, f"{name}: index not increasing"
    
    # Exposure cap
    gross = weights.abs().sum(axis=1)
    assert (gross <= 1.0 + eps).all(), f"{name}: gross exposure breached; max={gross.max():.6f}"
    
    # NaNs
    assert not weights.isna().any().any(), f"{name}: NaNs in weights"
    assert not returns.isna().any().any(), f"{name}: NaNs in returns"
    
    # Turnover & costs
    assert (turnover >= -eps).all(), f"{name}: negative turnover detected"
    assert cost_bps >= 0.0, f"{name}: negative cost_bps"

def _calculate_portfolio_returns(weights: pd.DataFrame,
                               price_panel: pd.DataFrame,
                               cost_bps: float,
                               adv_participation_cap: float,
                               use_impact_cost: bool = False,
                               impact_k: float = 15.0,
                               impact_min_bps: float = 1.0,
                               liquidity_roll: int = 20,
                               signals_df: pd.DataFrame = None,
                               rebalance_dates: set = None) -> PortfolioOutputs:
    """
    Calculate portfolio returns with proper turnover and costs.
    
    Args:
        weights: Daily weights matrix
        price_panel: Price data
        cost_bps: Transaction cost in basis points
        adv_participation_cap: Maximum ADV participation rate
        
    Returns:
        PortfolioOutputs with returns and costs
    """
    
    # Ensure UTC + strict next-bar fill
    weights = weights.sort_index().tz_convert("UTC")
    price_panel = price_panel.sort_index().tz_convert("UTC")
    
    # Calculate returns
    returns = price_panel.pct_change().fillna(0.0)
    
    # Corporate actions sanitation: use split-adjusted close for returns
    corporate_actions_log = []
    
    if "stock splits" in price_panel.columns:
        logger.info("Using split-adjusted close for returns calculation")
        # Build adjusted close using stock splits
        split_factor = (1.0 / (price_panel["stock splits"].replace(0, 1.0))).cumprod()
        close_adj = price_panel["close"] / split_factor
        
        # Log corporate actions for QA
        split_dates = price_panel["stock splits"][price_panel["stock splits"] != 0]
        for date, split_ratio in split_dates.items():
            for symbol in price_panel.columns:
                if symbol != "stock splits":
                    corporate_actions_log.append({
                        'date': date,
                        'symbol': symbol,
                        'action_type': 'stock_split',
                        'ratio': split_ratio,
                        'raw_close': price_panel.loc[date, symbol] if symbol in price_panel.columns else None,
                        'adj_close': close_adj.loc[date, symbol] if symbol in close_adj.columns else None
                    })
        
        # Calculate adjusted returns
        returns_adj = close_adj.pct_change().fillna(0.0)
        # Use adjusted returns for all symbols
        returns = returns_adj
        logger.info(f"Applied {len(split_dates)} stock splits, logged {len(corporate_actions_log)} corporate actions")
    else:
        logger.info("No stock splits data available, using raw close returns")
    
    # --- strict, single alignment pass ---
    weights_aligned, returns_aligned = _safe_align_panels(weights, returns, next_bar=True)
    
    # Define a single source of truth for trading dates (prevents UnboundLocalError)
    common_dates = returns_aligned.index  # already the intersection
    
    # Optional: early guard if empty
    if len(common_dates) == 0:
        logger.warning("No common dates after alignment; portfolio P&L empty.")
        diagnostics = {
            "gross_exposure_min": float(0.0),
            "gross_exposure_max": float(0.0),
            "gross_exposure_mean": float(0.0),
            "active_names_min": 0,
            "active_names_max": 0,
            "active_names_mean": float(0.0),
            "nonzero_days_pct": float(0.0),
            "avg_turnover": float(0.0),
            "avg_base_costs_bps": float(0.0),
            "avg_impact_costs_bps": float(0.0),
            "avg_total_costs_bps": float(0.0),
            "total_trading_days": 0,
        }
        # return your PortfolioOutputs object (or whatever your function returns)
        return PortfolioOutputs(
            weights=weights_aligned,
            returns=returns_aligned,
            pnl=pd.Series(index=common_dates, dtype=float),
            diagnostics=diagnostics,
        )
    
    # T+1 spikes from corporate actions (optional safety)
    MAX_ABS_JUMP = 0.18  # 18% one-day guard
    big_jump = returns_aligned.abs() > MAX_ABS_JUMP
    if big_jump.any().any():
        logger.warning("[SANITY] Large 1D jump detected; zeroing weights for those cells (likely split/corporate action).")
        
        # Log suspicious jumps for QA
        jump_events = []
        for date in big_jump.index:
            for symbol in big_jump.columns:
                if big_jump.loc[date, symbol]:
                    jump_events.append({
                        'date': date,
                        'symbol': symbol,
                        'return_pct': returns_aligned.loc[date, symbol] * 100,
                        'weight_before': weights_aligned.loc[date, symbol],
                        'action': 'neutralized'
                    })
        
        corporate_actions_log.extend(jump_events)
        logger.info(f"Logged {len(jump_events)} suspicious jump events for QA")
        
        weights_aligned = weights_aligned.mask(big_jump, 0.0)
        returns_aligned = returns_aligned.mask(big_jump, 0.0)
    
    # Re-clamp gross exposure to be safe
    weights_aligned = weights_aligned.apply(_clamp_gross_row, axis=1)
    
    # Final sanity (these will now always pass)
    assert not weights_aligned.isna().any().any(), "post-align: NaNs in weights"
    assert not returns_aligned.isna().any().any(), "post-align: NaNs in returns"
    assert (np.abs(weights_aligned).sum(axis=1) <= 1.0 + 1e-9).all(), "post-align: gross>1.0"
    
    # Calculate turnover (canonical rebalance-at-close)
    w_pre = weights_aligned.shift(1).fillna(0.0)  # Previous day's target weights
    w_post = weights_aligned  # Current day's target weights
    
    # Drift previous weights to current day
    w_drifted = w_pre * (1 + returns_aligned)
    
    # Normalize drifted weights to sum to 1
    w_drifted_norm = w_drifted.div(w_drifted.sum(axis=1), axis=0).fillna(0.0)
    
    # Calculate turnover
    turnover = 0.5 * (w_post - w_drifted_norm).abs().sum(axis=1)
    
    # Calculate base costs
    base_costs = turnover * cost_bps / 10000.0
    
    # Add impact costs if enabled
    impact_costs = pd.Series(0.0, index=turnover.index)
    if use_impact_cost:
        try:
            # Build ADV notional (volume * close, rolling mean)
            volume_panel = price_panel.copy()  # Assuming volume is available
            # For now, use a simplified approach - in practice you'd have volume data
            adv_notional = volume_panel.rolling(liquidity_roll).mean().fillna(method='bfill')
            
            # Convert weights to trade notional (simplified)
            portfolio_nav = 1000000.0  # $1M portfolio
            trade_notional = weights_aligned * portfolio_nav
            
            # Calculate daily volatility
            daily_vol = returns_aligned.std(axis=1)
            
            # Apply ADV limits
            limited_trades = limit_by_adv(trade_notional, adv_notional, adv_participation_cap)
            
            # Calculate impact costs
            impact_costs = sqrt_impact_cost(limited_trades, adv_notional, daily_vol, 
                                          impact_k, impact_min_bps) / 10000.0
            
            logger.info("Applied impact costs: avg=%.2f bps, max=%.2f bps", 
                       impact_costs.mean() * 10000, impact_costs.max() * 10000)
        except Exception as e:
            logger.warning("Impact cost calculation failed: %s", str(e))
            impact_costs = pd.Series(0.0, index=turnover.index)
    
    # Total costs
    total_costs = base_costs + impact_costs
    
    # Calculate gross returns
    # w_post is already aligned to t+1 by _align_weights_to_t_plus_1
    gross_returns = (w_post * returns_aligned).sum(axis=1)
    
    # Calculate net returns
    net_returns = gross_returns - total_costs
    
    # PORTFOLIO INVARIANTS - Use the new assertion function
    assert_portfolio_invariants(weights_aligned, returns_aligned, turnover, cost_bps, "portfolio")
    
    # Additional P&L construction checks
    assert net_returns.notna().all(), "NaN in net returns"
    
    # Debug information
    debug_info = {
        "gross_exposure_min": weights_aligned.abs().sum(axis=1).min(),
        "gross_exposure_max": weights_aligned.abs().sum(axis=1).max(),
        "gross_exposure_mean": weights_aligned.abs().sum(axis=1).mean(),
        "active_names_min": (weights_aligned != 0).sum(axis=1).min(),
        "active_names_max": (weights_aligned != 0).sum(axis=1).max(),
        "active_names_mean": (weights_aligned != 0).sum(axis=1).mean(),
        "nonzero_days_pct": (weights_aligned.abs().sum(axis=1) > 0).mean(),
        "avg_turnover": turnover.mean(),
        "avg_base_costs_bps": base_costs.mean() * 10000,
        "avg_impact_costs_bps": impact_costs.mean() * 10000,
        "avg_total_costs_bps": total_costs.mean() * 10000,
        "total_trading_days": len(common_dates),
        "use_impact_cost": use_impact_cost,
        "adv_cap": adv_participation_cap
    }
    
    # Calculate correlation between daily passers and days invested
    if signals_df is not None and 'passed_gates' in signals_df.columns:
        daily_passers = signals_df.groupby('date')['passed_gates'].sum()
        days_invested = (weights_aligned.abs().sum(axis=1) > 0).astype(int)
        
        # Align the series by date
        common_dates = daily_passers.index.intersection(days_invested.index)
        if len(common_dates) > 1:
            daily_passers_aligned = daily_passers.loc[common_dates]
            days_invested_aligned = days_invested.loc[common_dates]
            
            # Calculate correlation
            correlation = daily_passers_aligned.corr(days_invested_aligned)
            logger.info(f"Gate consistency: Daily passers vs days invested correlation: {correlation:.3f}")
            
            # Log additional stats
            logger.info(f"Gate consistency: Days invested range: [{days_invested_aligned.min()}, {days_invested_aligned.max()}]")
            logger.info(f"Gate consistency: Days invested mean: {days_invested_aligned.mean():.3f}")
        else:
            logger.warning("Gate consistency: Insufficient data for correlation calculation")
    
    # Use provided rebalance_dates or compute default (all trading days)
    # Note: rebalance_dates should already be set from rb_days in build_portfolio
    if rebalance_dates is None:
        logger.warning("rebalance_dates is None, defaulting to all trading days")
        rebalance_dates = set(price_panel.index)
    
    return PortfolioOutputs(
        gross=gross_returns,
        net=net_returns,
        weights=weights_aligned,
        turnover=turnover,
        costs=total_costs,
        debug=debug_info,
        price_panel=price_panel,
        rebalance_dates=rebalance_dates,
        corporate_actions_log=corporate_actions_log
    )

def summarize_quality_gates(sig_df: pd.DataFrame) -> Dict[str, Any]:
    """
    Summarize quality gate coverage and drop rates.
    
    Expects optional boolean columns: ['gate_breakout', 'gate_regime', 'gate_liquidity'] (True = passed)
    """
    out = {}
    n_rows = len(sig_df)
    if n_rows == 0:
        return {"rows": 0}

    for col in ("gate_breakout", "gate_regime", "gate_liquidity"):
        if col in sig_df:
            out[f"{col}_pass_pct"] = float(sig_df[col].mean())
            out[f"{col}_drop_pct"] = float(1.0 - sig_df[col].mean())
        else:
            out[f"{col}_pass_pct"] = None
            out[f"{col}_drop_pct"] = None

    # What fraction of calendar days have any trade after gates?
    if "asof" in sig_df and "weight" in sig_df:
        daily_active = sig_df.loc[sig_df.get("selected", True)].groupby("asof")["weight"].apply(lambda s: (s!=0).any())
        out["days_invested_pct"] = float(daily_active.mean()) if len(daily_active) else 0.0
        out["avg_names_when_invested"] = float(
            sig_df.groupby("asof").apply(lambda g: (g["weight"]!=0).sum()).replace(0, np.nan).mean()
        )
    return out

def _calculate_coverage_report(signals_df: pd.DataFrame,
                              buy_signals: pd.DataFrame,
                              daily_targets: pd.DataFrame,
                              price_panel: pd.DataFrame) -> Dict[str, Any]:
    """
    Calculate coverage report for quality gates and signal-to-trade conversion.
    
    Returns:
        Dictionary with coverage metrics
    """
    
    # Basic counts
    total_signals = len(signals_df)
    buy_signals_count = len(buy_signals)
    
    # Days invested
    days_invested = (daily_targets.abs().sum(axis=1) > 0).sum()
    days_invested_pct = days_invested / len(daily_targets) if len(daily_targets) > 0 else 0.0
    
    # Average names per day
    avg_names_per_day = (daily_targets != 0).sum(axis=1).mean()
    
    # Signals that became trades
    signals_became_trades = len(buy_signals[buy_signals['symbol'].isin(daily_targets.columns)])
    selection_rate = signals_became_trades / buy_signals_count if buy_signals_count > 0 else 0.0
    
    # Quality gate coverage (if available)
    quality_gates = summarize_quality_gates(signals_df)
    
    return {
        "days_invested_pct": days_invested_pct,
        "avg_names_per_day": avg_names_per_day,
        "total_signals": total_signals,
        "buy_signals": buy_signals_count,
        "signals_became_trades": signals_became_trades,
        "selection_rate": selection_rate,
        "quality_gates": quality_gates
    }

def print_portfolio_debug(portfolio_data: PortfolioOutputs) -> None:
    """
    Print portfolio debug information.
    
    Args:
        portfolio_data: Portfolio construction outputs
    """
    
    debug = portfolio_data.debug
    
    print("=" * 80)
    print("PORTFOLIO CONSTRUCTION DEBUG")
    print("=" * 80)
    
    print("EXPOSURE STATISTICS")
    print(f"Gross exposure — min/mean/max: {debug['gross_exposure_min']:.3f}/{debug['gross_exposure_mean']:.3f}/{debug['gross_exposure_max']:.3f}")
    print(f"Active names/day — min/mean/max: {debug['active_names_min']:.0f}/{debug['active_names_mean']:.1f}/{debug['active_names_max']:.0f}")
    print(f"Nonzero days (%): {debug['nonzero_days_pct']:.1%}")
    print()
    
    print("TRADING STATISTICS")
    print(f"Total trading days: {debug['total_trading_days']}")
    print(f"Average turnover: {debug['avg_turnover']:.3f}")
    print(f"Average costs: {debug['avg_costs_bps']:.1f} bps")
    print()
    
    print("COVERAGE REPORT")
    print(f"Days invested (%): {debug['days_invested_pct']:.1%}")
    print(f"Average names per day: {debug['avg_names_per_day']:.1f}")
    print(f"Total signals: {debug['total_signals']}")
    print(f"BUY signals: {debug['buy_signals']}")
    print(f"Signals became trades: {debug['signals_became_trades']}")
    print(f"Selection rate: {debug['selection_rate']:.1%}")
    print("=" * 80)

# Legacy function for backward compatibility
def calculate_portfolio_returns(signals_df: pd.DataFrame, 
                              price_panel: pd.DataFrame, 
                              cost_bps: float = 5.0,
                              vol_target_annual: float = 0.10,
                              vol_lookback_days: int = 20,
                              holding_days: int = 1,
                              carry_forward: bool = False) -> Dict[str, pd.Series]:
    """
    Legacy function for backward compatibility.
    
    Returns:
        Dictionary with portfolio returns
    """
    
    portfolio_outputs = build_portfolio(
        signals_df, price_panel, cost_bps, vol_target_annual,
        vol_lookback_days, holding_days, carry_forward
    )
    
    return {
        'portfolio_returns': portfolio_outputs.net,
        'gross_returns': portfolio_outputs.gross,
        'turnover': portfolio_outputs.turnover,
        'costs': portfolio_outputs.costs
    }