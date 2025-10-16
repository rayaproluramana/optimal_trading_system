"""
7-Day Capital Rollout Plan
==========================

Gradual capital deployment strategy to safely scale from shadow trading to full production deployment.

Rollout Phases:

1. Shadow Mode (D0-D2)
2. Micro Mode (D3-D4)
3. Limited Mode (D5-D7)
"""

import pandas as pd
import numpy as np
import logging
from typing import Dict, Any, Optional
from datetime import datetime, timedelta

logger = logging.getLogger(__name__)


def shadow_mode_config() -> Dict[str, Any]:
    """
    Configuration for shadow mode (0% capital)

    Returns:
        Dict with shadow mode configuration
    """
    return {
        "phase": "SHADOW",
        "capital_allocation": 0.0,  # 0% capital
        "duration_days": 2,
        "monitoring": {"enable_alerts": True, "enable_logging": True, "enable_dashboard": True},
        "gates": {
            "direction_corr": 0.005,
            "neutrality_net": 0.02,
            "neutrality_beta": 0.02,
            "breadth_min": 3.5,
            "turnover_range": [5.0, 15.0],
            "cost_bias_max": 0.5,
        },
        "requirements": {
            "all_gates_green": True,
            "consecutive_days": 2,
            "data_freshness_hours": 24,
        },
    }


def micro_mode_config() -> Dict[str, Any]:
    """
    Configuration for micro mode (5% capital)

    Returns:
        Dict with micro mode configuration
    """
    return {
        "phase": "MICRO",
        "capital_allocation": 0.05,  # 5% capital
        "duration_days": 2,
        "monitoring": {
            "enable_alerts": True,
            "enable_logging": True,
            "enable_dashboard": True,
            "enable_reconciliation": True,
        },
        "gates": {
            "direction_corr": 0.005,
            "neutrality_net": 0.02,
            "neutrality_beta": 0.02,
            "breadth_min": 3.5,
            "turnover_range": [5.0, 15.0],
            "cost_bias_max": 0.5,
        },
        "requirements": {
            "all_gates_green": True,
            "consecutive_days": 2,
            "data_freshness_hours": 24,
            "no_monitor_breach": True,
        },
        "risk_limits": {
            "max_daily_loss": 0.01,  # 1% max daily loss
            "max_position_size": 0.02,  # 2% max position
            "max_sector_exposure": 0.15,  # 15% max sector exposure
        },
    }


def limited_mode_config() -> Dict[str, Any]:
    """
    Configuration for limited mode (10-15% capital)

    Returns:
        Dict with limited mode configuration
    """
    return {
        "phase": "LIMITED",
        "capital_allocation": 0.10,  # 10% capital (can scale to 15%)
        "duration_days": 3,
        "monitoring": {
            "enable_alerts": True,
            "enable_logging": True,
            "enable_dashboard": True,
            "enable_reconciliation": True,
            "enable_performance_attribution": True,
        },
        "gates": {
            "direction_corr": 0.005,
            "neutrality_net": 0.02,
            "neutrality_beta": 0.02,
            "breadth_min": 3.5,
            "turnover_range": [5.0, 15.0],
            "cost_bias_max": 0.5,
        },
        "requirements": {
            "all_gates_green": True,
            "consecutive_days": 2,
            "data_freshness_hours": 24,
            "no_monitor_breach": True,
            "performance_acceptable": True,
        },
        "risk_limits": {
            "max_daily_loss": 0.015,  # 1.5% max daily loss
            "max_position_size": 0.03,  # 3% max position
            "max_sector_exposure": 0.20,  # 20% max sector exposure
        },
        "scaling": {
            "auto_scale": True,
            "scale_trigger": "performance_above_threshold",
            "max_allocation": 0.15,  # Can scale up to 15%
        },
    }


class CapitalRolloutManager:
    """
    Manages the 7-day capital rollout process with phase transitions.
    """

    def __init__(self, initial_config: Optional[Dict[str, Any]] = None):
        """
        Initialize the capital rollout manager.

        Args:
            initial_config: Initial configuration (defaults to shadow mode)
        """
        self.current_phase = "SHADOW"
        self.current_config = initial_config or shadow_mode_config()
        self.phase_start_date = datetime.now()
        self.rollout_log = []

        logger.info(f"Capital rollout manager initialized in {self.current_phase} mode")

    def check_phase_transition(self) -> bool:
        """
        Check if conditions are met for phase transition.

        Returns:
            True if phase should transition, False otherwise
        """
        current_duration = (datetime.now() - self.phase_start_date).days

        # Check duration requirements
        if current_duration < self.current_config["duration_days"]:
            return False

        # Check gate requirements
        requirements = self.current_config["requirements"]

        # For now, assume all requirements are met (would check actual gates in production)
        gates_passed = True  # This would be replaced with actual gate checking

        if gates_passed:
            logger.info(f"Phase transition conditions met for {self.current_phase}")
            return True

        return False

    def transition_to_next_phase(self) -> bool:
        """
        Transition to the next phase in the rollout.

        Returns:
            True if transition successful, False otherwise
        """
        if not self.check_phase_transition():
            return False

        # Determine next phase
        if self.current_phase == "SHADOW":
            next_config = micro_mode_config()
            next_phase = "MICRO"
        elif self.current_phase == "MICRO":
            next_config = limited_mode_config()
            next_phase = "LIMITED"
        elif self.current_phase == "LIMITED":
            logger.info("Already in final phase (LIMITED)")
            return False
        else:
            logger.error(f"Unknown phase: {self.current_phase}")
            return False

        # Log transition
        transition_log = {
            "from_phase": self.current_phase,
            "to_phase": next_phase,
            "timestamp": datetime.now().isoformat(),
            "capital_allocation": next_config["capital_allocation"],
        }
        self.rollout_log.append(transition_log)

        # Update configuration
        self.current_phase = next_phase
        self.current_config = next_config
        self.phase_start_date = datetime.now()

        logger.info(
            f"Transitioned to {next_phase} phase with {next_config['capital_allocation'] * 100:.1f}% capital allocation"
        )
        return True

    def get_current_status(self) -> Dict[str, Any]:
        """
        Get current rollout status.

        Returns:
            Dict with current status information
        """
        current_duration = (datetime.now() - self.phase_start_date).days

        return {
            "current_phase": self.current_phase,
            "capital_allocation": self.current_config["capital_allocation"],
            "days_in_phase": current_duration,
            "phase_duration_limit": self.current_config["duration_days"],
            "can_transition": self.check_phase_transition(),
            "rollout_log": self.rollout_log,
            "timestamp": datetime.now().isoformat(),
        }

    def emergency_stop(self, reason: str) -> None:
        """
        Emergency stop of capital rollout.

        Args:
            reason: Reason for emergency stop
        """
        logger.critical(f"EMERGENCY STOP: {reason}")

        # Log emergency stop
        emergency_log = {
            "action": "EMERGENCY_STOP",
            "reason": reason,
            "phase": self.current_phase,
            "timestamp": datetime.now().isoformat(),
        }
        self.rollout_log.append(emergency_log)

        # Reset to shadow mode
        self.current_phase = "SHADOW"
        self.current_config = shadow_mode_config()
        self.phase_start_date = datetime.now()

        logger.info("Capital rollout reset to SHADOW mode")


def run_rollout_simulation() -> Dict[str, Any]:
    """
    Run a simulation of the 7-day capital rollout.

    Returns:
        Dict with simulation results
    """
    manager = CapitalRolloutManager()
    simulation_results = []

    # Simulate 7 days
    for day in range(7):
        # Check for phase transition
        if manager.check_phase_transition():
            manager.transition_to_next_phase()

        # Get current status
        status = manager.get_current_status()
        simulation_results.append({"day": day + 1, "status": status})

        logger.info(
            f"Day {day + 1}: {status['current_phase']} mode, {status['capital_allocation'] * 100:.1f}% allocation"
        )

    return {
        "simulation_results": simulation_results,
        "final_status": manager.get_current_status(),
        "rollout_log": manager.rollout_log,
    }


if __name__ == "__main__":
    # Run rollout simulation
    results = run_rollout_simulation()

    print("7-Day Capital Rollout Simulation Results:")
    print("=" * 40)

    for result in results["simulation_results"]:
        day = result["day"]
        status = result["status"]
        print(
            f"Day {day}: {status['current_phase']} mode, {status['capital_allocation'] * 100:.1f}% capital"
        )

    print(f"\nFinal Status: {results['final_status']['current_phase']}")
    print(f"Final Capital Allocation: {results['final_status']['capital_allocation'] * 100:.1f}%")
