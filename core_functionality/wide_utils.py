import pandas as pd
from core_functionality.schema_utils import ensure_symbol_date_cols, sanitize_date_columns


def wide_from_long(df: pd.DataFrame, value: str) -> pd.DataFrame:
    """
    Safe pivot: rows = dates, columns = symbols, values = value.
    Ensures tz-naive IST calendar, sorted, and de-duplicated before pivot.
    """
    z = sanitize_date_columns(ensure_symbol_date_cols(df))
    # Duplicate watch
    dups = int(z.duplicated(["symbol", "date"]).sum())
    if dups:
        sample = (
            z[z.duplicated(["symbol", "date"], keep=False)].sort_values(["symbol", "date"]).head(6)
        )
        try:
            import logging

            logging.getLogger(__name__).warning(
                f"Found {dups} duplicate ['symbol','date'] rows, showing sample:\n{sample}"
            )
        except Exception:
            pass
    agg = (
        z[["date", "symbol", value]]
        .dropna(subset=["date", "symbol"])
        .sort_values(["symbol", "date"])
        .drop_duplicates(["symbol", "date"], keep="last")
    )
    wide = agg.pivot(index="date", columns="symbol", values=value).sort_index().sort_index(axis=1)
    if not isinstance(wide.index, pd.DatetimeIndex):
        raise RuntimeError("wide_from_long: non-datetime index after pivot")
    assert not wide.index.duplicated().any(), "Duplicate dates in wide index"
    return wide
