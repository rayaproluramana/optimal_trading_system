#!/usr/bin/env python3
"""
Real-time Monitoring Dashboard
==============================

Tracks key metrics for Phase-1 canary rollout:
- Direction: corr(W_t, R_fwd_t)
- IC20: 20-day rolling IC
- Exposure: gross/net/beta
- Breadth: effective breadth
- Turnover: daily turnover
- Cost bias: slippage vs model
"""

import sys
import logging
import pandas as pd
import numpy as np
from pathlib import Path
from datetime import datetime, timezone, timedelta
from typing import Dict, Any, List
import json

# Add project root to path
sys.path.append(str(Path(__file__).parent.parent))

from core_functionality.backtest_config import BacktestConfigManager
from core_functionality.ta_only_backtest import create_ta_backtest

# Setup logging
logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


class MonitoringDashboard:
    """Real-time monitoring dashboard for canary rollout."""

    def __init__(self):
        self.config_manager = BacktestConfigManager()
        self.config = self.config_manager.get_config("debug_baseline")
        self.metrics_history = []

    def calculate_real_time_metrics(
        self, portfolio_df: pd.DataFrame, returns_df: pd.DataFrame
    ) -> Dict[str, Any]:
        """Calculate all monitoring metrics."""

        metrics = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "direction": self._calculate_direction_metric(portfolio_df, returns_df),
            "ic20": self._calculate_ic20_metric(portfolio_df, returns_df),
            "exposure": self._calculate_exposure_metrics(portfolio_df),
            "breadth": self._calculate_breadth_metrics(portfolio_df),
            "turnover": self._calculate_turnover_metrics(portfolio_df),
            "cost_bias": self._calculate_cost_bias_metrics(portfolio_df),
        }

        # Store in history
        self.metrics_history.append(metrics)

        return metrics

    def _calculate_direction_metric(
        self, portfolio_df: pd.DataFrame, returns_df: pd.DataFrame
    ) -> Dict[str, Any]:
        """Calculate direction metric: corr(W_t, R_fwd_t)"""
        try:
            if portfolio_df.empty or returns_df.empty:
                return {"value": np.nan, "status": "error", "message": "Empty data"}

            merged = pd.merge(portfolio_df, returns_df, on=["symbol", "date"], how="inner")
            if len(merged) < 2:
                return {"value": np.nan, "status": "error", "message": "Insufficient data"}

            correlation = merged["weight"].corr(merged["ret_fwd"])

            if np.isnan(correlation):
                status = "warning"
                message = "Correlation is NaN"
            elif correlation >= 0.005:
                status = "good"
                message = "Direction positive"
            elif correlation >= 0.0:
                status = "warning"
                message = "Direction weak positive"
            else:
                status = "critical"
                message = "Direction negative"

            return {"value": correlation, "status": status, "message": message, "target": 0.005}

        except Exception as e:
            return {"value": np.nan, "status": "error", "message": f"Error: {e}"}

    def _calculate_ic20_metric(
        self, portfolio_df: pd.DataFrame, returns_df: pd.DataFrame
    ) -> Dict[str, Any]:
        """Calculate 20-day rolling IC."""
        try:
            if portfolio_df.empty or returns_df.empty:
                return {"value": np.nan, "status": "error", "message": "Empty data"}

            merged = pd.merge(portfolio_df, returns_df, on=["symbol", "date"], how="inner")
            if len(merged) < 20:
                return {
                    "value": np.nan,
                    "status": "warning",
                    "message": "Insufficient data for IC20",
                }

            # Calculate rolling IC
            merged = merged.sort_values("date")
            rolling_ic = (
                merged.groupby("date")
                .apply(lambda x: x["weight"].corr(x["ret_fwd"]) if len(x) >= 2 else np.nan)
                .rolling(20, min_periods=10)
                .mean()
            )

            current_ic20 = rolling_ic.iloc[-1] if not rolling_ic.empty else np.nan

            if np.isnan(current_ic20):
                status = "warning"
                message = "IC20 is NaN"
            elif current_ic20 >= 0.01:
                status = "good"
                message = "IC20 strong positive"
            elif current_ic20 >= 0.0:
                status = "warning"
                message = "IC20 weak positive"
            else:
                status = "critical"
                message = "IC20 negative"

            return {"value": current_ic20, "status": status, "message": message, "target": 0.0}

        except Exception as e:
            return {"value": np.nan, "status": "error", "message": f"Error: {e}"}

    def _calculate_exposure_metrics(self, portfolio_df: pd.DataFrame) -> Dict[str, Any]:
        """Calculate exposure metrics: gross/net/beta."""
        try:
            if portfolio_df.empty:
                return {"gross": np.nan, "net": np.nan, "status": "error"}

            # Calculate daily exposures
            daily_exposures = (
                portfolio_df.groupby("date")
                .agg({"weight": ["sum", lambda x: x.abs().sum()]})
                .round(4)
            )

            daily_exposures.columns = ["net", "gross"]

            avg_gross = daily_exposures["gross"].mean()
            avg_net = daily_exposures["net"].abs().mean()
            max_net = daily_exposures["net"].abs().max()

            # Status based on neutrality
            if max_net <= 0.02:
                status = "good"
                message = "Neutrality maintained"
            elif max_net <= 0.05:
                status = "warning"
                message = "Neutrality slightly breached"
            else:
                status = "critical"
                message = "Neutrality significantly breached"

            return {
                "gross": avg_gross,
                "net": avg_net,
                "max_net": max_net,
                "status": status,
                "message": message,
                "target": 0.02,
            }

        except Exception as e:
            return {"gross": np.nan, "net": np.nan, "status": "error", "message": f"Error: {e}"}

    def _calculate_breadth_metrics(self, portfolio_df: pd.DataFrame) -> Dict[str, Any]:
        """Calculate breadth metrics: effective breadth."""
        try:
            if portfolio_df.empty:
                return {"eb": np.nan, "names": 0, "status": "error"}

            # Calculate daily effective breadth
            daily_eb = portfolio_df.groupby("date").apply(
                lambda x: 1 / (x["weight"] ** 2).sum() if (x["weight"] ** 2).sum() > 0 else 0
            )

            avg_eb = daily_eb.mean()
            avg_names = portfolio_df.groupby("date").size().mean()

            # Status based on breadth targets
            if avg_eb >= 3.5 or avg_names >= 10:
                status = "good"
                message = "Breadth target met"
            elif avg_eb >= 2.0 or avg_names >= 5:
                status = "warning"
                message = "Breadth below target"
            else:
                status = "critical"
                message = "Breadth critically low"

            return {
                "eb": avg_eb,
                "names": avg_names,
                "status": status,
                "message": message,
                "target_eb": 3.5,
                "target_names": 10,
            }

        except Exception as e:
            return {"eb": np.nan, "names": 0, "status": "error", "message": f"Error: {e}"}

    def _calculate_turnover_metrics(self, portfolio_df: pd.DataFrame) -> Dict[str, Any]:
        """Calculate turnover metrics."""
        try:
            if portfolio_df.empty:
                return {"turnover": np.nan, "status": "error"}

            # Simplified turnover calculation (in production, use actual turnover)
            # For now, simulate based on weight changes
            daily_changes = portfolio_df.groupby("date")["weight"].apply(
                lambda x: x.diff().abs().sum()
            )

            avg_turnover = daily_changes.mean() * 100  # Convert to percentage

            # Status based on turnover band
            if 5.0 <= avg_turnover <= 15.0:
                status = "good"
                message = "Turnover in target band"
            elif avg_turnover < 5.0:
                status = "warning"
                message = "Turnover too low"
            else:
                status = "critical"
                message = "Turnover too high"

            return {
                "turnover": avg_turnover,
                "status": status,
                "message": message,
                "target_min": 5.0,
                "target_max": 15.0,
            }

        except Exception as e:
            return {"turnover": np.nan, "status": "error", "message": f"Error: {e}"}

    def _calculate_cost_bias_metrics(self, portfolio_df: pd.DataFrame) -> Dict[str, Any]:
        """Calculate cost bias metrics."""
        try:
            if portfolio_df.empty:
                return {"cost_bias": np.nan, "status": "error"}

            # Simplified cost bias calculation (in production, use actual costs)
            # For now, simulate based on turnover
            daily_changes = portfolio_df.groupby("date")["weight"].apply(
                lambda x: x.diff().abs().sum()
            )

            # Simulate cost bias (bps per day)
            cost_bias = daily_changes.mean() * 10000  # Convert to bps

            # Status based on cost bias target
            if cost_bias < 0.5:
                status = "good"
                message = "Cost bias acceptable"
            elif cost_bias < 1.0:
                status = "warning"
                message = "Cost bias elevated"
            else:
                status = "critical"
                message = "Cost bias too high"

            return {"cost_bias": cost_bias, "status": status, "message": message, "target": 0.5}

        except Exception as e:
            return {"cost_bias": np.nan, "status": "error", "message": f"Error: {e}"}

    def display_dashboard(self, metrics: Dict[str, Any]):
        """Display the monitoring dashboard."""
        print("\n" + "=" * 80)
        print("📊 REAL-TIME MONITORING DASHBOARD")
        print("=" * 80)
        print(f"Timestamp: {metrics['timestamp']}")
        print()

        # Direction
        direction = metrics["direction"]
        status_icon = {"good": "✅", "warning": "⚠️", "critical": "❌", "error": "💥"}
        print(
            f"🎯 Direction: {status_icon.get(direction['status'], '❓')} {direction['value']:.4f}"
        )
        print(f"   {direction['message']} (target ≥ {direction['target']})")
        print()

        # IC20
        ic20 = metrics["ic20"]
        print(f"📈 IC20: {status_icon.get(ic20['status'], '❓')} {ic20['value']:.4f}")
        print(f"   {ic20['message']} (target ≥ {ic20['target']})")
        print()

        # Exposure
        exposure = metrics["exposure"]
        print(f"⚖️ Exposure: {status_icon.get(exposure['status'], '❓')}")
        print(
            f"   Gross: {exposure['gross']:.3f}, Net: {exposure['net']:.3f}, Max Net: {exposure['max_net']:.3f}"
        )
        print(f"   {exposure['message']} (target ≤ {exposure['target']})")
        print()

        # Breadth
        breadth = metrics["breadth"]
        print(f"📊 Breadth: {status_icon.get(breadth['status'], '❓')}")
        print(f"   EB: {breadth['eb']:.2f}, Names/day: {breadth['names']:.1f}")
        print(
            f"   {breadth['message']} (target: EB≥{breadth['target_eb']} or ≥{breadth['target_names']} names)"
        )
        print()

        # Turnover
        turnover = metrics["turnover"]
        print(
            f"🔄 Turnover: {status_icon.get(turnover['status'], '❓')} {turnover['turnover']:.1f}%"
        )
        print(
            f"   {turnover['message']} (target: {turnover['target_min']}-{turnover['target_max']}%)"
        )
        print()

        # Cost Bias
        cost_bias = metrics["cost_bias"]
        print(
            f"💰 Cost Bias: {status_icon.get(cost_bias['status'], '❓')} {cost_bias['cost_bias']:.1f} bps"
        )
        print(f"   {cost_bias['message']} (target < {cost_bias['target']} bps)")
        print()

        # Overall Status
        all_statuses = [
            direction["status"],
            ic20["status"],
            exposure["status"],
            breadth["status"],
            turnover["status"],
            cost_bias["status"],
        ]

        if "critical" in all_statuses:
            overall_status = "❌ CRITICAL"
        elif "error" in all_statuses:
            overall_status = "💥 ERROR"
        elif "warning" in all_statuses:
            overall_status = "⚠️ WARNING"
        else:
            overall_status = "✅ GOOD"

        print(f"🚦 Overall Status: {overall_status}")
        print("=" * 80)

    def save_metrics(self, filename: str = None):
        """Save metrics history to file."""
        if filename is None:
            filename = f"monitoring_metrics_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"

        filepath = Path("results") / filename
        filepath.parent.mkdir(exist_ok=True)

        with open(filepath, "w") as f:
            json.dump(self.metrics_history, f, indent=2)

        logger.info(f"Metrics saved to {filepath}")


def main():
    """Run monitoring dashboard."""
    logger.info("📊 Starting Real-time Monitoring Dashboard...")

    dashboard = MonitoringDashboard()

    # Load configuration
    symbols = dashboard.config.get_symbols()[:20]  # Sample for monitoring
    start_date = datetime.now(timezone.utc) - timedelta(days=30)
    end_date = datetime.now(timezone.utc)

    # Run backtest to get data
    ta_system = create_ta_backtest(
        symbols,
        start_date,
        end_date,
        max_positions=10,
        max_weight=0.15,
        ensure_historical_data=False,
    )

    results = ta_system.run_ta_backtest()
    portfolio_df = results.get("portfolio", pd.DataFrame())

    if portfolio_df.empty:
        logger.error("❌ No portfolio data generated")
        return False

    # Prepare returns data
    returns_df = portfolio_df[["symbol", "date", "ret_fwd"]].copy()

    # Calculate metrics
    metrics = dashboard.calculate_real_time_metrics(portfolio_df, returns_df)

    # Display dashboard
    dashboard.display_dashboard(metrics)

    # Save metrics
    dashboard.save_metrics()

    logger.info("🎯 Monitoring dashboard completed!")
    return True


if __name__ == "__main__":
    main()
