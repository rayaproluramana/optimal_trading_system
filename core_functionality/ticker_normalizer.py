import pandas as pd
import logging

logger = logging.getLogger(__name__)

def normalize_symbol(s: str) -> str:
    """
    Normalize symbol to consistent format without .NS suffix.
    Idempotent operation: normalize_symbol(normalize_symbol(s)) == normalize_symbol(s)
    """
    if s is None:
        return s
    s = str(s).upper().strip()
    if s.endswith(".NS"):
        s = s[:-3]
    return s

def apply_symbol_normalization(df: pd.DataFrame, col: str = "symbol") -> pd.DataFrame:
    """
    Apply symbol normalization to a DataFrame column.
    """
    if df is None or df.empty or col not in df.columns:
        return df
    
    logger.debug(f"Normalizing {col} column")
    df[col] = df[col].map(normalize_symbol)
    return df

def normalize_symbol_col(df: pd.DataFrame, col: str = "symbol") -> pd.DataFrame:
    """
    Alias for apply_symbol_normalization for backward compatibility.
    """
    return apply_symbol_normalization(df, col)


















