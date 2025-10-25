"""
Data Freshness Utilities

Utilities for handling data freshness, timezone-aware calculations,
and explicit labeling of data recency.
"""

import pandas as pd
import numpy as np

IST = "Asia/Kolkata"


def ensure_dt_index(df: pd.DataFrame, date_col="date") -> pd.DataFrame:
    """
    Ensure DataFrame has a proper DatetimeIndex with timezone awareness.
    
    Args:
        df: DataFrame to process
        date_col: Name of the date column (if not using index)
        
    Returns:
        DataFrame with proper DatetimeIndex
    """
    if not isinstance(df.index, pd.DatetimeIndex):
        if date_col not in df.columns:
            raise KeyError(f"Missing '{date_col}'")
        df = df.copy()
        df[date_col] = pd.to_datetime(df[date_col], utc=True, errors="coerce")
        df = df.dropna(subset=[date_col]).sort_values(date_col).set_index(date_col)
    
    if df.index.tz is None:
        df = df.tz_localize("UTC")
    
    return df.sort_index()


def last_bar_info(df: pd.DataFrame) -> dict:
    """
    Returns last price context and freshness metadata.
    
    Args:
        df: OHLCV DataFrame
        
    Returns:
        Dictionary with price and freshness information
    """
    df = ensure_dt_index(df)
    
    # Timezone-aware calculations
    now_ist = pd.Timestamp.now(tz=IST)              # tz-aware
    last_ts_utc = df.index[-1]                      # tz-aware
    last_ts_ist = last_ts_utc.tz_convert(IST)
    days_lag = (now_ist.normalize() - last_ts_ist.normalize()).days
    
    # Price information
    last_price = float(df["close"].iloc[-1])
    pct_chg_1d = float(df["close"].pct_change().iloc[-1]) if len(df) > 1 else 0.0
    
    # 52-week range
    if len(df) >= 5:
        hi_52w = float(df["close"].tail(252).max())
        lo_52w = float(df["close"].tail(252).min())
    else:
        hi_52w = lo_52w = float("nan")
    
    return {
        "as_of_utc": last_ts_utc,
        "as_of_ist": last_ts_ist,
        "days_lag": int(days_lag),
        "price": last_price,
        "pct_chg_1d": pct_chg_1d,
        "hi_52w": hi_52w,
        "lo_52w": lo_52w,
    }


def get_freshness_label(days_lag: int) -> tuple[str, str]:
    """
    Get freshness label and price label based on days lag.
    
    Args:
        days_lag: Number of days behind current date
        
    Returns:
        Tuple of (freshness_label, price_label)
    """
    if days_lag == 0:
        freshness = "LIVE"
        price_label = "current"
    elif days_lag <= 2:
        freshness = "RECENT"
        price_label = "last close"
    else:
        freshness = "STALE"
        price_label = "last close"
    
    return freshness, price_label


def get_range_position(price: float, lo_52w: float, hi_52w: float) -> str:
    """
    Get position within 52-week range.
    
    Args:
        price: Current price
        lo_52w: 52-week low
        hi_52w: 52-week high
        
    Returns:
        String describing position in range
    """
    if pd.isna(lo_52w) or pd.isna(hi_52w) or hi_52w <= lo_52w:
        return "unknown range"
    
    pct = (price - lo_52w) / (hi_52w - lo_52w)
    
    if pct < 0.15:
        return "near 52W low"
    elif pct < 0.4:
        return "lower range"
    elif pct < 0.6:
        return "mid-range"
    elif pct < 0.85:
        return "upper range"
    else:
        return "near 52W high"


def present_symbol_info(df_symbol: pd.DataFrame, symbol: str) -> dict:
    """
    Present comprehensive symbol information with explicit freshness.
    
    Args:
        df_symbol: OHLCV DataFrame for the symbol
        symbol: Symbol name
        
    Returns:
        Dictionary with formatted symbol information
    """
    meta = last_bar_info(df_symbol)
    
    price = meta["price"]
    chg = meta["pct_chg_1d"]
    days_lag = meta["days_lag"]
    asof = meta["as_of_ist"].strftime("%Y-%m-%d %H:%M %Z")
    
    # Get labels
    freshness, price_label = get_freshness_label(days_lag)
    
    # 52-week position
    range_pos = get_range_position(price, meta["lo_52w"], meta["hi_52w"])
    
    return {
        "symbol": symbol,
        "price": price,
        "chg_1d_pct": chg * 100.0,
        "range_tag": range_pos,
        "freshness": freshness,
        "as_of": asof,
        "price_label": price_label,
        "days_lag": days_lag,
        "hi_52w": meta["hi_52w"],
        "lo_52w": meta["lo_52w"],
    }



