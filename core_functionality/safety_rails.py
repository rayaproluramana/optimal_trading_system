"""
SAFETY RAILS FOR PRODUCTION TRADING SYSTEM
Fast tests that catch regressions and ensure system integrity.
"""

import pandas as pd
import numpy as np
import logging
from typing import Dict, Any, List, Tuple, Optional
from datetime import datetime

logger = logging.getLogger(__name__)


class SafetyRails:
    """
    Safety rails for production trading system with comprehensive validation:
    - Naming/shape validation
    - Alpha bridge guarantees
    - Grid alignment checks
    - Selection invariants
    - Coverage gates
    - Composite bounds
    - Config I/O validation
    - Returns source validation
    """
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.validation_results = {}
        
    def validate_adx_dmi_shape(self, adx: pd.Series, di_plus: pd.Series, di_minus: pd.Series) -> bool:
        """Validate ADX/DMI naming and shape consistency."""
        try:
            # Check all are float Series
            assert isinstance(adx, pd.Series), "ADX must be a pandas Series"
            assert isinstance(di_plus, pd.Series), "DI+ must be a pandas Series"
            assert isinstance(di_minus, pd.Series), "DI- must be a pandas Series"
            
            # Check identical indexes
            assert adx.index.equals(di_plus.index), "ADX and DI+ must have identical indexes"
            assert adx.index.equals(di_minus.index), "ADX and DI- must have identical indexes"
            
            # Check numeric types
            assert pd.api.types.is_numeric_dtype(adx), "ADX must be numeric"
            assert pd.api.types.is_numeric_dtype(di_plus), "DI+ must be numeric"
            assert pd.api.types.is_numeric_dtype(di_minus), "DI- must be numeric"
            
            logger.debug("ADX/DMI shape validation passed")
            return True
            
        except AssertionError as e:
            logger.error(f"ADX/DMI shape validation failed: {e}")
            return False
    
    def validate_alpha_bridge(self, df: pd.DataFrame) -> Tuple[bool, str]:
        """Validate alpha bridge guarantees."""
        try:
            alpha_candidates = [
                self.config.get("alpha.source", "ta_composite"),
                "ta_composite", "final_signal", "phase1_1_signal"
            ]
            
            # Check if any alpha source exists
            alpha_col = next((c for c in alpha_candidates if c in df.columns), None)
            if not alpha_col:
                error_msg = f"No alpha source column found. Checked: {alpha_candidates}"
                logger.error(error_msg)
                return False, error_msg
            
            # Check alpha column has data
            alpha_data = df[alpha_col]
            if alpha_data.isna().all():
                error_msg = f"Alpha column {alpha_col} is all NaN"
                logger.error(error_msg)
                return False, error_msg
            
            logger.debug(f"Alpha bridge validation passed: using {alpha_col}")
            return True, alpha_col
            
        except Exception as e:
            error_msg = f"Alpha bridge validation failed: {e}"
            logger.error(error_msg)
            return False, error_msg
    
    def validate_grid_alignment(self, signals_df: pd.DataFrame, returns_df: pd.DataFrame) -> Tuple[bool, int]:
        """Validate grid alignment between signals and returns."""
        try:
            from core_functionality.calendar_utils import to_trade_date
            
            # Normalize dates on both sides
            signals_norm = signals_df.copy()
            returns_norm = returns_df.copy()
            
            if "date" in signals_norm.columns:
                signals_norm["date"] = to_trade_date(signals_norm["date"])
            if "date" in returns_norm.columns:
                returns_norm["date"] = to_trade_date(returns_norm["date"])
            
            # Check overlap
            signals_keys = set(zip(signals_norm["symbol"], signals_norm["date"]))
            returns_keys = set(zip(returns_norm["symbol"], returns_norm["date"]))
            overlap_keys = signals_keys & returns_keys
            overlap_count = len(overlap_keys)
            
            if overlap_count == 0:
                logger.error("Grid alignment validation failed: overlap_count = 0")
                return False, 0
            
            logger.debug(f"Grid alignment validation passed: overlap_count = {overlap_count}")
            return True, overlap_count
            
        except Exception as e:
            logger.error(f"Grid alignment validation failed: {e}")
            return False, 0
    
    def validate_selection_invariants(self, df: pd.DataFrame, daily_selection: pd.DataFrame) -> bool:
        """Validate selection invariants for dual-sided top-K."""
        try:
            selection_mode = self.config.get("selection.mode", "dual_sided_topk")
            top_k_per_side = self.config.get("selection.top_k_per_side", 5)
            allow_zero_exposure = self.config.get("risk.allow_zero_exposure", False)
            
            if selection_mode != "dual_sided_topk":
                logger.debug(f"Selection mode {selection_mode} - skipping dual-sided validation")
                return True
            
            # Check per-day counts
            daily_counts = daily_selection.groupby("date")["selected"].sum()
            
            if not allow_zero_exposure:
                zero_exposure_days = (daily_counts == 0).sum()
                if zero_exposure_days > 0:
                    logger.error(f"Selection invariant failed: {zero_exposure_days} days with zero exposure")
                    return False
            
            # Check minimum names per day
            min_names_per_day = self.config.get("selection.min_names_per_day", 3)
            low_count_days = (daily_counts < min_names_per_day).sum()
            if low_count_days > 0:
                logger.warning(f"Selection invariant warning: {low_count_days} days with < {min_names_per_day} names")
            
            logger.debug("Selection invariants validation passed")
            return True
            
        except Exception as e:
            logger.error(f"Selection invariants validation failed: {e}")
            return False
    
    def validate_coverage_gates(self, df: pd.DataFrame, feature_contract: List[str]) -> Tuple[bool, List[str]]:
        """Validate coverage gates for all features in contract."""
        try:
            min_coverage_pct = self.config.get("features.min_coverage_pct", 95.0)
            dropped_features = []
            
            for feature in feature_contract:
                if feature in df.columns:
                    coverage_pct = (df[feature].notna().sum() / len(df)) * 100
                    if coverage_pct < min_coverage_pct:
                        logger.warning(f"Coverage gate: dropping {feature} (coverage {coverage_pct:.1f}% < {min_coverage_pct}%)")
                        dropped_features.append(feature)
            
            if dropped_features:
                logger.info(f"Coverage gates: dropped {len(dropped_features)} features: {dropped_features}")
            
            logger.debug("Coverage gates validation passed")
            return True, dropped_features
            
        except Exception as e:
            logger.error(f"Coverage gates validation failed: {e}")
            return False, []
    
    def validate_composite_bounds(self, composite_series: pd.Series) -> bool:
        """Validate composite signal bounds."""
        try:
            std = composite_series.std(ddof=0)
            
            if not np.isfinite(std):
                logger.error("Composite bounds validation failed: std is not finite")
                return False
            
            if std < 0.2:
                logger.warning(f"Composite bounds warning: std={std:.3f} < 0.2 (too narrow)")
            elif std > 2.0:
                logger.warning(f"Composite bounds warning: std={std:.3f} > 2.0 (too wide)")
            else:
                logger.debug(f"Composite bounds validation passed: std={std:.3f}")
            
            return True
            
        except Exception as e:
            logger.error(f"Composite bounds validation failed: {e}")
            return False
    
    def validate_config_io(self, config: Dict[str, Any]) -> bool:
        """Validate config I/O round-trip."""
        try:
            # Test YAML round-trip
            import yaml
            import tempfile
            import os
            
            with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
                yaml.dump(config, f, default_flow_style=False)
                temp_path = f.name
            
            try:
                with open(temp_path, 'r', encoding='utf-8') as f:
                    loaded_config = yaml.safe_load(f)
                
                # Check key fields match
                key_fields = ["selection.mode", "alpha.source", "returns.source"]
                for field in key_fields:
                    keys = field.split('.')
                    original_val = config
                    loaded_val = loaded_config
                    
                    for key in keys:
                        original_val = original_val.get(key, None)
                        loaded_val = loaded_val.get(key, None)
                    
                    if original_val != loaded_val:
                        logger.error(f"Config I/O validation failed: {field} mismatch")
                        return False
                
                logger.debug("Config I/O validation passed")
                return True
                
            finally:
                os.unlink(temp_path)
                
        except Exception as e:
            logger.error(f"Config I/O validation failed: {e}")
            return False
    
    def validate_returns_source(self, config: Dict[str, Any], prices_df: pd.DataFrame) -> bool:
        """Validate returns source configuration."""
        try:
            returns_source = config.get("returns.source", "from_prices")
            parquet_path = config.get("returns.parquet_path", "data/returns.parquet")
            
            if returns_source == "from_parquet":
                import os
                if not os.path.exists(parquet_path):
                    logger.warning(f"Returns parquet missing at {parquet_path}; falling back to from_prices")
                    return True  # Soft warning, not failure
            elif returns_source == "from_prices":
                # Check if prices data is sufficient
                required_cols = ["symbol", "date", "close"]
                missing_cols = [col for col in required_cols if col not in prices_df.columns]
                if missing_cols:
                    logger.error(f"Returns source validation failed: missing columns {missing_cols}")
                    return False
            
            logger.debug(f"Returns source validation passed: {returns_source}")
            return True
            
        except Exception as e:
            logger.error(f"Returns source validation failed: {e}")
            return False
    
    def run_all_validations(self, 
                          df: pd.DataFrame, 
                          signals_df: pd.DataFrame = None, 
                          returns_df: pd.DataFrame = None,
                          daily_selection: pd.DataFrame = None,
                          feature_contract: List[str] = None) -> Dict[str, Any]:
        """Run all safety rail validations."""
        results = {
            "overall_passed": True,
            "validation_details": {}
        }
        
        try:
            # Alpha bridge validation
            alpha_valid, alpha_col = self.validate_alpha_bridge(df)
            results["validation_details"]["alpha_bridge"] = {
                "passed": alpha_valid,
                "alpha_column": alpha_col
            }
            if not alpha_valid:
                results["overall_passed"] = False
            
            # Grid alignment validation
            if signals_df is not None and returns_df is not None:
                grid_valid, overlap_count = self.validate_grid_alignment(signals_df, returns_df)
                results["validation_details"]["grid_alignment"] = {
                    "passed": grid_valid,
                    "overlap_count": overlap_count
                }
                if not grid_valid:
                    results["overall_passed"] = False
            
            # Selection invariants validation
            if daily_selection is not None:
                selection_valid = self.validate_selection_invariants(df, daily_selection)
                results["validation_details"]["selection_invariants"] = {
                    "passed": selection_valid
                }
                if not selection_valid:
                    results["overall_passed"] = False
            
            # Coverage gates validation
            if feature_contract is not None:
                coverage_valid, dropped_features = self.validate_coverage_gates(df, feature_contract)
                results["validation_details"]["coverage_gates"] = {
                    "passed": coverage_valid,
                    "dropped_features": dropped_features
                }
            
            # Composite bounds validation
            if "ta_composite" in df.columns:
                composite_valid = self.validate_composite_bounds(df["ta_composite"])
                results["validation_details"]["composite_bounds"] = {
                    "passed": composite_valid
                }
                if not composite_valid:
                    results["overall_passed"] = False
            
            # Config I/O validation
            config_valid = self.validate_config_io(self.config)
            results["validation_details"]["config_io"] = {
                "passed": config_valid
            }
            
            # Returns source validation
            returns_valid = self.validate_returns_source(self.config, df)
            results["validation_details"]["returns_source"] = {
                "passed": returns_valid
            }
            if not returns_valid:
                results["overall_passed"] = False
            
            logger.info(f"Safety rails validation completed: overall_passed={results['overall_passed']}")
            return results
            
        except Exception as e:
            logger.error(f"Safety rails validation failed with exception: {e}")
            results["overall_passed"] = False
            results["error"] = str(e)
            return results



