"""
Exit management system for enhanced Phase-1.1 trading.
Implements ATR trailing stops and time stops for position management.
"""

import pandas as pd
import numpy as np
import logging
from typing import Dict, List, Tuple, Optional
from datetime import datetime, timedelta

logger = logging.getLogger(__name__)


class ExitManager:
    """Manages exit signals using ATR trailing stops and time stops."""

    def __init__(
        self,
        atr_init_multiplier: float = 1.25,
        atr_trail_multiplier: float = 2.5,
        time_stop_days: int = 10,
        min_progress_threshold: float = 0.01,  # 1% minimum progress for time stop reset
    ):
        """
        Initialize exit manager.

        Args:
            atr_init_multiplier: Initial stop loss as multiple of ATR
            atr_trail_multiplier: Trailing stop as multiple of ATR
            time_stop_days: Maximum days to hold position without progress
            min_progress_threshold: Minimum progress to reset time stop
        """
        self.atr_init_multiplier = atr_init_multiplier
        self.atr_trail_multiplier = atr_trail_multiplier
        self.time_stop_days = time_stop_days
        self.min_progress_threshold = min_progress_threshold

        logger.info(
            f"ExitManager initialized: ATR init={atr_init_multiplier}, trail={atr_trail_multiplier}, time_stop={time_stop_days}d"
        )

    def calculate_atr_stops(
        self, df: pd.DataFrame, entry_price: float, entry_date: datetime, atr_period: int = 14
    ) -> pd.Series:
        """
        Calculate ATR-based stop levels for a position.

        Args:
            df: DataFrame with OHLCV data
            entry_price: Entry price for the position
            entry_date: Entry date for the position
            atr_period: Period for ATR calculation

        Returns:
            Series with stop levels
        """
        try:
            # Calculate ATR
            high = df["high"]
            low = df["low"]
            close = df["close"]

            tr1 = high - low
            tr2 = abs(high - close.shift(1))
            tr3 = abs(low - close.shift(1))

            tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
            atr = tr.rolling(atr_period).mean()

            # Calculate initial stop
            initial_stop = entry_price - (self.atr_init_multiplier * atr.iloc[-1])

            # Calculate trailing stop
            trailing_stop = close - (self.atr_trail_multiplier * atr)

            # Use the higher of initial stop and trailing stop
            stop_levels = pd.Series(index=df.index, dtype=float)
            stop_levels.iloc[0] = initial_stop

            for i in range(1, len(df)):
                current_trail = trailing_stop.iloc[i]
                previous_stop = stop_levels.iloc[i - 1]

                # Trail up only (for long positions)
                stop_levels.iloc[i] = max(previous_stop, current_trail)

            return stop_levels

        except Exception as e:
            logger.error(f"Failed to calculate ATR stops: {e}")
            return pd.Series(index=df.index, dtype=float)

    def calculate_time_stops(
        self, df: pd.DataFrame, entry_date: datetime, entry_price: float
    ) -> pd.Series:
        """
        Calculate time-based stop signals.

        Args:
            df: DataFrame with OHLCV data
            entry_date: Entry date for the position
            entry_price: Entry price for the position

        Returns:
            Series with time stop signals (True = exit)
        """
        try:
            time_stops = pd.Series(False, index=df.index)

            # Find entry index
            entry_idx = None
            for i, date in enumerate(df.index):
                if isinstance(df.index, pd.MultiIndex):
                    if date[1] >= entry_date:  # date is (symbol, date) tuple
                        entry_idx = i
                        break
                else:
                    if date >= entry_date:
                        entry_idx = i
                        break

            if entry_idx is None:
                logger.warning("Entry date not found in DataFrame")
                return time_stops

            # Track progress and time
            max_price = entry_price
            days_held = 0

            for i in range(entry_idx, len(df)):
                current_price = df["close"].iloc[i]

                # Update max price
                if current_price > max_price:
                    max_price = current_price
                    days_held = 0  # Reset counter on new high
                else:
                    days_held += 1

                # Check for progress
                progress = (max_price - entry_price) / entry_price

                # Time stop trigger
                if days_held >= self.time_stop_days and progress < self.min_progress_threshold:
                    time_stops.iloc[i] = True
                    logger.info(f"Time stop triggered: {days_held} days, progress: {progress:.3f}")

            return time_stops

        except Exception as e:
            logger.error(f"Failed to calculate time stops: {e}")
            return pd.Series(False, index=df.index)

    def generate_exit_signals(
        self, df: pd.DataFrame, entry_signals: pd.Series, atr_period: int = 14
    ) -> Dict[str, pd.Series]:
        """
        Generate comprehensive exit signals for all positions.

        Args:
            df: DataFrame with OHLCV data
            entry_signals: Series indicating entry signals
            atr_period: Period for ATR calculation

        Returns:
            Dictionary with exit signal types
        """
        logger.info("Generating exit signals...")

        # Initialize exit signals
        atr_exits = pd.Series(False, index=df.index)
        time_exits = pd.Series(False, index=df.index)
        combined_exits = pd.Series(False, index=df.index)

        try:
            # Find all entry points
            entry_points = entry_signals[entry_signals].index

            for entry_point in entry_points:
                try:
                    # Extract data from entry point onwards
                    if isinstance(df.index, pd.MultiIndex):
                        symbol, entry_date = entry_point
                        # Get data for this symbol from entry date onwards
                        symbol_data = df.xs(symbol, level=0)
                        symbol_data = symbol_data[symbol_data.index >= entry_date]
                    else:
                        entry_date = entry_point
                        symbol_data = df[df.index >= entry_date]

                    if len(symbol_data) < 2:  # Need at least 2 days for stops
                        continue

                    entry_price = symbol_data["close"].iloc[0]

                    # Calculate ATR stops
                    atr_stops = self.calculate_atr_stops(
                        symbol_data, entry_price, entry_date, atr_period
                    )

                    # Calculate time stops
                    time_stops = self.calculate_time_stops(symbol_data, entry_date, entry_price)

                    # Check for stop hits
                    for i in range(1, len(symbol_data)):
                        current_price = symbol_data["close"].iloc[i]
                        current_stop = atr_stops.iloc[i]

                        # ATR stop hit
                        if current_price <= current_stop:
                            if isinstance(df.index, pd.MultiIndex):
                                atr_exits.loc[(symbol, symbol_data.index[i])] = True
                            else:
                                atr_exits.loc[symbol_data.index[i]] = True
                            break

                        # Time stop hit
                        if time_stops.iloc[i]:
                            if isinstance(df.index, pd.MultiIndex):
                                time_exits.loc[(symbol, symbol_data.index[i])] = True
                            else:
                                time_exits.loc[symbol_data.index[i]] = True
                            break

                except Exception as e:
                    logger.warning(f"Failed to process entry point {entry_point}: {e}")
                    continue

            # Combine exit signals
            combined_exits = atr_exits | time_exits

            logger.info(
                f"Exit signals generated: ATR={atr_exits.sum()}, Time={time_exits.sum()}, Combined={combined_exits.sum()}"
            )

            return {
                "atr_exits": atr_exits,
                "time_exits": time_exits,
                "combined_exits": combined_exits,
            }

        except Exception as e:
            logger.error(f"Failed to generate exit signals: {e}")
            return {
                "atr_exits": atr_exits,
                "time_exits": time_exits,
                "combined_exits": combined_exits,
            }

    def calculate_position_sizing(
        self,
        ensemble_scores: pd.Series,
        base_weight: float = 0.05,
        slope: float = 0.10,
        min_weight: float = 0.00,
        max_weight: float = 0.10,
    ) -> pd.Series:
        """
        Calculate position sizes based on ensemble scores.

        Args:
            ensemble_scores: Series with ensemble scores (0-1)
            base_weight: Base weight for minimum score
            slope: Slope for score-to-weight mapping
            min_weight: Minimum position weight
            max_weight: Maximum position weight

        Returns:
            Series with position weights
        """
        try:
            # Map scores to weights: w = base_weight + slope * (score - 0.6)
            # Only apply sizing for scores >= 0.6 (signal threshold)
            weights = pd.Series(0.0, index=ensemble_scores.index)

            signal_mask = ensemble_scores >= 0.6
            if signal_mask.any():
                signal_scores = ensemble_scores[signal_mask]
                signal_weights = base_weight + slope * (signal_scores - 0.6)

                # Clip to min/max bounds
                signal_weights = signal_weights.clip(min_weight, max_weight)

                weights[signal_mask] = signal_weights

            logger.info(
                f"Position sizing calculated: {weights.sum():.3f} total weight, {signal_mask.sum()} positions"
            )

            return weights

        except Exception as e:
            logger.error(f"Failed to calculate position sizing: {e}")
            return pd.Series(0.0, index=ensemble_scores.index)

    def apply_sector_caps(
        self,
        weights: pd.Series,
        sector_mapping: Dict[str, str],
        sector_cap: float = 0.30,
        max_per_sector: int = 2,
    ) -> pd.Series:
        """
        Apply sector caps to position weights.

        Args:
            weights: Series with position weights
            sector_mapping: Dictionary mapping symbols to sectors
            sector_cap: Maximum weight per sector
            max_per_sector: Maximum positions per sector

        Returns:
            Series with capped weights
        """
        try:
            capped_weights = weights.copy()

            # Group by sector
            sector_groups = {}
            for symbol in weights.index:
                if isinstance(symbol, tuple):
                    symbol_name = symbol[0] if isinstance(symbol, tuple) else symbol
                else:
                    symbol_name = symbol

                sector = sector_mapping.get(symbol_name, "Others")
                if sector not in sector_groups:
                    sector_groups[sector] = []
                sector_groups[sector].append(symbol)

            # Apply caps per sector
            for sector, symbols in sector_groups.items():
                sector_weights = weights[symbols]

                # Sort by weight and keep top N
                top_symbols = sector_weights.nlargest(max_per_sector).index
                capped_weights[symbols] = 0.0
                capped_weights[top_symbols] = sector_weights[top_symbols]

                # Apply sector weight cap
                sector_total = capped_weights[top_symbols].sum()
                if sector_total > sector_cap:
                    scale_factor = sector_cap / sector_total
                    capped_weights[top_symbols] *= scale_factor

            logger.info(f"Sector caps applied: {capped_weights.sum():.3f} total weight")

            return capped_weights

        except Exception as e:
            logger.error(f"Failed to apply sector caps: {e}")
            return weights


def integrate_exit_management(
    df: pd.DataFrame,
    entry_signals: pd.Series,
    ensemble_scores: pd.Series,
    sector_mapping: Dict[str, str] = None,
    config: Dict = None,
) -> Dict[str, pd.Series]:
    """
    Integrate exit management with enhanced Phase-1.1 system.

    Args:
        df: DataFrame with OHLCV data
        entry_signals: Series with entry signals
        ensemble_scores: Series with ensemble scores
        sector_mapping: Dictionary mapping symbols to sectors
        config: Configuration dictionary

    Returns:
        Dictionary with exit signals and position weights
    """
    logger.info("Integrating exit management with Phase-1.1 system...")

    # Default configuration
    if config is None:
        config = {}

    exit_config = config.get("exits", {})
    portfolio_config = config.get("portfolio", {})

    # Initialize exit manager
    exit_manager = ExitManager(
        atr_init_multiplier=exit_config.get("atr_init", 1.25),
        atr_trail_multiplier=exit_config.get("atr_trail", 2.5),
        time_stop_days=exit_config.get("time_stop_days", 10),
    )

    # Generate exit signals
    exit_signals = exit_manager.generate_exit_signals(df, entry_signals)

    # Calculate position sizing
    sizing_config = portfolio_config.get("score_sizing", {})
    if sizing_config.get("enabled", True):
        position_weights = exit_manager.calculate_position_sizing(
            ensemble_scores,
            base_weight=sizing_config.get("base_weight", 0.05),
            slope=sizing_config.get("slope", 0.10),
            min_weight=sizing_config.get("min_weight", 0.00),
            max_weight=sizing_config.get("max_weight", 0.10),
        )
    else:
        position_weights = pd.Series(0.0, index=ensemble_scores.index)

    # Apply sector caps
    if sector_mapping:
        position_weights = exit_manager.apply_sector_caps(
            position_weights,
            sector_mapping,
            sector_cap=portfolio_config.get("sector_cap", 0.30),
            max_per_sector=portfolio_config.get("max_per_sector", 2),
        )

    # Combine results
    results = {
        "atr_exits": exit_signals["atr_exits"],
        "time_exits": exit_signals["time_exits"],
        "combined_exits": exit_signals["combined_exits"],
        "position_weights": position_weights,
        "final_signals": entry_signals & ~exit_signals["combined_exits"],
    }

    logger.info("Exit management integration completed")

    return results
