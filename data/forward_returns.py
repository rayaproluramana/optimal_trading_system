"""
Forward returns calculation and feature building utilities.
"""

import pandas as pd
import numpy as np
from typing import Dict, Any, Optional


def add_forward_return(
    df: pd.DataFrame,
    horizon: int = 1,
    return_col: str = "close",
    forward_col: str = "forward_return",
) -> pd.DataFrame:
    """
    Add forward return column to DataFrame.

    Args:
        df: DataFrame with price data
        horizon: Forward horizon in days
        return_col: Column name for base price
        forward_col: Column name for forward return

    Returns:
        DataFrame with forward return column added
    """
    df = df.copy()

    # Group by symbol and calculate forward returns
    # Fix: Use proper forward return calculation (future_price / current_price - 1)
    forward_col_name = f"fwd_ret_{horizon}d"
    
    # Calculate forward returns: (price[t+horizon] / price[t] - 1)
    # Simple approach: iterate through symbols and calculate forward returns
    df[forward_col_name] = np.nan
    
    for symbol in df['symbol'].unique():
        mask = df['symbol'] == symbol
        symbol_data = df.loc[mask, return_col].copy()
        
        # Calculate forward returns for this symbol
        future_price = symbol_data.shift(-horizon)
        current_price = symbol_data
        forward_returns = future_price / current_price - 1.0
        
        # Assign back to the main dataframe
        df.loc[mask, forward_col_name] = forward_returns.values

    return df


def build_raw_features(df: pd.DataFrame, features: Optional[Dict[str, Any]] = None) -> pd.DataFrame:
    """
    Build raw features from price data.

    Args:
        df: DataFrame with price data
        features: Feature configuration (optional)

    Returns:
        DataFrame with features added
    """
    df = df.copy()

    # Basic technical features
    if "close" in df.columns:
        # Check if we need to group by symbol or if data is already per-symbol
        has_symbol_col = "symbol" in df.columns
        unique_symbols = df["symbol"].nunique() if has_symbol_col else 1

        if has_symbol_col and unique_symbols > 1:
            # Multiple symbols - use groupby
            df["price_change"] = df.groupby("symbol")["close"].pct_change(fill_method=None)
            df["price_change_5d"] = df.groupby("symbol")["close"].pct_change(5, fill_method=None)
            df["price_change_20d"] = df.groupby("symbol")["close"].pct_change(20, fill_method=None)

            # Volatility features - use transform to preserve index
            df["volatility_5d"] = df.groupby("symbol")["price_change"].transform(
                lambda x: x.rolling(5).std()
            )
            df["volatility_20d"] = df.groupby("symbol")["price_change"].transform(
                lambda x: x.rolling(20).std()
            )

            # Volume features (if available) - use transform to preserve index
            if "volume" in df.columns:
                df["volume_change"] = df.groupby("symbol")["volume"].pct_change(fill_method=None)
                df["volume_ma_5d"] = df.groupby("symbol")["volume"].transform(
                    lambda x: x.rolling(5).mean()
                )
                df["volume_ma_20d"] = df.groupby("symbol")["volume"].transform(
                    lambda x: x.rolling(20).mean()
                )
        else:
            # Single symbol or no symbol column - direct operations
            df["price_change"] = df["close"].pct_change(fill_method=None)
            df["price_change_5d"] = df["close"].pct_change(5, fill_method=None)
            df["price_change_20d"] = df["close"].pct_change(20, fill_method=None)

            # Volatility features
            df["volatility_5d"] = df["price_change"].rolling(5).std()
            df["volatility_20d"] = df["price_change"].rolling(20).std()

            # Volume features (if available)
            if "volume" in df.columns:
                df["volume_change"] = df["volume"].pct_change(fill_method=None)
                df["volume_ma_5d"] = df["volume"].rolling(5).mean()
                df["volume_ma_20d"] = df["volume"].rolling(20).mean()

    return df


def diag_dataset(df: pd.DataFrame) -> Dict[str, Any]:
    """
    Diagnostic information about the dataset.

    Args:
        df: DataFrame to analyze

    Returns:
        Dictionary with diagnostic information
    """
    diag = {
        "shape": df.shape,
        "columns": list(df.columns),
        "dtypes": df.dtypes.to_dict(),
        "memory_usage": df.memory_usage(deep=True).sum(),
        "null_counts": df.isnull().sum().to_dict(),
    }

    if "date" in df.columns:
        diag["date_range"] = {
            "min": str(df["date"].min()),
            "max": str(df["date"].max()),
            "unique_dates": df["date"].nunique(),
        }

    if "symbol" in df.columns:
        diag["symbol_info"] = {
            "unique_symbols": df["symbol"].nunique(),
            "symbols": df["symbol"].unique().tolist()[:10],  # First 10 symbols
        }

    return diag
