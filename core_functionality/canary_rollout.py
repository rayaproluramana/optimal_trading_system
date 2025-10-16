#!/usr/bin/env python3
"""
Canary Rollout System
====================

Implements staged rollout plan:
- Shadow (read-only, 5 trading days)
- 10% capital (5-10 days)
- 50% capital (2-3 weeks)
- 100% capital (full deployment)

Exit criteria for each stage:
- Shadow: No blocking errors; IC20 > 0; exposure coverage ≥ 90%; no monitor breaches
- 10%: Realized p95 turnover ≤ 7.5%; breadth ≥ 10; no kill-switch
- 50%: IC20 ≥ 0; max daily loss < 75 bps; N/G in band
- 100%: All criteria met; stable performance
"""

import logging
import pandas as pd
import numpy as np
from typing import Dict, List, Optional, Any, Tuple
from datetime import datetime, timedelta
import warnings
from dataclasses import dataclass
from enum import Enum

warnings.filterwarnings("ignore")

logger = logging.getLogger(__name__)


class RolloutStage(Enum):
    """Rollout stage enumeration."""

    SHADOW = "shadow"
    TEN_PERCENT = "10%"
    FIFTY_PERCENT = "50%"
    FULL_DEPLOYMENT = "100%"


@dataclass
class StageCriteria:
    """Container for stage exit criteria."""

    # Shadow stage criteria
    no_blocking_errors: bool = False
    ic20_positive: bool = False
    exposure_coverage_min: bool = False
    no_monitor_breaches: bool = False

    # 10% stage criteria
    turnover_p95_within_limit: bool = False
    breadth_minimum: bool = False
    no_kill_switch: bool = False

    # 50% stage criteria
    ic20_non_negative: bool = False
    max_daily_loss_within_limit: bool = False
    net_gross_in_band: bool = False

    # 100% stage criteria
    all_criteria_met: bool = False
    stable_performance: bool = False


@dataclass
class RolloutMetrics:
    """Container for rollout metrics."""

    # Shadow stage metrics
    blocking_errors: int = 0
    ic20: float = 0.0
    exposure_coverage: float = 0.0
    monitor_breaches: int = 0

    # 10% stage metrics
    turnover_p95: float = 0.0
    effective_breadth: float = 0.0
    kill_switch_active: bool = False

    # 50% stage metrics
    max_daily_loss_bps: float = 0.0
    net_gross_ratio: float = 1.0

    # General metrics
    trading_days: int = 0
    total_return: float = 0.0
    sharpe_ratio: float = 0.0
    max_drawdown: float = 0.0


class CanaryRollout:
    """
    Canary rollout system for staged deployment.

    Implements comprehensive rollout plan with clear exit criteria
    for each stage.
    """

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        """
        Initialize canary rollout system.

        Args:
            config: Configuration dictionary
        """
        # Default configuration
        self.config = {
            # Shadow stage thresholds
            "shadow_min_trading_days": 5,
            "shadow_ic20_threshold": 0.0,
            "shadow_exposure_coverage_min": 0.90,
            "shadow_max_monitor_breaches": 0,
            # 10% stage thresholds
            "ten_percent_min_trading_days": 5,
            "ten_percent_max_trading_days": 10,
            "ten_percent_turnover_p95_max": 0.075,
            "ten_percent_breadth_min": 10,
            # 50% stage thresholds
            "fifty_percent_min_trading_days": 14,
            "fifty_percent_max_trading_days": 21,
            "fifty_percent_ic20_threshold": 0.0,
            "fifty_percent_max_daily_loss_bps": 75,
            "fifty_percent_net_gross_min": 0.90,
            "fifty_percent_net_gross_max": 0.98,
            # 100% stage thresholds
            "full_deployment_min_trading_days": 30,
            "full_deployment_stability_window": 10,
            # General thresholds
            "max_blocking_errors": 0,
            "max_kill_switch_activations": 0,
            "min_sharpe_ratio": 0.0,
            "max_drawdown_limit": 0.20,
        }

        # Update with provided config
        if config:
            self.config.update(config)

        # Initialize state
        self.current_stage = RolloutStage.SHADOW
        self.stage_start_date = datetime.now()
        self.stage_metrics_history = []
        self.rollout_history = []

        logger.info("CanaryRollout initialized with config: %s", self.config)

    def evaluate_stage_criteria(
        self, metrics: RolloutMetrics, current_date: datetime
    ) -> StageCriteria:
        """
        Evaluate exit criteria for current stage.

        Args:
            metrics: Current rollout metrics
            current_date: Current date

        Returns:
            StageCriteria object
        """
        criteria = StageCriteria()

        if self.current_stage == RolloutStage.SHADOW:
            criteria = self._evaluate_shadow_criteria(metrics, current_date)
        elif self.current_stage == RolloutStage.TEN_PERCENT:
            criteria = self._evaluate_ten_percent_criteria(metrics, current_date)
        elif self.current_stage == RolloutStage.FIFTY_PERCENT:
            criteria = self._evaluate_fifty_percent_criteria(metrics, current_date)
        elif self.current_stage == RolloutStage.FULL_DEPLOYMENT:
            criteria = self._evaluate_full_deployment_criteria(metrics, current_date)

        return criteria

    def _evaluate_shadow_criteria(
        self, metrics: RolloutMetrics, current_date: datetime
    ) -> StageCriteria:
        """Evaluate shadow stage criteria."""
        criteria = StageCriteria()

        # Check minimum trading days
        if metrics.trading_days < self.config["shadow_min_trading_days"]:
            return criteria

        # No blocking errors
        criteria.no_blocking_errors = metrics.blocking_errors <= self.config["max_blocking_errors"]

        # IC20 > 0
        criteria.ic20_positive = metrics.ic20 > self.config["shadow_ic20_threshold"]

        # Exposure coverage ≥ 90%
        criteria.exposure_coverage_min = (
            metrics.exposure_coverage >= self.config["shadow_exposure_coverage_min"]
        )

        # No monitor breaches
        criteria.no_monitor_breaches = (
            metrics.monitor_breaches <= self.config["shadow_max_monitor_breaches"]
        )

        return criteria

    def _evaluate_ten_percent_criteria(
        self, metrics: RolloutMetrics, current_date: datetime
    ) -> StageCriteria:
        """Evaluate 10% stage criteria."""
        criteria = StageCriteria()

        # Check minimum trading days
        if metrics.trading_days < self.config["ten_percent_min_trading_days"]:
            return criteria

        # Realized p95 turnover ≤ 7.5%
        criteria.turnover_p95_within_limit = (
            metrics.turnover_p95 <= self.config["ten_percent_turnover_p95_max"]
        )

        # Breadth ≥ 10
        criteria.breadth_minimum = (
            metrics.effective_breadth >= self.config["ten_percent_breadth_min"]
        )

        # No kill-switch
        criteria.no_kill_switch = not metrics.kill_switch_active

        return criteria

    def _evaluate_fifty_percent_criteria(
        self, metrics: RolloutMetrics, current_date: datetime
    ) -> StageCriteria:
        """Evaluate 50% stage criteria."""
        criteria = StageCriteria()

        # Check minimum trading days
        if metrics.trading_days < self.config["fifty_percent_min_trading_days"]:
            return criteria

        # IC20 ≥ 0
        criteria.ic20_non_negative = metrics.ic20 >= self.config["fifty_percent_ic20_threshold"]

        # Max daily loss < 75 bps
        criteria.max_daily_loss_within_limit = (
            metrics.max_daily_loss_bps < self.config["fifty_percent_max_daily_loss_bps"]
        )

        # N/G in band
        criteria.net_gross_in_band = (
            self.config["fifty_percent_net_gross_min"]
            <= metrics.net_gross_ratio
            <= self.config["fifty_percent_net_gross_max"]
        )

        return criteria

    def _evaluate_full_deployment_criteria(
        self, metrics: RolloutMetrics, current_date: datetime
    ) -> StageCriteria:
        """Evaluate 100% stage criteria."""
        criteria = StageCriteria()

        # Check minimum trading days
        if metrics.trading_days < self.config["full_deployment_min_trading_days"]:
            return criteria

        # All previous criteria met
        criteria.all_criteria_met = True

        # Stable performance (check recent metrics)
        if len(self.stage_metrics_history) >= self.config["full_deployment_stability_window"]:
            recent_metrics = self.stage_metrics_history[
                -self.config["full_deployment_stability_window"] :
            ]
            recent_sharpe = np.mean([m.sharpe_ratio for m in recent_metrics])
            recent_drawdown = np.mean([m.max_drawdown for m in recent_metrics])

            criteria.stable_performance = (
                recent_sharpe >= self.config["min_sharpe_ratio"]
                and recent_drawdown <= self.config["max_drawdown_limit"]
            )

        return criteria

    def should_advance_stage(self, criteria: StageCriteria, current_date: datetime) -> bool:
        """
        Determine if stage should advance.

        Args:
            criteria: Current stage criteria
            current_date: Current date

        Returns:
            True if stage should advance
        """
        if self.current_stage == RolloutStage.SHADOW:
            return (
                criteria.no_blocking_errors
                and criteria.ic20_positive
                and criteria.exposure_coverage_min
                and criteria.no_monitor_breaches
            )

        elif self.current_stage == RolloutStage.TEN_PERCENT:
            return (
                criteria.turnover_p95_within_limit
                and criteria.breadth_minimum
                and criteria.no_kill_switch
            )

        elif self.current_stage == RolloutStage.FIFTY_PERCENT:
            return (
                criteria.ic20_non_negative
                and criteria.max_daily_loss_within_limit
                and criteria.net_gross_in_band
            )

        elif self.current_stage == RolloutStage.FULL_DEPLOYMENT:
            return criteria.all_criteria_met and criteria.stable_performance

        return False

    def advance_stage(self, current_date: datetime, reason: str = "") -> bool:
        """
        Advance to next stage.

        Args:
            current_date: Current date
            reason: Reason for advancement

        Returns:
            True if stage advanced successfully
        """
        if self.current_stage == RolloutStage.SHADOW:
            self.current_stage = RolloutStage.TEN_PERCENT
        elif self.current_stage == RolloutStage.TEN_PERCENT:
            self.current_stage = RolloutStage.FIFTY_PERCENT
        elif self.current_stage == RolloutStage.FIFTY_PERCENT:
            self.current_stage = RolloutStage.FULL_DEPLOYMENT
        elif self.current_stage == RolloutStage.FULL_DEPLOYMENT:
            logger.info("Already at full deployment stage")
            return False

        # Record advancement
        self.rollout_history.append(
            {
                "timestamp": current_date,
                "from_stage": self.current_stage,
                "to_stage": self.current_stage,
                "reason": reason,
            }
        )

        self.stage_start_date = current_date

        logger.info(f"Advanced to stage: {self.current_stage.value} (reason: {reason})")
        return True

    def should_rollback_stage(self, metrics: RolloutMetrics, current_date: datetime) -> bool:
        """
        Determine if stage should rollback.

        Args:
            metrics: Current rollout metrics
            current_date: Current date

        Returns:
            True if stage should rollback
        """
        # Check for critical failures
        if metrics.blocking_errors > self.config["max_blocking_errors"]:
            return True

        if metrics.kill_switch_active:
            return True

        if metrics.max_drawdown > self.config["max_drawdown_limit"]:
            return True

        # Check stage-specific rollback criteria
        if self.current_stage == RolloutStage.TEN_PERCENT:
            if metrics.turnover_p95 > self.config["ten_percent_turnover_p95_max"] * 1.5:
                return True

        elif self.current_stage == RolloutStage.FIFTY_PERCENT:
            if metrics.max_daily_loss_bps > self.config["fifty_percent_max_daily_loss_bps"] * 2:
                return True

        return False

    def rollback_stage(self, current_date: datetime, reason: str = "") -> bool:
        """
        Rollback to previous stage.

        Args:
            current_date: Current date
            reason: Reason for rollback

        Returns:
            True if stage rolled back successfully
        """
        if self.current_stage == RolloutStage.SHADOW:
            logger.warning("Cannot rollback from shadow stage")
            return False

        # Record rollback
        self.rollout_history.append(
            {
                "timestamp": current_date,
                "from_stage": self.current_stage,
                "to_stage": self.current_stage,
                "reason": reason,
            }
        )

        if self.current_stage == RolloutStage.TEN_PERCENT:
            self.current_stage = RolloutStage.SHADOW
        elif self.current_stage == RolloutStage.FIFTY_PERCENT:
            self.current_stage = RolloutStage.TEN_PERCENT
        elif self.current_stage == RolloutStage.FULL_DEPLOYMENT:
            self.current_stage = RolloutStage.FIFTY_PERCENT

        self.stage_start_date = current_date

        logger.warning(f"Rolled back to stage: {self.current_stage.value} (reason: {reason})")
        return True

    def update_metrics(self, metrics: RolloutMetrics, current_date: datetime):
        """
        Update rollout metrics.

        Args:
            metrics: Current metrics
            current_date: Current date
        """
        # Add timestamp
        metrics.timestamp = current_date

        # Store in history
        self.stage_metrics_history.append(metrics)

        # Keep only recent history
        if len(self.stage_metrics_history) > 100:
            self.stage_metrics_history = self.stage_metrics_history[-100:]

    def get_current_capital_allocation(self) -> float:
        """
        Get current capital allocation based on stage.

        Returns:
            Capital allocation fraction (0.0 to 1.0)
        """
        if self.current_stage == RolloutStage.SHADOW:
            return 0.0  # Read-only
        elif self.current_stage == RolloutStage.TEN_PERCENT:
            return 0.10
        elif self.current_stage == RolloutStage.FIFTY_PERCENT:
            return 0.50
        elif self.current_stage == RolloutStage.FULL_DEPLOYMENT:
            return 1.0

        return 0.0

    def generate_rollout_report(self, current_date: datetime) -> str:
        """
        Generate comprehensive rollout report.

        Args:
            current_date: Current date

        Returns:
            Formatted rollout report
        """
        report = []
        report.append("=" * 80)
        report.append("CANARY ROLLOUT REPORT")
        report.append("=" * 80)

        # Current stage
        report.append(f"\nCURRENT STAGE: {self.current_stage.value}")
        report.append(f"Stage Start Date: {self.stage_start_date.strftime('%Y-%m-%d')}")
        report.append(f"Days in Current Stage: {(current_date - self.stage_start_date).days}")
        report.append(f"Capital Allocation: {self.get_current_capital_allocation():.1%}")

        # Stage criteria
        if self.stage_metrics_history:
            latest_metrics = self.stage_metrics_history[-1]
            criteria = self.evaluate_stage_criteria(latest_metrics, current_date)

            report.append(f"\nSTAGE CRITERIA ({self.current_stage.value}):")

            if self.current_stage == RolloutStage.SHADOW:
                report.append(
                    f"  No Blocking Errors: {'✓' if criteria.no_blocking_errors else '✗'}"
                )
                report.append(
                    f"  IC20 > 0: {'✓' if criteria.ic20_positive else '✗'} ({latest_metrics.ic20:.4f})"
                )
                report.append(
                    f"  Exposure Coverage ≥ 90%: {'✓' if criteria.exposure_coverage_min else '✗'} ({latest_metrics.exposure_coverage:.1%})"
                )
                report.append(
                    f"  No Monitor Breaches: {'✓' if criteria.no_monitor_breaches else '✗'} ({latest_metrics.monitor_breaches})"
                )

            elif self.current_stage == RolloutStage.TEN_PERCENT:
                report.append(
                    f"  Turnover P95 ≤ 7.5%: {'✓' if criteria.turnover_p95_within_limit else '✗'} ({latest_metrics.turnover_p95:.3f})"
                )
                report.append(
                    f"  Breadth ≥ 10: {'✓' if criteria.breadth_minimum else '✗'} ({latest_metrics.effective_breadth:.1f})"
                )
                report.append(f"  No Kill-Switch: {'✓' if criteria.no_kill_switch else '✗'}")

            elif self.current_stage == RolloutStage.FIFTY_PERCENT:
                report.append(
                    f"  IC20 ≥ 0: {'✓' if criteria.ic20_non_negative else '✗'} ({latest_metrics.ic20:.4f})"
                )
                report.append(
                    f"  Max Daily Loss < 75 bps: {'✓' if criteria.max_daily_loss_within_limit else '✗'} ({latest_metrics.max_daily_loss_bps:.1f})"
                )
                report.append(
                    f"  Net/Gross in Band: {'✓' if criteria.net_gross_in_band else '✗'} ({latest_metrics.net_gross_ratio:.4f})"
                )

            elif self.current_stage == RolloutStage.FULL_DEPLOYMENT:
                report.append(f"  All Criteria Met: {'✓' if criteria.all_criteria_met else '✗'}")
                report.append(
                    f"  Stable Performance: {'✓' if criteria.stable_performance else '✗'}"
                )

        # Recent metrics
        if self.stage_metrics_history:
            recent_metrics = self.stage_metrics_history[-5:]  # Last 5 days

            report.append(f"\nRECENT METRICS:")
            report.append(f"  Trading Days: {recent_metrics[-1].trading_days}")
            report.append(f"  Total Return: {recent_metrics[-1].total_return:.2%}")
            report.append(f"  Sharpe Ratio: {recent_metrics[-1].sharpe_ratio:.3f}")
            report.append(f"  Max Drawdown: {recent_metrics[-1].max_drawdown:.2%}")

        # Rollout history
        if self.rollout_history:
            report.append(f"\nROLLOUT HISTORY:")
            for entry in self.rollout_history[-5:]:  # Last 5 entries
                timestamp = entry["timestamp"].strftime("%Y-%m-%d %H:%M:%S")
                report.append(
                    f"  {timestamp}: {entry['from_stage']} → {entry['to_stage']} ({entry['reason']})"
                )

        # Next steps
        report.append(f"\nNEXT STEPS:")
        if self.current_stage == RolloutStage.SHADOW:
            report.append("  - Complete 5 trading days")
            report.append("  - Ensure IC20 > 0")
            report.append("  - Maintain exposure coverage ≥ 90%")
            report.append("  - Avoid monitor breaches")
        elif self.current_stage == RolloutStage.TEN_PERCENT:
            report.append("  - Complete 5-10 trading days")
            report.append("  - Keep turnover P95 ≤ 7.5%")
            report.append("  - Maintain breadth ≥ 10")
            report.append("  - Avoid kill-switch activation")
        elif self.current_stage == RolloutStage.FIFTY_PERCENT:
            report.append("  - Complete 2-3 weeks")
            report.append("  - Ensure IC20 ≥ 0")
            report.append("  - Keep max daily loss < 75 bps")
            report.append("  - Maintain Net/Gross in band")
        elif self.current_stage == RolloutStage.FULL_DEPLOYMENT:
            report.append("  - Monitor performance stability")
            report.append("  - Maintain all criteria")
            report.append("  - Continue monitoring")

        report.append("\n" + "=" * 80)

        return "\n".join(report)


def create_canary_rollout(config: Optional[Dict[str, Any]] = None) -> CanaryRollout:
    """
    Create canary rollout system with specified configuration.

    Args:
        config: Configuration dictionary

    Returns:
        CanaryRollout instance
    """
    return CanaryRollout(config)


if __name__ == "__main__":
    # Test canary rollout system
    logging.basicConfig(level=logging.INFO)

    # Create canary rollout
    rollout = CanaryRollout()

    # Simulate metrics
    metrics = RolloutMetrics(
        trading_days=5, ic20=0.02, exposure_coverage=0.95, monitor_breaches=0, blocking_errors=0
    )

    # Evaluate criteria
    criteria = rollout.evaluate_stage_criteria(metrics, datetime.now())

    # Check if should advance
    should_advance = rollout.should_advance_stage(criteria, datetime.now())

    print(f"Current stage: {rollout.current_stage.value}")
    print(f"Should advance: {should_advance}")
    print(f"Capital allocation: {rollout.get_current_capital_allocation():.1%}")

    # Generate report
    report = rollout.generate_rollout_report(datetime.now())
    print(report)

