#!/usr/bin/env python3
"""
Gate Doctor: Automatic triage and remediation for gate failures.

This module implements a battle-tested playbook for diagnosing and fixing
gate failures in the progressive trading system.
"""

import json
import logging
from dataclasses import dataclass
from typing import Dict, List, Any, Optional, Tuple
import numpy as np
import pandas as pd
import yaml
from pathlib import Path

logger = logging.getLogger(__name__)


def _slip_days_from_report(rep: dict) -> tuple[int, int]:
    """
    Returns (current_days, trace_days).
    current_days: days with >=1 recorded slippage value
    trace_days:   total days present in slippage trace map
    """
    trace = (rep.get("trace", {}) or {}).get("slippage_bps", {}) or {}
    if isinstance(trace, dict):
        trace_days = len(trace)
        current_days = sum(1 for v in trace.values() if v and len(v) > 0)
    else:
        trace_days, current_days = 0, 0

    # If sections.slippage.metrics exists, prefer its explicit count(s)
    sec = (rep.get("sections", {}) or {}).get("slippage", {}) or {}
    met = sec.get("metrics", {}) or {}
    # Accept any of these if present, in order of preference:
    for k in ("n_days_nonempty", "effective_days", "n_days"):
        if isinstance(met.get(k), (int, float)):
            current_days = int(met[k])
            break
    return current_days, trace_days


def _slip_insufficient_alert(rep: dict) -> bool:
    """True if report explicitly says data is insufficient; defaults to False (do not auto-fail)."""
    sec = (rep.get("sections", {}) or {}).get("slippage", {}) or {}
    alerts = sec.get("alerts", {}) or {}
    # honor explicit alert if present, else assume sufficient (False)
    return bool(alerts.get("insufficient_data", False))


def _get_investor_metric(rep, key):
    inv = rep.get("investor_summary", {}) or {}
    if key in inv:
        return inv[key]
    pnl = rep.get("pnl", {}) or {}
    mapping = {
        "net_ir": "net_ir",
        "net_cagr": "net_cagr",
        "max_dd": "max_drawdown",
        "gross_ir": "gross_ir",
        "gross_cagr": "gross_cagr",
    }
    if key in mapping:
        return pnl.get(mapping[key], None)
    return None


@dataclass
class GateResult:
    """Result of a gate check."""

    name: str
    passed: bool
    value: float | dict
    threshold: float | dict
    reason: str = ""
    severity: str = "P2"  # P0=critical, P1=high, P2=medium


@dataclass
class RemediationAction:
    """A specific action to fix a gate failure."""

    action: str
    priority: int  # 1=highest, 3=lowest
    auto_remediable: bool = False
    requires_human: bool = False


@dataclass
class RemediationPlan:
    """Complete remediation plan for gate failures."""

    gate_name: str
    severity: str
    root_cause: str
    actions: List[RemediationAction]
    top_offenders: List[Dict[str, Any]] = None
    diagnostics: Dict[str, Any] = None


class GateDoctor:
    """Main Gate Doctor class for triage and remediation."""

    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.gate_config = config.get("gates", {})

    def gate_cmp(self, value: float, op: str, threshold: float, hysteresis: float = 0.002) -> bool:
        """Gate comparison with hysteresis to prevent flapping.

        Args:
            value: The actual value to compare
            op: Comparison operator ("ge", "le", "gt", "lt")
            threshold: The threshold value
            hysteresis: Hysteresis buffer to prevent flapping

        Returns:
            True if the gate passes with hysteresis applied
        """
        # Apply hysteresis: for "ge"/"gt" operations, require value >= threshold + hysteresis
        # For "le"/"lt" operations, require value <= threshold - hysteresis
        adj = threshold + (hysteresis if op in {"ge", "gt"} else -hysteresis)

        if op == "ge":
            return value >= adj
        elif op == "gt":
            return value > adj
        elif op == "le":
            return value <= adj
        elif op == "lt":
            return value < adj
        else:
            raise ValueError(f"Unknown operator: {op}")

    def diagnose_gates(self, report: Dict[str, Any]) -> List[RemediationPlan]:
        """Diagnose all gate failures and return remediation plans."""
        plans = []

        # Check each gate type
        plans.extend(self._check_slippage_gates(report))
        plans.extend(self._check_precision_gates(report))
        plans.extend(self._check_coverage_gates(report))
        plans.extend(self._check_stability_gates(report))

        return plans

    def _check_slippage_gates(self, report: Dict[str, Any]) -> List[RemediationPlan]:
        """Check slippage-related gates."""
        plans = []
        trace = report.get("trace", {})
        slip_traces = trace.get("slippage_bps", {})
        slippage_summary = report.get("slippage", {})

        # A) Coverage gate (min_days < 60) - use new helper functions
        current_days, trace_days = _slip_days_from_report(report)
        min_days_threshold = self.gate_config.get("costs", {}).get("min_days", 60)
        insufficient = _slip_insufficient_alert(report)

        # If the report explicitly marks sufficient data, pass.
        if not insufficient and current_days >= min_days_threshold:
            pass  # No plan needed
        else:
            missing_days = max(0, min_days_threshold - current_days)
            plans.append(
                RemediationPlan(
                    gate_name="slippage_coverage",
                    severity="P2",
                    root_cause="Insufficient slippage data days",
                    actions=[
                        RemediationAction(
                            action="Expand WF backfill or step size",
                            priority=1,
                            auto_remediable=True,
                        ),
                        RemediationAction(
                            action="Loosen pick threshold/top-K during backfill",
                            priority=2,
                            auto_remediable=True,
                        ),
                        RemediationAction(
                            action="Ensure holidays/half-days excluded from expected days",
                            priority=3,
                            auto_remediable=False,
                        ),
                    ],
                    diagnostics={
                        "current_days": current_days,
                        "required_days": min_days_threshold,
                        "trace_days": trace_days,
                        "missing_days": missing_days,
                    },
                )
            )

        # B) Missing data gate (if we had this metric)
        # This would check missing_pct > max_missing_pct

        # C) Magnitude gates (median_abs_bps / p95_abs_bps too high)
        slippage_metrics = report.get("sections", {}).get("slippage", {}).get("metrics", {})

        # Use recent metrics for gates (last 60 days) instead of full history
        mean_bps = slippage_metrics.get("recent_mean_abs_bps", 0.0)
        p99_bps = slippage_metrics.get("recent_p99_abs_bps", 0.0)
        outlier_share = slippage_metrics.get("recent_outlier_share", 0.0)

        # Get magnitude thresholds from config
        median_max = self.gate_config.get("costs", {}).get("median_abs_bps_max", 8.0)
        p95_max = self.gate_config.get("costs", {}).get("p95_abs_bps_max", 40.0)

        if mean_bps > median_max or p99_bps > p95_max:
            plans.append(
                RemediationPlan(
                    gate_name="slippage_magnitude",
                    severity="P1",
                    root_cause="Slippage magnitude too high",
                    actions=[
                        RemediationAction(
                            action="Reduce trading aggressiveness: lower target turnover",
                            priority=1,
                            auto_remediable=True,
                        ),
                        RemediationAction(
                            action="Add ADV% caps and per-name weight limits",
                            priority=1,
                            auto_remediable=True,
                        ),
                        RemediationAction(
                            action="Apply liquidity filters: min ADV, max spread threshold",
                            priority=2,
                            auto_remediable=True,
                        ),
                        RemediationAction(
                            action="Validate sign & ref: re-check _signed_slippage_bps",
                            priority=2,
                            auto_remediable=False,
                            requires_human=True,
                        ),
                    ],
                    diagnostics={
                        "recent_mean_bps": mean_bps,
                        "recent_p99_bps": p99_bps,
                        "median_max": median_max,
                        "p95_max": p95_max,
                        "recent_window_days": slippage_metrics.get("recent_window_days", 60),
                    },
                )
            )

        # D) Outlier gate (share of |slip|>100 bps too high)
        outlier_threshold = self.gate_config.get("costs", {}).get(
            "outlier_abs_bps_threshold", 100.0
        )
        outlier_max_share = self.gate_config.get("costs", {}).get("outlier_max_share", 0.005)

        # Calculate outlier share from recent metrics
        outlier_share = slippage_metrics.get("recent_outlier_share", 0.0)

        if outlier_share > outlier_max_share:
            plans.append(
                RemediationPlan(
                    gate_name="slippage_outliers",
                    severity="P1",
                    root_cause="Too many extreme slippage outliers",
                    actions=[
                        RemediationAction(
                            action="Add corporate action & split/calendar filter",
                            priority=1,
                            auto_remediable=False,
                            requires_human=True,
                        ),
                        RemediationAction(
                            action="Hard 'no trade' rules when spread_bps > cap",
                            priority=1,
                            auto_remediable=True,
                        ),
                        RemediationAction(
                            action="Winsorize outliers for gating stats only",
                            priority=2,
                            auto_remediable=True,
                        ),
                    ],
                    diagnostics={
                        "recent_outlier_share": outlier_share,
                        "outlier_max_share": outlier_max_share,
                        "outlier_threshold": outlier_threshold,
                        "recent_window_days": slippage_metrics.get("recent_window_days", 60),
                    },
                )
            )

        return plans

    def _check_precision_gates(self, report: Dict[str, Any]) -> List[RemediationPlan]:
        """Check precision-related gates."""
        plans = []

        # Get precision from multiple possible locations
        precision_data = report.get("precision", {}) or {}
        investor_summary = report.get("investor_summary", {}) or {}

        # Try to get p_at_top from precision section first, then investor_summary
        p_at_top = precision_data.get("p_at_top")
        if p_at_top is None:
            p_at_top = investor_summary.get("p_at_top")

        # If still None, try to compute from traces
        if p_at_top is None:
            trace = report.get("trace", {}) or {}
            hits = trace.get("precision_hits", {}) or {}
            count = trace.get("precision_count", {}) or {}
            total_hits = sum(hits.values())
            total_cnt = sum(count.values())
            p_at_top = (total_hits / total_cnt) if total_cnt > 0 else None

        threshold = (
            self.gate_config.get("performance", {}).get("precision", {}).get("threshold", 0.5)
        )
        hysteresis = 0.002

        # If precision is None, treat as missing metric (not a P1 failure)
        if p_at_top is None:
            plans.append(
                RemediationPlan(
                    gate_name="precision_threshold",
                    severity="P2",
                    root_cause="Precision metric missing from report",
                    actions=[
                        RemediationAction(
                            action="Check precision trace generation in backtest engine",
                            priority=1,
                            auto_remediable=False,
                            requires_human=True,
                        ),
                        RemediationAction(
                            action="Verify precision configuration in metrics section",
                            priority=2,
                            auto_remediable=False,
                            requires_human=True,
                        ),
                    ],
                    diagnostics={
                        "p_at_top": None,
                        "threshold": threshold,
                        "metric_missing": True,
                    },
                    top_offenders=None,
                )
            )
        else:
            # Use hysteresis-aware comparison
            # For precision, we want p_at_top >= threshold, so use "ge" operator
            passes_with_hysteresis = self.gate_cmp(p_at_top, "ge", threshold, hysteresis=hysteresis)

            if not passes_with_hysteresis:
                effective_threshold = threshold + hysteresis
                gap = effective_threshold - p_at_top
                plans.append(
                    RemediationPlan(
                        gate_name="precision_threshold",
                        severity="P1",
                        root_cause="Precision below threshold (with hysteresis)",
                        actions=[
                            RemediationAction(
                                action="Review model performance and feature engineering",
                                priority=1,
                                auto_remediable=False,
                                requires_human=True,
                            ),
                            RemediationAction(
                                action="Adjust precision threshold if appropriate",
                                priority=2,
                                auto_remediable=False,
                                requires_human=True,
                            ),
                            RemediationAction(
                                action="Check for data quality issues in predictions",
                                priority=2,
                                auto_remediable=False,
                                requires_human=True,
                            ),
                        ],
                        diagnostics={
                            "p_at_top": p_at_top,
                            "threshold": threshold,
                            "hysteresis": hysteresis,
                            "effective_threshold": effective_threshold,
                            "gap": gap,
                        },
                        top_offenders=None,
                    )
                )

        return plans

    def _check_coverage_gates(self, report: Dict[str, Any]) -> List[RemediationPlan]:
        """Check coverage-related gates."""
        plans = []
        gates = report.get("gates", {})

        coverage_acceptable = gates.get("operational", {}).get("coverage_acceptable", False)

        if not coverage_acceptable:
            plans.append(
                RemediationPlan(
                    gate_name="coverage_threshold",
                    severity="P1",
                    root_cause="Insufficient universe coverage",
                    actions=[
                        RemediationAction(
                            action="Review universe selection criteria",
                            priority=1,
                            auto_remediable=False,
                            requires_human=True,
                        ),
                        RemediationAction(
                            action="Check for data availability issues",
                            priority=2,
                            auto_remediable=False,
                            requires_human=True,
                        ),
                    ],
                )
            )

        return plans

    def _check_stability_gates(self, report: Dict[str, Any]) -> List[RemediationPlan]:
        """Check stability-related gates."""
        plans = []
        # This would implement KS/PSI tests for distribution stability
        # For now, we'll add a placeholder

        return plans

    def _calculate_outlier_share(
        self, slip_traces: Dict[str, List[float]], threshold: float
    ) -> float:
        """Calculate the share of slippage values above the outlier threshold."""
        if not slip_traces:
            return 0.0

        all_values = []
        for day_values in slip_traces.values():
            if isinstance(day_values, list):
                all_values.extend([abs(v) for v in day_values if v is not None])

        if not all_values:
            return 0.0

        outlier_count = sum(1 for v in all_values if v > threshold)
        return outlier_count / len(all_values)

    def generate_remediation_report(self, plans: List[RemediationPlan]) -> Dict[str, Any]:
        """Generate a comprehensive remediation report."""
        if not plans:
            return {"status": "healthy", "message": "All gates passing", "plans": []}

        # Group by severity
        p0_plans = [p for p in plans if p.severity == "P0"]
        p1_plans = [p for p in plans if p.severity == "P1"]
        p2_plans = [p for p in plans if p.severity == "P2"]

        # Determine overall status
        if p0_plans:
            status = "critical"
        elif p1_plans:
            status = "degraded"
        else:
            status = "warning"

        return {
            "status": status,
            "summary": {
                "total_plans": len(plans),
                "p0_critical": len(p0_plans),
                "p1_high": len(p1_plans),
                "p2_medium": len(p2_plans),
            },
            "plans": [
                {
                    "gate_name": p.gate_name,
                    "severity": p.severity,
                    "root_cause": p.root_cause,
                    "actions": [
                        {
                            "action": a.action,
                            "priority": a.priority,
                            "auto_remediable": a.auto_remediable,
                            "requires_human": a.requires_human,
                        }
                        for a in p.actions
                    ],
                    "diagnostics": p.diagnostics,
                    "top_offenders": p.top_offenders,
                }
                for p in plans
            ],
            "recommendations": self._generate_recommendations(plans),
        }

    def _generate_recommendations(self, plans: List[RemediationPlan]) -> List[str]:
        """Generate high-level recommendations based on the plans."""
        recommendations = []

        # Check for common patterns
        coverage_issues = any("coverage" in p.gate_name for p in plans)
        magnitude_issues = any("magnitude" in p.gate_name for p in plans)
        outlier_issues = any("outlier" in p.gate_name for p in plans)

        if coverage_issues:
            recommendations.append(
                "Consider expanding backfill period or adjusting universe selection"
            )

        if magnitude_issues:
            recommendations.append("Review trading aggressiveness and liquidity filters")

        if outlier_issues:
            recommendations.append("Implement corporate action filters and spread caps")

        if not recommendations:
            recommendations.append("Review individual gate failures for specific fixes")

        return recommendations


def main():
    """CLI entry point for Gate Doctor."""
    import argparse

    parser = argparse.ArgumentParser(
        description="Gate Doctor: Diagnose and remediate gate failures"
    )
    parser.add_argument("--report", required=True, help="Path to report.json")
    parser.add_argument("--config", required=True, help="Path to config.yaml")
    parser.add_argument("--output", help="Path to output remediation report")

    args = parser.parse_args()

    # Load report and config
    with open(args.report, "r") as f:
        report = json.load(f)

    with open(args.config, "r") as f:
        config = yaml.safe_load(f)

    # Run Gate Doctor
    doctor = GateDoctor(config)
    plans = doctor.diagnose_gates(report)
    remediation_report = doctor.generate_remediation_report(plans)

    # Output results
    if args.output:
        with open(args.output, "w") as f:
            json.dump(remediation_report, f, indent=2)
        print(f"Remediation report saved to {args.output}")
    else:
        print(json.dumps(remediation_report, indent=2))


if __name__ == "__main__":
    main()
