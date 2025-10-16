#!/usr/bin/env python3
"""
Live Signal Generator (Synchronized with Backtesting)
=====================================================

Generates live trading signals using the same robust returns calculation and metrics
as the backtesting system. Ensures consistency between live and backtest results.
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

from core_functionality.backtest_config import BacktestConfigManager
from core_functionality.data_pipeline import DataPipeline
from core_functionality.real_data_adapter import RealDataAdapter
from core_functionality.clean_technical_screener import CleanTechnicalScreener
from core_functionality.returns import calc_decimal_returns, _print_return_diagnostics
from core_functionality.metrics_reporting import summarize_quarter

# Setup logging
logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


class LiveSignalGenerator:
    """Generates live trading signals synchronized with backtesting system."""

    def __init__(self, config_path: str = "configs/debug_baseline.yaml"):
        """Initialize live signal generator."""
        self.config_path = config_path

        # Load configuration
        self.config_manager = BacktestConfigManager()
        self.config = self.config_manager.get_config("debug_baseline")

        # Initialize components
        self.data_adapter = RealDataAdapter()

        # Create DataConfig for DataPipeline (with cache_dir)
        from core_functionality.data_pipeline import DataConfig
        from datetime import datetime, timedelta

        # Use current date range for live data
        end_date = datetime.now()
        start_date = end_date - timedelta(days=30)

        data_config = DataConfig(
            symbols=self.config.get_symbols()[:20],  # Top 20 symbols
            start_date=start_date,
            end_date=end_date,
            cache_enabled=False,  # Disable cache for live data
            cache_dir="live_data_cache",  # Add cache_dir
            ensure_historical_data=False,
        )

        self.data_pipeline = DataPipeline(data_config)
        self.screener = CleanTechnicalScreener()

        logger.info(f"LiveSignalGenerator initialized with config: {config_path}")

    def generate_live_signals(
        self,
        symbols: List[str] = None,
        lookback_days: int = 30,
        max_signals: int = 10,
        min_signal_strength: float = 0.6,
    ) -> Dict[str, Any]:
        """
        Generate live trading signals for given symbols.

        Args:
            symbols: List of symbols to generate signals for (default: top 20 from config)
            lookback_days: Number of days to look back for data
            max_signals: Maximum number of signals to return
            min_signal_strength: Minimum signal strength threshold

        Returns:
            Dictionary with live signals and metadata
        """
        logger.info("Starting live signal generation...")

        # Use default symbols if not provided
        if symbols is None:
            symbols = self.config.get_symbols()[:20]  # Top 20 symbols

        logger.info(f"Generating signals for {len(symbols)} symbols")

        # Calculate date range
        end_date = datetime.now()
        start_date = end_date - timedelta(days=lookback_days)

        logger.info(
            f"Date range: {start_date.strftime('%Y-%m-%d')} to {end_date.strftime('%Y-%m-%d')}"
        )

        try:
            # Load market data
            logger.info("Loading market data...")
            market_data = self._load_market_data(symbols, start_date, end_date)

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

            # Calculate live metrics using robust calculation (same as backtesting)
            logger.info("Calculating live metrics...")
            live_metrics = self._calculate_live_metrics(signals_df)

            # Prepare results
            results = {
                "timestamp": datetime.now().isoformat(),
                "symbols_analyzed": len(symbols),
                "total_signals": len(signals_df),
                "filtered_signals": len(filtered_signals),
                "signals": filtered_signals,
                "live_metrics": live_metrics,
                "metadata": {
                    "lookback_days": lookback_days,
                    "max_signals": max_signals,
                    "min_signal_strength": min_signal_strength,
                    "date_range": {
                        "start": start_date.strftime("%Y-%m-%d"),
                        "end": end_date.strftime("%Y-%m-%d"),
                    },
                    "synchronized_with_backtesting": True,
                    "robust_returns_calculation": True,
                },
            }

            logger.info(f"Live signal generation completed: {len(filtered_signals)} signals")
            return results

        except Exception as e:
            logger.error(f"Live signal generation failed: {e}")
            import traceback

            traceback.print_exc()
            return {"error": str(e)}

    def _load_market_data(
        self, symbols: List[str], start_date: datetime, end_date: datetime
    ) -> pd.DataFrame:
        """Load market data for given symbols and date range."""
        try:
            # Use data pipeline to load OHLCV data
            self.data_pipeline.config.cache_enabled = False  # Disable cache for live data

            # Load data for each symbol
            all_data = []

            for symbol in symbols:
                try:
                    symbol_data = self.data_adapter.get_ohlcv(
                        symbol, start_date, end_date, ensure_historical=False
                    )

                    if not symbol_data.empty:
                        symbol_data["symbol"] = symbol
                        all_data.append(symbol_data)

                except Exception as e:
                    logger.warning(f"Failed to load data for {symbol}: {e}")
                    continue

            if not all_data:
                return pd.DataFrame()

            # Combine all data
            combined_data = pd.concat(all_data, ignore_index=True)

            # Ensure proper datetime index
            if "date" in combined_data.columns:
                combined_data["date"] = pd.to_datetime(combined_data["date"])
                combined_data = combined_data.set_index(["symbol", "date"])
            elif "Date" in combined_data.columns:
                combined_data["date"] = pd.to_datetime(combined_data["Date"])
                combined_data = combined_data.set_index(["symbol", "date"])

            return combined_data

        except Exception as e:
            logger.error(f"Failed to load market data: {e}")
            return pd.DataFrame()

    def _generate_ta_signals(self, market_data: pd.DataFrame) -> pd.DataFrame:
        """Generate TA signals from market data."""
        try:
            # Reset index to work with screener
            df_reset = market_data.reset_index()

            # Generate basic TA indicators
            signals_df = self.screener.compute_raw_indicators(df_reset)

            # Compute basic signals
            signals_df = self._compute_basic_signals(signals_df)

            # Calculate composite signal
            signals_df = self._calculate_composite_signal(signals_df)

            # Set index back
            if "symbol" in signals_df.columns and "date" in signals_df.columns:
                signals_df = signals_df.set_index(["symbol", "date"])

            return signals_df

        except Exception as e:
            logger.error(f"Failed to generate TA signals: {e}")
            import traceback

            logger.error(f"Full traceback: {traceback.format_exc()}")
            return pd.DataFrame()

    def _compute_basic_signals(self, df: pd.DataFrame) -> pd.DataFrame:
        """Compute basic TA signals."""
        try:
            # RSI signals
            df["rsi_signal"] = 0
            df.loc[df["rsi_14"] < 30, "rsi_signal"] = 1  # Oversold
            df.loc[df["rsi_14"] > 70, "rsi_signal"] = -1  # Overbought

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
            df.loc[df["bollinger_position"] < 0.2, "bb_signal"] = 1  # Near lower band
            df.loc[df["bollinger_position"] > 0.8, "bb_signal"] = -1  # Near upper band

            return df

        except Exception as e:
            logger.error(f"Failed to compute basic signals: {e}")
            return df

    def _calculate_composite_signal(self, df: pd.DataFrame) -> pd.DataFrame:
        """Calculate composite signal from individual signals using robust returns calculation."""
        try:
            signal_columns = [
                "rsi_signal",
                "macd_signal",
                "ma_signal",
                "volume_signal",
                "bb_signal",
            ]

            # Calculate composite signal (weighted average)
            df["composite_signal"] = 0.0

            for col in signal_columns:
                if col in df.columns:
                    df["composite_signal"] += df[col].fillna(0)

            # Normalize to [-1, 1] range
            df["composite_signal"] = df["composite_signal"] / len(signal_columns)

            # Calculate signal strength (absolute value)
            df["signal_strength"] = df["composite_signal"].abs()

            # Add current price and basic metrics using robust returns calculation
            df["current_price"] = df["close"]

            # Use robust returns calculation (same as backtesting)
            if "close" in df.columns:
                # Create wide format for returns calculation
                close_wide = df.pivot(index="date", columns="symbol", values="close")
                if not close_wide.empty:
                    # Calculate decimal returns using the same method as backtesting
                    returns_wide = calc_decimal_returns(close_wide)
                    _print_return_diagnostics(returns_wide)

                    # Convert back to long format
                    returns_long = returns_wide.stack().reset_index()
                    returns_long.columns = ["date", "symbol", "decimal_return"]

                    # Merge with original data
                    df = df.merge(returns_long, on=["date", "symbol"], how="left")

                    # Debug: Check if decimal_return column exists after merge
                    logger.info(f"DEBUG: After merge, columns: {list(df.columns)}")
                    if "decimal_return" in df.columns:
                        df["price_change_1d"] = df["decimal_return"]
                    elif "decimal_return_x" in df.columns:
                        df["price_change_1d"] = df["decimal_return_x"]
                    elif "decimal_return_y" in df.columns:
                        df["price_change_1d"] = df["decimal_return_y"]
                    else:
                        logger.warning(
                            "WARNING: decimal_return column missing after merge, using fallback"
                        )
                        df["price_change_1d"] = df.groupby("symbol")["close"].transform(
                            lambda x: x.pct_change()
                        )
                else:
                    # Fallback to simple calculation
                    df["price_change_1d"] = df["close"].pct_change()
            else:
                df["price_change_1d"] = 0

            # Ensure decimal_return column exists
            if "decimal_return" not in df.columns:
                df["decimal_return"] = df["price_change_1d"]

            df["price_change_5d"] = df["close"].pct_change(periods=5)

            return df

        except Exception as e:
            logger.error(f"Failed to calculate composite signal: {e}")
            import traceback

            logger.error(f"Full traceback: {traceback.format_exc()}")
            return df

    def _calculate_live_metrics(self, signals_df: pd.DataFrame) -> Dict[str, Any]:
        """Calculate live metrics using the same robust calculation as backtesting."""
        try:
            # Reset index for easier manipulation
            df_reset = signals_df.reset_index()

            # Calculate portfolio returns if we have enough data
            if len(df_reset) > 1 and "price_change_1d" in df_reset.columns:
                # Create a simple equal-weight portfolio
                portfolio_returns = df_reset.groupby("date")["price_change_1d"].mean()

                # Use robust metrics calculation (same as backtesting)
                if len(portfolio_returns) > 1:
                    metrics = summarize_quarter(portfolio_returns)

                    return {
                        "total_return": metrics["total"],
                        "sharpe_ratio": metrics["sharpe"],
                        "max_drawdown": metrics["max_dd"],
                        "diagnostics": metrics["diag"],
                        "return_quantiles": {
                            "1%": float(portfolio_returns.quantile(0.01)),
                            "50%": float(portfolio_returns.quantile(0.50)),
                            "99%": float(portfolio_returns.quantile(0.99)),
                        },
                        "extreme_days": int((portfolio_returns.abs() > 0.2).sum()),
                        "total_days": len(portfolio_returns),
                    }

            return {
                "total_return": 0.0,
                "sharpe_ratio": 0.0,
                "max_drawdown": 0.0,
                "diagnostics": {
                    "days": 0,
                    "ret_mean_bp": 0,
                    "ret_std_bp": 0,
                    "pos_frac": 0,
                    "zero_frac": 1,
                },
                "return_quantiles": {"1%": 0, "50%": 0, "99%": 0},
                "extreme_days": 0,
                "total_days": 0,
            }

        except Exception as e:
            logger.error(f"Failed to calculate live metrics: {e}")
            return {
                "total_return": 0.0,
                "sharpe_ratio": 0.0,
                "max_drawdown": 0.0,
                "diagnostics": {
                    "days": 0,
                    "ret_mean_bp": 0,
                    "ret_std_bp": 0,
                    "pos_frac": 0,
                    "zero_frac": 1,
                },
                "return_quantiles": {"1%": 0, "50%": 0, "99%": 0},
                "extreme_days": 0,
                "total_days": 0,
            }

    def _filter_and_rank_signals(
        self, signals_df: pd.DataFrame, max_signals: int, min_signal_strength: float
    ) -> List[Dict[str, Any]]:
        """Filter and rank signals by strength."""
        try:
            # Reset index for easier manipulation
            df_reset = signals_df.reset_index()

            # Filter by minimum signal strength
            filtered_df = df_reset[df_reset["signal_strength"] >= min_signal_strength].copy()

            if filtered_df.empty:
                logger.warning("No signals meet minimum strength threshold")
                return []

            # Get latest signals for each symbol
            latest_signals = filtered_df.groupby("symbol").last().reset_index()

            # Sort by signal strength (descending)
            latest_signals = latest_signals.sort_values("signal_strength", ascending=False)

            # Take top signals
            top_signals = latest_signals.head(max_signals)

            # Convert to list of dictionaries
            signals_list = []

            for _, row in top_signals.iterrows():
                signal_data = {
                    "symbol": row["symbol"],
                    "signal": row["composite_signal"],
                    "signal_strength": row["signal_strength"],
                    "current_price": row["current_price"],
                    "price_change_1d": row.get("price_change_1d", 0),
                    "price_change_5d": row.get("price_change_5d", 0),
                    "rsi": row.get("rsi_14", 0),
                    "macd": row.get("macd", 0),
                    "volume_ratio": row.get("volume_ratio", 0),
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
    parser.add_argument("--symbols", nargs="+", help="Symbols to analyze (default: top 20)")
    parser.add_argument("--lookback-days", type=int, default=30, help="Lookback days for data")
    parser.add_argument("--max-signals", type=int, default=10, help="Maximum signals to return")
    parser.add_argument("--min-strength", type=float, default=0.6, help="Minimum signal strength")
    parser.add_argument("--output", help="Output file path")
    parser.add_argument("--config", default="configs/debug_baseline.yaml", help="Config file path")

    args = parser.parse_args()

    try:
        # Initialize signal generator
        generator = LiveSignalGenerator(args.config)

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
        print("LIVE TRADING SIGNALS (SYNCHRONIZED WITH BACKTESTING)")
        print("=" * 80)
        print(f"Timestamp: {results['timestamp']}")
        print(f"Symbols Analyzed: {results['symbols_analyzed']}")
        print(f"Total Signals: {results['total_signals']}")
        print(f"Filtered Signals: {results['filtered_signals']}")

        # Display generated signals
        if "signals_df" in results and not results["signals_df"].empty:
            signals_df = results["signals_df"]
            print("\nGENERATED SIGNALS (All Signals):")
            print("--------------------------------")

            # Show top signals by composite signal strength
            if "composite_signal" in signals_df.columns:
                top_signals = signals_df.nlargest(10, "composite_signal")[
                    ["symbol", "date", "composite_signal", "signal_strength", "current_price"]
                ]
                print("Top 10 Signals by Composite Score:")
                for idx, row in top_signals.iterrows():
                    print(
                        f"  {row['symbol']} ({row['date'].strftime('%Y-%m-%d')}): "
                        f"Score={row['composite_signal']:.3f}, "
                        f"Strength={row['signal_strength']:.3f}, "
                        f"Price={row['current_price']:.2f}"
                    )

            # Show signals by individual components
            signal_components = [
                "rsi_signal",
                "macd_signal",
                "ma_signal",
                "volume_signal",
                "bb_signal",
            ]
            available_components = [col for col in signal_components if col in signals_df.columns]

            if available_components:
                print(f"\nSignal Breakdown (Latest Date):")
                latest_date = signals_df["date"].max()
                latest_signals = signals_df[signals_df["date"] == latest_date]

                for _, row in latest_signals.iterrows():
                    signal_parts = []
                    for comp in available_components:
                        if pd.notna(row[comp]) and row[comp] != 0:
                            signal_parts.append(f"{comp}={row[comp]:.1f}")

                    if signal_parts:
                        print(f"  {row['symbol']}: {', '.join(signal_parts)}")
                    else:
                        print(f"  {row['symbol']}: No active signals")

        # Display live metrics (same calculation as backtesting)
        if "live_metrics" in results:
            metrics = results["live_metrics"]
            print("")
            print("LIVE METRICS (Robust Calculation):")
            print("-" * 40)
            print(f"Total Return: {metrics['total_return']:.4%}")
            print(f"Sharpe Ratio: {metrics['sharpe_ratio']:.3f}")
            print(f"Max Drawdown: {metrics['max_drawdown']:.4%}")
            print(f"Trading Days: {metrics['total_days']}")
            print(f"Extreme Days (>20%): {metrics['extreme_days']}")

            if "return_quantiles" in metrics:
                q = metrics["return_quantiles"]
                print(
                    f"Return Quantiles - 1%: {q['1%']:.4f}, 50%: {q['50%']:.4f}, 99%: {q['99%']:.4f}"
                )

            if "diagnostics" in metrics:
                diag = metrics["diagnostics"]
                print(
                    f"Diagnostics - Mean: {diag['ret_mean_bp']:.1f}bps, Std: {diag['ret_std_bp']:.1f}bps"
                )
                print(f"Positive Days: {diag['pos_frac']:.1%}, Zero Days: {diag['zero_frac']:.1%}")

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

                # Show individual signal components if available
                if "signals_df" in results and not results["signals_df"].empty:
                    signals_df = results["signals_df"]
                    symbol_signals = signals_df[signals_df["symbol"] == signal["symbol"]]
                    if not symbol_signals.empty:
                        latest_signal = symbol_signals.iloc[-1]  # Get latest signal for this symbol

                        # Show individual components
                        components = []
                        signal_components = [
                            "rsi_signal",
                            "macd_signal",
                            "ma_signal",
                            "volume_signal",
                            "bb_signal",
                        ]
                        for comp in signal_components:
                            if (
                                comp in latest_signal
                                and pd.notna(latest_signal[comp])
                                and latest_signal[comp] != 0
                            ):
                                components.append(f"{comp}={latest_signal[comp]:.1f}")

                        if components:
                            print(f"     Components: {', '.join(components)}")

                        # Show additional technical info
                        tech_info = []
                        if "rsi_14" in latest_signal and pd.notna(latest_signal["rsi_14"]):
                            tech_info.append(f"RSI={latest_signal['rsi_14']:.1f}")
                        if "macd" in latest_signal and pd.notna(latest_signal["macd"]):
                            tech_info.append(f"MACD={latest_signal['macd']:.3f}")
                        if "bollinger_position" in latest_signal and pd.notna(
                            latest_signal["bollinger_position"]
                        ):
                            tech_info.append(f"BB={latest_signal['bollinger_position']:.2f}")

                        if tech_info:
                            print(f"     Technical: {', '.join(tech_info)}")

                print()  # Add blank line between signals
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
