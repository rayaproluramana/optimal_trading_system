#!/usr/bin/env python3
"""
Enhanced Tripwire Monitor
========================

Runs tripwires on actual daily dataset used for signals (after PIT joins, before PnL calc).
Includes guard for incomplete data and automatic issue creation.
"""

import logging
import pandas as pd
import numpy as np
from pathlib import Path
from typing import Dict, Any, Optional, Tuple
from datetime import datetime

# Import tripwire implementations
from core_functionality.tripwires.placebo import placebo_tripwire
from core_functionality.tripwires.extra_lag import extra_lag_tripwire
from core_functionality.tripwires.jackknife import jackknife_tripwire

logger = logging.getLogger(__name__)


class EnhancedTripwireMonitor:
    """Enhanced tripwire monitor with real data integration."""
    
    def __init__(self, pilot_tag: str):
        """Initialize with pilot tag."""
        self.pilot_tag = pilot_tag
        self.artifacts_dir = Path("artifacts/pilot/phase1/tripwires")
        self.artifacts_dir.mkdir(parents=True, exist_ok=True)
        
        logger.info(f"Enhanced Tripwire Monitor initialized for {pilot_tag}")
    
    def run_tripwires_on_daily_data(self, date: str, features_df: pd.DataFrame, 
                                   returns_df: pd.DataFrame, predictions_df: pd.DataFrame) -> Dict[str, Any]:
        """
        Run tripwires on actual daily dataset used for signals.
        
        Args:
            date: Trading date (YYYY-MM-DD)
            features_df: Features after PIT joins, before PnL calc
            returns_df: Actual returns
            predictions_df: Model predictions
            
        Returns:
            Tripwire results with guard status
        """
        logger.info(f"🔍 Running tripwires on daily data for {date}")
        
        results = {
            "date": date,
            "pilot_tag": self.pilot_tag,
            "data_shape": {
                "features": features_df.shape if features_df is not None else None,
                "returns": returns_df.shape if returns_df is not None else None,
                "predictions": predictions_df.shape if predictions_df is not None else None
            },
            "tripwires": {},
            "guard_status": "INCOMPLETE",
            "issues": []
        }
        
        # Check data availability
        if features_df is None or returns_df is None or predictions_df is None:
            results["issues"].append({
                "type": "missing_data",
                "severity": "critical",
                "message": "Missing required data for tripwire monitoring",
                "timestamp": datetime.now().isoformat()
            })
            results["guard_status"] = "INCOMPLETE"
            return results
        
        # Check data sufficiency
        min_samples = 100
        if len(features_df) < min_samples or len(returns_df) < min_samples or len(predictions_df) < min_samples:
            results["issues"].append({
                "type": "insufficient_data",
                "severity": "warning",
                "message": f"Insufficient samples ({len(features_df)} < {min_samples})",
                "timestamp": datetime.now().isoformat()
            })
            results["guard_status"] = "INCOMPLETE"
            return results
        
        # Run placebo tripwire
        try:
            placebo_result = placebo_tripwire(
                features=features_df,
                returns=returns_df,
                predictions=predictions_df,
                significance_threshold=0.05
            )
            results["tripwires"]["placebo"] = {
                "passed": placebo_result["passed"],
                "pvalue": placebo_result.get("correlation_pvalue", np.nan),
                "triggered": placebo_result.get("overall_triggered", False),
                "test_performed": placebo_result.get("test_performed", False)
            }
        except Exception as e:
            logger.error(f"Placebo tripwire failed: {e}")
            results["tripwires"]["placebo"] = {
                "passed": False,
                "pvalue": np.nan,
                "triggered": True,
                "test_performed": False,
                "error": str(e)
            }
            results["issues"].append({
                "type": "tripwire_error",
                "severity": "critical",
                "message": f"Placebo tripwire error: {str(e)}",
                "timestamp": datetime.now().isoformat()
            })
        
        # Run extra lag tripwire
        try:
            extra_lag_result = extra_lag_tripwire(
                features=features_df,
                returns=returns_df,
                predictions=predictions_df,
                lag_days=1,
                performance_threshold=0.1
            )
            results["tripwires"]["extra_lag"] = {
                "passed": extra_lag_result["passed"],
                "degradation": extra_lag_result.get("correlation_degradation", np.nan),
                "triggered": extra_lag_result.get("overall_triggered", False),
                "test_performed": extra_lag_result.get("test_performed", False)
            }
        except Exception as e:
            logger.error(f"Extra lag tripwire failed: {e}")
            results["tripwires"]["extra_lag"] = {
                "passed": False,
                "degradation": np.nan,
                "triggered": True,
                "test_performed": False,
                "error": str(e)
            }
            results["issues"].append({
                "type": "tripwire_error",
                "severity": "critical",
                "message": f"Extra lag tripwire error: {str(e)}",
                "timestamp": datetime.now().isoformat()
            })
        
        # Run jackknife tripwire
        try:
            jackknife_result = jackknife_tripwire(
                features=features_df,
                returns=returns_df,
                predictions=predictions_df,
                n_subsets=10,
                stability_threshold=0.2
            )
            results["tripwires"]["jackknife"] = {
                "passed": jackknife_result["passed"],
                "cv": jackknife_result.get("correlation_cv", np.nan),
                "triggered": jackknife_result.get("overall_triggered", False),
                "test_performed": jackknife_result.get("test_performed", False)
            }
        except Exception as e:
            logger.error(f"Jackknife tripwire failed: {e}")
            results["tripwires"]["jackknife"] = {
                "passed": False,
                "cv": np.nan,
                "triggered": True,
                "test_performed": False,
                "error": str(e)
            }
            results["issues"].append({
                "type": "tripwire_error",
                "severity": "critical",
                "message": f"Jackknife tripwire error: {str(e)}",
                "timestamp": datetime.now().isoformat()
            })
        
        # Determine guard status
        tripwire_results = results["tripwires"]
        
        # Check for NaN values or "no data"
        has_nans = any(
            np.isnan(tripwire_results[tripwire].get("pvalue", np.nan)) or
            np.isnan(tripwire_results[tripwire].get("degradation", np.nan)) or
            np.isnan(tripwire_results[tripwire].get("cv", np.nan))
            for tripwire in ["placebo", "extra_lag", "jackknife"]
        )
        
        # Check for any tripwire > 0
        any_triggered = any(
            tripwire_results[tripwire].get("triggered", False)
            for tripwire in ["placebo", "extra_lag", "jackknife"]
        )
        
        if has_nans or not all(tripwire_results[tripwire].get("test_performed", False) for tripwire in ["placebo", "extra_lag", "jackknife"]):
            results["guard_status"] = "INCOMPLETE"
            results["issues"].append({
                "type": "incomplete_test",
                "severity": "warning",
                "message": "Tripwire tests incomplete - missing data or NaN values",
                "timestamp": datetime.now().isoformat()
            })
        elif any_triggered:
            results["guard_status"] = "FAIL"
            results["issues"].append({
                "type": "tripwire_violation",
                "severity": "critical",
                "message": "Tripwire violation detected - potential data leakage",
                "timestamp": datetime.now().isoformat()
            })
        else:
            results["guard_status"] = "PASS"
        
        # Save tripwire snapshot
        self._save_tripwire_snapshot(date, results, features_df, returns_df, predictions_df)
        
        # Auto-create issue if needed
        if results["guard_status"] in ["INCOMPLETE", "FAIL"]:
            self._create_auto_issue(date, results)
        
        logger.info(f"✅ Tripwires completed for {date}: {results['guard_status']}")
        return results
    
    def _save_tripwire_snapshot(self, date: str, results: Dict[str, Any], 
                               features_df: pd.DataFrame, returns_df: pd.DataFrame, 
                               predictions_df: pd.DataFrame) -> None:
        """Save tripwire snapshot for reproducibility."""
        try:
            snapshot_file = self.artifacts_dir / f"tripwire_snapshot_{date}.parquet"
            
            # Create snapshot DataFrame
            snapshot_data = {
                "date": [date] * len(features_df),
                "pilot_tag": [self.pilot_tag] * len(features_df),
                "guard_status": [results["guard_status"]] * len(features_df)
            }
            
            # Add tripwire results
            for tripwire_name, tripwire_result in results["tripwires"].items():
                snapshot_data[f"{tripwire_name}_passed"] = [tripwire_result.get("passed", False)] * len(features_df)
                snapshot_data[f"{tripwire_name}_triggered"] = [tripwire_result.get("triggered", False)] * len(features_df)
            
            snapshot_df = pd.DataFrame(snapshot_data)
            
            # Add sample of actual data (first 100 rows for debugging)
            if len(features_df) > 0:
                sample_features = features_df.head(100)
                sample_returns = returns_df.head(100) if len(returns_df) > 0 else pd.Series()
                sample_predictions = predictions_df.head(100) if len(predictions_df) > 0 else pd.Series()
                
                snapshot_df = pd.concat([snapshot_df, sample_features], axis=1)
                if len(sample_returns) > 0:
                    snapshot_df["actual_returns"] = sample_returns
                if len(sample_predictions) > 0:
                    snapshot_df["predictions"] = sample_predictions
            
            snapshot_df.to_parquet(snapshot_file)
            logger.info(f"📊 Tripwire snapshot saved to {snapshot_file}")
            
        except Exception as e:
            logger.error(f"Failed to save tripwire snapshot: {e}")
    
    def _create_auto_issue(self, date: str, results: Dict[str, Any]) -> None:
        """Auto-create issue for tripwire problems."""
        try:
            issues_dir = Path("artifacts/pilot/phase1/issues")
            issues_dir.mkdir(parents=True, exist_ok=True)
            
            issue_file = issues_dir / f"tripwire_issue_{date}.json"
            
            issue = {
                "date": date,
                "pilot_tag": self.pilot_tag,
                "type": "tripwire_issue",
                "severity": "critical" if results["guard_status"] == "FAIL" else "warning",
                "status": "open",
                "created_at": datetime.now().isoformat(),
                "description": f"Tripwire guard status: {results['guard_status']}",
                "details": results,
                "auto_created": True
            }
            
            import json
            with open(issue_file, 'w') as f:
                json.dump(issue, f, indent=2)
            
            logger.warning(f"🚨 Auto-created issue: {issue_file}")
            
        except Exception as e:
            logger.error(f"Failed to create auto-issue: {e}")


def main():
    """Test the enhanced tripwire monitor."""
    monitor = EnhancedTripwireMonitor("pilot-20251017")
    
    # Create sample data
    np.random.seed(42)
    n_samples = 200
    
    features_df = pd.DataFrame({
        'feature1': np.random.randn(n_samples),
        'feature2': np.random.randn(n_samples),
        'feature3': np.random.randn(n_samples)
    })
    
    returns_df = pd.Series(np.random.randn(n_samples) * 0.02)
    predictions_df = pd.Series(np.random.randn(n_samples) * 0.02)
    
    # Run tripwires
    results = monitor.run_tripwires_on_daily_data("2025-10-17", features_df, returns_df, predictions_df)
    
    print(f"Guard Status: {results['guard_status']}")
    print(f"Issues: {len(results['issues'])}")
    for issue in results['issues']:
        print(f"  - {issue['type']}: {issue['message']}")


if __name__ == "__main__":
    main()


















