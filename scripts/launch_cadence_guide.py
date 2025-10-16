#!/usr/bin/env python3
"""
Launch Cadence Guide - Concise, practical deployment timeline
Structured approach to safely scaling from shadow to full production.
"""

import pandas as pd
import json
from pathlib import Path
from typing import Dict, List, Any
from datetime import datetime, timedelta

class LaunchCadenceManager:
    """Manages the structured launch cadence from shadow to production"""
    
    def __init__(self):
        self.cadence_config = self._default_cadence_config()
        self.current_phase = "shadow"
        self.start_date = datetime.now()
        
    def _default_cadence_config(self) -> Dict[str, Any]:
        """Default launch cadence configuration"""
        return {
            "week_0": {
                "phase": "shadow_only",
                "risk_allocation": 0.0,
                "requirements": [
                    "A/B harness operational",
                    "EV guard enabled",
                    "SHAP-PSI drift monitoring active",
                    "All monitoring alerts configured"
                ],
                "success_criteria": [
                    "Shadow trading running smoothly",
                    "No critical system errors",
                    "Monitoring data flowing"
                ]
            },
            "weeks_1_2": {
                "phase": "canary_deployment",
                "risk_allocation": [0.02, 0.05],  # 2% → 5%
                "requirements": [
                    "Parity validation passing",
                    "TCA within bands",
                    "EV guard status = OK",
                    "No critical drift alerts"
                ],
                "success_criteria": [
                    "Live trades executing successfully",
                    "Performance metrics stable",
                    "Risk controls functioning"
                ]
            },
            "weeks_3_6": {
                "phase": "gradual_scaling", 
                "risk_allocation": [0.10, 0.20],  # 10% → 20%
                "requirements": [
                    "Adaptive > static on EV & precision weekly",
                    "No weekly misses in performance",
                    "Monotonicity checks passing",
                    "Drift alerts under control"
                ],
                "success_criteria": [
                    "Consistent outperformance vs static",
                    "Risk scaling functioning properly",
                    "Operational stability maintained"
                ]
            },
            "promotion": {
                "phase": "full_production",
                "risk_allocation": 1.0,
                "requirements": [
                    "4-6 weeks all gates green",
                    "A/B tests consistently positive",
                    "Risk management validated",
                    "Operational runbooks complete"
                ],
                "success_criteria": [
                    "Full risk budget allocation",
                    "Continuous monitoring active",
                    "Automated risk controls engaged"
                ]
            }
        }
    
    def get_current_phase_info(self, weeks_elapsed: int) -> Dict[str, Any]:
        """Get current phase information based on weeks elapsed"""
        
        if weeks_elapsed == 0:
            return self.cadence_config["week_0"]
        elif weeks_elapsed <= 2:
            config = self.cadence_config["weeks_1_2"]
            # Interpolate risk allocation
            if weeks_elapsed == 1:
                risk = config["risk_allocation"][0]  # 2%
            else:
                risk = config["risk_allocation"][1]  # 5%
            config["current_risk_allocation"] = risk
            return config
        elif weeks_elapsed <= 6:
            config = self.cadence_config["weeks_3_6"]
            # Interpolate risk allocation
            progress = (weeks_elapsed - 3) / 3  # 0 to 1 over weeks 3-6
            risk = config["risk_allocation"][0] + progress * (config["risk_allocation"][1] - config["risk_allocation"][0])
            config["current_risk_allocation"] = risk
            return config
        else:
            return self.cadence_config["promotion"]
    
    def check_phase_requirements(self, phase_info: Dict[str, Any], 
                                current_metrics: Dict[str, Any]) -> Dict[str, Any]:
        """Check if current phase requirements are met"""
        
        phase = phase_info["phase"]
        requirements_met = []
        requirements_failed = []
        
        if phase == "shadow_only":
            # Week 0 checks
            ab_operational = current_metrics.get("ab_harness_operational", False)
            ev_guard_enabled = current_metrics.get("ev_guard_enabled", False)
            drift_monitoring = current_metrics.get("drift_monitoring_active", False)
            
            if ab_operational:
                requirements_met.append("A/B harness operational")
            else:
                requirements_failed.append("A/B harness not operational")
                
            if ev_guard_enabled:
                requirements_met.append("EV guard enabled")
            else:
                requirements_failed.append("EV guard not enabled")
                
            if drift_monitoring:
                requirements_met.append("SHAP-PSI drift monitoring active")
            else:
                requirements_failed.append("SHAP-PSI drift monitoring not active")
        
        elif phase == "canary_deployment":
            # Weeks 1-2 checks
            parity_ok = current_metrics.get("parity_validation_passing", False)
            tca_ok = current_metrics.get("tca_within_bands", False)
            ev_guard_ok = current_metrics.get("ev_guard_status", False)
            
            if parity_ok:
                requirements_met.append("Parity validation passing")
            else:
                requirements_failed.append("Parity validation failing")
                
            if tca_ok:
                requirements_met.append("TCA within bands")
            else:
                requirements_failed.append("TCA outside bands")
                
            if ev_guard_ok:
                requirements_met.append("EV guard status = OK")
            else:
                requirements_failed.append("EV guard status = NOT OK")
        
        elif phase == "gradual_scaling":
            # Weeks 3-6 checks
            adaptive_outperforming = current_metrics.get("adaptive_outperforming", False)
            no_weekly_misses = current_metrics.get("no_weekly_performance_misses", False)
            monotonicity_ok = current_metrics.get("monotonicity_checks_passing", False)
            
            if adaptive_outperforming:
                requirements_met.append("Adaptive > static on EV & precision")
            else:
                requirements_failed.append("Adaptive not consistently outperforming static")
                
            if no_weekly_misses:
                requirements_met.append("No weekly performance misses")
            else:
                requirements_failed.append("Weekly performance misses detected")
                
            if monotonicity_ok:
                requirements_met.append("Monotonicity checks passing")
            else:
                requirements_failed.append("Monotonicity checks failing")
        
        elif phase == "full_production":
            # Promotion checks
            gates_green = current_metrics.get("all_gates_green_4_weeks", False)
            ab_positive = current_metrics.get("ab_tests_consistently_positive", False)
            
            if gates_green:
                requirements_met.append("4-6 weeks all gates green")
            else:
                requirements_failed.append("Not all gates green for required period")
                
            if ab_positive:
                requirements_met.append("A/B tests consistently positive")
            else:
                requirements_failed.append("A/B tests not consistently positive")
        
        can_advance = len(requirements_failed) == 0
        
        return {
            "can_advance": can_advance,
            "requirements_met": requirements_met,
            "requirements_failed": requirements_failed,
            "total_requirements": len(phase_info.get("requirements", [])),
            "met_count": len(requirements_met),
            "failed_count": len(requirements_failed)
        }
    
    def generate_launch_status_report(self, current_metrics: Dict[str, Any]) -> Dict[str, Any]:
        """Generate comprehensive launch status report"""
        
        # Calculate weeks elapsed
        weeks_elapsed = (datetime.now() - self.start_date).days // 7
        
        # Get current phase info
        phase_info = self.get_current_phase_info(weeks_elapsed)
        
        # Check requirements
        requirements_check = self.check_phase_requirements(phase_info, current_metrics)
        
        # Determine next actions
        if requirements_check["can_advance"]:
            if weeks_elapsed < 6:
                next_action = "ADVANCE_TO_NEXT_PHASE"
                next_phase = self.get_current_phase_info(weeks_elapsed + 1)["phase"]
            else:
                next_action = "READY_FOR_PROMOTION"
                next_phase = "full_production"
        else:
            next_action = "REMAIN_IN_CURRENT_PHASE"
            next_phase = phase_info["phase"]
        
        # Compile report
        report = {
            "timestamp": datetime.now().isoformat(),
            "launch_status": {
                "weeks_elapsed": weeks_elapsed,
                "current_phase": phase_info["phase"],
                "current_risk_allocation": phase_info.get("current_risk_allocation", 0.0),
                "next_action": next_action,
                "next_phase": next_phase
            },
            "requirements_status": requirements_check,
            "phase_details": phase_info,
            "metrics_snapshot": current_metrics,
            "recommendations": []
        }
        
        # Add specific recommendations
        if not requirements_check["can_advance"]:
            report["recommendations"].extend([
                f"Address failed requirement: {req}" 
                for req in requirements_check["requirements_failed"]
            ])
        
        if phase_info["phase"] == "gradual_scaling" and requirements_check["can_advance"]:
            report["recommendations"].append("Consider increasing risk allocation gradually")
        
        if weeks_elapsed >= 6 and requirements_check["can_advance"]:
            report["recommendations"].append("Initiate promotion to full production")
        
        return report
    
    def save_launch_report(self, report: Dict[str, Any], 
                          output_path: str = "outputs/launch_cadence_report.json") -> None:
        """Save launch cadence report"""
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        
        with open(output_path, 'w') as f:
            json.dump(report, f, indent=2, default=str)

def create_launch_timeline() -> pd.DataFrame:
    """Create detailed launch timeline"""
    
    timeline_data = [
        {
            "week": 0,
            "phase": "Shadow Only",
            "risk_pct": 0,
            "focus": "Monitoring Setup",
            "key_activities": "Enable A/B harness, EV guard, drift monitoring",
            "gates": "System stability, data flow validation"
        },
        {
            "week": 1,
            "phase": "Canary Start",
            "risk_pct": 2,
            "focus": "Initial Live Trading",
            "key_activities": "2% risk allocation, parity validation",
            "gates": "TCA within bands, EV guard OK"
        },
        {
            "week": 2, 
            "phase": "Canary Expansion",
            "risk_pct": 5,
            "focus": "Risk Scaling",
            "key_activities": "5% risk allocation, performance validation",
            "gates": "Consistent execution, stable metrics"
        },
        {
            "week": 3,
            "phase": "Gradual Scaling Start",
            "risk_pct": 10,
            "focus": "A/B Validation",
            "key_activities": "10% risk, adaptive vs static comparison",
            "gates": "Adaptive outperforms static weekly"
        },
        {
            "week": 4,
            "phase": "Scaling Continuation",
            "risk_pct": 13,
            "focus": "Risk Management",
            "key_activities": "Risk scaling validation, monotonicity checks",
            "gates": "No weekly performance misses"
        },
        {
            "week": 5,
            "phase": "Pre-Production",
            "risk_pct": 17,
            "focus": "Stability Validation",
            "key_activities": "Drift control, operational stability",
            "gates": "All monitoring systems green"
        },
        {
            "week": 6,
            "phase": "Production Ready",
            "risk_pct": 20,
            "focus": "Final Validation",
            "key_activities": "Final checks, promotion preparation",
            "gates": "4+ weeks consistent performance"
        },
        {
            "week": 7,
            "phase": "Full Production",
            "risk_pct": 100,
            "focus": "Live Trading",
            "key_activities": "Full risk allocation, continuous monitoring",
            "gates": "Ongoing performance validation"
        }
    ]
    
    return pd.DataFrame(timeline_data)

def demo_launch_cadence():
    """Demonstrate launch cadence management"""
    print("=== Launch Cadence Guide Demo ===")
    
    # Initialize manager
    manager = LaunchCadenceManager()
    
    # Create sample current metrics
    current_metrics = {
        "ab_harness_operational": True,
        "ev_guard_enabled": True,
        "drift_monitoring_active": True,
        "parity_validation_passing": True,
        "tca_within_bands": True,
        "ev_guard_status": True,
        "adaptive_outperforming": False,  # Needs work
        "no_weekly_performance_misses": True,
        "monotonicity_checks_passing": True,
        "all_gates_green_4_weeks": False,
        "ab_tests_consistently_positive": False
    }
    
    print("Sample metrics loaded")
    
    # Generate launch status report
    report = manager.generate_launch_status_report(current_metrics)
    
    print(f"\nLaunch Status:")
    print(f"Weeks elapsed: {report['launch_status']['weeks_elapsed']}")
    print(f"Current phase: {report['launch_status']['current_phase']}")
    print(f"Risk allocation: {report['launch_status']['current_risk_allocation']:.1%}")
    print(f"Next action: {report['launch_status']['next_action']}")
    
    print(f"\nRequirements Status:")
    print(f"Met: {report['requirements_status']['met_count']}")
    print(f"Failed: {report['requirements_status']['failed_count']}")
    print(f"Can advance: {report['requirements_status']['can_advance']}")
    
    if report['requirements_status']['requirements_failed']:
        print(f"\nFailed Requirements:")
        for req in report['requirements_status']['requirements_failed']:
            print(f"  - {req}")
    
    if report['recommendations']:
        print(f"\nRecommendations:")
        for rec in report['recommendations']:
            print(f"  - {rec}")
    
    # Show timeline
    timeline = create_launch_timeline()
    print(f"\nLaunch Timeline:")
    print(timeline[['week', 'phase', 'risk_pct', 'focus']].to_string(index=False))
    
    # Save report
    manager.save_launch_report(report)
    print(f"\nLaunch cadence report saved")
    
    print("\nLaunch Cadence Summary:")
    print("Week 0: Shadow only → A/B harness, EV guard, drift monitoring")
    print("Weeks 1-2: Canary 2% → 5% → parity + TCA validation")
    print("Weeks 3-6: Scale 10% → 20% → adaptive > static weekly")
    print("Promotion: 4-6 weeks all green → full budget with rate caps")
    
    print("\nLaunch cadence management ready! ✓")

if __name__ == "__main__":
    demo_launch_cadence()




