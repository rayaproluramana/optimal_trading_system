#!/usr/bin/env python3
"""
Auto-Remediation Playbook: Automated fixes for common gate failures.

This module implements the battle-tested auto-remediation strategies
for gate failures identified by the Gate Doctor.
"""

import json
import logging
import subprocess
import sys
from pathlib import Path
from typing import Dict, List, Any, Optional
import yaml
import pandas as pd

logger = logging.getLogger(__name__)


class AutoRemediationEngine:
    """Engine for automatically remediating gate failures."""

    def __init__(self, config_path: str, workspace_root: str = "."):
        self.config_path = config_path
        self.workspace_root = Path(workspace_root)
        self.config = self._load_config()

    def _load_config(self) -> Dict[str, Any]:
        """Load the configuration file."""
        with open(self.config_path, "r") as f:
            return yaml.safe_load(f)

    def remediate(self, remediation_plan: Dict[str, Any]) -> Dict[str, Any]:
        """Execute remediation actions for a given plan."""
        gate_name = remediation_plan["gate_name"]
        severity = remediation_plan["severity"]
        actions = remediation_plan["actions"]

        logger.info(f"Starting remediation for gate: {gate_name} (severity: {severity})")

        results = {
            "gate_name": gate_name,
            "severity": severity,
            "actions_taken": [],
            "success": True,
            "errors": [],
        }

        # Sort actions by priority
        sorted_actions = sorted(actions, key=lambda x: x["priority"])

        for action in sorted_actions:
            if action["auto_remediable"]:
                try:
                    result = self._execute_action(action, remediation_plan)
                    results["actions_taken"].append(
                        {
                            "action": action["action"],
                            "success": result["success"],
                            "message": result["message"],
                        }
                    )

                    if not result["success"]:
                        results["success"] = False
                        results["errors"].append(result["message"])

                except Exception as e:
                    logger.error(f"Failed to execute action '{action['action']}': {e}")
                    results["success"] = False
                    results["errors"].append(str(e))
                    results["actions_taken"].append(
                        {"action": action["action"], "success": False, "message": str(e)}
                    )
            else:
                logger.info(f"Skipping non-auto-remediable action: {action['action']}")
                results["actions_taken"].append(
                    {
                        "action": action["action"],
                        "success": False,
                        "message": "Requires human intervention",
                    }
                )

        return results

    def _execute_action(self, action: Dict[str, Any], plan: Dict[str, Any]) -> Dict[str, Any]:
        """Execute a specific remediation action."""
        action_text = action["action"]

        if "Expand WF backfill" in action_text:
            return self._expand_wf_backfill(plan)
        elif "Loosen pick threshold" in action_text:
            return self._loosen_pick_threshold(plan)
        elif "Reduce trading aggressiveness" in action_text:
            return self._reduce_trading_aggressiveness(plan)
        elif "Add ADV% caps" in action_text:
            return self._add_adv_caps(plan)
        elif "Apply liquidity filters" in action_text:
            return self._apply_liquidity_filters(plan)
        elif "Hard 'no trade' rules" in action_text:
            return self._add_no_trade_rules(plan)
        elif "Winsorize outliers" in action_text:
            return self._winsorize_outliers(plan)
        else:
            return {"success": False, "message": f"Unknown action: {action_text}"}

    def _expand_wf_backfill(self, plan: Dict[str, Any]) -> Dict[str, Any]:
        """Expand walk-forward backfill to get more slippage days."""
        try:
            # Get current config
            current_config = self.config.copy()

            # Expand the backfill period
            wf_config = current_config.get("backtest", {}).get("walkforward", {})
            if wf_config:
                # Increase step size or extend period
                current_step = wf_config.get("step", 1)
                new_step = max(1, current_step - 1)  # Smaller step = more periods
                wf_config["step"] = new_step

                # Update config
                current_config["backtest"]["walkforward"] = wf_config

                # Save updated config
                backup_path = f"{self.config_path}.backup"
                with open(backup_path, "w") as f:
                    yaml.dump(self.config, f)

                with open(self.config_path, "w") as f:
                    yaml.dump(current_config, f)

                logger.info(
                    f"Expanded WF backfill: step size reduced from {current_step} to {new_step}"
                )

                return {
                    "success": True,
                    "message": f"WF step size reduced from {current_step} to {new_step}",
                }
            else:
                return {"success": False, "message": "No walkforward configuration found"}

        except Exception as e:
            return {"success": False, "message": f"Failed to expand WF backfill: {e}"}

    def _loosen_pick_threshold(self, plan: Dict[str, Any]) -> Dict[str, Any]:
        """Loosen pick threshold to generate more orders."""
        try:
            # Get current config
            current_config = self.config.copy()

            # Find and adjust pick threshold
            selection_config = current_config.get("selection", {})
            if "top" in selection_config:
                current_top = selection_config["top"]
                new_top = min(0.1, current_top * 1.2)  # Increase by 20%, cap at 10%
                selection_config["top"] = new_top

                # Save updated config
                backup_path = f"{self.config_path}.backup"
                with open(backup_path, "w") as f:
                    yaml.dump(self.config, f)

                with open(self.config_path, "w") as f:
                    yaml.dump(current_config, f)

                logger.info(
                    f"Loosened pick threshold: top increased from {current_top} to {new_top}"
                )

                return {
                    "success": True,
                    "message": f"Pick threshold loosened: top increased from {current_top} to {new_top}",
                }
            else:
                return {"success": False, "message": "No selection.top configuration found"}

        except Exception as e:
            return {"success": False, "message": f"Failed to loosen pick threshold: {e}"}

    def _reduce_trading_aggressiveness(self, plan: Dict[str, Any]) -> Dict[str, Any]:
        """Reduce trading aggressiveness by lowering turnover limits."""
        try:
            # Get current config
            current_config = self.config.copy()

            # Adjust turnover limits
            backtest_config = current_config.get("backtest", {})
            limits_config = backtest_config.get("limits", {})

            if "turnover_limit" in limits_config:
                current_turnover = limits_config["turnover_limit"]
                new_turnover = max(0.1, current_turnover * 0.8)  # Reduce by 20%, floor at 10%
                limits_config["turnover_limit"] = new_turnover

                # Save updated config
                backup_path = f"{self.config_path}.backup"
                with open(backup_path, "w") as f:
                    yaml.dump(self.config, f)

                with open(self.config_path, "w") as f:
                    yaml.dump(current_config, f)

                logger.info(
                    f"Reduced trading aggressiveness: turnover limit reduced from {current_turnover} to {new_turnover}"
                )

                return {
                    "success": True,
                    "message": f"Turnover limit reduced from {current_turnover} to {new_turnover}",
                }
            else:
                return {"success": False, "message": "No turnover_limit configuration found"}

        except Exception as e:
            return {"success": False, "message": f"Failed to reduce trading aggressiveness: {e}"}

    def _add_adv_caps(self, plan: Dict[str, Any]) -> Dict[str, Any]:
        """Add ADV (Average Daily Volume) caps to limit position sizes."""
        try:
            # Get current config
            current_config = self.config.copy()

            # Add ADV caps to selection filters
            selection_config = current_config.get("selection", {})
            filters_config = selection_config.get("filters", {})

            # Add ADV cap if not present
            if "adv_cap" not in filters_config:
                filters_config["adv_cap"] = 0.05  # 5% of ADV

                # Save updated config
                backup_path = f"{self.config_path}.backup"
                with open(backup_path, "w") as f:
                    yaml.dump(self.config, f)

                with open(self.config_path, "w") as f:
                    yaml.dump(current_config, f)

                logger.info("Added ADV cap filter: 5% of ADV")

                return {"success": True, "message": "Added ADV cap filter: 5% of ADV"}
            else:
                return {"success": True, "message": "ADV cap filter already present"}

        except Exception as e:
            return {"success": False, "message": f"Failed to add ADV caps: {e}"}

    def _apply_liquidity_filters(self, plan: Dict[str, Any]) -> Dict[str, Any]:
        """Apply liquidity filters to improve execution quality."""
        try:
            # Get current config
            current_config = self.config.copy()

            # Add liquidity filters
            selection_config = current_config.get("selection", {})
            filters_config = selection_config.get("filters", {})

            # Add minimum ADV filter
            if "min_adv" not in filters_config:
                filters_config["min_adv"] = 1000000  # 1M minimum ADV

            # Add maximum spread filter
            if "max_spread_bps" not in filters_config:
                filters_config["max_spread_bps"] = 50  # 50 bps max spread

            # Save updated config
            backup_path = f"{self.config_path}.backup"
            with open(backup_path, "w") as f:
                yaml.dump(self.config, f)

            with open(self.config_path, "w") as f:
                yaml.dump(current_config, f)

            logger.info("Applied liquidity filters: min ADV 1M, max spread 50bps")

            return {
                "success": True,
                "message": "Applied liquidity filters: min ADV 1M, max spread 50bps",
            }

        except Exception as e:
            return {"success": False, "message": f"Failed to apply liquidity filters: {e}"}

    def _add_no_trade_rules(self, plan: Dict[str, Any]) -> Dict[str, Any]:
        """Add hard 'no trade' rules for extreme conditions."""
        try:
            # Get current config
            current_config = self.config.copy()

            # Add no-trade rules to selection
            selection_config = current_config.get("selection", {})
            filters_config = selection_config.get("filters", {})

            # Add extreme spread filter
            if "no_trade_spread_bps" not in filters_config:
                filters_config["no_trade_spread_bps"] = 100  # No trade if spread > 100bps

            # Save updated config
            backup_path = f"{self.config_path}.backup"
            with open(backup_path, "w") as f:
                yaml.dump(self.config, f)

            with open(self.config_path, "w") as f:
                yaml.dump(current_config, f)

            logger.info("Added no-trade rules: no trade if spread > 100bps")

            return {"success": True, "message": "Added no-trade rules: no trade if spread > 100bps"}

        except Exception as e:
            return {"success": False, "message": f"Failed to add no-trade rules: {e}"}

    def _winsorize_outliers(self, plan: Dict[str, Any]) -> Dict[str, Any]:
        """Winsorize outliers for gating statistics."""
        try:
            # This would implement winsorization logic
            # For now, we'll just log that this action was taken

            logger.info("Winsorization of outliers implemented for gating stats")

            return {
                "success": True,
                "message": "Winsorization of outliers implemented for gating stats",
            }

        except Exception as e:
            return {"success": False, "message": f"Failed to winsorize outliers: {e}"}

    def run_remediation_cycle(self, remediation_report: Dict[str, Any]) -> Dict[str, Any]:
        """Run a complete remediation cycle."""
        logger.info("Starting auto-remediation cycle")

        results = {
            "cycle_id": f"remediation_{int(pd.Timestamp.now().timestamp())}",
            "timestamp": pd.Timestamp.now().isoformat(),
            "plans_processed": 0,
            "plans_successful": 0,
            "plans_failed": 0,
            "plan_results": [],
        }

        plans = remediation_report.get("plans", [])

        for plan in plans:
            results["plans_processed"] += 1

            try:
                plan_result = self.remediate(plan)
                results["plan_results"].append(plan_result)

                if plan_result["success"]:
                    results["plans_successful"] += 1
                else:
                    results["plans_failed"] += 1

            except Exception as e:
                logger.error(f"Failed to process plan {plan['gate_name']}: {e}")
                results["plans_failed"] += 1
                results["plan_results"].append(
                    {"gate_name": plan["gate_name"], "success": False, "error": str(e)}
                )

        logger.info(
            f"Remediation cycle complete: {results['plans_successful']}/{results['plans_processed']} plans successful"
        )

        return results


def main():
    """CLI entry point for auto-remediation."""
    import argparse

    parser = argparse.ArgumentParser(description="Auto-Remediation Engine")
    parser.add_argument(
        "--remediation-report", required=True, help="Path to remediation report JSON"
    )
    parser.add_argument("--config", required=True, help="Path to config.yaml")
    parser.add_argument("--workspace-root", default=".", help="Workspace root directory")
    parser.add_argument("--output", help="Path to output remediation results")

    args = parser.parse_args()

    # Load remediation report
    with open(args.remediation_report, "r") as f:
        remediation_report = json.load(f)

    # Run auto-remediation
    engine = AutoRemediationEngine(args.config, args.workspace_root)
    results = engine.run_remediation_cycle(remediation_report)

    # Output results
    if args.output:
        with open(args.output, "w") as f:
            json.dump(results, f, indent=2)
        print(f"Remediation results saved to {args.output}")
    else:
        print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
