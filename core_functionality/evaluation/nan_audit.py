"""
NaN audit functionality for diagnosing missing data issues in signals.

This module provides tools to identify and analyze NaN values in signal features,
helping diagnose why gates occasionally read 0/1638 signals.
"""

import numpy as np
import pandas as pd
import logging

logger = logging.getLogger(__name__)

# Features that are commonly used in gates and should be audited
NAN_FEATURES = [
    "volume", "close", "atr", "atr_pct", "stdev20_pct",
    "breakout_up_score", "breakout_dn_score", "volume_multiple",
    "regime_strength"
]

def nan_audit(signals: pd.DataFrame, features: list = None, top: int = 10) -> dict:
    """
    Perform comprehensive NaN audit on signal features.
    
    Args:
        signals: DataFrame with signal data
        features: List of feature columns to audit (defaults to NAN_FEATURES)
        top: Number of top symbols/dates to report for each feature
        
    Returns:
        Dictionary with NaN statistics for each feature
    """
    if features is None:
        features = NAN_FEATURES
        
    rep = {}
    df = signals.copy()
    
    logger.info(f"Performing NaN audit on {len(features)} features across {len(df)} signals")
    
    for c in features:
        if c not in df.columns:
            rep[c] = {"missing_column": True}
            logger.warning(f"NaN audit: feature '{c}' not found in signals")
            continue
            
        # Check for NaN/infinite values
        mask = ~np.isfinite(df[c])
        nan_count = int(mask.sum())
        nan_pct = float(mask.mean() * 100.0)
        
        # Get top symbols and dates with NaN values
        top_symbols = {}
        top_dates = {}
        
        if nan_count > 0:
            nan_data = df.loc[mask]
            
            # Top symbols with NaN values
            if 'symbol' in nan_data.columns:
                symbol_counts = nan_data['symbol'].value_counts()
                top_symbols = symbol_counts.head(top).to_dict()
            
            # Top dates with NaN values
            if 'asof' in nan_data.columns:
                date_counts = nan_data['asof'].value_counts()
                top_dates = date_counts.head(top).astype(int).to_dict()
            elif 'date' in nan_data.columns:
                date_counts = nan_data['date'].value_counts()
                top_dates = date_counts.head(top).astype(int).to_dict()
        
        rep[c] = {
            "nan_count": nan_count,
            "nan_pct": nan_pct,
            "top_symbols": top_symbols,
            "top_dates": top_dates,
            "total_signals": len(df)
        }
        
        if nan_count > 0:
            logger.warning(f"Feature '{c}': {nan_count}/{len(df)} ({nan_pct:.1f}%) NaN values")
            if top_symbols:
                logger.warning(f"  Top symbols with NaN: {list(top_symbols.keys())[:3]}")
            if top_dates:
                logger.warning(f"  Top dates with NaN: {list(top_dates.keys())[:3]}")
        else:
            logger.info(f"Feature '{c}': No NaN values")
    
    return rep

def log_nan_audit_summary(audit_results: dict):
    """
    Log a summary of NaN audit results.
    
    Args:
        audit_results: Results from nan_audit() function
    """
    logger.info("=" * 60)
    logger.info("NaN AUDIT SUMMARY")
    logger.info("=" * 60)
    
    total_features = len(audit_results)
    missing_features = sum(1 for r in audit_results.values() if r.get("missing_column", False))
    features_with_nans = sum(1 for r in audit_results.values() if r.get("nan_count", 0) > 0)
    
    logger.info(f"Total features audited: {total_features}")
    logger.info(f"Missing features: {missing_features}")
    logger.info(f"Features with NaN values: {features_with_nans}")
    
    if features_with_nans > 0:
        logger.info("\nFeatures with NaN values:")
        for feature, results in audit_results.items():
            if results.get("nan_count", 0) > 0:
                nan_count = results["nan_count"]
                nan_pct = results["nan_pct"]
                total_signals = results["total_signals"]
                logger.info(f"  {feature}: {nan_count}/{total_signals} ({nan_pct:.1f}%)")
                
                # Show top problematic symbols
                top_symbols = results.get("top_symbols", {})
                if top_symbols:
                    symbol_list = list(top_symbols.keys())[:3]
                    logger.info(f"    Top symbols: {symbol_list}")
                
                # Show top problematic dates
                top_dates = results.get("top_dates", {})
                if top_dates:
                    date_list = list(top_dates.keys())[:3]
                    logger.info(f"    Top dates: {date_list}")
    
    logger.info("=" * 60)

def feature_hygiene_check(signals: pd.DataFrame) -> dict:
    """
    Check feature hygiene: min-periods safety and PIT lag consistency.
    
    Args:
        signals: DataFrame with signal data
        
    Returns:
        Dictionary with hygiene check results
    """
    logger.info("Performing feature hygiene check")
    
    hygiene_results = {
        "total_signals": len(signals),
        "features_checked": [],
        "issues_found": []
    }
    
    # Check for common problematic patterns
    for col in signals.columns:
        if col in ['symbol', 'date', 'asof']:
            continue
            
        series = signals[col]
        
        # Check for all-NaN columns
        if series.isna().all():
            hygiene_results["issues_found"].append(f"Column '{col}' is entirely NaN")
            continue
            
        # Check for excessive NaN at start (indicates missing min_periods)
        if len(series) > 20:
            first_20_nan_pct = series.head(20).isna().mean()
            if first_20_nan_pct > 0.8:
                hygiene_results["issues_found"].append(
                    f"Column '{col}' has {first_20_nan_pct:.1%} NaN in first 20 rows (possible missing min_periods)"
                )
        
        # Check for sudden NaN patterns (indicates misalignment)
        if len(series) > 10:
            nan_changes = series.isna().diff().abs().sum()
            if nan_changes > len(series) * 0.1:  # More than 10% of rows have NaN changes
                hygiene_results["issues_found"].append(
                    f"Column '{col}' has erratic NaN patterns (possible misalignment)"
                )
        
        hygiene_results["features_checked"].append(col)
    
    logger.info(f"Feature hygiene check complete: {len(hygiene_results['issues_found'])} issues found")
    
    if hygiene_results["issues_found"]:
        logger.warning("Feature hygiene issues found:")
        for issue in hygiene_results["issues_found"]:
            logger.warning(f"  - {issue}")
    else:
        logger.info("No feature hygiene issues found")
    
    return hygiene_results
