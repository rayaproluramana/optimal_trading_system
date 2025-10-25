"""
RUNTIME TELEMETRY - ONE-LINERS IN LOGS
Comprehensive logging for production monitoring and debugging.
"""

import pandas as pd
import numpy as np
import logging
from typing import Dict, Any, List, Optional
from datetime import datetime
import hashlib
import json

logger = logging.getLogger(__name__)


class RuntimeTelemetry:
    """Runtime telemetry collector for production monitoring."""
    
    def __init__(self):
        self.telemetry = {}
        self.start_time = datetime.now()
    
    def log_features_emitted(self, df: pd.DataFrame, feature_contract: List[str]) -> None:
        """Log features emitted with count and missing features."""
        emitted_count = len([col for col in feature_contract if col in df.columns])
        missing_features = [col for col in feature_contract if col not in df.columns]
        
        # Top 5 missing features
        top_missing = missing_features[:5] if missing_features else []
        
        logger.info(f"features_emitted: count={emitted_count}/{len(feature_contract)}, "
                   f"missing_top5={top_missing}")
        
        self.telemetry["features_emitted"] = {
            "count": emitted_count,
            "total_expected": len(feature_contract),
            "missing": missing_features,
            "top_missing": top_missing
        }
    
    def log_dtype_object_leaks(self, df: pd.DataFrame, feature_contract: List[str]) -> None:
        """Log object dtype leaks in indicator columns."""
        object_cols = []
        for col in feature_contract:
            if col in df.columns and str(df[col].dtype) == "object":
                object_cols.append(col)
        
        logger.info(f"dtype_object_leaks: count={len(object_cols)}, "
                   f"columns={object_cols}")
        
        self.telemetry["dtype_object_leaks"] = {
            "count": len(object_cols),
            "columns": object_cols
        }
    
    def log_composite_std(self, composite_series: pd.Series, rescaled_once: bool = False) -> None:
        """Log composite standard deviation and rescaling status."""
        std = composite_series.std()
        logger.info(f"composite_std: {std:.3f}, rescaled_once={rescaled_once}")
        
        self.telemetry["composite_std"] = {
            "std": float(std),
            "rescaled_once": rescaled_once
        }
    
    def log_overlap_and_dates(self, signals_df: pd.DataFrame, returns_df: pd.DataFrame, 
                            context: str = "signals↔returns") -> None:
        """Log overlap count and date ranges for signals vs returns."""
        # Normalize dates for comparison
        signals_dates = pd.to_datetime(signals_df["date"], utc=True).dt.tz_localize(None).dt.normalize()
        returns_dates = pd.to_datetime(returns_df["date"], utc=True).dt.tz_localize(None).dt.normalize()
        
        # Calculate overlap
        signals_keys = set(zip(signals_df["symbol"], signals_dates))
        returns_keys = set(zip(returns_df["symbol"], returns_dates))
        overlap_keys = signals_keys & returns_keys
        
        logger.info(f"{context}_overlap: count={len(overlap_keys)}, "
                   f"signals_range=({signals_dates.min()},{signals_dates.max()}), "
                   f"returns_range=({returns_dates.min()},{returns_dates.max()})")
        
        self.telemetry[f"{context}_overlap"] = {
            "count": len(overlap_keys),
            "signals_range": (signals_dates.min(), signals_dates.max()),
            "returns_range": (returns_dates.min(), returns_dates.max())
        }
    
    def log_selection_summary(self, df: pd.DataFrame, config: Dict[str, Any]) -> None:
        """Log per-day selection summary (K longs/shorts achieved vs config)."""
        if df.empty or "selected" not in df.columns or "alpha" not in df.columns:
            logger.info("selection_summary: no_data")
            return
        
        # Group by date and analyze selection
        daily_selection = df.groupby("date").agg({
            "selected": "sum",
            "alpha": lambda x: ((x > 0) & df.loc[x.index, "selected"]).sum(),  # longs
        }).rename(columns={"alpha": "longs"})
        
        daily_selection["shorts"] = daily_selection["selected"] - daily_selection["longs"]
        
        # Config expectations
        expected_k = config.get("top_k_per_side", 5)
        expected_total = expected_k * 2  # dual-sided
        
        avg_long = daily_selection["longs"].mean()
        avg_short = daily_selection["shorts"].mean()
        avg_total = daily_selection["selected"].mean()
        
        logger.info(f"selection_summary: avg_long={avg_long:.1f}/{expected_k}, "
                   f"avg_short={avg_short:.1f}/{expected_k}, "
                   f"avg_total={avg_total:.1f}/{expected_total}")
        
        self.telemetry["selection_summary"] = {
            "avg_long": float(avg_long),
            "avg_short": float(avg_short),
            "avg_total": float(avg_total),
            "expected_k": expected_k,
            "expected_total": expected_total
        }
    
    def log_exposure_smoke(self, portfolio_df: pd.DataFrame) -> None:
        """Log exposure smoke test metrics."""
        if portfolio_df.empty or "weight" not in portfolio_df.columns:
            logger.info("exposure_smoke: no_portfolio")
            return
        
        # Calculate daily exposure metrics
        daily_exposure = portfolio_df.groupby("date")["weight"].agg({
            "gross": lambda x: x.abs().sum(),
            "net": "sum"
        })
        
        avg_gross = daily_exposure["gross"].mean()
        zero_gross_days = (daily_exposure["gross"] == 0).sum()
        total_days = len(daily_exposure)
        
        logger.info(f"exposure_smoke: avg_gross={avg_gross:.3f}, "
                   f"zero_gross_days={zero_gross_days}/{total_days}")
        
        self.telemetry["exposure_smoke"] = {
            "avg_gross": float(avg_gross),
            "zero_gross_days": int(zero_gross_days),
            "total_days": int(total_days)
        }
    
    def log_performance_timing(self, stage: str, duration_seconds: float) -> None:
        """Log performance timing for each stage."""
        logger.info(f"timing_{stage}: {duration_seconds:.3f}s")
        
        if "timing" not in self.telemetry:
            self.telemetry["timing"] = {}
        self.telemetry["timing"][stage] = duration_seconds
    
    def log_data_quality_metrics(self, df: pd.DataFrame, context: str = "data") -> None:
        """Log data quality metrics."""
        if df.empty:
            logger.info(f"{context}_quality: empty")
            return
        
        # Basic metrics
        total_rows = len(df)
        duplicate_rows = df.duplicated().sum()
        
        # Date range
        if "date" in df.columns:
            date_range = (df["date"].max() - df["date"].min()).days
        else:
            date_range = 0
        
        # Symbol count
        if "symbol" in df.columns:
            unique_symbols = df["symbol"].nunique()
        else:
            unique_symbols = 0
        
        logger.info(f"{context}_quality: rows={total_rows}, "
                   f"duplicates={duplicate_rows}, "
                   f"date_range_days={date_range}, "
                   f"unique_symbols={unique_symbols}")
        
        self.telemetry[f"{context}_quality"] = {
            "total_rows": total_rows,
            "duplicate_rows": duplicate_rows,
            "date_range_days": date_range,
            "unique_symbols": unique_symbols
        }
    
    def log_error_metrics(self, error_type: str, error_count: int, context: str = "errors") -> None:
        """Log error metrics."""
        logger.info(f"{context}_{error_type}: count={error_count}")
        
        if context not in self.telemetry:
            self.telemetry[context] = {}
        self.telemetry[context][error_type] = error_count
    
    def get_telemetry_summary(self) -> Dict[str, Any]:
        """Get complete telemetry summary."""
        runtime_seconds = (datetime.now() - self.start_time).total_seconds()
        
        summary = {
            "runtime_seconds": runtime_seconds,
            "timestamp": datetime.now().isoformat(),
            **self.telemetry
        }
        
        return summary
    
    def log_telemetry_summary(self) -> None:
        """Log complete telemetry summary."""
        summary = self.get_telemetry_summary()
        
        # Log as JSON for easy parsing
        logger.info(f"telemetry_summary: {json.dumps(summary, default=str)}")
        
        # Also log key metrics in human-readable format
        logger.info("="*50)
        logger.info("RUNTIME TELEMETRY SUMMARY")
        logger.info("="*50)
        
        if "features_emitted" in summary:
            fe = summary["features_emitted"]
            logger.info(f"Features: {fe['count']}/{fe['total_expected']} emitted")
        
        if "dtype_object_leaks" in summary:
            dol = summary["dtype_object_leaks"]
            logger.info(f"Object dtype leaks: {dol['count']}")
        
        if "composite_std" in summary:
            cs = summary["composite_std"]
            logger.info(f"Composite std: {cs['std']:.3f} (rescaled: {cs['rescaled_once']})")
        
        if "exposure_smoke" in summary:
            es = summary["exposure_smoke"]
            logger.info(f"Exposure: avg_gross={es['avg_gross']:.3f}, zero_days={es['zero_gross_days']}")
        
        logger.info(f"Runtime: {summary['runtime_seconds']:.1f}s")
        logger.info("="*50)


# Global telemetry instance
telemetry = RuntimeTelemetry()


def log_features_emitted(df: pd.DataFrame, feature_contract: List[str]) -> None:
    """Convenience function for logging features emitted."""
    telemetry.log_features_emitted(df, feature_contract)


def log_dtype_object_leaks(df: pd.DataFrame, feature_contract: List[str]) -> None:
    """Convenience function for logging dtype leaks."""
    telemetry.log_dtype_object_leaks(df, feature_contract)


def log_composite_std(composite_series: pd.Series, rescaled_once: bool = False) -> None:
    """Convenience function for logging composite std."""
    telemetry.log_composite_std(composite_series, rescaled_once)


def log_overlap_and_dates(signals_df: pd.DataFrame, returns_df: pd.DataFrame, 
                         context: str = "signals↔returns") -> None:
    """Convenience function for logging overlap and dates."""
    telemetry.log_overlap_and_dates(signals_df, returns_df, context)


def log_selection_summary(df: pd.DataFrame, config: Dict[str, Any]) -> None:
    """Convenience function for logging selection summary."""
    telemetry.log_selection_summary(df, config)


def log_exposure_smoke(portfolio_df: pd.DataFrame) -> None:
    """Convenience function for logging exposure smoke test."""
    telemetry.log_exposure_smoke(portfolio_df)


def log_performance_timing(stage: str, duration_seconds: float) -> None:
    """Convenience function for logging performance timing."""
    telemetry.log_performance_timing(stage, duration_seconds)


def log_data_quality_metrics(df: pd.DataFrame, context: str = "data") -> None:
    """Convenience function for logging data quality metrics."""
    telemetry.log_data_quality_metrics(df, context)


def log_error_metrics(error_type: str, error_count: int, context: str = "errors") -> None:
    """Convenience function for logging error metrics."""
    telemetry.log_error_metrics(error_type, error_count, context)


def get_telemetry_summary() -> Dict[str, Any]:
    """Convenience function for getting telemetry summary."""
    return telemetry.get_telemetry_summary()


def log_telemetry_summary() -> None:
    """Convenience function for logging telemetry summary."""
    telemetry.log_telemetry_summary()



