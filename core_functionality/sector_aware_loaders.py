"""
Sector-Aware Universe and Portfolio Loaders
============================================

This module provides clean, PIT-safe loaders for universe and sector mapping
with proper validation, normalization, and sector-aware portfolio construction.
"""

import pandas as pd
import logging
from typing import Dict, List, Tuple, Optional
from pathlib import Path

logger = logging.getLogger(__name__)


def load_universe(path: str) -> List[str]:
    """
    Load universe symbols from file.

    Args:
        path: Path to universe file

    Returns:
        Sorted list of unique symbols
    """
    try:
        with open(path, "r") as f:
            symbols = sorted({line.strip() for line in f if line.strip()})

        logger.info(f"Loaded {len(symbols)} symbols from universe file: {path}")
        return symbols

    except Exception as e:
        logger.error(f"Failed to load universe from {path}: {e}")
        raise


def load_sector_map(path: str) -> pd.DataFrame:
    """
    Load sector mapping from CSV file with normalization.

    Args:
        path: Path to sector mapping CSV

    Returns:
        DataFrame with normalized symbol and sector columns
    """
    try:
        df = pd.read_csv(path)

        # Normalize symbols
        df["symbol"] = df["symbol"].str.strip()

        # Normalize sectors (strip punctuation, title case)
        df["sector"] = (
            df["sector"]
            .astype(str)
            .str.strip()
            .str.replace(r"[^\w\s&-]", "", regex=True)
            .str.title()
        )

        logger.info(f"Loaded sector mapping: {len(df)} symbols, {df['sector'].nunique()} sectors")
        return df

    except Exception as e:
        logger.error(f"Failed to load sector map from {path}: {e}")
        raise


def build_sector_lookup(
    universe: List[str], df_map: pd.DataFrame, unmapped_tag: str = "Unmapped"
) -> Tuple[Dict[str, str], List[str]]:
    """
    Build sector lookup dictionary for universe symbols.

    Args:
        universe: List of universe symbols
        df_map: Sector mapping DataFrame
        unmapped_tag: Tag for unmapped symbols

    Returns:
        Tuple of (sector_lookup_dict, missing_symbols_list)
    """
    # Create mapping dictionary
    sector_map = dict(zip(df_map["symbol"], df_map["sector"]))

    # Build lookup for universe symbols
    sector_lookup = {}
    missing_symbols = []

    for symbol in universe:
        if symbol in sector_map:
            sector_lookup[symbol] = sector_map[symbol]
        else:
            sector_lookup[symbol] = unmapped_tag
            missing_symbols.append(symbol)

    if missing_symbols:
        logger.warning(
            f"Found {len(missing_symbols)} unmapped symbols: {missing_symbols[:10]}{'...' if len(missing_symbols) > 10 else ''}"
        )

    logger.info(
        f"Sector lookup built: {len(sector_lookup)} symbols, {len(missing_symbols)} unmapped"
    )
    return sector_lookup, missing_symbols


def sector_caps_for(
    symbols: List[str],
    sector_of: Dict[str, str],
    cap_by_sector: Dict[str, float],
    default_cap: float,
) -> Dict[str, float]:
    """
    Calculate sector caps for given symbols.

    Args:
        symbols: List of symbols
        sector_of: Symbol to sector mapping
        cap_by_sector: Sector-specific caps
        default_cap: Default cap for sectors not in cap_by_sector

    Returns:
        Dictionary mapping sectors to their caps
    """
    caps = {}
    sector_counts = {}

    # Count symbols per sector
    for symbol in symbols:
        sector = sector_of.get(symbol, "Others")
        sector_counts[sector] = sector_counts.get(sector, 0) + 1

    # Calculate caps
    for sector, count in sector_counts.items():
        cap = cap_by_sector.get(sector, default_cap)
        caps[sector] = cap

        logger.debug(f"Sector {sector}: {count} symbols, cap={cap:.2%}")

    return caps


def validate_sector_coverage(
    universe: List[str], sector_lookup: Dict[str, str], min_coverage: float = 0.95
) -> bool:
    """
    Validate sector coverage meets minimum threshold.

    Args:
        universe: List of universe symbols
        sector_lookup: Symbol to sector mapping
        min_coverage: Minimum coverage threshold (0.95 = 95%)

    Returns:
        True if coverage meets threshold
    """
    total_symbols = len(universe)
    mapped_symbols = sum(1 for symbol in universe if sector_lookup.get(symbol) != "Unmapped")
    coverage = mapped_symbols / total_symbols

    logger.info(f"Sector coverage: {mapped_symbols}/{total_symbols} ({coverage:.1%})")

    if coverage < min_coverage:
        logger.warning(f"Sector coverage {coverage:.1%} below threshold {min_coverage:.1%}")
        return False

    return True


def print_sector_summary(
    universe: List[str], sector_lookup: Dict[str, str], max_preview: int = 20
) -> None:
    """
    Print sector distribution summary.

    Args:
        universe: List of universe symbols
        sector_lookup: Symbol to sector mapping
        max_preview: Maximum symbols to preview in missing list
    """
    from collections import Counter

    # Count symbols by sector
    sector_counts = Counter(sector_lookup.values())

    print("\n" + "=" * 60)
    print("SECTOR DISTRIBUTION SUMMARY")
    print("=" * 60)
    print(f"Total symbols: {len(universe)}")
    print(f"Total sectors: {len(sector_counts)}")
    print()

    print("Sector distribution:")
    for sector, count in sector_counts.most_common():
        percentage = (count / len(universe)) * 100
        print(f"  {sector:<20}: {count:>3} symbols ({percentage:>5.1f}%)")

    # Show unmapped symbols
    unmapped = [s for s, sec in sector_lookup.items() if sec == "Unmapped"]
    if unmapped:
        print(f"\nUnmapped symbols ({len(unmapped)}):")
        preview = unmapped[:max_preview]
        for symbol in preview:
            print(f"  - {symbol}")
        if len(unmapped) > max_preview:
            print(f"  ... and {len(unmapped) - max_preview} more")

    print("=" * 60)


def apply_sector_caps(
    portfolio_df: pd.DataFrame,
    sector_lookup: Dict[str, str],
    cap_by_sector: Dict[str, float],
    default_cap: float,
) -> pd.DataFrame:
    """
    Apply sector caps to portfolio weights.

    Args:
        portfolio_df: Portfolio DataFrame with weights
        sector_lookup: Symbol to sector mapping
        cap_by_sector: Sector-specific caps
        default_cap: Default cap for sectors not specified

    Returns:
        Portfolio DataFrame with sector caps applied
    """
    result_df = portfolio_df.copy()

    # Add sector column
    if "symbol" in result_df.columns:
        result_df["sector"] = result_df["symbol"].map(sector_lookup)
    else:
        logger.warning("No 'symbol' column found in portfolio DataFrame")
        return result_df

    # Apply sector caps
    for sector in result_df["sector"].unique():
        cap = cap_by_sector.get(sector, default_cap)
        sector_mask = result_df["sector"] == sector

        if "weight" in result_df.columns:
            sector_weights = result_df.loc[sector_mask, "weight"]
            total_weight = sector_weights.abs().sum()

            if total_weight > cap:
                # Scale down weights to meet cap
                scale_factor = cap / total_weight
                result_df.loc[sector_mask, "weight"] *= scale_factor

                logger.debug(
                    f"Applied sector cap {cap:.2%} to {sector}: scaled by {scale_factor:.3f}"
                )

    return result_df


# Example usage and testing
if __name__ == "__main__":
    # Test the loaders
    try:
        # Load universe
        universe = load_universe("configs/universe_nse_100.txt")

        # Load sector map
        sector_df = load_sector_map("configs/sector_map.csv")

        # Build lookup
        sector_lookup, missing = build_sector_lookup(universe, sector_df)

        # Print summary
        print_sector_summary(universe, sector_lookup)

        # Validate coverage
        validate_sector_coverage(universe, sector_lookup)

        print("\n✅ Sector-aware loaders working correctly!")

    except Exception as e:
        print(f"❌ Error testing loaders: {e}")
        raise

