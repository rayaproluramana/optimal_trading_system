"""
Time Index Utilities

Utilities for ensuring consistent time-based indexing across all analysis modules.
"""

import pandas as pd


def ensure_time_index(df: pd.DataFrame, date_col: str = "date") -> pd.DataFrame:
    """
    Return df with a UTC DatetimeIndex sorted ascending.
    
    Args:
        df: DataFrame to normalize
        date_col: Name of the date column (if not using index)
        
    Returns:
        DataFrame with UTC DatetimeIndex, sorted ascending
    """
    if isinstance(df.index, pd.DatetimeIndex):
        idx = df.index
        if idx.tz is None:
            df = df.tz_localize("UTC")
        else:
            df = df.tz_convert("UTC")
        if not df.index.is_monotonic_increasing:
            df = df.sort_index()
        return df

    # fall back to column
    if date_col not in df.columns:
        raise KeyError(f"'{date_col}' missing for time index normalization")

    df = df.copy()
    df[date_col] = pd.to_datetime(df[date_col], utc=True, errors="raise")
    df = df.sort_values(date_col)
    return df.set_index(date_col)



