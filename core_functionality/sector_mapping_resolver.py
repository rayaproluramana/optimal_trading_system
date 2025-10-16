#!/usr/bin/env python3
"""
Sector Mapping Resolver
======================

Provides robust sector mapping with aliases, normalization, and validation.
"""

from __future__ import annotations
import logging
import pandas as pd
from typing import Set, Optional

logger = logging.getLogger("sector_mapping")

# Common NSE aliasing / legacy renames (extend as needed)
ALIASES = {
    "MOTHERSUMI": "MOTHERSON",
    "MCDOWELLN": "MCDOWELL-N",
    "CADILAHC": "ZYDUSLIFE",  # if you use the new name in your map
    "HDFCBANK": "HDFCBANK",  # example placeholder
}

# Standard 11-sector buckets
STANDARD_SECTORS = {
    "Banking",
    "FMCG",
    "Metals",
    "Pharma",
    "Energy",
    "Cement",
    "IT",
    "Auto",
    "Telecom",
    "Realty",
    "Others",
}


def _norm(sym: str) -> str:
    """Normalize symbol to uppercase, strip spaces."""
    return sym.upper().strip()


def build_sector_series(tickers, map_df: pd.DataFrame, fallback: str = "Others") -> pd.Series:
    """
    Build sector mapping series with robust symbol resolution.

    Args:
        tickers: List of ticker symbols
        map_df: DataFrame with columns ['symbol', 'sector']
        fallback: Default sector for unknown symbols

    Returns:
        pandas Series mapping tickers to sectors
    """
    # Build mapping dictionary from DataFrame
    m = {_norm(r.symbol): str(r.sector) for r in map_df.itertuples(index=False)}

    out = {}
    for raw in tickers:
        s = _norm(raw)

        # Try direct match first
        sector = m.get(s)

        if sector is None:
            # Try alias pass
            s2 = ALIASES.get(s, s.replace("-", ""))  # try known alias, then hyphenless
            sector = m.get(s2)

        if sector is None:
            # Only warn if symbol is not present in map_df keys AND falls to fallback
            if s not in m and s2 not in m:
                logger.warning("Unknown symbol: %s, mapping to '%s'", raw, fallback)
            sector = fallback

        out[raw] = sector

    return pd.Series(out, name="sector")


def validate_sectors(sector_s: pd.Series, allowed: Optional[Set[str]] = None) -> None:
    """
    Validate sector mapping for empty values and allowed sectors.

    Args:
        sector_s: Series with sector mappings
        allowed: Set of allowed sector names

    Raises:
        ValueError: If validation fails
    """
    if allowed is None:
        allowed = STANDARD_SECTORS

    # Check for empty values
    unknown = sector_s[sector_s.isna() | (sector_s == "")]
    if not unknown.empty:
        raise ValueError(f"Sector mapping contains empty for: {sorted(unknown.index.tolist())}")

    # Check for unknown sectors
    bad = sector_s[~sector_s.isin(allowed)]
    if not bad.empty:
        raise ValueError(f"Found sectors not in allowed set: {sorted(bad.unique())}")


def finalize_wide(df: pd.DataFrame, value_col: str) -> pd.DataFrame:
    """
    Convert long format DataFrame to wide format (symbols x dates).

    Args:
        df: DataFrame in long format with columns ['symbol', 'date', value_col]
        value_col: Name of the value column to pivot

    Returns:
        DataFrame in wide format (symbols x dates)
    """
    if "symbol" not in df.columns or "date" not in df.columns or value_col not in df.columns:
        raise ValueError(f"DataFrame must contain columns: ['symbol', 'date', '{value_col}']")

    # De-duplicate (symbol,date) to avoid reshape errors; keep last observation
    df = df.sort_values(["symbol", "date"]).drop_duplicates(  # stable order
        subset=["symbol", "date"], keep="last"
    )

    # Pivot to wide format
    wide_df = df.pivot(index="symbol", columns="date", values=value_col)

    # Ensure proper column names (UTC timestamps)
    if hasattr(wide_df.columns, "tz") and wide_df.columns.tz is None:
        wide_df.columns = pd.to_datetime(wide_df.columns).tz_localize("UTC")

    return wide_df


def resolve_sector_series(tickers, map_df: pd.DataFrame, fallback: str = "Others") -> pd.Series:
    """
    Alias for build_sector_series for backward compatibility.
    """
    return build_sector_series(tickers, map_df, fallback)


def summarize_exposure(weights_wide: pd.DataFrame) -> dict:
    """
    Summarize portfolio exposure metrics.

    Args:
        weights_wide: DataFrame with weights (symbols x dates)

    Returns:
        Dictionary with exposure metrics
    """
    gross = weights_wide.abs().sum(axis=0)
    active = (weights_wide.abs() > 1e-9).sum(axis=0)

    return {
        "avg_gross": float(gross.mean()),
        "min_gross": float(gross.min()),
        "max_gross": float(gross.max()),
        "avg_active_names": float(active.mean()),
        "min_active_names": float(active.min()),
        "max_active_names": float(active.max()),
        "zero_gross_days": int((gross < 1e-9).sum()),
        "total_days": len(gross),
    }


def load_sector_map(file_path: str) -> pd.DataFrame:
    """
    Load sector mapping from CSV file.

    Args:
        file_path: Path to CSV file with columns ['symbol', 'sector']

    Returns:
        DataFrame with sector mappings
    """
    try:
        df = pd.read_csv(file_path)
        required_cols = ["symbol", "sector"]
        if not all(col in df.columns for col in required_cols):
            raise ValueError(f"CSV must contain columns: {required_cols}")
        return df
    except Exception as e:
        logger.error("Failed to load sector map from %s: %s", file_path, e)
        raise
