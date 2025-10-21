#!/usr/bin/env python3
"""
Volume Multiple Calculation Fix
==============================

Implements the canonical PIT-safe volume multiple calculation as specified:
- Compute reference using history up to T-1
- Use today's full-day volume for EOD signals
- Apply proper guardrails and validation
"""

import pandas as pd
import numpy as np
import logging
from typing import Dict, Any, Optional

logger = logging.getLogger(__name__)

def calculate_volume_multiple(df: pd.DataFrame, 
                            lookback_days: int = 60,
                            min_periods: int = 30) -> pd.Series:
    """
    Calculate PIT-safe volume multiple using canonical formula.
    
    Args:
        df: DataFrame with 'volume' column
        lookback_days: Rolling window for volume reference
        min_periods: Minimum periods required for calculation
        
    Returns:
        Series with volume multiples
    """
    if 'volume' not in df.columns:
        logger.warning("No 'volume' column found, returning 1.0")
        return pd.Series(1.0, index=df.index)
    
    # Adjust parameters for short data periods
    data_length = len(df)
    if data_length < 60:
        # For short periods, use available data with minimum 5 periods
        lookback_days = min(data_length - 1, 20)  # Use up to 20 days or available data
        min_periods = min(5, lookback_days // 2)  # At least 5 periods or half the window
        logger.info(f"Short data period ({data_length} days): using lookback={lookback_days}, min_periods={min_periods}")
    
    # Canonical PIT-safe formula: reference using history up to T-1
    vol_ref = df['volume'].rolling(lookback_days, min_periods=min_periods).median().shift(1)
    
    # Use today's full-day volume for EOD signals
    volume_multiple = df['volume'] / vol_ref
    
    # Guardrails: clamp only at far tails, do not floor at 1.0
    volume_multiple = volume_multiple.clip(0.01, 10.0)
    
    # Handle NaN values (when insufficient history)
    volume_multiple = volume_multiple.fillna(1.0)
    
    return volume_multiple

def calculate_regime_strength(df: pd.DataFrame,
                            sma_short: int = 50,
                            sma_long: int = 200,
                            breadth_fallback: bool = True) -> pd.Series:
    """
    Calculate robust regime strength with breadth fallback.
    
    Args:
        df: DataFrame with price data
        sma_short: Short-term SMA period
        sma_long: Long-term SMA period
        breadth_fallback: Enable cross-sectional breadth fallback
        
    Returns:
        Series with regime strength (0.0 to 1.0)
    """
    if 'close' not in df.columns:
        logger.warning("No 'close' column found, returning 0.5")
        return pd.Series(0.5, index=df.index)
    
    # Adjust parameters for short data periods
    data_length = len(df)
    if data_length < 200:
        # For short periods, use available data with minimum periods
        sma_short = min(data_length - 1, 10)  # Use up to 10 days or available data
        sma_long = min(data_length - 1, 20)   # Use up to 20 days or available data
        logger.info(f"Short data period ({data_length} days): using sma_short={sma_short}, sma_long={sma_long}")
    
    # Calculate SMAs
    sma50 = df['close'].rolling(sma_short, min_periods=sma_short//2).mean()
    sma200 = df['close'].rolling(sma_long, min_periods=sma_long//2).mean()
    
    # Time-series flag: sma50 > sma200 per symbol
    ts_flag = (sma50 > sma200).astype(float)
    
    if breadth_fallback:
        # Cross-sectional breadth (simplified - in production you'd use universe data)
        # For now, use a rolling window of the time-series flag
        breadth_window = min(20, data_length // 2)
        breadth = ts_flag.rolling(breadth_window, min_periods=breadth_window//2).mean()
        
        # Compose regime strength
        regime_strength = np.where(
            (sma50.notna() & sma200.notna()),
            ts_flag * 0.7 + breadth * 0.3,  # blend
            breadth  # fallback when <200 bars
        )
    else:
        regime_strength = ts_flag
    
    # Handle NaN values
    regime_strength = pd.Series(regime_strength, index=df.index).fillna(0.5)
    
    return regime_strength

def fix_volume_and_regime_calculation(market_data_dict: Dict[str, pd.DataFrame]) -> Dict[str, pd.DataFrame]:
    """
    Fix volume_multiple and regime_strength calculations across all symbols.
    
    Args:
        market_data_dict: Dictionary of symbol -> DataFrame
        
    Returns:
        Updated dictionary with fixed calculations
    """
    logger.info("Fixing volume_multiple and regime_strength calculations...")
    
    fixed_data = {}
    
    for symbol, df in market_data_dict.items():
        try:
            # Create a copy to avoid modifying original
            fixed_df = df.copy()
            
            # Calculate volume_multiple
            volume_multiple = calculate_volume_multiple(fixed_df)
            fixed_df['volume_multiple'] = volume_multiple
            
            # Calculate regime_strength
            regime_strength = calculate_regime_strength(fixed_df)
            fixed_df['regime_strength'] = regime_strength
            
            # Log validation
            vol_mean = volume_multiple.mean()
            vol_95th = volume_multiple.quantile(0.95)
            regime_mean = regime_strength.mean()
            regime_std = regime_strength.std()
            
            logger.info(f"{symbol}: vol_multiple mean={vol_mean:.3f}, 95th={vol_95th:.3f}, "
                       f"regime mean={regime_mean:.3f}, std={regime_std:.3f}")
            
            fixed_data[symbol] = fixed_df
            
        except Exception as e:
            logger.error(f"Error fixing calculations for {symbol}: {e}")
            # Keep original data if fix fails
            fixed_data[symbol] = df
    
    return fixed_data

def validate_fixes(market_data_dict: Dict[str, pd.DataFrame]) -> Dict[str, Any]:
    """
    Validate that the fixes are working properly.
    
    Args:
        market_data_dict: Dictionary of symbol -> DataFrame
        
    Returns:
        Validation results
    """
    validation_results = {
        "volume_multiple_validation": {},
        "regime_strength_validation": {},
        "overall_status": "PASS"
    }
    
    all_volume_multiples = []
    all_regime_strengths = []
    
    for symbol, df in market_data_dict.items():
        if 'volume_multiple' in df.columns:
            vol_mults = df['volume_multiple'].dropna()
            all_volume_multiples.extend(vol_mults.tolist())
            
            validation_results["volume_multiple_validation"][symbol] = {
                "mean": vol_mults.mean(),
                "median": vol_mults.median(),
                "std": vol_mults.std(),
                "min": vol_mults.min(),
                "max": vol_mults.max(),
                "count_above_1_5": (vol_mults >= 1.5).sum(),
                "pct_above_1_5": (vol_mults >= 1.5).mean() * 100
            }
        
        if 'regime_strength' in df.columns:
            regime_strengths = df['regime_strength'].dropna()
            all_regime_strengths.extend(regime_strengths.tolist())
            
            validation_results["regime_strength_validation"][symbol] = {
                "mean": regime_strengths.mean(),
                "std": regime_strengths.std(),
                "min": regime_strengths.min(),
                "max": regime_strengths.max(),
                "count_above_0_6": (regime_strengths > 0.6).sum(),
                "pct_above_0_6": (regime_strengths > 0.6).mean() * 100
            }
    
    # Overall validation
    if all_volume_multiples:
        overall_vol_mean = np.mean(all_volume_multiples)
        overall_vol_95th = np.percentile(all_volume_multiples, 95)
        
        validation_results["volume_multiple_validation"]["overall"] = {
            "mean": overall_vol_mean,
            "95th_percentile": overall_vol_95th,
            "status": "PASS" if overall_vol_mean > 1.0 and overall_vol_95th > 1.5 else "FAIL"
        }
    
    if all_regime_strengths:
        overall_regime_mean = np.mean(all_regime_strengths)
        overall_regime_std = np.std(all_regime_strengths)
        
        validation_results["regime_strength_validation"]["overall"] = {
            "mean": overall_regime_mean,
            "std": overall_regime_std,
            "status": "PASS" if overall_regime_std > 0.1 else "FAIL"
        }
    
    # Overall status
    vol_status = validation_results["volume_multiple_validation"].get("overall", {}).get("status", "UNKNOWN")
    regime_status = validation_results["regime_strength_validation"].get("overall", {}).get("status", "UNKNOWN")
    
    if vol_status == "PASS" and regime_status == "PASS":
        validation_results["overall_status"] = "PASS"
    else:
        validation_results["overall_status"] = "FAIL"
    
    return validation_results

if __name__ == "__main__":
    # Test the fixes
    import yfinance as yf
    
    # Download test data
    test_symbols = ["AAPL", "MSFT", "GOOGL"]
    test_data = {}
    
    for symbol in test_symbols:
        data = yf.download(symbol, start="2023-01-01", end="2024-01-01", progress=False)
        if not data.empty:
            # Rename columns to match expected format
            data = data.copy()
            # Handle multi-level columns
            if isinstance(data.columns, pd.MultiIndex):
                data.columns = [col[0].lower() for col in data.columns]
            else:
                data.columns = [col.lower() for col in data.columns]
            test_data[symbol] = data
    
    # Apply fixes
    fixed_data = fix_volume_and_regime_calculation(test_data)
    
    # Validate fixes
    validation = validate_fixes(fixed_data)
    
    print("Volume Multiple Fix Validation:")
    print(f"Overall Status: {validation['overall_status']}")
    print(f"Volume Multiple Overall: {validation['volume_multiple_validation'].get('overall', {})}")
    print(f"Regime Strength Overall: {validation['regime_strength_validation'].get('overall', {})}")
    
    # Show sample results
    for symbol in test_symbols:
        if symbol in fixed_data:
            df = fixed_data[symbol]
            print(f"\n{symbol} Sample:")
            print(f"  Volume Multiple: mean={df['volume_multiple'].mean():.3f}, "
                  f"95th={df['volume_multiple'].quantile(0.95):.3f}")
            print(f"  Regime Strength: mean={df['regime_strength'].mean():.3f}, "
                  f"std={df['regime_strength'].std():.3f}")
