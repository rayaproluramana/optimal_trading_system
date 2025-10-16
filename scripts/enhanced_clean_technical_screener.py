#!/usr/bin/env python3
"""
Enhanced Clean Technical Screener with Relaxed Configuration Support
"""

import sys
import os

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import argparse
import logging
import yaml
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, Any, List, Optional

# Configure logging
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)


def load_yaml(config_path: str) -> Dict[str, Any]:
    """Load YAML configuration file."""
    try:
        with open(config_path, "r") as f:
            config = yaml.safe_load(f)
        logger.info(f"Loaded configuration from: {config_path}")
        return config
    except Exception as e:
        logger.error(f"Failed to load config {config_path}: {e}")
        raise


def overlay_relaxed_defaults(cfg: Dict[str, Any], overrides: Dict[str, Any]) -> Dict[str, Any]:
    """Apply dotted-key overrides to configuration."""
    config = cfg.copy()

    for key, value in overrides.items():
        keys = key.split(".")
        current = config

        # Navigate to the parent of the target key
        for k in keys[:-1]:
            if k not in current:
                current[k] = {}
            current = current[k]

        # Set the final value
        current[keys[-1]] = value

    logger.info("Applied relaxed configuration overrides")
    return config


def simple_backstop_pass(row: pd.Series, features: pd.DataFrame, cfg: Dict[str, Any]) -> bool:
    """Check if simple backstop conditions are met."""
    try:
        conditions = cfg["simple_backstop"]["conditions"]

        # Get feature values for this row
        symbol = row.get("symbol", "UNKNOWN")
        date = row.get("date", pd.Timestamp.now())

        # Find matching features
        mask = (features["symbol"] == symbol) & (features["date"] == date)
        if not mask.any():
            return False

        feat_row = features[mask].iloc[0]

        # Check conditions
        price_above_sma20 = feat_row.get("close", 0) > feat_row.get("sma_20", 0)
        sma5_above_sma20 = feat_row.get("sma_5", 0) > feat_row.get("sma_20", 0)
        rsi_ok = feat_row.get("rsi_14", 100) <= conditions.get("rsi_max", 72)

        return price_above_sma20 and sma5_above_sma20 and rsi_ok

    except Exception as e:
        logger.warning(f"Error in simple_backstop_pass: {e}")
        return False


def label_from_score(score: float, has_breakout: bool, simple_ok: bool, cfg: Dict[str, Any]) -> str:
    """Generate label based on score and conditions."""
    try:
        ensemble = cfg.get("ensemble", {})
        output = cfg.get("output", {}).get("label_map", {})

        strong_buy_thr = ensemble.get("strong_buy_threshold", 0.60)
        buy_thr = ensemble.get("buy_threshold", 0.50)
        buy_on_simple = output.get("buy_on_simple_backstop_min_score", 0.45)

        # STRICT path remains for STRONG_BUY
        if score >= strong_buy_thr and has_breakout:
            return "STRONG_BUY"

        # TEMP backstop: allow BUY-lite if simple_ok and score clears softer floor
        if (
            cfg.get("simple_backstop", {}).get("enable", False)
            and simple_ok
            and score >= buy_on_simple
        ):
            return "BUY"

        # relaxed BUY if score passes lowered threshold
        if score >= buy_thr:
            return "BUY"

        return "HOLD"

    except Exception as e:
        logger.warning(f"Error in label_from_score: {e}")
        return "HOLD"


def generate_relaxed_signals(cfg: Dict[str, Any], symbols: List[str] = None) -> pd.DataFrame:
    """Generate signals using relaxed configuration."""
    logger.info("Generating signals with relaxed configuration...")

    if symbols is None:
        # Load symbols from universe configuration
        try:
            from core_functionality.backtest_config import BacktestConfigManager

            config_manager = BacktestConfigManager()
            universe_config = config_manager.get_config("debug_baseline")  # Use the main config

            if universe_config and hasattr(universe_config, "get_symbols"):
                symbols = universe_config.get_symbols()
                logger.info(f"Loaded {len(symbols)} symbols from universe configuration")
            else:
                # Fallback to sample symbols if config loading fails
                symbols = [
                    "RELIANCE.NS",
                    "TCS.NS",
                    "HDFCBANK.NS",
                    "INFY.NS",
                    "BHARTIARTL.NS",
                    "ITC.NS",
                    "SBIN.NS",
                    "KOTAKBANK.NS",
                    "HINDUNILVR.NS",
                    "ASIANPAINT.NS",
                    "MARUTI.NS",
                    "AXISBANK.NS",
                    "LT.NS",
                    "SUNPHARMA.NS",
                    "NESTLEIND.NS",
                    "ULTRACEMCO.NS",
                    "TITAN.NS",
                    "POWERGRID.NS",
                    "NTPC.NS",
                    "ONGC.NS",
                ]
                logger.warning(f"Using fallback sample symbols: {len(symbols)} symbols")

        except Exception as e:
            logger.error(f"Failed to load universe configuration: {e}")
            # Fallback to sample symbols
            symbols = [
                "RELIANCE.NS",
                "TCS.NS",
                "HDFCBANK.NS",
                "INFY.NS",
                "BHARTIARTL.NS",
                "ITC.NS",
                "SBIN.NS",
                "KOTAKBANK.NS",
                "HINDUNILVR.NS",
                "ASIANPAINT.NS",
                "MARUTI.NS",
                "AXISBANK.NS",
                "LT.NS",
                "SUNPHARMA.NS",
                "NESTLEIND.NS",
                "ULTRACEMCO.NS",
                "TITAN.NS",
                "POWERGRID.NS",
                "NTPC.NS",
                "ONGC.NS",
            ]
            logger.warning(f"Using fallback sample symbols: {len(symbols)} symbols")

    signals = []
    features_data = []

    logger.info(f"Processing {len(symbols)} symbols...")

    for symbol in symbols:
        try:
            # Fetch data
            import yfinance as yf

            ticker = yf.Ticker(symbol)
            data = ticker.history(period="1mo")

            if len(data) < 20:
                continue

            # Calculate features
            close = data["Close"].iloc[-1]
            sma_20 = data["Close"].rolling(20).mean().iloc[-1]
            sma_5 = data["Close"].rolling(5).mean().iloc[-1]
            rsi_14 = calculate_rsi(data["Close"], 14)

            # Store features
            feat_row = {
                "symbol": symbol,
                "date": data.index[-1],
                "close": close,
                "sma_20": sma_20,
                "sma_5": sma_5,
                "rsi_14": rsi_14,
            }
            features_data.append(feat_row)

            # Calculate ensemble score (simplified)
            ensemble_score = 0.0

            # Basic TA score
            if close > sma_20:
                ensemble_score += 0.3
            if sma_5 > sma_20:
                ensemble_score += 0.2
            if not pd.isna(rsi_14) and rsi_14 < 70:
                ensemble_score += 0.2

            # Check for breakout (simplified)
            has_breakout = close > sma_20 and sma_5 > sma_20

            # Check simple backstop
            simple_ok = False
            if cfg.get("simple_backstop", {}).get("enable", False):
                features_df = pd.DataFrame(features_data)
                simple_ok = simple_backstop_pass(feat_row, features_df, cfg)

            # Generate label
            label = label_from_score(ensemble_score, has_breakout, simple_ok, cfg)

            # Create signal
            signal = {
                "symbol": symbol,
                "price": close,
                "ensemble_score": ensemble_score,
                "label": label,
                "has_breakout": has_breakout,
                "simple_backstop_ok": simple_ok,
                "sma_20": sma_20,
                "sma_5": sma_5,
                "rsi_14": rsi_14,
                "mode": "RELAXED"
                if cfg.get("simple_backstop", {}).get("enable", False)
                else "STRICT",
            }

            signals.append(signal)

            logger.info(
                f"{symbol:<15} | {label:<12} | Score: {ensemble_score:.2f} | Price: {close:8.2f}"
            )

        except Exception as e:
            logger.error(f"Error processing {symbol}: {e}")
            continue

    return pd.DataFrame(signals)


def calculate_rsi(prices: pd.Series, window: int = 14) -> float:
    """Calculate RSI indicator."""
    try:
        delta = prices.diff()
        gain = (delta.where(delta > 0, 0)).rolling(window=window).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(window=window).mean()
        rs = gain / loss
        rsi = 100 - (100 / (1 + rs))
        return rsi.iloc[-1]
    except:
        return np.nan


def main():
    """Main function with CLI argument parsing."""
    parser = argparse.ArgumentParser(description="Enhanced Clean Technical Screener")
    parser.add_argument("--config", required=True, help="Configuration file path")
    parser.add_argument(
        "--relaxed", action="store_true", help="Use temporary relaxed gates and backstop BUY logic"
    )
    parser.add_argument("--out", help="Output directory for results")
    parser.add_argument("--symbols", nargs="+", help="Specific symbols to scan")
    parser.add_argument(
        "--limit", type=int, default=50, help="Limit number of symbols to process (default: 50)"
    )

    args = parser.parse_args()

    try:
        # Load configuration
        cfg = load_yaml(args.config)

        # Apply relaxed overrides if requested
        if args.relaxed:
            logger.info("Applying relaxed configuration overrides...")
            overrides = {
                "regime.enable": False,
                "vcp.enable": False,
                "volume.confirm_enable": False,
                "rs.enable": False,
                "ensemble.buy_threshold": 0.50,
                "ensemble.strong_buy_threshold": 0.60,
                "simple_backstop.enable": True,
                "simple_backstop.conditions.price_above_sma20": True,
                "simple_backstop.conditions.sma5_above_sma20": True,
                "simple_backstop.conditions.rsi_max": 72,
                "output.label_map.buy_on_simple_backstop_min_score": 0.45,
            }
            cfg = overlay_relaxed_defaults(cfg, overrides)

        # Apply symbol limit if specified
        symbols_to_process = args.symbols
        if symbols_to_process and args.limit < len(symbols_to_process):
            symbols_to_process = symbols_to_process[: args.limit]
            logger.info(f"Limited to first {args.limit} symbols")

        # Generate signals
        signals_df = generate_relaxed_signals(cfg, symbols_to_process)

        # Display results
        print("\n" + "=" * 80)
        print("ENHANCED TECHNICAL SCANNER RESULTS")
        print("=" * 80)
        print(f"Timestamp: {datetime.now()}")
        print(f"Mode: {'RELAXED' if args.relaxed else 'STRICT'}")
        print(f"Total Signals: {len(signals_df)}")

        # Filter BUY signals
        buy_signals = signals_df[signals_df["label"].isin(["BUY", "STRONG_BUY"])]
        print(f"BUY Signals: {len(buy_signals)}")

        if len(buy_signals) > 0:
            print(f"\nTOP BUY RECOMMENDATIONS:")
            for _, signal in buy_signals.iterrows():
                print(
                    f"  {signal['symbol']:<15} | {signal['label']:<12} | Score: {signal['ensemble_score']:.2f} | Price: {signal['price']:8.2f}"
                )
        else:
            print("\nNo BUY signals generated")

        # Save results if output directory specified
        if args.out:
            output_dir = Path(args.out)
            output_dir.mkdir(parents=True, exist_ok=True)

            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            output_file = output_dir / f"relaxed_signals_{timestamp}.json"

            signals_df.to_json(output_file, orient="records", indent=2)
            logger.info(f"Results saved to: {output_file}")

        print("=" * 80)
        logger.info("Enhanced technical scanning completed successfully")

    except Exception as e:
        logger.error(f"Failed to run enhanced scanner: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
