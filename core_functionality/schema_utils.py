from __future__ import annotations
import pandas as pd
import numpy as np
import logging

logger = logging.getLogger(__name__)

TZ = "Asia/Kolkata"
DATE_LIKE = {"date", "datetime", "timestamp", "time", "dt", "day", "month", "year"}


def _parse_maybe_epoch(obj: pd.Series) -> pd.Series:
    s = pd.to_numeric(obj, errors="coerce")
    med = np.nanmedian(s.values) if s.notna().any() else np.nan
    if np.isnan(med):
        return pd.to_datetime(obj, errors="coerce", utc=True)
    unit = "ms" if med > 1e11 else "s"
    return pd.to_datetime(s, unit=unit, utc=True)


def _to_ist_naive(utc_ts: pd.Series) -> pd.Series:
    return utc_ts.dt.tz_convert(TZ).dt.normalize().dt.tz_localize(None)


def sanitize_date_columns(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()

    # Ensure symbol surfaced and normalized early
    if "symbol" in df.columns:
        df["symbol"] = df["symbol"].astype(str).str.strip().str.upper()
    elif isinstance(df.index, pd.MultiIndex) and "symbol" in (df.index.names or []):
        df = df.reset_index()
        df["symbol"] = df["symbol"].astype(str).str.strip().str.upper()
    else:
        raise ValueError("sanitize_date_columns: missing 'symbol' column/index")

    # Surface 'date' robustly, including post-reset frames
    if "date" in df.columns:
        raw = df["date"]
    elif isinstance(df.index, pd.DatetimeIndex):
        df = df.reset_index().rename(columns={"index": "date"})
        raw = df["date"]
    elif isinstance(df.index, pd.MultiIndex) and "date" in (df.index.names or []):
        df = df.reset_index()
        raw = df["date"]
    else:
        # Handle level_0/level_1 from MultiIndex reset_index() without proper names
        if "level_1" in df.columns and "level_0" in df.columns:
            # Assume level_0 is symbol and level_1 is date (typical MultiIndex order)
            df = df.rename(columns={"level_1": "date"})
            raw = df["date"]
        else:
            candidates = [
                c
                for c in df.columns
                if c in ("date", "Date", "DATE", "index")
                or any(k in c.lower() for k in ("date", "time", "timestamp", "datetime"))
            ]
            if not candidates:
                raise ValueError("sanitize_date_columns: 'date' not found and no DatetimeIndex")
            df = df.rename(columns={candidates[0]: "date"})
            raw = df["date"]

    # Parse to UTC (handle tz-aware datetimes without numpy dtype checks)
    try:
        from pandas.api.types import is_datetime64tz_dtype
    except Exception:
        is_datetime64tz_dtype = lambda x: False  # fallback

    if is_datetime64tz_dtype(raw.dtype):
        # Already tz-aware; convert to UTC
        utc = pd.Series(raw).dt.tz_convert("UTC")
    elif np.issubdtype(getattr(raw, "dtype", type("O", (), {})), np.number):
        utc = _parse_maybe_epoch(raw)
    else:
        utc = pd.to_datetime(raw, errors="coerce", utc=True)

    # Drop unparseable
    if utc.isna().any():
        keep = ~utc.isna()
        df = df.loc[keep].copy()
        utc = utc.loc[keep]

    # Convert to IST tz-naive calendar day
    df["date"] = _to_ist_naive(utc)

    # Guard against epoch garbage
    try:
        too_early = df["date"] < pd.Timestamp("1990-01-01")
        if too_early.any():
            df.loc[too_early, "date"] = pd.NaT
    except Exception:
        pass

    # Drop duplicates on ['symbol','date']
    df = df.sort_values(["symbol", "date"], kind="mergesort").drop_duplicates(
        subset=["symbol", "date"], keep="last"
    )
    return df


def as_symbol_date_index(df: pd.DataFrame) -> pd.DataFrame:
    """
    Ensure MultiIndex [symbol, date] (tz-naive, IST-calendar aligned).
    Accepts either columns ['symbol','date'] or MultiIndex.
    """
    if isinstance(df.index, pd.MultiIndex) and set(df.index.names) == {"symbol", "date"}:
        sym = df.index.get_level_values("symbol").astype(str).str.strip()
        dt = pd.to_datetime(df.index.get_level_values("date"))
    else:
        assert {"symbol", "date"}.issubset(df.columns), "Need symbol/date"
        sym = df["symbol"].astype(str).str.strip()
        dt = pd.to_datetime(df["date"])

    # Convert UTC→IST calendar day, make tz-naive
    from pandas.api.types import is_datetime64tz_dtype

    if is_datetime64tz_dtype(dt):
        # Already tz-aware; convert to IST
        dt = dt.dt.tz_convert(TZ).dt.normalize().dt.tz_localize(None)
    else:
        # tz-naive; assume UTC and convert to IST
        dt = (
            dt.dt.tz_localize("UTC", nonexistent="shift_forward", ambiguous="NaT")
            .dt.tz_convert(TZ)
            .dt.normalize()
            .dt.tz_localize(None)
        )

    out = df.copy()
    out.index = pd.MultiIndex.from_arrays([sym, dt], names=["symbol", "date"])
    for c in ("symbol", "date"):
        if c in out.columns:
            out = out.drop(columns=c)
    return out.sort_index()


import functools
from typing import Iterable
from core_functionality.tz_utils import to_utc_series


def ensure_symbol_date_cols(
    df: pd.DataFrame, symbol_col: str = "symbol", date_col: str = "date"
) -> pd.DataFrame:
    """
    Return a copy with explicit 'symbol' and 'date' columns (UTC tz-aware).
    - Handles DatetimeIndex / MultiIndex / 'timestamp' col
    - Uppercases symbol
    """
    x = df.copy()
    # Pull out date
    if date_col not in x.columns:
        if isinstance(x.index, pd.DatetimeIndex):
            x = x.reset_index().rename(columns={"index": date_col})
        elif isinstance(x.index, pd.MultiIndex) and date_col in x.index.names:
            # Properly reset MultiIndex to preserve column names
            x = x.reset_index()
            # Ensure the columns are properly named after reset_index
            if "level_0" in x.columns and symbol_col not in x.columns:
                x = x.rename(columns={"level_0": symbol_col})
            if "level_1" in x.columns and date_col not in x.columns:
                x = x.rename(columns={"level_1": date_col})
        elif "timestamp" in x.columns:
            x = x.rename(columns={"timestamp": date_col})
        else:
            # tolerate if date already present under different name
            candidates = [c for c in x.columns if "date" in c.lower()]
            if candidates:
                x = x.rename(columns={candidates[0]: date_col})
            else:
                raise KeyError(f"'{date_col}' not found and no DatetimeIndex")
    # Pull out symbol
    if symbol_col not in x.columns:
        if isinstance(x.index, pd.MultiIndex) and symbol_col in x.index.names:
            # Properly reset MultiIndex to preserve column names
            x = x.reset_index()
            # Ensure the columns are properly named after reset_index
            if "level_0" in x.columns and symbol_col not in x.columns:
                x = x.rename(columns={"level_0": symbol_col})
            if "level_1" in x.columns and date_col not in x.columns:
                x = x.rename(columns={"level_1": date_col})
        else:
            candidates = [
                n for n in x.columns if n.lower() in ("ticker", "secid", "security", "name")
            ]
            if candidates:
                x = x.rename(columns={candidates[0]: symbol_col})
            elif symbol_col not in x.columns:
                raise KeyError(f"'{symbol_col}' not found")
    # Normalize
    x[symbol_col] = x[symbol_col].astype(str).str.upper()
    x[date_col] = to_utc_series(x[date_col])
    return x


def to_wide(
    df: pd.DataFrame, value_col: str, symbol_col: str = "symbol", date_col: str = "date"
) -> pd.DataFrame:
    """Pivot to names×dates wide; sorted, with float dtype."""
    z = ensure_symbol_date_cols(df, symbol_col, date_col)
    w = z.pivot_table(index=symbol_col, columns=date_col, values=value_col, aggfunc="first")
    return w.sort_index().sort_index(axis=1).astype(float)


def left_join_on_symbol_date(
    left: pd.DataFrame, right: pd.DataFrame, cols_right: Iterable[str]
) -> pd.DataFrame:
    """Safe inner join on ['symbol','date'] after canonicalization."""
    L = ensure_symbol_date_cols(left)
    R = ensure_symbol_date_cols(right)[["symbol", "date", *cols_right]]
    return L.merge(R, on=["symbol", "date"], how="inner")


def with_symbol_date_columns(fn):
    """Decorator: auto-normalize any DataFrame args (portfolio/prices/returns) to have ['symbol','date'] cols."""

    @functools.wraps(fn)
    def wrapper(*args, **kwargs):
        def norm(v):
            try:
                if isinstance(v, pd.DataFrame):
                    return ensure_symbol_date_cols(v)
            except Exception:
                return v
            return v

        new_args = tuple(norm(a) for a in args)
        new_kwargs = {k: norm(v) for k, v in kwargs.items()}
        return (
            fn(new_args[0] if len(new_args) == 1 else new_args, **new_kwargs)
            if fn.__code__.co_argcount <= 1
            else fn(*new_args, **new_kwargs)
        )

    return wrapper


def to_utc_date(series):
    # UTC-aware midnight for joins/keys
    s = to_utc_series(series)
    return s.dt.normalize()


# --- NEW: de-dupe and safe merge utilities for attribution and diagnostics ---
def dedupe_on(
    df: pd.DataFrame, keys=("symbol", "date"), sort_by=None, keep: str = "last"
) -> pd.DataFrame:
    x = df.copy()
    if sort_by is not None:
        x = x.sort_values(sort_by, kind="mergesort")
    return x.drop_duplicates(list(keys), keep=keep)


def merge_safe(
    left: pd.DataFrame,
    right: pd.DataFrame,
    on,
    how: str = "left",
    validate: str = "m:1",
    suffixes=("", "_r"),
) -> pd.DataFrame:
    return left.merge(right, on=list(on), how=how, validate=validate, suffixes=suffixes)


def drop_dupe_columns(df: pd.DataFrame) -> pd.DataFrame:
    return df.loc[:, ~pd.Index(df.columns).duplicated(keep="first")]
