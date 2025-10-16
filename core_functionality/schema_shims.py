import pandas as pd
import numpy as np


def ensure_symbol_date_cols(df: pd.DataFrame) -> pd.DataFrame:
    if {"symbol", "date"}.issubset(df.columns):
        return df

    if isinstance(df.index, pd.MultiIndex) and {"symbol", "date"}.issubset(
        set(df.index.names or [])
    ):
        return df.reset_index()

    if isinstance(df.index, pd.DatetimeIndex) and "date" not in df.columns:
        long_df = (
            df.rename_axis("date")
            .stack()
            .reset_index()
            .rename(columns={"level_1": "symbol", 0: "value"})
        )
        return long_df

    return df


def dedup_df(df: pd.DataFrame) -> pd.DataFrame:
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.map(lambda tup: "||".join(map(str, tup)))
    _, first_idx = np.unique(df.columns, return_index=True)
    df = df.iloc[:, np.sort(first_idx)]
    df = df[~df.index.duplicated(keep="first")]
    return df


def safe_frame_from_series_dict(d: dict) -> pd.DataFrame:
    cols = {}
    for k, s in d.items():
        key = str(k)
        i = 1
        while key in cols:
            key = f"{k}_{i}"
            i += 1
        cols[key] = s
    return pd.DataFrame(cols)


def dedup_df_rename(df: pd.DataFrame, sep="__dup") -> pd.DataFrame:
    """Rename duplicate columns (keep all) and drop duplicate index entries (keep first)."""
    if isinstance(df.columns, pd.MultiIndex):
        df = df.copy()
        df.columns = df.columns.map(lambda t: "||".join(map(str, t)))

    seen = {}
    new_cols = []
    for c in map(str, df.columns):
        k = c
        if k in seen:
            seen[k] += 1
            k = f"{k}{sep}{seen[k]}"
        else:
            seen[k] = 0
        new_cols.append(k)

    out = df.copy()
    out.columns = new_cols
    if out.index.has_duplicates:
        out = out[~out.index.duplicated(keep="first")]
    return out


def safe_concat(parts, axis=1, join="outer", copy=False):
    """Concat with per-part de-duplication of columns and index."""
    cleaned = []
    for p in parts:
        if p is None:
            continue
        cleaned.append(dedup_df_rename(p))
    if not cleaned:
        return pd.DataFrame()
    return pd.concat(cleaned, axis=axis, join=join, copy=copy)
