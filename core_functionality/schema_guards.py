from __future__ import annotations
import numpy as np
import pandas as pd
import logging
from typing import Optional

logger = logging.getLogger(__name__)

_EPOCH_S_MIN = 946684800          # 2000-01-01 in seconds
_EPOCH_S_MAX = 4102444800         # 2100-01-01 in seconds
_EPOCH_MS_MIN = _EPOCH_S_MIN * 1000
_EPOCH_MS_MAX = _EPOCH_S_MAX * 1000
_EPOCH_NS_MIN = _EPOCH_S_MIN * 1_000_000_000
_EPOCH_NS_MAX = _EPOCH_S_MAX * 1_000_000_000

def _looks_like_yyyymmdd_int(a: pd.Series) -> bool:
    if not np.issubdtype(a.dtype, np.number):
        return False
    # tolerate NaNs; check only finite
    b = a[np.isfinite(a)]
    # 8-digit integers in plausible date range (19000101..21001231)
    return (b >= 19000101).all() and (b <= 21001231).all() and (b.astype(np.int64) // 10000 >= 1900).all()

def _within(a: pd.Series, lo: int, hi: int) -> bool:
    if not np.issubdtype(a.dtype, np.number):
        return False
    b = a[np.isfinite(a)]
    return (b >= lo).all() and (b <= hi).all()

def _infer_epoch_unit(sample: pd.Series) -> Optional[str]:
    # work with a robust central value
    s = pd.to_numeric(sample.dropna(), errors="coerce")
    if s.empty:
        return None
    m = float(s.median())  # magnitude is what matters

    am = abs(m)
    # Rough orders of magnitude for "now" (2025):
    # seconds ~ 1e9, millis ~ 1e12, micros ~ 1e15, nanos ~ 1e18
    if am >= 1e17:
        return "ns"
    if am >= 1e14:
        return "us"
    if am >= 1e11:
        return "ms"
    if am >= 1e9:
        return "s"
    return None

def _parse_maybe_epoch(x: pd.Series) -> Optional[pd.Series]:
    unit = _infer_epoch_unit(x)
    if unit is None:
        return None
    dt = pd.to_datetime(x, unit=unit, errors="coerce", utc=True)
    # sanity-band: if the conversion lands wildly outside modern markets, reject
    if dt.notna().any():
        dmin, dmax = dt.min(), dt.max()
        if not (pd.Timestamp("1990-01-01", tz="UTC") <= dmin <= pd.Timestamp("2100-01-01", tz="UTC")):
            return None
    return dt

def parse_datetime_safely(s: pd.Series) -> pd.Series:
    """
    Vector-safe datetime parser:
    - If numbers look like YYYYMMDD -> parse with format.
    - Else if in seconds/ms/ns epoch ranges -> parse with that unit.
    - Else use generic parser (strings), never treat 'small' ints as epoch.
    Always returns tz-naive ns datetime; raises on suspicious 1970 collapse.
    """
    s = s.copy()

    # Ensure 1-D Series (guard also implemented in schema_utils, but double-safety here)
    if isinstance(s, pd.DataFrame):
        if s.shape[1] == 1:
            s = s.iloc[:, 0]
        else:
            # pick the column with 'date' in its name or first datetime-like
            for col in s.columns:
                if 'date' in str(col).lower():
                    s = s[col]; break
            else:
                s = s.iloc[:, 0]

    # Numeric paths first
    if np.issubdtype(s.dtype, np.number):
        if _looks_like_yyyymmdd_int(s):
            out = pd.to_datetime(s.astype('Int64').astype(str), format='%Y%m%d', errors='coerce')
        elif _within(s, _EPOCH_S_MIN, _EPOCH_S_MAX):
            out = pd.to_datetime(s, unit='s', utc=True, errors='coerce').dt.tz_convert('UTC').dt.tz_localize(None)
        elif _within(s, _EPOCH_MS_MIN, _EPOCH_MS_MAX):
            out = pd.to_datetime(s, unit='ms', utc=True, errors='coerce').dt.tz_convert('UTC').dt.tz_localize(None)
        elif _within(s, _EPOCH_NS_MIN, _EPOCH_NS_MAX):
            out = pd.to_datetime(s, unit='ns', utc=True, errors='coerce').dt.tz_convert('UTC').dt.tz_localize(None)
        else:
            # Not epoch-like -> refuse to interpret as epoch; fall through to generic
            out = pd.to_datetime(s, errors='coerce', utc=True).dt.tz_convert('UTC').dt.tz_localize(None)
    else:
        out = pd.to_datetime(s, errors='coerce', utc=True).dt.tz_convert('UTC').dt.tz_localize(None)

    # Harden against silent epoch collapse
    # If too many 1970-01-01 or a single degenerate date, raise loudly.
    if out.notna().any():
        values = out.dropna()
        if (values.dt.year == 1970).mean() > 0.2:  # 20%+ of dates at 1970 is suspicious in your pipeline
            raise ValueError("Suspicious 1970 epoch collapse detected in date column")
        # Also guard single-unique-date (the duplicates symptom you saw)
        if values.dt.normalize().nunique() <= 1:
            raise ValueError("Suspicious degenerate dates (single unique trade date) after normalization")
    return out

def _drop_duplicate_columns(df: pd.DataFrame, context: str = "") -> pd.DataFrame:
    """Remove duplicate-named columns, keeping the leftmost copy."""
    if not isinstance(df, pd.DataFrame):
        return df
    dup_mask = df.columns.duplicated(keep="first")
    if dup_mask.any():
        dropped = df.columns[dup_mask].tolist()
        logging.warning("Removed duplicate columns%s: %s",
                        f" in {context}" if context else "", dropped)
        df = df.loc[:, ~dup_mask]
    return df

def _dedupe_columns(df, ctx, logger=None):
    """Remove duplicate columns from DataFrame."""
    dupes = df.columns[df.columns.duplicated()].tolist()
    if dupes and logger is not None:
        logger.warning("Removed duplicate columns in %s: %s", ctx, dupes)
    return df.loc[:, ~df.columns.duplicated(keep="first")]

# Old epoch constants removed - now using parse_datetime_safely

def ensure_symbol_date_cols(df: pd.DataFrame,
                            symbol_col: str = "symbol",
                            date_col: str = "date") -> pd.DataFrame:
    """
    Robustly normalize symbol and date columns without corruption.
    Never coerces symbol to datetime; intelligently handles date epoch detection.
    """
    if df is None or df.empty:
        return df

    # SYMBOL: force string, never datetime
    if symbol_col in df.columns:
        if not pd.api.types.is_string_dtype(df[symbol_col]):
            logger.debug(f"Converting {symbol_col} to string dtype")
            df[symbol_col] = df[symbol_col].astype(str)

    # DATE: use bulletproof datetime parsing
    if date_col in df.columns:
        if not pd.api.types.is_datetime64_any_dtype(df[date_col]):
            s = df[date_col]
            logger.debug(f"Repairing {date_col} column, dtype: {s.dtype}")
            # Use bulletproof datetime parsing
            df[date_col] = parse_datetime_safely(s)

    # Final validation
    if date_col in df.columns:
        valid_dates = df[date_col].notna().sum()
        total_dates = len(df[date_col])
        logger.debug(f"Date column repair: {valid_dates}/{total_dates} valid dates")
    
    return df

def enforce_symbol_date_schema(df: pd.DataFrame, context: str = "") -> pd.DataFrame:
    """
    Enforce canonical schema: symbol as string, date as tz-aware UTC datetime.
    """
    if df is None or df.empty:
        logger.warning(f"Empty DataFrame in enforce_symbol_date_schema: {context}")
        return df
    
    # 0) always dedupe columns first
    df = _drop_duplicate_columns(df, context or "enforce_symbol_date_schema")

    # (optional) better logging
    try:
        logging.info("%s: columns=%s", context or "schema_guard", df.columns.tolist())
    except Exception:
        logging.info("%s: columns logging skipped", context or "schema_guard")

    # 1) ensure 'date' exists
    if "date" not in df.columns:
        # DatetimeIndex path
        if isinstance(df.index, pd.DatetimeIndex):
            df = df.reset_index().rename(columns={"index": "date"})
        # MultiIndex path
        elif isinstance(df.index, pd.MultiIndex) and "date" in (df.index.names or []):
            df = df.reset_index("date")
        else:
            raise KeyError(f"{context}: no 'date' column or DatetimeIndex present")

    # 2) after dedupe, df['date'] must be a Series
    if isinstance(df["date"], pd.DataFrame):
        # keep the first one; we already deduped, but belt-and-suspenders
        df = _drop_duplicate_columns(df, f"{context} (reducing 'date')")
        if isinstance(df["date"], pd.DataFrame):
            df["date"] = df["date"].iloc[:, 0]

    # 3) normalize dtype + tz
    # 1) drop duplicate column labels first (keeps first "date")
    df = _dedupe_columns(df, context, logger)

    # 2) force to UTC then make tz-naive (normalized) so all downstream joins match
    s = pd.to_datetime(df["date"], utc=True, errors="coerce")
    if pd.api.types.is_datetime64tz_dtype(s):
        s = s.dt.tz_convert("UTC").dt.tz_localize(None)
    else:
        # already naive; treat values as UTC and keep naive representation
        s = s.dt.tz_localize(None)
    df["date"] = s.dt.normalize()

    # 4) symbol hygiene
    if "symbol" in df.columns:
        df["symbol"] = df["symbol"].astype(str)

    return df

def validate_merge_keys(left: pd.DataFrame, right: pd.DataFrame, keys: tuple = ("symbol", "date")) -> None:
    """
    Validate that merge keys have correct dtypes before merging.
    """
    for k in keys:
        if k not in left.columns or k not in right.columns:
            raise ValueError(f"safe_merge: missing key '{k}' in one or both DataFrames")
    
    # Validate symbol columns
    if not pd.api.types.is_string_dtype(left["symbol"]) or not pd.api.types.is_string_dtype(right["symbol"]):
        raise TypeError(f"safe_merge: 'symbol' must be string on both sides. Left: {left['symbol'].dtype}, Right: {right['symbol'].dtype}")
    
    # Validate date columns
    if not pd.api.types.is_datetime64_any_dtype(left["date"]) or not pd.api.types.is_datetime64_any_dtype(right["date"]):
        raise TypeError(f"safe_merge: 'date' must be datetime on both sides. Left: {left['date'].dtype}, Right: {right['date'].dtype}")

def ensure_pivot_alignment(weights_df: pd.DataFrame, prices_df: pd.DataFrame) -> tuple:
    """
    Ensure weights and prices DataFrames are properly aligned for pivot operations.
    """
    logger.debug("Ensuring pivot alignment")
    
    # Enforce schema on both DataFrames
    weights_df = enforce_symbol_date_schema(weights_df, "weights_for_pivot")
    prices_df = enforce_symbol_date_schema(prices_df, "prices_for_pivot")
    
    # Create wide format DataFrames
    W_wide = weights_df.pivot(index="date", columns="symbol", values="weight").sort_index()
    P_wide = prices_df.pivot(index="date", columns="symbol", values="close").sort_index()
    
    # Find common symbols
    common_symbols = sorted(set(W_wide.columns) & set(P_wide.columns))
    if not common_symbols:
        missing_w = sorted(set(P_wide.columns) - set(W_wide.columns))[:10]
        missing_p = sorted(set(W_wide.columns) - set(P_wide.columns))[:10]
        raise AssertionError(f"No overlapping symbols. Missing_in_weights={missing_w}, Missing_in_prices={missing_p}")
    
    logger.debug(f"Pivot alignment: {len(common_symbols)} common symbols")
    
    # Return aligned DataFrames
    return W_wide[common_symbols], P_wide[common_symbols]

def pre_metrics_sanity_check(W_wide: pd.DataFrame, context: str = "") -> None:
    """
    Pre-metrics sanity check to catch degenerate portfolios early.
    """
    if W_wide.empty:
        raise AssertionError(f"Empty weights DataFrame in {context}")
    
    n_effective_days = int((W_wide.abs().sum(axis=1) > 0).sum())
    if n_effective_days == 0:
        raise AssertionError(f"Zero effective trading days in {context}")
    
    logger.debug(f"Pre-metrics check passed for {context}: {n_effective_days} effective days")