#!/usr/bin/env python3
"""
Ramp Controller - Beta overlay capacity management with canary policy
Manages gradual beta overlay scaling based on performance and safety metrics.
"""

import argparse
import json
import logging
import pandas as pd
import numpy as np
from pathlib import Path
from typing import Dict, Any, Optional, Tuple
from dataclasses import dataclass, asdict
import warnings
warnings.filterwarnings('ignore')

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

@dataclass
class RampState:
    """Ramp controller state"""
    beta_cap: float
    day_in_mode: int
    switches_today: int
    consecutive_pass_days: int
    last_update_date: str
    mode: str

class RampController:
    """Beta overlay ramp controller with canary policy"""
    
    def __init__(self):
        self.policy = {
            'initial_beta_cap': 0.30,
            'max_beta_cap': 0.80,
            'ramp_multiplier': 1.25,
            'min_consecutive_pass_days': 3,
            'min_dwell_days': 3,
            'max_switches_per_day': 1,
            'pass_rate_threshold': 0.80,
            'ramp_period_1_days': [4, 7],  # Days 4-7
            'ramp_period_2_days': [8, 14]  # Days 8-14
        }
    
    def load_state(self, state_path: str) -> RampState:
        """Load ramp controller state"""
        try:
            if Path(state_path).exists():
                with open(state_path, 'r') as f:
                    state_data = json.load(f)
                logger.info(f"Loaded ramp state: beta_cap={state_data.get('beta_cap', 0.0):.3f}")
                return RampState(**state_data)
            else:
                logger.info("No existing state found, initializing with defaults")
                return self.initialize_state()
        except Exception as e:
            logger.error(f"Failed to load state: {e}")
            return self.initialize_state()
    
    def initialize_state(self) -> RampState:
        """Initialize default ramp state"""
        return RampState(
            beta_cap=self.policy['initial_beta_cap'],
            day_in_mode=1,
            switches_today=0,
            consecutive_pass_days=0,
            last_update_date=pd.Timestamp.now().strftime('%Y-%m-%d'),
            mode='safe'
        )
    
    def save_state(self, state: RampState, state_path: str):
        """Save ramp controller state"""
        try:
            state_path_obj = Path(state_path)
            state_path_obj.parent.mkdir(parents=True, exist_ok=True)
            
            with open(state_path, 'w') as f:
                json.dump(asdict(state), f, indent=2)
            
            logger.info(f"Saved ramp state: beta_cap={state.beta_cap:.3f}")
        except Exception as e:
            logger.error(f"Failed to save state: {e}")
    
    def load_uplift_report(self, report_path: str) -> Optional[Dict[str, Any]]:
        """Load mode uplift report"""
        try:
            if Path(report_path).exists():
                with open(report_path, 'r') as f:
                    return json.load(f)
            else:
                logger.warning(f"Uplift report not found: {report_path}")
                return None
        except Exception as e:
            logger.error(f"Failed to load uplift report: {e}")
            return None
    
    def load_alerts(self, alerts_path: str) -> Optional[List[Dict[str, Any]]]:
        """Load today's alerts"""
        try:
            if Path(alerts_path).exists():
                with open(alerts_path, 'r') as f:
                    return json.load(f)
            else:
                logger.warning(f"Alerts not found: {alerts_path}")
                return None
        except Exception as e:
            logger.error(f"Failed to load alerts: {e}")
            return None
    
    def has_critical_alerts(self, alerts: Optional[List[Dict[str, Any]]]) -> bool:
        """Check if there are any critical alerts"""
        if not alerts:
            return False
        
        return any(alert.get('level') == 'CRIT' for alert in alerts)
    
    def calculate_pass_rate(self, uplift_report: Optional[Dict[str, Any]], 
                           state: RampState) -> float:
        """Calculate rolling pass rate"""
        if not uplift_report:
            return 0.0
        
        # For simplicity, we'll use the current pass status
        # In a real implementation, you'd maintain a rolling history
        current_pass = uplift_report.get('pass', False)
        
        if current_pass:
            return min(1.0, (state.consecutive_pass_days + 1) / 7.0)
        else:
            return max(0.0, state.consecutive_pass_days / 7.0)
    
    def determine_ramp_decision(self, 
                               state: RampState,
                               uplift_report: Optional[Dict[str, Any]],
                               alerts: Optional[List[Dict[str, Any]]]) -> Tuple[float, str, Dict[str, Any]]:
        """
        Determine next beta cap based on canary policy
        
        Returns:
            Tuple of (beta_cap_next, reason, stats)
        """
        
        # Check for critical alerts
        has_crit = self.has_critical_alerts(alerts)
        
        if has_crit:
            logger.warning("Critical alerts detected - resetting to SAFE mode")
            return 0.0, "critical_alerts_detected", {
                "critical_alerts": True,
                "consecutive_pass_days_reset": True
            }
        
        # Check uplift report pass status
        uplift_pass = uplift_report.get('pass', False) if uplift_report else False
        
        # Update consecutive pass days
        if uplift_pass:
            new_consecutive_pass_days = state.consecutive_pass_days + 1
        else:
            new_consecutive_pass_days = 0
        
        # Calculate pass rate
        pass_rate = self.calculate_pass_rate(uplift_report, state)
        
        # Determine ramp period
        day_in_mode = state.day_in_mode
        
        # Policy logic
        if day_in_mode <= self.policy['min_consecutive_pass_days']:
            # Days 1-3: Stay at initial cap
            beta_cap_next = self.policy['initial_beta_cap']
            reason = f"initial_phase_days_{day_in_mode}_of_{self.policy['min_consecutive_pass_days']}"
        
        elif day_in_mode in range(self.policy['ramp_period_1_days'][0], 
                                 self.policy['ramp_period_1_days'][1] + 1):
            # Days 4-7: Ramp if last 3 days PASS with no CRIT
            if (new_consecutive_pass_days >= self.policy['min_consecutive_pass_days'] and 
                not has_crit):
                beta_cap_next = min(
                    state.beta_cap * self.policy['ramp_multiplier'],
                    0.50  # Cap at 0.50 for period 1
                )
                reason = f"ramp_period_1_pass_days_{new_consecutive_pass_days}"
            else:
                beta_cap_next = state.beta_cap
                reason = f"ramp_period_1_insufficient_pass_days_{new_consecutive_pass_days}"
        
        elif day_in_mode in range(self.policy['ramp_period_2_days'][0], 
                                 self.policy['ramp_period_2_days'][1] + 1):
            # Days 8-14: Ramp if rolling 7d PASS rate ≥ 0.80 and no CRIT
            if (pass_rate >= self.policy['pass_rate_threshold'] and 
                not has_crit):
                beta_cap_next = min(
                    state.beta_cap * self.policy['ramp_multiplier'],
                    self.policy['max_beta_cap']
                )
                reason = f"ramp_period_2_pass_rate_{pass_rate:.2f}"
            else:
                beta_cap_next = state.beta_cap
                reason = f"ramp_period_2_insufficient_pass_rate_{pass_rate:.2f}"
        
        else:
            # Days 15+: Maintain current cap
            beta_cap_next = state.beta_cap
            reason = f"maintenance_phase_day_{day_in_mode}"
        
        # Enforce maximum beta cap
        beta_cap_next = min(beta_cap_next, self.policy['max_beta_cap'])
        
        # Prepare stats
        stats = {
            "day_in_mode": day_in_mode,
            "consecutive_pass_days": new_consecutive_pass_days,
            "pass_rate": pass_rate,
            "uplift_pass": uplift_pass,
            "has_critical_alerts": has_crit,
            "current_beta_cap": state.beta_cap,
            "beta_cap_change": beta_cap_next - state.beta_cap,
            "ramp_multiplier": self.policy['ramp_multiplier'],
            "max_beta_cap": self.policy['max_beta_cap']
        }
        
        return beta_cap_next, reason, stats
    
    def update_state(self, 
                    state: RampState,
                    beta_cap_next: float,
                    reason: str,
                    uplift_report: Optional[Dict[str, Any]]) -> RampState:
        """Update ramp state"""
        
        # Update consecutive pass days
        uplift_pass = uplift_report.get('pass', False) if uplift_report else False
        if uplift_pass:
            new_consecutive_pass_days = state.consecutive_pass_days + 1
        else:
            new_consecutive_pass_days = 0
        
        # Update day in mode
        new_day_in_mode = state.day_in_mode + 1
        
        # Check for mode switch (simplified)
        new_mode = 'risk_on' if beta_cap_next > 0.0 else 'safe'
        mode_switched = new_mode != state.mode
        
        # Update switches today
        new_switches_today = state.switches_today + (1 if mode_switched else 0)
        
        # Create updated state
        updated_state = RampState(
            beta_cap=beta_cap_next,
            day_in_mode=new_day_in_mode,
            switches_today=new_switches_today,
            consecutive_pass_days=new_consecutive_pass_days,
            last_update_date=pd.Timestamp.now().strftime('%Y-%m-%d'),
            mode=new_mode
        )
        
        return updated_state
    
    def run_ramp_decision(self,
                          state_path: str,
                          uplift_report_path: str,
                          alerts_path: str,
                          outdir: str) -> Dict[str, Any]:
        """Run ramp decision process"""
        
        logger.info("Starting ramp controller decision process...")
        
        # Load current state
        state = self.load_state(state_path)
        
        # Load inputs
        uplift_report = self.load_uplift_report(uplift_report_path)
        alerts = self.load_alerts(alerts_path)
        
        # Determine ramp decision
        beta_cap_next, reason, stats = self.determine_ramp_decision(
            state, uplift_report, alerts
        )
        
        # Update state
        updated_state = self.update_state(state, beta_cap_next, reason, uplift_report)
        
        # Save updated state
        self.save_state(updated_state, state_path)
        
        # Prepare output
        ramp_decision = {
            "beta_cap_next": beta_cap_next,
            "reason": reason,
            "stats": stats,
            "timestamp": pd.Timestamp.now().isoformat(),
            "policy": self.policy
        }
        
        # Write output
        outdir_path = Path(outdir)
        outdir_path.mkdir(parents=True, exist_ok=True)
        
        with open(outdir_path / 'ramp_decision.json', 'w') as f:
            json.dump(ramp_decision, f, indent=2)
        
        logger.info(f"Ramp decision: beta_cap_next={beta_cap_next:.3f}, reason={reason}")
        
        return ramp_decision

def main():
    """Main CLI function"""
    parser = argparse.ArgumentParser(description='Ramp Controller')
    parser.add_argument('--state', 
                       default='outputs/mode/state.json',
                       help='Path to state file')
    parser.add_argument('--uplift_report', 
                       default='outputs/mode/mode_uplift_report.json',
                       help='Path to mode uplift report')
    parser.add_argument('--alerts', 
                       default='outputs/alerts/alerts_today.json',
                       help='Path to alerts file')
    parser.add_argument('--outdir', 
                       default='outputs/mode',
                       help='Output directory')
    
    args = parser.parse_args()
    
    try:
        # Initialize controller
        controller = RampController()
        
        # Run ramp decision
        decision = controller.run_ramp_decision(
            args.state,
            args.uplift_report,
            args.alerts,
            args.outdir
        )
        
        logger.info("Ramp controller completed successfully")
        
    except Exception as e:
        logger.error(f"Ramp controller failed: {e}")
        raise

if __name__ == '__main__':
    main()




