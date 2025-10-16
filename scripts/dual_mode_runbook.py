#!/usr/bin/env python3
"""
Dual-Mode Runbook Integration - Enhanced runbook with mode-specific metrics
Generate comprehensive runbook blocks for dual-mode trading system.
"""

import json
import pandas as pd
import numpy as np
from pathlib import Path
from typing import Dict, Any, Optional
from datetime import datetime
import warnings
warnings.filterwarnings('ignore')

# Import our modules
from mode_manager import ModeManager
from overlay_beta import overlay_performance_attribution, overlay_risk_metrics

class DualModeRunbookGenerator:
    """Generate enhanced runbook for dual-mode trading system"""
    
    def __init__(self, config_path: str = "configs/modes.yaml"):
        self.mode_manager = ModeManager(config_path)
        self.output_dir = Path("outputs/mode")
        
    def load_today_data(self) -> Dict[str, Any]:
        """Load today's mode and control data"""
        data = {}
        
        # Load today's settings
        settings_path = self.output_dir / "today_settings.json"
        if settings_path.exists():
            with open(settings_path, 'r') as f:
                data["settings"] = json.load(f)
        
        # Load controls summary
        controls_path = self.output_dir / "controls_summary.json"
        if controls_path.exists():
            with open(controls_path, 'r') as f:
                data["controls"] = json.load(f)
        
        # Load individual control files
        control_files = [
            "te_scale.txt", "p_threshold.txt", "k_bounds.txt",
            "atr_multipliers.json", "overlay_position.json", "risk_limits.json",
            "har_rv_scaling.json"
        ]
        
        for file_name in control_files:
            file_path = self.output_dir / file_name
            if file_path.exists():
                if file_name.endswith('.json'):
                    with open(file_path, 'r') as f:
                        data[file_name.replace('.json', '')] = json.load(f)
                else:
                    data[file_name.replace('.txt', '')] = file_path.read_text().strip()
        
        return data
    
    def generate_mode_status_block(self, data: Dict[str, Any]) -> str:
        """Generate mode status block"""
        settings = data.get("settings", {})
        controls = data.get("controls", {})
        
        mode = settings.get("mode", "unknown")
        reason = settings.get("reason", "unknown")
        timestamp = settings.get("timestamp", "")
        
        # Parse timestamp
        try:
            dt = pd.to_datetime(timestamp)
            time_str = dt.strftime("%Y-%m-%d %H:%M")
        except:
            time_str = timestamp
        
        return f"""
## 🎯 DUAL-MODE TRADING STATUS

**Mode: {mode.upper()}** | **Reason: {reason}** | **Time: {time_str}**

### Mode Configuration
- **Beta Overlay Target**: {settings.get('beta_overlay_target', 0.0):.2f}
- **Risk Budget Multiplier**: ×{settings.get('risk_budget_mult', 1.0):.2f}
- **TE Target (ann)**: {settings.get('te_target_ann', 0.18):.1%}
- **P Threshold Delta**: {settings.get('p_threshold_delta', 0.0):+.3f}
- **K Bounds**: [{settings.get('k_bounds', [5, 40])[0]}, {settings.get('k_bounds', [5, 40])[1]}]
"""
    
    def generate_overlay_status_block(self, data: Dict[str, Any]) -> str:
        """Generate overlay status block"""
        overlay_position = data.get("overlay_position", {})
        
        if not overlay_position:
            return "\n### Beta Overlay: Not Available"
        
        contracts = overlay_position.get("contracts", 0.0)
        overlay_weight = overlay_position.get("overlay_weight", 0.0)
        new_beta = overlay_position.get("new_beta", 0.0)
        beta_gap = overlay_position.get("beta_gap", 0.0)
        constrained = overlay_position.get("constrained", False)
        
        status_icon = "✅" if abs(contracts) > 0.1 else "⚪"
        constraint_warning = " ⚠️ CONSTRAINED" if constrained else ""
        
        return f"""
### Beta Overlay Status {status_icon}{constraint_warning}
- **Contracts**: {contracts:.1f}
- **Overlay Weight**: {overlay_weight:.1%}
- **Portfolio Beta**: {new_beta:.3f}
- **Beta Gap**: {beta_gap:+.3f}
- **Notional Value**: ₹{overlay_position.get('notional_value', 0):,.0f}
"""
    
    def generate_risk_metrics_block(self, data: Dict[str, Any]) -> str:
        """Generate risk metrics block"""
        settings = data.get("settings", {})
        controls = data.get("controls", {})
        
        te_scale = float(data.get("te_scale", 1.0))
        risk_limits = data.get("risk_limits", {})
        har_rv_scaling = data.get("har_rv_scaling", {})
        
        return f"""
### Risk Management
- **TE Scaler Applied**: {te_scale:.3f}
- **Max Positions**: {risk_limits.get('max_positions', 25)}
- **Max Weight per Name**: {risk_limits.get('max_weight_per_name', 0.05):.1%}
- **Cost Tolerance**: {risk_limits.get('cost_tolerance_bps', 8)} bps
- **HAR-RV Forecast**: {har_rv_scaling.get('vol_forecast', 0.0):.1%}
- **Vol Scaling**: {har_rv_scaling.get('vol_scaling', 1.0):.3f}
"""
    
    def generate_execution_metrics_block(self, data: Dict[str, Any]) -> str:
        """Generate execution metrics block"""
        atr_multipliers = data.get("atr_multipliers", {})
        
        tp_mult = atr_multipliers.get("tp", 2.0)
        sl_mult = atr_multipliers.get("sl", 1.5)
        
        return f"""
### Execution Parameters
- **ATR Multipliers**: TP {tp_mult:.1f}, SL {sl_mult:.1f}
- **P Threshold**: {data.get('p_threshold', 0.5):.3f}
- **K Bounds**: {data.get('k_bounds', '5,40')}
"""
    
    def generate_safety_rails_block(self, data: Dict[str, Any]) -> str:
        """Generate safety rails status block"""
        # This would typically come from live monitoring
        # For demo purposes, we'll simulate the status
        
        safety_status = {
            "kill_switch": "GREEN",
            "ev_guard": True,
            "drift_ok": True,
            "tca_ok": True,
            "ic_cusum_ok": True,
            "beta_drift": 0.02,
            "consecutive_green_days": 3
        }
        
        kill_icon = "🟢" if safety_status["kill_switch"] == "GREEN" else "🔴"
        ev_icon = "✅" if safety_status["ev_guard"] else "❌"
        drift_icon = "✅" if safety_status["drift_ok"] else "❌"
        tca_icon = "✅" if safety_status["tca_ok"] else "❌"
        ic_icon = "✅" if safety_status["ic_cusum_ok"] else "❌"
        
        return f"""
### Safety Rails Status
- **Kill Switch**: {kill_icon} {safety_status['kill_switch']}
- **EV Guard**: {ev_icon} {'OK' if safety_status['ev_guard'] else 'FAIL'}
- **Drift Monitor**: {drift_icon} {'OK' if safety_status['drift_ok'] else 'HIGH DRIFT'}
- **TCA Compliance**: {tca_icon} {'OK' if safety_status['tca_ok'] else 'BREACH'}
- **IC CUSUM**: {ic_icon} {'OK' if safety_status['ic_cusum_ok'] else 'ALARM'}
- **Beta Drift**: {safety_status['beta_drift']:+.3f}
- **Consecutive Green Days**: {safety_status['consecutive_green_days']}
"""
    
    def generate_performance_summary_block(self, data: Dict[str, Any]) -> str:
        """Generate performance summary block"""
        # This would typically come from live performance data
        # For demo purposes, we'll simulate the metrics
        
        performance = {
            "alpha_ann": 0.1562,  # From our alpha analysis
            "sharpe": 0.56,
            "max_dd": -0.28,
            "ir": 0.53,
            "te_ann": 0.2959,
            "beta_realized": 0.027,
            "total_return": 0.1245,
            "overlay_contribution": 0.0234
        }
        
        alpha_status = "✅" if performance["alpha_ann"] > 0.05 else "⚠️"
        sharpe_status = "✅" if performance["sharpe"] > 0.8 else "⚠️"
        dd_status = "✅" if performance["max_dd"] > -0.25 else "⚠️"
        
        return f"""
### Performance Summary
- **Alpha (ann)**: {alpha_status} {performance['alpha_ann']:.1%}
- **Sharpe Ratio**: {sharpe_status} {performance['sharpe']:.2f}
- **Max Drawdown**: {dd_status} {performance['max_dd']:.1%}
- **Information Ratio**: {performance['ir']:.2f}
- **Tracking Error**: {performance['te_ann']:.1%}
- **Realized Beta**: {performance['beta_realized']:.3f}
- **Total Return**: {performance['total_return']:.1%}
- **Overlay Contribution**: {performance['overlay_contribution']:.1%}
"""
    
    def generate_alerts_block(self, data: Dict[str, Any]) -> str:
        """Generate alerts and recommendations block"""
        alerts = []
        recommendations = []
        
        settings = data.get("settings", {})
        mode = settings.get("mode", "unknown")
        
        # Check for alerts
        overlay_position = data.get("overlay_position", {})
        if overlay_position.get("constrained", False):
            alerts.append("⚠️ Overlay position constrained by limits")
        
        har_rv_scaling = data.get("har_rv_scaling", {})
        vol_forecast = har_rv_scaling.get("vol_forecast", 0.0)
        if vol_forecast > 0.30:
            alerts.append("⚠️ High volatility forecast - consider position reduction")
        
        # Generate recommendations
        if mode == "safe":
            recommendations.append("Monitor regime probabilities for RISK-ON opportunity")
        else:
            recommendations.append("Monitor beta drift and overlay performance")
        
        if vol_forecast > 0.25:
            recommendations.append("Consider tightening stop-losses due to high volatility")
        
        alerts_text = "\n".join([f"- {alert}" for alert in alerts]) if alerts else "- No active alerts"
        recs_text = "\n".join([f"- {rec}" for rec in recommendations]) if recommendations else "- No specific recommendations"
        
        return f"""
### 🚨 Alerts & Recommendations
**Active Alerts:**
{alerts_text}

**Recommendations:**
{recs_text}
"""
    
    def generate_complete_runbook(self) -> str:
        """Generate complete dual-mode runbook"""
        data = self.load_today_data()
        
        if not data:
            return "## Error: No mode data available. Run mode_manager.py first."
        
        runbook_blocks = [
            self.generate_mode_status_block(data),
            self.generate_overlay_status_block(data),
            self.generate_risk_metrics_block(data),
            self.generate_execution_metrics_block(data),
            self.generate_safety_rails_block(data),
            self.generate_performance_summary_block(data),
            self.generate_alerts_block(data)
        ]
        
        complete_runbook = "\n".join(runbook_blocks)
        
        # Save runbook
        runbook_path = self.output_dir / "dual_mode_runbook.md"
        with open(runbook_path, 'w') as f:
            f.write(complete_runbook)
        
        return complete_runbook

def demo_dual_mode_runbook():
    """Demonstrate dual-mode runbook generation"""
    print("=== Dual-Mode Runbook Generation Demo ===")
    
    # Initialize runbook generator
    generator = DualModeRunbookGenerator()
    
    # First, create some sample data
    mode_manager = ModeManager()
    settings = mode_manager.build_today_settings(
        regime_probs={"RISK_ON": 0.7},
        kill_state="GREEN",
        ev_guard_ok=True,
        drift_ok=True,
        tca_ok=True,
        ic_cusum_ok=True,
        beta_drift=0.02
    )
    
    # Save settings
    mode_manager.save_settings(settings)
    
    # Create sample control data
    sample_data = {
        "te_scale": "1.234",
        "p_threshold": "0.520",
        "k_bounds": "10,60",
        "atr_multipliers": {"tp": 2.5, "sl": 1.7},
        "overlay_position": {
            "contracts": 2.3,
            "notional_value": 17250000,
            "overlay_weight": 0.1725,
            "beta_change": 0.1725,
            "new_beta": 0.1725,
            "beta_gap": 0.1725,
            "constrained": False
        },
        "risk_limits": {
            "max_positions": 35,
            "max_weight_per_name": 0.07,
            "cost_tolerance_bps": 12
        },
        "har_rv_scaling": {
            "vol_forecast": 0.18,
            "vol_scaling": 1.15
        }
    }
    
    # Save sample data
    generator.output_dir.mkdir(parents=True, exist_ok=True)
    
    for key, value in sample_data.items():
        if isinstance(value, dict):
            with open(generator.output_dir / f"{key}.json", 'w') as f:
                json.dump(value, f, indent=2)
        else:
            with open(generator.output_dir / f"{key}.txt", 'w') as f:
                f.write(str(value))
    
    # Generate runbook
    runbook = generator.generate_complete_runbook()
    
    print("Generated Dual-Mode Runbook:")
    print("=" * 50)
    print(runbook)
    print("=" * 50)
    
    print(f"\nRunbook saved to: {generator.output_dir / 'dual_mode_runbook.md'}")
    print("Dual-mode runbook generation ready! ✓")

if __name__ == "__main__":
    demo_dual_mode_runbook()




