#!/usr/bin/env python3
"""
Timezone Utilities for Data Pipeline
====================================

Provides UTC coercion utilities to handle timezone-aware and timezone-naive
datetime objects consistently across the data pipeline.
"""

from __future__ import annotations
import pandas as pd
import logging

logger = logging.getLogger(__name__)

# Exchange timezone for NSE
EXCHANGE_TZ = "Asia/Kolkata"


def to_utc_timestamp(ts) -> pd.Timestamp:
    """
    Return tz-aware UTC Timestamp from string/datetime/np64;
    localize naive to EXCHANGE_TZ first.

    Args:
        ts: Timestamp-like object (string, datetime, np.datetime64)

    Returns:
        pd.Timestamp with UTC timezone
    """
    t = pd.Timestamp(ts)
    if t.tzinfo is None:
        t = t.tz_localize(EXCHANGE_TZ)
    return t.tz_convert("UTC")


def to_utc_series(s: pd.Series) -> pd.Series:
    """
    Coerce a date-like Series to tz-aware UTC.
    Localize naive to EXCHANGE_TZ first.

    Args:
        s: pandas Series with datetime-like data

    Returns:
        pandas Series with UTC timezone
    """
    s = pd.to_datetime(s, errors="coerce")
    if getattr(s.dt, "tz", None) is None:
        s = s.dt.tz_localize(EXCHANGE_TZ)
    else:
        # if already tz-aware (maybe IST/UTC/other), keep and convert
        pass
    return s.dt.tz_convert("UTC")


def set_utc_index(df: pd.DataFrame, date_col: str = "date") -> pd.DataFrame:
    """
    Return a copy with UTC tz-aware DatetimeIndex built from date_col.

    Args:
        df: DataFrame with date column
        date_col: Name of the date column

    Returns:
        DataFrame with UTC DatetimeIndex
    """
    if date_col not in df.columns:
        raise KeyError(f"Missing '{date_col}' column in DataFrame")
    idx = to_utc_series(df[date_col])
    out = df.drop(columns=[date_col]).copy()
    out.index = idx
    return out


def slice_utc(df: pd.DataFrame, start, end) -> pd.DataFrame:
    """
    UTC-safe slicing regardless of input tz-naive/aware bounds.
    Returns available data even if it doesn't exactly match the requested range.

    Args:
        df: DataFrame to slice
        start: Start timestamp (any format)
        end: End timestamp (any format)

    Returns:
        Sliced DataFrame with UTC index
    """
    if df.empty:
        return df

    s = to_utc_timestamp(start)
    e = to_utc_timestamp(end)

    # Ensure index is tz-aware UTC
    if getattr(df.index, "tz", None) is None:
        df = df.copy()
        df.index = df.index.tz_localize(EXCHANGE_TZ).tz_convert("UTC")
    else:
        df = df.tz_convert("UTC") if hasattr(df, "tz_convert") else df

    # Get the actual data range
    actual_start = df.index.min()
    actual_end = df.index.max()

    # Use the intersection of requested and available data
    effective_start = max(s, actual_start)
    effective_end = min(e, actual_end)

    # If there's no overlap, return empty DataFrame
    if effective_start > effective_end:
        return df.iloc[0:0]  # Return empty DataFrame with same structure

    return df.loc[(df.index >= effective_start) & (df.index <= effective_end)]


def audit_panel(df: pd.DataFrame, name: str):
    """
    Audit panel timezone and date range.

    Args:
        df: DataFrame to audit
        name: Name for logging
    """
    try:
        tz = getattr(df.index, "tz", None)
        logger.info(
            "%s index tz=%s, date range: %s → %s, rows=%d",
            name,
            getattr(tz, "zone", tz),
            str(df.index.min()),
            str(df.index.max()),
            len(df),
        )
    except Exception as e:
        logger.warning("Failed to audit panel %s: %s", name, e)
