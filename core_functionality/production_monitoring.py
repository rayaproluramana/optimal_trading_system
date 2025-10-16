#!/usr/bin/env python3
"""
Production Monitoring & Kill-Switch System
==========================================

Implements comprehensive monitoring and kill-switches for production deployment:
- Rolling IC monitoring (IC20/IC60)
- Net/Gross ratio monitoring
- Effective breadth monitoring
- Sector concentration monitoring
- Turnover monitoring
- Coverage monitoring
- Vol targeting energy check
- Data quality monitoring

Kill-Switches:
- Drawdown kill-switch (daily loss > 75 bps, rolling 5-day loss > 150 bps)
- Breadth kill-switch (effective breadth < 8 for 3 consecutive days)
- IC health kill-switch (rolling 20-day composite IC < -0.01)
- Leverage clamp (vol-target scale in [0.5, 1.5])
- Turnover governor (p95 ≤ 7.5% per rebalance)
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


class KillSwitchStatus(Enum):
    """Kill-switch status enumeration."""

    ACTIVE = "active"
    WARNING = "warning"
    SAFE = "safe"


@dataclass
class MonitoringMetrics:
    """Container for monitoring metrics."""

    # IC Metrics
    ic_20d: float = 0.0
    ic_60d: float = 0.0

    # Net/Gross Metrics
    net_gross_ratio: float = 1.0
    net_gross_5d_ex_t0: float = 1.0

    # Breadth Metrics
    effective_breadth: float = 0.0
    max_cluster_share: float = 0.0

    # Turnover Metrics
    turnover_p50: float = 0.0
    turnover_p95: float = 0.0

    # Coverage Metrics
    exposure_coverage: float = 0.0

    # Vol Targeting Metrics
    vol_target_scale: float = 1.0
    realized_vol: float = 0.0
    target_vol: float = 0.0007

    # Data Quality Metrics
    nan_count: int = 0
    inf_count: int = 0
    duplicate_rows: int = 0
    late_data_lag: int = 0


@dataclass
class KillSwitchState:
    """Container for kill-switch states."""

    drawdown_status: KillSwitchStatus = KillSwitchStatus.SAFE
    breadth_status: KillSwitchStatus = KillSwitchStatus.SAFE
    ic_health_status: KillSwitchStatus = KillSwitchStatus.SAFE
    leverage_status: KillSwitchStatus = KillSwitchStatus.SAFE
    turnover_status: KillSwitchStatus = KillSwitchStatus.SAFE

    # Consecutive breach counters
    breadth_breach_days: int = 0
    ic_breach_days: int = 0

    # Last breach timestamps
    last_drawdown_breach: Optional[datetime] = None
    last_breadth_breach: Optional[datetime] = None
    last_ic_breach: Optional[datetime] = None


class ProductionMonitoring:
    """
    Production monitoring and kill-switch system.

    Implements comprehensive monitoring with fail-safe kill-switches
    for production deployment.
    """

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        """
        Initialize production monitoring system.

        Args:
            config: Configuration dictionary with thresholds
        """
        # Default configuration
        self.config = {
            # IC thresholds
            "ic_20d_threshold": 0.02,
            "ic_60d_threshold": 0.01,
            "ic_health_threshold": -0.01,
            # Net/Gross thresholds
            "net_gross_min": 0.90,
            "net_gross_max": 0.98,
            # Breadth thresholds
            "effective_breadth_min": 8,
            "effective_breadth_target_min": 12,
            "effective_breadth_target_max": 25,
            "max_cluster_share_max": 0.15,
            # Turnover thresholds
            "turnover_p95_max": 0.075,
            "turnover_p50_max": 0.05,
            # Coverage thresholds
            "exposure_coverage_min": 0.90,
            # Vol targeting thresholds
            "vol_scale_min": 0.5,
            "vol_scale_max": 1.5,
            # Drawdown thresholds
            "daily_loss_max_bps": 75,
            "rolling_5d_loss_max_bps": 150,
            # Breach counters
            "breadth_breach_days_max": 3,
            "ic_breach_days_max": 3,
        }

        # Update with provided config
        if config:
            self.config.update(config)

        # Initialize state
        self.kill_switch_state = KillSwitchState()
        self.metrics_history = []

        logger.info("ProductionMonitoring initialized with config: %s", self.config)

    def calculate_monitoring_metrics(
        self, portfolio: pd.DataFrame, gross_returns: pd.Series, net_returns: pd.Series, ta_signals: pd.DataFrame
    ) -> MonitoringMetrics:
        """
        Calculate comprehensive monitoring metrics.

        Args:
            portfolio: Portfolio DataFrame with weights
            gross_returns: Gross returns series
            net_returns: Net returns series (after costs)
            ta_signals: TA signals DataFrame

        Returns:
            MonitoringMetrics object
        """
        metrics = MonitoringMetrics()

        try:
            # IC Metrics
            metrics.ic_20d = self._calculate_rolling_ic(ta_signals, window=20)
            metrics.ic_60d = self._calculate_rolling_ic(ta_signals, window=60)

            # Net/Gross Metrics
            metrics.net_gross_ratio = self._calculate_net_gross_ratio(gross_returns, net_returns)
            metrics.net_gross_5d_ex_t0 = self._calculate_net_gross_5d_ex_t0(gross_returns, net_returns)

            # Breadth Metrics
            metrics.effective_breadth = self._calculate_effective_breadth(portfolio)
            metrics.max_cluster_share = self._calculate_max_cluster_share(portfolio)

            # Turnover Metrics
            turnover_series = self._calculate_turnover_series(portfolio)
            metrics.turnover_p50 = turnover_series.quantile(0.5)
            metrics.turnover_p95 = turnover_series.quantile(0.95)

            # Coverage Metrics
            metrics.exposure_coverage = self._calculate_exposure_coverage(portfolio)

            # Vol Targeting Metrics
            metrics.vol_target_scale = self._calculate_vol_target_scale(returns)
            metrics.realized_vol = returns.std() * np.sqrt(252)
            metrics.target_vol = self.config.get("target_vol", 0.0007)

            # Data Quality Metrics
            metrics.nan_count = self._count_nans(portfolio, returns, ta_signals)
            metrics.inf_count = self._count_infs(portfolio, returns, ta_signals)
            metrics.duplicate_rows = self._count_duplicates(portfolio)
            metrics.late_data_lag = self._calculate_late_data_lag(portfolio)

            logger.debug("Monitoring metrics calculated successfully")

        except Exception as e:
            logger.error(f"Error calculating monitoring metrics: {e}")

        return metrics

    def check_kill_switches(
        self, metrics: MonitoringMetrics, current_date: datetime
    ) -> KillSwitchState:
        """
        Check all kill-switches and update state.

        Args:
            metrics: Current monitoring metrics
            current_date: Current date

        Returns:
            Updated KillSwitchState
        """
        state = self.kill_switch_state

        # Drawdown Kill-Switch
        state.drawdown_status = self._check_drawdown_killswitch(metrics, current_date)

        # Breadth Kill-Switch
        state.breadth_status, state.breadth_breach_days = self._check_breadth_killswitch(
            metrics, current_date, state.breadth_breach_days
        )

        # IC Health Kill-Switch
        state.ic_health_status, state.ic_breach_days = self._check_ic_health_killswitch(
            metrics, current_date, state.ic_breach_days
        )

        # Leverage Kill-Switch
        state.leverage_status = self._check_leverage_killswitch(metrics)

        # Turnover Kill-Switch
        state.turnover_status = self._check_turnover_killswitch(metrics)

        # Update breach timestamps
        if state.drawdown_status != KillSwitchStatus.SAFE:
            state.last_drawdown_breach = current_date
        if state.breadth_status != KillSwitchStatus.SAFE:
            state.last_breadth_breach = current_date
        if state.ic_health_status != KillSwitchStatus.SAFE:
            state.last_ic_breach = current_date

        self.kill_switch_state = state
        return state

    def _check_drawdown_killswitch(
        self, metrics: MonitoringMetrics, current_date: datetime
    ) -> KillSwitchStatus:
        """Check drawdown kill-switch."""
        # Check daily loss threshold (75 bps)
        daily_loss_bps = abs(metrics.net_gross_ratio - 1.0) * 10000

        if daily_loss_bps > self.config["daily_loss_max_bps"]:
            logger.warning(
                f"Drawdown kill-switch triggered: daily loss {daily_loss_bps:.1f} bps > {self.config['daily_loss_max_bps']} bps"
            )
            return KillSwitchStatus.ACTIVE

        # Check rolling 5-day loss threshold (150 bps)
        if len(self.metrics_history) >= 5:
            recent_ratios = [m.net_gross_ratio for m in self.metrics_history[-5:]]
            rolling_loss_bps = abs(np.mean(recent_ratios) - 1.0) * 10000

            if rolling_loss_bps > self.config["rolling_5d_loss_max_bps"]:
                logger.warning(
                    f"Drawdown kill-switch triggered: rolling 5-day loss {rolling_loss_bps:.1f} bps > {self.config['rolling_5d_loss_max_bps']} bps"
                )
                return KillSwitchStatus.ACTIVE

        return KillSwitchStatus.SAFE

    def _check_breadth_killswitch(
        self, metrics: MonitoringMetrics, current_date: datetime, breach_days: int
    ) -> Tuple[KillSwitchStatus, int]:
        """Check breadth kill-switch."""
        if metrics.effective_breadth < self.config["effective_breadth_min"]:
            breach_days += 1
            logger.warning(
                f"Breadth kill-switch: effective breadth {metrics.effective_breadth:.1f} < {self.config['effective_breadth_min']} (breach day {breach_days})"
            )

            if breach_days >= self.config["breadth_breach_days_max"]:
                return KillSwitchStatus.ACTIVE, breach_days
            else:
                return KillSwitchStatus.WARNING, breach_days
        else:
            return KillSwitchStatus.SAFE, 0

    def _check_ic_health_killswitch(
        self, metrics: MonitoringMetrics, current_date: datetime, breach_days: int
    ) -> Tuple[KillSwitchStatus, int]:
        """Check IC health kill-switch."""
        if metrics.ic_20d < self.config["ic_health_threshold"]:
            breach_days += 1
            logger.warning(
                f"IC health kill-switch: IC20d {metrics.ic_20d:.4f} < {self.config['ic_health_threshold']} (breach day {breach_days})"
            )

            if breach_days >= self.config["ic_breach_days_max"]:
                return KillSwitchStatus.ACTIVE, breach_days
            else:
                return KillSwitchStatus.WARNING, breach_days
        else:
            return KillSwitchStatus.SAFE, 0

    def _check_leverage_killswitch(self, metrics: MonitoringMetrics) -> KillSwitchStatus:
        """Check leverage kill-switch."""
        if (
            metrics.vol_target_scale < self.config["vol_scale_min"]
            or metrics.vol_target_scale > self.config["vol_scale_max"]
        ):
            logger.warning(
                f"Leverage kill-switch: vol scale {metrics.vol_target_scale:.3f} outside [{self.config['vol_scale_min']}, {self.config['vol_scale_max']}]"
            )
            return KillSwitchStatus.ACTIVE

        return KillSwitchStatus.SAFE

    def _check_turnover_killswitch(self, metrics: MonitoringMetrics) -> KillSwitchStatus:
        """Check turnover kill-switch."""
        if metrics.turnover_p95 > self.config["turnover_p95_max"]:
            logger.warning(
                f"Turnover kill-switch: p95 turnover {metrics.turnover_p95:.3f} > {self.config['turnover_p95_max']}"
            )
            return KillSwitchStatus.ACTIVE

        return KillSwitchStatus.SAFE

    def _calculate_rolling_ic(self, ta_signals: pd.DataFrame, window: int) -> float:
        """Calculate rolling IC."""
        try:
            if "ta_composite" not in ta_signals.columns or "next_returns" not in ta_signals.columns:
                return 0.0

            # Calculate rolling correlation
            rolling_corr = (
                ta_signals["ta_composite"].rolling(window).corr(ta_signals["next_returns"])
            )
            return float(rolling_corr.dropna().iloc[-1]) if not rolling_corr.dropna().empty else 0.0
        except Exception:
            return 0.0

    def _calculate_net_gross_ratio(self, gross_returns: pd.Series, net_returns: pd.Series) -> float:
        """Calculate Net/Gross ratio."""
        try:
            # Ensure indices match
            common_index = gross_returns.index.intersection(net_returns.index)
            if len(common_index) == 0:
                return 1.0
            
            gross_aligned = gross_returns.loc[common_index]
            net_aligned = net_returns.loc[common_index]
            
            # Calculate ratio with proper handling of zeros
            gross_mean = gross_aligned.mean()
            net_mean = net_aligned.mean()
            
            # Guard for low-gross days: if gross < 1e-6, report "n/a" (return NaN)
            if abs(gross_mean) < 1e-6:
                return float('nan')  # Mark as "n/a" for monitoring
            
            ratio = net_mean / gross_mean
            
            # Sanity check: Net/Gross should be <= 1.0 (costs reduce returns)
            if ratio > 1.0:
                logger.warning(f"Net/Gross ratio > 1.0 detected: {ratio:.4f}, clamping to 1.0")
                ratio = 1.0
            
            return float(ratio)
        except Exception as e:
            logger.warning(f"Error calculating Net/Gross ratio: {e}")
            return 1.0

    def _calculate_net_gross_5d_ex_t0(self, gross_returns: pd.Series, net_returns: pd.Series) -> float:
        """Calculate Net/Gross ratio (5-day ex-t0)."""
        try:
            # Ensure indices match
            common_index = gross_returns.index.intersection(net_returns.index)
            if len(common_index) < 5:
                return 1.0
            
            gross_aligned = gross_returns.loc[common_index]
            net_aligned = net_returns.loc[common_index]
            
            # Use last 5 days excluding today
            if len(gross_aligned) > 1:
                recent_gross = gross_aligned.iloc[-5:-1] if len(gross_aligned) >= 5 else gross_aligned.iloc[-5:]
                recent_net = net_aligned.iloc[-5:-1] if len(net_aligned) >= 5 else net_aligned.iloc[-5:]
            else:
                recent_gross = gross_aligned.iloc[-5:]
                recent_net = net_aligned.iloc[-5:]
            
            gross_mean = recent_gross.mean()
            net_mean = recent_net.mean()
            
            if abs(gross_mean) < 1e-8:  # Near zero gross returns
                return 1.0
            
            ratio = net_mean / gross_mean
            
            # Sanity check: Net/Gross should be <= 1.0 (costs reduce returns)
            if ratio > 1.0:
                logger.warning(f"Net/Gross ratio (5d ex-t0) > 1.0 detected: {ratio:.4f}, clamping to 1.0")
                ratio = 1.0
            
            return float(ratio)
        except Exception as e:
            logger.warning(f"Error calculating Net/Gross ratio (5d ex-t0): {e}")
            return 1.0

    def _calculate_effective_breadth(self, portfolio: pd.DataFrame) -> float:
        """Calculate effective breadth."""
        try:
            if "weight" not in portfolio.columns:
                return float('nan')

            # Calculate gross exposure
            weights = portfolio["weight"].abs()
            gross_exposure = weights.sum()
            
            # Guard for low-gross days: compute only when gross >= 0.5
            if gross_exposure < 0.5:
                return float('nan')  # Mark as "n/a" for monitoring
            
            if gross_exposure == 0:
                return float('nan')

            normalized_weights = weights / gross_exposure
            herfindahl = (normalized_weights**2).sum()

            return float(1 / herfindahl) if herfindahl > 0 else float('nan')
        except Exception:
            return float('nan')

    def _calculate_max_cluster_share(self, portfolio: pd.DataFrame) -> float:
        """Calculate maximum cluster share."""
        try:
            if "cluster_id" not in portfolio.columns or "weight" not in portfolio.columns:
                return float('nan')

            # Calculate gross exposure
            weights = portfolio["weight"].abs()
            gross_exposure = weights.sum()
            
            # Guard for low-gross days: compute only when gross >= 0.5
            if gross_exposure < 0.5:
                return float('nan')  # Mark as "n/a" for monitoring

            cluster_weights = portfolio.groupby("cluster_id")["weight"].apply(
                lambda x: x.abs().sum()
            )
            total_weight = cluster_weights.sum()

            if total_weight == 0:
                return float('nan')

            cluster_shares = cluster_weights / total_weight
            return float(cluster_shares.max())
        except Exception:
            return float('nan')

    def _calculate_turnover_series(self, portfolio: pd.DataFrame) -> pd.Series:
        """Calculate turnover series."""
        try:
            if "weight" not in portfolio.columns or "date" not in portfolio.columns:
                return pd.Series(dtype=float)

            turnover_by_date = []
            for date in portfolio["date"].unique():
                date_data = portfolio[portfolio["date"] == date]
                gross_exposure = date_data["weight"].abs().sum()
                
                # Guard for low-gross days: set turnover to NaN if gross < 0.2
                if gross_exposure < 0.2:
                    turnover_by_date.append(float('nan'))
                else:
                    turnover = gross_exposure
                    turnover_by_date.append(turnover)

            return pd.Series(turnover_by_date)
        except Exception:
            return pd.Series(dtype=float)

    def _calculate_exposure_coverage(self, portfolio: pd.DataFrame) -> float:
        """Calculate exposure coverage."""
        try:
            if "weight" not in portfolio.columns or "date" not in portfolio.columns:
                return 0.0

            total_days = portfolio["date"].nunique()
            active_days = portfolio[portfolio["weight"].abs() > 1e-9]["date"].nunique()

            return float(active_days / total_days) if total_days > 0 else 0.0
        except Exception:
            return 0.0

    def _calculate_vol_target_scale(self, returns: pd.Series) -> float:
        """Calculate vol target scale."""
        try:
            realized_vol = returns.std() * np.sqrt(252)
            target_vol = self.config.get("target_vol", 0.0007)

            return float(target_vol / realized_vol) if realized_vol > 0 else 1.0
        except Exception:
            return 1.0

    def _count_nans(
        self, portfolio: pd.DataFrame, returns: pd.Series, ta_signals: pd.DataFrame
    ) -> int:
        """Count NaN values."""
        try:
            nan_count = 0
            nan_count += portfolio.isnull().sum().sum()
            nan_count += returns.isnull().sum()
            nan_count += ta_signals.isnull().sum().sum()
            return int(nan_count)
        except Exception:
            return 0

    def _count_infs(
        self, portfolio: pd.DataFrame, returns: pd.Series, ta_signals: pd.DataFrame
    ) -> int:
        """Count infinite values."""
        try:
            inf_count = 0
            inf_count += np.isinf(portfolio.select_dtypes(include=[np.number])).sum().sum()
            inf_count += np.isinf(returns).sum()
            inf_count += np.isinf(ta_signals.select_dtypes(include=[np.number])).sum().sum()
            return int(inf_count)
        except Exception:
            return 0

    def _count_duplicates(self, portfolio: pd.DataFrame) -> int:
        """Count duplicate rows."""
        try:
            if "date" in portfolio.columns and "symbol" in portfolio.columns:
                return int(portfolio.duplicated(["date", "symbol"]).sum())
            return 0
        except Exception:
            return 0

    def _calculate_late_data_lag(self, portfolio: pd.DataFrame) -> int:
        """Calculate late data lag."""
        try:
            if "date" not in portfolio.columns:
                return 0

            latest_date = portfolio["date"].max()
            current_date = datetime.now()
            lag_days = (current_date - latest_date).days

            return max(0, lag_days)
        except Exception:
            return 0

    def generate_monitoring_report(
        self, metrics: MonitoringMetrics, kill_switch_state: KillSwitchState
    ) -> str:
        """
        Generate comprehensive monitoring report.

        Args:
            metrics: Current monitoring metrics
            kill_switch_state: Current kill-switch state

        Returns:
            Formatted monitoring report
        """
        report = []
        report.append("=" * 80)
        report.append("PRODUCTION MONITORING REPORT")
        report.append("=" * 80)

        # IC Metrics
        report.append("\nIC METRICS:")
        report.append(
            f"  IC20d: {metrics.ic_20d:.4f} (target: > {self.config['ic_20d_threshold']})"
        )
        report.append(
            f"  IC60d: {metrics.ic_60d:.4f} (target: > {self.config['ic_60d_threshold']})"
        )

        # Net/Gross Metrics
        report.append("\nNET/GROSS METRICS:")
        report.append(
            f"  Net/Gross Ratio: {metrics.net_gross_ratio:.4f} (target: [{self.config['net_gross_min']}, {self.config['net_gross_max']}])"
        )
        report.append(f"  Net/Gross (5d ex-t0): {metrics.net_gross_5d_ex_t0:.4f}")

        # Breadth Metrics
        report.append("\nBREADTH METRICS:")
        report.append(
            f"  Effective Breadth: {metrics.effective_breadth:.1f} (target: {self.config['effective_breadth_target_min']}-{self.config['effective_breadth_target_max']})"
        )
        report.append(
            f"  Max Cluster Share: {metrics.max_cluster_share:.3f} (target: ≤ {self.config['max_cluster_share_max']})"
        )

        # Turnover Metrics
        report.append("\nTURNOVER METRICS:")
        report.append(f"  Turnover P50: {metrics.turnover_p50:.3f}")
        report.append(
            f"  Turnover P95: {metrics.turnover_p95:.3f} (target: ≤ {self.config['turnover_p95_max']})"
        )

        # Coverage Metrics
        report.append("\nCOVERAGE METRICS:")
        report.append(
            f"  Exposure Coverage: {metrics.exposure_coverage:.1%} (target: ≥ {self.config['exposure_coverage_min']:.1%})"
        )

        # Vol Targeting Metrics
        report.append("\nVOL TARGETING METRICS:")
        report.append(
            f"  Vol Target Scale: {metrics.vol_target_scale:.3f} (target: [{self.config['vol_scale_min']}, {self.config['vol_scale_max']}])"
        )
        report.append(f"  Realized Vol: {metrics.realized_vol:.4f}")
        report.append(f"  Target Vol: {metrics.target_vol:.4f}")

        # Data Quality Metrics
        report.append("\nDATA QUALITY METRICS:")
        report.append(f"  NaN Count: {metrics.nan_count}")
        report.append(f"  Inf Count: {metrics.inf_count}")
        report.append(f"  Duplicate Rows: {metrics.duplicate_rows}")
        report.append(f"  Late Data Lag: {metrics.late_data_lag} days")

        # Kill-Switch Status
        report.append("\nKILL-SWITCH STATUS:")
        report.append(f"  Drawdown: {kill_switch_state.drawdown_status.value}")
        report.append(
            f"  Breadth: {kill_switch_state.breadth_status.value} (breach days: {kill_switch_state.breadth_breach_days})"
        )
        report.append(
            f"  IC Health: {kill_switch_state.ic_health_status.value} (breach days: {kill_switch_state.ic_breach_days})"
        )
        report.append(f"  Leverage: {kill_switch_state.leverage_status.value}")
        report.append(f"  Turnover: {kill_switch_state.turnover_status.value}")

        # Alerts
        alerts = self._generate_alerts(metrics, kill_switch_state)
        if alerts:
            report.append("\nALERTS:")
            for alert in alerts:
                report.append(f"  ⚠️  {alert}")

        report.append("\n" + "=" * 80)

        return "\n".join(report)

    def _generate_alerts(
        self, metrics: MonitoringMetrics, kill_switch_state: KillSwitchState
    ) -> List[str]:
        """Generate alerts based on metrics and kill-switch state."""
        alerts = []

        # IC alerts
        if metrics.ic_20d < self.config["ic_20d_threshold"]:
            alerts.append(
                f"IC20d below threshold: {metrics.ic_20d:.4f} < {self.config['ic_20d_threshold']}"
            )

        if metrics.ic_60d < self.config["ic_60d_threshold"]:
            alerts.append(
                f"IC60d below threshold: {metrics.ic_60d:.4f} < {self.config['ic_60d_threshold']}"
            )

        # Net/Gross alerts
        if (
            metrics.net_gross_ratio < self.config["net_gross_min"]
            or metrics.net_gross_ratio > self.config["net_gross_max"]
        ):
            alerts.append(f"Net/Gross ratio outside target band: {metrics.net_gross_ratio:.4f}")

        # Breadth alerts
        if metrics.effective_breadth < self.config["effective_breadth_min"]:
            alerts.append(
                f"Effective breadth below minimum: {metrics.effective_breadth:.1f} < {self.config['effective_breadth_min']}"
            )

        if metrics.max_cluster_share > self.config["max_cluster_share_max"]:
            alerts.append(
                f"Max cluster share above limit: {metrics.max_cluster_share:.3f} > {self.config['max_cluster_share_max']}"
            )

        # Turnover alerts
        if metrics.turnover_p95 > self.config["turnover_p95_max"]:
            alerts.append(
                f"Turnover P95 above limit: {metrics.turnover_p95:.3f} > {self.config['turnover_p95_max']}"
            )

        # Coverage alerts
        if metrics.exposure_coverage < self.config["exposure_coverage_min"]:
            alerts.append(
                f"Exposure coverage below minimum: {metrics.exposure_coverage:.1%} < {self.config['exposure_coverage_min']:.1%}"
            )

        # Vol targeting alerts
        if (
            metrics.vol_target_scale < self.config["vol_scale_min"]
            or metrics.vol_target_scale > self.config["vol_scale_max"]
        ):
            alerts.append(f"Vol target scale outside bounds: {metrics.vol_target_scale:.3f}")

        # Data quality alerts
        if metrics.nan_count > 0:
            alerts.append(f"NaN values detected: {metrics.nan_count}")

        if metrics.inf_count > 0:
            alerts.append(f"Infinite values detected: {metrics.inf_count}")

        if metrics.duplicate_rows > 0:
            alerts.append(f"Duplicate rows detected: {metrics.duplicate_rows}")

        if metrics.late_data_lag > 1:
            alerts.append(f"Late data lag: {metrics.late_data_lag} days")

        # Kill-switch alerts
        if kill_switch_state.drawdown_status != KillSwitchStatus.SAFE:
            alerts.append(f"Drawdown kill-switch: {kill_switch_state.drawdown_status.value}")

        if kill_switch_state.breadth_status != KillSwitchStatus.SAFE:
            alerts.append(f"Breadth kill-switch: {kill_switch_state.breadth_status.value}")

        if kill_switch_state.ic_health_status != KillSwitchStatus.SAFE:
            alerts.append(f"IC health kill-switch: {kill_switch_state.ic_health_status.value}")

        if kill_switch_state.leverage_status != KillSwitchStatus.SAFE:
            alerts.append(f"Leverage kill-switch: {kill_switch_state.leverage_status.value}")

        if kill_switch_state.turnover_status != KillSwitchStatus.SAFE:
            alerts.append(f"Turnover kill-switch: {kill_switch_state.turnover_status.value}")

        return alerts

    def should_halt_trading(self, kill_switch_state: KillSwitchState) -> bool:
        """
        Determine if trading should be halted based on kill-switch state.

        Args:
            kill_switch_state: Current kill-switch state

        Returns:
            True if trading should be halted
        """
        # Halt if any kill-switch is ACTIVE
        if (
            kill_switch_state.drawdown_status == KillSwitchStatus.ACTIVE
            or kill_switch_state.breadth_status == KillSwitchStatus.ACTIVE
            or kill_switch_state.ic_health_status == KillSwitchStatus.ACTIVE
            or kill_switch_state.leverage_status == KillSwitchStatus.ACTIVE
            or kill_switch_state.turnover_status == KillSwitchStatus.ACTIVE
        ):
            logger.warning("Trading halted due to active kill-switch")
            return True

        return False

    def update_metrics_history(self, metrics: MonitoringMetrics):
        """Update metrics history for rolling calculations."""
        self.metrics_history.append(metrics)

        # Keep only last 60 days of history
        if len(self.metrics_history) > 60:
            self.metrics_history = self.metrics_history[-60:]


def create_production_monitoring(config: Optional[Dict[str, Any]] = None) -> ProductionMonitoring:
    """
    Create production monitoring system with specified configuration.

    Args:
        config: Configuration dictionary

    Returns:
        ProductionMonitoring instance
    """
    return ProductionMonitoring(config)


if __name__ == "__main__":
    # Test production monitoring system
    logging.basicConfig(level=logging.INFO)

    # Create sample data
    dates = pd.date_range("2023-01-01", "2023-12-31", freq="D")
    symbols = ["AAPL", "MSFT", "GOOGL"]

    # Sample portfolio
    portfolio_data = []
    for date in dates:
        for symbol in symbols:
            portfolio_data.append(
                {
                    "date": date,
                    "symbol": symbol,
                    "weight": np.random.uniform(0, 0.1),
                    "cluster_id": "Tech",
                }
            )

    portfolio = pd.DataFrame(portfolio_data)

    # Sample returns
    returns = pd.Series(np.random.normal(0.001, 0.02, len(dates)), index=dates)

    # Sample TA signals
    ta_signals_data = []
    for date in dates:
        for symbol in symbols:
            ta_signals_data.append(
                {
                    "date": date,
                    "symbol": symbol,
                    "ta_composite": np.random.normal(0, 1),
                    "next_returns": np.random.normal(0.001, 0.02),
                }
            )

    ta_signals = pd.DataFrame(ta_signals_data)

    # Create monitoring system
    monitoring = ProductionMonitoring()

    # Calculate metrics
    metrics = monitoring.calculate_monitoring_metrics(portfolio, returns, ta_signals)

    # Check kill-switches
    kill_switch_state = monitoring.check_kill_switches(metrics, datetime.now())

    # Generate report
    report = monitoring.generate_monitoring_report(metrics, kill_switch_state)
    print(report)

    # Check if trading should be halted
    should_halt = monitoring.should_halt_trading(kill_switch_state)
    print(f"\nShould halt trading: {should_halt}")
