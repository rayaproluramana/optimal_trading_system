"""
Gap Fill Utilities

Utilities for filling data gaps with external data sources.
"""

import pandas as pd
from typing import Callable, Optional

IST = "Asia/Kolkata"


def _ensure_utc(df: pd.DataFrame) -> pd.DataFrame:
    """Ensure DataFrame has UTC datetime column."""
    df = df.copy()
    
    # Handle case where date is in index
    if 'date' not in df.columns and isinstance(df.index, pd.DatetimeIndex):
        df = df.reset_index()
        if 'index' in df.columns:
            df = df.rename(columns={'index': 'date'})
        elif 'Date' in df.columns:
            df = df.rename(columns={'Date': 'date'})
    
    # Ensure date column exists
    if 'date' not in df.columns:
        raise ValueError("DataFrame must have a 'date' column or datetime index")
    
    df["date"] = pd.to_datetime(df["date"], utc=True, errors="coerce")
    return df.dropna(subset=["date"]).sort_values("date")


def _next_session_start(last_dt_utc: pd.Timestamp) -> pd.Timestamp:
    """
    Advance to next calendar day.
    Replace with your calendar_utils for precise NSE holiday handling.
    """
    return (last_dt_utc + pd.Timedelta(days=1)).normalize().tz_convert("UTC")


def gap_fill_prices(df_symbol: pd.DataFrame, fetch_func: Callable, symbol: str,
                    max_days: int = 10, end_ts: pd.Timestamp = None) -> pd.DataFrame:
    """
    If latest bar is older than 0 days, fetch the missing daily bars up to end_ts.
    Limits the fetch window to max_days to keep it fast/deterministic.
    
    Args:
        df_symbol: Existing price DataFrame
        fetch_func: Function that takes (symbol, start_utc, end_utc) and returns DataFrame
        symbol: Symbol to fetch data for
        max_days: Maximum days to fetch
        end_ts: End timestamp (tz-aware). If None, use current time.
        
    Returns:
        DataFrame with gap filled
    """
    if df_symbol is None or df_symbol.empty:
        return df_symbol

    df_symbol = _ensure_utc(df_symbol)

    last_dt = df_symbol["date"].max()
    
    # Use provided end_ts or current time
    if end_ts is not None:
        # Convert end_ts to IST if it's not already
        if end_ts.tzinfo is None:
            end_ts = end_ts.tz_localize(IST)
        elif end_ts.tzinfo != IST:
            end_ts = end_ts.tz_convert(IST)
        target_ist = end_ts
    else:
        now_ist = pd.Timestamp.now(tz=IST)
        # If market hasn't closed yet today, target end is yesterday IST 15:30 close
        market_closed_today = now_ist.hour >= 16 or (now_ist.hour == 15 and now_ist.minute >= 40)
        target_ist = now_ist.normalize() if not market_closed_today else now_ist
    
    end_utc = target_ist.tz_convert("UTC")

    # Bound the fetch window
    start_utc = _next_session_start(last_dt)
    if (end_utc - start_utc).days <= 0:
        return df_symbol  # up to date

    if (end_utc - start_utc).days > max_days:
        end_utc = start_utc + pd.Timedelta(days=max_days)

    try:
        add = fetch_func(symbol, start_utc, end_utc)
    except Exception:
        # Don't break the run if provider is unavailable
        return df_symbol

    if add is None or add.empty:
        return df_symbol

    add = _ensure_utc(add)
    out = (
        pd.concat([df_symbol, add], ignore_index=True)
          .drop_duplicates(subset=["date"])
          .sort_values("date")
    )
    return out


def enable_gap_fill(df_symbol: pd.DataFrame, symbol: str, fetch_func: Callable = None) -> pd.DataFrame:
    """
    Enable gap filling for a symbol's data.
    
    Args:
        df_symbol: Symbol's price data
        symbol: Symbol name
        fetch_func: Optional fetch function (uses mock if None)
        
    Returns:
        DataFrame with gaps filled
    """
    if fetch_func is None:
        # Use mock function for testing
        def mock_fetch_func(symbol: str, start_utc: pd.Timestamp, end_utc: pd.Timestamp) -> Optional[pd.DataFrame]:
            print(f"Mock fetch: {symbol} from {start_utc} to {end_utc}")
            return None
        
        fetch_func = mock_fetch_func
    
    return gap_fill_prices(df_symbol, fetch_func, symbol)
