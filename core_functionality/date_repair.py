import numpy as np
import pandas as pd

REALISTIC_START = pd.Timestamp("1990-01-01", tz="UTC")
REALISTIC_END   = pd.Timestamp("2100-01-01", tz="UTC")

def _looks_real_datetime(s):
    if not np.issubdtype(s.dtype, np.datetime64): 
        return False
    try:
        m, M = s.min(), s.max()
        return (m.tz is not None) and (REALISTIC_START <= m <= REALISTIC_END) and (REALISTIC_START <= M <= REALISTIC_END)
    except Exception:
        return False

def _int_to_datetime_heuristic(s: pd.Series) -> pd.Series:
    v = s.astype("int64")
    vmax = int(v.max()) if len(v) else 0
    if vmax >= 10**18: unit = "ns"
    elif vmax >= 10**15: unit = "us"
    elif vmax >= 10**12: unit = "ms"
    elif vmax >= 10**9:  unit = "s"
    else:
        # these are just row numbers (30, 31, ...). Reject.
        return pd.Series(pd.NaT, index=s.index, dtype="datetime64[ns, UTC]")
    return pd.to_datetime(v, unit=unit, utc=True)

def ensure_symbol_date(df: pd.DataFrame) -> pd.DataFrame:
    """
    Restore real date column - stop the 1970-01-01 bug.
    Drop accidental columns, handle DatetimeIndex, avoid int coercion.
    """
    out = df.copy()
    
    # Drop accidental columns that cause confusion
    accidental_cols = ['index', 'level_0']
    for col in accidental_cols:
        if col in out.columns:
            out = out.drop(columns=[col])
    
    # 1) If frame has DatetimeIndex, promote it to date column
    if isinstance(out.index, pd.DatetimeIndex):
        out = out.reset_index()
        if 'index' in out.columns:
            out = out.rename(columns={'index': 'date'})
        out['date'] = pd.to_datetime(out['date'], utc=True)
        return out
    
    # 2) If there's a timestamp column, use it
    if 'timestamp' in out.columns:
        out['date'] = pd.to_datetime(out['timestamp'], utc=True)
        return out
    
    # 3) Prefer an existing realistic datetime 'date'
    if "date" in out.columns:
        # Check if it's already a good datetime
        if _looks_real_datetime(pd.to_datetime(out["date"], utc=True, errors="coerce")):
            out["date"] = pd.to_datetime(out["date"], utc=True, errors="coerce")
            return out
        
        # HARD GUARD: If date is integer after this, raise with clear message
        if np.issubdtype(out["date"].dtype, np.integer):
            raise ValueError(
                f"Date column contains integers (values: {out['date'].head().tolist()}). "
                f"This will create 1970 timestamps. Check your data source - "
                f"dates should be strings or datetime objects, not row numbers."
            )
    
    # 4) Last resort: try to convert existing date column
    if "date" in out.columns:
        out["date"] = pd.to_datetime(out["date"], utc=True, errors="coerce")
        return out
    
    # 5) If no date column exists, create NaT column for later alignment
    out["date"] = pd.NaT
    return out
