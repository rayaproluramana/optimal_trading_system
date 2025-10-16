"""
Phase-1.1 TA-Only Indicators
============================

Advanced technical indicators for improved signal quality while staying TA-only.
Implements volume-strength trio, buffered breakouts, and multi-timeframe analysis.
"""

import numpy as np
import pandas as pd
from typing import Tuple, Dict, Any
import logging

logger = logging.getLogger(__name__)


def chaikin_money_flow(df: pd.DataFrame, n: int = 21) -> pd.Series:
    """
    Calculate Chaikin Money Flow (CMF).

    CMF = Sum of (Volume * Money Flow Multiplier) / Sum of Volume
    Money Flow Multiplier = ((Close - Low) - (High - Close)) / (High - Low)

    Args:
        df: DataFrame with OHLCV data
        n: Period for calculation

    Returns:
        CMF series
    """
    high = df["high"]
    low = df["low"]
    close = df["close"]
    volume = df["volume"]

    # Money Flow Multiplier
    mfm = ((close - low) - (high - close)) / (high - low)
    mfm = mfm.fillna(0)  # Handle division by zero

    # Money Flow Volume
    mfv = mfm * volume

    # CMF calculation
    cmf = mfv.rolling(n).sum() / volume.rolling(n).sum()

    return cmf.fillna(0)


def on_balance_volume(df: pd.DataFrame) -> pd.Series:
    """
    Calculate On-Balance Volume (OBV).

    OBV = Previous OBV + Volume (if Close > Previous Close)
         Previous OBV - Volume (if Close < Previous Close)
         Previous OBV (if Close = Previous Close)

    Args:
        df: DataFrame with OHLCV data

    Returns:
        OBV series
    """
    close = df["close"]
    volume = df["volume"]

    # Calculate price change direction
    price_change = close.diff()

    # Calculate OBV
    obv = np.where(price_change > 0, volume, np.where(price_change < 0, -volume, 0))

    obv_series = pd.Series(obv, index=df.index).cumsum()

    return obv_series


def klinger_oscillator(df: pd.DataFrame, fast: int = 34, slow: int = 55) -> pd.Series:
    """
    Calculate Klinger Volume Oscillator.

    KO = EMA(VF, fast) - EMA(VF, slow)
    VF = Volume * Trend * Strength
    Trend = +1 if High + Low + Close > Previous High + Low + Close, else -1
    Strength = |High - Low|

    Args:
        df: DataFrame with OHLCV data
        fast: Fast EMA period
        slow: Slow EMA period

    Returns:
        Klinger Oscillator series
    """
    high = df["high"]
    low = df["low"]
    close = df["close"]
    volume = df["volume"]

    # Calculate trend
    hl_sum = high + low + close
    trend = np.where(hl_sum > hl_sum.shift(1), 1, -1)

    # Calculate strength
    strength = abs(high - low)

    # Calculate Volume Force (VF)
    vf = volume * trend * strength

    # Calculate Klinger Oscillator
    ko = vf.ewm(span=fast).mean() - vf.ewm(span=slow).mean()

    return ko.fillna(0)


def donchian_channels(df: pd.DataFrame, n: int = 20) -> Tuple[pd.Series, pd.Series, pd.Series]:
    """
    Calculate Donchian Channels.

    Args:
        df: DataFrame with OHLCV data
        n: Period for calculation

    Returns:
        Tuple of (high_channel, low_channel, middle_channel)
    """
    high = df["high"]
    low = df["low"]

    high_channel = high.rolling(n).max()
    low_channel = low.rolling(n).min()
    middle_channel = (high_channel + low_channel) / 2

    return high_channel, low_channel, middle_channel


def average_true_range(df: pd.DataFrame, n: int = 14) -> pd.Series:
    """
    Calculate Average True Range (ATR).

    Args:
        df: DataFrame with OHLCV data
        n: Period for calculation

    Returns:
        ATR series
    """
    high = df["high"]
    low = df["low"]
    close = df["close"]

    # Calculate True Range
    tr1 = high - low
    tr2 = abs(high - close.shift(1))
    tr3 = abs(low - close.shift(1))

    tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)

    # Calculate ATR
    atr = tr.rolling(n).mean()

    return atr.fillna(0)


def volume_weighted_moving_average(df: pd.DataFrame, n: int = 20) -> pd.Series:
    """
    Calculate Volume Weighted Moving Average (VWMA).

    VWMA = Sum(Price * Volume) / Sum(Volume)

    Args:
        df: DataFrame with OHLCV data
        n: Period for calculation

    Returns:
        VWMA series
    """
    close = df["close"]
    volume = df["volume"]

    vwma = (close * volume).rolling(n).sum() / volume.rolling(n).sum()

    return vwma.fillna(close)


def stochastic_momentum_index(df: pd.DataFrame, n: int = 14, d: int = 3) -> pd.Series:
    """
    Calculate Stochastic Momentum Index (SMI).

    Args:
        df: DataFrame with OHLCV data
        n: Period for calculation
        d: Smoothing period

    Returns:
        SMI series
    """
    high = df["high"]
    low = df["low"]
    close = df["close"]

    # Calculate highest high and lowest low
    hh = high.rolling(n).max()
    ll = low.rolling(n).min()

    # Calculate midpoint
    midpoint = (hh + ll) / 2

    # Calculate SMI
    smi = ((close - midpoint) / (hh - ll)) * 100
    smi = smi.rolling(d).mean()

    return smi.fillna(50)


def relative_volatility_index(df: pd.DataFrame, n: int = 14) -> pd.Series:
    """
    Calculate Relative Volatility Index (RVI).

    Args:
        df: DataFrame with OHLCV data
        n: Period for calculation

    Returns:
        RVI series
    """
    close = df["close"]

    # Calculate price changes
    price_change = close.diff()

    # Calculate volatility (standard deviation)
    volatility = price_change.rolling(n).std()

    # Calculate RVI
    rvi = volatility.rolling(n).mean() / volatility.rolling(n).mean().rolling(n).mean()
    rvi = rvi * 100

    return rvi.fillna(50)


def multi_timeframe_resistance(df: pd.DataFrame, weekly_lookback: int = 25) -> pd.Series:
    """
    Calculate multi-timeframe resistance levels.

    Args:
        df: DataFrame with OHLCV data
        weekly_lookback: Lookback period for weekly high (default ~5 trading weeks)

    Returns:
        Boolean series indicating if close > weekly high
    """
    high = df["high"]
    close = df["close"]

    # Calculate weekly high (approximated from daily data)
    weekly_high = high.rolling(weekly_lookback).max().shift(1)

    # Check if current close breaks weekly resistance
    mtf_breakout = close > weekly_high

    return mtf_breakout.fillna(False)


def phase1_1_breakout_signal(
    df: pd.DataFrame,
    nifty_data: pd.DataFrame = None,
    sector_data: pd.DataFrame = None,
    donchian_period: int = 20,
    atr_period: int = 14,
    atr_multiplier: float = 0.75,
    volume_percentile: float = 0.8,
    vwma_period: int = 20,
    cmf_period: int = 21,
    weekly_lookback: int = 25,
    smi_period: int = 14,
    rvi_period: int = 14,
    ensemble_threshold: float = 0.6,
    # New parameters for enhanced filtering
    enable_regime_gate: bool = True,
    enable_rs_filter: bool = True,
    enable_quality_filter: bool = True,
    enable_volatility_aware_volume: bool = True,
    enable_regime_aware_weights: bool = True,
) -> Tuple[pd.Series, pd.Series]:
    """
    Generate enhanced Phase-1.1 breakout signal with regime-aware filtering.

    Args:
        df: DataFrame with OHLCV data
        nifty_data: DataFrame with NIFTY index data for regime gating
        sector_data: DataFrame with sector index data for regime gating
        donchian_period: Period for Donchian channels
        atr_period: Period for ATR calculation
        atr_multiplier: ATR multiplier for buffered breakout
        volume_percentile: Volume percentile threshold
        vwma_period: Period for VWMA calculation
        cmf_period: Period for CMF calculation
        weekly_lookback: Lookback for multi-timeframe analysis
        smi_period: Period for SMI calculation
        rvi_period: Period for RVI calculation
        ensemble_threshold: Threshold for ensemble score
        enable_regime_gate: Enable market/sector regime filtering
        enable_rs_filter: Enable relative strength filtering
        enable_quality_filter: Enable breakout quality filtering
        enable_volatility_aware_volume: Enable volatility-aware volume confirmation
        enable_regime_aware_weights: Enable regime-aware ensemble weights

    Returns:
        Tuple of (signal, score) series
    """
    logger.info("Generating enhanced Phase-1.1 breakout signals with regime-aware filtering...")

    # 1. Regime Gates (Market & Sector)
    regime_gate = pd.Series(True, index=df.index)  # Default to True if no regime data
    if enable_regime_gate and nifty_data is not None:
        try:
            # Market regime: NIFTY close > 50DMA and 10DMA slope > 0
            nifty_close = nifty_data["close"].reindex(df.index, method="ffill")
            mkt_ok = nifty_close > nifty_close.rolling(50).mean()
            mkt_slope_ok = nifty_close.rolling(10).mean().diff() > 0

            # Sector regime (if available)
            sector_ok = pd.Series(True, index=df.index)
            if sector_data is not None:
                sector_close = sector_data["close"].reindex(df.index, method="ffill")
                sector_ok = sector_close > sector_close.rolling(50).mean()

            regime_gate = mkt_ok & mkt_slope_ok & sector_ok
            logger.info(f"Regime gate: {regime_gate.sum()}/{len(regime_gate)} days passed")
        except Exception as e:
            logger.warning(f"Regime gate calculation failed: {e}")

    # 2. Relative Strength Filter
    rs_gate = pd.Series(True, index=df.index)  # Default to True if no RS data
    if enable_rs_filter and nifty_data is not None:
        try:
            nifty_close = nifty_data["close"].reindex(df.index, method="ffill")

            # 12-week and 4-week RS vs NIFTY
            rs_12 = df["close"].pct_change(60) - nifty_close.pct_change(60)
            rs_4 = df["close"].pct_change(20) - nifty_close.pct_change(20)

            # Cross-sectional ranking (PIT-safe)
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
            logger.info(f"RS gate: {rs_gate.sum()}/{len(rs_gate)} observations passed")
        except Exception as e:
            logger.warning(f"RS filter calculation failed: {e}")

    # 3. Volume Strength Gate (2 of 3)
    cmf = chaikin_money_flow(df, n=cmf_period)
    obv_diff = on_balance_volume(df).diff() > 0
    kvo = klinger_oscillator(df)

    vol_gate = ((cmf > 0).astype(int) + obv_diff.astype(int) + (kvo > 0).astype(int)) >= 2

    # 4. Donchian + ATR Buffered Breakout
    don_high, _, _ = donchian_channels(df, n=donchian_period)
    atr = average_true_range(df, n=atr_period)

    price_breakout = df["close"] > (don_high.shift(1) + atr_multiplier * atr)

    # 5. Enhanced Volume Confirmation (Volatility-Aware)
    if enable_volatility_aware_volume:
        try:
            # Volatility regime detection
            vol_regime = atr > atr.rolling(60).median()

            # Dynamic volume thresholds based on volatility regime
            vol_q_low = (
                df["volume"].rolling(20).apply(lambda x: x.rank().iloc[-1] / len(x), raw=False)
            )
            vol_q_high = (
                df["volume"].rolling(20).apply(lambda x: x.rank().iloc[-1] / len(x), raw=False)
            )

            vol_confirmation = vol_q_low.where(~vol_regime, vol_q_high) >= volume_percentile
            logger.info(
                f"Volatility-aware volume: {vol_confirmation.sum()}/{len(vol_confirmation)} observations passed"
            )
        except Exception as e:
            logger.warning(f"Volatility-aware volume calculation failed: {e}")
            # Fallback to standard volume confirmation
            volume_threshold = df["volume"].rolling(20).quantile(volume_percentile).shift(1)
            vol_confirmation = df["volume"] >= volume_threshold
    else:
        # Standard volume confirmation (PIT-safe)
        volume_threshold = df["volume"].rolling(20).quantile(volume_percentile).shift(1)
        vol_confirmation = df["volume"] >= volume_threshold

    # 6. VWMA Alignment
    vwma = volume_weighted_moving_average(df, n=vwma_period)
    vwma_alignment = df["close"] > vwma

    # 7. Multi-timeframe Resistance Break
    mtf_breakout = multi_timeframe_resistance(df, weekly_lookback=weekly_lookback)

    # 8. Momentum Confirmers (non-blocking)
    smi = stochastic_momentum_index(df, n=smi_period)
    rvi = relative_volatility_index(df, n=rvi_period)

    smi_ok = smi > -40  # Neutral-or-better zone
    rvi_ok = rvi >= 50  # Neutral-or-better zone

    # 9. Breakout Quality Filter
    quality_gate = pd.Series(True, index=df.index)  # Default to True
    if enable_quality_filter:
        try:
            # Upper-range close: close >= low + 0.7*(high-low)
            upper_close = df["close"] >= df["low"] + 0.7 * (df["high"] - df["low"])

            # No exhaustion gap: if gap_up > 2*ATR and close < (low+high)/2 → reject
            gap_up = (df["open"] - df["close"].shift(1)).abs()
            big_gap = gap_up / atr > 2
            no_exhaustion = ~(big_gap & (df["close"] < (df["low"] + df["high"]) / 2))

            # 1-day confirmation: next day holds above breakout level
            confirm = df["close"].shift(-1) > don_high.shift(1)

            quality_gate = upper_close & no_exhaustion & confirm
            logger.info(
                f"Quality gate: {quality_gate.sum()}/{len(quality_gate)} observations passed"
            )
        except Exception as e:
            logger.warning(f"Quality filter calculation failed: {e}")

    # 10. Regime-Aware Ensemble Score
    base_score = (price_breakout & vol_confirmation & vwma_alignment).astype(int)
    mtf_score = mtf_breakout.astype(int)
    mom_score = (smi_ok & rvi_ok).astype(int)
    vol_score = vol_gate.astype(int)

    if enable_regime_aware_weights:
        # Good regime weights
        score_good = 0.30 * base_score + 0.25 * mtf_score + 0.20 * mom_score + 0.25 * vol_score

        # Bad regime weights (tilt toward MTF/RS/quality)
        score_bad = 0.15 * base_score + 0.40 * mtf_score + 0.20 * mom_score + 0.25 * vol_score

        score = score_good.where(regime_gate, score_bad)
    else:
        # Standard ensemble score
        score = 0.30 * base_score + 0.25 * mtf_score + 0.20 * mom_score + 0.25 * vol_score

    # 11. Final Signal (All Gates Must Pass)
    signal = (score >= ensemble_threshold) & regime_gate & rs_gate & quality_gate

    logger.info(
        f"Enhanced Phase-1.1 signals generated: {signal.sum()} signals out of {len(signal)} observations"
    )
    logger.info(f"Average ensemble score: {score.mean():.3f}")
    logger.info(f"Regime gate pass rate: {regime_gate.mean():.3f}")
    logger.info(f"RS gate pass rate: {rs_gate.mean():.3f}")
    logger.info(f"Quality gate pass rate: {quality_gate.mean():.3f}")

    return signal, score


def add_phase1_1_features(df: pd.DataFrame, enable_exit_management: bool = True) -> pd.DataFrame:
    """
    Add enhanced Phase-1.1 features to the DataFrame with exit management.

    Args:
        df: DataFrame with OHLCV data
        enable_exit_management: Whether to include exit management features

    Returns:
        DataFrame with added Phase-1.1 features and exit management
    """
    logger.info("Adding enhanced Phase-1.1 TA features with exit management...")

    result_df = df.copy()

    # Add individual indicators
    result_df["cmf_21"] = chaikin_money_flow(df, n=21)
    result_df["obv"] = on_balance_volume(df)
    result_df["obv_diff"] = result_df["obv"].diff() > 0
    result_df["klinger_osc"] = klinger_oscillator(df)

    # Donchian channels
    don_high, don_low, don_mid = donchian_channels(df, n=20)
    result_df["donchian_high"] = don_high
    result_df["donchian_low"] = don_low
    result_df["donchian_mid"] = don_mid

    # ATR
    result_df["atr_14"] = average_true_range(df, n=14)

    # VWMA
    result_df["vwma_20"] = volume_weighted_moving_average(df, n=20)

    # Multi-timeframe
    result_df["mtf_resistance"] = multi_timeframe_resistance(df)

    # Momentum indicators
    result_df["smi_14"] = stochastic_momentum_index(df, n=14)
    result_df["rvi_14"] = relative_volatility_index(df, n=14)

    # Generate enhanced Phase-1.1 signal
    signal, score = phase1_1_breakout_signal(df)
    result_df["phase1_1_signal"] = signal
    result_df["phase1_1_score"] = score

    # Add exit management features if enabled
    if enable_exit_management:
        try:
            from core_functionality.exit_management import integrate_exit_management

            # Create dummy sector mapping (would be provided by actual sector data)
            sector_mapping = {}
            if isinstance(df.index, pd.MultiIndex):
                symbols = df.index.get_level_values(0).unique()
            else:
                symbols = [df.index.name] if df.index.name else ["UNKNOWN"]

            for symbol in symbols:
                if isinstance(symbol, tuple):
                    symbol_name = symbol[0]
                else:
                    symbol_name = symbol
                sector_mapping[symbol_name] = "Others"  # Default sector

            # Integrate exit management
            exit_results = integrate_exit_management(df, signal, score, sector_mapping)

            # Add exit management features
            result_df["atr_exit"] = exit_results["atr_exits"]
            result_df["time_exit"] = exit_results["time_exits"]
            result_df["combined_exit"] = exit_results["combined_exits"]
            result_df["position_weight"] = exit_results["position_weights"]
            result_df["final_signal"] = exit_results["final_signals"]

            logger.info("Exit management features added successfully")

        except Exception as e:
            logger.error(f"Failed to add exit management features: {e}")
            logger.warning("Continuing without exit management features")

    logger.info(
        f"Added {len([col for col in result_df.columns if col not in df.columns])} Phase-1.1 features"
    )

    return result_df
