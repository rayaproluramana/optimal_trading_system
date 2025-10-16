"""
Canary Gates Implementation
==========================

Auto-enforced production gates that monitor key performance metrics and automatically trigger alerts or stops when thresholds are breached.

Gate Implementations:

1. Direction Gate
2. Neutrality Gate
3. Breadth Gate
4. Turnover Gate
5. Cost Gate
6. Health Gate
"""

import pandas as pd
import numpy as np
import logging
from typing import Dict, Any, Optional
from datetime import datetime, timedelta

logger = logging.getLogger(__name__)


def check_direction_gate(weights_df: pd.DataFrame, returns_df: pd.DataFrame) -> Dict[str, Any]:
    """
    Check if mean corr(W_t, ret_fwd_t) ≥ +0.005

    Returns:
        Dict with status, correlation value, and alert level
    """
    # Calculate daily correlations
    correlations = []
    for date in weights_df.columns:
        if date in returns_df.columns:
            w = weights_df[date].fillna(0.0)
            r = returns_df[date].reindex(w.index).fillna(0.0)

            if (w.abs().sum() > 0) and (r.notna().sum() >= 10):
                corr = np.corrcoef(w, r)[0, 1]
                if not np.isnan(corr):
                    correlations.append(corr)

    mean_corr = np.mean(correlations) if correlations else 0.0

    # Determine alert level
    if mean_corr >= 0.005:
        status = "GREEN"
        alert_level = "NONE"
    elif mean_corr >= 0.003:
        status = "YELLOW"
        alert_level = "WARNING"
    elif mean_corr >= 0.001:
        status = "ORANGE"
        alert_level = "CRITICAL"
    else:
        status = "RED"
        alert_level = "EMERGENCY"

    return {
        "status": status,
        "correlation": mean_corr,
        "alert_level": alert_level,
        "threshold": 0.005,
        "days_checked": len(correlations),
    }


def check_neutrality_gate(weights_df: pd.DataFrame, beta_df: pd.DataFrame = None) -> Dict[str, Any]:
    """
    Check if |net| ≤ 0.02 and |β·w| ≤ 0.02 after L1 renorm

    Returns:
        Dict with status, net exposure, beta exposure, and alert level
    """
    latest_weights = weights_df.iloc[:, -1].fillna(0.0)

    # Net exposure check
    net_exposure = latest_weights.sum()
    net_breach = abs(net_exposure) > 0.02

    # Beta exposure check (if beta data available)
    beta_exposure = 0.0
    beta_breach = False
    if beta_df is not None and not beta_df.empty:
        latest_beta = beta_df.iloc[:, -1].reindex(latest_weights.index).fillna(0.0)
        beta_exposure = (latest_weights * latest_beta).sum()
        beta_breach = abs(beta_exposure) > 0.02

    # Determine status
    if not net_breach and not beta_breach:
        status = "GREEN"
        alert_level = "NONE"
    elif abs(net_exposure) <= 0.025 and abs(beta_exposure) <= 0.025:
        status = "YELLOW"
        alert_level = "WARNING"
    elif abs(net_exposure) <= 0.03 and abs(beta_exposure) <= 0.03:
        status = "ORANGE"
        alert_level = "CRITICAL"
    else:
        status = "RED"
        alert_level = "EMERGENCY"

    return {
        "status": status,
        "net_exposure": net_exposure,
        "beta_exposure": beta_exposure,
        "net_breach": net_breach,
        "beta_breach": beta_breach,
        "alert_level": alert_level,
        "threshold": 0.02,
    }


def check_breadth_gate(
    weights_df: pd.DataFrame, min_breadth: float = 3.5, min_names: int = 10
) -> Dict[str, Any]:
    """
    Check if Effective Breadth ≥ 3.5 or active names ≥ 10

    Returns:
        Dict with status, effective breadth, active names, and alert level
    """
    latest_weights = weights_df.iloc[:, -1].fillna(0.0)

    # Calculate effective breadth
    non_zero_weights = latest_weights[latest_weights.abs() > 1e-6]
    if len(non_zero_weights) == 0:
        effective_breadth = 0.0
    else:
        weights_normalized = non_zero_weights.abs() / non_zero_weights.abs().sum()
        effective_breadth = 1.0 / (weights_normalized**2).sum()

    # Count active positions
    active_names = len(non_zero_weights)

    # Check if either condition is met
    breadth_ok = effective_breadth >= min_breadth
    names_ok = active_names >= min_names

    # Determine status
    if breadth_ok or names_ok:
        status = "GREEN"
        alert_level = "NONE"
    elif effective_breadth >= min_breadth * 0.8 or active_names >= min_names * 0.8:
        status = "YELLOW"
        alert_level = "WARNING"
    elif effective_breadth >= min_breadth * 0.6 or active_names >= min_names * 0.6:
        status = "ORANGE"
        alert_level = "CRITICAL"
    else:
        status = "RED"
        alert_level = "EMERGENCY"

    return {
        "status": status,
        "effective_breadth": effective_breadth,
        "active_names": active_names,
        "breadth_ok": breadth_ok,
        "names_ok": names_ok,
        "alert_level": alert_level,
        "min_breadth": min_breadth,
        "min_names": min_names,
    }


def check_turnover_gate(
    weights_df: pd.DataFrame, costs_config: Dict[str, Any] = None
) -> Dict[str, Any]:
    """
    Check if turnover is in 5-15%/day range and cost bias < 0.5 bps/day

    Returns:
        Dict with status, turnover, cost bias, and alert level
    """
    if costs_config is None:
        costs_config = {"per_trade_bps": 5, "slippage_bps": 10}

    # Calculate daily turnover
    if weights_df.shape[1] < 2:
        turnover = 0.0
    else:
        w_prev = weights_df.iloc[:, -2].fillna(0.0)
        w_curr = weights_df.iloc[:, -1].fillna(0.0)

        # Align indices
        common_idx = w_prev.index.intersection(w_curr.index)
        w_prev = w_prev.reindex(common_idx).fillna(0.0)
        w_curr = w_curr.reindex(common_idx).fillna(0.0)

        turnover = 0.5 * (w_curr - w_prev).abs().sum()

    turnover_pct = turnover * 100  # Convert to percentage

    # Calculate cost bias (simplified model)
    cost_per_turnover = costs_config.get("per_trade_bps", 5) / 10000  # Convert bps to decimal
    cost_bias = turnover * cost_per_turnover * 10000  # Convert back to bps

    # Check thresholds
    turnover_ok = 5.0 <= turnover_pct <= 15.0
    cost_ok = cost_bias < 0.5

    # Determine status
    if turnover_ok and cost_ok:
        status = "GREEN"
        alert_level = "NONE"
    elif 3.0 <= turnover_pct <= 20.0 and cost_bias < 1.0:
        status = "YELLOW"
        alert_level = "WARNING"
    elif 1.0 <= turnover_pct <= 25.0 and cost_bias < 2.0:
        status = "ORANGE"
        alert_level = "CRITICAL"
    else:
        status = "RED"
        alert_level = "EMERGENCY"

    return {
        "status": status,
        "turnover_pct": turnover_pct,
        "cost_bias_bps": cost_bias,
        "turnover_ok": turnover_ok,
        "cost_ok": cost_ok,
        "alert_level": alert_level,
        "turnover_range": [5.0, 15.0],
        "cost_threshold": 0.5,
    }


def check_health_gate(weights_df: pd.DataFrame, sector_df: pd.DataFrame = None) -> Dict[str, Any]:
    """
    Check data freshness < 1 day, unique (symbol,date) index, 0 unknown sectors

    Returns:
        Dict with status, data freshness, index uniqueness, and alert level
    """
    issues = []

    # Check data freshness
    latest_date = weights_df.columns[-1]
    if isinstance(latest_date, str):
        latest_date = pd.to_datetime(latest_date)

    days_old = (datetime.now() - latest_date).days
    if days_old > 1:
        issues.append(f"Data is {days_old} days old")

    # Check index uniqueness
    if weights_df.index.duplicated().any():
        issues.append("Duplicate symbols in index")

    # Check unknown sectors
    if sector_df is not None:
        unknown_sectors = sector_df[sector_df["sector"] == "Unknown"]
        if len(unknown_sectors) > 0:
            issues.append(f"{len(unknown_sectors)} unknown sectors")

    # Determine status
    if len(issues) == 0:
        status = "GREEN"
        alert_level = "NONE"
    elif len(issues) == 1:
        status = "YELLOW"
        alert_level = "WARNING"
    elif len(issues) <= 2:
        status = "ORANGE"
        alert_level = "CRITICAL"
    else:
        status = "RED"
        alert_level = "EMERGENCY"

    return {
        "status": status,
        "issues": issues,
        "days_old": days_old,
        "alert_level": alert_level,
        "issue_count": len(issues),
    }


def run_all_canary_gates(
    weights_df: pd.DataFrame,
    returns_df: pd.DataFrame,
    beta_df: pd.DataFrame = None,
    sector_df: pd.DataFrame = None,
    costs_config: Dict[str, Any] = None,
) -> Dict[str, Any]:
    """
    Master gate controller that runs all canary gates and determines overall status.

    Returns:
        Dict with individual gate results and overall status
    """
    # Run all gates
    direction_result = check_direction_gate(weights_df, returns_df)
    neutrality_result = check_neutrality_gate(weights_df, beta_df)
    breadth_result = check_breadth_gate(weights_df)
    turnover_result = check_turnover_gate(weights_df, costs_config)
    health_result = check_health_gate(weights_df, sector_df)

    # Determine overall status
    gate_results = [
        direction_result,
        neutrality_result,
        breadth_result,
        turnover_result,
        health_result,
    ]
    statuses = [result["status"] for result in gate_results]

    # Count alerts
    alert_counts = {
        "GREEN": statuses.count("GREEN"),
        "YELLOW": statuses.count("YELLOW"),
        "ORANGE": statuses.count("ORANGE"),
        "RED": statuses.count("RED"),
    }

    # Overall status logic
    if alert_counts["RED"] > 0:
        overall_status = "RED"
    elif alert_counts["ORANGE"] > 0:
        overall_status = "ORANGE"
    elif alert_counts["YELLOW"] > 0:
        overall_status = "YELLOW"
    else:
        overall_status = "GREEN"

    return {
        "overall_status": overall_status,
        "direction": direction_result,
        "neutrality": neutrality_result,
        "breadth": breadth_result,
        "turnover": turnover_result,
        "health": health_result,
        "alert_counts": alert_counts,
        "timestamp": datetime.now().isoformat(),
    }


# Example usage in production
def example_usage():
    """Example of how to use canary gates in production."""
    # Load current data
    weights_df = pd.DataFrame()  # Your weights data
    returns_df = pd.DataFrame()  # Your returns data

    # Load configuration
    costs_config = {"per_trade_bps": 5, "slippage_bps": 10}

    # Run gates
    results = run_all_canary_gates(weights_df, returns_df, costs_config=costs_config)

    # Log results
    logger.info(f"Canary gates status: {results['overall_status']}")

    # Send alerts if needed
    if results["overall_status"] in ["ORANGE", "RED"]:
        logger.warning(f"Critical canary gate triggered: {results['overall_status']}")

    # Return results for dashboard
    return results


if __name__ == "__main__":
    # Test the canary gates
    example_usage()
