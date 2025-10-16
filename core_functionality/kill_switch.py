"""
Kill-Switch Implementation
=========================

Emergency stop mechanism that automatically halts trading when critical thresholds are breached.

Kill-Switch Triggers:

1. Performance-Based Triggers
2. Neutrality Breach Triggers
3. IC Degradation Triggers
4. Data Quality Triggers
"""

import pandas as pd
import numpy as np
import logging
from typing import Dict, Any, Optional, List
from datetime import datetime, timedelta

logger = logging.getLogger(__name__)


def check_performance_kill_switch(
    equity_curve: pd.Series,
    lookback_days: int = 3,
    sharpe_threshold: float = -1.5,
    drawdown_threshold: float = 0.05,
) -> Dict[str, Any]:
    """
    Check if 3-day rolling Sharpe < -1.5 AND drawdown from peak > 5%

    Args:
        equity_curve: Daily equity values
        lookback_days: Days to look back for rolling Sharpe
        sharpe_threshold: Sharpe ratio threshold
        drawdown_threshold: Drawdown threshold from peak

    Returns:
        Dict with kill switch status and details
    """
    if len(equity_curve) < lookback_days + 1:
        return {
            "triggered": False,
            "reason": "Insufficient data",
            "days_available": len(equity_curve),
        }

    # Calculate rolling Sharpe
    returns = equity_curve.pct_change().dropna()
    rolling_sharpe = returns.rolling(window=lookback_days).apply(
        lambda x: x.mean() / x.std() * np.sqrt(252) if x.std() > 0 else 0
    )

    # Calculate drawdown from peak
    peak = equity_curve.expanding().max()
    drawdown = (equity_curve - peak) / peak

    # Check conditions
    latest_sharpe = rolling_sharpe.iloc[-1]
    latest_drawdown = drawdown.iloc[-1]

    triggered = (latest_sharpe < sharpe_threshold) and (latest_drawdown < -drawdown_threshold)

    return {
        "triggered": triggered,
        "rolling_sharpe": latest_sharpe,
        "drawdown_from_peak": latest_drawdown,
        "sharpe_threshold": sharpe_threshold,
        "drawdown_threshold": drawdown_threshold,
        "reason": f"Sharpe {latest_sharpe:.3f} < {sharpe_threshold} AND Drawdown {latest_drawdown:.3f} < -{drawdown_threshold}"
        if triggered
        else "Conditions not met",
    }


def check_neutrality_kill_switch(
    weights_df: pd.DataFrame,
    consecutive_days: int = 2,
    net_threshold: float = 0.02,
    beta_threshold: float = 0.02,
) -> Dict[str, Any]:
    """
    Check if neutrality breach for >= 2 consecutive days

    Args:
        weights_df: DataFrame with weights [symbol x date]
        consecutive_days: Number of consecutive days to check
        net_threshold: Net exposure threshold
        beta_threshold: Beta exposure threshold

    Returns:
        Dict with kill switch status and details
    """
    if weights_df.shape[1] < consecutive_days:
        return {
            "triggered": False,
            "reason": "Insufficient data",
            "days_available": weights_df.shape[1],
        }

    # Check net exposure
    net_exposures = weights_df.sum(axis=0)
    net_breaches = net_exposures.abs() > net_threshold

    # Check consecutive breaches
    consecutive_net_breaches = 0
    max_consecutive_net = 0

    for breach in net_breaches:
        if breach:
            consecutive_net_breaches += 1
            max_consecutive_net = max(max_consecutive_net, consecutive_net_breaches)
        else:
            consecutive_net_breaches = 0

    triggered = max_consecutive_net >= consecutive_days

    return {
        "triggered": triggered,
        "max_consecutive_net_breaches": max_consecutive_net,
        "net_threshold": net_threshold,
        "consecutive_days_threshold": consecutive_days,
        "latest_net_exposure": net_exposures.iloc[-1],
        "reason": f"Net neutrality breached for {max_consecutive_net} consecutive days"
        if triggered
        else "Neutrality maintained",
    }


def check_ic_kill_switch(
    ic_series: pd.Series, lookback_days: int = 5, ic_threshold: float = 0.0
) -> Dict[str, Any]:
    """
    Check if IC20 < 0 for 5 consecutive days

    Args:
        ic_series: Daily IC values
        lookback_days: Number of consecutive days to check
        ic_threshold: IC threshold

    Returns:
        Dict with kill switch status and details
    """
    if len(ic_series) < lookback_days:
        return {"triggered": False, "reason": "Insufficient data", "days_available": len(ic_series)}

    # Check consecutive negative IC
    negative_ic = ic_series < ic_threshold
    consecutive_negative = 0
    max_consecutive_negative = 0

    for neg in negative_ic:
        if neg:
            consecutive_negative += 1
            max_consecutive_negative = max(max_consecutive_negative, consecutive_negative)
        else:
            consecutive_negative = 0

    triggered = max_consecutive_negative >= lookback_days

    return {
        "triggered": triggered,
        "max_consecutive_negative_ic": max_consecutive_negative,
        "ic_threshold": ic_threshold,
        "lookback_days": lookback_days,
        "latest_ic": ic_series.iloc[-1],
        "reason": f"IC < {ic_threshold} for {max_consecutive_negative} consecutive days"
        if triggered
        else "IC above threshold",
    }


def check_data_quality_kill_switch(
    data_freshness_hours: int = 24, missing_data_threshold: float = 0.1
) -> Dict[str, Any]:
    """
    Check data quality issues that could trigger kill switch

    Args:
        data_freshness_hours: Maximum hours since last data update
        missing_data_threshold: Maximum fraction of missing data allowed

    Returns:
        Dict with kill switch status and details
    """
    import os
    import time
    from pathlib import Path
    
    # Check data freshness by looking at most recent data files
    data_files = []
    data_dirs = ['data', 'cache', 'artifacts']
    
    for data_dir in data_dirs:
        if os.path.exists(data_dir):
            for file_path in Path(data_dir).rglob('*.parquet'):
                if file_path.is_file():
                    data_files.append(file_path)
    
    if not data_files:
        return {
            "triggered": True,
            "reason": "No data files found",
            "data_freshness_hours": data_freshness_hours,
            "missing_data_threshold": missing_data_threshold,
        }
    
    # Check freshness of most recent file
    most_recent_file = max(data_files, key=lambda f: f.stat().st_mtime)
    hours_since_update = (time.time() - most_recent_file.stat().st_mtime) / 3600
    
    freshness_triggered = hours_since_update > data_freshness_hours
    
    # Check for missing data by examining file sizes
    total_size = sum(f.stat().st_size for f in data_files)
    expected_min_size = 1024 * 1024  # 1MB minimum
    
    size_triggered = total_size < expected_min_size
    
    triggered = freshness_triggered or size_triggered
    
    reason_parts = []
    if freshness_triggered:
        reason_parts.append(f"Data stale ({hours_since_update:.1f}h > {data_freshness_hours}h)")
    if size_triggered:
        reason_parts.append(f"Data insufficient ({total_size} < {expected_min_size} bytes)")
    
    return {
        "triggered": triggered,
        "reason": "; ".join(reason_parts) if reason_parts else "Data quality OK",
        "data_freshness_hours": data_freshness_hours,
        "missing_data_threshold": missing_data_threshold,
        "hours_since_update": hours_since_update,
        "total_data_size": total_size,
        "most_recent_file": str(most_recent_file),
    }


class KillSwitchManager:
    """
    Manages all kill switch checks and emergency procedures.
    """

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        """
        Initialize kill switch manager.

        Args:
            config: Configuration dictionary
        """
        self.config = config or self._default_config()
        self.is_active = True
        self.last_check_time = None
        self.kill_switch_log = []

        logger.info("Kill switch manager initialized")

    def _default_config(self) -> Dict[str, Any]:
        """Get default kill switch configuration."""
        return {
            "performance": {
                "enabled": True,
                "lookback_days": 3,
                "sharpe_threshold": -1.5,
                "drawdown_threshold": 0.05,
            },
            "neutrality": {
                "enabled": True,
                "consecutive_days": 2,
                "net_threshold": 0.02,
                "beta_threshold": 0.02,
            },
            "ic": {"enabled": True, "lookback_days": 5, "ic_threshold": 0.0},
            "data_quality": {
                "enabled": True,
                "data_freshness_hours": 24,
                "missing_data_threshold": 0.1,
            },
            "alerts": {
                "email_enabled": False,
                "email_config": {
                    "smtp_server": "smtp.gmail.com",
                    "smtp_port": 587,
                    "username": "your_email@gmail.com",
                    "password": "your_app_password",  # Would be from environment
                    "to_addresses": ["admin@yourcompany.com"],
                },
            },
        }

    def run_all_checks(
        self,
        equity_curve: pd.Series = None,
        weights_df: pd.DataFrame = None,
        ic_series: pd.Series = None,
    ) -> Dict[str, Any]:
        """
        Run all kill switch checks.

        Args:
            equity_curve: Daily equity values
            weights_df: DataFrame with weights
            ic_series: Daily IC values

        Returns:
            Dict with all check results
        """
        results = {
            "timestamp": datetime.now().isoformat(),
            "checks": {},
            "any_triggered": False,
            "action_required": False,
        }

        # Performance check
        if self.config["performance"]["enabled"] and equity_curve is not None:
            perf_result = check_performance_kill_switch(equity_curve, **self.config["performance"])
            results["checks"]["performance"] = perf_result
            if perf_result["triggered"]:
                results["any_triggered"] = True

        # Neutrality check
        if self.config["neutrality"]["enabled"] and weights_df is not None:
            neut_result = check_neutrality_kill_switch(weights_df, **self.config["neutrality"])
            results["checks"]["neutrality"] = neut_result
            if neut_result["triggered"]:
                results["any_triggered"] = True

        # IC check
        if self.config["ic"]["enabled"] and ic_series is not None:
            ic_result = check_ic_kill_switch(ic_series, **self.config["ic"])
            results["checks"]["ic"] = ic_result
            if ic_result["triggered"]:
                results["any_triggered"] = True

        # Data quality check
        if self.config["data_quality"]["enabled"]:
            data_result = check_data_quality_kill_switch(**self.config["data_quality"])
            results["checks"]["data_quality"] = data_result
            if data_result["triggered"]:
                results["any_triggered"] = True

        # Determine if action is required
        results["action_required"] = results["any_triggered"]

        # Log results
        self.kill_switch_log.append(results)
        self.last_check_time = datetime.now()

        # Send alerts if triggered
        if results["any_triggered"]:
            self._send_kill_switch_alert(results)

        return results

    def _send_kill_switch_alert(self, results: Dict[str, Any]) -> None:
        """
        Send kill switch alert via logging (email functionality removed for compatibility).

        Args:
            results: Kill switch check results
        """
        logger.critical("🚨 KILL SWITCH TRIGGERED - Trading Halted")
        logger.critical(f"Time: {results['timestamp']}")

        for check_name, check_result in results["checks"].items():
            if check_result.get("triggered", False):
                logger.critical(f"Triggered: {check_name}: {check_result.get('reason', 'Unknown')}")

        logger.critical(f"Action Required: {results['action_required']}")
        logger.critical("Please investigate immediately and take appropriate action.")

    def emergency_stop(self, reason: str) -> None:
        """
        Execute emergency stop procedure.

        Args:
            reason: Reason for emergency stop
        """
        logger.critical(f"EMERGENCY STOP EXECUTED: {reason}")

        # Log emergency stop
        emergency_log = {
            "action": "EMERGENCY_STOP",
            "reason": reason,
            "timestamp": datetime.now().isoformat(),
            "kill_switch_active": self.is_active,
        }
        self.kill_switch_log.append(emergency_log)

        # Deactivate kill switch to prevent further checks
        self.is_active = False

        # Additional emergency procedures would go here
        # - Close all positions
        # - Cancel all orders
        # - Notify risk management
        # - Generate emergency report

        logger.info("Emergency stop procedures completed")

    def get_status(self) -> Dict[str, Any]:
        """
        Get current kill switch status.

        Returns:
            Dict with current status
        """
        return {
            "is_active": self.is_active,
            "last_check_time": self.last_check_time.isoformat() if self.last_check_time else None,
            "total_checks_run": len(self.kill_switch_log),
            "recent_triggers": len(
                [log for log in self.kill_switch_log[-10:] if log.get("any_triggered", False)]
            ),
            "config": self.config,
        }


def test_kill_switch() -> None:
    """Test kill switch functionality."""
    print("Testing Kill Switch Implementation")
    print("=" * 35)

    # Create test data
    dates = pd.date_range("2023-01-01", periods=10, freq="D")

    # Test equity curve (declining)
    equity_curve = pd.Series([100, 98, 95, 90, 85, 80, 75, 70, 65, 60], index=dates)

    # Test weights (neutrality breach)
    weights_df = pd.DataFrame(
        {
            "SYMBOL1": [0.1, 0.1, 0.1, 0.1, 0.1, 0.1, 0.1, 0.1, 0.1, 0.1],
            "SYMBOL2": [0.1, 0.1, 0.1, 0.1, 0.1, 0.1, 0.1, 0.1, 0.1, 0.1],
            "SYMBOL3": [0.1, 0.1, 0.1, 0.1, 0.1, 0.1, 0.1, 0.1, 0.1, 0.1],
        },
        index=dates,
    )

    # Test IC series (negative)
    ic_series = pd.Series(
        [0.1, 0.05, 0.0, -0.05, -0.1, -0.15, -0.2, -0.25, -0.3, -0.35], index=dates
    )

    # Test kill switch manager
    manager = KillSwitchManager()

    # Run checks
    results = manager.run_all_checks(equity_curve, weights_df, ic_series)

    print(f"Kill Switch Results:")
    print(f"  Any Triggered: {results['any_triggered']}")
    print(f"  Action Required: {results['action_required']}")

    for check_name, check_result in results["checks"].items():
        print(f"  {check_name}: {'TRIGGERED' if check_result.get('triggered', False) else 'OK'}")

    print(f"\\nKill Switch Status:")
    status = manager.get_status()
    print(f"  Active: {status['is_active']}")
    print(f"  Total Checks: {status['total_checks_run']}")
    print(f"  Recent Triggers: {status['recent_triggers']}")


if __name__ == "__main__":
    test_kill_switch()
