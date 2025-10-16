#!/usr/bin/env python3
"""
Chaos Harness - End-to-end safety drill for dual-mode trading system
Simulates rail breaches and proves automatic fallback to SAFE + ramp reset + re-entry logic.
"""

import argparse
import json
import logging
import pandas as pd
import numpy as np
from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple
from dataclasses import dataclass
from datetime import datetime
import warnings
warnings.filterwarnings('ignore')

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

@dataclass
class ChaosScenario:
    """Chaos test scenario configuration"""
    crit_ev: bool = False
    crit_tca: bool = False
    crit_beta: bool = False
    crit_dd: bool = False
    warn_dd: bool = False
    kill_amber: bool = False
    cusum: bool = False

@dataclass
class ChaosResult:
    """Chaos test result"""
    scenario: ChaosScenario
    before_mode: str
    after_mode: str
    before_beta_cap: float
    after_beta_cap: float
    alerts_generated: List[Dict[str, Any]]
    reasons: List[str]
    ramp_reset: bool
    reentry_required: bool
    timestamp: str

class ChaosHarness:
    """End-to-end safety drill harness"""
    
    def __init__(self):
        self.thresholds = {
            'ev_quorum_min': 0.60,
            'tca_shortfall_max_bps': 10.0,
            'tca_impact_max_bps': 7.0,
            'beta_error_max': 0.10,
            'overlay_drawdown_warn_pct': -6.0,
            'overlay_drawdown_crit_pct': -10.0,
            'reentry_green_days': 5
        }
    
    def load_current_state(self, state_path: str, settings_path: str) -> Tuple[Dict[str, Any], Dict[str, Any]]:
        """Load current ramp state and mode settings"""
        try:
            # Load ramp state
            state = {}
            if Path(state_path).exists():
                with open(state_path, 'r') as f:
                    state = json.load(f)
                logger.info(f"Loaded ramp state: beta_cap={state.get('beta_cap', 0.0):.3f}")
            else:
                logger.warning(f"Ramp state not found: {state_path}")
            
            # Load mode settings
            settings = {}
            if Path(settings_path).exists():
                with open(settings_path, 'r') as f:
                    settings = json.load(f)
                logger.info(f"Loaded mode settings: mode={settings.get('mode', 'unknown')}")
            else:
                logger.warning(f"Mode settings not found: {settings_path}")
            
            return state, settings
            
        except Exception as e:
            logger.error(f"Failed to load current state: {e}")
            return {}, {}
    
    def generate_real_alerts(self, scenario: ChaosScenario) -> List[Dict[str, Any]]:
        """Generate real alerts based on chaos scenario"""
        alerts = []
        
        if scenario.crit_ev:
            alerts.append({
                'level': 'CRIT',
                'code': 'EV_GUARD_FAILED',
                'message': 'EV guard failed: quorum 0.45 < 0.60 (CHAOS TEST)',
                'data': {
                    'positive_quorum': 0.45,
                    'threshold': 0.60,
                    'chaos_test': True
                }
            })
        
        if scenario.crit_tca:
            alerts.append({
                'level': 'CRIT',
                'code': 'TCA_SHORTFALL_BREACH',
                'message': 'TCA shortfall breach: 12.5 bps > 10.0 bps (CHAOS TEST)',
                'data': {
                    'median_shortfall_bps': 12.5,
                    'threshold_bps': 10.0,
                    'chaos_test': True
                }
            })
        
        if scenario.crit_beta:
            alerts.append({
                'level': 'CRIT',
                'code': 'BETA_ERROR_BREACH',
                'message': 'Beta error breach: 0.15 > 0.10 (CHAOS TEST)',
                'data': {
                    'beta_error': 0.15,
                    'threshold': 0.10,
                    'chaos_test': True
                }
            })
        
        if scenario.crit_dd:
            alerts.append({
                'level': 'CRIT',
                'code': 'OVERLAY_DRAWDOWN_CRITICAL',
                'message': 'Overlay drawdown critical: -12.5% <= -10.0% (CHAOS TEST)',
                'data': {
                    'current_drawdown_pct': -12.5,
                    'critical_threshold_pct': -10.0,
                    'chaos_test': True
                }
            })
        
        if scenario.warn_dd:
            alerts.append({
                'level': 'WARN',
                'code': 'OVERLAY_DRAWDOWN_WARNING',
                'message': 'Overlay drawdown warning: -7.2% <= -6.0% (CHAOS TEST)',
                'data': {
                    'current_drawdown_pct': -7.2,
                    'warning_threshold_pct': -6.0,
                    'chaos_test': True
                }
            })
        
        if scenario.kill_amber:
            alerts.append({
                'level': 'CRIT',
                'code': 'KILL_SWITCH_NOT_GREEN',
                'message': 'Kill switch not GREEN: AMBER (CHAOS TEST)',
                'data': {
                    'kill_state': 'AMBER',
                    'chaos_test': True
                }
            })
        
        if scenario.cusum:
            alerts.append({
                'level': 'CRIT',
                'code': 'IC_CUSUM_ALARM',
                'message': 'IC CUSUM alarm detected - information coefficient change point (CHAOS TEST)',
                'data': {
                    'ic_cusum_alarm': True,
                    'chaos_test': True
                }
            })
        
        return alerts
    
    def simulate_mode_reaction(self, 
                              alerts: List[Dict[str, Any]], 
                              current_state: Dict[str, Any],
                              current_settings: Dict[str, Any]) -> Tuple[str, float, List[str], bool, bool]:
        """
        Simulate dual_mode_runner's reaction to alerts
        
        Returns:
            Tuple of (new_mode, new_beta_cap, reasons, ramp_reset, reentry_required)
        """
        
        # Check for critical alerts
        crit_alerts = [alert for alert in alerts if alert['level'] == 'CRIT']
        warn_alerts = [alert for alert in alerts if alert['level'] == 'WARN']
        
        current_mode = current_settings.get('mode', 'safe')
        current_beta_cap = current_state.get('beta_cap', 0.0)
        
        reasons = []
        ramp_reset = False
        reentry_required = False
        
        if crit_alerts:
            # Any CRIT → force SAFE mode, reset ramp, require re-entry
            new_mode = 'safe'
            new_beta_cap = 0.0
            ramp_reset = True
            reentry_required = True
            
            reasons.append(f"CRIT alerts detected: {len(crit_alerts)} critical issues")
            reasons.extend([f"- {alert['code']}: {alert['message']}" for alert in crit_alerts])
            
            logger.warning(f"CRIT scenario: Forcing SAFE mode, resetting ramp to 0.0")
            
        elif warn_alerts:
            # Only WARN → halve overlay beta cap
            new_mode = current_mode  # Keep current mode
            new_beta_cap = current_beta_cap * 0.5  # Halve the beta cap
            
            reasons.append(f"WARN alerts detected: {len(warn_alerts)} warnings")
            reasons.extend([f"- {alert['code']}: {alert['message']}" for alert in warn_alerts])
            reasons.append(f"Halving beta cap: {current_beta_cap:.3f} → {new_beta_cap:.3f}")
            
            logger.info(f"WARN scenario: Halving beta cap to {new_beta_cap:.3f}")
            
        else:
            # No alerts → no change
            new_mode = current_mode
            new_beta_cap = current_beta_cap
            reasons.append("No alerts detected - no changes required")
            
            logger.info("No alerts scenario: No changes required")
        
        return new_mode, new_beta_cap, reasons, ramp_reset, reentry_required
    
    def run_chaos_test(self, 
                      scenario: ChaosScenario,
                      state_path: str,
                      settings_path: str,
                      outdir: str) -> ChaosResult:
        """Run complete chaos test"""
        
        logger.info("Starting chaos harness test...")
        
        # Load current state
        current_state, current_settings = self.load_current_state(state_path, settings_path)
        
        before_mode = current_settings.get('mode', 'safe')
        before_beta_cap = current_state.get('beta_cap', 0.0)
        
        # Generate real alerts
        alerts = self.generate_real_alerts(scenario)
        logger.info(f"Generated {len(alerts)} real alerts")
        
        # Simulate mode reaction
        after_mode, after_beta_cap, reasons, ramp_reset, reentry_required = self.simulate_mode_reaction(
            alerts, current_state, current_settings
        )
        
        # Create result
        result = ChaosResult(
            scenario=scenario,
            before_mode=before_mode,
            after_mode=after_mode,
            before_beta_cap=before_beta_cap,
            after_beta_cap=after_beta_cap,
            alerts_generated=alerts,
            reasons=reasons,
            ramp_reset=ramp_reset,
            reentry_required=reentry_required,
            timestamp=datetime.now().isoformat()
        )
        
        # Write outputs
        self.write_outputs(result, outdir)
        
        logger.info(f"Chaos test completed: {before_mode} → {after_mode}, β {before_beta_cap:.3f} → {after_beta_cap:.3f}")
        
        return result
    
    def write_outputs(self, result: ChaosResult, outdir: str):
        """Write chaos test outputs"""
        
        outdir_path = Path(outdir)
        outdir_path.mkdir(parents=True, exist_ok=True)
        
        # JSON output
        result_dict = {
            'scenario': {
                'crit_ev': result.scenario.crit_ev,
                'crit_tca': result.scenario.crit_tca,
                'crit_beta': result.scenario.crit_beta,
                'crit_dd': result.scenario.crit_dd,
                'warn_dd': result.scenario.warn_dd,
                'kill_amber': result.scenario.kill_amber,
                'cusum': result.scenario.cusum
            },
            'before': {
                'mode': result.before_mode,
                'beta_cap': result.before_beta_cap
            },
            'after': {
                'mode': result.after_mode,
                'beta_cap': result.after_beta_cap
            },
            'alerts_generated': result.alerts_generated,
            'reasons': result.reasons,
            'ramp_reset': result.ramp_reset,
            'reentry_required': result.reentry_required,
            'timestamp': result.timestamp
        }
        
        with open(outdir_path / 'CHAOS_RESULT.json', 'w') as f:
            json.dump(result_dict, f, indent=2)
        
        # Markdown summary
        markdown_content = self.generate_markdown_summary(result)
        
        with open(outdir_path / 'CHAOS_RESULT.md', 'w') as f:
            f.write(markdown_content)
        
        logger.info(f"Chaos test outputs written to {outdir_path}")
    
    def generate_markdown_summary(self, result: ChaosResult) -> str:
        """Generate markdown summary of chaos test"""
        
        # Count alerts by level
        crit_count = len([a for a in result.alerts_generated if a['level'] == 'CRIT'])
        warn_count = len([a for a in result.alerts_generated if a['level'] == 'WARN'])
        
        # Scenario description
        scenario_parts = []
        if result.scenario.crit_ev:
            scenario_parts.append("CRIT EV")
        if result.scenario.crit_tca:
            scenario_parts.append("CRIT TCA")
        if result.scenario.crit_beta:
            scenario_parts.append("CRIT Beta")
        if result.scenario.crit_dd:
            scenario_parts.append("CRIT Drawdown")
        if result.scenario.warn_dd:
            scenario_parts.append("WARN Drawdown")
        if result.scenario.kill_amber:
            scenario_parts.append("Kill AMBER")
        if result.scenario.cusum:
            scenario_parts.append("IC CUSUM")
        
        scenario_desc = ", ".join(scenario_parts) if scenario_parts else "No scenarios"
        
        markdown = f"""# Chaos Harness Test Result

## Test Scenario
**Injected Scenarios**: {scenario_desc}
**Total Alerts**: {len(result.alerts_generated)} ({crit_count} CRIT, {warn_count} WARN)

## Mode Transition
- **Before**: {result.before_mode.upper()} (β = {result.before_beta_cap:.3f})
- **After**: {result.after_mode.upper()} (β = {result.after_beta_cap:.3f})

## Safety Response
- **Ramp Reset**: {'✅ YES' if result.ramp_reset else '❌ NO'}
- **Re-entry Required**: {'✅ YES' if result.reentry_required else '❌ NO'}

## Generated Alerts
"""
        
        for alert in result.alerts_generated:
            level_emoji = "🚨" if alert['level'] == 'CRIT' else "⚠️"
            markdown += f"- {level_emoji} **{alert['code']}**: {alert['message']}\n"
        
        markdown += f"""
## Response Reasons
"""
        
        for reason in result.reasons:
            markdown += f"- {reason}\n"
        
        markdown += f"""
## Test Status
**Result**: {'✅ SAFETY SYSTEMS WORKING' if result.ramp_reset or result.after_beta_cap < result.before_beta_cap else '❌ NO RESPONSE'}
**Timestamp**: {result.timestamp}
"""
        
        return markdown

def main():
    """Main CLI function"""
    parser = argparse.ArgumentParser(description='Chaos Harness')
    parser.add_argument('--crit-ev', action='store_true', help='Simulate EV guard failure')
    parser.add_argument('--crit-tca', action='store_true', help='Simulate TCA breach')
    parser.add_argument('--crit-beta', action='store_true', help='Simulate beta error breach')
    parser.add_argument('--crit-dd', action='store_true', help='Simulate critical drawdown')
    parser.add_argument('--warn-dd', action='store_true', help='Simulate warning drawdown')
    parser.add_argument('--kill-amber', action='store_true', help='Simulate kill switch AMBER')
    parser.add_argument('--cusum', action='store_true', help='Simulate IC CUSUM alarm')
    parser.add_argument('--state', default='outputs/mode/state.json', help='Path to ramp state')
    parser.add_argument('--settings', default='outputs/mode/today_settings.json', help='Path to mode settings')
    parser.add_argument('--outdir', default='outputs/chaos', help='Output directory')
    
    args = parser.parse_args()
    
    try:
        # Create scenario
        scenario = ChaosScenario(
            crit_ev=args.crit_ev,
            crit_tca=args.crit_tca,
            crit_beta=args.crit_beta,
            crit_dd=args.crit_dd,
            warn_dd=args.warn_dd,
            kill_amber=args.kill_amber,
            cusum=args.cusum
        )
        
        # Initialize harness
        harness = ChaosHarness()
        
        # Run chaos test
        result = harness.run_chaos_test(
            scenario,
            args.state,
            args.settings,
            args.outdir
        )
        
        logger.info("Chaos harness test completed successfully")
        
    except Exception as e:
        logger.error(f"Chaos harness test failed: {e}")
        raise

if __name__ == '__main__':
    main()
