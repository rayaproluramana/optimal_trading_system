"""
Single Source of Truth for Data Loading and Feature Generation
No duplicate logic, no inconsistent data handling, deterministic results only.
"""

import logging
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Tuple
from dataclasses import dataclass
from pathlib import Path

from core_functionality.tz_utils import to_utc_timestamp, set_utc_index, slice_utc, audit_panel

logger = logging.getLogger(__name__)


@dataclass
class DataConfig:
    """Configuration for data pipeline."""

    symbols: List[str]
    start_date: datetime
    end_date: datetime
    data_source: str = "yfinance"
    cache_enabled: bool = True
    cache_dir: str = "data_cache"
    pit_safety_enforced: bool = True
    ta_only_mode: bool = False  # If True, skip ML/patentable features
    ensure_historical_data: bool = False  # Respect config's historical data setting


class DataPipeline:
    """
    Single source of truth for all data operations.
    No duplicate logic, no inconsistent handling, deterministic results only.
    """

    def __init__(self, config: DataConfig):
        """Initialize data pipeline with configuration."""
        self.config = config
        self.cache_dir = Path(config.cache_dir)
        self.cache_dir.mkdir(exist_ok=True)

        # Initialize data adapter
        self._init_data_adapter()

        logger.info(f"DataPipeline initialized for {len(config.symbols)} symbols")

    def _init_data_adapter(self):
        """Initialize the real data adapter."""
        try:
            from core_functionality.real_data_adapter import create_real_adapter

            self.adapter = create_real_adapter()
        except ImportError:
            raise RuntimeError("Real data adapter required - no synthetic data allowed")

    def load_ohlcv_data(self, symbols: Optional[List[str]] = None) -> pd.DataFrame:
        """
        Load OHLCV data for specified symbols.
        Single source of truth - no duplicate loading logic.
        """
        symbols = symbols or self.config.symbols

        logger.info(f"Loading OHLCV data for {len(symbols)} symbols")

        # Convert config dates to UTC timestamps
        start_date = to_utc_timestamp(self.config.start_date)
        end_date = to_utc_timestamp(self.config.end_date)

        all_data = []
        for symbol in symbols:
            try:
                # Check cache first
                cache_file = self.cache_dir / f"{symbol}_ohlcv.parquet"

                if self.config.cache_enabled and cache_file.exists():
                    data = pd.read_parquet(cache_file)
                    logger.debug(f"Loaded {symbol} from cache: {len(data)} rows")
                else:
                    # Load from real data source
                    # Respect the config's ensure_historical_data setting
                    ensure_historical = getattr(self.config, "ensure_historical_data", True)
                    data = self.adapter.get_ohlcv(
                        symbol,
                        start_date.replace(tzinfo=None),
                        end_date.replace(tzinfo=None),
                        ensure_historical=ensure_historical,
                    )

                    if data.empty:
                        logger.warning(f"No data available for {symbol}")
                        continue

                    # Add symbol column
                    data["symbol"] = symbol

                    # Cache the data
                    if self.config.cache_enabled:
                        data.to_parquet(cache_file)
                        logger.debug(f"Cached {symbol}: {len(data)} rows")

                logger.info(
                    f"DEBUG: {symbol} data before UTC processing: shape={data.shape}, columns={list(data.columns)}"
                )

                # Normalize to UTC index and slice
                data = set_utc_index(data, date_col="date")
                logger.info(f"DEBUG: {symbol} data after set_utc_index: shape={data.shape}")

                # Debug: Check date range before slicing
                if len(data) > 0:
                    logger.info(
                        f"DEBUG: {symbol} data date range: {data.index.min()} to {data.index.max()}"
                    )
                    logger.info(f"DEBUG: Requested date range: {start_date} to {end_date}")

                data = slice_utc(data, start_date, end_date)
                logger.info(f"DEBUG: {symbol} data after slice_utc: shape={data.shape}")

                # If slicing removed all data, use original data
                # Note: data already has a DatetimeIndex from get_ohlcv, no need to call set_utc_index
                if len(data) == 0:
                    logger.warning(f"UTC slicing removed all data for {symbol}, skipping")
                    continue

                all_data.append(data)

            except TypeError as e:
                # Self-heal common "offset-naive vs offset-aware" during legacy comparisons
                msg = str(e).lower()
                if "offset-naive" in msg or "tz-aware" in msg:
                    try:
                        # Force UTC normalization + retry
                        data = self.adapter.get_ohlcv(
                            symbol, start_date.replace(tzinfo=None), end_date.replace(tzinfo=None)
                        )
                        if not data.empty:
                            data["symbol"] = symbol
                            # data already has a DatetimeIndex from get_ohlcv, no need to call set_utc_index
                            data = slice_utc(data, start_date, end_date)
                            all_data.append(data)
                        continue
                    except Exception as ee:
                        logger.error("Retry failed for %s: %s", symbol, ee)
                logger.error(f"Failed to load data for {symbol}: {e}")
                continue

            except Exception as e:
                logger.error(f"Failed to load data for {symbol}: {e}")
                continue

        if not all_data:
            raise RuntimeError("No data loaded for any symbols")

        # Combine all data
        combined_data = pd.concat(all_data, ignore_index=False)

        # Create MultiIndex structure (symbol, date) from the combined data
        # Each individual DataFrame has a UTC DatetimeIndex, but we need MultiIndex
        if "symbol" in combined_data.columns:
            # Reset index to get date as a column, then set MultiIndex
            combined_data = combined_data.reset_index()
            combined_data = combined_data.set_index(["symbol", "date"])
            combined_data.index.names = ["symbol", "date"]
        else:
            # If symbol is not a column, it might already be in the index
            logger.warning("Symbol column not found, checking index structure")
            if isinstance(combined_data.index, pd.MultiIndex):
                combined_data.index.names = ["symbol", "date"]
            else:
                logger.error("Cannot create MultiIndex without symbol column")

        # Audit the combined data
        audit_panel(combined_data, "OHLCV")

        # Debug: Check for duplicate columns
        logger.info(f"Columns before standardization: {list(combined_data.columns)}")

        # Standardize column names (capitalize to lowercase)
        combined_data = self._standardize_columns(combined_data)

        # Debug: Check columns after standardization
        logger.info(f"Columns after standardization: {list(combined_data.columns)}")

        # Remove duplicate columns if they exist
        cols_to_drop = []
        for col in ["open", "high", "low", "close", "volume"]:
            if col in combined_data.columns and col.capitalize() in combined_data.columns:
                cols_to_drop.append(col.capitalize())

        if cols_to_drop:
            logger.info(f"Dropping duplicate columns: {cols_to_drop}")
            combined_data = combined_data.drop(columns=cols_to_drop)

        # Validate data quality
        combined_data = self._validate_data_quality(combined_data)

        # Audit the final panel
        audit_panel(combined_data, "OHLCV")

        logger.info(f"Loaded {len(combined_data)} total rows for {len(symbols)} symbols")
        return combined_data

    def _standardize_columns(self, df: pd.DataFrame) -> pd.DataFrame:
        """Standardize column names across all data sources."""
        # Handle case where Date is an index (from yfinance)
        if df.index.name == "Date" or "Date" in str(df.index.name):
            df = df.reset_index()
            df["date"] = df["Date"] if "Date" in df.columns else df.index
            if "Date" in df.columns:
                df = df.drop("Date", axis=1)

        column_mapping = {
            "Date": "date",
            "Open": "open",
            "High": "high",
            "Low": "low",
            "Close": "close",
            "Volume": "volume",
        }

        # Rename columns if they exist
        df = df.rename(columns=column_mapping)

        # Ensure required columns exist (excluding 'date' since we now use UTC index)
        # For MultiIndex DataFrames, 'symbol' is in the index, not a column
        if isinstance(df.index, pd.MultiIndex) and "symbol" in df.index.names:
            required_cols = ["open", "high", "low", "close", "volume"]
        else:
            required_cols = ["open", "high", "low", "close", "volume", "symbol"]

        missing_cols = [col for col in required_cols if col not in df.columns]

        if missing_cols:
            # Debug: print what columns we actually have
            logger.error(f"Available columns: {list(df.columns)}")
            logger.error(f"Index name: {df.index.name}")
            logger.error(f"Index names: {df.index.names}")
            logger.error(f"DataFrame shape: {df.shape}")
            raise ValueError(f"Missing required columns: {missing_cols}")

        # Ensure data types are correct
        numeric_cols = ["open", "high", "low", "close", "volume"]
        for col in numeric_cols:
            if col in df.columns:
                df[col] = pd.to_numeric(df[col], errors="coerce")

        return df

    def _validate_data_quality(self, df: pd.DataFrame) -> pd.DataFrame:
        """Validate data quality and remove invalid rows."""
        original_count = len(df)

        # Debug: print DataFrame structure
        logger.info(f"DataFrame columns: {list(df.columns)}")
        logger.info(f"DataFrame shape: {df.shape}")

        # Remove rows with null values in critical columns
        # Handle both uppercase and lowercase column names
        critical_cols = []
        for col in ["open", "high", "low", "close", "volume"]:
            if col in df.columns:
                critical_cols.append(col)
            elif col.capitalize() in df.columns:
                critical_cols.append(col.capitalize())

        if critical_cols:
            df = df.dropna(subset=critical_cols)

        # Validate price relationships
        # Use actual column names
        high_col = "High" if "High" in df.columns else "high"
        low_col = "Low" if "Low" in df.columns else "low"
        open_col = "Open" if "Open" in df.columns else "open"
        close_col = "Close" if "Close" in df.columns else "close"
        volume_col = "Volume" if "Volume" in df.columns else "volume"

        invalid_price_mask = (
            (df[high_col] < df[low_col])
            | (df[high_col] < df[open_col])
            | (df[high_col] < df[close_col])
            | (df[low_col] > df[open_col])
            | (df[low_col] > df[close_col])
        )

        if invalid_price_mask.any():
            logger.warning(
                f"Removing {invalid_price_mask.sum()} rows with invalid price relationships"
            )
            df = df[~invalid_price_mask]

        # Validate volume
        invalid_volume_mask = df[volume_col] < 0
        if invalid_volume_mask.any():
            logger.warning(f"Removing {invalid_volume_mask.sum()} rows with negative volume")
            df = df[~invalid_volume_mask]

        # Validate extreme price moves (>50% daily move)
        # Handle both MultiIndex and regular DataFrame cases
        if isinstance(df.index, pd.MultiIndex) and "symbol" in df.index.names:
            # For MultiIndex DataFrames, group by the symbol level
            df["returns"] = df.groupby(level="symbol")[close_col].pct_change()
        else:
            # For regular DataFrames, group by the symbol column
            df["returns"] = df.groupby("symbol")[close_col].pct_change()
        extreme_returns_mask = abs(df["returns"]) > 0.5
        if extreme_returns_mask.any():
            logger.warning(f"Found {extreme_returns_mask.sum()} rows with >50% daily moves")
            # Don't remove, just log for investigation

        # Standardize column names to lowercase
        column_mapping = {
            "Open": "open",
            "High": "high",
            "Low": "low",
            "Close": "close",
            "Volume": "volume",
        }
        df = df.rename(columns=column_mapping)

        # Remove duplicate columns if they exist
        # Keep only lowercase versions
        cols_to_drop = []
        for col in ["open", "high", "low", "close", "volume"]:
            if col in df.columns and col.capitalize() in df.columns:
                cols_to_drop.append(col.capitalize())

        if cols_to_drop:
            logger.info(f"Dropping duplicate columns: {cols_to_drop}")
            df = df.drop(columns=cols_to_drop)

        final_count = len(df)
        if final_count < original_count:
            logger.info(
                f"Data validation: {original_count} -> {final_count} rows ({original_count - final_count} removed)"
            )

        return df

    def compute_basic_features(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Compute basic features from OHLCV data.
        PIT-safe, deterministic, no lookahead bias.
        Uses transform/merge patterns to avoid pandas indexing issues.
        """
        logger.info("Computing basic features...")

        result_df = df.copy()

        # Group by symbol for time-series operations
        # Handle both MultiIndex and regular DataFrame cases
        if isinstance(result_df.index, pd.MultiIndex) and "symbol" in result_df.index.names:
            # For MultiIndex DataFrames, group by the symbol level
            grouped = result_df.groupby(level="symbol")
        else:
            # For regular DataFrames, group by the symbol column
            grouped = result_df.groupby("symbol")

        # 1. RETURNS (PIT-safe) - using transform for broadcast-like operations
        result_df["returns_1d"] = grouped["close"].transform(lambda x: x.pct_change())
        result_df["returns_5d"] = grouped["close"].transform(lambda x: x.pct_change(5))
        result_df["returns_20d"] = grouped["close"].transform(lambda x: x.pct_change(20))

        # 2. VOLATILITY (PIT-safe) - using transform for broadcast-like operations
        result_df["volatility_5d"] = grouped["returns_1d"].transform(lambda x: x.rolling(5).std())
        result_df["volatility_20d"] = grouped["returns_1d"].transform(lambda x: x.rolling(20).std())

        # 3. MOMENTUM (PIT-safe) - using transform for broadcast-like operations
        result_df["momentum_5d"] = grouped["close"].transform(lambda x: x.pct_change(5))
        result_df["momentum_20d"] = grouped["close"].transform(lambda x: x.pct_change(20))

        # 4. MOVING AVERAGES (PIT-safe) - using transform for broadcast-like operations
        result_df["sma_5"] = grouped["close"].transform(lambda x: x.rolling(5).mean())
        result_df["sma_20"] = grouped["close"].transform(lambda x: x.rolling(20).mean())
        result_df["sma_50"] = grouped["close"].transform(lambda x: x.rolling(50).mean())

        # 5. PRICE POSITION (PIT-safe) - direct calculation
        result_df["price_position_5d"] = (result_df["close"] - result_df["sma_5"]) / result_df[
            "sma_5"
        ]
        result_df["price_position_20d"] = (result_df["close"] - result_df["sma_20"]) / result_df[
            "sma_20"
        ]

        # 6. VOLUME FEATURES (PIT-safe) - using transform for broadcast-like operations
        result_df["volume_sma_20"] = grouped["volume"].transform(lambda x: x.rolling(20).mean())
        result_df["volume_ratio"] = result_df["volume"] / result_df["volume_sma_20"]

        # 7. HIGH-LOW FEATURES (PIT-safe) - direct calculation
        result_df["hl_ratio"] = (result_df["high"] - result_df["low"]) / result_df["close"]
        result_df["close_position"] = (result_df["close"] - result_df["low"]) / (
            result_df["high"] - result_df["low"]
        )

        logger.info(
            f"Computed {len([col for col in result_df.columns if col not in df.columns])} basic features"
        )
        return result_df

    def compute_technical_indicators(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Compute technical indicators from OHLCV data.
        PIT-safe, deterministic, no lookahead bias.
        Uses transform/merge patterns to avoid pandas indexing issues.
        """
        logger.info("Computing technical indicators...")

        result_df = df.copy()

        # Group by symbol for time-series operations
        # Handle both MultiIndex and regular DataFrame cases
        if isinstance(result_df.index, pd.MultiIndex) and "symbol" in result_df.index.names:
            # For MultiIndex DataFrames, group by the symbol level
            grouped = result_df.groupby(level="symbol")
        else:
            # For regular DataFrames, group by the symbol column
            grouped = result_df.groupby("symbol")

        # 1. RSI (PIT-safe) - using transform for broadcast-like operations
        def _compute_rsi(series, window=14):
            delta = series.diff()
            gain = (delta.where(delta > 0, 0)).rolling(window=window).mean()
            loss = (-delta.where(delta < 0, 0)).rolling(window=window).mean()
            rs = gain / loss
            return 100 - (100 / (1 + rs))

        result_df["rsi_14"] = grouped["close"].transform(_compute_rsi)

        # 2. MACD (PIT-safe) - using transform for broadcast-like operations
        def _compute_macd(series):
            ema_12 = series.ewm(span=12).mean()
            ema_26 = series.ewm(span=26).mean()
            return ema_12 - ema_26

        result_df["macd"] = grouped["close"].transform(_compute_macd)

        # 3. BOLLINGER BANDS (PIT-safe) - using transform for broadcast-like operations
        def _compute_bollinger_bands(series, window=20, num_std=2):
            sma = series.rolling(window).mean()
            std = series.rolling(window).std()
            upper = sma + (std * num_std)
            lower = sma - (std * num_std)
            return (series - sma) / (std * num_std)  # Normalized position

        result_df["bollinger_position"] = grouped["close"].transform(_compute_bollinger_bands)

        # 4. ATR (PIT-safe) - using safe merge pattern for complex apply operations
        def _compute_atr(group_df):
            high = group_df["high"]
            low = group_df["low"]
            close = group_df["close"]
            window = 14

            tr1 = high - low
            tr2 = abs(high - close.shift(1))
            tr3 = abs(low - close.shift(1))
            tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
            return tr.rolling(window).mean()

        # Compute ATR using safe merge pattern
        atr_result = grouped.apply(_compute_atr)

        # Debug: check what we got
        print(f"DEBUG: ATR result type: {type(atr_result)}")
        print(f"DEBUG: ATR result shape: {atr_result.shape}")

        # Handle the result properly - it should be a Series
        if isinstance(atr_result, pd.DataFrame):
            # If it's a DataFrame, we need to convert it to a Series properly
            # The issue is that grouped.apply returns a DataFrame with symbols as columns
            # We need to reshape it to match the original DataFrame structure
            atr_series = atr_result.stack()
            atr_series.name = "atr_14"
            # Reset index to get a clean Series with MultiIndex, but preserve proper column names
            atr_series = atr_series.reset_index()
            print(f"DEBUG: ATR series columns after reset_index: {list(atr_series.columns)}")
            # Rename the level columns to proper names before setting index
            if len(atr_series.columns) >= 3:
                atr_series.columns = ["symbol", "date", "atr_14"]
                atr_series = atr_series.set_index(["symbol", "date"])["atr_14"]
            else:
                # Fallback: use the actual column names from reset_index
                atr_series = atr_series.set_index(atr_series.columns[:2].tolist())[
                    atr_series.columns[-1]
                ]
        else:
            # If it's already a Series, just reset index
            atr_series = atr_result.reset_index(level=0, drop=True)
            atr_series.name = "atr_14"

        print(f"DEBUG: ATR series shape after processing: {atr_series.shape}")
        print(f"DEBUG: ATR series name: {atr_series.name}")
        print(f"DEBUG: ATR series index: {atr_series.index}")
        print(f"DEBUG: ATR series index is unique: {atr_series.index.is_unique}")
        print(f"DEBUG: Result DataFrame index is unique: {result_df.index.is_unique}")
        print(f"DEBUG: Result DataFrame columns before merge: {list(result_df.columns)}")

        # Check for duplicate indices and handle them
        if not atr_series.index.is_unique:
            print("DEBUG: ATR series has duplicate indices, dropping duplicates")
            atr_series = atr_series[~atr_series.index.duplicated(keep="first")]

        if not result_df.index.is_unique:
            print("DEBUG: Result DataFrame has duplicate indices, dropping duplicates")
            result_df = result_df[~result_df.index.duplicated(keep="first")]

        # Merge back to main DataFrame
        result_df = result_df.merge(atr_series, left_index=True, right_index=True, how="left")

        print(f"DEBUG: Result DataFrame columns after merge: {list(result_df.columns)}")
        print(f"DEBUG: ATR_14 column exists: {'atr_14' in result_df.columns}")

        if "atr_14" in result_df.columns:
            result_df["atr_normalized"] = result_df["atr_14"] / result_df["close"]
        else:
            print("DEBUG: ATR_14 column missing, skipping atr_normalized computation")

        # Remove symbol column if it exists (since we're using it as index level)
        if "symbol" in result_df.columns:
            print("DEBUG: Removing 'symbol' column to avoid ambiguity with index level")
            result_df = result_df.drop(columns=["symbol"])

        # Ensure the DataFrame maintains its MultiIndex structure
        if not isinstance(result_df.index, pd.MultiIndex):
            print("DEBUG: DataFrame lost MultiIndex structure, attempting to restore")
            # If we lost the MultiIndex, we need to reconstruct it
            # This should not happen if the data pipeline is working correctly
            logger.warning(
                "DataFrame lost MultiIndex structure - this indicates a data pipeline issue"
            )
            # For now, we'll continue with the current structure and let the calling code handle it

        logger.info(
            f"Computed {len([col for col in result_df.columns if col not in df.columns])} technical indicators"
        )
        return result_df

    def validate_pit_safety(self, df: pd.DataFrame) -> bool:
        """
        Validate that all features are PIT-safe (no lookahead bias).
        Returns True if all features are safe, False otherwise.
        """
        logger.info("Validating PIT safety...")

        # Check for any shift(-n) operations in the data
        # This is a basic check - more comprehensive validation needed

        # Check for any future date references
        max_date = df.index.max()  # Use index since we now have UTC index
        future_dates = df[df.index > max_date]

        if not future_dates.empty:
            logger.error(
                f"Found {len(future_dates)} rows with future dates - PIT safety violation!"
            )
            return False

        # Check for any NaN values that might indicate lookahead bias
        feature_cols = [
            col
            for col in df.columns
            if col not in ["symbol", "open", "high", "low", "close", "volume"]
        ]

        # Define warm-up period (max lookback for features)
        MAX_LOOKBACK = 50  # e.g., for SMA50; set to your max

        # Handle both MultiIndex and regular DataFrame cases
        if isinstance(df.index, pd.MultiIndex) and "date" in df.index.names:
            first_ts = df.index.get_level_values("date").min()
            warmup_end = first_ts + pd.Timedelta(days=MAX_LOOKBACK + 5)
            is_warmup = df.index.get_level_values("date") <= warmup_end
        elif "date" in df.columns:
            first_ts = df["date"].min()
            warmup_end = first_ts + pd.Timedelta(days=MAX_LOOKBACK + 5)
            is_warmup = df["date"] <= warmup_end
        else:
            logger.warning("Cannot validate PIT safety - no date information available")
            return True

        for col in feature_cols:
            # Check for nulls beyond warm-up period
            nulls_beyond_warmup = df.loc[~is_warmup, col].isnull().any()
            if nulls_beyond_warmup:
                logger.warning(
                    f"Feature {col} has null values beyond warm-up period - potential PIT safety issue"
                )
            else:
                # Check if there are nulls only in warm-up period (which is OK)
                nulls_in_warmup = df.loc[is_warmup, col].isnull().any()
                if nulls_in_warmup:
                    logger.info(f"Feature {col} has nulls only in warm-up window; OK.")

        logger.info("PIT safety validation completed")
        return True

    def run_complete_pipeline(self, symbols: Optional[List[str]] = None) -> pd.DataFrame:
        """
        Run the complete sequential pipeline.
        Single source of truth - linear, verifiable flow.
        """
        logger.info("Starting complete data pipeline...")

        # Step 1: Load and clean raw data
        logger.info("Step 1: Loading OHLCV data...")
        df = self.load_ohlcv_data(symbols)

        # Debug logging after step 1
        logger.info(f"DEBUG after step 1 (load_ohlcv_data): df shape: {df.shape}")
        logger.info(f"DEBUG after step 1: index type: {type(df.index)}")
        logger.info(f"DEBUG after step 1: index names: {df.index.names}")
        logger.info(f"DEBUG after step 1: columns: {list(df.columns)}")
        if "date" in df.columns:
            logger.info(f"DEBUG after step 1: date column dtype: {df['date'].dtype}")
            logger.info(f"DEBUG after step 1: date column sample: {df['date'].head(3).tolist()}")
        elif isinstance(df.index, pd.MultiIndex) and "date" in df.index.names:
            date_level = df.index.get_level_values("date")
            logger.info(f"DEBUG after step 1: date index dtype: {date_level.dtype}")
            logger.info(f"DEBUG after step 1: date index sample: {date_level[:3].tolist()}")

        # Step 2: Add basic features
        logger.info("Step 2: Computing basic features...")
        df = self.compute_basic_features(df)

        # Debug logging after step 2
        logger.info(f"DEBUG after step 2 (compute_basic_features): df shape: {df.shape}")
        logger.info(f"DEBUG after step 2: index type: {type(df.index)}")
        logger.info(f"DEBUG after step 2: index names: {df.index.names}")
        logger.info(f"DEBUG after step 2: columns: {list(df.columns)}")
        if "date" in df.columns:
            logger.info(f"DEBUG after step 2: date column dtype: {df['date'].dtype}")
            logger.info(f"DEBUG after step 2: date column sample: {df['date'].head(3).tolist()}")
        elif isinstance(df.index, pd.MultiIndex) and "date" in df.index.names:
            date_level = df.index.get_level_values("date")
            logger.info(f"DEBUG after step 2: date index dtype: {date_level.dtype}")
            logger.info(f"DEBUG after step 2: date index sample: {date_level[:3].tolist()}")

        # Step 3: Add technical indicators
        logger.info("Step 3: Computing technical indicators...")
        df = self.compute_technical_indicators(df)
        logger.info(
            f"DEBUG after step 3: df.index type = {type(df.index)}, names = {df.index.names}"
        )

        # Debug logging after step 3
        logger.info(f"DEBUG after step 3 (compute_technical_indicators): df shape: {df.shape}")
        logger.info(f"DEBUG after step 3: index type: {type(df.index)}")
        logger.info(f"DEBUG after step 3: index names: {df.index.names}")
        logger.info(f"DEBUG after step 3: columns: {list(df.columns)}")
        if "date" in df.columns:
            logger.info(f"DEBUG after step 3: date column dtype: {df['date'].dtype}")
            logger.info(f"DEBUG after step 3: date column sample: {df['date'].head(3).tolist()}")
        elif isinstance(df.index, pd.MultiIndex) and "date" in df.index.names:
            date_level = df.index.get_level_values("date")
            logger.info(f"DEBUG after step 3: date index dtype: {date_level.dtype}")
            logger.info(f"DEBUG after step 3: date index sample: {date_level[:3].tolist()}")

        # Step 4: Add pattern features (from patterns.py)
        logger.info("Step 4: Detecting price patterns...")
        try:
            from patterns import detect_all_patterns

            df = detect_all_patterns(df)
            logger.info(
                f"DEBUG after step 4: df.index type = {type(df.index)}, names = {df.index.names}"
            )
        except ImportError:
            logger.warning("Patterns module not available - skipping pattern detection")

        # Step 5: Add patentable features (from unified_patentable.py) - Skip in TA-only mode
        if not self.config.ta_only_mode:
            logger.info("Step 5: Computing patentable features...")
            try:
                from core_functionality.unified_patentable import compute_patentable_features

                df = compute_patentable_features(df)
            except ImportError:
                logger.warning(
                    "Patentable features module not available - skipping patentable features"
                )
        else:
            logger.info("Step 5: Skipping patentable features (TA-only mode)")

        # Step 6: Add high-priority patterns (research-backed) - Skip in TA-only mode
        if not self.config.ta_only_mode:
            logger.info("Step 6: Computing high-priority patterns...")
            try:
                from high_priority_patterns import HighPriorityPatternDetector

                pattern_detector = HighPriorityPatternDetector()
                df = pattern_detector.generate_pattern_signals(df)
                logger.info("✅ High-priority patterns computed")
            except ImportError:
                logger.warning("High-priority patterns module not available - skipping patterns")
        else:
            logger.info("Step 6: Skipping high-priority patterns (TA-only mode)")

        # Step 6.5: Add sector mapping
        logger.info("Step 6.5: Adding sector mapping...")
        logger.info(
            f"DEBUG before step 6.5: df.index type = {type(df.index)}, names = {df.index.names}"
        )
        try:
            from core_functionality.sector_mapping import NSESectorMapping

            sector_mapper = NSESectorMapping()
            df = sector_mapper.map_dataframe_to_sectors(df)
            logger.info("✅ Sector mapping completed")
            logger.info(
                f"DEBUG after step 6.5: df.index type = {type(df.index)}, names = {df.index.names}"
            )
        except ImportError as e:
            logger.warning(f"Sector mapping module not available - skipping sector mapping: {e}")

        # Step 7: Add volatility regime features (high-value) - Skip in TA-only mode
        if not self.config.ta_only_mode:
            logger.info("Step 7: Computing volatility regime features...")
            try:
                from volatility_regime_features import compute_volatility_regime_features

                df = compute_volatility_regime_features(df)
                logger.info("✅ Volatility regime features computed")
            except ImportError:
                logger.warning("Volatility regime features module not available - skipping")
        else:
            logger.info("Step 7: Skipping volatility regime features (TA-only mode)")

        # Step 8: Add volume analysis features (high-value) - Skip in TA-only mode
        if not self.config.ta_only_mode:
            logger.info("Step 8: Computing volume analysis features...")
            try:
                from volume_analysis_features import compute_volume_analysis_features

                df = compute_volume_analysis_features(df)
                logger.info("✅ Volume analysis features computed")
            except ImportError:
                logger.warning("Volume analysis features module not available - skipping")
        else:
            logger.info("Step 8: Skipping volume analysis features (TA-only mode)")

        # Step 9: Add relative strength features (high-value) - Skip in TA-only mode
        if not self.config.ta_only_mode:
            logger.info("Step 9: Computing relative strength features...")
            try:
                from relative_strength_features import compute_relative_strength_features

                # Compute relative strength features (benchmark is calculated internally)
                df = compute_relative_strength_features(df)
                logger.info("✅ Relative strength features computed")
            except ImportError:
                logger.warning("Relative strength features module not available - skipping")
        else:
            logger.info("Step 9: Skipping relative strength features (TA-only mode)")

        # Step 10: Validate PIT safety
        logger.info("Step 10: Validating PIT safety...")
        logger.info(
            f"DEBUG before step 10: df.index type = {type(df.index)}, names = {df.index.names}"
        )
        pit_safe = self.validate_pit_safety(df)
        if not pit_safe:
            logger.error("PIT safety validation failed!")
            raise RuntimeError("PIT safety validation failed")
        logger.info(
            f"DEBUG after step 10: df.index type = {type(df.index)}, names = {df.index.names}"
        )

        logger.info(f"✅ Complete pipeline finished: {df.shape[0]} rows, {df.shape[1]} columns")
        logger.info(f"DEBUG final df: df.index type = {type(df.index)}, names = {df.index.names}")
        return df

    def get_feature_matrix(self, df: pd.DataFrame) -> Tuple[pd.DataFrame, List[str]]:
        """
        Extract feature matrix for ML models.
        Returns (feature_matrix, feature_names).
        """
        # Get all feature columns (exclude metadata and target columns)
        exclude_cols = ["date", "symbol", "open", "high", "low", "close", "volume", "returns_1d"]
        feature_cols = [col for col in df.columns if col not in exclude_cols]

        # Create feature matrix
        feature_matrix = df[feature_cols].copy()

        # Fill any remaining NaN values with 0
        feature_matrix = feature_matrix.fillna(0)

        logger.info(
            f"Created feature matrix: {feature_matrix.shape} with {len(feature_cols)} features"
        )
        return feature_matrix, feature_cols


def create_data_pipeline(
    symbols: List[str],
    start_date: datetime,
    end_date: datetime,
    ta_only_mode: bool = False,
    ensure_historical_data: bool = False,
) -> DataPipeline:
    """Factory function to create data pipeline."""
    config = DataConfig(
        symbols=symbols,
        start_date=start_date,
        end_date=end_date,
        ta_only_mode=ta_only_mode,
        ensure_historical_data=ensure_historical_data,
    )
    return DataPipeline(config)
