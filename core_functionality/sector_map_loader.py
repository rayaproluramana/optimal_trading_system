# core_functionality/sector_map_loader.py
"""
Sector Map Loader with Clear Fallback Logging
============================================

Loads sector mapping with graceful fallback for missing files.
"""

import pandas as pd
import logging
from pathlib import Path
from core_functionality.ticker_normalizer import normalize_symbol

logger = logging.getLogger(__name__)


def load_sector_map(path: str = "configs/sector_map.csv") -> pd.DataFrame:
    """
    Load sector mapping with clear fallback logging.
    
    Args:
        path: Path to sector map CSV file
        
    Returns:
        DataFrame with symbol/sector columns, empty if file missing
    """
    try:
        sector_map_path = Path(path)
        if not sector_map_path.exists():
            raise FileNotFoundError(f"Sector map file not found: {path}")
        
        logger.info(f"Loading sector map from {path}")
        sector_map = pd.read_csv(sector_map_path)
        
        # Validate required columns
        if "symbol" not in sector_map.columns or "sector" not in sector_map.columns:
            raise ValueError(f"Sector map missing required columns. Got: {list(sector_map.columns)}")
        
                    # Ensure symbol is string and normalize
                    sector_map["symbol"] = sector_map["symbol"].astype(str)
                    sector_map["symbol"] = sector_map["symbol"].map(normalize_symbol)
        
        # Remove duplicates
        sector_map = sector_map.drop_duplicates(subset=["symbol"])
        
        logger.info(f"Sector map loaded successfully - {len(sector_map)} symbols mapped to {sector_map['sector'].nunique()} sectors")
        return sector_map
        
    except FileNotFoundError:
        logger.warning(f"Sector map missing at {path}, using fallback; hierarchical portfolio may degrade.")
        return pd.DataFrame({"symbol": [], "sector": []})
        
    except Exception as e:
        logger.error(f"Error loading sector map from {path}: {e}")
        logger.warning("Using fallback sector map; hierarchical portfolio may degrade.")
        return pd.DataFrame({"symbol": [], "sector": []})


def get_sector_for_symbol(symbol: str, sector_map: pd.DataFrame) -> str:
    """
    Get sector for a given symbol.
    
    Args:
        symbol: Symbol to look up
        sector_map: Sector mapping DataFrame
        
    Returns:
        Sector name or "Unknown" if not found
    """
    if sector_map.empty:
        return "Unknown"
    
    # Normalize the input symbol
    normalized_symbol = normalize_symbol(symbol)
    sector_match = sector_map[sector_map["symbol"] == normalized_symbol]
    
    if len(sector_match) > 0:
        return sector_match.iloc[0]["sector"]
    else:
        return "Unknown"


def validate_sector_map(sector_map: pd.DataFrame) -> bool:
    """
    Validate sector map structure.
    
    Args:
        sector_map: Sector mapping DataFrame
        
    Returns:
        True if valid, False otherwise
    """
    if sector_map.empty:
        logger.warning("Sector map is empty")
        return False
    
    required_columns = ["symbol", "sector"]
    if not all(col in sector_map.columns for col in required_columns):
        logger.error(f"Sector map missing required columns: {required_columns}")
        return False
    
    if sector_map["symbol"].isna().any():
        logger.error("Sector map has NA symbols")
        return False
    
    if sector_map["sector"].isna().any():
        logger.error("Sector map has NA sectors")
        return False
    
    logger.info("Sector map validation passed")
    return True
