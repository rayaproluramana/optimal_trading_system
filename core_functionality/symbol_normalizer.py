def normalize_symbol(s: str) -> str:
    """
    Normalize symbol to consistent format with .NS suffix.
    Idempotent operation: normalize_symbol(normalize_symbol(s)) == normalize_symbol(s)
    """
    if not isinstance(s, str): 
        return s
    s = s.upper().strip()
    # Remove .NS if present, then add it back (idempotent)
    if s.endswith(".NS"): 
        s = s[:-3]
    return s + ".NS"

def normalize_symbol_col(df, col="symbol"):
    """Normalize symbol column to consistent .NS format."""
    if col in df.columns:
        df[col] = df[col].astype(str).map(normalize_symbol)
    return df
