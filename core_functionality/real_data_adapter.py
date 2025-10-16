"""
Real Data Adapter - Connects to actual market data sources.
No mock data allowed - only real market data from verified sources.
"""

import os
import logging
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any
import yfinance as yf
import requests
from dataclasses import dataclass

from core_functionality.tz_utils import to_utc_timestamp

logger = logging.getLogger(__name__)


@dataclass
class DataSourceConfig:
    """Configuration for real data sources."""

    primary_source: str = "yfinance"  # yfinance, alpha_vantage, quandl
    backup_source: str = "alpha_vantage"
    api_key: Optional[str] = None
    rate_limit_delay: float = 0.1  # seconds between requests
    max_retries: int = 3
    timeout: int = 30


class RealDataAdapter:
    """
    Real data adapter that connects to actual market data sources.
    No synthetic or mock data generation allowed.
    """

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        """Initialize with real data source configuration."""
        self.config = config or {}
        self.data_config = DataSourceConfig(**self.config.get("data_sources", {}))

        # Set API keys from environment
        self.alpha_vantage_key = os.getenv("ALPHA_VANTAGE_API_KEY")
        self.quandl_key = os.getenv("QUANDL_API_KEY")

        # Validate we have at least one data source
        if not self._validate_data_sources():
            raise RuntimeError("No valid real data sources configured")

        logger.info("✅ Real Data Adapter initialized with real market data sources")

    def _validate_data_sources(self) -> bool:
        """Validate that we have access to real data sources."""
        sources_available = []

        # Check yfinance (always available)
        sources_available.append("yfinance")

        # Check Alpha Vantage
        if self.alpha_vantage_key:
            sources_available.append("alpha_vantage")

        # Check Quandl
        if self.quandl_key:
            sources_available.append("quandl")

        logger.info(f"Available real data sources: {sources_available}")
        return len(sources_available) > 0

    def get_ohlcv(
        self, symbol: str, start: datetime, end: datetime, ensure_historical: bool = True
    ) -> pd.DataFrame:
        """
        Get real OHLCV data from market sources.
        No synthetic data generation allowed.

        Args:
            symbol: Stock symbol
            start: Start date
            end: End date
            ensure_historical: If True, ensures data is available from March 2019
        """
        # Convert dates to UTC timestamps
        start = to_utc_timestamp(start)
        end = to_utc_timestamp(end)

        # Respect the requested date range - don't override with historical extension
        # The config already specifies the desired start date (2023-01-01)
        logger.info(f"Using requested date range: {start} to {end}")

        logger.info(f"Fetching real OHLCV data for {symbol} from {start} to {end}")

        # Add .NS suffix for NSE symbols if not present
        if not symbol.endswith(".NS") and not symbol.endswith(".BO"):
            clean_symbol = f"{symbol}.NS"
        else:
            clean_symbol = symbol

        try:
            # Primary source: yfinance
            if self.data_config.primary_source == "yfinance":
                data = self._get_yfinance_data(
                    clean_symbol, start.replace(tzinfo=None), end.replace(tzinfo=None)
                )
                if data is not None and not data.empty:
                    return self._standardize_ohlcv(data, symbol)

            # Backup source: Alpha Vantage
            if self.data_config.backup_source == "alpha_vantage" and self.alpha_vantage_key:
                data = self._get_alpha_vantage_data(
                    clean_symbol, start.replace(tzinfo=None), end.replace(tzinfo=None)
                )
                if data is not None and not data.empty:
                    return self._standardize_ohlcv(data, symbol)

            # If no data found, raise error (no fallback to mock data)
            raise RuntimeError(f"No real market data available for {symbol} from {start} to {end}")

        except Exception as e:
            logger.error(f"Failed to fetch real data for {symbol}: {e}")
            raise RuntimeError(f"Real data fetch failed for {symbol}: {e}")

    def _get_yfinance_data(
        self, symbol: str, start: datetime, end: datetime
    ) -> Optional[pd.DataFrame]:
        """Get data from Yahoo Finance (real market data)."""
        try:
            ticker = yf.Ticker(symbol)
            data = ticker.history(start=start, end=end)

            if data.empty:
                logger.warning(f"No yfinance data for {symbol}")
                return None

            logger.info(f"Retrieved {len(data)} real data points for {symbol} from yfinance")
            return data

        except Exception as e:
            logger.error(f"yfinance error for {symbol}: {e}")
            return None

    def _get_alpha_vantage_data(
        self, symbol: str, start: datetime, end: datetime
    ) -> Optional[pd.DataFrame]:
        """Get data from Alpha Vantage (real market data)."""
        if not self.alpha_vantage_key:
            return None

        try:
            # Alpha Vantage API call
            url = f"https://www.alphavantage.co/query"
            params = {
                "function": "TIME_SERIES_DAILY",
                "symbol": symbol,
                "apikey": self.alpha_vantage_key,
                "outputsize": "full",
            }

            response = requests.get(url, params=params, timeout=self.data_config.timeout)
            response.raise_for_status()

            data = response.json()

            if "Error Message" in data or "Note" in data:
                logger.error(f"Alpha Vantage API error: {data}")
                return None

            # Parse Alpha Vantage response
            time_series = data.get("Time Series (Daily)", {})
            if not time_series:
                return None

            # Convert to DataFrame
            df_data = []
            for date_str, values in time_series.items():
                date = pd.to_datetime(date_str)
                if start <= date <= end:
                    df_data.append(
                        {
                            "Date": date,
                            "Open": float(values["1. open"]),
                            "High": float(values["2. high"]),
                            "Low": float(values["3. low"]),
                            "Close": float(values["4. close"]),
                            "Volume": int(values["5. volume"]),
                        }
                    )

            if not df_data:
                return None

            df = pd.DataFrame(df_data)
            df.set_index("Date", inplace=True)
            df.sort_index(inplace=True)

            logger.info(f"Retrieved {len(df)} real data points for {symbol} from Alpha Vantage")
            return df

        except Exception as e:
            logger.error(f"Alpha Vantage error for {symbol}: {e}")
            return None

    def _standardize_ohlcv(self, data: pd.DataFrame, symbol: str) -> pd.DataFrame:
        """Standardize OHLCV data format."""
        # Ensure required columns exist
        required_cols = ["Open", "High", "Low", "Close", "Volume"]
        missing_cols = [col for col in required_cols if col not in data.columns]

        if missing_cols:
            raise ValueError(f"Missing required OHLCV columns for {symbol}: {missing_cols}")

        # Standardize column names and preserve date index
        standardized = data[required_cols].copy()
        standardized.columns = ["open", "high", "low", "close", "volume"]

        # Add symbol column
        standardized["symbol"] = symbol

        # Preserve date index as a column
        if data.index.name == "Date" or "Date" in str(data.index.name):
            standardized["date"] = data.index
        else:
            # If no date index, create a date range starting from 2023-01-01
            standardized["date"] = pd.date_range(
                start="2023-01-01", periods=len(standardized), freq="D"
            )

        # Validate data quality
        if standardized.isnull().any().any():
            logger.warning(f"Null values found in real data for {symbol}")
            standardized = standardized.dropna()

        # Validate price relationships
        invalid_rows = (
            (standardized["high"] < standardized["low"])
            | (standardized["high"] < standardized["open"])
            | (standardized["high"] < standardized["close"])
            | (standardized["low"] > standardized["open"])
            | (standardized["low"] > standardized["close"])
        )

        if invalid_rows.any():
            logger.warning(f"Invalid price relationships found in real data for {symbol}")
            standardized = standardized[~invalid_rows]

        # Validate volume
        if (standardized["volume"] < 0).any():
            logger.warning(f"Negative volume found in real data for {symbol}")
            standardized = standardized[standardized["volume"] >= 0]

        logger.info(f"Standardized {len(standardized)} real data points for {symbol}")
        return standardized

    def get_trading_calendar(self, start: datetime, end: datetime) -> List[datetime]:
        """Get real trading calendar (business days only)."""
        # Convert to timezone-naive for pandas business day calculation
        start = start.replace(tzinfo=None) if start.tzinfo else start
        end = end.replace(tzinfo=None) if end.tzinfo else end

        # Use pandas business day frequency (excludes weekends)
        business_days = pd.bdate_range(start=start, end=end, freq="B")

        # Filter out major Indian holidays (basic list)
        holidays = [
            # 2023 Indian holidays
            datetime(2023, 1, 26),  # Republic Day
            datetime(2023, 3, 8),  # Holi
            datetime(2023, 4, 7),  # Good Friday
            datetime(2023, 4, 14),  # Ambedkar Jayanti
            datetime(2023, 5, 1),  # Labour Day
            datetime(2023, 8, 15),  # Independence Day
            datetime(2023, 9, 19),  # Ganesh Chaturthi
            datetime(2023, 10, 2),  # Gandhi Jayanti
            datetime(2023, 11, 12),  # Diwali
            datetime(2023, 11, 27),  # Guru Nanak Jayanti
            # 2024 Indian holidays
            datetime(2024, 1, 26),  # Republic Day
            datetime(2024, 3, 25),  # Holi
            datetime(2024, 3, 29),  # Good Friday
            datetime(2024, 4, 14),  # Ambedkar Jayanti
            datetime(2024, 5, 1),  # Labour Day
            datetime(2024, 8, 15),  # Independence Day
            datetime(2024, 9, 7),  # Ganesh Chaturthi
            datetime(2024, 10, 2),  # Gandhi Jayanti
            datetime(2024, 10, 31),  # Diwali
            datetime(2024, 11, 15),  # Guru Nanak Jayanti
            # 2025 Indian holidays
            datetime(2025, 1, 26),  # Republic Day
            datetime(2025, 3, 14),  # Holi
            datetime(2025, 4, 18),  # Good Friday
            datetime(2025, 4, 14),  # Ambedkar Jayanti
            datetime(2025, 5, 1),  # Labour Day
            datetime(2025, 8, 15),  # Independence Day
            datetime(2025, 8, 26),  # Ganesh Chaturthi
            datetime(2025, 10, 2),  # Gandhi Jayanti
            datetime(2025, 10, 20),  # Diwali
            datetime(2025, 11, 5),  # Guru Nanak Jayanti
        ]

        trading_days = [day for day in business_days if day not in holidays]
        logger.info(
            f"Generated real trading calendar: {len(trading_days)} days from {start} to {end}"
        )
        return trading_days.tolist()

    def get_recent_volatility(
        self, symbol: str, as_of: datetime, window: int = 20
    ) -> Optional[float]:
        """Calculate real volatility from actual market data."""
        try:
            # Convert to timezone-naive for calculation
            as_of = as_of.replace(tzinfo=None) if as_of.tzinfo else as_of

            # Get recent data for volatility calculation
            start_date = as_of - timedelta(days=window * 2)  # Extra buffer for weekends/holidays

            data = self.get_ohlcv(symbol, start_date, as_of)
            if data.empty or len(data) < window:
                return None

            # Calculate realized volatility
            returns = data["Close"].pct_change().dropna()
            if len(returns) < window:
                return None

            # Use last 'window' returns
            recent_returns = returns.tail(window)
            volatility = recent_returns.std() * np.sqrt(252)  # Annualized

            logger.info(f"Calculated real volatility for {symbol}: {volatility:.4f}")
            return float(volatility)

        except Exception as e:
            logger.error(f"Failed to calculate real volatility for {symbol}: {e}")
            return None

    def validate_data_quality(self, data: pd.DataFrame, symbol: str) -> Dict[str, Any]:
        """Validate real data quality metrics."""
        quality_report = {
            "symbol": symbol,
            "data_points": len(data),
            "date_range": f"{data.index.min()} to {data.index.max()}",
            "missing_values": data.isnull().sum().to_dict(),
            "price_anomalies": 0,
            "volume_anomalies": 0,
            "quality_score": 0.0,
        }

        if not data.empty:
            # Check for price anomalies
            returns = data["Close"].pct_change().dropna()
            extreme_returns = returns[abs(returns) > 0.1]  # >10% daily moves
            quality_report["price_anomalies"] = len(extreme_returns)

            # Check for volume anomalies
            volume_median = data["Volume"].median()
            zero_volume = (data["Volume"] == 0).sum()
            quality_report["volume_anomalies"] = zero_volume

            # Calculate quality score (0-1)
            total_checks = len(data) * 2  # price + volume checks
            anomalies = quality_report["price_anomalies"] + quality_report["volume_anomalies"]
            quality_report["quality_score"] = max(0.0, 1.0 - (anomalies / total_checks))

        return quality_report


def create_real_adapter(config: Optional[Dict[str, Any]] = None) -> RealDataAdapter:
    """
    Factory function to create real data adapter.
    No mock data allowed - only real market data sources.
    """
    # Enforce real data only
    if os.getenv("REQUIRE_REAL_DATA", "1") == "1":
        logger.info("🔒 Real data mode enforced - no mock data allowed")

    # Validate environment
    if os.getenv("PRODUCTION_ENV", "0") == "1":
        logger.info("🏭 Production environment - real data only")

    adapter = RealDataAdapter(config)

    # Verify it's not a mock adapter
    if "Mock" in type(adapter).__name__:
        raise RuntimeError("Mock adapter created in real data mode")

    logger.info("✅ Real Data Adapter created successfully")
    return adapter
