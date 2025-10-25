"""
EDGE CASES HANDLING
Robust handling of all-NaN days, single-symbol days, holidays, and extreme values.
"""

import pandas as pd
import numpy as np
import logging
from typing import Dict, Any, List, Optional, Tuple
from datetime import datetime, timedelta
import warnings

logger = logging.getLogger(__name__)


class EdgeCaseHandler:
    """Handler for edge cases in trading system."""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.min_names_per_day = config.get("min_names_per_day", 3)
        self.top_k_per_side = config.get("top_k_per_side", 5)
        self.max_weight_per_name = config.get("max_weight_per_name", 0.01)
        self.sector_cap = config.get("sector_cap", 0.20)
    
    def handle_all_nan_day(self, df_day: pd.DataFrame) -> pd.DataFrame:
        """Handle all-NaN day with dual-sided top-K fallback."""
        if df_day.empty:
            logger.warning("All-NaN day: empty DataFrame, returning empty result")
            return df_day
        
        # Check if all alpha values are NaN
        if "alpha" in df_day.columns:
            alpha_nan_count = df_day["alpha"].isna().sum()
            if alpha_nan_count == len(df_day):
                logger.warning(f"All-NaN day: {alpha_nan_count}/{len(df_day)} alpha values are NaN")
                
                # Fallback: use price-based ranking
                if "close" in df_day.columns:
                    # Use price momentum as fallback alpha
                    df_day["alpha"] = df_day["close"].pct_change(5).fillna(0)
                    logger.info("All-NaN day: using price momentum as fallback alpha")
                else:
                    # Last resort: random selection
                    df_day["alpha"] = np.random.normal(0, 0.1, len(df_day))
                    logger.warning("All-NaN day: using random alpha as last resort")
        
        # Apply dual-sided top-K selection
        result = self._apply_dual_sided_topk(df_day)
        
        # Ensure minimum names per day
        if "selected" in result.columns and len(result[result["selected"]]) < self.min_names_per_day:
            logger.warning(f"All-NaN day: only {len(result[result['selected']])} selected, "
                         f"need {self.min_names_per_day}")
            result = self._ensure_min_names_per_day(result)
        
        return result
    
    def handle_single_symbol_day(self, df_day: pd.DataFrame) -> pd.DataFrame:
        """Handle single-symbol days with proper exposure."""
        if df_day.empty:
            return df_day
        
        unique_symbols = df_day["symbol"].nunique()
        if unique_symbols == 1:
            logger.info(f"Single-symbol day: {unique_symbols} symbol")
            
            # For single symbol, ensure we have some exposure
            if "alpha" in df_day.columns and "selected" in df_day.columns:
                # Select the single symbol if alpha is reasonable
                alpha_val = df_day["alpha"].iloc[0]
                if not pd.isna(alpha_val) and abs(alpha_val) > 0.001:
                    df_day["selected"] = True
                    logger.info(f"Single-symbol day: selected symbol with alpha={alpha_val:.3f}")
                else:
                    df_day["selected"] = False
                    logger.warning("Single-symbol day: alpha too small, not selected")
        
        return df_day
    
    def handle_holiday_gaps_dst(self, df: pd.DataFrame) -> pd.DataFrame:
        """Handle holiday gaps and DST transitions."""
        if df.empty or "date" not in df.columns:
            return df
        
        # Normalize dates to handle DST transitions
        df["date"] = pd.to_datetime(df["date"], utc=True).dt.tz_convert("UTC").dt.tz_localize(None).dt.normalize()
        
        # Check for date gaps
        df_sorted = df.sort_values(["symbol", "date"])
        date_gaps = []
        
        for symbol in df["symbol"].unique():
            symbol_data = df_sorted[df_sorted["symbol"] == symbol]
            if len(symbol_data) > 1:
                date_diffs = symbol_data["date"].diff().dt.days
                large_gaps = date_diffs[date_diffs > 3]  # More than 3 days
                if not large_gaps.empty:
                    date_gaps.extend(large_gaps.tolist())
        
        if date_gaps:
            logger.info(f"Holiday/DST handling: found {len(date_gaps)} large date gaps")
        
        return df
    
    def handle_inf_huge_values(self, df: pd.DataFrame, context: str = "data") -> pd.DataFrame:
        """Handle infinite and huge values with winsorization."""
        if df.empty:
            return df
        
        numeric_cols = df.select_dtypes(include=[np.number]).columns
        inf_count = 0
        huge_count = 0
        
        for col in numeric_cols:
            # Handle infinite values
            inf_mask = np.isinf(df[col])
            if inf_mask.any():
                inf_count += inf_mask.sum()
                # Replace inf with NaN
                df.loc[inf_mask, col] = np.nan
                logger.warning(f"Inf values in {col}: {inf_mask.sum()} replaced with NaN")
            
            # Handle huge values (winsorize)
            if col not in ["open", "high", "low", "close", "volume"]:  # Don't winsorize prices
                q01 = df[col].quantile(0.01)
                q99 = df[col].quantile(0.99)
                
                huge_mask = (df[col] > q99 * 10) | (df[col] < q01 * 10)
                if huge_mask.any():
                    huge_count += huge_mask.sum()
                    # Winsorize to 1st and 99th percentiles
                    df.loc[df[col] > q99 * 10, col] = q99
                    df.loc[df[col] < q01 * 10, col] = q01
                    logger.warning(f"Huge values in {col}: {huge_mask.sum()} winsorized")
        
        if inf_count > 0 or huge_count > 0:
            logger.info(f"Inf/huge values handling in {context}: {inf_count} inf, {huge_count} huge")
        
        return df
    
    def handle_empty_signals(self, df: pd.DataFrame) -> pd.DataFrame:
        """Handle empty signals with fallback strategies."""
        if df.empty:
            logger.warning("Empty signals: returning empty DataFrame")
            return df
        
        # Check if all signals are NaN or zero
        signal_cols = [col for col in df.columns if "signal" in col.lower() or col in ["alpha", "ta_composite"]]
        
        if signal_cols:
            all_nan_signals = True
            for col in signal_cols:
                if col in df.columns and df[col].notna().any():
                    all_nan_signals = False
                    break
            
            if all_nan_signals:
                logger.warning("Empty signals: all signal columns are NaN")
                
                # Fallback: create basic signals from price data
                if "close" in df.columns:
                    # Simple momentum signal
                    df["alpha"] = df["close"].pct_change(5).fillna(0)
                    logger.info("Empty signals: created momentum fallback alpha")
                else:
                    # Last resort: random signals
                    df["alpha"] = np.random.normal(0, 0.1, len(df))
                    logger.warning("Empty signals: created random fallback alpha")
        
        return df
    
    def handle_zero_exposure_fallback(self, df: pd.DataFrame) -> pd.DataFrame:
        """Handle zero exposure with dual-sided top-K fallback."""
        if df.empty:
            return df
        
        # Check if we have any selected symbols
        if "selected" in df.columns:
            selected_count = df["selected"].sum()
            if selected_count == 0:
                logger.warning("Zero exposure: no symbols selected, applying dual-sided top-K fallback")
                
                # Apply dual-sided top-K selection
                df = self._apply_dual_sided_topk(df)
                
                # Ensure minimum names per day
                if len(df[df["selected"]]) < self.min_names_per_day:
                    df = self._ensure_min_names_per_day(df)
        
        return df
    
    def _apply_dual_sided_topk(self, df: pd.DataFrame) -> pd.DataFrame:
        """Apply dual-sided top-K selection."""
        if df.empty or "alpha" not in df.columns:
            return df
        
        # Rank by absolute alpha value
        df["rank_abs"] = df["alpha"].abs().rank(method="first", ascending=False)
        
        # Select top K longs and shorts
        longs = df["alpha"] > 0
        shorts = df["alpha"] < 0
        
        # Select top K of each
        long_selected = longs & (df["rank_abs"] <= self.top_k_per_side)
        short_selected = shorts & (df["rank_abs"] <= self.top_k_per_side)
        
        df["selected"] = long_selected | short_selected
        
        # Clean up
        df = df.drop(columns=["rank_abs"], errors="ignore")
        
        logger.info(f"Dual-sided top-K: {long_selected.sum()} longs, {short_selected.sum()} shorts")
        
        return df
    
    def _ensure_min_names_per_day(self, df: pd.DataFrame) -> pd.DataFrame:
        """Ensure minimum names per day are selected."""
        if df.empty or "selected" not in df.columns:
            return df
        
        selected_count = df["selected"].sum()
        
        if selected_count < self.min_names_per_day:
            # Select additional symbols by absolute alpha
            if "alpha" in df.columns:
                df["rank_abs"] = df["alpha"].abs().rank(method="first", ascending=False)
                additional_needed = self.min_names_per_day - selected_count
                
                # Select additional symbols
                additional_mask = (~df["selected"]) & (df["rank_abs"] <= selected_count + additional_needed)
                df.loc[additional_mask, "selected"] = True
                
                logger.info(f"Min names per day: added {additional_needed} symbols, "
                          f"total selected: {df['selected'].sum()}")
                
                # Clean up
                df = df.drop(columns=["rank_abs"], errors="ignore")
        
        return df
    
    def handle_sector_caps(self, df: pd.DataFrame) -> pd.DataFrame:
        """Handle sector caps to prevent over-concentration."""
        if df.empty or "weight" not in df.columns or "sector" not in df.columns:
            return df
        
        # Calculate sector weights
        sector_weights = df.groupby("sector")["weight"].sum()
        
        # Check for sector caps
        capped_sectors = sector_weights[sector_weights > self.sector_cap]
        
        if not capped_sectors.empty:
            logger.warning(f"Sector caps: {len(capped_sectors)} sectors exceed {self.sector_cap}")
            
            # Apply sector caps
            for sector in capped_sectors.index:
                sector_mask = df["sector"] == sector
                sector_weight = df.loc[sector_mask, "weight"].sum()
                
                if sector_weight > self.sector_cap:
                    # Scale down sector weights
                    scale_factor = self.sector_cap / sector_weight
                    df.loc[sector_mask, "weight"] *= scale_factor
                    
                    logger.info(f"Sector cap applied to {sector}: {sector_weight:.3f} -> "
                              f"{df.loc[sector_mask, 'weight'].sum():.3f}")
        
        return df
    
    def handle_weight_caps(self, df: pd.DataFrame) -> pd.DataFrame:
        """Handle individual weight caps."""
        if df.empty or "weight" not in df.columns:
            return df
        
        # Check for weight caps
        capped_weights = df["weight"].abs() > self.max_weight_per_name
        
        if capped_weights.any():
            logger.warning(f"Weight caps: {capped_weights.sum()} weights exceed {self.max_weight_per_name}")
            
            # Apply weight caps
            df.loc[df["weight"] > self.max_weight_per_name, "weight"] = self.max_weight_per_name
            df.loc[df["weight"] < -self.max_weight_per_name, "weight"] = -self.max_weight_per_name
            
            logger.info(f"Weight caps applied: max weight now {df['weight'].abs().max():.3f}")
        
        return df
    
    def handle_all_edge_cases(self, df: pd.DataFrame, context: str = "data") -> pd.DataFrame:
        """Handle all edge cases in sequence."""
        if df.empty:
            return df
        
        logger.info(f"Handling edge cases for {context}: {len(df)} rows")
        
        # Handle in sequence
        df = self.handle_holiday_gaps_dst(df)
        df = self.handle_inf_huge_values(df, context)
        df = self.handle_empty_signals(df)
        df = self.handle_zero_exposure_fallback(df)
        
        # Handle per-day edge cases
        if "date" in df.columns:
            daily_results = []
            for date in df["date"].unique():
                df_day = df[df["date"] == date].copy()
                df_day = self.handle_all_nan_day(df_day)
                df_day = self.handle_single_symbol_day(df_day)
                daily_results.append(df_day)
            
            df = pd.concat(daily_results, ignore_index=True)
        
        # Handle weight-related edge cases
        if "weight" in df.columns:
            df = self.handle_weight_caps(df)
            df = self.handle_sector_caps(df)
        
        logger.info(f"Edge cases handling complete for {context}: {len(df)} rows")
        
        return df


# Convenience functions
def handle_all_nan_day(df_day: pd.DataFrame, config: Dict[str, Any]) -> pd.DataFrame:
    """Convenience function for handling all-NaN day."""
    handler = EdgeCaseHandler(config)
    return handler.handle_all_nan_day(df_day)


def handle_single_symbol_day(df_day: pd.DataFrame, config: Dict[str, Any]) -> pd.DataFrame:
    """Convenience function for handling single-symbol day."""
    handler = EdgeCaseHandler(config)
    return handler.handle_single_symbol_day(df_day)


def handle_holiday_gaps_dst(df: pd.DataFrame) -> pd.DataFrame:
    """Convenience function for handling holiday gaps and DST."""
    handler = EdgeCaseHandler({})
    return handler.handle_holiday_gaps_dst(df)


def handle_inf_huge_values(df: pd.DataFrame, context: str = "data") -> pd.DataFrame:
    """Convenience function for handling infinite and huge values."""
    handler = EdgeCaseHandler({})
    return handler.handle_inf_huge_values(df, context)


def handle_empty_signals(df: pd.DataFrame) -> pd.DataFrame:
    """Convenience function for handling empty signals."""
    handler = EdgeCaseHandler({})
    return handler.handle_empty_signals(df)


def handle_zero_exposure_fallback(df: pd.DataFrame, config: Dict[str, Any]) -> pd.DataFrame:
    """Convenience function for handling zero exposure fallback."""
    handler = EdgeCaseHandler(config)
    return handler.handle_zero_exposure_fallback(df)


def handle_all_edge_cases(df: pd.DataFrame, config: Dict[str, Any], context: str = "data") -> pd.DataFrame:
    """Convenience function for handling all edge cases."""
    handler = EdgeCaseHandler(config)
    return handler.handle_all_edge_cases(df, context)
