import pandas as pd
import numpy as np
from typing import List
from core_functionality.schema_utils import sanitize_date_columns, ensure_symbol_date_cols

WEEKLY_RULE = "W-FRI"  # NSE week ends Friday
MONTHLY_RULE = "M"  # Month end
MIN_OBS_WEEKLY = 4
MIN_OBS_MONTHLY = 3


def _safe_ewm(s: pd.Series, span: int) -> pd.Series:
    s = s.sort_index()
    return s.ewm(span=span, adjust=False, min_periods=span).mean()


def _safe_resample_close(g: pd.DataFrame, rule: str) -> pd.Series:
    g = g.sort_values("date").drop_duplicates(subset=["symbol", "date"], keep="last")
    ser = g.set_index("date")["close"].resample(rule, label="right", closed="right").last()
    return ser.dropna()


def _expand_back_to_daily(
    sym_df: pd.DataFrame, feat_series: pd.Series, colname: str
) -> pd.DataFrame:
    daily_idx = sym_df["date"].sort_values().unique()
    expanded = feat_series.reindex(daily_idx).ffill().rename(colname)
    out = pd.DataFrame({"date": expanded.index, colname: expanded.values})
    return out


def add_ema_features(df: pd.DataFrame) -> pd.DataFrame:
    df = ensure_symbol_date_cols(df)
    df = sanitize_date_columns(df)

    required = {"symbol", "date", "close"}
    missing = required - set(df.columns)
    if missing:
        raise ValueError(f"add_ema_features: missing columns {missing}")

    before = len(df)
    df = df.dropna(subset=["date"])
    _ = before - len(df)

    out_chunks: List[pd.DataFrame] = []

    for sym, g in df.groupby("symbol", sort=False):
        if g.empty:
            continue
        if not np.issubdtype(g["date"].dtype, np.datetime64):
            continue

        w_close = _safe_resample_close(g, WEEKLY_RULE)
        m_close = _safe_resample_close(g, MONTHLY_RULE)

        feats = []
        if len(w_close) >= MIN_OBS_WEEKLY:
            ema_1w = _safe_ewm(w_close, span=1).rename("ema_1w")
            ema_4w = _safe_ewm(w_close, span=4).rename("ema_4w")
            ema_12w = _safe_ewm(w_close, span=12).rename("ema_12w")
            feats.extend([("ema_1w", ema_1w), ("ema_4w", ema_4w), ("ema_12w", ema_12w)])
        if len(m_close) >= MIN_OBS_MONTHLY:
            ema_1m = _safe_ewm(m_close, span=1).rename("ema_1m")
            ema_3m = _safe_ewm(m_close, span=3).rename("ema_3m")
            ema_6m = _safe_ewm(m_close, span=6).rename("ema_6m")
            feats.extend([("ema_1m", ema_1m), ("ema_3m", ema_3m), ("ema_6m", ema_6m)])

        if not feats:
            continue

        daily_g = g[["symbol", "date", "close"]].sort_values("date")
        feat_df = daily_g[["symbol", "date"]].copy()
        for name, ser in feats:
            expanded = _expand_back_to_daily(daily_g, ser, name)
            feat_df = feat_df.merge(expanded, on="date", how="left")

        if {"ema_1w", "ema_4w"}.issubset(feat_df.columns):
            feat_df["ema_1w_4w_spread"] = feat_df["ema_1w"] - feat_df["ema_4w"]
            feat_df["ema_1w_4w_cross"] = np.sign(feat_df["ema_1w_4w_spread"]).astype("float64")
        if {"ema_4w", "ema_12w"}.issubset(feat_df.columns):
            feat_df["ema_4w_12w_spread"] = feat_df["ema_4w"] - feat_df["ema_12w"]
            feat_df["ema_4w_12w_cross"] = np.sign(feat_df["ema_4w_12w_spread"]).astype("float64")

        if {"ema_1m", "ema_3m"}.issubset(feat_df.columns):
            feat_df["ema_1m_3m_spread"] = feat_df["ema_1m"] - feat_df["ema_3m"]
            feat_df["ema_1m_3m_cross"] = np.sign(feat_df["ema_1m_3m_spread"]).astype("float64")
        if {"ema_3m", "ema_6m"}.issubset(feat_df.columns):
            feat_df["ema_3m_6m_spread"] = feat_df["ema_3m"] - feat_df["ema_6m"]
            feat_df["ema_3m_6m_cross"] = np.sign(feat_df["ema_3m_6m_spread"]).astype("float64")

        out_chunks.append(feat_df)

    if not out_chunks:
        return df

    addl = pd.concat(out_chunks, axis=0, ignore_index=True)
    addl = addl.drop_duplicates(subset=["symbol", "date"], keep="last")

    merged = (
        df.merge(addl, on=["symbol", "date"], how="left", validate="one_to_one")
        .sort_values(["symbol", "date"])
        .reset_index(drop=True)
    )

    return merged

