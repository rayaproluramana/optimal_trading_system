"""
Production Screener Integration Script

This script demonstrates how to use the unified production screener
for live trading system integration.
"""

import sys
import os
import pandas as pd
import numpy as np
import logging
from typing import Dict, List
from datetime import datetime, timedelta

# Add the project root to the Python path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from core_functionality.unified_production_screener import UnifiedProductionScreener, run_production_screener

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def create_sample_data() -> tuple:
    """
    Create sample data for demonstration.
    In production, this would come from your data provider.
    """
    # Sample market data (Nifty 500)
    dates = pd.date_range(start='2024-01-01', end='2024-12-31', freq='D')
    market_data = pd.DataFrame({
        'date': dates,
        'close': 1000 + np.cumsum(np.random.randn(len(dates)) * 0.01),
        'advances': np.random.randint(200, 400, len(dates)),
        'declines': np.random.randint(200, 400, len(dates)),
        'total_issues': np.random.randint(500, 600, len(dates))
    })
    
    # Sample stock universe
    symbols = ['RELIANCE', 'TCS', 'HDFCBANK', 'ICICIBANK', 'INFY', 'SBIN', 'HINDUNILVR', 'ITC', 'BHARTIARTL', 'KOTAKBANK']
    stock_universe = {}
    
    for symbol in symbols:
        stock_data = pd.DataFrame({
            'date': dates,
            'open': 100 + np.cumsum(np.random.randn(len(dates)) * 0.02),
            'high': 100 + np.cumsum(np.random.randn(len(dates)) * 0.02) + np.random.rand(1),
            'low': 100 + np.cumsum(np.random.randn(len(dates)) * 0.02) - np.random.rand(1),
            'close': 100 + np.cumsum(np.random.randn(len(dates)) * 0.02),
            'volume': np.random.randint(1000000, 10000000, len(dates)),
            'symbol': symbol
        })
        stock_universe[symbol] = stock_data
    
    return stock_universe, market_data

def create_production_config() -> Dict:
    """
    Create production configuration for the screener.
    """
    return {
        "screener_weights": {
            "market_regime": 0.25,      # Market context is crucial
            "vcp_pattern": 0.20,        # VCP patterns are high-probability
            "relative_strength": 0.20,   # RS is key for momentum
            "timeframe_confirmation": 0.15,  # Multi-timeframe alignment
            "technical_indicators": 0.10,    # Technical confirmation
            "chart_patterns": 0.10      # Pattern recognition
        },
        "risk_thresholds": {
            "min_score": 60.0,          # Minimum score for consideration
            "high_risk_max_position": 0.1,  # Max position in high-risk regime
            "medium_risk_max_position": 0.3,  # Max position in medium-risk regime
            "low_risk_max_position": 0.5   # Max position in low-risk regime
        },
        "market_regime": {
            "breadth_thresholds": {
                "breadth_thrust_min": 0.65,
                "advance_decline_min": 0.55,
                "volume_thrust_min": 1.5,
                "regime_lookback": 20
            }
        },
        "vcp_pattern": {
            "parameters": {
                "trend_ma_long": 150,
                "trend_ma_medium": 200,
                "min_pullbacks": 2,
                "max_pullbacks": 4,
                "min_contraction": 0.6,
                "volume_dryup_threshold": 0.5,
                "breakout_volume_threshold": 1.5,
                "tight_range_threshold": 0.15
            }
        },
        "advanced_indicators": {
            "parameters": {
                "adx_period": 14,
                "cci_period": 20,
                "mfi_period": 14,
                "obv_smoothing": 10,
                "vpt_smoothing": 5,
                "bb_width_period": 20,
                "keltner_period": 20,
                "keltner_multiplier": 2.0,
                "swing_lookback": 20,
                "volume_breakout_multiplier": 1.5,
                "volatility_squeeze_period": 20
            }
        }
    }

def run_live_screener():
    """
    Run the live production screener.
    """
    logger.info("Starting Production Screener...")
    
    # Create sample data (replace with real data in production)
    stock_universe, market_data = create_sample_data()
    
    # Create configuration
    config = create_production_config()
    
    # Run the screener
    results, report = run_production_screener(
        stock_universe=stock_universe,
        market_data=market_data,
        config=config
    )
    
    # Display results
    logger.info("=== SCREENER RESULTS ===")
    logger.info(f"Total stocks screened: {report['summary']['total_stocks']}")
    logger.info(f"Buy recommendations: {report['summary']['buy_recommendations']}")
    logger.info(f"Hold recommendations: {report['summary']['hold_recommendations']}")
    logger.info(f"Avoid recommendations: {report['summary']['avoid_recommendations']}")
    logger.info(f"Average score: {report['summary']['avg_score']:.1f}")
    
    logger.info("\n=== TOP 10 PICKS ===")
    for i, pick in enumerate(report['top_picks'], 1):
        logger.info(f"{i:2d}. {pick['symbol']:12s} | Score: {pick['score']:5.1f} | "
                   f"Recommendation: {pick['recommendation']:4s} | Risk: {pick['risk_level']}")
    
    # Get top picks for portfolio construction
    screener = UnifiedProductionScreener(config)
    top_picks = screener.get_top_picks(results, max_picks=5, min_score=70.0)
    
    logger.info(f"\n=== PORTFOLIO CANDIDATES (Score >= 70) ===")
    for pick in top_picks:
        logger.info(f"{pick.symbol:12s} | Score: {pick.score:5.1f} | "
                   f"Risk: {pick.risk_level:6s} | Recommendation: {pick.recommendation}")
        
        # Log detailed signals for top picks
        logger.info(f"  Market Regime: {pick.signals.get('market_regime', {}).get('regime', 'UNKNOWN')}")
        logger.info(f"  VCP Pattern: {pick.signals.get('vcp_pattern', {}).get('is_vcp', False)}")
        logger.info(f"  RS Score: {pick.signals.get('relative_strength', {}).get('rsrs_score', 0):.2f}")
        logger.info(f"  Timeframe Confirmation: {pick.signals.get('timeframe_confirmation', {}).get('confirmation_score', 0):.2f}")
    
    return results, report

def integrate_with_existing_system():
    """
    Example of how to integrate with existing trading system.
    """
    logger.info("=== INTEGRATION EXAMPLE ===")
    
    # This is how you would integrate with your existing system:
    
    # 1. Load your real data
    # stock_universe = load_stock_data()  # Your data loading function
    # market_data = load_market_data()    # Your market data loading function
    
    # 2. Create configuration from your existing config
    # config = load_production_config()   # Your config loading function
    
    # 3. Run screener
    # results, report = run_production_screener(stock_universe, market_data, config)
    
    # 4. Get top picks for portfolio construction
    # screener = UnifiedProductionScreener(config)
    # top_picks = screener.get_top_picks(results, max_picks=10)
    
    # 5. Pass to portfolio construction
    # portfolio = construct_portfolio(top_picks)  # Your portfolio construction
    
    # 6. Generate orders
    # orders = generate_orders(portfolio)  # Your order generation
    
    logger.info("Integration points identified:")
    logger.info("1. Data loading functions")
    logger.info("2. Configuration management")
    logger.info("3. Portfolio construction")
    logger.info("4. Order generation")
    logger.info("5. Risk management")

if __name__ == "__main__":
    # Run the live screener
    results, report = run_live_screener()
    
    # Show integration example
    integrate_with_existing_system()
    
    logger.info("Production screener demo complete!")

