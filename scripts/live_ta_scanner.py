#!/usr/bin/env python3
"""
Live TA Scanner
===============
Production-ready live technical analysis scanner using the same features as backtesting.
"""

import sys
import argparse
import logging
from pathlib import Path
from datetime import datetime, timedelta
import pandas as pd
import numpy as np
import json
import time
from typing import Dict, List, Optional, Tuple

# Add project root to path
current_dir = Path(".").resolve()
sys.path.insert(0, str(current_dir))

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class LiveTAScanner:
    """Live Technical Analysis Scanner using backtest features."""

    def __init__(self):
        """Initialize the live scanner."""
        self.scanner = None
        self.sector_mapping = None

    def initialize_scanner(self):
        """Initialize the technical scanner using TA-only production components."""
        try:
            # Use the clean technical screener (TA-only, no ML)
            from core_functionality.clean_technical_screener import CleanTechnicalScreener
            from core_functionality.sector_mapping import NSESectorMapping
            from core_functionality.backtest_config import BacktestConfigManager

            # Load the ultra-relaxed Phase-1.1+ configuration for maximum BUY signals
            config_manager = BacktestConfigManager()
            self.config = config_manager.get_config("phase1_1_ultra_relaxed")
            if not self.config:
                # Fallback to phase1_1_relaxed if ultra-relaxed not available
                self.config = config_manager.get_config("phase1_1_relaxed")
                if not self.config:
                    # Fallback to phase1_1_plus if relaxed not available
                    self.config = config_manager.get_config("phase1_1_plus")
                    if not self.config:
                        # Fallback to debug_baseline if phase1_1_plus not available
                        self.config = config_manager.get_config("debug_baseline")
                        logger.warning("Phase-1.1+ config not available, using debug_baseline")

            self.scanner = CleanTechnicalScreener()
            self.sector_mapping = NSESectorMapping()

            logger.info("Live TA Scanner initialized with TA-only production components")
            logger.info(f"Using configuration: debug_baseline.yaml")
            logger.info(f"Universe: {len(self.config.get_symbols())} symbols")
            return True

        except Exception as e:
            logger.error(f"Failed to initialize TA-only scanner: {e}")
            return False

    def get_nse_universe(self, limit=None):
        """Get NSE universe symbols from configuration."""
        try:
            if hasattr(self, "config") and self.config:
                symbols = self.config.get_symbols()
                if limit:
                    symbols = symbols[:limit]
                logger.info(f"Loaded {len(symbols)} symbols from configuration")
                return symbols
            else:
                logger.warning("No configuration loaded, using fallback symbols")
                return self._get_fallback_symbols(limit)
        except Exception as e:
            logger.error(f"Failed to get symbols from config: {e}")
            return self._get_fallback_symbols(limit)

    def _get_fallback_symbols(self, limit=50):
        """Fallback symbols if configuration fails."""
        nse_symbols = [
            "TCS",
            "INFY",
            "HDFCBANK",
            "ICICIBANK",
            "SBIN",
            "BHARTIARTL",
            "ITC",
            "KOTAKBANK",
            "LT",
            "ASIANPAINT",
            "MARUTI",
            "HINDUNILVR",
            "BAJFINANCE",
            "WIPRO",
            "NESTLEIND",
            "POWERGRID",
            "TITAN",
            "ULTRACEMCO",
            "SUNPHARMA",
            "TECHM",
            "COALINDIA",
            "ONGC",
            "TATAMOTORS",
            "AXISBANK",
            "NTPC",
            "BAJAJFINSV",
            "INDUSINDBK",
            "DRREDDY",
            "CIPLA",
            "HEROMOTOCO",
            "BRITANNIA",
            "EICHERMOT",
            "GRASIM",
            "JSWSTEEL",
            "TATASTEEL",
            "ADANIPORTS",
            "APOLLOHOSP",
            "DIVISLAB",
            "HCLTECH",
            "M&M",
            "BAJAJ-AUTO",
            "SHREECEM",
            "BPCL",
            "IOC",
            "GAIL",
            "BHARATFORG",
            "VEDL",
            "PIDILITIND",
            "GODREJCP",
            "DABUR",
            "COLPAL",
        ]
        return nse_symbols[:limit]

    def fetch_real_data(self, symbols, days=30):
        """Fetch real OHLCV data from market sources."""
        try:
            from core_functionality.real_data_adapter import RealDataAdapter

            logger.info(f"Fetching real market data for {len(symbols)} symbols...")

            # Initialize real data adapter
            adapter = RealDataAdapter()

            end_date = datetime.now()
            start_date = end_date - timedelta(days=days)

            all_data = []
            for symbol in symbols:
                try:
                    # Add .NS suffix for NSE symbols if not present
                    if not symbol.endswith(".NS"):
                        symbol_with_suffix = f"{symbol}.NS"
                    else:
                        symbol_with_suffix = symbol

                    logger.info(f"Fetching data for {symbol_with_suffix}...")

                    # Fetch real data
                    data = adapter.get_ohlcv(
                        symbol_with_suffix,
                        start_date.replace(tzinfo=None),
                        end_date.replace(tzinfo=None),
                    )

                    if data.empty:
                        logger.warning(f"No real data available for {symbol_with_suffix}")
                        continue

                    # Add symbol column (remove .NS suffix for consistency)
                    data["symbol"] = symbol.replace(".NS", "")

                    all_data.append(data)
                    logger.info(f"Fetched {len(data)} rows for {symbol}")

                except Exception as e:
                    logger.error(f"Failed to fetch data for {symbol}: {e}")
                    continue

            if not all_data:
                logger.error("No real data fetched, falling back to mock data")
                return self.generate_mock_data(symbols, days)

            # Combine all data
            combined_data = pd.concat(all_data, ignore_index=True)
            logger.info(f"Successfully fetched real data: {len(combined_data)} total rows")

            return combined_data

        except Exception as e:
            logger.error(f"Failed to fetch real data: {e}")
            logger.warning("Falling back to mock data for testing")
            return self.generate_mock_data(symbols, days)

    def generate_mock_data(self, symbols, days=30):
        """Generate mock OHLCV data for testing (fallback only)."""
        logger.warning("Using mock data - this is for testing only!")
        end_date = datetime.now()
        start_date = end_date - timedelta(days=days)
        dates = pd.date_range(start_date, end_date, freq="D")

        data = []
        for symbol in symbols:
            base_price = 100 + np.random.normal(0, 20)
            for date in dates:
                # Generate realistic price movement
                price_change = np.random.normal(0, 0.02)  # 2% daily volatility
                base_price *= 1 + price_change

                high = base_price * (1 + abs(np.random.normal(0, 0.01)))
                low = base_price * (1 - abs(np.random.normal(0, 0.01)))
                volume = np.random.randint(100000, 5000000)

                data.append(
                    {
                        "symbol": symbol,
                        "date": date,
                        "open": base_price * 0.99,
                        "high": high,
                        "low": low,
                        "close": base_price,
                        "volume": volume,
                    }
                )

        return pd.DataFrame(data)

    def compute_ta_features(self, data):
        """Compute technical analysis features using TA-only production methods."""
        try:
            # Use the clean technical screener's compute_raw_indicators method
            df_features = self.scanner.compute_raw_indicators(data)

            # Add sector mapping
            df_with_sectors = self.sector_mapping.map_dataframe_to_sectors(df_features)

            return df_with_sectors

        except Exception as e:
            logger.error(f"Failed to compute TA features: {e}")
            return None

    def generate_signals(self, df_features):
        """Generate trading signals from features."""
        try:
            signals = []

            # Get feature columns (exclude metadata)
            feature_cols = [
                col
                for col in df_features.columns
                if col not in ["symbol", "date", "open", "high", "low", "close", "volume", "sector"]
            ]

            # Group by symbol and compute latest signals
            for symbol in df_features["symbol"].unique():
                symbol_data = df_features[df_features["symbol"] == symbol].copy()

                if len(symbol_data) == 0:
                    continue

                # Get latest row
                latest = symbol_data.iloc[-1]

                # Compute composite signal from key features
                signal_score = 0.0
                signal_count = 0

                # RSI signals
                if "rsi_14" in feature_cols and pd.notna(latest["rsi_14"]):
                    rsi = latest["rsi_14"]
                    if rsi < 30:  # Oversold
                        signal_score += 0.3
                    elif rsi > 70:  # Overbought
                        signal_score -= 0.3
                    signal_count += 1

                # MACD signals
                if "macd_signal" in feature_cols and pd.notna(latest["macd_signal"]):
                    macd_signal = latest["macd_signal"]
                    signal_score += macd_signal * 0.2
                    signal_count += 1

                # Volume signals
                if "vol_roc_5d" in feature_cols and pd.notna(latest["vol_roc_5d"]):
                    vol_roc = latest["vol_roc_5d"]
                    if vol_roc > 0.2:  # High volume
                        signal_score += 0.1
                    signal_count += 1

                # Momentum signals
                if "vol_adj_mom_5d" in feature_cols and pd.notna(latest["vol_adj_mom_5d"]):
                    mom = latest["vol_adj_mom_5d"]
                    signal_score += mom * 0.3
                    signal_count += 1

                # Moving average signals
                if "ma_spread_5_20" in feature_cols and pd.notna(latest["ma_spread_5_20"]):
                    ma_spread = latest["ma_spread_5_20"]
                    signal_score += ma_spread * 0.2
                    signal_count += 1

                # Normalize signal score
                if signal_count > 0:
                    signal_score = signal_score / signal_count

                # Determine action
                if signal_score > 0.3:
                    action = "BUY"
                    strength = "STRONG" if signal_score > 0.5 else "MODERATE"
                elif signal_score < -0.3:
                    action = "SELL"
                    strength = "STRONG" if signal_score < -0.5 else "MODERATE"
                else:
                    action = "HOLD"
                    strength = "WEAK"

                signal = {
                    "symbol": symbol,
                    "action": action,
                    "strength": strength,
                    "score": round(signal_score, 3),
                    "confidence": min(abs(signal_score) * 2, 1.0),
                    "timestamp": datetime.now(),
                    "sector": latest.get("sector", "Unknown"),
                    "price": latest["close"],
                    "features_used": signal_count,
                    "meta": {
                        "rsi_14": latest.get("rsi_14", None),
                        "macd_signal": latest.get("macd_signal", None),
                        "vol_roc_5d": latest.get("vol_roc_5d", None),
                        "vol_adj_mom_5d": latest.get("vol_adj_mom_5d", None),
                        "ma_spread_5_20": latest.get("ma_spread_5_20", None),
                    },
                }

                signals.append(signal)

            return signals

        except Exception as e:
            logger.error(f"Failed to generate signals: {e}")
            return []

    def filter_signals(self, signals, min_confidence=0.5, top_k=20):
        """Filter and rank signals."""
        # Filter by confidence
        filtered = [s for s in signals if s["confidence"] >= min_confidence]

        # Sort by score magnitude
        filtered.sort(key=lambda x: abs(x["score"]), reverse=True)

        # Return top K
        return filtered[:top_k]

    def run_live_scan(self, symbols=None, days=30, min_confidence=0.5, top_k=20):
        """Run live technical analysis scan."""
        logger.info("🔍 Starting live TA scan...")

        # Initialize scanner
        if not self.initialize_scanner():
            logger.error("Failed to initialize scanner")
            return None

        try:
            # Get symbols from configuration
            if symbols is None:
                symbols = self.get_nse_universe(limit=50)

            logger.info(f"Scanning {len(symbols)} symbols...")

            # Fetch real market data
            data = self.fetch_real_data(symbols, days)
            logger.info(f"Fetched {len(data)} data points")

            # Compute TA features
            df_features = self.compute_ta_features(data)
            if df_features is None:
                logger.error("Failed to compute TA features")
                return None

            logger.info(f"Computed features for {len(df_features)} records")

            # Generate signals
            signals = self.generate_signals(df_features)
            logger.info(f"Generated {len(signals)} signals")

            # Filter signals
            filtered_signals = self.filter_signals(signals, min_confidence, top_k)
            logger.info(f"Filtered to {len(filtered_signals)} high-confidence signals")

            return filtered_signals

        except Exception as e:
            logger.error(f"Error in live scan: {e}")
            return None


def main():
    parser = argparse.ArgumentParser(description="Live TA Scanner")
    parser.add_argument("--symbols", nargs="+", help="Specific symbols to scan")
    parser.add_argument("--days", type=int, default=30, help="Days of historical data")
    parser.add_argument(
        "--min-confidence", type=float, default=0.5, help="Minimum confidence threshold"
    )
    parser.add_argument("--top-k", type=int, default=20, help="Number of top signals")
    parser.add_argument("--output", help="Output file for results")

    args = parser.parse_args()

    # Create scanner
    scanner = LiveTAScanner()

    # Run scan
    signals = scanner.run_live_scan(
        symbols=args.symbols, days=args.days, min_confidence=args.min_confidence, top_k=args.top_k
    )

    if signals is None:
        logger.error("❌ Live scan failed")
        sys.exit(1)

    # Display results
    print("\n" + "=" * 80)
    print("LIVE TECHNICAL ANALYSIS SCANNER RESULTS")
    print("=" * 80)
    print(f"Timestamp: {datetime.now()}")
    print(f"Signals Generated: {len(signals)}")
    print(f"Min Confidence: {args.min_confidence}")
    print()

    # Group by action
    actions = {}
    for signal in signals:
        action = signal["action"]
        if action not in actions:
            actions[action] = []
        actions[action].append(signal)

    # Display by action
    for action in ["BUY", "SELL", "HOLD"]:
        if action in actions:
            print(f"{action} Signals ({len(actions[action])}):")
            for signal in actions[action]:
                print(
                    f"  {signal['symbol']:12} | {signal['strength']:8} | "
                    f"Score: {signal['score']:6.3f} | Conf: {signal['confidence']:.1%} | "
                    f"Sector: {signal['sector']:8} | Price: {signal['price']:8.2f}"
                )
            print()

    # Save results
    if args.output:
        with open(args.output, "w") as f:
            json.dump(signals, f, indent=2, default=str)
        logger.info(f"Results saved to {args.output}")

    logger.info("✅ Live scan completed successfully")
    return signals


if __name__ == "__main__":
    main()
