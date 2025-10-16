#!/usr/bin/env python3
"""
NSE Universe Configuration
=========================

Defines the universe of NSE (National Stock Exchange of India) symbols
for the trading system. Focuses on liquid, actively traded stocks.

Sectors covered:
- Banking & Financial Services
- Information Technology
- Pharmaceuticals
- Automotive
- Energy (Oil & Gas, Power)
- FMCG
- Metals & Mining
- Real Estate
- Telecommunications
- Cement
"""

import logging
from typing import Dict, List, Optional, Any
import warnings

warnings.filterwarnings("ignore")

logger = logging.getLogger(__name__)


class NSEUniverse:
    """
    NSE Universe Configuration System.

    Provides curated lists of NSE symbols by sector and market cap.
    """

    def __init__(self):
        """Initialize NSE universe system."""
        logger.info("NSEUniverse initialized")

        # NSE symbols by sector (major liquid stocks)
        self.nse_symbols = {
            # Banking & Financial Services
            "Banking": [
                "HDFCBANK",
                "ICICIBANK",
                "KOTAKBANK",
                "AXISBANK",
                "SBIN",
                "INDUSINDBK",
                "BANDHANBNK",
                "FEDERALBNK",
                "RBLBANK",
                "HDFCBANK",
                "BAJFINANCE",
                "BAJAJFINSV",
                "CHOLAFIN",
                "MFSL",
                "SBILIFE",
                "HDFCLIFE",
                "ICICIPRULI",
                "LICHSGFIN",
            ],
            # Information Technology
            "IT": [
                "TCS",
                "INFY",
                "HCLTECH",
                "TECHM",
                "WIPRO",
                "LTI",
                "MPHASIS",
                "PERSISTENT",
                "COFORGE",
                "LTTS",
                "ZENSAR",
                "HEXAWARE",
            ],
            # Pharmaceuticals
            "Pharma": [
                "SUNPHARMA",
                "DRREDDY",
                "CIPLA",
                "DIVISLAB",
                "BIOCON",
                "LUPIN",
                "AUROPHARMA",
                "GLENMARK",
                "TORNTPHARM",
                "ALKEM",
                "LAXMIMACH",
            ],
            # Automotive
            "Auto": [
                "MARUTI",
                "TATAMOTORS",
                "M&M",
                "BAJAJ-AUTO",
                "HEROMOTOCO",
                "TVSMOTOR",
                "EICHERMOT",
                "BOSCHLTD",
                "EXIDEIND",
                "AMARA",
            ],
            # Energy (Oil & Gas, Power)
            "Energy": [
                "RELIANCE",
                "ONGC",
                "IOC",
                "BPCL",
                "HINDPETRO",
                "GAIL",
                "PETRONET",
                "NTPC",
                "POWERGRID",
                "TATAPOWER",
                "ADANIPOWER",
                "TORNTPOWER",
            ],
            # FMCG
            "FMCG": [
                "HINDUNILVR",
                "ITC",
                "NESTLEIND",
                "BRITANNIA",
                "DABUR",
                "MARICO",
                "GODREJCP",
                "COLPAL",
                "UBL",
                "RADICO",
                "TATACONSUM",
            ],
            # Metals & Mining
            "Metals": [
                "TATASTEEL",
                "JSWSTEEL",
                "SAIL",
                "HINDALCO",
                "VEDL",
                "COALINDIA",
                "NMDC",
                "MOIL",
                "JINDALSTEL",
            ],
            # Real Estate
            "Realty": ["DLF", "GODREJPROP", "BRIGADE", "SOBHA", "MAHLIFE", "PURAVANKARA"],
            # Telecommunications
            "Telecom": ["BHARTIARTL", "RCOM", "TATACOMM", "IDEA", "RAILTEL"],
            # Media & Entertainment
            "Media": ["ZEEL", "SUNTV", "NETWORK18", "TVTODAY", "DISHTV"],
            # Cement
            "Cement": ["ULTRACEMCO", "SHREECEM", "GRASIM", "AMBUJACEM", "RAMCOCEM", "HEIDELBERG"],
        }

        # Large cap NSE symbols (Nifty 50 constituents)
        self.nifty_50 = [
            "RELIANCE",
            "TCS",
            "HDFCBANK",
            "INFY",
            "HINDUNILVR",
            "ICICIBANK",
            "KOTAKBANK",
            "HDFCBANK",
            "ITC",
            "SBIN",
            "BHARTIARTL",
            "ASIANPAINT",
            "MARUTI",
            "AXISBANK",
            "LT",
            "NESTLEIND",
            "SUNPHARMA",
            "TITAN",
            "ULTRACEMCO",
            "POWERGRID",
            "NTPC",
            "TATAMOTORS",
            "BAJFINANCE",
            "WIPRO",
            "ONGC",
            "TECHM",
            "HCLTECH",
            "DRREDDY",
            "JSWSTEEL",
            "TATASTEEL",
            "COALINDIA",
            "GRASIM",
            "CIPLA",
            "EICHERMOT",
            "HEROMOTOCO",
            "DIVISLAB",
            "ADANIPORTS",
            "BAJAJFINSV",
            "APOLLOHOSP",
            "INDUSINDBK",
            "BRITANNIA",
            "HDFCLIFE",
            "SBILIFE",
            "TATACONSUM",
            "HINDALCO",
            "BPCL",
            "UPL",
            "TITAGARH",
        ]

        # Mid cap NSE symbols (Nifty Next 50 constituents)
        self.nifty_next_50 = [
            "ADANIGREEN",
            "BAJAJHLDNG",
            "BANDHANBNK",
            "BERGEPAINT",
            "BIOCON",
            "BOSCHLTD",
            "COLPAL",
            "DABUR",
            "DIVISLAB",
            "DLF",
            "GAIL",
            "GODREJCP",
            "HDFCAMC",
            "ICICIGI",
            "ICICIPRULI",
            "IGL",
            "INDIGO",
            "JINDALSTEL",
            "LICHSGFIN",
            "LUPIN",
            "MARICO",
            "MFSL",
            "MOTHERSON",
            "MPHASIS",
            "MRF",
            "NMDC",
            "PAGEIND",
            "PETRONET",
            "PIDILITIND",
            "PIIND",
            "RELAXO",
            "SAIL",
            "SHREECEM",
            "SIEMENS",
            "TORNTPHARM",
            "TRENT",
            "VEDL",
            "VOLTAS",
            "YESBANK",
            "ZEEL",
            "ZOMATO",
        ]

        # Small cap NSE symbols (liquid small caps)
        self.small_cap = [
            "AARTIIND",
            "ABBOTINDIA",
            "ADANIPOWER",
            "AEGISCHEM",
            "AFFLE",
            "AIAENG",
            "AJANTPHARM",
            "AKZOINDIA",
            "ALKYLAMINE",
            "AMARA",
            "AMBER",
            "ANANTRAJ",
            "APLLTD",
            "APOLLOTYRE",
            "ARVIND",
            "ASHOKLEY",
            "ASIANPAINT",
            "ASTERDM",
            "ASTRAL",
            "ATUL",
            "AUBANK",
            "AURIONPRO",
            "AUROPHARMA",
            "BAJAJ-AUTO",
            "BALRAMCHIN",
            "BATAINDIA",
            "BEML",
            "BHARATFORG",
            "BHEL",
            "BLUEDART",
            "BSE",
            "CANFINHOME",
            "CANBK",
            "CASTROLIND",
            "CENTRALBK",
            "CENTURYPLY",
            "CHAMBLFERT",
            "CHOLAFIN",
            "CIPLA",
            "CONCOR",
            "COROMANDEL",
            "CREDITACC",
            "CROMPTON",
            "CUMMINSIND",
            "CYIENT",
            "DALBHARAT",
            "DCBBANK",
            "DEEPAKFERT",
            "DELTACORP",
            "DHANI",
            "DISHTV",
            "DIXON",
            "DMART",
            "DRREDDY",
            "EDELWEISS",
            "EMAMILTD",
            "ENDURANCE",
            "ESCORTS",
            "EXIDEIND",
            "FEDERALBNK",
            "FORTIS",
            "FRETAIL",
            "GICRE",
            "GLENMARK",
            "GNFC",
            "GODREJIND",
            "GODREJPROP",
            "GRANULES",
            "GRAPHITE",
            "GREAVESCOT",
            "GSFC",
            "GUJGASLTD",
            "HAL",
            "HAVELLS",
            "HEIDELBERG",
            "HEMIPROP",
            "HEROMOTOCO",
            "HEXAWARE",
            "HINDCOPPER",
            "HINDPETRO",
            "HINDZINC",
            "HONAUT",
            "HUDCO",
            "IBULHSGFIN",
            "IBVENTURES",
            "IDBI",
            "IDFCFIRSTB",
            "IFCI",
            "IGL",
            "INDIACEM",
            "INDIANB",
            "INDIGO",
            "INDUSINDBK",
            "INFIBEAM",
            "INOXLEISUR",
            "INTELLECT",
            "IOB",
            "IPCALAB",
            "IRCTC",
            "ITI",
            "JBCHEPHARM",
            "JKCEMENT",
            "JMFINANCIL",
            "JSL",
            "JSPL",
            "JUBLFOOD",
            "JUSTDIAL",
            "KAJARIA",
            "KALPATPOWR",
            "KANSAINER",
            "KARURVYSYA",
            "KEC",
            "KEI",
            "KOTAKBANK",
            "KPITTECH",
            "KRBL",
            "L&TFH",
            "LAXMIMACH",
            "LEMONTREE",
            "LICHSGFIN",
            "LINDEINDIA",
            "LTI",
            "LTTS",
            "LUPIN",
            "M&M",
            "M&MFIN",
            "MAHABANK",
            "MAHINDCIE",
            "MANAPPURAM",
            "MARICO",
            "MARUTI",
            "MCX",
            "METROPOLIS",
            "MOTHERSON",
            "MPHASIS",
            "MRF",
            "MSTC",
            "MUTHOOTFIN",
            "NATIONALUM",
            "NAUKRI",
            "NAVINFLUOR",
            "NBCC",
            "NCC",
            "NESTLEIND",
            "NETWORK18",
            "NHPC",
            "NILKAMAL",
            "NMDC",
            "NOCIL",
            "NTPC",
            "OBEROI",
            "OIL",
            "ONGC",
            "ORIENTELEC",
            "PAGEIND",
            "PAGEIND",
            "PEL",
            "PERSISTENT",
            "PETRONET",
            "PFIZER",
            "PGHH",
            "PHOENIXLTD",
            "PIDILITIND",
            "PIIND",
            "PNB",
            "POLYCAB",
            "POWERGRID",
            "PRESTIGE",
            "PROZONINTU",
            "PSB",
            "PSUBNK",
            "PVR",
            "RALLIS",
            "RAMCOCEM",
            "RATNAMANI",
            "RBLBANK",
            "RECLTD",
            "RELAXO",
            "RELIANCE",
            "RHIM",
            "RITES",
            "RPOWER",
            "SAIL",
            "SANOFI",
            "SCHAEFFLER",
            "SCHNEIDER",
            "SEQUENT",
            "SHILPAMED",
            "SHREECEM",
            "SIEMENS",
            "SJVN",
            "SOBHA",
            "SOLARINDS",
            "SONATSOFTW",
            "SPANDANA",
            "SPICEJET",
            "SRF",
            "SRTRANSFIN",
            "STAR",
            "STC",
            "SUDARSCHEM",
            "SUNPHARMA",
            "SUNTV",
            "SUPREMEIND",
            "SUZLON",
            "SYMPHONY",
            "TANLA",
            "TATACHEM",
            "TATACOMM",
            "TATACONSUM",
            "TATAELXSI",
            "TATAMOTORS",
            "TATAPOWER",
            "TATASTEEL",
            "TATATEA",
            "TECHM",
            "THERMAX",
            "TITAGARH",
            "TITAN",
            "TORNTPHARM",
            "TORNTPOWER",
            "TRENT",
            "TRIDENT",
            "TTKPRESTIG",
            "TV18BRDCST",
            "TVSMOTOR",
            "TVTODAY",
            "UBL",
            "UJJIVAN",
            "ULTRACEMCO",
            "UNIONBANK",
            "UPL",
            "VAIBHAVGBL",
            "VEDL",
            "VGUARD",
            "VINATIORGA",
            "VIPIND",
            "VOLTAS",
            "WABCOINDIA",
            "WELCORP",
            "WIPRO",
            "YESBANK",
            "ZEEL",
            "ZENSAR",
            "ZOMATO",
        ]

        # Create combined universe
        self.all_symbols = []
        for sector_symbols in self.nse_symbols.values():
            self.all_symbols.extend(sector_symbols)

        # Remove duplicates and sort
        self.all_symbols = sorted(list(set(self.all_symbols)))

        logger.info(
            f"NSE universe initialized with {len(self.all_symbols)} symbols across {len(self.nse_symbols)} sectors"
        )

    def get_symbols_by_sector(self, sector: str) -> List[str]:
        """
        Get symbols for a specific sector.

        Args:
            sector: Sector name

        Returns:
            List of symbols in the sector
        """
        return self.nse_symbols.get(sector, [])

    def get_all_symbols(self) -> List[str]:
        """
        Get all NSE symbols.

        Returns:
            List of all symbols
        """
        return self.all_symbols

    def get_symbol_sector(self, symbol: str) -> str:
        """
        Get the sector for a specific symbol.

        Args:
            symbol: Symbol name

        Returns:
            Sector name or "Others" if not found
        """
        for sector, symbols in self.nse_symbols.items():
            if symbol in symbols:
                return sector
        return "Others"

    def get_nifty_50(self) -> List[str]:
        """
        Get Nifty 50 symbols.

        Returns:
            List of Nifty 50 symbols
        """
        return self.nifty_50.copy()

    def get_nifty_next_50(self) -> List[str]:
        """
        Get Nifty Next 50 symbols.

        Returns:
            List of Nifty Next 50 symbols
        """
        return self.nifty_next_50.copy()

    def get_small_cap(self) -> List[str]:
        """
        Get small cap symbols.

        Returns:
            List of small cap symbols
        """
        return self.small_cap.copy()

    def get_large_cap_universe(self) -> List[str]:
        """
        Get large cap universe (Nifty 50 + Next 50).

        Returns:
            List of large cap symbols
        """
        large_cap = self.nifty_50 + self.nifty_next_50
        return sorted(list(set(large_cap)))

    def get_sector_list(self) -> List[str]:
        """
        Get list of available sectors.

        Returns:
            List of sector names
        """
        return list(self.nse_symbols.keys())

    def get_symbol_sector(self, symbol: str) -> Optional[str]:
        """
        Get sector for a specific symbol.

        Args:
            symbol: Stock symbol

        Returns:
            Sector name or None if not found
        """
        for sector, symbols in self.nse_symbols.items():
            if symbol in symbols:
                return sector
        return None

    def validate_symbol(self, symbol: str) -> bool:
        """
        Validate if a symbol exists in NSE universe.

        Args:
            symbol: Stock symbol

        Returns:
            True if symbol exists, False otherwise
        """
        return symbol in self.all_symbols

    def get_universe_stats(self) -> Dict[str, Any]:
        """
        Get universe statistics.

        Returns:
            Dictionary with universe statistics
        """
        stats = {
            "total_symbols": len(self.all_symbols),
            "sectors": len(self.nse_symbols),
            "nifty_50": len(self.nifty_50),
            "nifty_next_50": len(self.nifty_next_50),
            "small_cap": len(self.small_cap),
            "sector_breakdown": {
                sector: len(symbols) for sector, symbols in self.nse_symbols.items()
            },
        }

        return stats

    def get_recommended_universe(self, universe_type: str = "large_cap") -> List[str]:
        """
        Get recommended universe based on type.

        Args:
            universe_type: Type of universe ('large_cap', 'mid_cap', 'small_cap', 'all')

        Returns:
            List of recommended symbols
        """
        if universe_type == "large_cap":
            return self.get_large_cap_universe()
        elif universe_type == "mid_cap":
            return self.get_nifty_next_50()
        elif universe_type == "small_cap":
            return self.get_small_cap()
        elif universe_type == "all":
            return self.get_all_symbols()
        else:
            logger.warning(f"Unknown universe type: {universe_type}, returning large cap")
            return self.get_large_cap_universe()


def main():
    """Test the NSE universe system."""
    # Initialize NSE universe
    nse_universe = NSEUniverse()

    # Display statistics
    stats = nse_universe.get_universe_stats()

    print("NSE Universe Statistics:")
    print("=" * 50)
    print(f"Total Symbols: {stats['total_symbols']}")
    print(f"Sectors: {stats['sectors']}")
    print(f"Nifty 50: {stats['nifty_50']}")
    print(f"Nifty Next 50: {stats['nifty_next_50']}")
    print(f"Small Cap: {stats['small_cap']}")

    print("\nSector Breakdown:")
    for sector, count in stats["sector_breakdown"].items():
        print(f"  {sector}: {count} symbols")

    # Test recommended universes
    print("\nRecommended Universes:")
    print(f"Large Cap: {len(nse_universe.get_recommended_universe('large_cap'))} symbols")
    print(f"Mid Cap: {len(nse_universe.get_recommended_universe('mid_cap'))} symbols")
    print(f"Small Cap: {len(nse_universe.get_recommended_universe('small_cap'))} symbols")
    print(f"All: {len(nse_universe.get_recommended_universe('all'))} symbols")

    # Test symbol validation
    test_symbols = ["RELIANCE", "TCS", "HDFCBANK", "INVALID_SYMBOL"]
    print("\nSymbol Validation:")
    for symbol in test_symbols:
        sector = nse_universe.get_symbol_sector(symbol)
        valid = nse_universe.validate_symbol(symbol)
        print(f"  {symbol}: {'✓' if valid else '✗'} ({sector if sector else 'Unknown'})")


if __name__ == "__main__":
    main()
