#!/usr/bin/env python3
"""
Simple Live Signal Generator (TA-Only, No Phase-1.1)
===================================================

Generates live trading signals using basic TA indicators without Phase-1.1 enhancements.
Uses yfinance directly for real-time data.
"""

import sys
from pathlib import Path

sys.path.append(str(Path(__file__).parent.parent))

import logging
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import Dict, Any, List, Tuple
import json
import yfinance as yf

from core_functionality.backtest_config import BacktestConfigManager

# Setup logging
logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


class SimpleLiveSignalGenerator:
    """Simple live signal generator using yfinance directly for NSE stocks."""

    def __init__(self):
        """Initialize simple live signal generator with NSE universe."""
        # Load Phase-1.1+ configuration for surgical fixes
        self.config_manager = BacktestConfigManager()
        self.config = self.config_manager.get_config("phase1_1_plus")
        if not self.config:
            # Fallback to debug_baseline if phase1_1_plus not available
            self.config = self.config_manager.get_config("debug_baseline")
            logger.warning("Phase-1.1+ config not available, using debug_baseline")
        logger.info("SimpleLiveSignalGenerator initialized with Phase-1.1+ surgical fixes")

    def generate_live_signals(
        self,
        symbols: List[str] = None,
        lookback_days: int = 30,
        max_signals: int = 15,
        min_signal_strength: float = 0.3,
    ) -> Dict[str, Any]:
        """
        Generate live trading signals for given symbols.

        Args:
            symbols: List of symbols to generate signals for
            lookback_days: Number of days to look back for data
            max_signals: Maximum number of signals to return
            min_signal_strength: Minimum signal strength threshold

        Returns:
            Dictionary with live signals and metadata
        """
        logger.info("Starting live signal generation...")

        # Default symbols if not provided - use NSE universe
        if symbols is None:
            symbols = self.config.get_symbols()[:50]  # Top 50 NSE symbols
            logger.info(f"Using top 50 NSE symbols from universe: {symbols[:5]}...")

        logger.info(f"Generating signals for {len(symbols)} symbols")

        try:
            # Load market data
            logger.info("Loading market data...")
            market_data = self._load_market_data(symbols, lookback_days)

            if market_data.empty:
                logger.error("No market data available")
                return {"error": "No market data available"}

            logger.info(f"Loaded market data: {market_data.shape}")

            # Generate TA signals
            logger.info("Generating TA signals...")
            signals_df = self._generate_ta_signals(market_data)

            if signals_df.empty:
                logger.error("No signals generated")
                return {"error": "No signals generated"}

            logger.info(f"Generated signals: {signals_df.shape}")

            # Filter and rank signals
            logger.info("Filtering and ranking signals...")
            filtered_signals = self._filter_and_rank_signals(
                signals_df, max_signals, min_signal_strength
            )

            # Prepare results
            results = {
                "timestamp": datetime.now().isoformat(),
                "symbols_analyzed": len(symbols),
                "total_signals": len(signals_df),
                "filtered_signals": len(filtered_signals),
                "signals": filtered_signals,
                "metadata": {
                    "lookback_days": lookback_days,
                    "max_signals": max_signals,
                    "min_signal_strength": min_signal_strength,
                },
            }

            logger.info(f"Live signal generation completed: {len(filtered_signals)} signals")
            return results

        except Exception as e:
            logger.error(f"Live signal generation failed: {e}")
            import traceback

            traceback.print_exc()
            return {"error": str(e)}

    def _load_market_data(self, symbols: List[str], lookback_days: int) -> pd.DataFrame:
        """Load market data using yfinance."""
        try:
            all_data = []

            for symbol in symbols:
                try:
                    logger.info(f"Loading data for {symbol}...")

                    # Download data
                    ticker = yf.Ticker(symbol)
                    data = ticker.history(period=f"{lookback_days}d")

                    if data.empty:
                        logger.warning(f"No data for {symbol}")
                        continue

                    # Reset index and add symbol
                    data = data.reset_index()
                    data["symbol"] = symbol
                    data["date"] = pd.to_datetime(data["Date"], utc=True).dt.tz_localize(None)

                    # Select required columns
                    data = data[["symbol", "date", "Open", "High", "Low", "Close", "Volume"]]
                    data.columns = ["symbol", "date", "open", "high", "low", "close", "volume"]

                    all_data.append(data)

                except Exception as e:
                    logger.warning(f"Failed to load data for {symbol}: {e}")
                    continue

            if not all_data:
                return pd.DataFrame()

            # Combine all data
            combined_data = pd.concat(all_data, ignore_index=True)
            combined_data["date"] = pd.to_datetime(combined_data["date"])

            return combined_data

        except Exception as e:
            logger.error(f"Failed to load market data: {e}")
            return pd.DataFrame()

    def _generate_ta_signals(self, market_data: pd.DataFrame) -> pd.DataFrame:
        """Generate TA signals from market data."""
        try:
            signals_data = []

            for symbol in market_data["symbol"].unique():
                symbol_data = market_data[market_data["symbol"] == symbol].copy()
                symbol_data = symbol_data.sort_values("date")

                # Calculate basic TA indicators
                symbol_data = self._calculate_ta_indicators(symbol_data)

                # Calculate signals
                symbol_data = self._calculate_signals(symbol_data)

                # Get latest signal
                latest_signal = symbol_data.iloc[-1].copy()
                signals_data.append(latest_signal)

            signals_df = pd.DataFrame(signals_data)
            return signals_df

        except Exception as e:
            logger.error(f"Failed to generate TA signals: {e}")
            return pd.DataFrame()

    def _calculate_ta_indicators(self, df: pd.DataFrame) -> pd.DataFrame:
        """Calculate basic TA indicators."""
        try:
            # RSI
            df["rsi"] = self._calculate_rsi(df["close"], 14)

            # Moving averages
            df["sma_5"] = df["close"].rolling(window=5).mean()
            df["sma_20"] = df["close"].rolling(window=20).mean()

            # MACD
            ema_12 = df["close"].ewm(span=12).mean()
            ema_26 = df["close"].ewm(span=26).mean()
            df["macd"] = ema_12 - ema_26

            # Bollinger Bands
            df["bb_middle"] = df["close"].rolling(window=20).mean()
            bb_std = df["close"].rolling(window=20).std()
            df["bb_upper"] = df["bb_middle"] + (bb_std * 2)
            df["bb_lower"] = df["bb_middle"] - (bb_std * 2)
            df["bb_position"] = (df["close"] - df["bb_lower"]) / (df["bb_upper"] - df["bb_lower"])

            # Volume ratio
            df["volume_sma"] = df["volume"].rolling(window=20).mean()
            df["volume_ratio"] = df["volume"] / df["volume_sma"]

            # Price changes
            df["price_change_1d"] = df["close"].pct_change()
            df["price_change_5d"] = df["close"].pct_change(periods=5)

            return df

        except Exception as e:
            logger.error(f"Failed to calculate TA indicators: {e}")
            return df

    def _calculate_rsi(self, prices: pd.Series, window: int = 14) -> pd.Series:
        """Calculate RSI indicator."""
        try:
            delta = prices.diff()
            gain = (delta.where(delta > 0, 0)).rolling(window=window).mean()
            loss = (-delta.where(delta < 0, 0)).rolling(window=window).mean()
            rs = gain / loss
            rsi = 100 - (100 / (1 + rs))
            return rsi
        except:
            return pd.Series([50] * len(prices), index=prices.index)

    def _calculate_signals(self, df: pd.DataFrame) -> pd.DataFrame:
        """Calculate trading signals."""
        try:
            # RSI signals
            df["rsi_signal"] = 0
            df.loc[df["rsi"] < 30, "rsi_signal"] = 1  # Oversold
            df.loc[df["rsi"] > 70, "rsi_signal"] = -1  # Overbought

            # MACD signals
            df["macd_signal"] = 0
            df.loc[df["macd"] > 0, "macd_signal"] = 1  # Bullish
            df.loc[df["macd"] < 0, "macd_signal"] = -1  # Bearish

            # Moving average signals
            df["ma_signal"] = 0
            df.loc[df["sma_5"] > df["sma_20"], "ma_signal"] = 1  # Short-term bullish
            df.loc[df["sma_5"] < df["sma_20"], "ma_signal"] = -1  # Short-term bearish

            # Volume signals
            df["volume_signal"] = 0
            df.loc[df["volume_ratio"] > 1.5, "volume_signal"] = 1  # High volume
            df.loc[df["volume_ratio"] < 0.5, "volume_signal"] = -1  # Low volume

            # Bollinger Bands signals
            df["bb_signal"] = 0
            df.loc[df["bb_position"] < 0.2, "bb_signal"] = 1  # Near lower band
            df.loc[df["bb_position"] > 0.8, "bb_signal"] = -1  # Near upper band

            # Calculate composite signal
            signal_columns = [
                "rsi_signal",
                "macd_signal",
                "ma_signal",
                "volume_signal",
                "bb_signal",
            ]
            df["composite_signal"] = 0.0

            for col in signal_columns:
                if col in df.columns:
                    df["composite_signal"] += df[col].fillna(0)

            # Normalize to [-1, 1] range
            df["composite_signal"] = df["composite_signal"] / len(signal_columns)

            # Calculate signal strength (absolute value)
            df["signal_strength"] = df["composite_signal"].abs()

            return df

        except Exception as e:
            logger.error(f"Failed to calculate signals: {e}")
            return df

    def _filter_and_rank_signals(
        self, signals_df: pd.DataFrame, max_signals: int, min_signal_strength: float
    ) -> List[Dict[str, Any]]:
        """Filter and rank signals by strength."""
        try:
            # Filter by minimum signal strength
            filtered_df = signals_df[signals_df["signal_strength"] >= min_signal_strength].copy()

            if filtered_df.empty:
                logger.warning("No signals meet minimum strength threshold")
                return []

            # Sort by signal strength (descending)
            filtered_df = filtered_df.sort_values("signal_strength", ascending=False)

            # Take top signals
            top_signals = filtered_df.head(max_signals)

            # Convert to list of dictionaries
            signals_list = []

            for _, row in top_signals.iterrows():
                signal_data = {
                    "symbol": row["symbol"],
                    "signal": row["composite_signal"],
                    "signal_strength": row["signal_strength"],
                    "current_price": row["close"],
                    "price_change_1d": row.get("price_change_1d", 0),
                    "price_change_5d": row.get("price_change_5d", 0),
                    "rsi": row.get("rsi", 50),
                    "macd": row.get("macd", 0),
                    "volume_ratio": row.get("volume_ratio", 1),
                    "timestamp": row.get("date", datetime.now()).strftime("%Y-%m-%d %H:%M:%S"),
                    "recommendation": self._get_recommendation(row["composite_signal"]),
                }
                signals_list.append(signal_data)

            return signals_list

        except Exception as e:
            logger.error(f"Failed to filter and rank signals: {e}")
            return []

    def _get_recommendation(self, signal: float) -> str:
        """Get trading recommendation based on signal strength."""
        if signal > 0.5:
            return "STRONG_BUY"
        elif signal > 0.2:
            return "BUY"
        elif signal > -0.2:
            return "HOLD"
        elif signal > -0.5:
            return "SELL"
        else:
            return "STRONG_SELL"

    def save_signals(self, signals_data: Dict[str, Any], output_file: str = None) -> str:
        """Save signals to JSON file."""
        if output_file is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            output_file = f"live_signals_{timestamp}.json"

        with open(output_file, "w") as f:
            json.dump(signals_data, f, indent=2, default=str)

        logger.info(f"Signals saved to: {output_file}")
        return output_file


def main():
    """Main function for live signal generation."""
    import argparse

    parser = argparse.ArgumentParser(description="Generate live trading signals")

    # Optional arguments
    parser.add_argument("--symbols", nargs="+", help="Symbols to analyze")
    parser.add_argument("--lookback-days", type=int, default=30, help="Lookback days for data")
    parser.add_argument("--max-signals", type=int, default=10, help="Maximum signals to return")
    parser.add_argument("--min-strength", type=float, default=0.6, help="Minimum signal strength")
    parser.add_argument("--output", help="Output file path")

    args = parser.parse_args()

    try:
        # Initialize signal generator
        generator = SimpleLiveSignalGenerator()

        # Generate signals
        results = generator.generate_live_signals(
            symbols=args.symbols,
            lookback_days=args.lookback_days,
            max_signals=args.max_signals,
            min_signal_strength=args.min_strength,
        )

        if "error" in results:
            logger.error(f"Signal generation failed: {results['error']}")
            return 1

        # Print results
        print("=" * 80)
        print("LIVE TRADING SIGNALS")
        print("=" * 80)
        print(f"Timestamp: {results['timestamp']}")
        print(f"Symbols Analyzed: {results['symbols_analyzed']}")
        print(f"Total Signals: {results['total_signals']}")
        print(f"Filtered Signals: {results['filtered_signals']}")
        print("")

        if results["signals"]:
            print("TOP SIGNALS:")
            print("-" * 80)
            for i, signal in enumerate(results["signals"], 1):
                print(
                    f"{i:2d}. {signal['symbol']:12s} | "
                    f"Signal: {signal['signal']:6.3f} | "
                    f"Strength: {signal['signal_strength']:5.3f} | "
                    f"Price: {signal['current_price']:8.2f} | "
                    f"Rec: {signal['recommendation']:12s}"
                )
        else:
            print("No signals generated")

        print("=" * 80)

        # Save results
        output_file = generator.save_signals(results, args.output)
        print(f"Results saved to: {output_file}")

        return 0

    except Exception as e:
        logger.error(f"Live signal generation failed: {e}")
        import traceback

        traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main())
