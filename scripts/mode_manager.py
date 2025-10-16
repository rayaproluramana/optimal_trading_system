#!/usr/bin/env python3
"""
Mode Manager - Dual-Mode Trading System Controller
Manages SAFE MODE (Core Alpha) and RISK-ON MODE (Core + Overlay) with automatic fallback.
"""

from __future__ import annotations
import yaml
import json
import pandas as pd
import numpy as np
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Dict, Any, Optional, Tuple
import warnings
warnings.filterwarnings('ignore')

@dataclass
class TodaySettings:
    """Today's trading settings based on current mode"""
    mode: str
    beta_overlay_target: float
    risk_budget_mult: float
    te_target_ann: float
    p_threshold_delta: float
    k_bounds: Tuple[int, int]
    atr_tp_mult: float
    atr_sl_mult: float
    max_positions: int
    max_weight_per_name: float
    cost_tolerance_bps: float
    reason: str
    timestamp: str

class ModeManager:
    """Manages dual-mode trading system with safety rails"""
    
    def __init__(self, config_path: str = "configs/modes.yaml"):
        self.config_path = config_path
        self.config = self._load_config()
        self.safety_state = self._initialize_safety_state()
        
    def _load_config(self) -> Dict[str, Any]:
        """Load mode configuration"""
        try:
            with open(self.config_path, 'r') as f:
                return yaml.safe_load(f)
        except FileNotFoundError:
            raise FileNotFoundError(f"Mode config not found: {self.config_path}")
        except yaml.YAMLError as e:
            raise ValueError(f"Invalid YAML config: {e}")
    
    def _initialize_safety_state(self) -> Dict[str, Any]:
        """Initialize safety state tracking"""
        return {
            "consecutive_green_days": 0,
            "last_mode": "safe",
            "mode_switch_count": 0,
            "last_fallback_reason": None,
            "beta_drift_days": 0,
            "last_beta_target": 0.0
        }
    
    def scaled_beta_for_risk_on(self, p_risk_on: float, beta_min: float, beta_max: float) -> float:
        """
        Smoothly map regime probability to beta overlay target
        
        Args:
            p_risk_on: Probability of RISK_ON regime
            beta_min: Minimum beta overlay
            beta_max: Maximum beta overlay
            
        Returns:
            Scaled beta overlay target
        """
        p = max(0.0, min(1.0, p_risk_on))
        return beta_min + p * (beta_max - beta_min)
    
    def scaled_risk_budget(self, p_risk_on: float, safe_mult: float, risk_on_mult: float) -> float:
        """
        Scale risk budget based on regime probability
        
        Args:
            p_risk_on: Probability of RISK_ON regime
            safe_mult: Safe mode risk multiplier
            risk_on_mult: Risk-on mode risk multiplier
            
        Returns:
            Scaled risk budget multiplier
        """
        p = max(0.0, min(1.0, p_risk_on))
        return safe_mult + p * (risk_on_mult - safe_mult)
    
    def scaled_te_target(self, p_risk_on: float, safe_te: float, risk_on_te: float) -> float:
        """
        Scale tracking error target based on regime probability
        
        Args:
            p_risk_on: Probability of RISK_ON regime
            safe_te: Safe mode TE target
            risk_on_te: Risk-on mode TE target
            
        Returns:
            Scaled TE target
        """
        p = max(0.0, min(1.0, p_risk_on))
        return safe_te + p * (risk_on_te - safe_te)
    
    def check_safety_rails(self, 
                          kill_state: str,
                          ev_guard_ok: bool,
                          drift_ok: bool,
                          tca_ok: bool,
                          ic_cusum_ok: bool,
                          beta_drift: float) -> Tuple[bool, str]:
        """
        Check all safety rails
        
        Args:
            kill_state: Current kill switch state
            ev_guard_ok: EV guard status
            drift_ok: Drift monitoring status
            tca_ok: TCA compliance status
            ic_cusum_ok: IC CUSUM status
            beta_drift: Current beta drift from target
            
        Returns:
            Tuple of (safe_to_risk_on, reason)
        """
        rails = self.config["safety_rails"]
        
        # Kill switch check
        if kill_state not in rails["kill_switch_states"]:
            return False, f"kill-state={kill_state}"
        
        # EV guard check
        if not ev_guard_ok:
            return False, "EV guard false"
        
        # Drift check
        if not drift_ok:
            return False, "high drift"
        
        # TCA check
        if not tca_ok:
            return False, "TCA breach"
        
        # IC CUSUM check
        if not ic_cusum_ok:
            return False, "IC CUSUM alarm"
        
        # Beta drift check
        if abs(beta_drift) > rails["beta_drift_threshold"]:
            return False, f"beta drift {beta_drift:.3f}"
        
        return True, "all safety rails passed"
    
    def choose_mode(self, 
                   kill_state: str,
                   ev_guard_ok: bool,
                   drift_ok: bool,
                   tca_ok: bool,
                   ic_cusum_ok: bool,
                   beta_drift: float,
                   user_mode: Optional[str] = None) -> Tuple[str, str]:
        """
        Choose trading mode based on safety rails and user preference
        
        Args:
            kill_state: Kill switch state
            ev_guard_ok: EV guard status
            drift_ok: Drift monitoring status
            tca_ok: TCA compliance status
            ic_cusum_ok: IC CUSUM status
            beta_drift: Beta drift from target
            user_mode: Manual user override
            
        Returns:
            Tuple of (mode, reason)
        """
        # Priority: manual override > auto safety
        if user_mode in ("safe", "risk_on"):
            return user_mode, "manual override"
        
        # Check safety rails
        safe_to_risk_on, safety_reason = self.check_safety_rails(
            kill_state, ev_guard_ok, drift_ok, tca_ok, ic_cusum_ok, beta_drift
        )
        
        if not safe_to_risk_on:
            return "safe", safety_reason
        
        # Check re-entry conditions for risk-on
        if self.safety_state["last_mode"] == "safe":
            required_green_days = self.config["safety_rails"]["reentry_green_days"]
            if self.safety_state["consecutive_green_days"] < required_green_days:
                return "safe", f"insufficient green days ({self.safety_state['consecutive_green_days']}/{required_green_days})"
        
        return "risk_on", "auto: all safety rails passed"
    
    def build_today_settings(self,
                           regime_probs: Dict[str, float] = None,
                           kill_state: str = "GREEN",
                           ev_guard_ok: bool = True,
                           drift_ok: bool = True,
                           tca_ok: bool = True,
                           ic_cusum_ok: bool = True,
                           beta_drift: float = 0.0,
                           user_mode: Optional[str] = None) -> TodaySettings:
        """
        Build today's trading settings
        
        Args:
            regime_probs: Regime probabilities
            kill_state: Kill switch state
            ev_guard_ok: EV guard status
            drift_ok: Drift monitoring status
            tca_ok: TCA compliance status
            ic_cusum_ok: IC CUSUM status
            beta_drift: Beta drift from target
            user_mode: Manual user override
            
        Returns:
            Today's trading settings
        """
        if regime_probs is None:
            regime_probs = {"RISK_ON": 0.0}
        
        # Choose mode
        mode, reason = self.choose_mode(
            kill_state, ev_guard_ok, drift_ok, tca_ok, ic_cusum_ok, beta_drift, user_mode
        )
        
        # Update safety state
        self._update_safety_state(mode, kill_state, reason)
        
        # Get mode configuration
        if mode == "safe":
            c = self.config["safe"]
            beta_target = c["beta_overlay_target"]
            risk_mult = c["risk_budget_mult"]
            te_target = c["te_target_ann"]
        else:
            c = self.config["risk_on"]
            p_risk_on = regime_probs.get("RISK_ON", 0.0)
            beta_target = self.scaled_beta_for_risk_on(
                p_risk_on, c["beta_overlay_target_min"], c["beta_overlay_target_max"]
            )
            risk_mult = self.scaled_risk_budget(
                p_risk_on, self.config["safe"]["risk_budget_mult"], c["risk_budget_mult"]
            )
            te_target = self.scaled_te_target(
                p_risk_on, self.config["safe"]["te_target_ann"], c["te_target_ann"]
            )
        
        # Create settings
        settings = TodaySettings(
            mode=mode,
            beta_overlay_target=float(beta_target),
            risk_budget_mult=float(risk_mult),
            te_target_ann=float(te_target),
            p_threshold_delta=float(c["p_threshold_delta"]),
            k_bounds=tuple(c["k_bounds"]),
            atr_tp_mult=float(c["atr_tp_mult"]),
            atr_sl_mult=float(c["atr_sl_mult"]),
            max_positions=int(c["max_positions"]),
            max_weight_per_name=float(c["max_weight_per_name"]),
            cost_tolerance_bps=float(c["cost_tolerance_bps"]),
            reason=reason,
            timestamp=pd.Timestamp.now().isoformat()
        )
        
        return settings
    
    def _update_safety_state(self, mode: str, kill_state: str, reason: str):
        """Update safety state tracking"""
        if kill_state == "GREEN":
            self.safety_state["consecutive_green_days"] += 1
        else:
            self.safety_state["consecutive_green_days"] = 0
        
        if mode != self.safety_state["last_mode"]:
            self.safety_state["mode_switch_count"] += 1
            if mode == "safe":
                self.safety_state["last_fallback_reason"] = reason
        
        self.safety_state["last_mode"] = mode
    
    def save_settings(self, settings: TodaySettings, output_dir: str = "outputs/mode"):
        """Save today's settings to files"""
        Path(output_dir).mkdir(parents=True, exist_ok=True)
        
        # Save full settings as JSON
        settings_dict = asdict(settings)
        with open(f"{output_dir}/today_settings.json", "w") as f:
            json.dump(settings_dict, f, indent=2)
        
        # Save individual components for easy access
        with open(f"{output_dir}/mode.txt", "w") as f:
            f.write(settings.mode)
        
        with open(f"{output_dir}/beta_target.txt", "w") as f:
            f.write(f"{settings.beta_overlay_target:.3f}")
        
        with open(f"{output_dir}/risk_mult.txt", "w") as f:
            f.write(f"{settings.risk_budget_mult:.3f}")
        
        with open(f"{output_dir}/te_target.txt", "w") as f:
            f.write(f"{settings.te_target_ann:.3f}")
        
        with open(f"{output_dir}/k_bounds.txt", "w") as f:
            f.write(f"{settings.k_bounds[0]},{settings.k_bounds[1]}")
        
        with open(f"{output_dir}/reason.txt", "w") as f:
            f.write(settings.reason)
    
    def generate_runbook_summary(self, settings: TodaySettings) -> str:
        """Generate runbook summary for today's mode"""
        
        return f"""
## 📊 DUAL-MODE TRADING STATUS

**Mode: {settings.mode.upper()}** (reason: {settings.reason})

### Risk Configuration
- Beta Overlay Target: {settings.beta_overlay_target:.2f}
- Risk Budget Multiplier: ×{settings.risk_budget_mult:.2f}
- TE Target (ann): {settings.te_target_ann:.1%}

### Signal Selection
- P Threshold Delta: {settings.p_threshold_delta:+.3f}
- K Bounds: [{settings.k_bounds[0]}, {settings.k_bounds[1]}]
- Max Positions: {settings.max_positions}
- Max Weight per Name: {settings.max_weight_per_name:.1%}

### Risk Management
- ATR Multipliers: TP {settings.atr_tp_mult:.1f}, SL {settings.atr_sl_mult:.1f}
- Cost Tolerance: {settings.cost_tolerance_bps} bps

### Safety State
- Consecutive Green Days: {self.safety_state['consecutive_green_days']}
- Mode Switches: {self.safety_state['mode_switch_count']}
- Last Fallback: {self.safety_state.get('last_fallback_reason', 'None')}
"""

def demo_mode_manager():
    """Demonstrate mode manager functionality"""
    print("=== Dual-Mode Trading System Demo ===")
    
    # Initialize mode manager
    manager = ModeManager()
    
    # Scenario 1: Safe mode (kill switch not GREEN)
    print("\n--- Scenario 1: Safe Mode (Kill Switch AMBER) ---")
    settings1 = manager.build_today_settings(
        regime_probs={"RISK_ON": 0.8},
        kill_state="AMBER",
        ev_guard_ok=True,
        drift_ok=True,
        tca_ok=True,
        ic_cusum_ok=True,
        beta_drift=0.05
    )
    print(f"Mode: {settings1.mode}")
    print(f"Reason: {settings1.reason}")
    print(f"Beta Target: {settings1.beta_overlay_target:.3f}")
    print(f"Risk Mult: {settings1.risk_budget_mult:.3f}")
    
    # Scenario 2: Risk-on mode (all conditions met)
    print("\n--- Scenario 2: Risk-On Mode (All Green) ---")
    settings2 = manager.build_today_settings(
        regime_probs={"RISK_ON": 0.7},
        kill_state="GREEN",
        ev_guard_ok=True,
        drift_ok=True,
        tca_ok=True,
        ic_cusum_ok=True,
        beta_drift=0.02
    )
    print(f"Mode: {settings2.mode}")
    print(f"Reason: {settings2.reason}")
    print(f"Beta Target: {settings2.beta_overlay_target:.3f}")
    print(f"Risk Mult: {settings2.risk_budget_mult:.3f}")
    print(f"TE Target: {settings2.te_target_ann:.1%}")
    
    # Scenario 3: Manual override
    print("\n--- Scenario 3: Manual Override (Force Safe) ---")
    settings3 = manager.build_today_settings(
        regime_probs={"RISK_ON": 0.9},
        kill_state="GREEN",
        ev_guard_ok=True,
        drift_ok=True,
        tca_ok=True,
        ic_cusum_ok=True,
        beta_drift=0.01,
        user_mode="safe"
    )
    print(f"Mode: {settings3.mode}")
    print(f"Reason: {settings3.reason}")
    print(f"Beta Target: {settings3.beta_overlay_target:.3f}")
    
    # Generate runbook summary
    runbook = manager.generate_runbook_summary(settings2)
    print(f"\n--- Runbook Summary ---")
    print(runbook)
    
    # Save settings
    manager.save_settings(settings2)
    print(f"\nSettings saved to outputs/mode/")
    
    print("\nDual-mode trading system ready! ✓")

if __name__ == "__main__":
    demo_mode_manager()




