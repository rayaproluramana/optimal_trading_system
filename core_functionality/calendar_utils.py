import pandas as pd
import logging
from core_functionality.schema_utils import sanitize_date_columns, ensure_symbol_date_cols

logger = logging.getLogger(__name__)


def ensure_timezone_consistency(df: pd.DataFrame, date_col: str = "date") -> pd.DataFrame:
    """
    Ensure DataFrame has consistent timezone format for merge operations.
    Converts all date columns to tz-naive datetime64[ns] format.
    """
    if date_col in df.columns:
        # Convert to tz-naive datetime64[ns] format
        df[date_col] = pd.to_datetime(df[date_col], utc=False).dt.tz_localize(None)
    return df


def align_to_price_calendar(df_long: pd.DataFrame, price_wide: pd.DataFrame) -> pd.DataFrame:
    df_long = ensure_symbol_date_cols(df_long)
    df_long = sanitize_date_columns(df_long)
    cal = pd.Index(price_wide.index.unique()).sort_values()
    return df_long[df_long["date"].isin(cal)].copy()


def safe_merge(
    left: pd.DataFrame, right: pd.DataFrame, on: list, how: str = "left", **kwargs
) -> pd.DataFrame:
    """
    Safe merge operation that ensures timezone consistency before merging.
    Wrapper around pd.merge that handles timezone mismatches.
    """
    # Create copies to avoid modifying original DataFrames
    L = left.copy()
    R = right.copy()

    # Ensure timezone consistency for date columns
    for col in on:
        if col in L.columns and col in R.columns:
            if L[col].dtype.name.startswith("datetime") or R[col].dtype.name.startswith("datetime"):
                L = ensure_timezone_consistency(L, col)
                R = ensure_timezone_consistency(R, col)
                logger.info(f"DEBUG: safe_merge - L[{col}] dtype: {L[col].dtype}")
                logger.info(f"DEBUG: safe_merge - R[{col}] dtype: {R[col].dtype}")

    return L.merge(R, on=on, how=how, **kwargs)


def safe_merge_on_date(
    left: pd.DataFrame,
    right: pd.DataFrame,
    on_cols=("symbol", "date"),
    how: str = "left",
    validate: str | None = None,
) -> pd.DataFrame:
    L = sanitize_date_columns(ensure_symbol_date_cols(left))
    R = sanitize_date_columns(ensure_symbol_date_cols(right))

    # Use the safe_merge wrapper to handle timezone consistency
    return safe_merge(L, R, on=list(on_cols), how=how, validate=validate)
