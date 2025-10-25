# core_functionality/alpha_bridge.py
import pandas as pd
import logging
from typing import Union

def load_returns(prices_df: pd.DataFrame, cfg: dict) -> pd.DataFrame:
    """
    Load returns data with config-driven source and fallback.
    
    Args:
        prices_df: DataFrame with price data containing ['symbol','date','close']
        cfg: Configuration dictionary
        
    Returns:
        DataFrame with ['symbol','date','returns_1d']
    """
    src = cfg.get("returns.source", "from_prices")
    
    if src == "from_parquet":
        path = cfg.get("returns.parquet_path", "data/returns.parquet")
        try:
            ret = pd.read_parquet(path)
            # Expect ['symbol','date','returns_1d']; normalize dates if needed
            if "date" in ret.columns:
                ret["date"] = pd.to_datetime(ret["date"], utc=True, errors="coerce")
                ret["date"] = ret["date"].dt.tz_convert("UTC").dt.tz_localize(None).dt.normalize()
            logging.info(f"Loaded returns from parquet: {len(ret)} rows")
            return ret[["symbol","date","returns_1d"]]
        except FileNotFoundError:
            logging.warning(f"returns.parquet missing at {path}; falling back to from_prices")
        except Exception as e:
            logging.warning(f"Failed to load returns from parquet: {e}; falling back to from_prices")

    # Fallback: compute from prices (robust default)
    px = prices_df[["symbol","date","close"]].copy()
    px = px.sort_values(["symbol","date"])
    px["returns_1d"] = px.groupby("symbol")["close"].pct_change()
    logging.info(f"Computed returns from prices: {len(px)} rows")
    return px[["symbol","date","returns_1d"]]


def norm_and_check_keys(L: pd.DataFrame, R: pd.DataFrame, key=("symbol","date"), name="signals↔returns") -> pd.DataFrame:
    """
    Normalize dates and check key alignment before merge with detailed logging.
    
    Args:
        L: Left DataFrame
        R: Right DataFrame  
        key: Merge keys tuple
        name: Context name for logging
        
    Returns:
        Merged DataFrame
    """
    from core_functionality.calendar_utils import to_trade_date
    
    # Normalize dates on both sides
    for df in (L, R):
        if "date" in df.columns:
            df["date"] = to_trade_date(df["date"])
    
    # Log detailed pre-merge info
    logging.info(f"{name} L[{key}]: n={len(L)}, date_range=({L['date'].min()},{L['date'].max()})")
    logging.info(f"{name} R[{key}]: n={len(R)}, date_range=({R['date'].min()},{R['date'].max()})")
    
    # Perform merge
    out = L.merge(R, on=list(key), how="inner")
    logging.info(f"{name} overlap_count={len(out)}")
    
    return out

def build_alpha(df: pd.DataFrame, source: str) -> pd.Series:
    """
    Build alpha signal from specified source with graceful fallback.
    
    Args:
        df: DataFrame containing signal columns
        source: Preferred alpha source column name
        
    Returns:
        Series with alpha values (may contain NaN if no valid signals)
    """
    # Prefer requested source, fall back gracefully
    for col in [source, "ta_composite", "final_signal", "phase1_1_signal"]:
        if col in df.columns and df[col].notna().any():
            return df[col].astype(float)
    
    # Last resort: return requested column or ta_composite (may be all-NaN)
    return df.get(source, df.get("ta_composite", pd.Series(index=df.index, dtype=float)))


def compute_forward_returns(prices: pd.DataFrame, h: int) -> pd.DataFrame:
    """
    Compute forward returns on normalized grid, per-symbol.
    
    Args:
        prices: DataFrame with ['symbol','date','returns_1d'] or ['symbol','date','close']
        h: Forward horizon in days
        
    Returns:
        DataFrame with forward returns columns
    """
    # Ensure we have returns_1d column
    px = prices[["symbol","date"]].copy()
    
    if "returns_1d" in prices.columns:
        px["returns_1d"] = prices["returns_1d"]
    elif "close" in prices.columns:
        # Compute returns from close prices
        px = px.merge(prices[["symbol","date","close"]], on=["symbol","date"])
        px = px.sort_values(["symbol","date"])
        px["returns_1d"] = px.groupby("symbol")["close"].pct_change()
    else:
        raise ValueError("prices must contain either 'returns_1d' or 'close' column")
    
    # Ensure monotonic per symbol and compute forward returns
    px = px.sort_values(["symbol","date"])
    px[f"ret_fwd_{h}d"] = px.groupby("symbol")["returns_1d"].shift(-h).rolling(h, min_periods=h).sum()
    
    # Create alias for h=1 case
    if h == 1:
        px["ret_fwd_1d"] = px[f"ret_fwd_{h}d"]
    
    return px[["symbol","date",f"ret_fwd_{h}d"] + (["ret_fwd_1d"] if h == 1 else [])]


def select_daily(df_day: pd.DataFrame, mode: str, k: int, threshold: Union[float, None] = None) -> pd.DataFrame:
    """
    Apply daily selection logic with deterministic tie-breaking.
    
    Args:
        df_day: Single day's data with 'alpha' column
        mode: Selection mode ('dual_sided_topk', 'top_k', 'threshold')
        k: Number of selections per side (for top_k modes)
        threshold: Threshold value for threshold mode
        
    Returns:
        DataFrame with 'selected' column added
    """
    d = df_day.dropna(subset=["alpha"]).copy()
    if d.empty: 
        d["selected"] = False
        return d

    if mode == "threshold":
        d["selected"] = d["alpha"].abs() >= float(threshold or 0.0)
        return d

    # Rank by alpha for deterministic tie-breaking
    d["rk"] = d["alpha"].rank(method="first", ascending=False)
    d["rk_abs"] = d["alpha"].abs().rank(method="first", ascending=False)

    if mode == "top_k":
        mask = d["rk"] <= k
        d["selected"] = mask
        return d.drop(columns=["rk","rk_abs"], errors="ignore")

    # dual_sided_topk: select top-K longs and top-K shorts
    longs = (d["rk"] <= k)
    shorts = ((-d["alpha"]).rank(method="first", ascending=False) <= k)
    d["selected"] = longs | shorts
    return d.drop(columns=["rk","rk_abs"], errors="ignore")


def apply_filter_floor(df_day: pd.DataFrame, floor: str) -> pd.DataFrame:
    """
    Apply filter floor based on alpha magnitude quantiles.
    
    Args:
        df_day: Single day's data with 'alpha' column
        floor: Filter floor type ('none', 'q05', 'q10', 'q20', 'q30')
        
    Returns:
        Filtered DataFrame
    """
    if floor == "none" or df_day.empty: 
        return df_day
    
    quantile_map = {"q05": 0.95, "q10": 0.90, "q20": 0.80, "q30": 0.70}
    q = quantile_map.get(floor, 0.90)  # Default to q10 if unknown
    cut = df_day["alpha"].abs().quantile(q)
    return df_day.loc[df_day["alpha"].abs() >= cut]
