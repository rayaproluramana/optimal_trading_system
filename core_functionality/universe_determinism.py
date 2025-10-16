#!/usr/bin/env python3
"""
Universe Determinism Module
===========================

Ensures deterministic universe selection with explicit symbol lists and checksums.
Prevents universe drift between backtest and production.
"""

import hashlib
import logging
from typing import List, Dict, Any, Optional
from dataclasses import dataclass

logger = logging.getLogger(__name__)


@dataclass
class UniverseConfig:
    """Deterministic universe configuration."""

    name: str
    symbols: List[str]
    description: str
    checksum: str
    max_symbols: Optional[int] = None

    def __post_init__(self):
        """Validate and compute checksum if not provided."""
        if not self.checksum:
            self.checksum = self._compute_checksum()

        if self.max_symbols and len(self.symbols) > self.max_symbols:
            logger.warning(
                f"Universe {self.name} has {len(self.symbols)} symbols but max_symbols={self.max_symbols}"
            )

    def _compute_checksum(self) -> str:
        """Compute SHA256 checksum of sorted symbol list."""
        sorted_symbols = sorted(self.symbols)
        symbol_string = "|".join(sorted_symbols)
        return hashlib.sha256(symbol_string.encode()).hexdigest()[:16]

    def get_symbols(self) -> List[str]:
        """Get symbols, optionally limited by max_symbols."""
        if self.max_symbols:
            return self.symbols[: self.max_symbols]
        return self.symbols.copy()

    def validate_symbols(self, symbols: List[str]) -> bool:
        """Validate that provided symbols match this universe."""
        expected = set(self.get_symbols())
        actual = set(symbols)
        return expected == actual


class UniverseManager:
    """Manages deterministic universes."""

    def __init__(self):
        """Initialize with predefined universes."""
        self.universes = {
            "debug_1week": UniverseConfig(
                name="debug_1week",
                symbols=["SBIN.NS", "ICICIBANK.NS", "RELIANCE.NS", "HDFCBANK.NS", "TCS.NS"],
                description="Debug 1-week universe - NIFTY 50 subset",
                checksum="",  # Will be computed
                max_symbols=5,
            ),
            "nifty_50": UniverseConfig(
                name="nifty_50",
                symbols=[
                    "RELIANCE.NS",
                    "TCS.NS",
                    "HDFCBANK.NS",
                    "ICICIBANK.NS",
                    "KOTAKBANK.NS",
                    "HINDUNILVR.NS",
                    "ITC.NS",
                    "SBIN.NS",
                    "BHARTIARTL.NS",
                    "LT.NS",
                    "ASIANPAINT.NS",
                    "MARUTI.NS",
                    "AXISBANK.NS",
                    "NESTLEIND.NS",
                    "ULTRACEMCO.NS",
                    "SUNPHARMA.NS",
                    "TITAN.NS",
                    "POWERGRID.NS",
                    "NTPC.NS",
                    "COALINDIA.NS",
                    "TECHM.NS",
                    "WIPRO.NS",
                    "INFY.NS",
                    "HCLTECH.NS",
                    "TATAMOTORS.NS",
                    "BAJFINANCE.NS",
                    "BAJAJFINSV.NS",
                    "DRREDDY.NS",
                    "CIPLA.NS",
                    "ONGC.NS",
                    "GRASIM.NS",
                    "JSWSTEEL.NS",
                    "TATASTEEL.NS",
                    "ADANIPORTS.NS",
                    "ADANIGREEN.NS",
                    "ADANITRANS.NS",
                    "APOLLOHOSP.NS",
                    "BAJAJHLDNG.NS",
                    "BRITANNIA.NS",
                    "DIVISLAB.NS",
                    "EICHERMOT.NS",
                    "HEROMOTOCO.NS",
                    "INDUSINDBK.NS",
                    "M&M.NS",
                    "SBILIFE.NS",
                    "SHREECEM.NS",
                    "TATACONSUM.NS",
                    "UPL.NS",
                    "WIPRO.NS",
                    "ZEEL.NS",
                ],
                description="NIFTY 50 universe",
                checksum="",  # Will be computed
                max_symbols=50,
            ),
            "nifty_100": UniverseConfig(
                name="nifty_100",
                symbols=[
                    "RELIANCE.NS",
                    "TCS.NS",
                    "HDFCBANK.NS",
                    "ICICIBANK.NS",
                    "KOTAKBANK.NS",
                    "HINDUNILVR.NS",
                    "ITC.NS",
                    "SBIN.NS",
                    "BHARTIARTL.NS",
                    "LT.NS",
                    "ASIANPAINT.NS",
                    "MARUTI.NS",
                    "AXISBANK.NS",
                    "NESTLEIND.NS",
                    "ULTRACEMCO.NS",
                    "SUNPHARMA.NS",
                    "TITAN.NS",
                    "POWERGRID.NS",
                    "NTPC.NS",
                    "COALINDIA.NS",
                    "TECHM.NS",
                    "WIPRO.NS",
                    "INFY.NS",
                    "HCLTECH.NS",
                    "TATAMOTORS.NS",
                    "BAJFINANCE.NS",
                    "BAJAJFINSV.NS",
                    "DRREDDY.NS",
                    "CIPLA.NS",
                    "ONGC.NS",
                    "GRASIM.NS",
                    "JSWSTEEL.NS",
                    "TATASTEEL.NS",
                    "ADANIPORTS.NS",
                    "ADANIGREEN.NS",
                    "ADANITRANS.NS",
                    "APOLLOHOSP.NS",
                    "BAJAJHLDNG.NS",
                    "BRITANNIA.NS",
                    "DIVISLAB.NS",
                    "EICHERMOT.NS",
                    "HEROMOTOCO.NS",
                    "INDUSINDBK.NS",
                    "M&M.NS",
                    "SBILIFE.NS",
                    "SHREECEM.NS",
                    "TATACONSUM.NS",
                    "UPL.NS",
                    "WIPRO.NS",
                    "ZEEL.NS",
                    # Additional NIFTY 100 symbols (simplified list)
                    "ADANIENT.NS",
                    "ADANIPOWER.NS",
                    "AMBUJACEM.NS",
                    "BANDHANBNK.NS",
                    "BERGEPAINT.NS",
                    "BIOCON.NS",
                    "BOSCHLTD.NS",
                    "CADILAHC.NS",
                    "CHOLAFIN.NS",
                    "COLPAL.NS",
                    "CONCOR.NS",
                    "DABUR.NS",
                    "GAIL.NS",
                    "GODREJCP.NS",
                    "HDFCLIFE.NS",
                    "HDFCAMC.NS",
                    "HINDPETRO.NS",
                    "IBULHSGFIN.NS",
                    "ICICIGI.NS",
                    "ICICIPRULI.NS",
                    "IDEA.NS",
                    "IGL.NS",
                    "INDIGO.NS",
                    "IOC.NS",
                    "JINDALSTEL.NS",
                    "LICHSGFIN.NS",
                    "LUPIN.NS",
                    "MCDOWELL-N.NS",
                    "MFSL.NS",
                    "MINDTREE.NS",
                    "MOTHERSON.NS",
                    "MRF.NS",
                    "MUTHOOTFIN.NS",
                    "NAUKRI.NS",
                    "PEL.NS",
                    "PETRONET.NS",
                    "PIDILITIND.NS",
                    "PNB.NS",
                    "PVR.NS",
                    "RBLBANK.NS",
                    "SAIL.NS",
                    "SIEMENS.NS",
                    "SRF.NS",
                    "TATAPOWER.NS",
                    "TORNTPHARM.NS",
                    "TRENT.NS",
                    "VEDL.NS",
                    "VOLTAS.NS",
                    "YESBANK.NS",
                    "ZOMATO.NS",
                ],
                description="NIFTY 100 universe",
                checksum="",  # Will be computed
                max_symbols=100,
            ),
        }

        # Compute checksums
        for universe in self.universes.values():
            universe.checksum = universe._compute_checksum()

        logger.info(f"UniverseManager initialized with {len(self.universes)} universes")

    def get_universe(self, name: str) -> Optional[UniverseConfig]:
        """Get universe by name."""
        return self.universes.get(name)

    def get_symbols(self, universe_name: str) -> List[str]:
        """Get symbols for a universe."""
        universe = self.get_universe(universe_name)
        if not universe:
            raise ValueError(f"Universe '{universe_name}' not found")
        return universe.get_symbols()

    def validate_universe_match(self, universe_name: str, symbols: List[str]) -> bool:
        """Validate that symbols match the expected universe."""
        universe = self.get_universe(universe_name)
        if not universe:
            return False
        return universe.validate_symbols(symbols)

    def get_universe_metadata(self, universe_name: str) -> Dict[str, Any]:
        """Get metadata for a universe."""
        universe = self.get_universe(universe_name)
        if not universe:
            return {}

        return {
            "name": universe.name,
            "description": universe.description,
            "symbol_count": len(universe.symbols),
            "max_symbols": universe.max_symbols,
            "checksum": universe.checksum,
            "symbols": universe.get_symbols(),
        }


# Global instance
universe_manager = UniverseManager()


def get_deterministic_universe(universe_name: str) -> List[str]:
    """Get deterministic universe symbols."""
    return universe_manager.get_symbols(universe_name)


def validate_universe_consistency(universe_name: str, symbols: List[str]) -> bool:
    """Validate universe consistency."""
    return universe_manager.validate_universe_match(universe_name, symbols)


def get_universe_checksum(universe_name: str) -> str:
    """Get universe checksum for validation."""
    universe = universe_manager.get_universe(universe_name)
    return universe.checksum if universe else ""


if __name__ == "__main__":
    # Test the universe manager
    print("Available universes:")
    for name, universe in universe_manager.universes.items():
        print(f"  {name}: {universe.description} (checksum: {universe.checksum})")

    # Test debug_1week universe
    debug_symbols = get_deterministic_universe("debug_1week")
    print(f"\nDebug 1-week symbols: {debug_symbols}")

    # Test validation
    is_valid = validate_universe_consistency("debug_1week", debug_symbols)
    print(f"Validation result: {is_valid}")

    # Test metadata
    metadata = universe_manager.get_universe_metadata("debug_1week")
    print(f"Metadata: {metadata}")
