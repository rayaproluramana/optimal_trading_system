"""
Fix for the TA integration logic - P0-CRITICAL issue.
Addresses the screener/booster mismatch that neuters the entire TA module.
"""

import pandas as pd
import numpy as np
import logging
from typing import Dict, Any, Tuple

logger = logging.getLogger(__name__)


class TAIntegrationFix:
    """Fixed TA integration that properly connects screener to portfolio construction."""

    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.ta_scores = None

    def run_ta_screener_once(self, df: pd.DataFrame) -> pd.Series:
        """
        Run TA screener once to generate technical scores for all symbols/dates.

        This fixes the core issue: screener runs on full history, but booster
        incorrectly checks for "pass" flags on specific trading days.

        Returns:
            Series of technical scores indexed by (symbol, date)
        """
        logger.info("[TA_FIX] Running TA screener once on full dataset...")

        # Initialize technical scores
        ta_scores = pd.Series(0.0, index=pd.MultiIndex.from_frame(df[["symbol", "date"]]))

        # Simple technical scoring (can be extended with full TA screener)
        for symbol in df["symbol"].unique():
            symbol_data = df[df["symbol"] == symbol].copy().sort_values("date")

            # Calculate technical indicators
            symbol_data["sma_20"] = symbol_data["close"].rolling(20).mean()
            symbol_data["sma_50"] = symbol_data["close"].rolling(50).mean()
            symbol_data["rsi"] = self._calculate_rsi(symbol_data["close"])
            symbol_data["momentum"] = symbol_data["close"].pct_change(20)

            # Generate technical scores
            for _, row in symbol_data.iterrows():
                score = 0.0

                # Price above SMA20 (bullish)
                if row["close"] > row["sma_20"]:
                    score += 0.3

                # Price above SMA50 (bullish)
                if row["close"] > row["sma_50"]:
                    score += 0.2

                # RSI not oversold
                if row["rsi"] > 30:
                    score += 0.2

                # Positive momentum
                if row["momentum"] > 0:
                    score += 0.3

                # Store score
                ta_scores.loc[(symbol, row["date"])] = score

        logger.info(f"[TA_FIX] Generated TA scores for {len(ta_scores)} symbol-date pairs")
        self.ta_scores = ta_scores

        return ta_scores

    def blend_ml_and_ta_scores(self, ml_scores: pd.Series, date: pd.Timestamp) -> pd.Series:
        """
        Blend ML scores with TA scores for a specific date.

        This fixes the TA_BOOSTER logic that was checking for "pass" flags
        instead of using pre-computed technical scores.

        Args:
            ml_scores: ML model scores for the date
            date: Trading date

        Returns:
            Blended scores
        """
        logger.debug(f"[TA_FIX] Blending ML and TA scores for {date}")

        # Get TA scores for this date
        if self.ta_scores is None:
            logger.warning("[TA_FIX] TA scores not available, using ML scores only")
            return ml_scores

        date_ta_scores = self.ta_scores[self.ta_scores.index.get_level_values("date") == date]

        if len(date_ta_scores) == 0:
            logger.debug(f"[TA_FIX] No TA scores for {date}, using ML scores only")
            return ml_scores

        # Align ML and TA scores
        common_symbols = ml_scores.index.intersection(date_ta_scores.index)

        if len(common_symbols) == 0:
            logger.debug(f"[TA_FIX] No common symbols for {date}, using ML scores only")
            return ml_scores

        # Blend scores (70% ML, 30% TA)
        ml_weight = 0.7
        ta_weight = 0.3

        blended_scores = pd.Series(0.0, index=common_symbols)

        for symbol in common_symbols:
            ml_score = ml_scores.loc[symbol]
            ta_score = date_ta_scores.loc[symbol]

            # Normalize scores to [0, 1] range
            ml_norm = (
                (ml_score - ml_scores.min()) / (ml_scores.max() - ml_scores.min())
                if ml_scores.max() > ml_scores.min()
                else 0.5
            )
            ta_norm = ta_score  # TA scores already in [0, 1]

            # Blend
            blended_scores.loc[symbol] = ml_weight * ml_norm + ta_weight * ta_norm

        logger.debug(f"[TA_FIX] Blended {len(blended_scores)} scores for {date}")
        return blended_scores

    def _calculate_rsi(self, prices: pd.Series, period: int = 14) -> pd.Series:
        """Calculate RSI indicator."""
        delta = prices.diff()
        gain = (delta.where(delta > 0, 0)).rolling(period).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(period).mean()
        rs = gain / loss
        rsi = 100 - (100 / (1 + rs))
        return rsi.fillna(50)  # Neutral RSI when insufficient data


def fix_ta_integration(df: pd.DataFrame, ml_scores: pd.Series, config: Dict[str, Any]) -> pd.Series:
    """
    Main function to fix TA integration.

    This replaces the broken TA_BOOSTER logic in the original engine.
    """
    logger.info("[TA_INTEGRATION_FIX] Applying TA integration fix...")

    # Initialize TA integration
    ta_fix = TAIntegrationFix(config)

    # Run TA screener once on full dataset
    ta_scores = ta_fix.run_ta_screener_once(df)

    # Get unique trading dates
    trading_dates = sorted(df["date"].unique())

    # Generate blended scores for each date
    blended_scores = []

    for date in trading_dates:
        # Get ML scores for this date
        date_ml_scores = ml_scores[ml_scores.index.get_level_values("date") == date]

        if len(date_ml_scores) == 0:
            continue

        # Blend with TA scores
        date_blended = ta_fix.blend_ml_and_ta_scores(date_ml_scores, date)
        blended_scores.append(date_blended)

    # Combine all blended scores
    if blended_scores:
        final_scores = pd.concat(blended_scores)
        logger.info(f"[TA_INTEGRATION_FIX] Generated {len(final_scores)} blended scores")
        return final_scores
    else:
        logger.warning("[TA_INTEGRATION_FIX] No blended scores generated, returning ML scores")
        return ml_scores
