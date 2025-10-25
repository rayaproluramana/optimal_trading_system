# core_functionality/data_loader.py
import pandas as pd
import numpy as np
import logging
from typing import Dict, Any, List, Optional
from datetime import datetime, timedelta
import os

logger = logging.getLogger(__name__)

class DataLoader:
    """Unified data loading interface for the trading system."""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.data_paths = config.get("data_paths", {
            "prices": "data/prices.parquet",
            "returns": "data/returns.parquet",
            "fundamentals": "data/fundamentals.parquet",
            "benchmarks": "data/benchmarks.parquet"
        })
    
    def load_price_data(self, symbol: str, start_date: datetime, end_date: datetime) -> pd.DataFrame:
        """
        Load price data for a specific symbol.
        
        Args:
            symbol: Stock symbol
            start_date: Start date for data
            end_date: End date for data
            
        Returns:
            DataFrame with OHLCV data
        """
        try:
            # Try to load from parquet file first
            prices_path = self.data_paths.get("prices", "data/prices.parquet")
            
            if os.path.exists(prices_path):
                df = pd.read_parquet(prices_path)
                
                # Filter for symbol and date range
                if 'symbol' in df.columns:
                    df = df[df['symbol'] == symbol]
                
                if 'date' in df.columns:
                    df = df[(df['date'] >= start_date) & (df['date'] <= end_date)]
                
                if not df.empty:
                    logger.debug(f"Loaded price data for {symbol}: {len(df)} rows")
                    return df
            
            # Fallback: generate synthetic data for testing
            logger.warning(f"No price data found for {symbol}, generating synthetic data")
            return self._generate_synthetic_price_data(symbol, start_date, end_date)
            
        except Exception as e:
            logger.error(f"Failed to load price data for {symbol}: {e}")
            return pd.DataFrame()
    
    def load_returns_data(self, symbol: str, start_date: datetime, end_date: datetime) -> pd.DataFrame:
        """
        Load returns data for a specific symbol.
        
        Args:
            symbol: Stock symbol
            start_date: Start date for data
            end_date: End date for data
            
        Returns:
            DataFrame with returns data
        """
        try:
            # Try to load from parquet file first
            returns_path = self.data_paths.get("returns", "data/returns.parquet")
            
            if os.path.exists(returns_path):
                df = pd.read_parquet(returns_path)
                
                # Filter for symbol and date range
                if 'symbol' in df.columns:
                    df = df[df['symbol'] == symbol]
                
                if 'date' in df.columns:
                    df = df[(df['date'] >= start_date) & (df['date'] <= end_date)]
                
                if not df.empty:
                    logger.debug(f"Loaded returns data for {symbol}: {len(df)} rows")
                    return df
            
            # Fallback: compute returns from price data
            price_data = self.load_price_data(symbol, start_date, end_date)
            if not price_data.empty and 'close' in price_data.columns:
                returns_data = price_data[['symbol', 'date']].copy()
                returns_data['returns_1d'] = price_data['close'].pct_change()
                returns_data['returns_5d'] = price_data['close'].pct_change(5)
                returns_data['returns_20d'] = price_data['close'].pct_change(20)
                return returns_data
            
            return pd.DataFrame()
            
        except Exception as e:
            logger.error(f"Failed to load returns data for {symbol}: {e}")
            return pd.DataFrame()
    
    def load_benchmark_data(self, benchmark_symbol: str, start_date: datetime, end_date: datetime) -> pd.DataFrame:
        """
        Load benchmark data (e.g., NIFTY50, S&P500).
        
        Args:
            benchmark_symbol: Benchmark symbol
            start_date: Start date for data
            end_date: End date for data
            
        Returns:
            DataFrame with benchmark data
        """
        try:
            # Try to load from parquet file first
            benchmarks_path = self.data_paths.get("benchmarks", "data/benchmarks.parquet")
            
            if os.path.exists(benchmarks_path):
                df = pd.read_parquet(benchmarks_path)
                
                # Filter for benchmark and date range
                if 'symbol' in df.columns:
                    df = df[df['symbol'] == benchmark_symbol]
                
                if 'date' in df.columns:
                    df = df[(df['date'] >= start_date) & (df['date'] <= end_date)]
                
                if not df.empty:
                    logger.debug(f"Loaded benchmark data for {benchmark_symbol}: {len(df)} rows")
                    return df
            
            # Fallback: generate synthetic benchmark data
            logger.warning(f"No benchmark data found for {benchmark_symbol}, generating synthetic data")
            return self._generate_synthetic_benchmark_data(benchmark_symbol, start_date, end_date)
            
        except Exception as e:
            logger.error(f"Failed to load benchmark data for {benchmark_symbol}: {e}")
            return pd.DataFrame()
    
    def load_fundamentals_data(self, symbol: str, start_date: datetime, end_date: datetime) -> pd.DataFrame:
        """
        Load fundamental data for a specific symbol.
        
        Args:
            symbol: Stock symbol
            start_date: Start date for data
            end_date: End date for data
            
        Returns:
            DataFrame with fundamental data
        """
        try:
            # Try to load from parquet file first
            fundamentals_path = self.data_paths.get("fundamentals", "data/fundamentals.parquet")
            
            if os.path.exists(fundamentals_path):
                df = pd.read_parquet(fundamentals_path)
                
                # Filter for symbol and date range
                if 'symbol' in df.columns:
                    df = df[df['symbol'] == symbol]
                
                if 'date' in df.columns:
                    df = df[(df['date'] >= start_date) & (df['date'] <= end_date)]
                
                if not df.empty:
                    logger.debug(f"Loaded fundamentals data for {symbol}: {len(df)} rows")
                    return df
            
            # Fallback: return empty DataFrame
            logger.warning(f"No fundamentals data found for {symbol}")
            return pd.DataFrame()
            
        except Exception as e:
            logger.error(f"Failed to load fundamentals data for {symbol}: {e}")
            return pd.DataFrame()
    
    def _generate_synthetic_price_data(self, symbol: str, start_date: datetime, end_date: datetime) -> pd.DataFrame:
        """Generate synthetic price data for testing purposes."""
        try:
            # Generate date range
            date_range = pd.date_range(start=start_date, end=end_date, freq='D')
            
            # Filter for weekdays only
            date_range = date_range[date_range.weekday < 5]
            
            # Generate synthetic price data
            np.random.seed(hash(symbol) % 2**32)  # Deterministic randomness per symbol
            
            n_days = len(date_range)
            base_price = 100.0 + hash(symbol) % 1000  # Different base price per symbol
            
            # Generate random walk
            returns = np.random.normal(0.0005, 0.02, n_days)  # 0.05% daily return, 2% volatility
            prices = base_price * np.exp(np.cumsum(returns))
            
            # Generate OHLCV data
            data = []
            for i, (date, price) in enumerate(zip(date_range, prices)):
                # Generate realistic OHLC from close price
                volatility = abs(np.random.normal(0, 0.01))
                high = price * (1 + volatility)
                low = price * (1 - volatility)
                open_price = price * (1 + np.random.normal(0, 0.005))
                volume = int(np.random.lognormal(10, 1))  # Log-normal volume
                
                data.append({
                    'symbol': symbol,
                    'date': date,
                    'open': open_price,
                    'high': high,
                    'low': low,
                    'close': price,
                    'volume': volume
                })
            
            df = pd.DataFrame(data)
            logger.info(f"Generated synthetic price data for {symbol}: {len(df)} rows")
            return df
            
        except Exception as e:
            logger.error(f"Failed to generate synthetic price data for {symbol}: {e}")
            return pd.DataFrame()
    
    def _generate_synthetic_benchmark_data(self, benchmark_symbol: str, start_date: datetime, end_date: datetime) -> pd.DataFrame:
        """Generate synthetic benchmark data for testing purposes."""
        try:
            # Generate date range
            date_range = pd.date_range(start=start_date, end=end_date, freq='D')
            date_range = date_range[date_range.weekday < 5]  # Weekdays only
            
            # Generate synthetic benchmark data
            np.random.seed(hash(benchmark_symbol) % 2**32)
            
            n_days = len(date_range)
            base_price = 1000.0  # Base index level
            
            # Generate random walk with lower volatility than individual stocks
            returns = np.random.normal(0.0003, 0.015, n_days)  # 0.03% daily return, 1.5% volatility
            prices = base_price * np.exp(np.cumsum(returns))
            
            # Generate OHLCV data
            data = []
            for i, (date, price) in enumerate(zip(date_range, prices)):
                volatility = abs(np.random.normal(0, 0.008))
                high = price * (1 + volatility)
                low = price * (1 - volatility)
                open_price = price * (1 + np.random.normal(0, 0.003))
                volume = int(np.random.lognormal(12, 1))  # Higher volume for benchmark
                
                data.append({
                    'symbol': benchmark_symbol,
                    'date': date,
                    'open': open_price,
                    'high': high,
                    'low': low,
                    'close': price,
                    'volume': volume
                })
            
            df = pd.DataFrame(data)
            logger.info(f"Generated synthetic benchmark data for {benchmark_symbol}: {len(df)} rows")
            return df
            
        except Exception as e:
            logger.error(f"Failed to generate synthetic benchmark data for {benchmark_symbol}: {e}")
            return pd.DataFrame()


# Convenience functions for backward compatibility
def load_price_data(symbol: str, start_date: datetime, end_date: datetime, config: Dict[str, Any] = None) -> pd.DataFrame:
    """Load price data for a specific symbol."""
    if config is None:
        config = {}
    loader = DataLoader(config)
    return loader.load_price_data(symbol, start_date, end_date)

def load_returns_data(symbol: str, start_date: datetime, end_date: datetime, config: Dict[str, Any] = None) -> pd.DataFrame:
    """Load returns data for a specific symbol."""
    if config is None:
        config = {}
    loader = DataLoader(config)
    return loader.load_returns_data(symbol, start_date, end_date)

def load_benchmark_data(benchmark_symbol: str, start_date: datetime, end_date: datetime, config: Dict[str, Any] = None) -> pd.DataFrame:
    """Load benchmark data."""
    if config is None:
        config = {}
    loader = DataLoader(config)
    return loader.load_benchmark_data(benchmark_symbol, start_date, end_date)

def load_fundamentals_data(symbol: str, start_date: datetime, end_date: datetime, config: Dict[str, Any] = None) -> pd.DataFrame:
    """Load fundamental data for a specific symbol."""
    if config is None:
        config = {}
    loader = DataLoader(config)
    return loader.load_fundamentals_data(symbol, start_date, end_date)



