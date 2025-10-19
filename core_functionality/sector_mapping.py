"""
NSE Sector Mapping for Live Feed Integration
Provides sector classification for NSE symbols
"""

import pandas as pd
from typing import Dict, List, Set
import logging

logger = logging.getLogger(__name__)

class NSESectorMapping:
    """NSE Sector Mapping for live feed validation and analysis."""
    
    def __init__(self):
        # NSE sector mapping - simplified for demo
        # In production, this would be loaded from a comprehensive mapping file
        self.sector_mapping = {
            # Banking & Financial Services
            "HDFCBANK.NS": "BANKING",
            "ICICIBANK.NS": "BANKING", 
            "KOTAKBANK.NS": "BANKING",
            "SBIN.NS": "BANKING",
            "AXISBANK.NS": "BANKING",
            "INDUSINDBK.NS": "BANKING",
            "BAJFINANCE.NS": "FINANCIAL_SERVICES",
            "BAJAJFINSV.NS": "FINANCIAL_SERVICES",
            
            # IT Services
            "TCS.NS": "IT",
            "INFY.NS": "IT",
            "HCLTECH.NS": "IT",
            "WIPRO.NS": "IT",
            "TECHM.NS": "IT",
            
            # Oil & Gas
            "RELIANCE.NS": "OIL_GAS",
            "ONGC.NS": "OIL_GAS",
            "GAIL.NS": "OIL_GAS",
            
            # FMCG
            "HINDUNILVR.NS": "FMCG",
            "ITC.NS": "FMCG",
            "NESTLEIND.NS": "FMCG",
            "MARICO.NS": "FMCG",
            
            # Pharmaceuticals
            "SUNPHARMA.NS": "PHARMA",
            "DRREDDY.NS": "PHARMA",
            "CIPLA.NS": "PHARMA",
            "DIVISLAB.NS": "PHARMA",
            
            # Telecom
            "BHARTIARTL.NS": "TELECOM",
            "JIO.NS": "TELECOM",
            
            # Automobiles
            "MARUTI.NS": "AUTOMOBILES",
            "TATAMOTORS.NS": "AUTOMOBILES",
            "BAJAJ-AUTO.NS": "AUTOMOBILES",
            "HEROMOTOCO.NS": "AUTOMOBILES",
            
            # Metals
            "TATASTEEL.NS": "METALS",
            "JSWSTEEL.NS": "METALS",
            "HINDALCO.NS": "METALS",
            
            # Cement
            "ULTRACEMCO.NS": "CEMENT",
            "SHREECEM.NS": "CEMENT",
            "GRASIM.NS": "CEMENT",
            
            # Power
            "NTPC.NS": "POWER",
            "POWERGRID.NS": "POWER",
            "ADANIPOWER.NS": "POWER",
            
            # Engineering & Construction
            "LT.NS": "ENGINEERING",
            "BHEL.NS": "ENGINEERING",
            "ADANIPORTS.NS": "INFRASTRUCTURE",
            
            # Consumer Durables
            "TITAN.NS": "CONSUMER_DURABLES",
            "VOLTAS.NS": "CONSUMER_DURABLES",
            
            # Media & Entertainment
            "ZEEL.NS": "MEDIA",
            "SUNTV.NS": "MEDIA",
            
            # Retail
            "TRENT.NS": "RETAIL",
            "SHOPERSTOP.NS": "RETAIL",
            
            # Real Estate
            "DLF.NS": "REAL_ESTATE",
            "GODREJPROP.NS": "REAL_ESTATE",
            
            # Agriculture
            "UPL.NS": "AGRICULTURE",
            "RALLIS.NS": "AGRICULTURE",
            
            # Airlines
            "INDIGO.NS": "AIRLINES",
            "SPICEJET.NS": "AIRLINES",
            
            # Hotels
            "IHOTEL.NS": "HOSPITALITY",
            "LEMONTREE.NS": "HOSPITALITY",
        }
        
        # Default sector for unmapped symbols
        self.default_sector = "UNKNOWN"
    
    def get_sector(self, symbol: str) -> str:
        """Get sector for a single symbol."""
        return self.sector_mapping.get(symbol.upper(), self.default_sector)
    
    def get_sectors(self, symbols: List[str]) -> Dict[str, str]:
        """Get sector mapping for multiple symbols."""
        return {symbol: self.get_sector(symbol) for symbol in symbols}
    
    def coverage(self, symbols) -> float:
        """
        Calculate sector coverage percentage.
        Returns the fraction of symbols that have known sector mappings.
        """
        # Handle both list and pandas array inputs
        if hasattr(symbols, 'tolist'):
            symbols = symbols.tolist()
        elif not isinstance(symbols, list):
            symbols = list(symbols)
            
        if not symbols:
            return 0.0
        
        mapped_count = sum(1 for symbol in symbols if self.get_sector(symbol) != self.default_sector)
        return mapped_count / len(symbols)
    
    def get_sector_symbols(self, sector: str) -> List[str]:
        """Get all symbols in a given sector."""
        return [symbol for symbol, sec in self.sector_mapping.items() if sec == sector]
    
    def get_all_sectors(self) -> Set[str]:
        """Get all available sectors."""
        return set(self.sector_mapping.values())
    
    def validate_symbols(self, symbols: List[str]) -> Dict[str, bool]:
        """
        Validate symbols against known mappings.
        Returns dict with symbol -> is_valid mapping.
        """
        return {symbol: self.get_sector(symbol) != self.default_sector for symbol in symbols}
    
    def get_sector_summary(self, symbols: List[str]) -> pd.DataFrame:
        """
        Get sector distribution summary for given symbols.
        Returns DataFrame with sector counts and percentages.
        """
        sector_counts = {}
        for symbol in symbols:
            sector = self.get_sector(symbol)
            sector_counts[sector] = sector_counts.get(sector, 0) + 1
        
        df = pd.DataFrame([
            {"sector": sector, "count": count, "percentage": count/len(symbols)*100}
            for sector, count in sector_counts.items()
        ]).sort_values("count", ascending=False)
        
        return df

# Global instance for easy import
nse_sector_mapping = NSESectorMapping()

if __name__ == "__main__":
    # Test the sector mapping
    mapping = NSESectorMapping()
    
    # Test symbols
    test_symbols = [
        "RELIANCE.NS", "TCS.NS", "HDFCBANK.NS", "INFY.NS", 
        "HINDUNILVR.NS", "ITC.NS", "SBIN.NS", "BHARTIARTL.NS",
        "UNKNOWN_SYMBOL.NS"
    ]
    
    print("Sector Mapping Test:")
    print("=" * 50)
    
    for symbol in test_symbols:
        sector = mapping.get_sector(symbol)
        print(f"{symbol:20} -> {sector}")
    
    print(f"\nCoverage: {mapping.coverage(test_symbols):.1%}")
    
    print("\nSector Summary:")
    print(mapping.get_sector_summary(test_symbols))
    
    print(f"\nAll Sectors: {sorted(mapping.get_all_sectors())}")