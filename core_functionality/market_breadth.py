"""
Market Breadth Computation

Computes market breadth indicators from universe data without external dependencies.
"""

import pandas as pd
import numpy as np
from typing import Dict, Any, Optional


def build_universe_df(data_by_symbol: Dict[str, pd.DataFrame], asof_ts: pd.Timestamp) -> pd.DataFrame:
    """
    Build universe DataFrame from loaded symbol data.
    
    Args:
        data_by_symbol: Dictionary mapping symbols to DataFrames
        asof_ts: As-of timestamp for filtering
        
    Returns:
        DataFrame with columns ['date', 'symbol', 'close']
    """
    parts = []
    for sym, df in data_by_symbol.items():
        if df is None or df.empty: 
            continue
        
        # Handle both index-based and column-based dates
        if isinstance(df.index, pd.DatetimeIndex):
            df_copy = df.reset_index()
            if 'index' in df_copy.columns:
                df_copy = df_copy.rename(columns={'index': 'date'})
        else:
            df_copy = df.copy()
            
        # Filter by asof_ts and select required columns
        if 'date' in df_copy.columns:
            df_copy['date'] = pd.to_datetime(df_copy['date'], utc=True)
            d = df_copy.loc[df_copy["date"] <= asof_ts, ["date", "close"]].copy()
            d["symbol"] = sym
            parts.append(d)
    
    if not parts:
        return pd.DataFrame(columns=["date", "symbol", "close"])
    
    uni = pd.concat(parts, ignore_index=True)
    # Ensure dtypes and timezone
    uni["date"] = pd.to_datetime(uni["date"], utc=True).dt.tz_convert("Asia/Kolkata")
    return uni


def compute_simple_breadth(universe_df: pd.DataFrame, asof_ts: pd.Timestamp) -> Dict[str, Any]:
    """
    Compute simple breadth indicators from universe data.
    
    Returns a dict with keys: advances, declines, unchanged, pct_above_50dma, pct_above_200dma, n
    
    Args:
        universe_df: DataFrame with columns ['date', 'symbol', 'close']
        asof_ts: As-of timestamp for analysis
        
    Returns:
        Dictionary with breadth indicators
    """
    if universe_df is None or universe_df.empty:
        return {
            "advances": 0, 
            "declines": 0, 
            "unchanged": 0,
            "pct_above_50dma": 0.0, 
            "pct_above_200dma": 0.0, 
            "n": 0
        }

    # Filter data up to asof_ts
    df = universe_df[universe_df["date"] <= asof_ts].copy()
    
    if df.empty:
        return {
            "advances": 0, 
            "declines": 0, 
            "unchanged": 0,
            "pct_above_50dma": 0.0, 
            "pct_above_200dma": 0.0, 
            "n": 0
        }

    # Get last two closes per symbol for daily returns
    last = (df.sort_values(["symbol", "date"])
              .groupby("symbol").tail(2)
              .copy())
    
    if len(last) < 2:
        return {
            "advances": 0, 
            "declines": 0, 
            "unchanged": 0,
            "pct_above_50dma": 0.0, 
            "pct_above_200dma": 0.0, 
            "n": 0
        }
    
    # Mark prev/last per symbol
    last["rn"] = last.groupby("symbol").cumcount(ascending=True)
    prev = last[last["rn"] == 0].set_index("symbol")[["close"]].rename(columns={"close": "prev_close"})
    curr = last[last["rn"] == 1].set_index("symbol")[["close", "date"]].rename(columns={"close": "last_close"})
    pair = curr.join(prev, how="left").dropna()

    if pair.empty:
        return {
            "advances": 0, 
            "declines": 0, 
            "unchanged": 0,
            "pct_above_50dma": 0.0, 
            "pct_above_200dma": 0.0, 
            "n": 0
        }

    # Calculate daily returns
    ret = (pair["last_close"] / pair["prev_close"] - 1.0)
    advances = int((ret > 0).sum())
    declines = int((ret < 0).sum())
    unchanged = int((ret == 0).sum())
    n = len(pair)

    # Calculate DMA percentages
    try:
        # Pivot to get price matrix
        closes = df.pivot_table(index="date", columns="symbol", values="close").sort_index()
        
        if closes.empty or len(closes) < 5:
            pct_above_50 = 50.0
            pct_above_200 = 50.0
        else:
            # Calculate moving averages
            ma50 = closes.rolling(50, min_periods=5).mean()
            ma200 = closes.rolling(200, min_periods=20).mean()
            
            # Get last available data
            last_row = closes.loc[:asof_ts].tail(1)
            last_ma50 = ma50.loc[:asof_ts].tail(1).reindex_like(last_row)
            last_ma200 = ma200.loc[:asof_ts].tail(1).reindex_like(last_row)

            # Calculate percentages above moving averages
            if not last_row.empty and not last_ma50.empty:
                pct_above_50 = float(((last_row > last_ma50).sum(axis=1) / last_row.count(axis=1)).fillna(0).iloc[-1] * 100)
            else:
                pct_above_50 = 50.0
                
            if not last_row.empty and not last_ma200.empty:
                pct_above_200 = float(((last_row > last_ma200).sum(axis=1) / last_row.count(axis=1)).fillna(0).iloc[-1] * 100)
            else:
                pct_above_200 = 50.0
                
    except Exception:
        # Fallback to neutral values if calculation fails
        pct_above_50 = 50.0
        pct_above_200 = 50.0

    return {
        "advances": advances, 
        "declines": declines, 
        "unchanged": unchanged,
        "pct_above_50dma": round(pct_above_50, 1),
        "pct_above_200dma": round(pct_above_200, 1),
        "n": n
    }


def staleness_label(last_dt: pd.Timestamp, asof_ts: pd.Timestamp, tz: str = "Asia/Kolkata") -> str:
    """
    Calculate staleness label based on date comparison in specified timezone.
    
    Args:
        last_dt: Last data timestamp
        asof_ts: As-of timestamp
        tz: Timezone for comparison
        
    Returns:
        Staleness label string
    """
    import pytz
    
    tzinfo = pytz.timezone(tz)
    
    # Ensure both timestamps are timezone-aware
    if last_dt.tzinfo is None: 
        last_dt = last_dt.tz_localize(tzinfo)
    if asof_ts.tzinfo is None: 
        asof_ts = asof_ts.tz_localize(tzinfo)
    
    # Convert to target timezone and extract dates
    last_d = last_dt.astimezone(tzinfo).date()
    asof_d = asof_ts.astimezone(tzinfo).date()
    
    lag_days = (asof_d - last_d).days
    
    if lag_days <= 0:  
        return "LIVE"
    if lag_days == 1:  
        return "RECENT"
    return f"STALE ({lag_days}d)"



