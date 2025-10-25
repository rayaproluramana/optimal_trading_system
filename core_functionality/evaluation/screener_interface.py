"""
Unified Screener Interface

This module provides a common interface that all screeners can use to generate
recommendations and evaluate them using the unified evaluation system.
"""

import pandas as pd
import numpy as np
import logging
from typing import Dict, List, Any, Optional, Tuple
from datetime import datetime
import pytz

from core_functionality.evaluation.eval_config import EvaluationConfig, create_eval_config_from_args
from core_functionality.evaluation.unified_eval import evaluate_signals, summarize_backtest, print_backtest_report
from core_functionality.market_regime import MarketRegimeDetector
from core_functionality.market_breadth import build_universe_df, compute_simple_breadth

logger = logging.getLogger(__name__)

class UnifiedScreenerInterface:
    """
    Unified interface for all screeners to generate recommendations
    and evaluate them using the same evaluation system.
    """
    
    def __init__(self, config: EvaluationConfig = None):
        self.config = config or EvaluationConfig()
        self.regime_detector = MarketRegimeDetector({})
    
    def generate_recommendations(self, market_data: Dict[str, pd.DataFrame], 
                                asof_date: datetime, screener_func=None, 
                                screener_kwargs: Dict[str, Any] = None) -> pd.DataFrame:
        """
        Generate recommendations using any screener function.
        
        Args:
            market_data: Dictionary of symbol -> DataFrame with price data
            asof_date: Date to generate recommendations for
            screener_func: Screener function to use (e.g., UnifiedProductionScreener)
            screener_kwargs: Additional arguments for the screener
        
        Returns:
            DataFrame with columns ['date', 'symbol', 'rec_type', 'score', 'price']
        """
        recommendations = []
        
        if screener_func is None:
            # Use default screener
            from core_functionality.unified_production_screener import UnifiedProductionScreener
            screener = UnifiedProductionScreener()
        else:
            screener = screener_func
        
        # Generate recommendations for each symbol
        for symbol, df in market_data.items():
            try:
                # Filter data up to asof_date
                df_filtered = df[df['date'] <= asof_date].copy()
                
                if len(df_filtered) == 0:
                    continue
                
                # Generate recommendation using the screener
                if hasattr(screener, 'analyze_stock'):
                    result = screener.analyze_stock(symbol, df_filtered, **screener_kwargs or {})
                    
                    if result and 'recommendation' in result:
                        recommendations.append({
                            'date': asof_date,
                            'symbol': symbol,
                            'rec_type': result['recommendation'],
                            'score': result.get('score', 0.0),
                            'price': df_filtered['close'].iloc[-1] if 'close' in df_filtered else 0.0
                        })
                
            except Exception as e:
                logger.error(f"Error generating recommendation for {symbol}: {e}")
                continue
        
        return pd.DataFrame(recommendations)
    
    def evaluate_recommendations(self, recommendations: pd.DataFrame, 
                               market_data: Dict[str, pd.DataFrame]) -> pd.DataFrame:
        """
        Evaluate recommendations using the unified evaluation system.
        
        Args:
            recommendations: DataFrame with recommendations
            market_data: Dictionary of symbol -> DataFrame with price data
        
        Returns:
            DataFrame with evaluation results
        """
        return evaluate_signals(recommendations, market_data, self.config)
    
    def run_backtest(self, market_data: Dict[str, pd.DataFrame], 
                    start_date: datetime, end_date: datetime,
                    screener_func=None, screener_kwargs: Dict[str, Any] = None) -> Dict[str, Any]:
        """
        Run a complete backtest using the unified system.
        
        Args:
            market_data: Dictionary of symbol -> DataFrame with price data
            start_date: Start date for backtest
            end_date: End date for backtest
            screener_func: Screener function to use
            screener_kwargs: Additional arguments for the screener
        
        Returns:
            Dictionary with backtest summary
        """
        all_evaluations = []
        
        # Generate trading dates
        trading_dates = pd.date_range(start=start_date, end=end_date, freq='D')
        
        for date in trading_dates:
            try:
                # Generate recommendations for this date
                recommendations = self.generate_recommendations(
                    market_data, date, screener_func, screener_kwargs
                )
                
                if len(recommendations) == 0:
                    continue
                
                # Evaluate recommendations
                evaluations = self.evaluate_recommendations(recommendations, market_data)
                
                if len(evaluations) > 0:
                    all_evaluations.append(evaluations)
                
            except Exception as e:
                logger.error(f"Error processing date {date}: {e}")
                continue
        
        if len(all_evaluations) == 0:
            return {"error": "No evaluations generated"}
        
        # Combine all evaluations
        combined_evaluations = pd.concat(all_evaluations, ignore_index=True)
        
        # Generate summary
        summary = summarize_backtest(combined_evaluations, self.config)
        
        return {
            'summary': summary,
            'evaluations': combined_evaluations
        }

def wire_screener_to_unified_eval(screener_class, config: EvaluationConfig = None):
    """
    Wire any screener class to use the unified evaluation system.
    
    Args:
        screener_class: Screener class to wire
        config: Evaluation configuration
    
    Returns:
        Wired screener class with unified evaluation methods
    """
    
    class WiredScreener(screener_class):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            self.unified_interface = UnifiedScreenerInterface(config)
        
        def evaluate_recommendations(self, recommendations: pd.DataFrame, 
                                   market_data: Dict[str, pd.DataFrame]) -> pd.DataFrame:
            """Evaluate recommendations using unified system."""
            return self.unified_interface.evaluate_recommendations(recommendations, market_data)
        
        def run_backtest(self, market_data: Dict[str, pd.DataFrame], 
                        start_date: datetime, end_date: datetime) -> Dict[str, Any]:
            """Run backtest using unified system."""
            return self.unified_interface.run_backtest(
                market_data, start_date, end_date, 
                screener_func=self.__class__, 
                screener_kwargs={'config': getattr(self, 'config', {})}
            )
    
    return WiredScreener

def create_unified_screener_from_args(args) -> UnifiedScreenerInterface:
    """
    Create a unified screener interface from command line arguments.
    
    Args:
        args: Parsed command line arguments
    
    Returns:
        UnifiedScreenerInterface instance
    """
    config = create_eval_config_from_args(args)
    return UnifiedScreenerInterface(config)

# Convenience functions for different screener types
def create_production_screener(config: EvaluationConfig = None) -> UnifiedScreenerInterface:
    """Create unified interface for production screener."""
    return UnifiedScreenerInterface(config)

def create_technical_screener(config: EvaluationConfig = None) -> UnifiedScreenerInterface:
    """Create unified interface for technical screener."""
    return UnifiedScreenerInterface(config)

def create_institutional_screener(config: EvaluationConfig = None) -> UnifiedScreenerInterface:
    """Create unified interface for institutional screener."""
    return UnifiedScreenerInterface(config)
