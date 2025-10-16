import numpy as np
import pandas as pd
from core_functionality.schema_utils import sanitize_date_columns, ensure_symbol_date_cols


def build_atr_df(ohlcv: pd.DataFrame, window: int = 14) -> pd.DataFrame:
    """
    Always returns columns ['symbol','date','atr_14'].
    PIT-safe ready (caller should lag by 1 bar), with proxy fallback.
    """
    df = sanitize_date_columns(ensure_symbol_date_cols(ohlcv))
    req = {"symbol", "date", "high", "low", "close"}
    if not req.issubset(df.columns):
        return pd.DataFrame(columns=["symbol", "date", "atr_14"])

    df = df.sort_values(["symbol", "date"]).copy()
    df["prev_close"] = df.groupby("symbol")["close"].shift(1)

    hi_lo = (df["high"] - df["low"]).astype("float64")
    hi_pc = (df["high"] - df["prev_close"]).abs().astype("float64")
    lo_pc = (df["low"] - df["prev_close"]).abs().astype("float64")
    tr = pd.concat([hi_lo.rename("a"), hi_pc.rename("b"), lo_pc.rename("c")], axis=1).max(axis=1)

    atr = (
        tr.groupby(df["symbol"]).ewm(alpha=1.0 / window, adjust=False, min_periods=window).mean()
    ).reset_index(level=0, drop=True)

    out = df[["symbol", "date"]].copy()
    out["atr_14"] = atr.astype("float64")

    need_proxy = out["atr_14"].isna()
    if need_proxy.any():
        rets = df.groupby("symbol")["close"].pct_change().astype("float64")
        volp = (
            rets.groupby(df["symbol"])
            .rolling(window, min_periods=5)
            .std()
            .reset_index(level=0, drop=True)
        )
        proxy = (df["close"].astype("float64") * volp).astype("float64")
        out.loc[need_proxy, "atr_14"] = proxy.loc[need_proxy].values

    out["atr_14"] = out["atr_14"].fillna(0.0)
    out = out.sort_values(["symbol", "date"]).drop_duplicates(["symbol", "date"], keep="last")
    return out

