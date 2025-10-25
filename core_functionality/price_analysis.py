"""
Price Analysis Utilities

Utilities for extracting price information and context from OHLCV data.
"""

import pandas as pd
import numpy as np
from typing import Dict, Tuple


def extract_price_info(df: pd.DataFrame) -> Dict[str, float]:
    """
    Extract comprehensive price information from OHLCV data.
    
    Args:
        df: OHLCV DataFrame with datetime index
        
    Returns:
        Dictionary with price information
    """
    if df.empty:
        return {
            "current_price": 0.0,
            "price_change_pct": 0.0,
            "price_52w_high": 0.0,
            "price_52w_low": 0.0,
            "price_vs_52w_high_pct": 0.0,
            "price_vs_52w_low_pct": 0.0
        }
    
    # Ensure we have close prices
    if "close" not in df.columns:
        raise KeyError("'close' column required for price analysis")
    
    # Get current price (most recent close)
    current_price = float(df["close"].iloc[-1])
    
    # Calculate price change (1-day)
    if len(df) > 1:
        prev_price = float(df["close"].iloc[-2])
        price_change_pct = ((current_price - prev_price) / prev_price) * 100
    else:
        price_change_pct = 0.0
    
    # Calculate 52-week high/low (252 trading days)
    lookback_days = min(252, len(df))
    recent_data = df.tail(lookback_days)
    
    price_52w_high = float(recent_data["high"].max())
    price_52w_low = float(recent_data["low"].min())
    
    # Calculate position within 52-week range
    if price_52w_high > price_52w_low:
        price_vs_52w_high_pct = ((current_price - price_52w_high) / price_52w_high) * 100
        price_vs_52w_low_pct = ((current_price - price_52w_low) / price_52w_low) * 100
    else:
        price_vs_52w_high_pct = 0.0
        price_vs_52w_low_pct = 0.0
    
    return {
        "current_price": current_price,
        "price_change_pct": price_change_pct,
        "price_52w_high": price_52w_high,
        "price_52w_low": price_52w_low,
        "price_vs_52w_high_pct": price_vs_52w_high_pct,
        "price_vs_52w_low_pct": price_vs_52w_low_pct
    }


def get_price_context(price_info: Dict[str, float]) -> str:
    """
    Generate human-readable price context.
    
    Args:
        price_info: Price information dictionary
        
    Returns:
        String describing price context
    """
    current_price = price_info["current_price"]
    price_change_pct = price_info["price_change_pct"]
    price_vs_52w_high_pct = price_info["price_vs_52w_high_pct"]
    price_vs_52w_low_pct = price_info["price_vs_52w_low_pct"]
    
    context_parts = []
    
    # Current price
    context_parts.append(f"₹{current_price:.2f}")
    
    # Daily change
    if price_change_pct > 0:
        context_parts.append(f"(+{price_change_pct:.1f}%)")
    elif price_change_pct < 0:
        context_parts.append(f"({price_change_pct:.1f}%)")
    else:
        context_parts.append("(0.0%)")
    
    # 52-week position
    if price_vs_52w_high_pct > -5:
        context_parts.append("near 52W high")
    elif price_vs_52w_low_pct < 5:
        context_parts.append("near 52W low")
    elif price_vs_52w_low_pct > 50:
        context_parts.append("mid-range")
    else:
        context_parts.append("lower range")
    
    return " ".join(context_parts)


def get_recommendation_freshness(df: pd.DataFrame) -> str:
    """
    Determine how fresh the recommendation is based on data recency.
    
    Args:
        df: OHLCV DataFrame with datetime index
        
    Returns:
        String indicating freshness
    """
    if df.empty:
        return "No data"
    
    try:
        # Get most recent date
        latest_date = df.index.max()
        
        # Convert to naive datetime for comparison
        if latest_date.tz is not None:
            latest_date = latest_date.tz_localize(None)
        
        current_time = pd.Timestamp.now()
        if current_time.tz is not None:
            current_time = current_time.tz_localize(None)
        
        # Calculate days difference
        time_diff = current_time - latest_date
        days_old = int(time_diff.total_seconds() / (24 * 3600))
        
        if days_old == 0:
            return "Fresh (today)"
        elif days_old == 1:
            return "Fresh (yesterday)"
        elif days_old <= 7:
            return f"Recent ({days_old} days old)"
        elif days_old <= 30:
            return f"Stale ({days_old} days old)"
        else:
            return f"Very stale ({days_old} days old)"
    except Exception as e:
        return f"Unknown freshness (error: {str(e)[:50]})"
