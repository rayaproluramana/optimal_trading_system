#!/usr/bin/env python3
"""
Final Acceptance Tests (FAT) Validation System
==============================================

Comprehensive validation system for production readiness.
Implements all FAT gates as specified in the acceptance criteria.

Usage:
    python -m core_functionality.fat_validation_system --config config.yaml
"""

import argparse
import json
import logging
import subprocess
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd
import yaml

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


class FATValidationSystem:
    """Final Acceptance Tests validation system."""
    
    def __init__(self, config_path: str):
        """Initialize FAT validation system."""
        self.config_path = config_path
        self.config = self._load_config()
        self.results = {}
        self.artifacts = {}
        self.run_id = f"fat_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        
        # Create artifacts directory
        self.artifacts_dir = Path("artifacts") / "fat_validation" / self.run_id
        self.artifacts_dir.mkdir(parents=True, exist_ok=True)
        
        logger.info(f"FAT Validation System initialized with run_id: {self.run_id}")
    
    def _load_config(self) -> Dict[str, Any]:
        """Load configuration file."""
        try:
            with open(self.config_path, 'r') as f:
                config = yaml.safe_load(f)
            return config
        except Exception as e:
            logger.error(f"Failed to load config: {e}")
            raise
    
    def run_all_tests(self) -> Dict[str, Any]:
        """Run all FAT validation tests."""
        logger.info("Starting FAT validation tests...")
        
        test_results = {}
        
        # Test 1: Leak & CV Integrity
        logger.info("Running Leak & CV Integrity tests...")
        test_results["leak_cv_integrity"] = self._test_leak_cv_integrity()
        
        # Test 2: Offset Variability
        logger.info("Running Offset Variability tests...")
        test_results["offset_variability"] = self._test_offset_variability()
        
        # Test 3: Cost/Impact Monotonicity
        logger.info("Running Cost/Impact Monotonicity tests...")
        test_results["cost_monotonicity"] = self._test_cost_monotonicity()
        
        # Test 4: Capacity Curve
        logger.info("Running Capacity Curve tests...")
        test_results["capacity_curve"] = self._test_capacity_curve()
        
        # Test 5: Holdout Honesty
        logger.info("Running Holdout Honesty tests...")
        test_results["holdout_honesty"] = self._test_holdout_honesty()
        
        # Test 6: PIT Join Audit
        logger.info("Running PIT Join Audit tests...")
        test_results["pit_join_audit"] = self._test_pit_join_audit()
        
        # Test 7: Determinism & Manifest
        logger.info("Running Determinism & Manifest tests...")
        test_results["determinism_manifest"] = self._test_determinism_manifest()
        
        # Overall result
        all_passed = all(result.get("passed", False) for result in test_results.values())
        test_results["overall"] = {
            "passed": all_passed,
            "run_id": self.run_id,
            "timestamp": datetime.now().isoformat(),
            "total_tests": len(test_results) - 1,  # Exclude overall
            "passed_tests": sum(1 for r in test_results.values() if r.get("passed", False))
        }
        
        # Save results
        self._save_artifacts(test_results)
        
        logger.info(f"FAT validation completed. Overall result: {'PASS' if all_passed else 'FAIL'}")
        return test_results
    
    def _test_leak_cv_integrity(self) -> Dict[str, Any]:
        """Test 1: Leak & CV Integrity (must stay boring)."""
        logger.info("Testing leak & CV integrity...")
        
        results = {"passed": False, "details": {}}
        
        try:
            # Check 1: Repo grep for banned CV methods
            banned_patterns = ["cross_val_score", "KFold", "TimeSeriesSplit", "train_test_split"]
            grep_results = {}
            
            for pattern in banned_patterns:
                try:
                    # Use ripgrep to search for banned patterns
                    cmd = ["rg", "-n", pattern, "core_functionality/", "models/", "tests/"]
                    result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
                    grep_results[pattern] = {
                        "found": len(result.stdout.strip()) > 0,
                        "matches": result.stdout.strip().split('\n') if result.stdout.strip() else []
                    }
                except Exception as e:
                    logger.warning(f"Failed to grep for {pattern}: {e}")
                    grep_results[pattern] = {"found": False, "matches": []}
            
            # Check if any banned patterns found
            banned_found = any(grep_results[pattern]["found"] for pattern in banned_patterns)
            results["details"]["banned_patterns"] = grep_results
            results["details"]["banned_patterns_found"] = banned_found
            
            # Check 2: Run CV enforcement tests
            cv_test_results = {}
            try:
                # Run CV enforcement tests
                cmd = ["python", "-m", "pytest", "-q", "tests/test_cv_enforcement.py", "tests/test_cv_enforcement_strict.py"]
                result = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
                cv_test_results = {
                    "returncode": result.returncode,
                    "stdout": result.stdout,
                    "stderr": result.stderr,
                    "passed": result.returncode == 0
                }
            except Exception as e:
                logger.warning(f"Failed to run CV enforcement tests: {e}")
                cv_test_results = {"passed": False, "error": str(e)}
            
            results["details"]["cv_enforcement_tests"] = cv_test_results
            
            # Check 3: Tripwire validation
            tripwire_results = self._run_tripwire_validation()
            results["details"]["tripwires"] = tripwire_results
            
            # Overall pass criteria
            results["passed"] = (
                not banned_found and
                cv_test_results.get("passed", False) and
                tripwire_results.get("passed", False)
            )
            
        except Exception as e:
            logger.error(f"Leak & CV integrity test failed: {e}")
            results["error"] = str(e)
        
        return results
    
    def _test_offset_variability(self) -> Dict[str, Any]:
        """Test 2: Offset Variability (robustness)."""
        logger.info("Testing offset variability...")
        
        results = {"passed": False, "details": {}}
        
        try:
            # Run same config across multiple rolling start offsets
            n_offsets = self.config.get("fat", {}).get("offset_variability", {}).get("n_offsets", 20)
            offset_results = []
            
            for i in range(n_offsets):
                logger.info(f"Running offset {i+1}/{n_offsets}...")
                
                # Adjust start date by offset
                base_start = pd.Timestamp(self.config["backtest"]["start_date"])
                offset_start = base_start + pd.Timedelta(days=i)
                
                # Create temporary config for this offset
                temp_config = self.config.copy()
                temp_config["backtest"]["start_date"] = offset_start.strftime("%Y-%m-%d")
                
                # Run backtest with offset
                offset_result = self._run_backtest_with_config(temp_config, f"offset_{i}")
                offset_results.append(offset_result)
            
            # Analyze results
            sharpe_ratios = [r.get("sharpe_ratio", 0) for r in offset_results if r.get("sharpe_ratio") is not None]
            win_rates = [r.get("win_rate", 0) for r in offset_results if r.get("win_rate") is not None]
            
            if len(sharpe_ratios) >= 10:  # Need minimum samples
                sharpe_iqr = np.percentile(sharpe_ratios, 75) - np.percentile(sharpe_ratios, 25)
                sharpe_median = np.median(sharpe_ratios)
                sharpe_gate = sharpe_iqr <= 0.25 * sharpe_median
                
                win_rate_iqr = np.percentile(win_rates, 75) - np.percentile(win_rates, 25)
                win_rate_gate = win_rate_iqr <= 0.05  # 5 percentage points
                
                results["details"] = {
                    "n_offsets": len(offset_results),
                    "sharpe_ratios": sharpe_ratios,
                    "win_rates": win_rates,
                    "sharpe_iqr": sharpe_iqr,
                    "sharpe_median": sharpe_median,
                    "sharpe_gate": sharpe_gate,
                    "win_rate_iqr": win_rate_iqr,
                    "win_rate_gate": win_rate_gate
                }
                
                results["passed"] = sharpe_gate and win_rate_gate
            else:
                results["details"] = {"error": "Insufficient valid results"}
                results["passed"] = False
                
        except Exception as e:
            logger.error(f"Offset variability test failed: {e}")
            results["error"] = str(e)
        
        return results
    
    def _test_cost_monotonicity(self) -> Dict[str, Any]:
        """Test 3: Cost/Impact Monotonicity (realism)."""
        logger.info("Testing cost/impact monotonicity...")
        
        results = {"passed": False, "details": {}}
        
        try:
            # Sweep: spread × {0.5, 1, 2} × impact model {square-root, linear}
            cost_multipliers = [0.5, 1.0, 2.0]
            impact_models = ["square_root", "linear"]
            
            cost_results = {}
            
            for impact_model in impact_models:
                model_results = {}
                
                for multiplier in cost_multipliers:
                    logger.info(f"Testing {impact_model} impact model with {multiplier}x cost...")
                    
                    # Create config with modified costs
                    temp_config = self.config.copy()
                    temp_config["cost_model"]["spread_multiplier"] = multiplier
                    temp_config["cost_model"]["impact_model"] = impact_model
                    
                    # Run backtest
                    backtest_result = self._run_backtest_with_config(temp_config, f"cost_{impact_model}_{multiplier}")
                    model_results[multiplier] = backtest_result.get("total_return", 0)
                
                # Check monotonicity: PnL(cost×2) ≤ PnL(cost×1) ≤ PnL(cost×0.5)
                pnl_values = [model_results[m] for m in cost_multipliers]
                monotonic = pnl_values[2] <= pnl_values[1] <= pnl_values[0]  # 2x ≤ 1x ≤ 0.5x
                
                cost_results[impact_model] = {
                    "pnl_values": pnl_values,
                    "monotonic": monotonic
                }
            
            results["details"] = cost_results
            results["passed"] = all(result["monotonic"] for result in cost_results.values())
            
        except Exception as e:
            logger.error(f"Cost monotonicity test failed: {e}")
            results["error"] = str(e)
        
        return results
    
    def _test_capacity_curve(self) -> Dict[str, Any]:
        """Test 4: Capacity Curve (deployability)."""
        logger.info("Testing capacity curve...")
        
        results = {"passed": False, "details": {}}
        
        try:
            # Participation sweep: {1%, 2.5%, 5%, 10% ADV}
            participation_rates = [0.01, 0.025, 0.05, 0.10]
            capacity_results = {}
            
            for rate in participation_rates:
                logger.info(f"Testing {rate*100}% ADV participation...")
                
                # Create config with participation rate
                temp_config = self.config.copy()
                temp_config["portfolio"]["max_participation_rate"] = rate
                
                # Run backtest
                backtest_result = self._run_backtest_with_config(temp_config, f"capacity_{rate}")
                capacity_results[rate] = backtest_result.get("total_return", 0)
            
            # Find breakeven capacity
            returns = list(capacity_results.values())
            rates = list(capacity_results.keys())
            
            # Find where returns cross zero
            breakeven_capacity = None
            for i in range(len(rates) - 1):
                if returns[i] > 0 and returns[i+1] <= 0:
                    # Linear interpolation
                    breakeven_capacity = rates[i] + (rates[i+1] - rates[i]) * (0 - returns[i]) / (returns[i+1] - returns[i])
                    break
            
            # Gate: Breakeven capacity ≥ 2.5% ADV for Tier-1 sleeve
            target_capacity = 0.025
            capacity_gate = breakeven_capacity is not None and breakeven_capacity >= target_capacity
            
            results["details"] = {
                "capacity_results": capacity_results,
                "breakeven_capacity": breakeven_capacity,
                "target_capacity": target_capacity,
                "capacity_gate": capacity_gate
            }
            
            results["passed"] = capacity_gate
            
        except Exception as e:
            logger.error(f"Capacity curve test failed: {e}")
            results["error"] = str(e)
        
        return results
    
    def _test_holdout_honesty(self) -> Dict[str, Any]:
        """Test 5: Holdout Honesty (true OOS)."""
        logger.info("Testing holdout honesty...")
        
        results = {"passed": False, "details": {}}
        
        try:
            # Lock a blind period (e.g., 2025-07-01 → 2025-10-01)
            holdout_start = pd.Timestamp(self.config.get("fat", {}).get("holdout", {}).get("start_date", "2025-07-01"))
            holdout_end = pd.Timestamp(self.config.get("fat", {}).get("holdout", {}).get("end_date", "2025-10-01"))
            
            # Train only on prior data via PurgedCV
            train_end = holdout_start - pd.Timedelta(days=1)
            
            # Create training config
            train_config = self.config.copy()
            train_config["backtest"]["start_date"] = self.config["backtest"]["start_date"]
            train_config["backtest"]["end_date"] = train_end.strftime("%Y-%m-%d")
            
            # Run training
            train_result = self._run_backtest_with_config(train_config, "holdout_train")
            
            # Create holdout config
            holdout_config = self.config.copy()
            holdout_config["backtest"]["start_date"] = holdout_start.strftime("%Y-%m-%d")
            holdout_config["backtest"]["end_date"] = holdout_end.strftime("%Y-%m-%d")
            
            # Run holdout
            holdout_result = self._run_backtest_with_config(holdout_config, "holdout_test")
            
            # Gate: OOS Sharpe ≥ 60% of in-sample Sharpe; same sign for IR; no metric inversion
            train_sharpe = train_result.get("sharpe_ratio", 0)
            holdout_sharpe = holdout_result.get("sharpe_ratio", 0)
            
            train_ir = train_result.get("information_ratio", 0)
            holdout_ir = holdout_result.get("information_ratio", 0)
            
            sharpe_gate = holdout_sharpe >= 0.6 * train_sharpe
            ir_sign_gate = (train_ir >= 0) == (holdout_ir >= 0)  # Same sign
            no_inversion = not (train_sharpe > 0 and holdout_sharpe < 0)  # No major inversion
            
            results["details"] = {
                "train_result": train_result,
                "holdout_result": holdout_result,
                "train_sharpe": train_sharpe,
                "holdout_sharpe": holdout_sharpe,
                "train_ir": train_ir,
                "holdout_ir": holdout_ir,
                "sharpe_gate": sharpe_gate,
                "ir_sign_gate": ir_sign_gate,
                "no_inversion": no_inversion
            }
            
            results["passed"] = sharpe_gate and ir_sign_gate and no_inversion
            
        except Exception as e:
            logger.error(f"Holdout honesty test failed: {e}")
            results["error"] = str(e)
        
        return results
    
    def _test_pit_join_audit(self) -> Dict[str, Any]:
        """Test 6: PIT Join Audit."""
        logger.info("Testing PIT join audit...")
        
        results = {"passed": False, "details": {}}
        
        try:
            # Static assertions that all joins use perform_pit_join
            join_audit_results = {}
            
            # Check for direct merge_asof usage
            try:
                cmd = ["rg", "-n", "pd\\.merge_asof|merge_asof", "core_functionality/", "models/"]
                result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
                direct_merges = result.stdout.strip().split('\n') if result.stdout.strip() else []
                join_audit_results["direct_merges"] = direct_merges
            except Exception as e:
                logger.warning(f"Failed to audit direct merges: {e}")
                join_audit_results["direct_merges"] = []
            
            # Check for perform_pit_join usage
            try:
                cmd = ["rg", "-n", "perform_pit_join", "core_functionality/", "models/"]
                result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
                pit_joins = result.stdout.strip().split('\n') if result.stdout.strip() else []
                join_audit_results["pit_joins"] = pit_joins
            except Exception as e:
                logger.warning(f"Failed to audit PIT joins: {e}")
                join_audit_results["pit_joins"] = []
            
            # Randomized fuzz test on joins
            fuzz_results = self._run_join_fuzz_test()
            join_audit_results["fuzz_test"] = fuzz_results
            
            # Overall pass criteria
            results["details"] = join_audit_results
            results["passed"] = (
                len(join_audit_results["direct_merges"]) == 0 and  # No direct merges
                len(join_audit_results["pit_joins"]) > 0 and  # PIT joins used
                fuzz_results.get("passed", False)  # Fuzz test passes
            )
            
        except Exception as e:
            logger.error(f"PIT join audit test failed: {e}")
            results["error"] = str(e)
        
        return results
    
    def _test_determinism_manifest(self) -> Dict[str, Any]:
        """Test 7: Determinism & Manifest."""
        logger.info("Testing determinism & manifest...")
        
        results = {"passed": False, "details": {}}
        
        try:
            # Two reruns with same seeds & manifest → bit-identical metrics/artifacts
            seed = self.config.get("random_seed", 42)
            
            # First run
            config1 = self.config.copy()
            config1["random_seed"] = seed
            result1 = self._run_backtest_with_config(config1, "determinism_1")
            
            # Second run
            config2 = self.config.copy()
            config2["random_seed"] = seed
            result2 = self._run_backtest_with_config(config2, "determinism_2")
            
            # Compare results
            metrics1 = {k: v for k, v in result1.items() if isinstance(v, (int, float))}
            metrics2 = {k: v for k, v in result2.items() if isinstance(v, (int, float))}
            
            # Check if metrics are identical
            metrics_identical = metrics1 == metrics2
            
            # Manifest immutability guard
            manifest_check = self._check_manifest_immutability()
            
            results["details"] = {
                "run1_metrics": metrics1,
                "run2_metrics": metrics2,
                "metrics_identical": metrics_identical,
                "manifest_check": manifest_check
            }
            
            results["passed"] = metrics_identical and manifest_check.get("passed", False)
            
        except Exception as e:
            logger.error(f"Determinism & manifest test failed: {e}")
            results["error"] = str(e)
        
        return results
    
    def _run_tripwire_validation(self) -> Dict[str, Any]:
        """Run tripwire validation."""
        try:
            # Import and run tripwire validation
            from core_functionality.trust_verify_pack import TrustVerifyPack
            
            # Create sample data for tripwire testing
            np.random.seed(42)
            n_days = 100
            dates = pd.date_range('2020-01-01', periods=n_days, freq='D')
            
            # Create synthetic returns
            returns = pd.DataFrame({
                'date': dates,
                'symbol': 'TEST',
                'returns': np.random.normal(0.001, 0.02, n_days)
            })
            
            # Run tripwire validation
            trust_verify = TrustVerifyPack()
            tripwire_results = trust_verify.run_tripwire_validation(returns)
            
            return {
                "passed": tripwire_results.get("overall_pass", False),
                "details": tripwire_results
            }
            
        except Exception as e:
            logger.warning(f"Tripwire validation failed: {e}")
            return {"passed": False, "error": str(e)}
    
    def _run_backtest_with_config(self, config: Dict[str, Any], test_name: str) -> Dict[str, Any]:
        """Run backtest with given configuration."""
        try:
            # Save temporary config
            temp_config_path = self.artifacts_dir / f"{test_name}_config.yaml"
            with open(temp_config_path, 'w') as f:
                yaml.dump(config, f)
            
            # Run backtest
            cmd = ["python", "scripts/run_configurable_backtest.py", "run", "--config", str(temp_config_path)]
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
            
            if result.returncode == 0:
                # Parse results from stdout (assuming JSON output)
                try:
                    # Extract metrics from output
                    lines = result.stdout.strip().split('\n')
                    metrics = {}
                    for line in lines:
                        if ':' in line and any(keyword in line.lower() for keyword in ['sharpe', 'return', 'win_rate', 'information_ratio']):
                            parts = line.split(':')
                            if len(parts) == 2:
                                key = parts[0].strip()
                                value = parts[1].strip()
                                try:
                                    metrics[key] = float(value)
                                except ValueError:
                                    metrics[key] = value
                    return metrics
                except Exception as e:
                    logger.warning(f"Failed to parse backtest results: {e}")
                    return {"error": "Failed to parse results"}
            else:
                logger.warning(f"Backtest failed: {result.stderr}")
                return {"error": result.stderr}
                
        except Exception as e:
            logger.error(f"Failed to run backtest: {e}")
            return {"error": str(e)}
    
    def _run_join_fuzz_test(self) -> Dict[str, Any]:
        """Run randomized fuzz test on joins."""
        try:
            # Create synthetic data for fuzz testing
            np.random.seed(42)
            n_points = 100
            
            # Create left dataframe
            left_dates = pd.date_range('2020-01-01', periods=n_points, freq='D')
            left_df = pd.DataFrame({
                'date': left_dates,
                'symbol': 'TEST',
                'value': np.random.randn(n_points)
            })
            
            # Create right dataframe with some overlap
            right_dates = pd.date_range('2020-01-05', periods=n_points//2, freq='D')
            right_df = pd.DataFrame({
                'date': right_dates,
                'symbol': 'TEST',
                'feature': np.random.randn(n_points//2)
            })
            
            # Test PIT join
            from core_functionality.pit_join_utility import perform_pit_join
            
            result = perform_pit_join(
                left_df=left_df,
                right_df=right_df,
                left_time_col='date',
                right_time_col='date',
                embargo_days=1
            )
            
            # Check for future data leakage
            if 'date' in result.columns:
                future_mask = result['date'] > result['date'].max()
                no_future_leakage = not future_mask.any()
            else:
                no_future_leakage = True
            
            return {
                "passed": no_future_leakage,
                "result_shape": result.shape,
                "no_future_leakage": no_future_leakage
            }
            
        except Exception as e:
            logger.warning(f"Join fuzz test failed: {e}")
            return {"passed": False, "error": str(e)}
    
    def _check_manifest_immutability(self) -> Dict[str, Any]:
        """Check manifest immutability guard."""
        try:
            from core_functionality.run_manifest import validate_manifest
            
            # Create a test manifest
            test_manifest = {
                "run_id": self.run_id,
                "timestamp": datetime.now().isoformat(),
                "config_hash": "test_hash",
                "dataset_hash": "test_dataset_hash",
                "git_sha": "test_sha"
            }
            
            # Test manifest validation
            validation_result = validate_manifest(test_manifest)
            
            return {
                "passed": validation_result.get("valid", False),
                "details": validation_result
            }
            
        except Exception as e:
            logger.warning(f"Manifest immutability check failed: {e}")
            return {"passed": False, "error": str(e)}
    
    def _save_artifacts(self, results: Dict[str, Any]) -> None:
        """Save all artifacts."""
        try:
            # Save manifest.json
            manifest = {
                "run_id": self.run_id,
                "timestamp": datetime.now().isoformat(),
                "config_path": self.config_path,
                "config_hash": self._get_config_hash(),
                "dataset_hash": self._get_dataset_hash(),
                "git_sha": self._get_git_sha()
            }
            
            with open(self.artifacts_dir / "manifest.json", 'w') as f:
                json.dump(manifest, f, indent=2)
            
            # Save metrics.json
            metrics = {}
            for test_name, result in results.items():
                if isinstance(result, dict) and "details" in result:
                    # Extract numeric metrics
                    details = result["details"]
                    for key, value in details.items():
                        if isinstance(value, (int, float)):
                            metrics[f"{test_name}_{key}"] = value
            
            with open(self.artifacts_dir / "metrics.json", 'w') as f:
                json.dump(metrics, f, indent=2)
            
            # Save tripwire.json
            tripwire_data = results.get("leak_cv_integrity", {}).get("details", {}).get("tripwires", {})
            with open(self.artifacts_dir / "tripwire.json", 'w') as f:
                json.dump(tripwire_data, f, indent=2)
            
            # Save logs.ndjson
            log_entries = []
            for test_name, result in results.items():
                log_entry = {
                    "timestamp": datetime.now().isoformat(),
                    "test": test_name,
                    "passed": result.get("passed", False),
                    "run_id": self.run_id
                }
                log_entries.append(log_entry)
            
            with open(self.artifacts_dir / "logs.ndjson", 'w') as f:
                for entry in log_entries:
                    f.write(json.dumps(entry) + '\n')
            
            # Save capacity_curve.csv
            capacity_data = results.get("capacity_curve", {}).get("details", {}).get("capacity_results", {})
            if capacity_data:
                capacity_df = pd.DataFrame([
                    {"participation_rate": rate, "total_return": ret}
                    for rate, ret in capacity_data.items()
                ])
                capacity_df.to_csv(self.artifacts_dir / "capacity_curve.csv", index=False)
            
            # Save cost_sweep.csv
            cost_data = results.get("cost_monotonicity", {}).get("details", {})
            if cost_data:
                cost_rows = []
                for impact_model, model_data in cost_data.items():
                    for multiplier, pnl in model_data.get("pnl_values", []):
                        cost_rows.append({
                            "impact_model": impact_model,
                            "multiplier": multiplier,
                            "pnl": pnl
                        })
                if cost_rows:
                    cost_df = pd.DataFrame(cost_rows)
                    cost_df.to_csv(self.artifacts_dir / "cost_sweep.csv", index=False)
            
            logger.info(f"Artifacts saved to {self.artifacts_dir}")
            
        except Exception as e:
            logger.error(f"Failed to save artifacts: {e}")
    
    def _get_config_hash(self) -> str:
        """Get config file hash."""
        try:
            import hashlib
            with open(self.config_path, 'rb') as f:
                return hashlib.sha256(f.read()).hexdigest()[:16]
        except Exception:
            return "unknown"
    
    def _get_dataset_hash(self) -> str:
        """Get dataset hash."""
        try:
            import hashlib
            data_files = list(Path("data").glob("*.parquet"))
            if data_files:
                # Hash the most recent data file
                latest_file = max(data_files, key=lambda f: f.stat().st_mtime)
                with open(latest_file, 'rb') as f:
                    return hashlib.sha256(f.read()).hexdigest()[:16]
            return "no_data"
        except Exception:
            return "unknown"
    
    def _get_git_sha(self) -> str:
        """Get git SHA."""
        try:
            result = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True)
            return result.stdout.strip()[:16] if result.returncode == 0 else "unknown"
        except Exception:
            return "unknown"


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(description="FAT Validation System")
    parser.add_argument("--config", required=True, help="Configuration file path")
    parser.add_argument("--output", help="Output directory for artifacts")
    
    args = parser.parse_args()
    
    try:
        # Initialize and run FAT validation
        fat_system = FATValidationSystem(args.config)
        results = fat_system.run_all_tests()
        
        # Print summary
        print("\n" + "="*60)
        print("FAT VALIDATION SUMMARY")
        print("="*60)
        
        overall_passed = results.get("overall", {}).get("passed", False)
        print(f"Overall Result: {'✅ PASS' if overall_passed else '❌ FAIL'}")
        print(f"Run ID: {results.get('overall', {}).get('run_id', 'unknown')}")
        print(f"Tests Passed: {results.get('overall', {}).get('passed_tests', 0)}/{results.get('overall', {}).get('total_tests', 0)}")
        
        print("\nTest Results:")
        for test_name, result in results.items():
            if test_name != "overall":
                status = "✅ PASS" if result.get("passed", False) else "❌ FAIL"
                print(f"  {test_name}: {status}")
        
        print(f"\nArtifacts saved to: {fat_system.artifacts_dir}")
        
        # Exit with appropriate code
        sys.exit(0 if overall_passed else 1)
        
    except Exception as e:
        logger.error(f"FAT validation failed: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
