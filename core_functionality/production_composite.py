"""
PRODUCTION-READY COMPOSITE SIGNAL BUILDER
Configurable weighting strategies with IC-based optimization.
"""

import pandas as pd
import numpy as np
import logging
from typing import Dict, Any, List, Tuple, Optional
from datetime import datetime
import warnings

warnings.filterwarnings("ignore")
logger = logging.getLogger(__name__)


class ProductionCompositeBuilder:
    """
    Production-ready composite signal builder with:
    - Multiple weighting strategies (equal_weight, ic_weight, rank_ic_weight)
    - IC-based optimization with shrinkage
    - Performance monitoring
    - Health checks
    """
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.composite_config = config.get("composite", {})
        
        # Composite parameters
        self.method = self.composite_config.get("method", "equal_weight")
        self.include_patterns = self.composite_config.get("include_patterns", True)
        self.include_volume = self.composite_config.get("include_volume", True)
        self.ic_lookback = self.composite_config.get("ic_lookback", 252)  # 1 year
        self.shrinkage_factor = self.composite_config.get("shrinkage_factor", 0.1)
        
        # Performance monitoring
        self.performance_stats = {}
        
        logger.info(f"ProductionCompositeBuilder initialized with method: {self.method}")
    
    def build_composite_signals(self, df: pd.DataFrame, returns_col: str = "ret_fwd_1d") -> pd.DataFrame:
        """
        Build composite signals using the configured method.
        
        Args:
            df: DataFrame with features and returns
            returns_col: Column name for forward returns
            
        Returns:
            DataFrame with composite signals
        """
        if df.empty:
            logger.warning("Empty DataFrame provided to build_composite_signals")
            return df
        
        logger.info(f"Building composite signals for {len(df)} rows using method: {self.method}")
        
        result = df.copy()
        
        # Get feature columns
        feature_columns = self._get_feature_columns(result)
        logger.info(f"Found {len(feature_columns)} feature columns")
        
        if not feature_columns:
            logger.warning("No feature columns found, returning original DataFrame")
            return result
        
        # Calculate composite signals based on method
        if self.method == "equal_weight":
            result = self._build_equal_weight_composite(result, feature_columns)
        elif self.method == "ic_weight":
            result = self._build_ic_weight_composite(result, feature_columns, returns_col)
        elif self.method == "rank_ic_weight":
            result = self._build_rank_ic_weight_composite(result, feature_columns, returns_col)
        else:
            logger.warning(f"Unknown method {self.method}, falling back to equal_weight")
            result = self._build_equal_weight_composite(result, feature_columns)
        
        # Apply health checks
        result = self._apply_health_checks(result)
        
        logger.info(f"Composite signals built successfully")
        return result
    
    def _get_feature_columns(self, df: pd.DataFrame) -> List[str]:
        """Get feature columns based on configuration."""
        all_columns = list(df.columns)
        
        # Exclude non-feature columns
        exclude_patterns = [
            "symbol", "date", "ret_fwd", "returns", "close", "open", "high", "low", "volume",
            "sector", "filter", "selected", "alpha", "composite", "enhanced"
        ]
        
        feature_columns = []
        for col in all_columns:
            if not any(pattern in col.lower() for pattern in exclude_patterns):
                # Include technical indicators and patterns
                if any(indicator in col.lower() for indicator in [
                    "rsi", "macd", "bb", "sma", "ema", "adx", "dmi", "cci", "mfi", 
                    "obv", "vpt", "keltner", "pivot", "golden", "death", "vol_breakout", 
                    "squeeze", "cup_handle", "double", "triangle", "flag", "pennant",
                    "morning_star", "evening_star", "three_white", "three_black", "harami"
                ]):
                    feature_columns.append(col)
        
        # Apply pattern and volume filters
        if not self.include_patterns:
            feature_columns = [col for col in feature_columns if not any(
                pattern in col.lower() for pattern in [
                    "cup_handle", "double", "triangle", "flag", "pennant",
                    "morning_star", "evening_star", "three_white", "three_black", "harami"
                ]
            )]
        
        if not self.include_volume:
            feature_columns = [col for col in feature_columns if not any(
                vol_indicator in col.lower() for vol_indicator in [
                    "obv", "vpt", "mfi", "vol_breakout", "volume"
                ]
            )]
        
        return feature_columns
    
    def _coerce_numeric_block(self, df: pd.DataFrame, cols: List[str]) -> pd.DataFrame:
        """Coerce columns to numeric block safely."""
        X = df[cols].apply(pd.to_numeric, errors="coerce").astype("float64")
        # sanitize infinities & zeros in std
        X = X.replace([np.inf, -np.inf], np.nan)
        return X

    def _zscore_block(self, X: pd.DataFrame) -> pd.DataFrame:
        """Apply z-score normalization safely."""
        mu = X.mean(skipna=True)
        sd = X.std(skipna=True).replace(0.0, np.nan)
        Z = (X - mu) / sd
        return Z

    def _build_equal_weight_composite(self, df: pd.DataFrame, feature_columns: List[str]) -> pd.DataFrame:
        """Build equal-weight composite signal."""
        result = df.copy()
        
        if not feature_columns:
            raise ValueError("No features for composite")
        
        # Coerce to numeric block safely
        X = self._coerce_numeric_block(result, feature_columns)
        
        # Apply z-score normalization
        Z = self._zscore_block(X)
        
        # Calculate composite
        comp = Z.mean(axis=1, skipna=True)
        
        # Guard: kill any residual inf/object
        comp = pd.to_numeric(comp, errors="coerce").astype("float64")
        comp = comp.replace([np.inf, -np.inf], np.nan)
        
        # Check and rescale if needed
        std = float(np.nanstd(comp))
        if std > 2.0:
            logger.warning("Composite signal too wide: std=%.6f > 2.0", std)
            # one-shot rescale if needed
            if std and std > 2.0:
                comp = comp / std
                logger.info("Composite rescale complete: std=%.3f", float(np.nanstd(comp)))
        
        result["ta_composite"] = comp
        
        # Calculate individual feature contributions for monitoring
        for col in feature_columns:
            if col in result.columns:
                result[f"{col}_contribution"] = Z[col] / len(feature_columns)
        
        logger.info(f"Equal-weight composite built with {len(feature_columns)} features")
        return result
    
    def _build_ic_weight_composite(self, df: pd.DataFrame, feature_columns: List[str], returns_col: str) -> pd.DataFrame:
        """Build IC-weighted composite signal."""
        result = df.copy()
        
        if returns_col not in result.columns:
            logger.warning(f"Returns column {returns_col} not found, falling back to equal weight")
            return self._build_equal_weight_composite(df, feature_columns)
        
        # Calculate rolling IC for each feature
        ic_weights = {}
        for col in feature_columns:
            if col in result.columns:
                ic_values = self._calculate_rolling_ic(result[col], result[returns_col])
                # Use mean IC as weight with shrinkage
                mean_ic = ic_values.abs().mean()
                ic_weights[col] = max(mean_ic, self.shrinkage_factor)
        
        # Normalize weights
        total_weight = sum(ic_weights.values())
        if total_weight > 0:
            ic_weights = {k: v / total_weight for k, v in ic_weights.items()}
        else:
            # Fallback to equal weights
            ic_weights = {col: 1.0 / len(feature_columns) for col in feature_columns}
        
        # Calculate IC-weighted composite
        composite_values = pd.Series(0.0, index=result.index)
        for col, weight in ic_weights.items():
            if col in result.columns:
                composite_values += result[col].fillna(0) * weight
        
        result["ta_composite"] = composite_values
        
        # Store IC weights for monitoring
        self.performance_stats["ic_weights"] = ic_weights
        
        logger.info(f"IC-weighted composite built with weights: {ic_weights}")
        return result
    
    def _build_rank_ic_weight_composite(self, df: pd.DataFrame, feature_columns: List[str], returns_col: str) -> pd.DataFrame:
        """Build rank IC-weighted composite signal."""
        result = df.copy()
        
        if returns_col not in result.columns:
            logger.warning(f"Returns column {returns_col} not found, falling back to equal weight")
            return self._build_equal_weight_composite(df, feature_columns)
        
        # Calculate rolling rank IC for each feature
        rank_ic_weights = {}
        for col in feature_columns:
            if col in result.columns:
                rank_ic_values = self._calculate_rolling_rank_ic(result[col], result[returns_col])
                # Use mean rank IC as weight with shrinkage
                mean_rank_ic = rank_ic_values.abs().mean()
                rank_ic_weights[col] = max(mean_rank_ic, self.shrinkage_factor)
        
        # Normalize weights
        total_weight = sum(rank_ic_weights.values())
        if total_weight > 0:
            rank_ic_weights = {k: v / total_weight for k, v in rank_ic_weights.items()}
        else:
            # Fallback to equal weights
            rank_ic_weights = {col: 1.0 / len(feature_columns) for col in feature_columns}
        
        # Calculate rank IC-weighted composite
        composite_values = pd.Series(0.0, index=result.index)
        for col, weight in rank_ic_weights.items():
            if col in result.columns:
                composite_values += result[col].fillna(0) * weight
        
        result["ta_composite"] = composite_values
        
        # Store rank IC weights for monitoring
        self.performance_stats["rank_ic_weights"] = rank_ic_weights
        
        logger.info(f"Rank IC-weighted composite built with weights: {rank_ic_weights}")
        return result
    
    def _calculate_rolling_ic(self, signal: pd.Series, returns: pd.Series, window: int = None) -> pd.Series:
        """Calculate rolling Information Coefficient."""
        if window is None:
            window = self.ic_lookback
        
        # Align signal and returns
        aligned_data = pd.concat([signal, returns], axis=1).dropna()
        if len(aligned_data) < window:
            return pd.Series(0.0, index=signal.index)
        
        ic_values = []
        for i in range(window, len(aligned_data)):
            signal_window = aligned_data.iloc[i-window:i, 0]
            returns_window = aligned_data.iloc[i-window:i, 1]
            
            if len(signal_window.dropna()) > 10:  # Need sufficient data
                ic = signal_window.corr(returns_window)
                ic_values.append(ic if not pd.isna(ic) else 0.0)
            else:
                ic_values.append(0.0)
        
        # Pad with zeros for the initial window
        ic_series = pd.Series([0.0] * window + ic_values, index=aligned_data.index)
        
        # Reindex to original signal index
        return ic_series.reindex(signal.index, fill_value=0.0)
    
    def _calculate_rolling_rank_ic(self, signal: pd.Series, returns: pd.Series, window: int = None) -> pd.Series:
        """Calculate rolling rank-based Information Coefficient."""
        if window is None:
            window = self.ic_lookback
        
        # Align signal and returns
        aligned_data = pd.concat([signal, returns], axis=1).dropna()
        if len(aligned_data) < window:
            return pd.Series(0.0, index=signal.index)
        
        rank_ic_values = []
        for i in range(window, len(aligned_data)):
            signal_window = aligned_data.iloc[i-window:i, 0]
            returns_window = aligned_data.iloc[i-window:i, 1]
            
            if len(signal_window.dropna()) > 10:  # Need sufficient data
                # Convert to ranks
                signal_ranks = signal_window.rank()
                returns_ranks = returns_window.rank()
                
                rank_ic = signal_ranks.corr(returns_ranks)
                rank_ic_values.append(rank_ic if not pd.isna(rank_ic) else 0.0)
            else:
                rank_ic_values.append(0.0)
        
        # Pad with zeros for the initial window
        rank_ic_series = pd.Series([0.0] * window + rank_ic_values, index=aligned_data.index)
        
        # Reindex to original signal index
        return rank_ic_series.reindex(signal.index, fill_value=0.0)
    
    def _apply_health_checks(self, df: pd.DataFrame) -> pd.DataFrame:
        """Apply health checks to the composite signal."""
        result = df.copy()
        
        if "ta_composite" not in result.columns:
            logger.warning("No ta_composite column found for health checks")
            return result
        
        composite = result["ta_composite"]
        
        # Check composite scale
        composite_std = composite.std()
        if composite_std < 0.2:
            logger.warning(f"Composite signal too narrow: std={composite_std:.3f} < 0.2")
        elif composite_std > 2.0:
            logger.warning(f"Composite signal too wide: std={composite_std:.3f} > 2.0")
        else:
            logger.info(f"Composite signal scale OK: std={composite_std:.3f}")
        
        # Check for NaN values
        nan_count = composite.isna().sum()
        if nan_count > 0:
            logger.warning(f"Composite signal has {nan_count} NaN values")
            result["ta_composite"] = composite.fillna(0)
        
        # Check for infinite values
        inf_count = np.isinf(composite).sum()
        if inf_count > 0:
            logger.warning(f"Composite signal has {inf_count} infinite values")
            result["ta_composite"] = composite.replace([np.inf, -np.inf], 0)
        
        # Store health check results
        self.performance_stats["health_checks"] = {
            "composite_std": composite_std,
            "nan_count": nan_count,
            "inf_count": inf_count
        }
        
        return result
    
    def get_performance_stats(self) -> Dict[str, Any]:
        """Get performance statistics."""
        return self.performance_stats.copy()



