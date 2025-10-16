"""
Datetime utilities for consistent timezone handling across the trading system.
"""
import pandas as pd
import pytz
import logging

logger = logging.getLogger(__name__)

NYSE = "America/New_York"

def to_nyse_naive(s):
    """
    Convert datetime series to NYSE timezone-naive dates.
    
    Args:
        s: datetime series (any timezone or naive)
        
    Returns:
        timezone-naive datetime series normalized to NYSE business days
    """
    s = pd.to_datetime(s, utc=True, errors="coerce")           # ensure aware UTC
    s = s.dt.tz_convert(NYSE)                                  # convert to NY time
    s = s.dt.tz_localize(None)                                  # make tz-naive
    return s.dt.normalize()                                     # 00:00 wall-clock

def canon_date(df, col="date"):
    """
    Canonicalize date column to NYSE timezone-naive and sort.
    
    Args:
        df: DataFrame with date column
        col: name of date column
        
    Returns:
        DataFrame with canonicalized dates
    """
    df = df.copy()
    df[col] = to_nyse_naive(df[col])
    
    # Sort by date and symbol if present
    sort_cols = [col]
    if "symbol" in df.columns:
        sort_cols.append("symbol")
    
    df.sort_values(sort_cols, inplace=True)
    df.reset_index(drop=True, inplace=True)
    return df

def assert_timezone_hygiene(df, date_col="date"):
    """
    Assert timezone hygiene for debugging.
    
    Args:
        df: DataFrame to check
        date_col: name of date column
    """
    # Check timezone-naive
    assert df[date_col].dt.tz is None, f"Date column {date_col} should be timezone-naive"
    
    # Check monotonic
    assert df[date_col].is_monotonic_increasing, f"Date column {date_col} should be sorted"
    
    # Check no duplicates
    assert not df[date_col].duplicated().any(), f"Date column {date_col} should have no duplicates"
    
    logger.debug(f"Timezone hygiene check passed for {date_col}")

def assert_no_lookahead(pnl_df, date_col="date", ret_col="ret"):
    """
    Assert no lookahead bias in P&L attribution.
    
    Args:
        pnl_df: P&L DataFrame
        date_col: name of date column
        ret_col: name of return column
    """
    if ret_col not in pnl_df.columns:
        return
        
    # Check for possible lookahead: returns on dates <= previous date
    leak = pnl_df[pnl_df[ret_col].notna() & (pnl_df[date_col] <= pnl_df[date_col].shift(1))]
    assert leak.empty, f"Possible lookahead in attribution join: {len(leak)} rows"
    
    logger.debug("No lookahead bias detected in P&L attribution")

