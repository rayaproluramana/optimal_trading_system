#!/usr/bin/env python3
"""
Universe Registry
=================

Centralized universe management with support for both static CSV files
and point-in-time (PIT) parquet files for proper historical membership.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import List, Optional, Dict, Any
import pandas as pd

logger = logging.getLogger(__name__)

# Universe file configuration
UNIVERSES_DIR = Path("data/universes")

UNIVERSE_FILES: Dict[str, Dict[str, Path]] = {
    "nifty_50": {
        "pit": UNIVERSES_DIR / "nifty_50.membership.parquet",
        "static": UNIVERSES_DIR / "nifty_50.latest.csv",
    },
    "nifty_200": {
        "pit": UNIVERSES_DIR / "nifty_200.membership.parquet", 
        "static": UNIVERSES_DIR / "nifty_200.latest.csv",
    },
}

# Expected minimum member counts for validation
MIN_MEMBERS = {
    "nifty_50": 45,
    "nifty_200": 150,
}


def to_provider_symbol(symbol: str, suffix: str = ".NS") -> str:
    """
    Normalize symbol to provider format (e.g., add .NS suffix for NSE).
    
    Args:
        symbol: Raw symbol name
        suffix: Provider suffix to add (default ".NS" for NSE)
        
    Returns:
        Normalized symbol with suffix
    """
    symbol = symbol.strip().upper()
    if suffix and not symbol.endswith(suffix):
        return f"{symbol}{suffix}"
    return symbol


def load_universe(name: str, asof: Optional[pd.Timestamp] = None, 
                  normalize_suffix: str = ".NS") -> List[str]:
    """
    Load universe symbols with optional point-in-time filtering.
    
    Args:
        name: Universe name (e.g., "nifty_50", "nifty_200")
        asof: Point-in-time date for historical membership (UTC timestamp)
        normalize_suffix: Suffix to add to symbols (e.g., ".NS" for NSE)
        
    Returns:
        List of normalized symbols
        
    Raises:
        ValueError: If universe name is unknown
        FileNotFoundError: If no universe files found
    """
    universe_name = name.lower()
    cfg = UNIVERSE_FILES.get(universe_name)
    
    if cfg is None:
        available = list(UNIVERSE_FILES.keys())
        raise ValueError(f"Unknown universe: {name}. Available: {available}")

    symbols = []
    used_pit = False
    
    # Try PIT file first if asof is provided
    pit_path = cfg["pit"]
    if pit_path.exists() and asof is not None:
        try:
            df = pd.read_parquet(pit_path)
            
            # Validate PIT schema
            required_cols = ["date", "symbol", "in"]
            missing_cols = [col for col in required_cols if col not in df.columns]
            if missing_cols:
                logger.warning(f"PIT file {pit_path} missing columns: {missing_cols}")
            else:
                # Keep latest record per symbol up to asof
                df = df.loc[df["date"] <= asof].sort_values(["symbol", "date"])
                latest = df.groupby("symbol").tail(1)
                members = latest.loc[latest["in"].astype(bool), "symbol"].dropna().unique().tolist()
                
                if members:
                    symbols = sorted(members)
                    used_pit = True
                    logger.info(f"Loaded {len(symbols)} symbols from PIT file as of {asof.date()}")
                    
        except Exception as e:
            logger.warning(f"Failed to load PIT file {pit_path}: {e}")
    
    # Fallback to static file
    if not symbols:
        static_path = cfg["static"]
        if static_path.exists():
            try:
                df = pd.read_csv(static_path)
                symbols = df["symbol"].dropna().unique().tolist()
                symbols = sorted(symbols)
                
                if asof is not None:
                    logger.warning(f"Static universe used (survivorship bias) - PIT file not available")
                else:
                    logger.info(f"Loaded {len(symbols)} symbols from static file")
                    
            except Exception as e:
                logger.error(f"Failed to load static file {static_path}: {e}")
                raise FileNotFoundError(f"Cannot load universe {name} from {static_path}")
        else:
            raise FileNotFoundError(f"No universe file found for {name} at {pit_path} or {static_path}")

    # Normalize symbols
    if normalize_suffix:
        symbols = [to_provider_symbol(s, normalize_suffix) for s in symbols]
    
    # Validation guardrails
    min_expected = MIN_MEMBERS.get(universe_name, 0)
    if len(symbols) < min_expected:
        logger.warning(f"Universe {name.upper()}: only {len(symbols)} symbols (expected ≥{min_expected})")
    
    # Log coverage summary
    coverage_msg = f"Universe {name.upper()}: {len(symbols)} symbols"
    if asof is not None:
        coverage_msg += f" as of {asof.date()}"
    if used_pit:
        coverage_msg += " (PIT)"
    else:
        coverage_msg += " (static)"
    
    logger.info(coverage_msg)
    
    return symbols


def get_available_universes() -> List[str]:
    """Get list of available universe names."""
    return list(UNIVERSE_FILES.keys())


def validate_universe_files() -> Dict[str, bool]:
    """
    Validate that universe files exist and are readable.
    
    Returns:
        Dictionary mapping universe names to validation status
    """
    results = {}
    
    for name, cfg in UNIVERSE_FILES.items():
        pit_exists = cfg["pit"].exists()
        static_exists = cfg["static"].exists()
        
        if not pit_exists and not static_exists:
            logger.error(f"Universe {name}: No files found")
            results[name] = False
        else:
            logger.info(f"Universe {name}: PIT={pit_exists}, Static={static_exists}")
            results[name] = True
    
    return results


if __name__ == "__main__":
    # Test the universe registry
    logging.basicConfig(level=logging.INFO)
    
    print("Available universes:", get_available_universes())
    print("\nFile validation:")
    validate_universe_files()
    
    print("\nTesting universe loading:")
    try:
        nifty_50 = load_universe("nifty_50")
        print(f"NIFTY 50: {len(nifty_50)} symbols")
        print(f"First 5: {nifty_50[:5]}")
        
        nifty_200 = load_universe("nifty_200")
        print(f"NIFTY 200: {len(nifty_200)} symbols")
        print(f"First 5: {nifty_200[:5]}")
        
    except Exception as e:
        print(f"Error: {e}")





