# alpha_lab/signals/price_core.py
from __future__ import annotations
import numpy as np
import pandas as pd

def _grp(df: pd.DataFrame): 
    return df.groupby("symbol", group_keys=False)

def add_logret(df: pd.DataFrame) -> pd.DataFrame:
    df = df.sort_values(["symbol","date"]).copy()
    df["log_close"] = np.log(df["close"].astype(float))
    df["ret1"] = _grp(df)["log_close"].diff()              # daily log-return (t → t+1)
    return df

def momentum(df: pd.DataFrame, look=20, gap=0) -> pd.Series:
    # log momentum over past `look` days, with optional lookahead gap (e.g., 12-1 uses gap=20 off a 252 look)
    z = df.sort_values(["symbol","date"]).copy()
    z["m"] = _grp(z)["log_close"].transform(lambda s: s.diff(look))
    if gap > 0:
        z["m"] = _grp(z)["m"].shift(gap)
    return z["m"]

def rev_short(df: pd.DataFrame, look=5) -> pd.Series:
    # short-term reversal = negative of short momentum
    z = df.sort_values(["symbol","date"]).copy()
    z["m5"] = _grp(z)["log_close"].transform(lambda s: s.diff(look))
    return -z["m5"]

def atr(df: pd.DataFrame, n=14) -> pd.Series:
    z = df.sort_values(["symbol","date"]).copy()
    tr = np.maximum(z["high"]-z["low"],
        np.maximum((z["high"]- _grp(z)["close"].shift()).abs(),
                   (z["low"] - _grp(z)["close"].shift()).abs()))
    return _grp(z)[tr.name if isinstance(tr, pd.Series) else "tr"].apply(lambda s: s).rolling(n, min_periods=n).mean() if isinstance(tr, pd.Series) else tr

def vol_managed_mom(df: pd.DataFrame, look=60, vol_look=20) -> pd.Series:
    z = df.sort_values(["symbol","date"]).copy()
    mom = _grp(z)["log_close"].transform(lambda s: s.diff(look))
    vol = _grp(z)["ret1"].transform(lambda s: s.rolling(vol_look, min_periods=vol_look).std())
    vm = mom / (vol + 1e-6)
    return vm

def donchian_breakout(df: pd.DataFrame, n=20) -> pd.Series:
    z = df.sort_values(["symbol","date"]).copy()
    hi = _grp(z)["high"].transform(lambda s: s.rolling(n, min_periods=n).max())
    lo = _grp(z)["low"].transform(lambda s: s.rolling(n, min_periods=n).min())
    mid = (hi + lo) / 2.0
    rng = (hi - lo).replace(0, np.nan)
    strength = (z["close"] - mid) / rng
    return strength

def nr7_breakout(df: pd.DataFrame, n=7) -> pd.Series:
    z = df.sort_values(["symbol","date"]).copy()
    rng = z["high"] - z["low"]
    z["range"] = rng
    is_nr7 = _grp(z)["range"].transform(lambda s: (s == s.rolling(n, min_periods=n).min()).astype(int))
    # score = tight-range flag × close position in range
    pos = (z["close"] - z["low"]) / ((z["high"] - z["low"]).replace(0, np.nan))
    return is_nr7 * (pos - 0.5)

def volume_surprise(df: pd.DataFrame, look=60) -> pd.Series:
    z = df.sort_values(["symbol","date"]).copy()
    ma = _grp(z)["volume"].transform(lambda s: s.rolling(look, min_periods=look).mean())
    sd = _grp(z)["volume"].transform(lambda s: s.rolling(look, min_periods=look).std())
    zscore = (z["volume"] - ma) / (sd + 1e-6)
    return zscore

def build_price_signals(df: pd.DataFrame) -> pd.DataFrame:
    # df columns: date,symbol,open,high,low,close,volume (PIT-safe OHLCV)
    df = add_logret(df)
    out = pd.DataFrame({"date": df["date"], "symbol": df["symbol"]})
    out["mom_60"]      = momentum(df, look=60, gap=0)
    out["mom_252_20"]  = momentum(df, look=252, gap=20)   # 12-1 style
    out["rev_5"]       = rev_short(df, look=5)
    out["vmom_60_20"]  = vol_managed_mom(df, look=60, vol_look=20)
    out["donch_20"]    = donchian_breakout(df, n=20)
    out["nr7"]         = nr7_breakout(df, n=7)
    out["vol_surp_60"] = volume_surprise(df, look=60)
    return out
