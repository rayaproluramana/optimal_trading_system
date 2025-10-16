#!/usr/bin/env python3
"""
Exposure Enhancement Strategies
===============================

Implements various strategies to improve portfolio exposure coverage and Sharpe ratio.
"""

import pandas as pd
import numpy as np
import logging
from typing import Dict, Optional, Tuple
from core_functionality.datetime_utils import to_trade_date

logger = logging.getLogger(__name__)


class ExposureEnhancer:
    """Enhances portfolio exposure through various strategies."""

    def __init__(
        self,
        decay_half_life: int = 3,
        min_holding_period: int = 5,
        weight_floor_bps: float = 5.0,
        vol_target_annual: float = 0.12,
        turnover_cap_pct: float = 0.25,
    ):
        """
        Initialize exposure enhancer.

        Args:
            decay_half_life: EMA half-life for position decay (days)
            min_holding_period: Minimum holding period (days)
            weight_floor_bps: Minimum weight per position (basis points)
            vol_target_annual: Target annualized volatility
            turnover_cap_pct: Maximum daily turnover (as % of gross exposure)
        """
        self.decay_half_life = decay_half_life
        self.min_holding_period = min_holding_period
        self.weight_floor_bps = weight_floor_bps / 10000  # Convert bps to decimal
        self.vol_target_annual = vol_target_annual
        self.turnover_cap_pct = turnover_cap_pct

        logger.info(
            f"ExposureEnhancer initialized: decay={decay_half_life}d, floor={weight_floor_bps}bps, vol_target={vol_target_annual:.1%}"
        )

    def apply_carry_decay(self, weights_wide: pd.DataFrame) -> pd.DataFrame:
        """
        Apply position carry/decay to maintain exposure continuity.

        W_t = decay * W_{t-1} + new_weights
        """
        logger.info(f"Applying carry decay with half-life {self.decay_half_life} days")

        # Calculate decay factor
        decay_factor = np.exp(-np.log(2) / self.decay_half_life)

        # Initialize result with first day
        result = weights_wide.copy()

        # Apply decay recursively
        for i in range(1, len(weights_wide)):
            prev_weights = result.iloc[i - 1] * decay_factor
            new_weights = weights_wide.iloc[i]

            # Combine decayed previous weights with new weights
            result.iloc[i] = prev_weights + new_weights

        logger.info(
            f"Carry decay applied: mean gross exposure {result.abs().sum(axis=1).mean():.3f}"
        )
        return result

    def apply_min_holding_period(self, weights_wide: pd.DataFrame) -> pd.DataFrame:
        """
        Apply minimum holding period to reduce turnover.
        """
        logger.info(f"Applying minimum holding period of {self.min_holding_period} days")

        result = weights_wide.copy()

        # For each position, maintain it for minimum holding period
        for col in weights_wide.columns:
            series = weights_wide[col]
            new_series = series.copy()

            # Track when positions were opened
            position_open_date = None

            for i, weight in enumerate(series):
                if abs(weight) > 1e-6:  # Position opened
                    if position_open_date is None:
                        position_open_date = i
                    # Keep position if within holding period
                    if i - position_open_date < self.min_holding_period:
                        new_series.iloc[i] = series.iloc[position_open_date]
                else:  # Position closed
                    position_open_date = None

            result[col] = new_series

        logger.info(
            f"Min holding period applied: mean gross exposure {result.abs().sum(axis=1).mean():.3f}"
        )
        return result

    def apply_weight_floor(self, weights_wide: pd.DataFrame) -> pd.DataFrame:
        """
        Apply weight floor and normalize to maintain target gross exposure.
        """
        logger.info(f"Applying weight floor of {self.weight_floor_bps:.4f} and normalization")

        result = weights_wide.copy()

        # Apply floor to active positions
        for col in weights_wide.columns:
            series = weights_wide[col]
            # Only apply floor to positions that are already active
            active_mask = series.abs() > 1e-6
            if active_mask.any():
                # Apply floor while preserving sign
                series_floor = series.copy()
                series_floor[active_mask] = np.sign(series[active_mask]) * np.maximum(
                    abs(series[active_mask]), self.weight_floor_bps
                )
                result[col] = series_floor

        # Normalize to maintain target gross exposure
        daily_gross = result.abs().sum(axis=1)
        target_gross = 1.0  # Target 100% gross exposure

        # Only normalize if we have non-zero gross exposure
        non_zero_mask = daily_gross > 1e-6
        if non_zero_mask.any():
            scaling_factor = target_gross / daily_gross[non_zero_mask]
            result.loc[non_zero_mask] = result.loc[non_zero_mask].mul(scaling_factor, axis=0)

        logger.info(
            f"Weight floor applied: mean gross exposure {result.abs().sum(axis=1).mean():.3f}"
        )
        return result

    def apply_vol_targeting(
        self, weights_wide: pd.DataFrame, returns_wide: pd.DataFrame
    ) -> pd.DataFrame:
        """
        Apply volatility targeting to scale positions based on recent volatility.
        """
        logger.info(f"Applying volatility targeting with target {self.vol_target_annual:.1%}")

        result = weights_wide.copy()

        # Calculate rolling volatility (20-day lookback)
        lookback = min(20, len(returns_wide))
        if lookback < 5:
            logger.warning("Insufficient data for volatility targeting, skipping")
            return result

        # Calculate portfolio volatility
        portfolio_returns = (weights_wide * returns_wide).sum(axis=1)
        rolling_vol = portfolio_returns.rolling(window=lookback).std() * np.sqrt(252)  # Annualized

        # Calculate scaling factor
        vol_scaling = self.vol_target_annual / rolling_vol

        # Apply scaling, but cap extreme adjustments
        vol_scaling = vol_scaling.clip(0.5, 2.0)  # Cap between 0.5x and 2x

        # Scale weights
        result = result.mul(vol_scaling, axis=0)

        logger.info(f"Volatility targeting applied: mean scaling factor {vol_scaling.mean():.3f}")
        return result

    def apply_turnover_cap(self, weights_wide: pd.DataFrame) -> pd.DataFrame:
        """
        Apply turnover cap to limit excessive trading.
        """
        logger.info(f"Applying turnover cap of {self.turnover_cap_pct:.1%}")

        result = weights_wide.copy()

        # Calculate daily turnover
        turnover = weights_wide.diff().abs().sum(axis=1)

        # Calculate gross exposure
        gross_exposure = weights_wide.abs().sum(axis=1)

        # Calculate turnover as % of gross exposure
        turnover_pct = turnover / gross_exposure.clip(lower=1e-6)

        # Find days where turnover exceeds cap
        excess_turnover_mask = turnover_pct > self.turnover_cap_pct

        if excess_turnover_mask.any():
            logger.info(f"Turnover cap triggered on {excess_turnover_mask.sum()} days")

            # For excess turnover days, reduce position changes
            for i in excess_turnover_mask[excess_turnover_mask].index:
                if i > 0:  # Skip first day
                    prev_weights = result.iloc[i - 1]
                    target_weights = weights_wide.iloc[i]

                    # Calculate allowed change
                    max_change = gross_exposure.iloc[i] * self.turnover_cap_pct

                    # Limit changes to max_change
                    weight_change = target_weights - prev_weights
                    change_magnitude = weight_change.abs().sum()

                    if change_magnitude > max_change:
                        scaling_factor = max_change / change_magnitude
                        limited_change = weight_change * scaling_factor
                        result.iloc[i] = prev_weights + limited_change

        logger.info(f"Turnover cap applied: mean turnover {turnover.mean():.3f}")
        return result

    def enhance_exposure(
        self,
        weights_wide: pd.DataFrame,
        returns_wide: Optional[pd.DataFrame] = None,
        strategies: list = None,
    ) -> pd.DataFrame:
        """
        Apply multiple exposure enhancement strategies.

        Args:
            weights_wide: Portfolio weights (wide format)
            returns_wide: Returns data (wide format) for vol targeting
            strategies: List of strategies to apply ['carry', 'holding', 'floor', 'vol', 'turnover']

        Returns:
            Enhanced weights
        """
        if strategies is None:
            strategies = ["carry", "holding", "floor", "turnover"]

        logger.info(f"Applying exposure enhancement strategies: {strategies}")

        result = weights_wide.copy()

        # Apply strategies in sequence
        if "carry" in strategies:
            result = self.apply_carry_decay(result)

        if "holding" in strategies:
            result = self.apply_min_holding_period(result)

        if "floor" in strategies:
            result = self.apply_weight_floor(result)

        if "vol" in strategies and returns_wide is not None:
            result = self.apply_vol_targeting(result, returns_wide)

        if "turnover" in strategies:
            result = self.apply_turnover_cap(result)

        # Final diagnostics
        original_coverage = (weights_wide.abs().sum(axis=1) > 1e-6).mean()
        enhanced_coverage = (result.abs().sum(axis=1) > 1e-6).mean()

        logger.info(f"Exposure enhancement complete:")
        logger.info(f"  Original coverage: {original_coverage:.1%}")
        logger.info(f"  Enhanced coverage: {enhanced_coverage:.1%}")
        logger.info(f"  Coverage improvement: {enhanced_coverage - original_coverage:.1%}")

        return result


def create_exposure_enhancer(config: Dict) -> ExposureEnhancer:
    """Create ExposureEnhancer from configuration."""
    return ExposureEnhancer(
        decay_half_life=config.get("decay_half_life", 3),
        min_holding_period=config.get("min_holding_period", 5),
        weight_floor_bps=config.get("weight_floor_bps", 5.0),
        vol_target_annual=config.get("vol_target_annual", 0.12),
        turnover_cap_pct=config.get("turnover_cap_pct", 0.25),
    )
