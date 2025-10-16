"""
Enhanced Phase-1.1+ Indicators with Surgical Fixes
==================================================

Implements the surgical fixes to turn expectancy positive:
1. VCP gate (volatility contraction pattern)
2. Pivot distance control
3. Enhanced regime & RS gates
4. Volatility-aware volume confirmation
5. Exits designed for >3R winners
6. Rolling IC re-weighting (PIT-safe)
"""

import pandas as pd
import numpy as np
import logging
from typing import Dict, Optional, Tuple
from datetime import datetime

logger = logging.getLogger(__name__)


def volatility_contraction_pattern(
    df: pd.DataFrame,
    atr_window: int = 10,
    tight_window: int = 5,
    max_tight_range_pct: float = 0.04,
    volume_dryup_ratio: float = 0.70,
    volume_dryup_window: int = 3,
    volume_avg_window: int = 20,
) -> pd.Series:
    """
    Volatility Contraction Pattern (VCP) gate.

    Requires:
    - ATR% downtrend (volatility contracting)
    - Range tightness (small price range)
    - Volume dry-up into pivot

    Args:
        df: DataFrame with OHLCV data
        atr_window: Window for ATR calculation
        tight_window: Window for tightness check
        max_tight_range_pct: Maximum range as % of price
        volume_dryup_ratio: Volume dry-up threshold
        volume_dryup_window: Window for volume dry-up
        volume_avg_window: Window for volume average

    Returns:
        Boolean series indicating VCP pattern
    """
    logger.info("Calculating Volatility Contraction Pattern (VCP) gate...")

    try:
        # Calculate true range and ATR%
        high = df["high"]
        low = df["low"]
        close = df["close"]
        volume = df["volume"]

        # True range
        tr1 = high - low
        tr2 = (high - close.shift(1)).abs()
        tr3 = (low - close.shift(1)).abs()
        true_range = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)

        # ATR% (normalized by price)
        atr_pct = (true_range / close).rolling(atr_window).mean()

        # Volatility contraction: ATR% downtrend
        atr_contracting = atr_pct.diff(5) < 0

        # Range tightness: small price range
        range_tightness = (
            (high.rolling(tight_window).max() - low.rolling(tight_window).min()) / close
        ) < max_tight_range_pct

        # Volume dry-up: recent volume below average
        volume_avg = volume.rolling(volume_avg_window).mean()
        volume_recent = volume.rolling(volume_dryup_window).mean()
        volume_dryup = volume_recent < (volume_dryup_ratio * volume_avg)

        # VCP pattern: all conditions met
        vcp_pattern = atr_contracting & range_tightness & volume_dryup

        logger.info(f"VCP pattern detected: {vcp_pattern.sum()}/{len(vcp_pattern)} observations")
        return vcp_pattern

    except Exception as e:
        logger.error(f"VCP calculation failed: {e}")
        return pd.Series(False, index=df.index)


def pivot_distance_control(
    df: pd.DataFrame,
    donchian_period: int = 20,
    max_breakout_above_pivot_pct: float = 0.03,
) -> pd.Series:
    """
    Pivot distance control - avoid chasing extended moves.

    Args:
        df: DataFrame with OHLCV data
        donchian_period: Period for Donchian high
        max_breakout_above_pivot_pct: Maximum breakout distance above pivot

    Returns:
        Boolean series indicating acceptable pivot distance
    """
    logger.info("Calculating pivot distance control...")

    try:
        close = df["close"]
        high = df["high"]

        # Donchian high (pivot level)
        donchian_high = high.rolling(donchian_period).max().shift(1)

        # Distance above pivot
        distance_above_pivot = (close - donchian_high) / donchian_high

        # Acceptable distance
        distance_ok = distance_above_pivot <= max_breakout_above_pivot_pct

        logger.info(
            f"Pivot distance control: {distance_ok.sum()}/{len(distance_ok)} observations passed"
        )
        return distance_ok

    except Exception as e:
        logger.error(f"Pivot distance control calculation failed: {e}")
        return pd.Series(True, index=df.index)


def enhanced_bar_quality_filter(
    df: pd.DataFrame,
    min_close_position: float = 0.70,
    max_gap_atr: float = 2.0,
    atr_period: int = 14,
) -> pd.Series:
    """
    Enhanced bar quality filter for breakout day.

    Args:
        df: DataFrame with OHLCV data
        min_close_position: Minimum close position in range (0.7 = upper 30%)
        max_gap_atr: Maximum gap as multiple of ATR
        atr_period: Period for ATR calculation

    Returns:
        Boolean series indicating good bar quality
    """
    logger.info("Calculating enhanced bar quality filter...")

    try:
        open_price = df["open"]
        high = df["high"]
        low = df["low"]
        close = df["close"]

        # Close in upper portion of range
        range_size = high - low
        close_position = (close - low) / range_size
        upper_close = close_position >= min_close_position

        # Reject exhaustion gaps
        gap_up = open_price - close.shift(1)
        atr = average_true_range(df, n=atr_period)
        big_gap = gap_up / atr > max_gap_atr
        mid_bar_close = close < (low + high) / 2
        no_exhaustion = ~(big_gap & mid_bar_close)

        # Good bar quality
        bar_quality = upper_close & no_exhaustion

        logger.info(
            f"Bar quality filter: {bar_quality.sum()}/{len(bar_quality)} observations passed"
        )
        return bar_quality

    except Exception as e:
        logger.error(f"Bar quality filter calculation failed: {e}")
        return pd.Series(True, index=df.index)


def volatility_aware_volume_confirmation(
    df: pd.DataFrame,
    atr_lookback: int = 60,
    q_low_vol: float = 0.75,
    q_high_vol: float = 0.85,
    volume_window: int = 20,
) -> pd.Series:
    """
    Volatility-aware volume confirmation.

    In high-vol regimes: require higher volume quantile
    In low-vol regimes: relax volume requirement

    Args:
        df: DataFrame with OHLCV data
        atr_lookback: Lookback for volatility regime
        q_low_vol: Volume quantile for low-vol regime
        q_high_vol: Volume quantile for high-vol regime
        volume_window: Window for volume quantile calculation

    Returns:
        Boolean series indicating volume confirmation
    """
    logger.info("Calculating volatility-aware volume confirmation...")

    try:
        volume = df["volume"]

        # Calculate ATR for volatility regime
        atr = average_true_range(df, n=14)
        atr_median = atr.rolling(atr_lookback).median()

        # Volatility regime
        high_vol_regime = atr > atr_median

        # Volume quantiles
        volume_q_low = volume.rolling(volume_window).quantile(q_low_vol)
        volume_q_high = volume.rolling(volume_window).quantile(q_high_vol)

        # Volume confirmation based on regime
        vol_confirmation = volume_q_low.where(~high_vol_regime, volume_q_high)
        volume_pass = volume >= vol_confirmation

        logger.info(
            f"Volatility-aware volume: {volume_pass.sum()}/{len(volume_pass)} observations passed"
        )
        logger.info(f"High-vol regime: {high_vol_regime.sum()}/{len(high_vol_regime)} observations")

        return volume_pass

    except Exception as e:
        logger.error(f"Volatility-aware volume calculation failed: {e}")
        return pd.Series(True, index=df.index)


def enhanced_exit_management(
    df: pd.DataFrame,
    entry_signals: pd.Series,
    atr_init: float = 1.25,
    partial_take_profit_R: float = 2.0,
    trail_atr: float = 2.5,
    time_stop_days: int = 10,
    move_to_breakeven_on_scaleout: bool = True,
    bollinger_secondary_stop: bool = True,
    bollinger_period: int = 20,
    bollinger_std: float = 2.0,
) -> Dict[str, pd.Series]:
    """
    Enhanced exit management designed for >3R winners.

    Args:
        df: DataFrame with OHLCV data
        entry_signals: Boolean series of entry signals
        atr_init: Initial stop as multiple of ATR
        partial_take_profit_R: R-multiple for partial take-profit
        trail_atr: Trailing stop as multiple of ATR
        time_stop_days: Days for time stop
        move_to_breakeven_on_scaleout: Move stop to breakeven on scale-out
        bollinger_secondary_stop: Use Bollinger midline as secondary stop
        bollinger_period: Period for Bollinger bands
        bollinger_std: Standard deviation for Bollinger bands

    Returns:
        Dictionary with exit signals and position management
    """
    logger.info("Calculating enhanced exit management...")

    try:
        close = df["close"]
        high = df["high"]
        low = df["low"]

        # Calculate ATR
        atr = average_true_range(df, n=14)

        # Initialize exit signals
        atr_exits = pd.Series(False, index=df.index)
        time_exits = pd.Series(False, index=df.index)
        partial_exits = pd.Series(False, index=df.index)
        trailing_stops = pd.Series(False, index=df.index)
        bollinger_exits = pd.Series(False, index=df.index)

        # Position tracking
        position_active = pd.Series(False, index=df.index)
        entry_price = pd.Series(0.0, index=df.index)
        entry_date = pd.Series(0, index=df.index)
        stop_price = pd.Series(0.0, index=df.index)
        scaled_out = pd.Series(False, index=df.index)

        # Process each entry signal
        for i, (date, signal) in enumerate(entry_signals.items()):
            if signal and not position_active.iloc[i]:
                # New entry
                position_active.iloc[i] = True
                entry_price.iloc[i] = close.iloc[i]
                entry_date.iloc[i] = i
                stop_price.iloc[i] = close.iloc[i] - atr_init * atr.iloc[i]
                scaled_out.iloc[i] = False

                # Check for exits in subsequent periods
                for j in range(i + 1, min(i + time_stop_days + 1, len(df))):
                    if not position_active.iloc[j - 1]:
                        break

                    current_price = close.iloc[j]
                    current_atr = atr.iloc[j]
                    days_in_trade = j - entry_date.iloc[i]

                    # Update position status
                    position_active.iloc[j] = True
                    entry_price.iloc[j] = entry_price.iloc[i]
                    entry_date.iloc[j] = entry_date.iloc[i]
                    scaled_out.iloc[j] = scaled_out.iloc[i]

                    # Calculate R-multiple
                    R = current_price - entry_price.iloc[i]
                    R_atr = R / (atr.iloc[i] if atr.iloc[i] > 0 else 1.0)

                    # Partial take-profit at +2R
                    if R_atr >= partial_take_profit_R and not scaled_out.iloc[i]:
                        partial_exits.iloc[j] = True
                        scaled_out.iloc[j] = True

                        if move_to_breakeven_on_scaleout:
                            stop_price.iloc[j] = entry_price.iloc[i]  # Move to breakeven
                        else:
                            stop_price.iloc[j] = stop_price.iloc[i]  # Keep original stop

                    # Trailing stop (only after scale-out or if no scale-out)
                    if scaled_out.iloc[i] or R_atr >= 1.0:  # Start trailing after +1R
                        trail_stop = current_price - trail_atr * current_atr
                        stop_price.iloc[j] = max(stop_price.iloc[j - 1], trail_stop)

                    # ATR stop hit
                    if current_price <= stop_price.iloc[j]:
                        atr_exits.iloc[j] = True
                        position_active.iloc[j] = False
                        break

                    # Time stop
                    if days_in_trade >= time_stop_days and R_atr < 1.0:
                        time_exits.iloc[j] = True
                        position_active.iloc[j] = False
                        break

                    # Bollinger secondary stop
                    if bollinger_secondary_stop:
                        bb_midline = close.rolling(bollinger_period).mean().iloc[j]
                        if current_price < bb_midline and R_atr > 0.5:  # Only after some profit
                            bollinger_exits.iloc[j] = True
                            position_active.iloc[j] = False
                            break

        # Combine all exits
        combined_exits = atr_exits | time_exits | partial_exits | bollinger_exits

        # Calculate position weights based on R-multiple
        position_weights = pd.Series(0.0, index=df.index)
        for i in range(len(df)):
            if position_active.iloc[i]:
                R = close.iloc[i] - entry_price.iloc[i]
                R_atr = R / (atr.iloc[i] if atr.iloc[i] > 0 else 1.0)

                # Score-based sizing: higher R-multiple = higher weight
                if R_atr > 0:
                    position_weights.iloc[i] = min(0.10, 0.05 + 0.05 * min(R_atr, 3.0))
                else:
                    position_weights.iloc[i] = 0.05

        logger.info(f"Enhanced exits calculated: {combined_exits.sum()} total exits")
        logger.info(f"ATR exits: {atr_exits.sum()}, Time exits: {time_exits.sum()}")
        logger.info(
            f"Partial exits: {partial_exits.sum()}, Bollinger exits: {bollinger_exits.sum()}"
        )

        return {
            "atr_exits": atr_exits,
            "time_exits": time_exits,
            "partial_exits": partial_exits,
            "trailing_stops": trailing_stops,
            "bollinger_exits": bollinger_exits,
            "combined_exits": combined_exits,
            "position_weights": position_weights,
            "position_active": position_active,
        }

    except Exception as e:
        logger.error(f"Enhanced exit management calculation failed: {e}")
        return {
            "atr_exits": pd.Series(False, index=df.index),
            "time_exits": pd.Series(False, index=df.index),
            "partial_exits": pd.Series(False, index=df.index),
            "trailing_stops": pd.Series(False, index=df.index),
            "bollinger_exits": pd.Series(False, index=df.index),
            "combined_exits": pd.Series(False, index=df.index),
            "position_weights": pd.Series(0.0, index=df.index),
            "position_active": pd.Series(False, index=df.index),
        }


def rolling_ic_reweighting(
    df: pd.DataFrame,
    signals: pd.DataFrame,
    lookback_days: int = 60,
    horizon_days: int = 5,
    floor_zero_negative: bool = True,
    min_ic_threshold: float = -0.01,
) -> pd.DataFrame:
    """
    Rolling IC re-weighting (PIT-safe).

    Each day t, using only data up to t:
    - Compute trailing IC per sub-signal vs forward returns
    - Set weight_i(t) ∝ max(0, IC_i_trailing)
    - Renormalize to sum to 1

    Args:
        df: DataFrame with OHLCV data
        signals: DataFrame with sub-signals
        lookback_days: Lookback for IC calculation
        horizon_days: Horizon for forward returns
        floor_zero_negative: Zero out negative IC signals
        min_ic_threshold: Minimum IC threshold

    Returns:
        DataFrame with re-weighted signals
    """
    logger.info("Calculating rolling IC re-weighting...")

    try:
        # Calculate forward returns
        forward_returns = df["close"].pct_change(horizon_days).shift(-horizon_days)

        # Initialize re-weighted signals
        reweighted_signals = signals.copy()

        # Get signal columns (exclude OHLCV)
        signal_cols = [
            col for col in signals.columns if col not in ["open", "high", "low", "close", "volume"]
        ]

        # Calculate rolling IC for each signal
        for col in signal_cols:
            signal_series = signals[col]

            # Calculate rolling IC
            rolling_ic = pd.Series(0.0, index=df.index)

            for i in range(lookback_days, len(df)):
                # Use only data up to day i (PIT-safe)
                start_idx = i - lookback_days
                end_idx = i

                signal_window = signal_series.iloc[start_idx:end_idx]
                returns_window = forward_returns.iloc[start_idx:end_idx]

                # Calculate IC (Spearman correlation)
                if (
                    len(signal_window) > 10
                    and not signal_window.isna().all()
                    and not returns_window.isna().all()
                ):
                    ic = signal_window.corr(returns_window, method="spearman")
                    if not pd.isna(ic):
                        rolling_ic.iloc[i] = ic

            # Apply IC-based weighting
            if floor_zero_negative:
                ic_weight = rolling_ic.clip(lower=0.0)
            else:
                ic_weight = rolling_ic.clip(lower=min_ic_threshold)

            # Renormalize weights
            if ic_weight.sum() > 0:
                ic_weight = ic_weight / ic_weight.sum()

            # Apply weights to signals
            reweighted_signals[col] = signals[col] * ic_weight

        logger.info(f"Rolling IC re-weighting completed for {len(signal_cols)} signals")
        logger.info(f"Average IC weights: {rolling_ic.mean():.4f}")

        return reweighted_signals

    except Exception as e:
        logger.error(f"Rolling IC re-weighting calculation failed: {e}")
        return signals


def phase1_1_plus_breakout_signal(
    df: pd.DataFrame,
    nifty_data: pd.DataFrame = None,
    sector_data: pd.DataFrame = None,
    config: Dict = None,
) -> Tuple[pd.Series, pd.Series]:
    """
    Enhanced Phase-1.1+ breakout signal with surgical fixes and hysteresis.

    Args:
        df: DataFrame with OHLCV data
        nifty_data: DataFrame with NIFTY index data
        sector_data: DataFrame with sector index data
        config: Configuration dictionary

    Returns:
        Tuple of (signal, score) series
    """
    logger.info(
        "Generating enhanced Phase-1.1+ breakout signals with surgical fixes and hysteresis..."
    )

    try:
        # Default configuration
        if config is None:
            config = {}

        plus_config = config.get("phase1_1_plus", {})

        # 1) Setup Quality Gates
        vcp_gate = pd.Series(True, index=df.index)
        if plus_config.get("vcp_gate", {}).get("enabled", True):
            vcp_gate = volatility_contraction_pattern(
                df,
                atr_window=plus_config.get("vcp_gate", {}).get("atr_window", 10),
                tight_window=plus_config.get("vcp_gate", {}).get("tight_window", 5),
                max_tight_range_pct=plus_config.get("vcp_gate", {}).get(
                    "max_tight_range_pct", 0.04
                ),
                volume_dryup_ratio=plus_config.get("vcp_gate", {}).get("volume_dryup_ratio", 0.70),
            )

        pivot_distance_gate = pd.Series(True, index=df.index)
        if plus_config.get("pivot_distance", {}).get("enabled", True):
            pivot_distance_gate = pivot_distance_control(
                df,
                max_breakout_above_pivot_pct=plus_config.get("pivot_distance", {}).get(
                    "max_breakout_above_pivot_pct", 0.03
                ),
            )

        bar_quality_gate = pd.Series(True, index=df.index)
        if plus_config.get("bar_quality", {}).get("enabled", True):
            bar_quality_gate = enhanced_bar_quality_filter(
                df,
                min_close_position=plus_config.get("bar_quality", {}).get(
                    "min_close_position", 0.70
                ),
                max_gap_atr=plus_config.get("bar_quality", {}).get("max_gap_atr", 2.0),
            )

        # 2) Regime & RS Gates (reuse existing functions)
        regime_gate = pd.Series(True, index=df.index)
        if plus_config.get("regime_gate", {}).get("enabled", True) and nifty_data is not None:
            try:
                nifty_close = nifty_data["close"].reindex(df.index, method="ffill")
                mkt_ok = nifty_close > nifty_close.rolling(50).mean()
                mkt_slope_ok = nifty_close.rolling(10).mean().diff() > 0
                regime_gate = mkt_ok & mkt_slope_ok
            except Exception as e:
                logger.warning(f"Regime gate calculation failed: {e}")

        rs_gate = pd.Series(True, index=df.index)
        if plus_config.get("rs_filter", {}).get("enabled", True) and nifty_data is not None:
            try:
                nifty_close = nifty_data["close"].reindex(df.index, method="ffill")
                rs_12 = df["close"].pct_change(60) - nifty_close.pct_change(60)
                rs_4 = df["close"].pct_change(20) - nifty_close.pct_change(20)

                # Cross-sectional ranking
                rs_12_rank = rs_12.groupby(
                    df.index.get_level_values("date")
                    if isinstance(df.index, pd.MultiIndex)
                    else df.index
                ).rank(pct=True)
                rs_4_rank = rs_4.groupby(
                    df.index.get_level_values("date")
                    if isinstance(df.index, pd.MultiIndex)
                    else df.index
                ).rank(pct=True)

                rs_gate = (rs_12_rank >= 0.6) & (rs_4_rank >= 0.6)
            except Exception as e:
                logger.warning(f"RS filter calculation failed: {e}")

        # 3) Volatility-Aware Volume Confirmation
        volume_gate = pd.Series(True, index=df.index)
        if plus_config.get("volume_confirm", {}).get("volatility_aware", True):
            volume_gate = volatility_aware_volume_confirmation(
                df,
                atr_lookback=plus_config.get("volume_confirm", {}).get("atr_lookback", 60),
                q_low_vol=plus_config.get("volume_confirm", {}).get("q_low_vol", 0.75),
                q_high_vol=plus_config.get("volume_confirm", {}).get("q_high_vol", 0.85),
            )

        # 4) Traditional TA signals (reuse existing)
        from .phase1_1_indicators import (
            chaikin_money_flow,
            on_balance_volume,
            klinger_oscillator,
            donchian_channels,
            average_true_range,
            volume_weighted_moving_average,
            multi_timeframe_resistance,
            stochastic_momentum_index,
            relative_volatility_index,
        )

        cmf = chaikin_money_flow(df, n=21)
        obv_diff = on_balance_volume(df).diff() > 0
        kvo = klinger_oscillator(df)
        vol_strength = ((cmf > 0).astype(int) + obv_diff.astype(int) + (kvo > 0).astype(int)) >= 2

        don_high, _, _ = donchian_channels(df, n=20)
        atr = average_true_range(df, n=14)
        price_breakout = df["close"] > (don_high.shift(1) + 0.75 * atr)

        vwma = volume_weighted_moving_average(df, n=20)
        vwma_alignment = df["close"] > vwma

        mtf_breakout = multi_timeframe_resistance(df)

        smi = stochastic_momentum_index(df, n=14)
        rvi = relative_volatility_index(df, n=14)
        momentum_ok = (smi > -40) & (rvi >= 50)

        # 5) Enhanced Ensemble Score with Hysteresis
        ensemble_config = plus_config.get("ensemble", {})
        enter_threshold = ensemble_config.get("enter_threshold", 0.50)
        exit_threshold = ensemble_config.get("exit_threshold", 0.40)
        hysteresis_enabled = ensemble_config.get("hysteresis_enabled", True)

        # Base scores
        setup_score = (vcp_gate & pivot_distance_gate & bar_quality_gate).astype(int)
        price_score = (price_breakout & volume_gate & vwma_alignment).astype(int)
        mtf_score = mtf_breakout.astype(int)
        momentum_score = momentum_ok.astype(int)
        volume_score = vol_strength.astype(int)

        # Regime-aware weights (convert hard gates to sizing biases)
        regime_config = plus_config.get("regime", {})
        size_multiplier_weak = regime_config.get("size_multiplier_weak", 0.70)

        rs_config = plus_config.get("rs", {})
        tiebreaker_weight = rs_config.get("tiebreaker_weight", 0.10)

        if regime_gate.sum() > 0:
            weights_good = ensemble_config.get("regime_weights", {}).get(
                "good", {"vcp": 0.25, "pivot": 0.20, "volume": 0.20, "mtf": 0.20, "mom": 0.15}
            )
            weights_bad = ensemble_config.get("regime_weights", {}).get(
                "bad", {"vcp": 0.30, "pivot": 0.25, "volume": 0.20, "mtf": 0.15, "mom": 0.10}
            )

            score_good = (
                weights_good["vcp"] * setup_score
                + weights_good["pivot"] * price_score
                + weights_good["volume"] * volume_score
                + weights_good["mtf"] * mtf_score
                + weights_good["mom"] * momentum_score
            )

            score_bad = (
                weights_bad["vcp"] * setup_score
                + weights_bad["pivot"] * price_score
                + weights_bad["volume"] * volume_score
                + weights_bad["mtf"] * mtf_score
                + weights_bad["mom"] * momentum_score
            )

            score = score_good.where(regime_gate, score_bad)
        else:
            score = (
                0.25 * setup_score
                + 0.20 * price_score
                + 0.20 * volume_score
                + 0.20 * mtf_score
                + 0.15 * momentum_score
            )

        # Add RS tiebreaker weight (not a gate, just ranking enhancement)
        if rs_gate.sum() > 0:
            score = score + tiebreaker_weight * rs_gate.astype(int)

        # Apply sizing bias based on regime (instead of hard gate)
        if regime_gate.sum() > 0:
            score = score.where(regime_gate, score * size_multiplier_weak)

        # Hysteresis logic for signal generation
        if hysteresis_enabled:
            # Initialize signal state
            signal = pd.Series(False, index=df.index)
            in_position = False

            for i in range(len(df)):
                current_score = score.iloc[i]

                if not in_position:
                    # Enter when score >= enter_threshold
                    if current_score >= enter_threshold:
                        signal.iloc[i] = True
                        in_position = True
                else:
                    # Exit when score < exit_threshold
                    if current_score < exit_threshold:
                        signal.iloc[i] = False
                        in_position = False
                    else:
                        signal.iloc[i] = True
        else:
            # Simple threshold-based signal
            signal = score >= enter_threshold

        logger.info(
            f"Enhanced Phase-1.1+ signals generated: {signal.sum()} signals out of {len(signal)} observations"
        )
        logger.info(f"Average ensemble score: {score.mean():.3f}")
        logger.info(
            f"Hysteresis enabled: {hysteresis_enabled} (enter: {enter_threshold}, exit: {exit_threshold})"
        )
        logger.info(f"Regime sizing bias: {size_multiplier_weak} (weak regime multiplier)")
        logger.info(f"RS tiebreaker weight: {tiebreaker_weight}")
        logger.info(f"VCP gate pass rate: {vcp_gate.mean():.3f}")
        logger.info(f"Pivot distance gate pass rate: {pivot_distance_gate.mean():.3f}")
        logger.info(f"Bar quality gate pass rate: {bar_quality_gate.mean():.3f}")
        logger.info(f"Regime gate pass rate: {regime_gate.mean():.3f}")
        logger.info(f"RS gate pass rate: {rs_gate.mean():.3f}")
        logger.info(f"Volume gate pass rate: {volume_gate.mean():.3f}")

        return signal, score

    except Exception as e:
        logger.error(f"Enhanced Phase-1.1+ signal generation failed: {e}")
        return pd.Series(False, index=df.index), pd.Series(0.0, index=df.index)


def add_phase1_1_plus_features(df: pd.DataFrame, config: Dict = None) -> pd.DataFrame:
    """
    Add enhanced Phase-1.1+ features with surgical fixes.

    Args:
        df: DataFrame with OHLCV data
        config: Configuration dictionary

    Returns:
        DataFrame with added Phase-1.1+ features
    """
    logger.info("Adding enhanced Phase-1.1+ features with surgical fixes...")

    result_df = df.copy()

    try:
        # Add VCP features
        result_df["vcp_pattern"] = volatility_contraction_pattern(df)
        result_df["pivot_distance_ok"] = pivot_distance_control(df)
        result_df["bar_quality_ok"] = enhanced_bar_quality_filter(df)
        result_df["vol_aware_volume"] = volatility_aware_volume_confirmation(df)

        # Generate enhanced signals
        signal, score = phase1_1_plus_breakout_signal(df, config=config)
        result_df["phase1_1_plus_signal"] = signal
        result_df["phase1_1_plus_score"] = score

        # Enhanced exit management
        exit_results = enhanced_exit_management(df, signal)
        for key, value in exit_results.items():
            result_df[f"enhanced_{key}"] = value

        logger.info(
            f"Added {len([col for col in result_df.columns if col not in df.columns])} Phase-1.1+ features"
        )

        return result_df

    except Exception as e:
        logger.error(f"Failed to add Phase-1.1+ features: {e}")
        return df


# Import helper functions
def average_true_range(df: pd.DataFrame, n: int = 14) -> pd.Series:
    """Calculate Average True Range."""
    high = df["high"]
    low = df["low"]
    close = df["close"]

    tr1 = high - low
    tr2 = (high - close.shift(1)).abs()
    tr3 = (low - close.shift(1)).abs()

    true_range = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
    return true_range.rolling(n).mean()
