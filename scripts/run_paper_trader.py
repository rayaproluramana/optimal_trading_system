#!/usr/bin/env python3
"""
Paper Trading CLI Runner
========================

CLI interface for running paper trading simulations with Phase-1.1 signals.
"""

import argparse
import logging
import sys
from pathlib import Path
from datetime import datetime
from typing import Tuple
import pandas as pd

# Add project root to path
sys.path.append(str(Path(__file__).parent.parent))

from core_functionality.paper_trader import PaperTrader
from core_functionality.backtest_config import BacktestConfigManager

# Setup logging
logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


def load_data_files(
    weights_path: str, returns_path: str, prices_path: str
) -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Load data files for paper trading."""

    logger.info(f"Loading weights from: {weights_path}")
    weights_df = pd.read_parquet(weights_path)

    logger.info(f"Loading returns from: {returns_path}")
    returns_df = pd.read_parquet(returns_path)

    logger.info(f"Loading prices from: {prices_path}")
    prices_df = pd.read_parquet(prices_path)

    logger.info(f"Weights shape: {weights_df.shape}")
    logger.info(f"Returns shape: {returns_df.shape}")
    logger.info(f"Prices shape: {prices_df.shape}")

    return weights_df, returns_df, prices_df


def main():
    """Main CLI function."""

    parser = argparse.ArgumentParser(description="Run paper trading simulation")

    # Required arguments
    parser.add_argument("--config", required=True, help="Path to configuration file")
    parser.add_argument("--start", required=True, help="Start date (YYYY-MM-DD)")
    parser.add_argument("--end", required=True, help="End date (YYYY-MM-DD)")
    parser.add_argument("--weights", required=True, help="Path to weights parquet file")
    parser.add_argument("--returns", required=True, help="Path to returns parquet file")
    parser.add_argument("--prices", required=True, help="Path to prices parquet file")
    parser.add_argument("--out-dir", required=True, help="Output directory")

    # Optional arguments
    parser.add_argument("--fee-bps", type=float, default=5.0, help="Fee in basis points")
    parser.add_argument("--slip-bps", type=float, default=10.0, help="Slippage in basis points")
    parser.add_argument(
        "--rebal-freq-days", type=int, default=5, help="Rebalancing frequency in days"
    )
    parser.add_argument(
        "--carry-decay", type=float, default=0.50, help="Weight decay between rebalances"
    )
    parser.add_argument(
        "--use-post-kelly", action="store_true", default=True, help="Use post-Kelly weights"
    )

    args = parser.parse_args()

    try:
        # Parse dates
        start_date = datetime.strptime(args.start, "%Y-%m-%d")
        end_date = datetime.strptime(args.end, "%Y-%m-%d")

        logger.info(
            f"Paper trading simulation: {start_date.strftime('%Y-%m-%d')} to {end_date.strftime('%Y-%m-%d')}"
        )

        # Load configuration
        config_manager = BacktestConfigManager()
        config = config_manager.get_config("debug_baseline")  # Use debug_baseline as default

        # Load data files
        weights_df, returns_df, prices_df = load_data_files(args.weights, args.returns, args.prices)

        # Create output directory
        output_dir = Path(args.out_dir)
        output_dir.mkdir(parents=True, exist_ok=True)

        # Initialize and run paper trader
        paper_trader = PaperTrader()

        summary_stats = paper_trader.run(
            start_date=start_date,
            end_date=end_date,
            config_path=args.config,
            weights_df=weights_df,
            returns_df=returns_df,
            prices_df=prices_df,
            out_dir=args.out_dir,
            fee_bps=args.fee_bps,
            slip_bps=args.slip_bps,
            rebal_freq_days=args.rebal_freq_days,
            carry_decay=args.carry_decay,
            use_post_kelly=args.use_post_kelly,
        )

        logger.info("Paper trading simulation completed successfully!")
        logger.info(f"Results written to: {output_dir}")

        return 0

    except Exception as e:
        logger.error(f"Paper trading simulation failed: {e}")
        import traceback

        traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main())
