#!/usr/bin/env python3
"""
Market Regime Filter
====================

Implements a market regime filter to reduce exposure during market downturns.
Uses a 200-day moving average on a market index to determine risk-on/risk-off regimes.
"""

import logging
import pandas as pd
import numpy as np
from typing import Dict, List, Optional, Any, Tuple
from datetime import datetime, timedelta
import warnings

warnings.filterwarnings("ignore")

logger = logging.getLogger(__name__)


class MarketRegimeFilter:
    """
    Market regime filter system.
    
    Reduces portfolio exposure during market downturns based on market index performance.
    """

    def __init__(self, 
                 market_index_symbol: str = "SPY",
                 ma_window: int = 200,
                 risk_off_exposure: float = 0.5):
        """
        Initialize market regime filter.
        
        Args:
            market_index_symbol: Market index symbol (default: SPY)
            ma_window: Moving average window (default: 200 days)
            risk_off_exposure: Exposure reduction factor during risk-off (default: 0.5)
        """
        self.market_index_symbol = market_index_symbol
        self.ma_window = ma_window
        self.risk_off_exposure = risk_off_exposure
        logger.info(f"MarketRegimeFilter initialized: {market_index_symbol}, {ma_window}d MA, risk-off exposure: {risk_off_exposure}")

    def calculate_market_regime(self, market_data: pd.DataFrame) -> pd.Series:
        """
        Calculate market regime based on moving average.
        
        Args:
            market_data: DataFrame with market index data (date, close columns)
            
        Returns:
            Series with regime flags (True = risk-off, False = risk-on)
        """
        logger.info(f"Calculating market regime with {self.ma_window}d moving average...")
        
        # Calculate 200-day moving average
        market_data = market_data.copy()
        market_data['ma_200'] = market_data['close'].rolling(window=self.ma_window, min_periods=self.ma_window//2).mean()
        
        # Risk-off when current price is below MA
        market_data['risk_off'] = market_data['close'] < market_data['ma_200']
        
        return market_data['risk_off']

    def apply_regime_filter(self, 
                           portfolio: pd.DataFrame, 
                           market_regime: pd.Series,
                           weight_col: str = "weight") -> pd.DataFrame:
        """
        Apply market regime filter to portfolio weights.
        
        Args:
            portfolio: Portfolio weights DataFrame
            market_regime: Market regime series (True = risk-off)
            weight_col: Name of weight column
            
        Returns:
            Filtered portfolio DataFrame
        """
        logger.info("Applying market regime filter...")
        
        filtered_portfolio = portfolio.copy()
        
        # Apply regime filter by date
        for date in filtered_portfolio["date"].unique():
            if date in market_regime.index:
                is_risk_off = market_regime[date]
                
                if is_risk_off:
                    # Reduce exposure during risk-off periods
                    date_mask = filtered_portfolio["date"] == date
                    filtered_portfolio.loc[date_mask, weight_col] *= self.risk_off_exposure
                    
                    logger.info(f"Risk-off regime on {date}: reduced exposure by {(1-self.risk_off_exposure)*100:.1f}%")
        
        return filtered_portfolio

    def calculate_regime_statistics(self, market_regime: pd.Series) -> Dict[str, Any]:
        """
        Calculate regime statistics.
        
        Args:
            market_regime: Market regime series
            
        Returns:
            Dictionary with regime statistics
        """
        total_days = len(market_regime)
        risk_off_days = market_regime.sum()
        risk_on_days = total_days - risk_off_days
        
        risk_off_pct = (risk_off_days / total_days) * 100 if total_days > 0 else 0
        
        stats = {
            "total_days": total_days,
            "risk_off_days": risk_off_days,
            "risk_on_days": risk_on_days,
            "risk_off_percentage": risk_off_pct,
            "risk_on_percentage": 100 - risk_off_pct
        }
        
        logger.info(f"Regime statistics: {risk_off_pct:.1f}% risk-off, {100-risk_off_pct:.1f}% risk-on")
        return stats

    def validate_regime_filter(self, 
                              original_portfolio: pd.DataFrame,
                              filtered_portfolio: pd.DataFrame,
                              weight_col: str = "weight") -> Dict[str, Any]:
        """
        Validate regime filter effectiveness.
        
        Args:
            original_portfolio: Original portfolio DataFrame
            filtered_portfolio: Filtered portfolio DataFrame
            weight_col: Name of weight column
            
        Returns:
            Validation results
        """
        logger.info("Validating regime filter...")
        
        # Calculate exposure reduction
        original_exposure = original_portfolio[weight_col].abs().sum()
        filtered_exposure = filtered_portfolio[weight_col].abs().sum()
        
        exposure_reduction = (original_exposure - filtered_exposure) / original_exposure if original_exposure > 0 else 0
        
        validation = {
            "original_exposure": original_exposure,
            "filtered_exposure": filtered_exposure,
            "exposure_reduction": exposure_reduction,
            "filter_effective": exposure_reduction > 0.01  # At least 1% reduction
        }
        
        logger.info(f"Regime filter validation: {exposure_reduction:.2%} exposure reduction")
        return validation


def create_market_regime_filter(market_index_symbol: str = "SPY",
                               ma_window: int = 200,
                               risk_off_exposure: float = 0.5) -> MarketRegimeFilter:
    """
    Factory function to create market regime filter.
    
    Args:
        market_index_symbol: Market index symbol
        ma_window: Moving average window
        risk_off_exposure: Exposure reduction factor during risk-off
        
    Returns:
        MarketRegimeFilter instance
    """
    return MarketRegimeFilter(market_index_symbol, ma_window, risk_off_exposure)


def main():
    """Test the market regime filter system."""
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    )

    # Test configuration
    symbols = ["AAPL", "MSFT", "GOOGL", "AMZN", "TSLA"]
    n_days = 250

    try:
        # Create market regime filter
        regime_filter = create_market_regime_filter()

        # Mock market data
        dates = pd.date_range(datetime.now() - timedelta(days=n_days), periods=n_days)
        market_data = pd.DataFrame({
            "date": dates,
            "close": 100 + np.cumsum(np.random.normal(0, 1, n_days))  # Random walk
        })

        # Mock portfolio
        portfolio = pd.DataFrame({
            "date": dates.repeat(len(symbols)),
            "symbol": symbols * n_days,
            "weight": np.random.uniform(0, 0.2, n_days * len(symbols))
        })

        # Calculate regime
        market_regime = regime_filter.calculate_market_regime(market_data)

        # Apply filter
        filtered_portfolio = regime_filter.apply_regime_filter(portfolio, market_regime)

        # Calculate statistics
        regime_stats = regime_filter.calculate_regime_statistics(market_regime)
        validation = regime_filter.validate_regime_filter(portfolio, filtered_portfolio)

        # Print results
        print("=" * 80)
        print("MARKET REGIME FILTER RESULTS")
        print("=" * 80)
        print(f"Risk-off days: {regime_stats['risk_off_days']} ({regime_stats['risk_off_percentage']:.1f}%)")
        print(f"Risk-on days: {regime_stats['risk_on_days']} ({regime_stats['risk_on_percentage']:.1f}%)")
        print(f"Exposure reduction: {validation['exposure_reduction']:.2%}")
        print(f"Filter effective: {validation['filter_effective']}")
        print("=" * 80)

    except Exception as e:
        logger.error(f"Market regime filter test failed: {e}")
        raise


if __name__ == "__main__":
    main()