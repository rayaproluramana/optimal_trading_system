#!/usr/bin/env python3
"""
Pilot Success Gates Monitor
==========================

Monitors all pilot success gates as specified in the Phase 1 GO plan:
- Tripwires: placebo/extra-lag/jackknife = 0
- Offset variability: Sharpe IQR ≤ 0.25× median; win-rate IQR ≤ 5pp
- Cost monotonicity: PnL(cost×2) ≤ PnL(cost×1) ≤ PnL(cost×0.5)
- Capacity: breakeven ≥ 2.5% ADV (Tier-1 sleeve)
- Holdout honesty: OOS Sharpe ≥ 60% of IS; IR sign matches
- Ops SLOs: run success ≥ 0.99; data freshness < 24h on trading days
- Determinism: bit-identical metrics on replay with the same manifest
"""

import json
import logging
import sys
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple

# Add project root to path
sys.path.append(str(Path(__file__).parent.parent))

# Import tripwire implementations
from core_functionality.tripwires.placebo import placebo_tripwire
from core_functionality.tripwires.extra_lag import extra_lag_tripwire
from core_functionality.tripwires.jackknife import jackknife_tripwire

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


class PilotSuccessGatesMonitor:
    """Monitors all pilot success gates."""
    
    def __init__(self, config_path: str = "config/phase1_pilot_config.yaml"):
        """Initialize with pilot configuration."""
        self.config_path = config_path
        self.config = self._load_config()
        self.success_gates = self.config["pilot"]["success_gates"]
        
        # Gate results storage
        self.gate_results = {
            "tripwires": {},
            "offset_variability": {},
            "cost_monotonicity": {},
            "capacity": {},
            "holdout_honesty": {},
            "ops_slos": {},
            "determinism": {}
        }
        
        logger.info("Pilot Success Gates Monitor initialized")
    
    def _load_config(self) -> Dict[str, Any]:
        """Load pilot configuration."""
        try:
            import yaml
            with open(self.config_path, 'r') as f:
                return yaml.safe_load(f)
        except Exception as e:
            logger.error(f"Failed to load config: {e}")
            raise
    
    def monitor_all_gates(self, daily_data: Dict[str, Any]) -> Dict[str, Any]:
        """Monitor all success gates for a given day."""
        logger.info("🔍 Monitoring all pilot success gates...")
        
        gate_results = {}
        
        # 1. Tripwires
        gate_results["tripwires"] = self._monitor_tripwires(daily_data)
        
        # 2. Offset Variability
        gate_results["offset_variability"] = self._monitor_offset_variability(daily_data)
        
        # 3. Cost Monotonicity
        gate_results["cost_monotonicity"] = self._monitor_cost_monotonicity(daily_data)
        
        # 4. Capacity
        gate_results["capacity"] = self._monitor_capacity(daily_data)
        
        # 5. Holdout Honesty
        gate_results["holdout_honesty"] = self._monitor_holdout_honesty(daily_data)
        
        # 6. Ops SLOs
        gate_results["ops_slos"] = self._monitor_ops_slos(daily_data)
        
        # 7. Determinism
        gate_results["determinism"] = self._monitor_determinism(daily_data)
        
        # Overall assessment
        gate_results["overall"] = self._assess_overall_gates(gate_results)
        
        # Store results
        self.gate_results = gate_results
        
        logger.info(f"Gate monitoring complete: {gate_results['overall']['status']}")
        return gate_results
    
    def _monitor_tripwires(self, daily_data: Dict[str, Any]) -> Dict[str, Any]:
        """Monitor tripwire gates."""
        logger.info("🔍 Monitoring tripwires...")
        
        gates = self.success_gates["tripwires"]
        results = {}
        
        try:
            # Get features, returns, and predictions from daily data
            features = daily_data.get("features")
            returns = daily_data.get("returns")
            predictions = daily_data.get("predictions")
            
            if features is None or returns is None or predictions is None:
                return {
                    "status": "error",
                    "message": "Missing required data for tripwire monitoring",
                    "passed": False
                }
            
            # Placebo tripwire
            placebo_result = placebo_tripwire(
                features=features,
                returns=returns,
                predictions=predictions,
                significance_threshold=0.05
            )
            results["placebo"] = {
                "passed": placebo_result["passed"],
                "pvalue": placebo_result.get("correlation_pvalue", 0),
                "threshold": gates["placebo_threshold"],
                "triggered": placebo_result.get("overall_triggered", False)
            }
            
            # Extra lag tripwire
            extra_lag_result = extra_lag_tripwire(
                features=features,
                returns=returns,
                predictions=predictions,
                lag_days=1,
                performance_threshold=0.1
            )
            results["extra_lag"] = {
                "passed": extra_lag_result["passed"],
                "degradation": extra_lag_result.get("correlation_degradation", 0),
                "threshold": gates["extra_lag_threshold"],
                "triggered": extra_lag_result.get("overall_triggered", False)
            }
            
            # Jackknife tripwire
            jackknife_result = jackknife_tripwire(
                features=features,
                returns=returns,
                predictions=predictions,
                n_subsets=10,
                stability_threshold=0.2
            )
            results["jackknife"] = {
                "passed": jackknife_result["passed"],
                "cv": jackknife_result.get("correlation_cv", 0),
                "threshold": gates["jackknife_threshold"],
                "triggered": jackknife_result.get("overall_triggered", False)
            }
            
            # Overall tripwire assessment
            all_passed = all([
                results["placebo"]["passed"],
                results["extra_lag"]["passed"],
                results["jackknife"]["passed"]
            ])
            
            return {
                "status": "success",
                "passed": all_passed,
                "results": results,
                "message": "All tripwires passed" if all_passed else "Tripwire violations detected"
            }
            
        except Exception as e:
            logger.error(f"Tripwire monitoring failed: {e}")
            return {
                "status": "error",
                "message": str(e),
                "passed": False
            }
    
    def _monitor_offset_variability(self, daily_data: Dict[str, Any]) -> Dict[str, Any]:
        """Monitor offset variability gates."""
        logger.info("🔍 Monitoring offset variability...")
        
        gates = self.success_gates["offset_variability"]
        results = {}
        
        try:
            # Get offset variability data
            offset_data = daily_data.get("offset_variability", {})
            
            if not offset_data:
                return {
                    "status": "error",
                    "message": "Missing offset variability data",
                    "passed": False
                }
            
            # Check Sharpe IQR
            sharpe_iqr = offset_data.get("sharpe_iqr", 0)
            sharpe_median = offset_data.get("sharpe_median", 1.0)
            sharpe_threshold = gates["sharpe_iqr_factor_max"] * sharpe_median
            
            results["sharpe_iqr"] = {
                "value": sharpe_iqr,
                "threshold": sharpe_threshold,
                "passed": sharpe_iqr <= sharpe_threshold
            }
            
            # Check win-rate IQR
            winrate_iqr = offset_data.get("winrate_iqr", 0)
            winrate_threshold = gates["winrate_iqr_pct_max"]
            
            results["winrate_iqr"] = {
                "value": winrate_iqr,
                "threshold": winrate_threshold,
                "passed": winrate_iqr <= winrate_threshold
            }
            
            # Overall assessment
            all_passed = results["sharpe_iqr"]["passed"] and results["winrate_iqr"]["passed"]
            
            return {
                "status": "success",
                "passed": all_passed,
                "results": results,
                "message": "Offset variability within limits" if all_passed else "Offset variability exceeded"
            }
            
        except Exception as e:
            logger.error(f"Offset variability monitoring failed: {e}")
            return {
                "status": "error",
                "message": str(e),
                "passed": False
            }
    
    def _monitor_cost_monotonicity(self, daily_data: Dict[str, Any]) -> Dict[str, Any]:
        """Monitor cost monotonicity gates."""
        logger.info("🔍 Monitoring cost monotonicity...")
        
        gates = self.success_gates["cost_monotonicity"]
        results = {}
        
        try:
            # Get cost monotonicity data
            cost_data = daily_data.get("cost_monotonicity", {})
            
            if not cost_data:
                return {
                    "status": "error",
                    "message": "Missing cost monotonicity data",
                    "passed": False
                }
            
            # Check PnL values for different cost multipliers
            multipliers = gates["test_multipliers"]
            pnl_values = []
            
            for multiplier in multipliers:
                pnl_key = f"pnl_{multiplier}x"
                pnl_value = cost_data.get(pnl_key, 0)
                pnl_values.append(pnl_value)
                results[pnl_key] = {
                    "value": pnl_value,
                    "multiplier": multiplier
                }
            
            # Check monotonicity: PnL(cost×2) ≤ PnL(cost×1) ≤ PnL(cost×0.5)
            monotonic = True
            if len(pnl_values) >= 3:
                # Check if PnL decreases as cost increases
                for i in range(len(pnl_values) - 1):
                    if pnl_values[i] < pnl_values[i + 1]:
                        monotonic = False
                        break
            
            results["monotonic"] = {
                "value": monotonic,
                "pnl_values": pnl_values,
                "passed": monotonic
            }
            
            return {
                "status": "success",
                "passed": monotonic,
                "results": results,
                "message": "Cost monotonicity maintained" if monotonic else "Cost monotonicity violated"
            }
            
        except Exception as e:
            logger.error(f"Cost monotonicity monitoring failed: {e}")
            return {
                "status": "error",
                "message": str(e),
                "passed": False
            }
    
    def _monitor_capacity(self, daily_data: Dict[str, Any]) -> Dict[str, Any]:
        """Monitor capacity gates."""
        logger.info("🔍 Monitoring capacity...")
        
        gates = self.success_gates["capacity"]
        results = {}
        
        try:
            # Get capacity data
            capacity_data = daily_data.get("capacity", {})
            
            if not capacity_data:
                return {
                    "status": "error",
                    "message": "Missing capacity data",
                    "passed": False
                }
            
            # Check breakeven capacity
            breakeven_capacity = capacity_data.get("breakeven_capacity", 0)
            breakeven_threshold = gates["breakeven_min_pct_adv"]
            
            results["breakeven_capacity"] = {
                "value": breakeven_capacity,
                "threshold": breakeven_threshold,
                "passed": breakeven_capacity >= breakeven_threshold
            }
            
            # Check Tier-1 sleeve if specified
            if gates.get("tier1_sleeve", False):
                tier1_capacity = capacity_data.get("tier1_capacity", 0)
                results["tier1_capacity"] = {
                    "value": tier1_capacity,
                    "threshold": breakeven_threshold,
                    "passed": tier1_capacity >= breakeven_threshold
                }
            
            # Overall assessment
            all_passed = results["breakeven_capacity"]["passed"]
            if "tier1_capacity" in results:
                all_passed = all_passed and results["tier1_capacity"]["passed"]
            
            return {
                "status": "success",
                "passed": all_passed,
                "results": results,
                "message": "Capacity requirements met" if all_passed else "Capacity requirements not met"
            }
            
        except Exception as e:
            logger.error(f"Capacity monitoring failed: {e}")
            return {
                "status": "error",
                "message": str(e),
                "passed": False
            }
    
    def _monitor_holdout_honesty(self, daily_data: Dict[str, Any]) -> Dict[str, Any]:
        """Monitor holdout honesty gates."""
        logger.info("🔍 Monitoring holdout honesty...")
        
        gates = self.success_gates["holdout_honesty"]
        results = {}
        
        try:
            # Get holdout honesty data
            holdout_data = daily_data.get("holdout_honesty", {})
            
            if not holdout_data:
                return {
                    "status": "error",
                    "message": "Missing holdout honesty data",
                    "passed": False
                }
            
            # Check OOS Sharpe ratio vs IS
            is_sharpe = holdout_data.get("is_sharpe", 0)
            oos_sharpe = holdout_data.get("oos_sharpe", 0)
            sharpe_ratio = oos_sharpe / is_sharpe if is_sharpe > 0 else 0
            sharpe_threshold = gates["oos_sharpe_min_ratio_vs_is"]
            
            results["sharpe_ratio"] = {
                "is_sharpe": is_sharpe,
                "oos_sharpe": oos_sharpe,
                "ratio": sharpe_ratio,
                "threshold": sharpe_threshold,
                "passed": sharpe_ratio >= sharpe_threshold
            }
            
            # Check IR sign match
            is_ir = holdout_data.get("is_ir", 0)
            oos_ir = holdout_data.get("oos_ir", 0)
            ir_sign_match = (is_ir >= 0) == (oos_ir >= 0)
            
            results["ir_sign_match"] = {
                "is_ir": is_ir,
                "oos_ir": oos_ir,
                "sign_match": ir_sign_match,
                "passed": ir_sign_match
            }
            
            # Overall assessment
            all_passed = results["sharpe_ratio"]["passed"] and results["ir_sign_match"]["passed"]
            
            return {
                "status": "success",
                "passed": all_passed,
                "results": results,
                "message": "Holdout honesty maintained" if all_passed else "Holdout honesty violated"
            }
            
        except Exception as e:
            logger.error(f"Holdout honesty monitoring failed: {e}")
            return {
                "status": "error",
                "message": str(e),
                "passed": False
            }
    
    def _monitor_ops_slos(self, daily_data: Dict[str, Any]) -> Dict[str, Any]:
        """Monitor ops SLOs."""
        logger.info("🔍 Monitoring ops SLOs...")
        
        gates = self.success_gates["ops_slos"]
        results = {}
        
        try:
            # Get ops SLO data
            ops_data = daily_data.get("ops_slos", {})
            
            if not ops_data:
                return {
                    "status": "error",
                    "message": "Missing ops SLO data",
                    "passed": False
                }
            
            # Check run success rate
            run_success_rate = ops_data.get("run_success_rate", 0)
            run_success_threshold = gates["run_success_min"]
            
            results["run_success"] = {
                "value": run_success_rate,
                "threshold": run_success_threshold,
                "passed": run_success_rate >= run_success_threshold
            }
            
            # Check data freshness
            data_freshness_hours = ops_data.get("data_freshness_hours", 0)
            data_freshness_threshold = gates["data_freshness_max_hours"]
            
            results["data_freshness"] = {
                "value": data_freshness_hours,
                "threshold": data_freshness_threshold,
                "passed": data_freshness_hours <= data_freshness_threshold
            }
            
            # Overall assessment
            all_passed = results["run_success"]["passed"] and results["data_freshness"]["passed"]
            
            return {
                "status": "success",
                "passed": all_passed,
                "results": results,
                "message": "Ops SLOs met" if all_passed else "Ops SLOs violated"
            }
            
        except Exception as e:
            logger.error(f"Ops SLOs monitoring failed: {e}")
            return {
                "status": "error",
                "message": str(e),
                "passed": False
            }
    
    def _monitor_determinism(self, daily_data: Dict[str, Any]) -> Dict[str, Any]:
        """Monitor determinism gates."""
        logger.info("🔍 Monitoring determinism...")
        
        gates = self.success_gates["determinism"]
        results = {}
        
        try:
            # Get determinism data
            determinism_data = daily_data.get("determinism", {})
            
            if not determinism_data:
                return {
                    "status": "error",
                    "message": "Missing determinism data",
                    "passed": False
                }
            
            # Check bit-identical metrics
            bit_identical = determinism_data.get("bit_identical", False)
            results["bit_identical"] = {
                "value": bit_identical,
                "required": gates["require_bit_identical"],
                "passed": bit_identical == gates["require_bit_identical"]
            }
            
            # Check manifest immutability
            manifest_immutable = determinism_data.get("manifest_immutable", False)
            results["manifest_immutable"] = {
                "value": manifest_immutable,
                "required": gates["manifest_immutability"],
                "passed": manifest_immutable == gates["manifest_immutability"]
            }
            
            # Overall assessment
            all_passed = results["bit_identical"]["passed"] and results["manifest_immutable"]["passed"]
            
            return {
                "status": "success",
                "passed": all_passed,
                "results": results,
                "message": "Determinism maintained" if all_passed else "Determinism violated"
            }
            
        except Exception as e:
            logger.error(f"Determinism monitoring failed: {e}")
            return {
                "status": "error",
                "message": str(e),
                "passed": False
            }
    
    def _assess_overall_gates(self, gate_results: Dict[str, Any]) -> Dict[str, Any]:
        """Assess overall gate status."""
        gate_names = [
            "tripwires", "offset_variability", "cost_monotonicity",
            "capacity", "holdout_honesty", "ops_slos", "determinism"
        ]
        
        passed_gates = 0
        total_gates = len(gate_names)
        
        for gate_name in gate_names:
            if gate_results.get(gate_name, {}).get("passed", False):
                passed_gates += 1
        
        pass_rate = passed_gates / total_gates if total_gates > 0 else 0
        
        # Overall status
        if pass_rate >= 0.8:  # 80% gates must pass
            status = "PASS"
        elif pass_rate >= 0.6:  # 60% gates pass
            status = "WARNING"
        else:
            status = "FAIL"
        
        return {
            "status": status,
            "passed_gates": passed_gates,
            "total_gates": total_gates,
            "pass_rate": pass_rate,
            "passed": pass_rate >= 0.8
        }
    
    def generate_gate_report(self) -> Dict[str, Any]:
        """Generate comprehensive gate report."""
        report = {
            "timestamp": datetime.now().isoformat(),
            "gate_results": self.gate_results,
            "summary": {
                "overall_status": self.gate_results.get("overall", {}).get("status", "UNKNOWN"),
                "pass_rate": self.gate_results.get("overall", {}).get("pass_rate", 0),
                "passed_gates": self.gate_results.get("overall", {}).get("passed_gates", 0),
                "total_gates": self.gate_results.get("overall", {}).get("total_gates", 0)
            }
        }
        
        return report


def main():
    """Main entry point for testing."""
    monitor = PilotSuccessGatesMonitor()
    
    # Test with sample data
    sample_data = {
        "features": None,  # Would be actual features in real usage
        "returns": None,   # Would be actual returns in real usage
        "predictions": None,  # Would be actual predictions in real usage
        "offset_variability": {
            "sharpe_iqr": 0.15,
            "sharpe_median": 1.2,
            "winrate_iqr": 3.0
        },
        "cost_monotonicity": {
            "pnl_0.5x": 0.12,
            "pnl_1.0x": 0.10,
            "pnl_2.0x": 0.08
        },
        "capacity": {
            "breakeven_capacity": 3.0
        },
        "holdout_honesty": {
            "is_sharpe": 1.2,
            "oos_sharpe": 0.8,
            "is_ir": 0.5,
            "oos_ir": 0.3
        },
        "ops_slos": {
            "run_success_rate": 0.995,
            "data_freshness_hours": 12
        },
        "determinism": {
            "bit_identical": True,
            "manifest_immutable": True
        }
    }
    
    # Monitor gates
    results = monitor.monitor_all_gates(sample_data)
    
    # Generate report
    report = monitor.generate_gate_report()
    
    # Print results
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()


















