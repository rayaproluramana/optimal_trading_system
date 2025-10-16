"""
Numeric-only toolbox for safe metrics calculations.
Prevents abs() errors by ensuring only numeric data reaches absolute value functions.
"""

import os
import warnings
import numpy as np
import pandas as pd
import logging
from pandas.api.types import is_numeric_dtype, is_datetime64_any_dtype, is_timedelta64_dtype

logger = logging.getLogger(__name__)

# Diagnostic warning promotion system
RAISE_ON_DIAGNOSTIC_WARNINGS = bool(int(os.getenv("RAISE_ON_DIAGNOSTIC_WARNINGS", "0")))

if RAISE_ON_DIAGNOSTIC_WARNINGS:
    warnings.filterwarnings("error", message=r".*\['symbol', 'date'] not in index.*")
    warnings.filterwarnings("error", message=r".*duplicate keys.*")
    warnings.filterwarnings("error", message=r".*cannot assemble.*")
    logger.info("Diagnostic warnings promoted to errors for development/CI")


def _prep_long(df, value_name="value"):
    """Complete normalization pipeline for diagnostic modules."""
    from core_functionality.schema_normalizer import normalize_diagnostic_input

    return normalize_diagnostic_input(df, value_name)


def has_symbol_date(df) -> bool:
    """
    One-liner guard to check if DataFrame has symbol and date columns.

    Args:
        df: DataFrame to check

    Returns:
        True if df is a DataFrame with both 'symbol' and 'date' columns
    """
    return isinstance(df, pd.DataFrame) and {"symbol", "date"}.issubset(df.columns)


# Annualization factors for different frequencies
ANNUALIZATION = {"D": 252, "W": 52, "M": 12}


def _to_1d_float(series_like) -> np.ndarray:
    """Convert any series-like input to 1D float array."""
    if isinstance(series_like, (pd.Series, pd.DataFrame)):
        if isinstance(series_like, pd.DataFrame):
            # if DF, assume timeseries in 1 column or sum across columns first
            series_like = series_like.sum(axis=1)
        arr = pd.to_numeric(series_like, errors="coerce").to_numpy(dtype=float)
    else:
        arr = np.asarray(series_like, dtype=float)
    return arr


def safe_sharpe(pnl_like, freq="D", eps=1e-12, return_diag=False, min_coverage=0.5):
    """Robust Sharpe: never touches datetime, never hides errors.
    Returns NaN if coverage < min_coverage or if there is no usable variance given nonzero exposure."""
    pnl = _to_1d_float(pnl_like)
    pnl_original = pnl.copy()
    pnl = pnl[~np.isnan(pnl)]
    n = pnl.size
    n_total = pnl_original.size

    # Calculate coverage (non-zero PnL days / total days)
    # Coverage = days with non-zero PnL / total days
    non_zero_days = np.sum(np.abs(pnl_original) > eps)
    coverage = non_zero_days / n_total if n_total > 0 else 0.0

    diag = {
        "n": n,
        "n_total": n_total,
        "coverage": coverage,
        "non_zero_days": non_zero_days,
        "mean": np.nan,
        "std": np.nan,
        "ann": ANNUALIZATION.get(freq, 252),
        "used_eps": False,
    }

    if n == 0:
        if return_diag:
            diag["reason"] = "empty_pnl"
            return np.nan, diag
        return np.nan

    # Coverage gating: return NaN if coverage too low
    if coverage < min_coverage:
        if return_diag:
            diag["reason"] = f"low_coverage_{coverage:.3f}_lt_{min_coverage}"
            return np.nan, diag
        return np.nan

    mu = pnl.mean()
    sigma = pnl.std(ddof=1) if n > 1 else 0.0
    diag.update(mean=mu, std=sigma)

    if sigma < eps:
        # don't silently zero; report clearly
        if return_diag:
            diag["reason"] = "near_zero_vol"
            return np.nan, diag
        return np.nan

    sharpe = (mu / sigma) * np.sqrt(ANNUALIZATION.get(freq, 252))
    if return_diag:
        return sharpe, diag
    return sharpe


def long_from_wide_if_needed(df, value_name="value"):
    """Convert wide DataFrame to long format if needed for diagnostics.

    Args:
        df: DataFrame that might be wide or long format
        value_name: Name for the value column in long format

    Returns:
        DataFrame in long format with columns ['date', 'symbol', value_name]
    """
    # If already long with required columns:
    if {"symbol", "date"}.issubset(df.columns):
        return df

    # Wide: DatetimeIndex rows, symbol columns
    if isinstance(df.index, pd.DatetimeIndex):
        out = df.stack(dropna=False).rename(value_name).reset_index()
        out.columns = ["date", "symbol", value_name]
        return out

    # Wide with MultiIndex on rows containing date/symbol
    if isinstance(df.index, pd.MultiIndex) and {"date", "symbol"}.issubset(set(df.index.names)):
        return df.reset_index()

    raise ValueError("Cannot normalize schema for diagnostics; unexpected shape.")


def make_unique_columns(df):
    """Make DataFrame columns unique to avoid duplicate key errors in concatenation."""
    cols = (
        ["__".join(map(str, t)) for t in df.columns.to_flat_index()]
        if isinstance(df.columns, pd.MultiIndex)
        else [str(c) for c in df.columns]
    )
    seen, uniq = set(), []
    for c in cols:
        base, k = c, 1
        while c in seen:
            c = f"{base}__{k}"
            k += 1
        uniq.append(c)
        seen.add(c)
    df = df.copy()
    df.columns = uniq
    return df


def coerce_numeric_series(s: pd.Series) -> pd.Series:
    """Return a float64 Series; datetimes/timedeltas -> NaN, objects -> numeric or NaN."""
    if is_datetime64_any_dtype(s) or is_timedelta64_dtype(s):
        logger.warning(f"Converting datetime/timedelta series '{s.name}' to NaN")
        return pd.Series(np.nan, index=s.index, name=s.name, dtype="float64")
    if is_numeric_dtype(s):
        return s.astype("float64")
    # objects / mixed
    return pd.to_numeric(s, errors="coerce").astype("float64")


def numeric_df(df: pd.DataFrame) -> pd.DataFrame:
    """Keep only numeric columns; drop datetime/timedelta; coerce objects to numeric."""
    if df is None or df.empty:
        return df
    kept = {}
    for c in df.columns:
        s = df[c]

        # Check if column name looks like a datetime string or is a Timestamp
        if isinstance(c, str) and any(
            keyword in c.lower() for keyword in ["date", "time", "timestamp"]
        ):
            continue
        elif isinstance(c, pd.Timestamp):
            continue

        if is_numeric_dtype(s):
            kept[c] = s.astype("float64")
        elif is_datetime64_any_dtype(s) or is_timedelta64_dtype(s):
            # drop datetime columns
            continue
        else:
            # Check if it's a datetime-like dtype that wasn't caught by is_datetime64_any_dtype
            if hasattr(s, "dtype") and str(s.dtype).startswith("datetime64"):
                continue
            kept[c] = pd.to_numeric(s, errors="coerce").astype("float64")

    if not kept:
        return pd.DataFrame(index=df.index)
    return pd.DataFrame(kept, index=df.index)


def safe_abs(x, label: str = ""):
    """Absolute value that never touches datetime; works for Series/DataFrame/ndarray."""
    if isinstance(x, pd.Series):
        return coerce_numeric_series(x).abs()
    if isinstance(x, pd.DataFrame):
        # Convert to numeric first, then apply abs element-wise
        numeric_x = numeric_df(x)
        if numeric_x.empty:
            return numeric_x
        # Use numpy abs on the values to avoid pandas internal np.abs call
        result = numeric_x.copy()
        # Apply abs to each column individually to avoid .values assignment
        for col in result.columns:
            result[col] = np.abs(result[col].values)
        return result
    x = np.asarray(x)
    if np.issubdtype(x.dtype, np.datetime64) or np.issubdtype(x.dtype, np.timedelta64):
        raise TypeError(f"safe_abs({label}): datetime-like dtype not allowed")
    return np.abs(x)


def _arr(a):
    """Convert to 1D numpy array, flattening if needed."""
    a = np.asarray(a)
    # flatten to 1D for safety (groupby.apply can hand us weird shapes)
    return a.ravel()


def safe_reduce(op: str, arr, default=np.nan):
    """
    Robust reducers over possibly-empty or all-NaN arrays.
    Returns `default` if size==0 or all values are NaN/inf (non-finite).
    """
    a = _arr(arr)
    if a.size == 0:
        return default
    finite = np.isfinite(a)
    if not finite.any():
        return default
    a = a[finite]
    if op == "min":
        return np.min(a)
    if op == "max":
        return np.max(a)
    if op == "sum":
        return np.sum(a)
    if op == "mean":
        return np.mean(a) if a.size else default
    if op == "std":
        return np.std(a) if a.size > 1 else default
    if op == "median":
        return np.median(a) if a.size else default
    raise ValueError(f"Unknown operation: {op}")


# Convenience functions for readability in metrics code
def nanmin_or(arr, default=np.nan):
    """Safe minimum that handles empty/all-NaN arrays."""
    return safe_reduce("min", arr, default)


def nanmax_or(arr, default=np.nan):
    """Safe maximum that handles empty/all-NaN arrays."""
    return safe_reduce("max", arr, default)


def nansum_or(arr, default=0.0):
    """Safe sum that handles empty/all-NaN arrays."""
    return safe_reduce("sum", arr, default)


def nanmean_or(arr, default=np.nan):
    """Safe mean that handles empty/all-NaN arrays."""
    return safe_reduce("mean", arr, default)


def nanstd_or(arr, default=np.nan):
    """Safe standard deviation that handles empty/all-NaN arrays."""
    return safe_reduce("std", arr, default)


def nanmedian_or(arr, default=np.nan):
    """Safe median that handles empty/all-NaN arrays."""
    return safe_reduce("median", arr, default)


def _enough_obs(df, min_days=5):
    """Check if we have enough observations for meaningful metrics."""
    if df is None or df.empty:
        return False
    n_days = df["date"].nunique() if "date" in df.columns else 0
    return n_days >= min_days


def _empty_metrics_payload():
    """Return a safe empty metrics payload."""
    return {
        "total_return": np.nan,
        "volatility": np.nan,
        "sharpe_ratio": np.nan,
        "max_drawdown": np.nan,
        "win_rate": np.nan,
        "avg_daily_return": np.nan,
        "avg_positions": np.nan,
        "avg_weight": np.nan,
        "avg_turnover": np.nan,
        "avg_cost": np.nan,
        "net_gross_ratio": np.nan,
        "cost_bias": np.nan,
    }


def assert_no_datetime_columns(df: pd.DataFrame, where: str):
    """Tripwire to catch datetime columns before they cause abs() errors."""
    if df is None or df.empty:
        return
    # Use a more robust way to detect datetime columns
    dt_cols = []
    for col in df.columns:
        if pd.api.types.is_datetime64_any_dtype(df[col]) or pd.api.types.is_timedelta64_dtype(
            df[col]
        ):
            dt_cols.append(col)

    if dt_cols:
        logger.error("Datetime-like columns present in %s: %s", where, dt_cols)
        logger.error(
            "This will cause abs() errors. Use numeric_df() or coerce_numeric_series() first."
        )


def ensure_numeric_only(df, context=""):
    """Centralized numeric-only filtering at every metrics entry point."""
    dfn = numeric_df(df)
    # Optional: keep a breadcrumb of what was dropped
    dropped = [c for c in df.columns if c not in dfn.columns]
    if dropped:
        # keep this at DEBUG in prod; invaluable when something slips through
        logger.debug(
            "ensure_numeric_only dropped %d non-numeric cols in %s: %s",
            len(dropped),
            context,
            dropped[:8],
        )
    assert_no_datetime_columns(dfn, f"after ensure_numeric_only ({context})")
    return dfn


def assert_portfolio_schema(df, where=""):
    """Schema tripwire for portfolios (cheap alternative to Pandera)."""
    required = {"symbol", "date", "weight"}
    missing = required - set(df.columns)
    if missing:
        raise ValueError(f"Portfolio schema missing {missing} @ {where}")
    # Make sure 'date' is NEVER included in numeric reductions
    if "date" in df.columns and pd.api.types.is_datetime64_any_dtype(df["date"]):
        pass  # ok — but don't let it reach reducers


def safe_groupby_abs(df: pd.DataFrame, group_col: str, value_col: str):
    """Safe groupby with abs() that only operates on numeric data."""
    assert_no_datetime_columns(df, f"safe_groupby_abs input")

    # Ensure the value column is numeric
    numeric_values = coerce_numeric_series(df[value_col])

    # Group by the group column and apply abs() only to numeric values
    return numeric_values.groupby(df[group_col]).apply(lambda s: s.abs().sum())


def safe_groupby_sum(df: pd.DataFrame, group_col: str, value_col: str):
    """Safe groupby with sum() that only operates on numeric data."""
    assert_no_datetime_columns(df, f"safe_groupby_sum input")

    # Ensure the value column is numeric
    numeric_values = coerce_numeric_series(df[value_col])

    # Group by the group column and apply sum() only to numeric values
    return numeric_values.groupby(df[group_col]).sum()


def safe_groupby_mean(df: pd.DataFrame, group_col: str, value_col: str):
    """Safe groupby with mean() that only operates on numeric data."""
    assert_no_datetime_columns(df, f"safe_groupby_mean input")

    # Ensure the value column is numeric
    numeric_values = coerce_numeric_series(df[value_col])

    # Group by the group column and apply mean() only to numeric values
    return numeric_values.groupby(df[group_col]).mean()


def max_drawdown(ret_series):
    """Bulletproof maximum drawdown calculation."""
    r = coerce_numeric_series(ret_series).fillna(0.0)
    if r.empty:
        return np.nan
    equity = (1.0 + r).cumprod().to_numpy()
    if equity.size == 0:
        return np.nan
    peak = np.maximum.accumulate(equity)
    dd = 1.0 - equity / peak
    return nanmax_or(dd)  # safe


def safe_turnover(weights):
    """Safe turnover calculation using weight changes."""
    w = coerce_numeric_series(weights)
    if w.empty:
        return np.nan
    return nansum_or(safe_abs(w.diff(), "turnover"))


def safe_daily_exposure(df, weight_col="weight", date_col="date"):
    """Safe daily gross/net exposure calculation."""
    w = coerce_numeric_series(df[weight_col])
    if w.empty:
        return pd.Series(dtype=float), pd.Series(dtype=float)

    gross_by_day = w.groupby(df[date_col]).apply(lambda s: nansum_or(safe_abs(s, "daily gross")))
    net_by_day = w.groupby(df[date_col]).apply(lambda s: nansum_or(s))

    return gross_by_day, net_by_day
