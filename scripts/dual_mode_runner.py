#!/usr/bin/env python3
"""
Dual Mode Runner - Daily Mode Decision and Control Application
Orchestrates daily mode decision, applies controls, and generates runbook blocks.
"""

import argparse
import json
import logging
import os
import pandas as pd
import numpy as np
from pathlib import Path
from typing import Dict, Any, Optional, Tuple
from dataclasses import dataclass
import warnings
warnings.filterwarnings('ignore')

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

@dataclass
class ModeState:
    """Current mode state for hysteresis and dwell management"""
    current_mode: str
    days_in_mode: int
    last_switch_date: str
    regime_probability: float

class DualModeRunner:
    """Dual mode trading system runner"""
    
    def __init__(self, modes_yaml: str = "configs/modes.yaml"):
        self.modes_yaml = modes_yaml
        self.state_file = Path("outputs/mode/mode_state.json")
        self.load_mode_config()
        self.load_mode_state()
    
    def load_mode_config(self):
        """Load mode configuration from YAML"""
        try:
            import yaml
            with open(self.modes_yaml, 'r') as f:
                self.config = yaml.safe_load(f)
            logger.info(f"Loaded mode config from {self.modes_yaml}")
        except Exception as e:
            logger.error(f"Failed to load mode config: {e}")
            raise
    
    def load_mode_state(self):
        """Load current mode state"""
        if self.state_file.exists():
            try:
                with open(self.state_file, 'r') as f:
                    state_data = json.load(f)
                self.mode_state = ModeState(**state_data)
                logger.info(f"Loaded mode state: {self.mode_state.current_mode}")
            except Exception as e:
                logger.warning(f"Failed to load mode state: {e}")
                self.mode_state = ModeState("safe", 0, "", 0.0)
        else:
            self.mode_state = ModeState("safe", 0, "", 0.0)
    
    def save_mode_state(self):
        """Save current mode state"""
        self.state_file.parent.mkdir(parents=True, exist_ok=True)
        with open(self.state_file, 'w') as f:
            json.dump(self.mode_state.__dict__, f, indent=2)
    
    def choose_mode(self,
                   regime_probs: Dict[str, float],
                   kill_state: str,
                   ev_guard_ok: bool,
                   drift_ok: bool,
                   tca_ok: bool,
                   ic_cusum_ok: bool,
                   beta_drift: float,
                   user_mode: Optional[str] = None) -> Tuple[str, str]:
        """
        Choose trading mode with hysteresis and dwell management
        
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
            Tuple of (mode, reason)
        """
        
        # Manual override takes priority
        if user_mode in ("safe", "risk_on"):
            return user_mode, "manual override"
        
        # Check environment variable override
        force_mode = os.getenv('FORCE_MODE')
        if force_mode in ("safe", "risk_on"):
            return force_mode, f"environment override: {force_mode}"
        
        # Safety rails check
        safety_rails = self.config.get("safety_rails", {})
        
        # Kill switch check
        if kill_state not in safety_rails.get("kill_switch_states", ["GREEN"]):
            return "safe", f"kill-state={kill_state}"
        
        # EV guard check
        if not ev_guard_ok:
            return "safe", "EV guard false"
        
        # Drift check
        if not drift_ok:
            return "safe", "high drift"
        
        # TCA check
        if not tca_ok:
            return "safe", "TCA breach"
        
        # IC CUSUM check
        if not ic_cusum_ok:
            return "safe", "IC CUSUM alarm"
        
        # Beta drift check
        beta_drift_threshold = safety_rails.get("beta_drift_threshold", 0.1)
        if abs(beta_drift) > beta_drift_threshold:
            return "safe", f"beta drift {beta_drift:.3f}"
        
        # Regime-based mode selection with hysteresis
        regime_prob = regime_probs.get("RISK_ON", 0.0)
        self.mode_state.regime_probability = regime_prob
        
        # Hysteresis thresholds
        enter_threshold = 0.60
        exit_threshold = 0.40
        
        # Minimum dwell time
        min_dwell_days = 3
        
        current_mode = self.mode_state.current_mode
        days_in_mode = self.mode_state.days_in_mode
        
        # Mode switching logic with hysteresis
        if current_mode == "safe":
            if regime_prob >= enter_threshold and days_in_mode >= min_dwell_days:
                return "risk_on", f"regime probability {regime_prob:.2f} >= {enter_threshold}"
            else:
                return "safe", f"regime probability {regime_prob:.2f} < {enter_threshold} or dwell {days_in_mode} < {min_dwell_days}"
        
        else:  # risk_on mode
            if regime_prob <= exit_threshold:
                return "safe", f"regime probability {regime_prob:.2f} <= {exit_threshold}"
            else:
                return "risk_on", f"regime probability {regime_prob:.2f} > {exit_threshold}"
    
    def calculate_te_scaler(self, returns_df: pd.DataFrame, te_target: float) -> float:
        """
        Calculate TE scaler from active returns
        
        Args:
            returns_df: Returns data
            te_target: Target tracking error
            
        Returns:
            TE scaling factor
        """
        try:
            # Calculate active returns
            active_returns = returns_df['ret_port'] - returns_df['ret_bench']
            
            # Use last 252 days
            recent_active = active_returns.tail(252)
            
            # Current TE (annualized)
            current_te = recent_active.std() * np.sqrt(252)
            
            # Scaling factor
            if current_te > 1e-9:
                scaler = te_target / current_te
                # Clip to reasonable bounds
                scaler = np.clip(scaler, 0.1, 3.0)
            else:
                scaler = 1.0
            
            return float(scaler)
            
        except Exception as e:
            logger.warning(f"Failed to calculate TE scaler: {e}")
            return 1.0
    
    def apply_daily_controls(self,
                           mode: str,
                           regime_probs: Dict[str, float],
                           returns_df: pd.DataFrame,
                           outdir: str) -> Dict[str, Any]:
        """
        Apply daily controls based on selected mode
        
        Args:
            mode: Selected mode
            regime_probs: Regime probabilities
            returns_df: Returns data
            outdir: Output directory
            
        Returns:
            Applied controls summary
        """
        
        outdir_path = Path(outdir)
        outdir_path.mkdir(parents=True, exist_ok=True)
        
        # Get mode configuration
        if mode == "safe":
            config = self.config["safe"]
            beta_target = config["beta_overlay_target"]
        else:
            config = self.config["risk_on"]
            p_risk_on = regime_probs.get("RISK_ON", 0.0)
            beta_min = config["beta_overlay_target_min"]
            beta_max = config["beta_overlay_target_max"]
            beta_target = beta_min + p_risk_on * (beta_max - beta_min)
        
        # Calculate TE scaler
        te_scaler = self.calculate_te_scaler(returns_df, config["te_target_ann"])
        
        # Apply threshold adjustment
        base_threshold_path = Path("outputs/calibration/base_threshold.txt")
        if base_threshold_path.exists():
            base_p = float(base_threshold_path.read_text().strip())
        else:
            base_p = 0.5  # Default
        
        p_threshold = max(0.0, min(1.0, base_p + config["p_threshold_delta"]))
        
        # Write control files
        with open(outdir_path / "p_threshold.txt", "w") as f:
            f.write(f"{p_threshold:.3f}")
        
        with open(outdir_path / "k_bounds.txt", "w") as f:
            f.write(f"{config['k_bounds'][0]},{config['k_bounds'][1]}")
        
        with open(outdir_path / "te_scale.txt", "w") as f:
            f.write(f"{te_scaler:.4f}")
        
        atr_multipliers = {
            "tp": config["atr_tp_mult"],
            "sl": config["atr_sl_mult"]
        }
        
        with open(outdir_path / "atr_multipliers.json", "w") as f:
            json.dump(atr_multipliers, f, indent=2)
        
        # Update mode state
        today = pd.Timestamp.now().strftime("%Y-%m-%d")
        
        if mode != self.mode_state.current_mode:
            self.mode_state.current_mode = mode
            self.mode_state.days_in_mode = 1
            self.mode_state.last_switch_date = today
        else:
            self.mode_state.days_in_mode += 1
        
        self.save_mode_state()
        
        return {
            "mode": mode,
            "beta_target": beta_target,
            "te_scaler": te_scaler,
            "p_threshold": p_threshold,
            "k_bounds": config["k_bounds"],
            "atr_multipliers": atr_multipliers,
            "risk_budget_mult": config["risk_budget_mult"],
            "te_target": config["te_target_ann"],
            "days_in_mode": self.mode_state.days_in_mode
        }
    
    def generate_runbook_block(self, controls: Dict[str, Any], reason: str) -> str:
        """
        Generate runbook block for mode status
        
        Args:
            controls: Applied controls
            reason: Mode selection reason
            
        Returns:
            Runbook block markdown
        """
        
        mode = controls["mode"]
        beta_target = controls["beta_target"]
        te_scaler = controls["te_scaler"]
        p_threshold = controls["p_threshold"]
        k_bounds = controls["k_bounds"]
        atr_mult = controls["atr_multipliers"]
        risk_mult = controls["risk_budget_mult"]
        days_in_mode = controls["days_in_mode"]
        
        # Try to get HAR-RV data
        har_rv_forecast = "N/A"
        try:
            har_rv_path = Path("outputs/mode/har_rv_scaling.json")
            if har_rv_path.exists():
                with open(har_rv_path, 'r') as f:
                    har_data = json.load(f)
                har_rv_forecast = f"{har_data.get('vol_forecast', 0.0):.1%}"
        except:
            pass
        
        # Try to get overlay position data
        overlay_contracts = "N/A"
        overlay_notional = "N/A"
        beta_realized = "N/A"
        try:
            overlay_path = Path("outputs/mode/overlay_position.json")
            if overlay_path.exists():
                with open(overlay_path, 'r') as f:
                    overlay_data = json.load(f)
                overlay_contracts = f"{overlay_data.get('contracts', 0.0):.1f}"
                overlay_notional = f"₹{overlay_data.get('notional_value', 0):,.0f}"
                beta_realized = f"{overlay_data.get('new_beta', 0.0):.3f}"
        except:
            pass
        
        # Try to get TCA data
        shortfall_bps = "N/A"
        impact_bps = "N/A"
        try:
            tca_path = Path("outputs/tca/tca_day.csv")
            if tca_path.exists():
                tca_df = pd.read_csv(tca_path, parse_dates=['date'])
                if len(tca_df) > 0:
                    shortfall_bps = f"{tca_df['shortfall_bps'].median():.1f}"
                    impact_bps = f"{tca_df['impact_bps'].median():.1f}"
        except:
            pass
        
        runbook_block = f"""## 🎯 DUAL-MODE TRADING STATUS

**Mode**: {mode.upper()} | **Reason**: {reason} | **Days in Mode**: {days_in_mode}

### Configuration
- **Beta Target**: {beta_target:.3f} | **Realized**: {beta_realized}
- **Risk Budget**: ×{risk_mult:.2f} | **TE Scaler**: {te_scaler:.3f}
- **P Threshold**: {p_threshold:.3f} | **K Bounds**: [{k_bounds[0]}, {k_bounds[1]}]

### Risk Management
- **ATR Multipliers**: TP {atr_mult['tp']:.1f}, SL {atr_mult['sl']:.1f}
- **HAR-RV Forecast**: {har_rv_forecast}
- **Overlay**: {overlay_contracts} contracts, {overlay_notional}

### Execution Metrics
- **TCA Shortfall**: {shortfall_bps} bps | **Impact**: {impact_bps} bps
- **Mode State**: {self.mode_state.current_mode} ({self.mode_state.days_in_mode} days)
- **Regime Probability**: {self.mode_state.regime_probability:.2f}
"""
        
        return runbook_block
    
    def get_microstructure_info(self) -> Dict[str, Any]:
        """Get microstructure state information"""
        try:
            micro_path = Path("outputs/micro/MICRO_STATE.csv")
            if micro_path.exists():
                micro_df = pd.read_csv(micro_path, parse_dates=['date'])
                latest_state = micro_df.iloc[-1]
                
                # Get K decision
                k_path = Path("outputs/ev/K_DECISION.json")
                if k_path.exists():
                    with open(k_path, 'r') as f:
                        k_data = json.load(f)
                    k_star = k_data.get('k_star', 0)
                    ev_at_k = k_data.get('ev_at_k', 0.0)
                else:
                    k_star = 0
                    ev_at_k = 0.0
                
                # Get cost for state
                state_cost_bps = {
                    'BENIGN': 4.0,
                    'NORMAL': 6.0,
                    'STRESSED': 8.0
                }.get(latest_state['state'], 6.0)
                
                return {
                    'state': latest_state['state'],
                    'k_star': k_star,
                    'ev_at_k': ev_at_k,
                    'cost_bps': state_cost_bps
                }
            else:
                return {
                    'state': 'NORMAL',
                    'k_star': 0,
                    'ev_at_k': 0.0,
                    'cost_bps': 6.0
                }
        except Exception as e:
            logger.warning(f"Failed to get microstructure info: {e}")
            return {
                'state': 'NORMAL',
                'k_star': 0,
                'ev_at_k': 0.0,
                'cost_bps': 6.0
            }
    
    def get_execution_info(self) -> Dict[str, Any]:
        """Get execution timing information"""
        try:
            # Check for AC execution first
            ac_path = Path("outputs/orders/orders_ac.csv")
            exec_path = Path("outputs/orders/orders_timed.csv")
            
            if ac_path.exists():
                exec_df = pd.read_csv(ac_path, parse_dates=['ts'])
                algo_counts = exec_df['algo'].value_counts()
                ac_count = algo_counts.get('AC', 0)
                
                # Calculate average participation
                avg_participation = exec_df['participation_rate'].mean() if 'participation_rate' in exec_df.columns else 0.08
                
                return {
                    'ac_count': ac_count,
                    'pov_count': 0,
                    'vwap_count': 0,
                    'twap_count': 0,
                    'avg_participation': avg_participation,
                    'algo_type': 'AC'
                }
            elif exec_path.exists():
                exec_df = pd.read_csv(exec_path, parse_dates=['ts'])
                
                # Count algorithms
                algo_counts = exec_df['algo'].value_counts()
                pov_count = algo_counts.get('POV', 0)
                vwap_count = algo_counts.get('VWAP', 0)
                twap_count = algo_counts.get('TWAP', 0)
                
                # Calculate average POV (simplified)
                avg_pov = 0.08  # Default
                
                return {
                    'ac_count': 0,
                    'pov_count': pov_count,
                    'vwap_count': vwap_count,
                    'twap_count': twap_count,
                    'avg_participation': avg_pov,
                    'algo_type': 'Mixed'
                }
            else:
                return {
                    'ac_count': 0,
                    'pov_count': 0,
                    'vwap_count': 0,
                    'twap_count': 0,
                    'avg_participation': 0.08,
                    'algo_type': 'None'
                }
        except Exception as e:
            logger.warning(f"Failed to get execution info: {e}")
            return {
                'ac_count': 0,
                'pov_count': 0,
                'vwap_count': 0,
                'twap_count': 0,
                'avg_participation': 0.08,
                'algo_type': 'None'
            }
    
    def get_contextual_info(self) -> Dict[str, Any]:
        """Get contextual tuning information"""
        try:
            context_path = Path("outputs/ev/CONTEXT_DECISION.json")
            if context_path.exists():
                with open(context_path, 'r') as f:
                    context_data = json.load(f)
                
                return {
                    'context': context_data.get('context', 'UNKNOWN'),
                    'k_star': context_data.get('K', 0),
                    'p_threshold': context_data.get('p_threshold', 0.5),
                    'te_multiplier': context_data.get('te_multiplier', 1.0),
                    'exploit': context_data.get('exploit', True),
                    'confidence': context_data.get('confidence', 0.5)
                }
            else:
                return {
                    'context': 'UNKNOWN',
                    'k_star': 0,
                    'p_threshold': 0.5,
                    'te_multiplier': 1.0,
                    'exploit': True,
                    'confidence': 0.5
                }
        except Exception as e:
            logger.warning(f"Failed to get contextual info: {e}")
            return {
                'context': 'UNKNOWN',
                'k_star': 0,
                'p_threshold': 0.5,
                'te_multiplier': 1.0,
                'exploit': True,
                'confidence': 0.5
            }
    
    def generate_mode_one_liner(self, 
                               mode: str,
                               controls: Dict[str, Any],
                               has_critical: bool,
                               critical_reasons: List[str]) -> str:
        """Generate compact mode one-liner summary"""
        
        # Get key metrics
        beta_target = controls.get('beta_target', 0.0)
        te_scaler = controls.get('te_scaler', 1.0)
        k_bounds = controls.get('k_bounds', [10, 60])
        k_star = (k_bounds[0] + k_bounds[1]) // 2
        
        # Try to get realized beta and beta error
        beta_realized = "N/A"
        beta_error = "N/A"
        try:
            uplift_path = Path("outputs/mode/mode_uplift_report.json")
            if uplift_path.exists():
                with open(uplift_path, 'r') as f:
                    uplift_data = json.load(f)
                beta_realized = f"{uplift_data.get('beta_realized', 0.0):.3f}"
                beta_error = f"{uplift_data.get('beta_error', 0.0):.3f}"
        except:
            pass
        
        # Try to get TCA metrics
        shortfall_bps = "N/A"
        impact_bps = "N/A"
        try:
            tca_path = Path("outputs/tca/tca_day.csv")
            if tca_path.exists():
                tca_df = pd.read_csv(tca_path, parse_dates=['date'])
                if len(tca_df) > 0:
                    shortfall_bps = f"{tca_df['shortfall_bps'].median():.1f}"
                    impact_bps = f"{tca_df['impact_bps'].median():.1f}"
        except:
            pass
        
        # Try to get uplift status
        uplift_status = "N/A"
        try:
            uplift_path = Path("outputs/mode/mode_uplift_report.json")
            if uplift_path.exists():
                with open(uplift_path, 'r') as f:
                    uplift_data = json.load(f)
                uplift_pass = uplift_data.get('pass', False)
                uplift_status = "PASS" if uplift_pass else "FAIL"
                
                # Add first reason if failed
                if not uplift_pass:
                    reasons = uplift_data.get('reasons', [])
                    if reasons:
                        uplift_status += f" ({reasons[0][:20]}...)"
        except:
            pass
        
        # Build one-liner
        mode_text = mode.upper()
        if has_critical:
            mode_text += " (CRIT)"
        
        one_liner = (f"Mode: {mode_text} | β tgt/real: {beta_target:.3f}/{beta_realized} | "
                    f"β err: {beta_error} | TE: {te_scaler:.2f} | K*: {k_star} | "
                    f"Costs: {shortfall_bps}/{impact_bps} bps | Uplift: {uplift_status}")
        
        return one_liner
    
    def load_ramp_decision(self, ramp_decision_path: str) -> Optional[Dict[str, Any]]:
        """Load ramp decision if available"""
        try:
            if Path(ramp_decision_path).exists():
                with open(ramp_decision_path, 'r') as f:
                    return json.load(f)
            else:
                logger.info("No ramp decision found, using default beta target")
                return None
        except Exception as e:
            logger.warning(f"Failed to load ramp decision: {e}")
            return None
    
    def run_alerts_daemon(self, 
                         uplift_report_path: str,
                         settings_path: str,
                         tca_path: Optional[str] = None,
                         ev_path: Optional[str] = None,
                         returns_path: Optional[str] = None) -> Tuple[bool, List[str]]:
        """Run alerts daemon and return critical alerts status"""
        try:
            import subprocess
            import sys
            
            # Build command
            cmd = [
                sys.executable, '-m', 'alerts_daemon',
                '--uplift_report', uplift_report_path,
                '--settings', settings_path,
                '--outdir', 'outputs/alerts'
            ]
            
            if tca_path:
                cmd.extend(['--tca_csv', tca_path])
            if ev_path:
                cmd.extend(['--ev_csv', ev_path])
            if returns_path:
                cmd.extend(['--returns_csv', returns_path])
            
            # Run alerts daemon
            result = subprocess.run(cmd, capture_output=True, text=True)
            
            # Check for critical alerts
            has_critical = result.returncode == 1
            
            # Load alerts to get reasons
            alerts_path = Path('outputs/alerts/alerts_today.json')
            critical_reasons = []
            
            if alerts_path.exists():
                with open(alerts_path, 'r') as f:
                    alerts = json.load(f)
                critical_reasons = [alert['message'] for alert in alerts if alert['level'] == 'CRIT']
            
            return has_critical, critical_reasons
            
        except Exception as e:
            logger.error(f"Failed to run alerts daemon: {e}")
            return False, [f"Alerts daemon error: {e}"]
    
    def run_daily_mode_decision(self,
                               settings_json: str,
                               returns_csv: str,
                               regime_json: str,
                               kill_state: str,
                               ev_guard_ok: bool,
                               drift_ok: bool,
                               tca_ok: bool,
                               ic_cusum_ok: bool,
                               beta_drift: float,
                               outdir: str) -> Dict[str, Any]:
        """
        Run daily mode decision and control application
        
        Args:
            settings_json: Path to settings JSON
            returns_csv: Path to returns CSV
            regime_json: Path to regime probabilities JSON
            kill_state: Kill switch state
            ev_guard_ok: EV guard status
            drift_ok: Drift monitoring status
            tca_ok: TCA compliance status
            ic_cusum_ok: IC CUSUM status
            beta_drift: Beta drift from target
            outdir: Output directory
            
        Returns:
            Daily mode decision results
        """
        
        # Load returns data
        try:
            returns_df = pd.read_csv(returns_csv, parse_dates=['date'])
            logger.info(f"Loaded returns data: {len(returns_df)} rows")
        except Exception as e:
            logger.error(f"Failed to load returns data: {e}")
            raise
        
        # Load regime probabilities
        regime_probs = {"RISK_ON": 0.0}
        if Path(regime_json).exists():
            try:
                with open(regime_json, 'r') as f:
                    regime_data = json.load(f)
                regime_probs = regime_data.get("probabilities", regime_probs)
                logger.info(f"Loaded regime probabilities: {regime_probs}")
            except Exception as e:
                logger.warning(f"Failed to load regime probabilities: {e}")
        
        # Load ramp decision if available
        ramp_decision = self.load_ramp_decision("outputs/mode/ramp_decision.json")
        
        # Choose mode
        mode, reason = self.choose_mode(
            regime_probs,
            kill_state,
            ev_guard_ok,
            drift_ok,
            tca_ok,
            ic_cusum_ok,
            beta_drift
        )
        
        logger.info(f"Selected mode: {mode} (reason: {reason})")
        
        # Apply daily controls
        controls = self.apply_daily_controls(mode, regime_probs, returns_df, outdir)
        
        # Apply ramp decision beta cap if available
        if ramp_decision:
            beta_cap_next = ramp_decision.get('beta_cap_next', controls['beta_target'])
            controls['beta_target'] = min(controls['beta_target'], beta_cap_next)
            logger.info(f"Applied ramp decision: beta_cap={beta_cap_next:.3f}")
        
        # Generate runbook block
        runbook_block = self.generate_runbook_block(controls, reason)
        
        # Save runbook block
        runbook_dir = Path("outputs/runbook")
        runbook_dir.mkdir(parents=True, exist_ok=True)
        
        with open(runbook_dir / "MODE_BLOCK.md", "w") as f:
            f.write(runbook_block)
        
        # Save today's settings
        today_settings = {
            "mode": mode,
            "reason": reason,
            "beta_overlay_target": controls["beta_target"],
            "risk_budget_mult": controls["risk_budget_mult"],
            "te_target_ann": controls["te_target"],
            "p_threshold_delta": controls["p_threshold"] - 0.5,  # Assuming base = 0.5
            "k_bounds": controls["k_bounds"],
            "atr_tp_mult": controls["atr_multipliers"]["tp"],
            "atr_sl_mult": controls["atr_multipliers"]["sl"],
            "timestamp": pd.Timestamp.now().isoformat(),
            "kill_state": kill_state,
            "ev_guard_ok": ev_guard_ok,
            "drift_ok": drift_ok,
            "tca_ok": tca_ok,
            "ic_cusum_ok": ic_cusum_ok,
            "beta_drift": beta_drift
        }
        
        settings_dir = Path("outputs/mode")
        settings_dir.mkdir(parents=True, exist_ok=True)
        
        with open(settings_dir / "today_settings.json", "w") as f:
            json.dump(today_settings, f, indent=2)
        
        # Run alerts daemon after controls are written
        logger.info("Running alerts daemon...")
        has_critical, critical_reasons = self.run_alerts_daemon(
            "outputs/mode/mode_uplift_report.json",
            "outputs/mode/today_settings.json",
            "outputs/tca/tca_day.csv",
            "outputs/ev/ev_today.csv",
            returns_csv
        )
        
        # Force SAFE mode if critical alerts detected
        if has_critical:
            logger.warning(f"Critical alerts detected, forcing SAFE mode: {critical_reasons}")
            mode = "safe"
            reason = f"critical_alerts: {', '.join(critical_reasons[:2])}"
            
            # Update controls for SAFE mode
            controls = self.apply_daily_controls(mode, regime_probs, returns_df, outdir)
            
            # Update runbook block with critical alert note
            runbook_block += f"\n\n🚨 **CRITICAL ALERTS DETECTED** - Forced to SAFE mode\n"
            runbook_block += f"**Reasons**: {', '.join(critical_reasons[:2])}\n"
            
            # Rewrite runbook block
            with open(runbook_dir / "MODE_BLOCK.md", "w") as f:
                f.write(runbook_block)
            
            # Update settings
            today_settings.update({
                "mode": mode,
                "reason": reason,
                "beta_overlay_target": controls["beta_target"],
                "forced_safe_due_to_alerts": True,
                "critical_alerts": critical_reasons
            })
            
            with open(settings_dir / "today_settings.json", "w") as f:
                json.dump(today_settings, f, indent=2)
        
        # Generate mode one-liner
        mode_one_liner = self.generate_mode_one_liner(
            mode, controls, has_critical, critical_reasons
        )
        
        # Save mode one-liner
        with open(settings_dir / "mode_one_liner.txt", "w") as f:
            f.write(mode_one_liner)
        
        logger.info(f"Daily mode decision completed: {mode}")
        
        return {
            "mode": mode,
            "reason": reason,
            "controls": controls,
            "runbook_block": runbook_block,
            "has_critical_alerts": has_critical,
            "critical_reasons": critical_reasons,
            "mode_one_liner": mode_one_liner
        }

def main():
    """Main CLI function"""
    parser = argparse.ArgumentParser(description='Dual Mode Runner')
    parser.add_argument('--modes_yaml', default='configs/modes.yaml', help='Path to modes YAML')
    parser.add_argument('--settings_json', help='Path to settings JSON')
    parser.add_argument('--returns_csv', required=True, help='Path to returns CSV')
    parser.add_argument('--regime_json', help='Path to regime probabilities JSON')
    parser.add_argument('--kill_state', default='GREEN', help='Kill switch state')
    parser.add_argument('--ev_guard_ok', type=bool, default=True, help='EV guard status')
    parser.add_argument('--drift_ok', type=bool, default=True, help='Drift monitoring status')
    parser.add_argument('--tca_ok', type=bool, default=True, help='TCA compliance status')
    parser.add_argument('--ic_cusum_ok', type=bool, default=True, help='IC CUSUM status')
    parser.add_argument('--beta_drift', type=float, default=0.0, help='Beta drift from target')
    parser.add_argument('--outdir', default='outputs/mode/today_controls', help='Output directory')
    
    args = parser.parse_args()
    
    try:
        # Initialize runner
        runner = DualModeRunner(args.modes_yaml)
        
        # Run daily mode decision
        result = runner.run_daily_mode_decision(
            args.settings_json,
            args.returns_csv,
            args.regime_json,
            args.kill_state,
            args.ev_guard_ok,
            args.drift_ok,
            args.tca_ok,
            args.ic_cusum_ok,
            args.beta_drift,
            args.outdir
        )
        
        logger.info("Dual mode runner completed successfully")
        logger.info(f"Mode: {result['mode']}, Reason: {result['reason']}")
        
    except Exception as e:
        logger.error(f"Dual mode runner failed: {e}")
        raise

if __name__ == '__main__':
    main()
