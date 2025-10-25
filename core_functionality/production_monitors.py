# core_functionality/production_monitors.py
import logging
import pandas as pd
import numpy as np
from datetime import datetime, date
from typing import Dict, Any, List, Tuple
import json
import os

logger = logging.getLogger(__name__)

class ProductionMonitors:
    """Production monitoring and alerting system for trading operations."""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.monitoring_config = config.get("monitoring", {})
        self.alerts_log = []
        
    def pre_flight_smoke_test(self, ta_signals: pd.DataFrame, returns_df: pd.DataFrame) -> Dict[str, Any]:
        """
        Pre-flight smoke test to validate system health before trading.
        
        Returns:
            Dict with test results and any alerts
        """
        results = {
            "timestamp": datetime.now().isoformat(),
            "tests_passed": 0,
            "tests_total": 5,
            "alerts": []
        }
        
        # Test 1: Overlap smoke test
        overlap_result = self._test_signals_returns_overlap(ta_signals, returns_df)
        results["overlap_test"] = overlap_result
        if overlap_result["passed"]:
            results["tests_passed"] += 1
        else:
            results["alerts"].extend(overlap_result["alerts"])
            
        # Test 2: Date sanity check
        date_result = self._test_date_sanity(ta_signals, returns_df)
        results["date_test"] = date_result
        if date_result["passed"]:
            results["tests_passed"] += 1
        else:
            results["alerts"].extend(date_result["alerts"])
            
        # Test 3: Returns sanity check
        returns_result = self._test_returns_sanity(returns_df)
        results["returns_test"] = returns_result
        if returns_result["passed"]:
            results["tests_passed"] += 1
        else:
            results["alerts"].extend(returns_result["alerts"])
            
        # Test 4: Selection coverage test
        selection_result = self._test_selection_coverage(ta_signals)
        results["selection_test"] = selection_result
        if selection_result["passed"]:
            results["tests_passed"] += 1
        else:
            results["alerts"].extend(selection_result["alerts"])
            
        # Test 5: Alpha bridge contract test
        alpha_result = self._test_alpha_bridge_contract(ta_signals)
        results["alpha_test"] = alpha_result
        if alpha_result["passed"]:
            results["tests_passed"] += 1
        else:
            results["alerts"].extend(alpha_result["alerts"])
            
        # Overall result
        results["overall_passed"] = results["tests_passed"] == results["tests_total"]
        
        if not results["overall_passed"]:
            logger.error(f"Pre-flight smoke test FAILED: {results['tests_passed']}/{results['tests_total']} tests passed")
            for alert in results["alerts"]:
                logger.error(f"ALERT: {alert}")
        else:
            logger.info(f"Pre-flight smoke test PASSED: {results['tests_passed']}/{results['tests_total']} tests passed")
            
        return results
    
    def _test_signals_returns_overlap(self, ta_signals: pd.DataFrame, returns_df: pd.DataFrame) -> Dict[str, Any]:
        """Test signals↔returns overlap and per-day selection coverage."""
        result = {"passed": False, "alerts": []}
        
        if ta_signals.empty or returns_df.empty:
            result["alerts"].append("Empty signals or returns DataFrames")
            return result
            
        # Check overlap
        sig_keys = set(map(tuple, ta_signals[["symbol","date"]].itertuples(index=False)))
        ret_keys = set(map(tuple, returns_df[["symbol","date"]].itertuples(index=False)))
        overlap_count = len(sig_keys & ret_keys)
        
        result["overlap_count"] = overlap_count
        result["signals_count"] = len(sig_keys)
        result["returns_count"] = len(ret_keys)
        
        if overlap_count == 0:
            result["alerts"].append(f"Zero overlap between signals ({len(sig_keys)}) and returns ({len(ret_keys)})")
            return result
            
        # Check per-day selection coverage
        if "selected" in ta_signals.columns:
            daily_stats = ta_signals.groupby("date").agg({
                "selected": ["sum", "count"],
                "symbol": "nunique"
            }).round(2)
            
            daily_stats.columns = ["selected_count", "total_count", "unique_symbols"]
            daily_stats["selection_rate"] = daily_stats["selected_count"] / daily_stats["total_count"]
            
            min_selected = daily_stats["selected_count"].min()
            min_names_per_day = self.config.get("min_names_per_day", 3)
            
            if min_selected < min_names_per_day:
                result["alerts"].append(f"Daily selection below threshold: min={min_selected}, required={min_names_per_day}")
                return result
                
            result["daily_stats"] = daily_stats.to_dict()
            
        result["passed"] = True
        return result
    
    def _test_date_sanity(self, ta_signals: pd.DataFrame, returns_df: pd.DataFrame) -> Dict[str, Any]:
        """Test date sanity - no 1970-01-01 dates, reasonable ranges."""
        result = {"passed": False, "alerts": []}
        
        earliest_allowed = self.monitoring_config.get("date_earliest_allowed", "2010-01-01")
        earliest_date = pd.to_datetime(earliest_allowed)
        
        for df_name, df in [("signals", ta_signals), ("returns", returns_df)]:
            if df.empty or "date" not in df.columns:
                continue
                
            date_col = df["date"]
            min_date = date_col.min()
            max_date = date_col.max()
            
            # Check for 1970-01-01 dates
            epoch_dates = (date_col == pd.Timestamp("1970-01-01")).sum()
            if epoch_dates > 0:
                result["alerts"].append(f"{df_name} has {epoch_dates} 1970-01-01 dates")
                
            # Check date range
            if min_date < earliest_date:
                result["alerts"].append(f"{df_name} earliest date {min_date} < {earliest_date}")
                
            result[f"{df_name}_date_range"] = {
                "min": str(min_date),
                "max": str(max_date),
                "epoch_dates": int(epoch_dates)
            }
            
        result["passed"] = len(result["alerts"]) == 0
        return result
    
    def _test_returns_sanity(self, returns_df: pd.DataFrame) -> Dict[str, Any]:
        """Test returns sanity - finite quantiles, reasonable outlier share."""
        result = {"passed": False, "alerts": []}
        
        if returns_df.empty:
            result["alerts"].append("Empty returns DataFrame")
            return result
            
        if "returns_1d" not in returns_df.columns:
            result["alerts"].append("No returns_1d column in returns DataFrame")
            return result
            
        returns_col = returns_df["returns_1d"].dropna()
        if len(returns_col) == 0:
            result["alerts"].append("All returns are NaN")
            return result
            
        # Check quantiles are finite
        try:
            q01, q50, q99 = returns_col.quantile([0.01, 0.50, 0.99])
            if not all(np.isfinite([q01, q50, q99])):
                result["alerts"].append("Returns quantiles are not finite")
                return result
                
            result["quantiles"] = {
                "q01": float(q01),
                "q50": float(q50), 
                "q99": float(q99)
            }
            
            # Check outlier share
            outlier_threshold = self.monitoring_config.get("outlier_warn_threshold", 0.5)
            outlier_share = (returns_col.abs() > 0.20).mean() * 100
            
            if outlier_share > outlier_threshold:
                result["alerts"].append(f"High outlier share: {outlier_share:.2f}% > {outlier_threshold}%")
                
            result["outlier_share"] = float(outlier_share)
            
        except Exception as e:
            result["alerts"].append(f"Returns analysis failed: {e}")
            return result
            
        result["passed"] = len(result["alerts"]) == 0
        return result
    
    def _test_selection_coverage(self, ta_signals: pd.DataFrame) -> Dict[str, Any]:
        """Test selection coverage meets minimum requirements."""
        result = {"passed": False, "alerts": []}
        
        if ta_signals.empty:
            result["alerts"].append("Empty signals DataFrame")
            return result
            
        min_names_per_day = self.config.get("min_names_per_day", 3)
        top_k_per_side = self.config.get("top_k_per_side", 5)
        
        # Check if we have enough symbols per day
        daily_symbols = ta_signals.groupby("date")["symbol"].nunique()
        min_daily_symbols = daily_symbols.min()
        
        if min_daily_symbols < min_names_per_day:
            result["alerts"].append(f"Daily symbols below threshold: min={min_daily_symbols}, required={min_names_per_day}")
            
        result["daily_symbol_stats"] = {
            "min": int(min_daily_symbols),
            "max": int(daily_symbols.max()),
            "mean": float(daily_symbols.mean())
        }
        
        result["passed"] = len(result["alerts"]) == 0
        return result
    
    def _test_alpha_bridge_contract(self, ta_signals: pd.DataFrame) -> Dict[str, Any]:
        """Test alpha bridge contract - required columns present."""
        result = {"passed": False, "alerts": []}
        
        required_columns = ["symbol", "date", "alpha", "selected"]
        missing_columns = [col for col in required_columns if col not in ta_signals.columns]
        
        if missing_columns:
            result["alerts"].append(f"Missing required columns: {missing_columns}")
            return result
            
        # Check alpha values are reasonable
        alpha_col = ta_signals["alpha"].dropna()
        if len(alpha_col) == 0:
            result["alerts"].append("All alpha values are NaN")
            return result
            
        alpha_range = alpha_col.max() - alpha_col.min()
        if alpha_range < 0.01:
            result["alerts"].append(f"Alpha range too small: {alpha_range:.4f}")
            
        result["alpha_stats"] = {
            "count": len(alpha_col),
            "range": float(alpha_range),
            "min": float(alpha_col.min()),
            "max": float(alpha_col.max())
        }
        
        result["passed"] = len(result["alerts"]) == 0
        return result
    
    def runtime_monitor(self, daily_stats: Dict[str, Any]) -> List[str]:
        """
        Runtime monitoring - check for breaches and generate alerts.
        
        Args:
            daily_stats: Dictionary with daily statistics
            
        Returns:
            List of alert messages
        """
        alerts = []
        
        # Check overlap count
        overlap_count = daily_stats.get("overlap_count", 0)
        overlap_warn_threshold = self.monitoring_config.get("overlap_warn_threshold", 0)
        
        if overlap_count <= overlap_warn_threshold:
            alerts.append(f"LOW OVERLAP: {overlap_count} <= {overlap_warn_threshold}")
            
        # Check coverage
        coverage_pct = daily_stats.get("coverage_pct", 0)
        coverage_threshold = self.monitoring_config.get("coverage_warn_threshold", 95.0)
        
        if coverage_pct < coverage_threshold:
            alerts.append(f"LOW COVERAGE: {coverage_pct:.1f}% < {coverage_threshold}%")
            
        # Check zero exposure
        allow_zero = self.config.get("risk", {}).get("allow_zero_exposure", False)
        zero_gross_days = daily_stats.get("zero_gross_days", 0)
        
        if not allow_zero and zero_gross_days > 0:
            alerts.append(f"ZERO EXPOSURE VIOLATION: {zero_gross_days} days with zero exposure")
            
        # Check date drift
        earliest_date = daily_stats.get("earliest_date")
        if earliest_date:
            earliest_allowed = self.monitoring_config.get("date_earliest_allowed", "2010-01-01")
            if pd.to_datetime(earliest_date) < pd.to_datetime(earliest_allowed):
                alerts.append(f"DATE DRIFT: {earliest_date} < {earliest_allowed}")
                
        # Check outliers
        outlier_share = daily_stats.get("outlier_share", 0)
        outlier_threshold = self.monitoring_config.get("outlier_warn_threshold", 0.5)
        
        if outlier_share > outlier_threshold:
            alerts.append(f"OUTLIER ALERT: {outlier_share:.2f}% > {outlier_threshold}%")
            
        return alerts
    
    def persist_artifacts(self, run_id: str, ta_signals: pd.DataFrame, 
                         alpha_returns: pd.DataFrame, exposure_summary: Dict[str, Any]) -> None:
        """Persist artifacts for audit and debugging."""
        artifacts_config = self.config.get("artifacts", {})
        
        if not artifacts_config.get("persist_signals", True):
            return
            
        artifacts_dir = f"artifacts/{run_id}"
        os.makedirs(artifacts_dir, exist_ok=True)
        
        try:
            # Persist filtered signals
            if artifacts_config.get("persist_signals", True) and not ta_signals.empty:
                signals_path = f"{artifacts_dir}/ta_signals_filtered.parquet"
                ta_signals.to_parquet(signals_path)
                logger.info(f"Persisted signals to {signals_path}")
                
            # Persist alpha with returns
            if artifacts_config.get("persist_alpha_returns", True) and not alpha_returns.empty:
                alpha_path = f"{artifacts_dir}/alpha_with_returns.parquet"
                alpha_returns.to_parquet(alpha_path)
                logger.info(f"Persisted alpha+returns to {alpha_path}")
                
            # Persist exposure summary
            if artifacts_config.get("persist_exposure_summary", True):
                exposure_path = f"{artifacts_dir}/exposure_summary.json"
                with open(exposure_path, 'w') as f:
                    json.dump(exposure_summary, f, indent=2)
                logger.info(f"Persisted exposure summary to {exposure_path}")
                
        except Exception as e:
            logger.error(f"Failed to persist artifacts: {e}")


def run_regression_tests() -> Dict[str, Any]:
    """Run minimal regression tests to ensure system stability."""
    results = {
        "timestamp": datetime.now().isoformat(),
        "tests_passed": 0,
        "tests_total": 4,
        "details": {}
    }
    
    try:
        # Test 1: to_trade_date idempotency
        from core_functionality.calendar_utils import to_trade_date
        
        test_dates = pd.Series([
            pd.Timestamp("2025-01-01"),
            pd.Timestamp("2025-01-02", tz="UTC"),
            pd.Timestamp("2025-01-03 12:00:00")
        ])
        
        once = to_trade_date(test_dates)
        twice = to_trade_date(once)
        
        idempotent = once.equals(twice)
        results["details"]["to_trade_date_idempotent"] = idempotent
        if idempotent:
            results["tests_passed"] += 1
            
        # Test 2: Alpha bridge contract
        from core_functionality.alpha_bridge import build_alpha, select_daily
        
        toy_data = pd.DataFrame({
            "symbol": ["A", "B"],
            "date": [pd.Timestamp("2025-01-01"), pd.Timestamp("2025-01-01")],
            "ta_composite": [0.1, -0.2]
        })
        
        alpha = build_alpha(toy_data, "ta_composite")
        toy_data["alpha"] = alpha
        
        selected = select_daily(toy_data, "dual_sided_topk", 1)
        required_cols = ["symbol", "date", "alpha", "selected"]
        has_required_cols = all(col in selected.columns for col in required_cols)
        
        results["details"]["alpha_bridge_contract"] = has_required_cols
        if has_required_cols:
            results["tests_passed"] += 1
            
        # Test 3: Dual-sided selector
        test_data = pd.DataFrame({
            "symbol": ["A", "B", "C", "D"],
            "date": [pd.Timestamp("2025-01-01")] * 4,
            "alpha": [0.3, 0.1, -0.1, -0.3]
        })
        
        selected = select_daily(test_data, "dual_sided_topk", 1)
        selected_count = selected["selected"].sum()
        
        # Should have 2 selected (1 long + 1 short)
        dual_sided_works = selected_count == 2
        results["details"]["dual_sided_selector"] = dual_sided_works
        if dual_sided_works:
            results["tests_passed"] += 1
            
        # Test 4: Safe merge robustness
        from core_functionality.calendar_utils import safe_merge
        
        L = pd.DataFrame({
            "symbol": ["A", "B"],
            "date": pd.to_datetime(["2025-01-01", "2025-01-02"]),
            "value": [1, 2]
        })
        
        R = pd.DataFrame({
            "symbol": ["A", "B"],
            "date": pd.to_datetime(["2025-01-01", "2025-01-02"], utc=True),
            "other": [10, 20]
        })
        
        merged = safe_merge(L, R, on=("symbol", "date"), how="inner")
        safe_merge_works = len(merged) == 2
        
        results["details"]["safe_merge_robust"] = safe_merge_works
        if safe_merge_works:
            results["tests_passed"] += 1
            
    except Exception as e:
        results["error"] = str(e)
        
    results["overall_passed"] = results["tests_passed"] == results["tests_total"]
    
    if results["overall_passed"]:
        logger.info(f"Regression tests PASSED: {results['tests_passed']}/{results['tests_total']}")
    else:
        logger.error(f"Regression tests FAILED: {results['tests_passed']}/{results['tests_total']}")
        
    return results



