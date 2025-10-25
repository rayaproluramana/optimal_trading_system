# core_functionality/strategic_overlays.py
import pandas as pd
import numpy as np
import logging
from typing import Dict, Any, List, Tuple, Optional
from datetime import datetime, timedelta

from .market_regime import MarketRegimeDetector, BreadthDataLoader
from .vcp_pattern import VCPPatternDetector
from .relative_strength import RelativeStrengthAnalyzer, BenchmarkDataLoader
from .multi_timeframe import MultiTimeframeAnalyzer

logger = logging.getLogger(__name__)

class StrategicOverlaySystem:
    """
    Master strategic overlay system that integrates all four key components:
    1. Market Breadth & Regime Context
    2. Advanced Breakout: Volatility Contraction Pattern (VCP)
    3. Relative Strength & Rotational Momentum
    4. Multi-Timeframe Confirmation
    """
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        
        # Initialize all analyzers
        self.regime_detector = MarketRegimeDetector(config)
        self.breadth_loader = BreadthDataLoader(config)
        self.vcp_detector = VCPPatternDetector(config)
        self.rs_analyzer = RelativeStrengthAnalyzer(config)
        self.benchmark_loader = BenchmarkDataLoader(config)
        self.mtf_analyzer = MultiTimeframeAnalyzer(config)
        
        # Strategic overlay parameters
        self.overlay_params = config.get("strategic_overlays", {}).get("parameters", {
            "enable_regime_filter": True,
            "enable_vcp_filter": True,
            "enable_rs_filter": True,
            "enable_mtf_filter": True,
            "min_confirmations": 2,  # Minimum number of overlays to confirm
            "regime_weight": 0.3,  # Weight for regime analysis
            "vcp_weight": 0.25,  # Weight for VCP analysis
            "rs_weight": 0.25,  # Weight for RS analysis
            "mtf_weight": 0.2,  # Weight for MTF analysis
            "benchmark_symbol": "NIFTY50"  # Default benchmark
        })
    
    def analyze_market_context(self, symbols: List[str], start_date: datetime, end_date: datetime) -> Dict[str, Any]:
        """
        Analyze market context using breadth and regime detection.
        
        Args:
            symbols: List of symbols to analyze
            start_date: Start date for analysis
            end_date: End date for analysis
            
        Returns:
            Dictionary with market context analysis
        """
        logger.info("Analyzing market context...")
        
        # Load market breadth data
        breadth_data = self.breadth_loader.load_market_breadth_data(symbols, start_date, end_date)
        
        if breadth_data.empty:
            logger.warning("No market breadth data available")
            return {
                "regime": "unknown",
                "confidence": 0.0,
                "breadth_data_available": False
            }
        
        # Detect market regime
        regime_analysis = self.regime_detector.detect_market_regime(breadth_data)
        
        logger.info(f"Market regime detected: {regime_analysis['regime']} (confidence: {regime_analysis['confidence']:.2f})")
        
        return regime_analysis
    
    def analyze_vcp_patterns(self, stock_data: Dict[str, pd.DataFrame]) -> pd.DataFrame:
        """
        Analyze VCP patterns for all stocks.
        
        Args:
            stock_data: Dictionary of symbol -> price DataFrame
            
        Returns:
            DataFrame with VCP analysis
        """
        logger.info("Analyzing VCP patterns...")
        
        vcp_results = []
        
        for symbol, df in stock_data.items():
            try:
                if df.empty:
                    continue
                
                vcp_signal = self.vcp_detector.detect_breakout_signal(df)
                
                vcp_results.append({
                    'symbol': symbol,
                    'date': df['date'].iloc[-1],
                    'vcp_detected': vcp_signal['vcp_detected'],
                    'vcp_breakout': vcp_signal['breakout_signal'],
                    'vcp_confidence': vcp_signal['confidence'],
                    'vcp_entry_price': vcp_signal['entry_price'],
                    'vcp_stop_loss': vcp_signal['stop_loss'],
                    'vcp_target_price': vcp_signal['target_price']
                })
                
            except Exception as e:
                logger.warning(f"VCP analysis failed for {symbol}: {e}")
                continue
        
        if not vcp_results:
            return pd.DataFrame()
        
        vcp_df = pd.DataFrame(vcp_results)
        
        vcp_count = vcp_df['vcp_detected'].sum()
        breakout_count = vcp_df['vcp_breakout'].sum()
        
        logger.info(f"VCP analysis complete: {vcp_count} VCP patterns detected, {breakout_count} breakouts")
        
        return vcp_df
    
    def analyze_relative_strength(self, stock_data: Dict[str, pd.DataFrame], 
                                start_date: datetime, end_date: datetime) -> pd.DataFrame:
        """
        Analyze relative strength for all stocks.
        
        Args:
            stock_data: Dictionary of symbol -> price DataFrame
            start_date: Start date for analysis
            end_date: End date for analysis
            
        Returns:
            DataFrame with RS analysis
        """
        logger.info("Analyzing relative strength...")
        
        # Load benchmark data
        benchmark_symbol = self.overlay_params["benchmark_symbol"]
        benchmark_data = self.benchmark_loader.load_benchmark_data(benchmark_symbol, start_date, end_date)
        
        if benchmark_data.empty:
            logger.warning(f"No benchmark data available for {benchmark_symbol}")
            return pd.DataFrame()
        
        # Analyze relative strength
        rs_analysis = self.rs_analyzer.analyze_relative_strength(stock_data, benchmark_data)
        
        if rs_analysis.empty:
            logger.warning("No relative strength analysis available")
            return pd.DataFrame()
        
        # Get rotation signals
        rotation_signals = self.rs_analyzer.get_rs_rotation_signals(rs_analysis)
        
        logger.info(f"RS analysis complete: {len(rs_analysis)} stocks analyzed")
        
        return rotation_signals
    
    def analyze_multi_timeframe(self, stock_data: Dict[str, pd.DataFrame]) -> pd.DataFrame:
        """
        Analyze multi-timeframe signals for all stocks.
        
        Args:
            stock_data: Dictionary of symbol -> price DataFrame
            
        Returns:
            DataFrame with multi-timeframe analysis
        """
        logger.info("Analyzing multi-timeframe signals...")
        
        mtf_analysis = self.mtf_analyzer.analyze_multi_timeframe(stock_data)
        
        if mtf_analysis.empty:
            logger.warning("No multi-timeframe analysis available")
            return pd.DataFrame()
        
        # Get alignment signals
        alignment_signals = self.mtf_analyzer.get_timeframe_alignment_signals(mtf_analysis)
        
        confirmed_count = mtf_analysis['overall_confirmation'].sum()
        logger.info(f"MTF analysis complete: {confirmed_count} stocks confirmed across timeframes")
        
        return alignment_signals
    
    def apply_strategic_overlays(self, signals: pd.DataFrame, stock_data: Dict[str, pd.DataFrame],
                               start_date: datetime, end_date: datetime) -> pd.DataFrame:
        """
        Apply all strategic overlays to trading signals.
        
        Args:
            signals: DataFrame with trading signals
            stock_data: Dictionary of symbol -> price DataFrame
            start_date: Start date for analysis
            end_date: End date for analysis
            
        Returns:
            DataFrame with strategic overlay analysis
        """
        logger.info("Applying strategic overlays...")
        
        if signals.empty:
            return signals
        
        # Start with original signals
        enhanced_signals = signals.copy()
        
        # 1. Market Regime Analysis
        if self.overlay_params["enable_regime_filter"]:
            try:
                symbols = list(stock_data.keys())
                regime_analysis = self.analyze_market_context(symbols, start_date, end_date)
                
                # Apply regime filter
                enhanced_signals = self.regime_detector.apply_regime_filter(enhanced_signals, regime_analysis)
                
                # Add regime context
                enhanced_signals['market_regime'] = regime_analysis['regime']
                enhanced_signals['regime_confidence'] = regime_analysis['confidence']
                
            except Exception as e:
                logger.error(f"Regime analysis failed: {e}")
        
        # 2. VCP Pattern Analysis
        if self.overlay_params["enable_vcp_filter"]:
            try:
                vcp_analysis = self.analyze_vcp_patterns(stock_data)
                
                if not vcp_analysis.empty:
                    # Merge VCP analysis
                    enhanced_signals = enhanced_signals.merge(
                        vcp_analysis[['symbol', 'vcp_detected', 'vcp_breakout', 'vcp_confidence']],
                        on='symbol',
                        how='left'
                    )
                    
                    # Apply VCP filter
                    enhanced_signals = self.vcp_detector.apply_vcp_filter(enhanced_signals, stock_data)
                
            except Exception as e:
                logger.error(f"VCP analysis failed: {e}")
        
        # 3. Relative Strength Analysis
        if self.overlay_params["enable_rs_filter"]:
            try:
                rs_analysis = self.analyze_relative_strength(stock_data, start_date, end_date)
                
                if not rs_analysis.empty:
                    # Apply RS filter
                    enhanced_signals = self.rs_analyzer.apply_rs_filter(enhanced_signals, rs_analysis)
                    
                    # Add RS context
                    rs_context = rs_analysis[['symbol', 'rs_percentile', 'rs_slope', 'rs_trend']]
                    enhanced_signals = enhanced_signals.merge(rs_context, on='symbol', how='left')
                
            except Exception as e:
                logger.error(f"RS analysis failed: {e}")
        
        # 4. Multi-Timeframe Analysis
        if self.overlay_params["enable_mtf_filter"]:
            try:
                mtf_analysis = self.analyze_multi_timeframe(stock_data)
                
                if not mtf_analysis.empty:
                    # Apply MTF filter
                    enhanced_signals = self.mtf_analyzer.apply_mtf_filter(enhanced_signals, mtf_analysis)
                    
                    # Add MTF context
                    mtf_context = mtf_analysis[['symbol', 'confirmation_strength', 'daily_trend', 'weekly_trend']]
                    enhanced_signals = enhanced_signals.merge(mtf_context, on='symbol', how='left')
                
            except Exception as e:
                logger.error(f"MTF analysis failed: {e}")
        
        # Calculate overall strategic score
        enhanced_signals = self._calculate_strategic_score(enhanced_signals)
        
        # Apply final strategic filter
        enhanced_signals = self._apply_strategic_filter(enhanced_signals)
        
        logger.info(f"Strategic overlays applied: {len(enhanced_signals)} signals remain (from {len(signals)})")
        
        return enhanced_signals
    
    def _calculate_strategic_score(self, signals: pd.DataFrame) -> pd.DataFrame:
        """Calculate overall strategic score based on all overlays."""
        if signals.empty:
            return signals
        
        # Initialize strategic score
        signals['strategic_score'] = 0.0
        
        # Regime score
        if 'regime_confidence' in signals.columns:
            regime_score = signals['regime_confidence'].fillna(0.0)
            signals['strategic_score'] += regime_score * self.overlay_params["regime_weight"]
        
        # VCP score
        if 'vcp_confidence' in signals.columns:
            vcp_score = signals['vcp_confidence'].fillna(0.0)
            signals['strategic_score'] += vcp_score * self.overlay_params["vcp_weight"]
        
        # RS score
        if 'rs_percentile' in signals.columns:
            rs_score = signals['rs_percentile'].fillna(0.0) / 100.0
            signals['strategic_score'] += rs_score * self.overlay_params["rs_weight"]
        
        # MTF score
        if 'confirmation_strength' in signals.columns:
            mtf_score = signals['confirmation_strength'].fillna(0.0)
            signals['strategic_score'] += mtf_score * self.overlay_params["mtf_weight"]
        
        return signals
    
    def _apply_strategic_filter(self, signals: pd.DataFrame) -> pd.DataFrame:
        """Apply final strategic filter based on confirmation count."""
        if signals.empty:
            return signals
        
        # Count confirmations
        confirmations = []
        
        if 'regime_confidence' in signals.columns:
            confirmations.append(signals['regime_confidence'] > 0.5)
        
        if 'vcp_detected' in signals.columns:
            confirmations.append(signals['vcp_detected'] == True)
        
        if 'rs_percentile' in signals.columns:
            confirmations.append(signals['rs_percentile'] >= 80)
        
        if 'confirmation_strength' in signals.columns:
            confirmations.append(signals['confirmation_strength'] > 0.5)
        
        if confirmations:
            # Count confirmations per signal
            confirmation_count = sum(confirmations)
            signals['confirmation_count'] = confirmation_count
            
            # Filter based on minimum confirmations
            min_confirmations = self.overlay_params["min_confirmations"]
            strategic_filtered = signals[confirmation_count >= min_confirmations]
            
            return strategic_filtered
        
        return signals
    
    def get_strategic_summary(self, enhanced_signals: pd.DataFrame) -> Dict[str, Any]:
        """
        Get strategic overlay summary statistics.
        
        Args:
            enhanced_signals: DataFrame with strategic overlay analysis
            
        Returns:
            Dictionary with summary statistics
        """
        if enhanced_signals.empty:
            return {
                "total_signals": 0,
                "strategic_signals": 0,
                "regime_distribution": {},
                "vcp_patterns": 0,
                "high_rs_count": 0,
                "mtf_confirmed": 0,
                "avg_strategic_score": 0.0
            }
        
        summary = {
            "total_signals": len(enhanced_signals),
            "strategic_signals": len(enhanced_signals),
            "avg_strategic_score": enhanced_signals['strategic_score'].mean() if 'strategic_score' in enhanced_signals.columns else 0.0
        }
        
        # Regime distribution
        if 'market_regime' in enhanced_signals.columns:
            summary["regime_distribution"] = enhanced_signals['market_regime'].value_counts().to_dict()
        
        # VCP patterns
        if 'vcp_detected' in enhanced_signals.columns:
            summary["vcp_patterns"] = enhanced_signals['vcp_detected'].sum()
        
        # High RS count
        if 'rs_percentile' in enhanced_signals.columns:
            summary["high_rs_count"] = (enhanced_signals['rs_percentile'] >= 80).sum()
        
        # MTF confirmed
        if 'confirmation_strength' in enhanced_signals.columns:
            summary["mtf_confirmed"] = (enhanced_signals['confirmation_strength'] > 0.5).sum()
        
        return summary



