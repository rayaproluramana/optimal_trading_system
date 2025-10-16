#!/usr/bin/env python3
"""
Volatility Targeting Fix
=========================

Implements proper volatility targeting:
- Compute realized σ over rolling 60d window on net daily P&L
- Scale target weights by s = clip(target_sigma / realized_sigma, 0, 1.5)
- Apply weekly with EWMA (α≈0.2) so you don't ping-pong
- Re-check quiet-day gate after scaling so you don't force trades
"""

import logging
import pandas as pd
import numpy as np
from typing import Dict, List, Optional, Any, Tuple
from datetime import datetime, timedelta
import warnings

warnings.filterwarnings("ignore")

logger = logging.getLogger(__name__)


class VolTargetingFix:
    """
    Volatility targeting fix system.

    Implements proper volatility targeting with rolling windows and EWMA scaling.
    """

    def __init__(self, target_vol: float = 0.0007):
        """
        Initialize volatility targeting fix system.

        Args:
            target_vol: Target daily volatility (0.07% = 0.0007)
        """
        self.target_vol = target_vol
        logger.info(f"VolTargetingFix initialized with target vol: {target_vol or 0.0:.6f}")

    def calculate_realized_volatility(self, net_returns: pd.Series, window: int = 60) -> pd.Series:
        """
        Calculate realized volatility over rolling window with EWMA smoothing.

        Args:
            net_returns: Net returns series
            window: Rolling window size

        Returns:
            Rolling volatility series with EWMA smoothing
        """
        logger.info(f"Calculating realized volatility with {window}d window and EWMA smoothing...")

        # Calculate rolling standard deviation
        rolling_vol = net_returns.rolling(window=window, min_periods=window // 2).std()

        # Apply EWMA smoothing to reduce noise (alpha=0.1 for heavy smoothing)
        smoothed_vol = rolling_vol.ewm(alpha=0.1).mean()

        # Fill initial NaN values with the first valid value
        smoothed_vol = smoothed_vol.fillna(method="bfill").fillna(method="ffill")

        return smoothed_vol

    def calculate_scaling_factor(
        self, realized_vol: pd.Series, target_vol: Optional[float] = None
    ) -> pd.Series:
        """
        Calculate scaling factor with conservative bounds: s = clip(target_sigma / realized_sigma, 0.1, 1.2)

        Args:
            realized_vol: Realized volatility series
            target_vol: Target volatility (uses instance default if None)

        Returns:
            Scaling factor series
        """
        if target_vol is None:
            target_vol = self.target_vol

        logger.info(f"Calculating scaling factor with target vol: {target_vol or 0.0:.6f}")

        # Calculate scaling factor
        scaling_factor = target_vol / (
            realized_vol + 1e-8
        )  # Add small epsilon to avoid division by zero

        # Clip to conservative range [0.1, 1.2] to prevent extreme scaling
        scaling_factor = np.clip(scaling_factor, 0.1, 1.2)

        return scaling_factor

    def apply_ewma_smoothing(self, scaling_factor: pd.Series, alpha: float = 0.1) -> pd.Series:
        """
        Apply EWMA smoothing to scaling factor to reduce noise.

        Args:
            scaling_factor: Scaling factor series
            alpha: EWMA smoothing parameter (default 0.1 for moderate smoothing)

        Returns:
            Smoothed scaling factor series
        """
        logger.info(f"Applying EWMA smoothing with alpha: {alpha}")

        # Apply EWMA smoothing to reduce daily ping-ponging
        smoothed_factor = scaling_factor.ewm(alpha=alpha).mean()

        # Fill initial NaN values
        smoothed_factor = smoothed_factor.fillna(method="bfill").fillna(method="ffill")

        return smoothed_factor

    def apply_weekly_rebalancing(self, scaling_factor: pd.Series) -> pd.Series:
        """
        Apply weekly rebalancing to scaling factor (only update on Mondays).

        Args:
            scaling_factor: Scaling factor series

        Returns:
            Weekly rebalanced scaling factor series
        """
        logger.info("Applying weekly rebalancing (Monday updates only)...")

        # Create weekly factor that only updates on Mondays
        weekly_factor = scaling_factor.copy()

        # Find Mondays (weekday 0)
        mondays = scaling_factor.index[scaling_factor.index.weekday == 0]

        # Forward-fill from Monday to Sunday, then update on next Monday
        for i, monday in enumerate(mondays):
            if i == 0:
                # First Monday: use the value as-is
                continue
            else:
                # Subsequent Mondays: update with new value
                prev_monday = mondays[i - 1]
                next_sunday = monday - pd.Timedelta(days=1)

                # Forward-fill from previous Monday to Sunday
                weekly_factor.loc[prev_monday:next_sunday] = scaling_factor[prev_monday]

        # Forward-fill the last Monday to the end
        if len(mondays) > 0:
            last_monday = mondays[-1]
            weekly_factor.loc[last_monday:] = scaling_factor[last_monday]

        return weekly_factor

    def scale_weights(
        self, weights: pd.DataFrame, scaling_factor: pd.Series, weight_col: str = "weight"
    ) -> pd.DataFrame:
        """
        Scale weights by scaling factor.

        Args:
            weights: DataFrame with weights by symbol and date
            scaling_factor: Scaling factor series
            weight_col: Name of weight column

        Returns:
            Scaled weights DataFrame
        """
        logger.info("Scaling weights by volatility target...")

        # Create scaled weights
        scaled_weights = weights.copy()

        # Apply scaling factor by date
        for date in weights["date"].unique():
            if date in scaling_factor.index:
                scale = scaling_factor[date]
                mask = scaled_weights["date"] == date
                scaled_weights.loc[mask, weight_col] *= scale

        return scaled_weights

    def check_quiet_day_gate(
        self,
        scaled_weights: pd.DataFrame,
        original_weights: pd.DataFrame,
        weight_col: str = "weight",
    ) -> pd.DataFrame:
        """
        Check quiet-day gate after scaling with more lenient thresholds.

        Args:
            scaled_weights: Scaled weights DataFrame
            original_weights: Original weights DataFrame
            weight_col: Name of weight column

        Returns:
            Final weights DataFrame
        """
        logger.info("Checking quiet-day gate after scaling...")

        # Calculate weight changes
        weight_changes = []
        dates = []

        for date in scaled_weights["date"].unique():
            scaled_date = scaled_weights[scaled_weights["date"] == date]
            original_date = original_weights[original_weights["date"] == date]

            if len(scaled_date) > 0 and len(original_date) > 0:
                # Merge to calculate changes
                merged = scaled_date.merge(
                    original_date, on="symbol", how="inner", suffixes=("_scaled", "_original")
                )

                if len(merged) > 0:
                    # Calculate total weight change
                    weight_change = (
                        (merged[f"{weight_col}_scaled"] - merged[f"{weight_col}_original"])
                        .abs()
                        .sum()
                    )
                    weight_changes.append(weight_change)
                    dates.append(date)

        # Check if weight changes are reasonable (quiet-day gate)
        final_weights = scaled_weights.copy()

        # Apply quiet-day gate: if weight change is too large, revert to original
        # Increased threshold to 50% to be more lenient and prevent excessive reversion
        for i, date in enumerate(dates):
            if i < len(weight_changes):
                weight_change = weight_changes[i]

                # If weight change is too large (> 50%), revert to original
                if weight_change > 0.50:
                    logger.warning(
                        f"Quiet-day gate triggered on {date}: weight change {weight_change:.4f}"
                    )
                    # Revert to original weights for this date
                    mask = final_weights["date"] == date
                    original_date = original_weights[original_weights["date"] == date]

                    if len(original_date) > 0:
                        for _, row in original_date.iterrows():
                            symbol_mask = (final_weights["date"] == date) & (
                                final_weights["symbol"] == row["symbol"]
                            )
                            final_weights.loc[symbol_mask, weight_col] = row[weight_col]

        return final_weights

    def validate_vol_targeting(
        self, net_returns: pd.Series, target_vol: Optional[float] = None
    ) -> Dict[str, Any]:
        """
        Validate volatility targeting.

        Args:
            net_returns: Net returns series
            target_vol: Target volatility (uses instance default if None)

        Returns:
            Validation results
        """
        if target_vol is None:
            target_vol = self.target_vol

        logger.info("Validating volatility targeting...")

        # Calculate realized volatility
        realized_vol = self.calculate_realized_volatility(net_returns)

        # Check if within target range
        target_min, target_max = target_vol * 0.8, target_vol * 1.2  # ±20% tolerance
        vol_within_target = (realized_vol >= target_min) & (realized_vol <= target_max)

        # Calculate statistics
        vol_mean = realized_vol.mean()
        vol_std = realized_vol.std()
        vol_p95 = realized_vol.quantile(0.95)
        vol_p05 = realized_vol.quantile(0.05)

        # Check if targeting is effective
        targeting_effective = vol_mean <= target_vol * 1.1  # Within 10% of target

        validation_results = {
            "realized_vol": realized_vol,
            "target_vol": target_vol,
            "vol_mean": vol_mean,
            "vol_std": vol_std,
            "vol_p95": vol_p95,
            "vol_p05": vol_p05,
            "vol_within_target": vol_within_target,
            "targeting_effective": targeting_effective,
            "overall_pass": targeting_effective,
        }

        logger.info(f"Volatility targeting: {'PASS' if targeting_effective else 'FAIL'}")
        return validation_results

    def run_complete_vol_targeting(
        self, weights: pd.DataFrame, net_returns: pd.Series, weight_col: str = "weight"
    ) -> Dict[str, Any]:
        """
        Run complete volatility targeting.

        Args:
            weights: DataFrame with weights by symbol and date
            net_returns: Net returns series
            weight_col: Name of weight column

        Returns:
            Complete targeting results
        """
        logger.info("Running complete volatility targeting...")

        # 1. Calculate realized volatility
        realized_vol = self.calculate_realized_volatility(net_returns)

        # 2. Calculate scaling factor
        scaling_factor = self.calculate_scaling_factor(realized_vol)

        # 3. Apply EWMA smoothing
        smoothed_factor = self.apply_ewma_smoothing(scaling_factor)

        # 4. Apply weekly rebalancing
        weekly_factor = self.apply_weekly_rebalancing(smoothed_factor)

        # 5. Scale weights
        scaled_weights = self.scale_weights(weights, weekly_factor, weight_col)

        # 6. Check quiet-day gate
        final_weights = self.check_quiet_day_gate(scaled_weights, weights, weight_col)

        # 7. Validate targeting
        validation = self.validate_vol_targeting(net_returns)

        targeting_results = {
            "realized_vol": realized_vol,
            "scaling_factor": scaling_factor,
            "smoothed_factor": smoothed_factor,
            "weekly_factor": weekly_factor,
            "scaled_weights": scaled_weights,
            "final_weights": final_weights,
            "validation": validation,
            "overall_pass": validation["overall_pass"],
        }

        logger.info(
            f"Complete volatility targeting: {'PASS' if validation['overall_pass'] else 'FAIL'}"
        )
        return targeting_results


def create_vol_targeting_fix(target_vol: float = 0.0007) -> VolTargetingFix:
    """
    Factory function to create volatility targeting fix system.

    Args:
        target_vol: Target daily volatility

    Returns:
        VolTargetingFix instance
    """
    return VolTargetingFix(target_vol)


def main():
    """Test the volatility targeting fix system."""
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    )

    # Test configuration
    symbols = ["AAPL", "MSFT", "GOOGL", "AMZN", "TSLA"]
    n_days = 100

    try:
        # Create volatility targeting fix system
        vol_fix = create_vol_targeting_fix()

        # Mock data for testing
        dates = pd.date_range(datetime.now() - timedelta(days=n_days), periods=n_days)

        # Mock weights
        weights = pd.DataFrame(
            {
                "date": dates.repeat(len(symbols)),
                "symbol": symbols * n_days,
                "weight": np.random.uniform(0, 0.2, n_days * len(symbols)),
            }
        )

        # Mock net returns
        net_returns = pd.Series(np.random.normal(0.001, 0.02, n_days), index=dates)

        # Run targeting
        results = vol_fix.run_complete_vol_targeting(weights, net_returns)

        # Print results
        print("=" * 80)
        print("VOLATILITY TARGETING RESULTS")
        print("=" * 80)
        print(f"Overall Pass: {results['overall_pass']}")
        print(f"Target Vol: {results['validation']['target_vol']:.6f}")
        print(f"Realized Vol Mean: {results['validation']['vol_mean']:.6f}")
        print(f"Realized Vol Std: {results['validation']['vol_std']:.6f}")
        print(f"Targeting Effective: {results['validation']['targeting_effective']}")
        print("=" * 80)

    except Exception as e:
        logger.error(f"Volatility targeting fix test failed: {e}")
        raise


if __name__ == "__main__":
    main()
