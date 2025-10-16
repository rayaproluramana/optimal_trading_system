"""
Market data fetcher for regime gating and relative strength calculations.
Fetches NIFTY index and sector data for enhanced Phase-1.1 filtering.
"""

import pandas as pd
import numpy as np
import logging
from typing import Dict, Optional, Tuple
import yfinance as yf
from datetime import datetime, timedelta

logger = logging.getLogger(__name__)


class MarketDataFetcher:
    """Fetches market index and sector data for regime gating."""

    def __init__(self):
        """Initialize market data fetcher."""
        self.cache = {}
        logger.info("MarketDataFetcher initialized")

    def fetch_nifty_data(
        self,
        start_date: datetime,
        end_date: datetime,
        symbol: str = "^NSEI",  # NIFTY 50 index
    ) -> pd.DataFrame:
        """
        Fetch NIFTY index data for regime gating.

        Args:
            start_date: Start date for data
            end_date: End date for data
            symbol: NIFTY symbol (default: ^NSEI)

        Returns:
            DataFrame with OHLCV data for NIFTY
        """
        cache_key = f"nifty_{symbol}_{start_date.date()}_{end_date.date()}"

        if cache_key in self.cache:
            logger.info(f"Using cached NIFTY data for {symbol}")
            return self.cache[cache_key]

        try:
            logger.info(
                f"Fetching NIFTY data for {symbol} from {start_date.date()} to {end_date.date()}"
            )

            # Fetch data using yfinance
            ticker = yf.Ticker(symbol)
            data = ticker.history(start=start_date, end=end_date)

            if data.empty:
                logger.warning(f"No NIFTY data found for {symbol}")
                return pd.DataFrame()

            # Standardize column names
            data = data.reset_index()
            data["symbol"] = symbol
            data["date"] = pd.to_datetime(data["Date"], utc=True).dt.tz_localize(None)

            # Select required columns
            data = data[["symbol", "date", "Open", "High", "Low", "Close", "Volume"]]
            data.columns = ["symbol", "date", "open", "high", "low", "close", "volume"]

            # Set date as index
            data = data.set_index("date")

            # Cache the result
            self.cache[cache_key] = data

            logger.info(f"Successfully fetched {len(data)} NIFTY records")
            return data

        except Exception as e:
            logger.error(f"Failed to fetch NIFTY data for {symbol}: {e}")
            return pd.DataFrame()

    def fetch_sector_data(
        self, start_date: datetime, end_date: datetime, sector_symbols: Dict[str, str] = None
    ) -> Dict[str, pd.DataFrame]:
        """
        Fetch sector index data for sector regime gating.

        Args:
            start_date: Start date for data
            end_date: End date for data
            sector_symbols: Dictionary mapping sector names to symbols

        Returns:
            Dictionary mapping sector names to DataFrames
        """
        if sector_symbols is None:
            # Default sector symbols (these would need to be updated with actual sector indices)
            sector_symbols = {
                "Banking": "^NSEBANK",
                "IT": "^CNXIT",
                "FMCG": "^CNXFMCG",
                "Auto": "^CNXAUTO",
                "Energy": "^CNXENERGY",
                "Metals": "^CNXMETAL",
                "Pharma": "^CNXPHARMA",
                "Real_Estate": "^CNXREALTY",
                "Media": "^CNXMEDIA",
                "Telecom": "^CNXTELE",
            }

        sector_data = {}

        for sector_name, symbol in sector_symbols.items():
            try:
                logger.info(f"Fetching sector data for {sector_name} ({symbol})")

                ticker = yf.Ticker(symbol)
                data = ticker.history(start=start_date, end=end_date)

                if data.empty:
                    logger.warning(f"No data found for sector {sector_name} ({symbol})")
                    continue

                # Standardize column names
                data = data.reset_index()
                data["symbol"] = symbol
                data["date"] = pd.to_datetime(data["Date"], utc=True).dt.tz_localize(None)

                # Select required columns
                data = data[["symbol", "date", "Open", "High", "Low", "Close", "Volume"]]
                data.columns = ["symbol", "date", "open", "high", "low", "close", "volume"]

                # Set date as index
                data = data.set_index("date")

                sector_data[sector_name] = data
                logger.info(f"Successfully fetched {len(data)} records for {sector_name}")

            except Exception as e:
                logger.error(f"Failed to fetch sector data for {sector_name} ({symbol}): {e}")
                continue

        return sector_data

    def get_regime_data(
        self, start_date: datetime, end_date: datetime, include_sectors: bool = True
    ) -> Tuple[pd.DataFrame, Dict[str, pd.DataFrame]]:
        """
        Get all regime data (NIFTY + sectors) for enhanced filtering.

        Args:
            start_date: Start date for data
            end_date: End date for data
            include_sectors: Whether to include sector data

        Returns:
            Tuple of (nifty_data, sector_data_dict)
        """
        logger.info("Fetching regime data for enhanced Phase-1.1 filtering...")

        # Fetch NIFTY data
        nifty_data = self.fetch_nifty_data(start_date, end_date)

        # Fetch sector data if requested
        sector_data = {}
        if include_sectors:
            sector_data = self.fetch_sector_data(start_date, end_date)

        logger.info(
            f"Regime data fetch completed: NIFTY={len(nifty_data)} records, Sectors={len(sector_data)}"
        )

        return nifty_data, sector_data

    def clear_cache(self):
        """Clear the data cache."""
        self.cache.clear()
        logger.info("Market data cache cleared")


def create_regime_data_for_backtest(
    start_date: datetime, end_date: datetime, config: Dict = None
) -> Tuple[pd.DataFrame, Dict[str, pd.DataFrame]]:
    """
    Create regime data for backtesting with enhanced Phase-1.1.

    Args:
        start_date: Start date for backtest
        end_date: End date for backtest
        config: Configuration dictionary

    Returns:
        Tuple of (nifty_data, sector_data_dict)
    """
    fetcher = MarketDataFetcher()

    # Check if regime gating is enabled
    include_sectors = True
    if config and "phase1_1_enhanced" in config:
        enhanced_config = config["phase1_1_enhanced"]
        if "regime_gate" in enhanced_config:
            include_sectors = enhanced_config["regime_gate"].get("sector_gate", True)

    return fetcher.get_regime_data(start_date, end_date, include_sectors)
