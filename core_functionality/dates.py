import pandas as pd
from pandas.api.types import is_datetime64tz_dtype

def normalize_symbol_date(df, src="unknown"):
    """
    Normalize symbol/date DataFrame with bulletproof date handling.
    
    Args:
        df: DataFrame with 'symbol' and 'date' columns
        src: Source identifier for error messages
        
    Returns:
        DataFrame with normalized dates
        
    Raises:
        ValueError: If dates are missing, invalid, or suspicious
    """
    df = df.copy()
    if "symbol" not in df.columns or "date" not in df.columns:
        raise ValueError(f"{src}: missing 'symbol'/'date' columns")

    # parse safely without ever defaulting to epoch
    if is_datetime64tz_dtype(df["date"]):
        s = df["date"].dt.tz_convert("UTC").dt.floor("D").dt.tz_localize(None)
    else:
        s = pd.to_datetime(df["date"], utc=False, errors="coerce").dt.floor("D")

    bad = s.isna().sum()
    if bad:
        # refuse to "fix" by replacing with epoch 0
        raise ValueError(f"{src}: {bad} NaT after date parse")

    # guardrail against accidental epoch collapse
    if s.min() < pd.Timestamp("2000-01-01") or s.max() > pd.Timestamp("2100-01-01"):
        raise ValueError(f"{src}: suspicious dates after normalization: {s.min()}..{s.max()}")

    df["date"] = s
    return df






