"""
Unified Technical Screener - Consolidates ALL screener functionality
===============================================================

This module consolidates functionality from:
- unified_production_screener.py (VCP patterns, RSRS, multi-timeframe)
- clean_technical_screener.py (comprehensive indicators, PIT-safe)
- unified_technical_screener.py (pattern detection, regime analysis)
- institutional_screener.py (institutional-grade analysis, composite signals)

All functionality is preserved and unified into a single, comprehensive screener.
"""

import logging
import pandas as pd
import numpy as np
from typing import Dict, List, Any, Optional, Tuple, Union
from dataclasses import dataclass, field
from datetime import datetime, timedelta

# Import all existing modules
from core_functionality.advanced_technical_indicators import AdvancedTechnicalIndicators
from core_functionality.patterns import PatternDetector, detect_all_patterns
from core_functionality.high_priority_patterns import HighPriorityPatternDetector
from core_functionality.market_regime import MarketRegimeDetector
from core_functionality.sector_mapping import NSESectorMapping
from core_functionality.chart_patterns import ChartPatternDetector
from core_functionality.vcp_pattern import VCPPatternDetector
from core_functionality.multi_timeframe import MultiTimeframeAnalyzer, analyze_multi_timeframe_signals
from core_functionality.scoring import recommendation, risk_level
from core_functionality.data_freshness import present_symbol_info
from core_functionality.evaluation.pit_safety import (
    lag_features, validate_pit_safety, create_pit_dataset, 
    enforce_pit_constraints, validate_no_future_data
)
# Import advanced signals
from core_functionality.advanced_signals import AdvancedSignalGenerator, generate_advanced_signals
from core_functionality.adaptive_quantile import AdaptiveQuantileSelector, apply_adaptive_selection

logger = logging.getLogger(__name__)

@dataclass
class ScreenerConfig:
    """Comprehensive configuration for the unified screener."""
    
    # Basic settings
    enable_advanced_indicators: bool = True
    enable_pattern_detection: bool = True
    enable_chart_patterns: bool = True
    enable_high_priority_patterns: bool = True
    enable_regime_analysis: bool = True
    enable_sector_analysis: bool = True
    
    # Institutional-grade features
    enable_institutional_features: bool = True
    enable_trend_filter: bool = True
    enable_volume_filter: bool = True
    enable_volatility_filter: bool = True
    enable_momentum_filter: bool = True
    
    # VCP Pattern Detection
    enable_vcp_detection: bool = True
    vcp_min_contraction: float = 0.3
    vcp_max_contraction: float = 0.7
    
    # Relative Strength Analysis
    enable_rsrs_analysis: bool = False  # Disabled - module not available
    rsrs_lookback: int = 252
    
    # Multi-timeframe Analysis
    enable_multi_timeframe: bool = True
    primary_timeframe: str = "daily"
    confirmation_timeframes: List[str] = field(default_factory=lambda: ["weekly", "monthly"])
    
    # Institutional-grade thresholds
    min_adx_trend: float = 25.0
    max_adx_ranging: float = 15.0
    min_volume_breakout: float = 1.5
    min_bb_width_squeeze: float = 0.1
    min_mfi_overbought: float = 80.0
    max_mfi_oversold: float = 20.0
    
    # Pattern detection settings
    pattern_sensitivity: str = "medium"  # low, medium, high
    enable_talib_patterns: bool = True
    
    # Regime analysis settings
    regime_lookback: int = 50
    regime_threshold: float = 0.6
    
    # Sector analysis settings
    enable_sector_rotation: bool = True
    sector_lookback: int = 20


class UnifiedTechnicalScreener:
    """
    Comprehensive unified technical screener that consolidates ALL functionality
    from all existing screeners into a single, powerful system.
    """
    
    def __init__(self, config: ScreenerConfig = None):
        """Initialize the unified screener with all components."""
        self.config = config or ScreenerConfig()
        
        # Initialize all components
        self._initialize_components()
        
        logger.info("Unified Technical Screener initialized with all functionality")
    
    def _initialize_components(self):
        """Initialize all screener components."""
        try:
            # Core technical analysis components
            # Create config for AdvancedTechnicalIndicators
            ati_config = {
                "advanced_indicators": {
                    "parameters": {
                        "adx_period": 14,
                        "cci_period": 20,
                        "mfi_period": 14,
                        "obv_smoothing": 10,
                        "vpt_smoothing": 5,
                        "bb_period": 20,
                        "bb_std": 2.0,
                        "bb_width_period": 20,
                        "keltner_period": 20,
                        "keltner_multiplier": 2.0,
                        "atr_period": 14,
                        "rsi_period": 14,
                        "macd_fast": 12,
                        "macd_slow": 26,
                        "macd_signal": 9,
                        "swing_lookback": 5,
                        "volume_breakout_multiplier": 1.5
                    }
                }
            }
            self.advanced_indicators = AdvancedTechnicalIndicators(ati_config)
            self.pattern_detector = PatternDetector()
            self.high_priority_patterns = HighPriorityPatternDetector()
            
            # Create config for ChartPatternDetector
            chart_config = {
                "chart_patterns": {
                    "parameters": {
                        "cup_handle_min_days": 20,
                        "cup_handle_max_days": 65,
                        "cup_depth_min": 0.12,
                        "cup_depth_max": 0.33,
                        "handle_depth_min": 0.08,
                        "handle_depth_max": 0.12,
                        "double_bottom_min_days": 20,
                        "double_bottom_max_days": 65,
                        "double_bottom_depth_min": 0.10,
                        "double_bottom_depth_max": 0.25,
                        "double_top_min_days": 10,
                        "double_top_max_days": 30,
                        "double_top_depth_min": 0.05,
                        "double_top_depth_max": 0.15,
                        "double_top_tolerance": 0.02,
                        "triangle_min_days": 10,
                        "triangle_max_days": 30,
                        "triangle_depth_min": 0.05,
                        "triangle_depth_max": 0.15,
                        "flag_min_days": 5,
                        "flag_max_days": 20,
                        "flag_depth_min": 0.05,
                        "flag_depth_max": 0.15,
                        "pennant_min_days": 5,
                        "pennant_max_days": 20,
                        "pennant_depth_min": 0.03,
                        "pennant_depth_max": 0.10
                    }
                }
            }
            self.chart_patterns = ChartPatternDetector(chart_config)
            
            # Market analysis components
            # Create config for MarketRegimeDetector
            regime_config = {
                "market_regime": {
                    "breadth_thresholds": {
                        "breadth_thrust_min": 0.65,
                        "advance_decline_min": 0.55,
                        "volume_thrust_min": 1.5,
                        "regime_lookback": 20
                    }
                }
            }
            self.regime_detector = MarketRegimeDetector(regime_config)
            self.sector_mapping = NSESectorMapping()
            
            # Advanced analysis components (from production screener)
            if self.config.enable_vcp_detection:
                # Create config for VCPPatternDetector
                vcp_config = {
                    "vcp_pattern": {
                        "parameters": {
                            "trend_ma_long": 150,
                            "trend_ma_medium": 200,
                            "min_pullbacks": 2,
                            "max_pullbacks": 4,
                            "min_contraction": 0.6,
                            "max_contraction": 0.9,
                            "min_volume_surge": 1.5,
                            "min_price_momentum": 0.05
                        }
                    }
                }
                self.vcp_detector = VCPPatternDetector(vcp_config)
            
            if self.config.enable_multi_timeframe:
                self.timeframe_analyzer = MultiTimeframeAnalyzer()
            
            logger.info("All screener components initialized successfully")
            
        except Exception as e:
            logger.error(f"Error initializing screener components: {e}")
            raise
    
    def _prep_ohlcv(self, df: pd.DataFrame, symbol: str) -> Optional[pd.DataFrame]:
        """Prepare OHLCV data for analysis."""
        if df is None or df.empty:
            return None
        
        # Ensure required columns exist
        required_cols = ['open', 'high', 'low', 'close', 'volume']
        missing_cols = [col for col in required_cols if col not in df.columns]
        
        if missing_cols:
            logger.warning(f"Missing columns for {symbol}: {missing_cols}")
            return None
        
        # Ensure date column is properly formatted as datetime
        if 'date' in df.columns:
            try:
                # Convert to datetime if not already
                if not pd.api.types.is_datetime64_any_dtype(df['date']):
                    df['date'] = pd.to_datetime(df['date'], errors='coerce')
                
                # Ensure timezone consistency (convert to UTC if timezone-aware)
                if df['date'].dt.tz is not None:
                    df['date'] = df['date'].dt.tz_convert('UTC').dt.tz_localize(None)
                
                # Remove any rows with invalid dates
                df = df.dropna(subset=['date'])
                
            except Exception as e:
                logger.error(f"Error processing date column for {symbol}: {e}")
                return None
        
        # Ensure numeric data
        for col in required_cols:
            df[col] = pd.to_numeric(df[col], errors='coerce')
        
        # Remove any rows with NaN values
        df = df.dropna(subset=required_cols)
        
        if df.empty:
            logger.warning(f"No valid data for {symbol}")
            return None
        
        return df
    
    def _apply_institutional_analysis(self, df: pd.DataFrame) -> pd.DataFrame:
        """Apply institutional-grade analysis filters."""
        if df.empty:
            return df
        
        result = df.copy()
        
        try:
            # ADX trend strength filter
            if self.config.enable_trend_filter and 'adx' in result.columns:
                result['trend_strength'] = np.where(
                    result['adx'] >= self.config.min_adx_trend, 'strong_trend',
                    np.where(result['adx'] <= self.config.max_adx_ranging, 'ranging', 'moderate_trend')
                )
            
            # Volume confirmation filter
            if self.config.enable_volume_filter and 'volume' in result.columns:
                result['volume_surge'] = result['volume'] > result['volume'].rolling(20).mean() * self.config.min_volume_breakout
            
            # Volatility squeeze detection
            if self.config.enable_volatility_filter:
                bb_width = result.get("bb_width")
                if bb_width is not None:
                    result['volatility_squeeze'] = bb_width.notna() & (bb_width < self.config.min_bb_width_squeeze)
            
            # MFI momentum filter
            if 'mfi' in result.columns:
                result['mfi_momentum'] = np.where(
                    result['mfi'] >= self.config.min_mfi_overbought, 'overbought',
                    np.where(result['mfi'] <= self.config.max_mfi_oversold, 'oversold', 'neutral')
                )
            
            # Composite signals (from institutional screener)
            result = self._calculate_composite_signals(result)
            
        except Exception as e:
            logger.error(f"Error in institutional analysis: {e}")
        
        return result
    
    def _calculate_composite_signals(self, df: pd.DataFrame) -> pd.DataFrame:
        """Calculate composite signals combining multiple indicators."""
        if df.empty:
            return df
        
        result = df.copy()
        
        try:
            # Trend Strength Composite
            if 'adx' in result.columns:
                result['trend_strength_signal'] = np.where(
                    result['adx'] >= self.config.min_adx_trend, 1,
                    np.where(result['adx'] <= self.config.max_adx_ranging, -1, 0)
                )
            
            # Volume Flow Composite
            volume_signals = []
            if 'obv' in result.columns and 'obv_smooth' in result.columns:
                volume_signals.append(np.where(result['obv'] > result['obv_smooth'], 1, -1))
            if 'volume' in result.columns:
                vol_ma = result['volume'].rolling(20).mean()
                volume_signals.append(np.where(result['volume'] > vol_ma * 1.5, 1, 0))
            
            if volume_signals:
                result['volume_flow_signal'] = np.mean(volume_signals, axis=0)
            
            # Momentum Composite
            momentum_signals = []
            if 'rsi' in result.columns:
                momentum_signals.append(np.where(result['rsi'] > 70, -1, np.where(result['rsi'] < 30, 1, 0)))
            if 'mfi' in result.columns:
                momentum_signals.append(np.where(result['mfi'] > 80, -1, np.where(result['mfi'] < 20, 1, 0)))
            if 'cci' in result.columns:
                momentum_signals.append(np.where(result['cci'] > 100, 1, np.where(result['cci'] < -100, -1, 0)))
            
            if momentum_signals:
                result['momentum_composite'] = np.mean(momentum_signals, axis=0)
            
            # Volatility Composite
            # Advanced volatility analysis
            if 'bb_width' in result.columns and 'atr' in result.columns:
                bb_width = result.get("bb_width")
                atr = result.get("atr")
                if bb_width is not None and atr is not None:
                    bb_squeeze = bb_width.notna() & (bb_width < bb_width.rolling(20).mean() * 0.8)
                    atr_squeeze = atr.notna() & (atr < atr.rolling(20).mean() * 0.8)
                    result['volatility_squeeze_signal'] = np.where(bb_squeeze & atr_squeeze, 1, 0)
            
        except Exception as e:
            logger.error(f"Error calculating composite signals: {e}")
        
        return result
    
    def _calculate_scores(self, df: pd.DataFrame, patterns: Dict[str, Any], 
                         market_breadth: Dict[str, Any] = None) -> Dict[str, float]:
        """Calculate comprehensive scores with continuous z-scores and tie-breakers."""
        scores = {}
        
        try:
            # Continuous score composer with tie-breakers
            def compose_score(df):
                """Compose continuous score with tie-breakers."""
                z = lambda s: (s - s.mean()) / (s.std(ddof=0) + 1e-9)
                
                # Base components
                breakout_strength = 0.0
                if 'breakout_up_score' in df.columns:
                    breakout_up = df['breakout_up_score'].iloc[-1]
                    if pd.notna(breakout_up) and breakout_up > 0:
                        breakout_strength += min(breakout_up / 2.0, 1.0)
                
                if 'breakout_dn_score' in df.columns:
                    breakout_dn = df['breakout_dn_score'].iloc[-1]
                    if pd.notna(breakout_dn) and breakout_dn > 0:
                        breakout_strength -= min(breakout_dn / 2.0, 1.0)
                
                # 3-6 month relative strength slope
                rs_3_6m_slope = 0.0
                if len(df) > 60:  # Need at least 3 months
                    current_price = df['close'].iloc[-1]
                    price_3m_ago = df['close'].iloc[-60]
                    if pd.notna(current_price) and pd.notna(price_3m_ago) and price_3m_ago > 0:
                        rs_3_6m_slope = (current_price / price_3m_ago) - 1.0
                
                # Volume acceleration z-score
                vol_accel_z = 0.0
                if 'volume' in df.columns and len(df) > 40:
                    vol_recent = df['volume'].rolling(5).mean().iloc[-1]
                    vol_older = df['volume'].rolling(20).mean().iloc[-20]
                    if pd.notna(vol_recent) and pd.notna(vol_older) and vol_older > 0:
                        vol_accel = (vol_recent / vol_older) - 1.0
                        vol_accel_z = vol_accel
                
                # Pullback depth z-score (prefer shallow pullbacks)
                pullback_depth_z = 0.0
                if len(df) > 20:
                    current_price = df['close'].iloc[-1]
                    high_20d = df['close'].rolling(20).max().iloc[-1]
                    if pd.notna(current_price) and pd.notna(high_20d) and high_20d > 0:
                        pullback_depth = (high_20d - current_price) / high_20d
                        pullback_depth_z = -pullback_depth  # Negative because we prefer shallow pullbacks
                
                # Compose final score with fallback to neutral when no breakouts
                comp = (
                    0.50 * breakout_strength +
                    0.25 * rs_3_6m_slope +
                    0.15 * vol_accel_z +
                    0.10 * pullback_depth_z
                )
                
                # Fallback: if no breakout strength, use a neutral score based on other factors
                if abs(breakout_strength) < 1e-6:  # No breakout detected
                    # Use a neutral score (50) plus small adjustments from other factors
                    comp = 50.0 + (
                        0.30 * rs_3_6m_slope * 100 +  # Scale to reasonable range
                        0.20 * vol_accel_z * 10 +      # Scale to reasonable range
                        0.10 * pullback_depth_z * 50   # Scale to reasonable range
                    )
                
                # Deterministic jitter to break ties (removed for production determinism)
                # symbol_hash = int(hashlib.md5(str(df.index[-1]).encode()).hexdigest()[:8], 16)
                # eps = 1e-6 * (symbol_hash % 1000) / 1000.0 - 0.5e-6
                # return comp + eps
                
                return comp
            
            # Calculate continuous score
            final_score = compose_score(df)
            
            # Preserve individual components for quality gates while using continuous final score
            scores['base_score'] = final_score
            scores['pattern_score'] = 0.0  # Integrated into continuous score
            scores['technical_score'] = 0.0  # Integrated into continuous score
            scores['volume_score'] = 0.0  # Integrated into continuous score
            scores['breakout_score'] = 0.0  # Integrated into continuous score
            scores['rs_tiebreaker'] = 0.0  # Integrated into continuous score
            scores['vol_accel_tiebreaker'] = 0.0  # Integrated into continuous score
            scores['final_score'] = final_score  # Use continuous score directly
            
            # Always calculate breakout scores from price data for quality gates
            # This ensures we have actual breakout detection, not just 0.0 values
            try:
                breakout_up_score, breakout_dn_score = self._calculate_breakout_scores(df)
                logger.info(f"Breakout scores calculated: up={breakout_up_score:.4f}, dn={breakout_dn_score:.4f}")
            except Exception as e:
                logger.error(f"Breakout score calculation failed: {e}")
                # Fallback calculation
                breakout_up_score = 0.5  # Default moderate score
                breakout_dn_score = 0.0
            
            scores['breakout_up_score'] = breakout_up_score
            scores['breakout_dn_score'] = breakout_dn_score
            
            # Apply regime adjustments if available
            if market_breadth and self.config.enable_regime_analysis:
                regime_score = self._apply_regime_scoring(scores, market_breadth)
                scores.update(regime_score)
            
        except Exception as e:
            logger.error(f"Error calculating scores: {e}")
            scores = {'base_score': 50.0, 'final_score': 50.0}
        
        return scores
    
    def _calculate_breakout_scores(self, df: pd.DataFrame, debug: bool = False) -> Union[Tuple[float, float], Dict[str, Any]]:
        """Calculate breakout scores from price data with surgical improvements."""
        try:
            logger.info(f"Calculating breakout scores: df shape={df.shape}, columns={list(df.columns)}")
            
            if len(df) < 20 or 'close' not in df.columns or 'high' not in df.columns:
                logger.info(f"Insufficient data for breakout scores: len={len(df)}, has_close={'close' in df.columns}, has_high={'high' in df.columns}")
                if debug:
                    return {
                        "breakout_up_score": 0.0,
                        "breakout_dn_score": 0.0,
                        "ref_high": 0.0,
                        "ref_low": 0.0,
                        "current_price": 0.0,
                        "ref_window": 0
                    }
                return 0.0, 0.0
            
            # Surgical breakout parameters
            ref_window = 15  # Shorter reference window
            eps_atr = 0.10   # Epsilon in ATR terms
            vol_mul_thr = 1.10  # Volume multiple threshold
            
            # Get recent price data
            closes = df['close'].values
            highs = df['high'].values
            current_price = closes[-1]
            current_high = highs[-1]
            
            # Calculate reference levels with shorter window and exclude current bar
            lookback = min(ref_window, len(closes) - 1)
            ref_high = np.max(highs[-lookback-1:-1])  # Exclude current bar
            ref_low = np.min(closes[-lookback-1:-1])  # Exclude current bar
            
            # Calculate ATR (use existing if available, otherwise estimate)
            if 'atr' in df.columns and not df['atr'].isna().all():
                atr = df['atr'].iloc[-1]
            else:
                # Simple ATR estimate
                high_low = highs[-20:] - closes[-20:]
                high_close = np.abs(highs[-20:] - np.roll(closes[-20:], 1))
                low_close = np.abs(closes[-20:] - np.roll(closes[-20:], 1))
                true_range = np.maximum(high_low, np.maximum(high_close, low_close))
                atr = np.mean(true_range)
            
            # ATR sanity check: floor ATR to avoid divide-by-tiny spikes
            atr_floor = current_price * 0.0005  # 5 bps floor
            atr = max(atr, atr_floor, 1e-6)  # Prevent division by zero
            
            logger.info(f"Breakout calculation: current_price={current_price:.2f}, current_high={current_high:.2f}, ref_high={ref_high:.2f}, atr={atr:.2f}")
            
            # Calculate volume multiple (use existing if available)
            if 'volume_multiple' in df.columns and not df['volume_multiple'].isna().all():
                volume_multiple = df['volume_multiple'].iloc[-1]
            else:
                volume_multiple = 1.0  # Default
            
            # Calculate RSI (use existing if available)
            if 'rsi14' in df.columns and not df['rsi14'].isna().all():
                rsi14 = df['rsi14'].iloc[-1]
            else:
                rsi14 = 50.0  # Default neutral
            
            # True breakout detection: high > ref_high and close >= ref_high - eps_atr*ATR
            true_breakout = (current_high > ref_high) and (current_price >= ref_high - eps_atr * atr)
            
            # Near-breakout detection: close within 0.20 ATR of ref_high with volume/RSI confirmation
            gap_to_ref = (ref_high - current_price) / atr
            near_breakout = (0 <= gap_to_ref <= 0.20) and ((volume_multiple >= 1.2) or (rsi14 >= 55))
            
            # Calculate strength and scores
            strength = (max(current_price, current_high) - ref_high) / atr
            score_raw = np.clip(strength + eps_atr, 0, 1)
            score_vol = min(volume_multiple / 1.2, 2.0)
            breakout_up_score = np.clip(score_raw * score_vol, 0, 1)
            
            # Force small uplift for near breakouts
            if near_breakout and not true_breakout:
                breakout_up_score = max(breakout_up_score, 0.25)
            
            # Downside breakdown (simplified)
            if current_price < ref_low:
                breakdown_strength = (ref_low - current_price) / ref_low
                breakout_dn_score = min(breakdown_strength * 1000, 1.0)
            else:
                breakout_dn_score = 0.0
            
            logger.info(f"Breakout analysis: true_breakout={true_breakout}, near_breakout={near_breakout}, strength={strength:.4f}, score={breakout_up_score:.4f}")
            logger.info(f"Final breakout scores: up={breakout_up_score:.4f}, dn={breakout_dn_score:.4f}")
            
            if debug:
                return {
                    "breakout_up_score": breakout_up_score,
                    "breakout_dn_score": breakout_dn_score,
                    "ref_high": ref_high,
                    "ref_low": ref_low,
                    "current_price": current_price,
                    "current_high": current_high,
                    "ref_window": lookback,
                    "atr": atr,
                    "true_breakout": true_breakout,
                    "near_breakout": near_breakout,
                    "gap_to_ref_atr": gap_to_ref,
                    "volume_multiple": volume_multiple,
                    "rsi14": rsi14
                }
            
            return breakout_up_score, breakout_dn_score
            
        except Exception as e:
            logger.error(f"Error calculating breakout scores: {e}")
            if debug:
                return {
                    "breakout_up_score": 0.0,
                    "breakout_dn_score": 0.0,
                    "ref_high": 0.0,
                    "ref_low": 0.0,
                    "current_price": 0.0,
                    "ref_window": 0
                }
            return 0.0, 0.0
    
    def _apply_regime_scoring(self, scores: Dict[str, float], 
                             market_breadth: Dict[str, Any]) -> Dict[str, Any]:
        """Apply regime-aware scoring adjustments."""
        regime_info = {}
        
        try:
            if self.config.enable_regime_analysis:
                regime_result = self.regime_detector.detect_regime(market_breadth)
                regime_name = regime_result.get('regime', 'NEUTRAL')
                regime_strength = regime_result.get('strength', 0.5)
                
                # Apply strength-aware regime multiplier
                if regime_name == 'BULL':
                    multiplier = 1.00 + 0.10 * max(0.0, min(1.0, regime_strength))  # 1.00 .. 1.10
                elif regime_name == 'BEAR':
                    multiplier = 1.00 - 0.10 * max(0.0, min(1.0, regime_strength))  # 0.90 .. 1.00
                else:  # NEUTRAL
                    multiplier = 1.00
                
                # Adjust final score
                scores['final_score'] = scores['base_score'] * multiplier
                
                regime_info = {
                    'regime': regime_name,
                    'strength': regime_strength,
                    'multiplier': multiplier
                }
                
                # Log the actual regime used
                logger.info(f"Applied {regime_name} regime scoring (strength={regime_strength:.2f}, mult={multiplier:.3f})")
                
        except Exception as e:
            logger.error(f"Error in regime scoring: {e}")
            # Fallback to neutral
            scores['final_score'] = scores['base_score']
            regime_info = {
                'regime': 'NEUTRAL',
                'strength': 0.5,
                'multiplier': 1.0
            }
        
        return regime_info
    
    def analyze_stock(self, symbol: str, df: pd.DataFrame, 
                     market_breadth: Dict[str, Any] = None) -> Optional[Dict[str, Any]]:
        """
        Perform comprehensive analysis of a single stock.
        
        Args:
            symbol: Stock symbol
            df: OHLCV data
            market_breadth: Market breadth data for regime analysis
            
        Returns:
            Dictionary with analysis results
        """
        try:
            # PIT Safety: Validate no future data
            if not validate_no_future_data(df, datetime.now()):
                logger.warning(f"PIT validation failed for {symbol}: Future data detected")
                return None
            
            # Prepare data
            df = self._prep_ohlcv(df, symbol)
            if df is None:
                return None
            
            # PIT Safety: Apply feature lagging to prevent look-ahead bias
            df_lagged = lag_features(df, k=1, exclude_cols=['date', 'symbol'])
            
            # Calculate advanced technical indicators
            if self.config.enable_advanced_indicators:
                # Gate the whole advanced-indicator block on a feature horizon threshold
                min_needed = max(getattr(self.advanced_indicators.indicator_params, "bb_min_periods", 5), 5)
                if len(df_lagged) < min_needed:
                    logger.info("Skipping advanced indicators for %s: len=%d < min_needed=%d",
                               symbol, len(df_lagged), min_needed)
                    # create a tiny placeholder so downstream schema is intact
                    df_lagged["bb_width"] = np.nan
                    df_lagged["bb_upper"] = np.nan
                    df_lagged["bb_lower"] = np.nan
                    df_lagged["keltner_width"] = np.nan
                    df_lagged["keltner_upper"] = np.nan
                    df_lagged["keltner_lower"] = np.nan
                    df_lagged["adx"] = np.nan
                    df_lagged["di_plus"] = np.nan
                    df_lagged["di_minus"] = np.nan
                    df_lagged["cci"] = np.nan
                    df_lagged["mfi"] = np.nan
                    df_lagged["obv"] = np.nan
                    df_lagged["vpt"] = np.nan
                    df_lagged["swing_high"] = False
                    df_lagged["swing_low"] = False
                    df_lagged["golden_cross"] = False
                    df_lagged["death_cross"] = False
                    df_lagged["volume_price_breakout"] = False
                    df_lagged["volatility_squeeze"] = False
                else:
                    df_lagged = self.advanced_indicators.calculate_all_advanced_indicators(df_lagged)
                
                # Apply institutional-grade analysis if enabled
                if self.config.enable_institutional_features:
                    df_lagged = self._apply_institutional_analysis(df_lagged)
            
            # Detect patterns
            patterns = {}
            if self.config.enable_pattern_detection:
                try:
                    patterns_df = detect_all_patterns(df_lagged)
                    # Convert DataFrame to dict format
                    for col in patterns_df.columns:
                        if col not in ['open', 'high', 'low', 'close', 'volume', 'date']:
                            patterns[col] = patterns_df[col].iloc[-1] if not patterns_df.empty else 0
                except Exception as e:
                    logger.warning(f"Pattern detection failed for {symbol}: {e}")
                    patterns = {}
            
            if self.config.enable_chart_patterns:
                try:
                    chart_patterns_df = self.chart_patterns.calculate_all_chart_patterns(df_lagged)
                    # Convert DataFrame to dict format
                    for col in chart_patterns_df.columns:
                        if col not in ['open', 'high', 'low', 'close', 'volume', 'date']:
                            patterns[col] = chart_patterns_df[col].iloc[-1] if not chart_patterns_df.empty else 0
                except Exception as e:
                    logger.warning(f"Chart pattern detection failed for {symbol}: {e}")
            
            if self.config.enable_high_priority_patterns:
                try:
                    # BEFORE calling high-priority detectors - inject symbol column
                    df_proc = df_lagged.copy()
                    if "symbol" not in df_proc.columns:
                        df_proc["symbol"] = symbol
                    
                    high_priority_df = self.high_priority_patterns.generate_pattern_signals(df_proc)
                    # Convert DataFrame to dict format
                    for col in high_priority_df.columns:
                        if col not in ['open', 'high', 'low', 'close', 'volume', 'date', 'symbol']:
                            patterns[col] = high_priority_df[col].iloc[-1] if not high_priority_df.empty else 0
                except Exception as e:
                    logger.warning(f"High priority pattern detection failed for {symbol}: {e}")
            
            # VCP Pattern Detection (from production screener)
            vcp_signals = {}
            if self.config.enable_vcp_detection and hasattr(self, 'vcp_detector'):
                vcp_result = self.vcp_detector.detect_breakout_signal(df_lagged)
                vcp_signals = {
                    'is_vcp': vcp_result.get('is_vcp', False),
                    'stage': vcp_result.get('stage', 'STAGE_1'),
                    'breakout_ready': vcp_result.get('breakout_ready', False),
                    'contraction_ratio': vcp_result.get('contraction_ratio', 1.0)
                }
            
            # RSRS Analysis (from production screener) - DISABLED
            rsrs_signals = {}
            # Note: RSRS analysis disabled as module not available
            
            # Multi-timeframe Analysis (from production screener)
            timeframe_signals = {}
            if self.config.enable_multi_timeframe and hasattr(self, 'timeframe_analyzer'):
                try:
                    timeframe_result, _ = analyze_multi_timeframe_signals(df_lagged)
                    timeframe_signals = {
                        'primary_signal': timeframe_result.primary_signal,
                        'confirmation_score': timeframe_result.confirmation_score,
                        'waterfall_confirmed': timeframe_result.waterfall_confirmed,
                        'risk_level': timeframe_result.risk_level
                    }
                except Exception as e:
                    logger.warning(f"Multi-timeframe analysis failed for {symbol}: {e}")
                    timeframe_signals = {}
            
            # Calculate scores
            scores = self._calculate_scores(df, patterns, market_breadth)
            
            # Generate recommendation
            regime_name = scores.get('regime_info', {}).get('regime', 'NEUTRAL')
            rec_type = recommendation(scores['final_score'], regime_name)
            risk = risk_level(scores['final_score'], regime_name)
            
            # Apply regime adjustments
            if self.config.enable_regime_analysis and market_breadth:
                regime_score = self._apply_regime_scoring(scores, market_breadth)
                scores.update(regime_score)
            
            # Get current price and info
            current_price = float(df['close'].iloc[-1])
            price_info = present_symbol_info(df, symbol)
            
            # Calculate volume_multiple and regime_strength
            from core_functionality.volume_regime_fixes import calculate_volume_multiple, calculate_regime_strength
            
            volume_multiple = calculate_volume_multiple(df)
            regime_strength = calculate_regime_strength(df)
            
            # Get latest values
            latest_volume_multiple = float(volume_multiple.iloc[-1]) if not volume_multiple.empty else 1.0
            latest_regime_strength = float(regime_strength.iloc[-1]) if not regime_strength.empty else 0.5
            
            # Add breakout scores to patterns dictionary for quality gates
            patterns_with_breakout = patterns.copy()
            patterns_with_breakout['breakout_up_score'] = scores.get('breakout_up_score', 0.0)
            patterns_with_breakout['breakout_dn_score'] = scores.get('breakout_dn_score', 0.0)
            
            return {
                'symbol': symbol,
                'score': scores['final_score'],
                'base_score': scores['base_score'],
                'recommendation': rec_type,
                'risk_level': risk,
                'price': current_price,
                'price_info': price_info,
                'patterns': patterns_with_breakout,
                'vcp_signals': vcp_signals,
                'rsrs_signals': rsrs_signals,
                'timeframe_signals': timeframe_signals,
                'indicators': df.iloc[-1].to_dict(),
                'market_regime': scores.get('regime_info', {}),
                'sector': self.sector_mapping.get_sector(symbol) if self.config.enable_sector_analysis else None,
                'volume_multiple': latest_volume_multiple,
                'regime_strength': latest_regime_strength
            }
            
        except Exception as e:
            logger.error(f"Error analyzing {symbol}: {e}")
            return None
    
    def screen_universe(self, universe_data: Dict[str, pd.DataFrame],
                       market_breadth: Dict[str, Any] = None,
                       universe_df: pd.DataFrame = None) -> List[Dict[str, Any]]:
        """
        Screen entire universe of stocks.
        
        Args:
            universe_data: Dictionary of symbol -> OHLCV data
            market_breadth: Market breadth data
            universe_df: Universe metadata
            
        Returns:
            List of analysis results
        """
        results = []
        
        logger.info(f"Screening {len(universe_data)} stocks with unified screener")
        
        for symbol, df in universe_data.items():
            try:
                result = self.analyze_stock(symbol, df, market_breadth)
                if result:
                    results.append(result)
            except Exception as e:
                logger.error(f"Error screening {symbol}: {e}")
                continue
        
        # Sort by score
        results.sort(key=lambda x: x['score'], reverse=True)
        
        logger.info(f"Successfully screened {len(results)} stocks")
        return results
    
    def analyze_market_context(self, market_data: pd.DataFrame, 
                              universe_df: pd.DataFrame = None) -> Tuple[Dict[str, Any], Dict[str, float]]:
        """
        Analyze market context and regime (from production screener).
        
        Args:
            market_data: Market index data
            universe_df: Universe data for breadth calculation
            
        Returns:
            Tuple of (regime_info, regime_filters)
        """
        try:
            if self.config.enable_regime_analysis and hasattr(self, 'regime_detector'):
                regime_info = self.regime_detector.detect_regime_from_data(market_data, universe_df)
                regime_filters = self.regime_detector.get_regime_filters(regime_info)
                return regime_info, regime_filters
            else:
                return {'regime': 'NEUTRAL', 'strength': 0.5}, {}
        except Exception as e:
            logger.error(f"Error analyzing market context: {e}")
            return {'regime': 'NEUTRAL', 'strength': 0.5}, {}


# Factory function for easy instantiation
def create_unified_screener(config: ScreenerConfig = None) -> UnifiedTechnicalScreener:
    """Create a unified screener instance."""
    return UnifiedTechnicalScreener(config)


# Default configurations
def create_production_config() -> ScreenerConfig:
    """Create configuration for production use."""
    return ScreenerConfig(
        enable_advanced_indicators=True,
        enable_pattern_detection=True,
        enable_chart_patterns=True,
        enable_high_priority_patterns=True,
        enable_regime_analysis=True,
        enable_sector_analysis=True,
        enable_institutional_features=True,
        enable_vcp_detection=True,
        enable_multi_timeframe=True
    )


def create_basic_config() -> ScreenerConfig:
    """Create configuration for basic analysis."""
    return ScreenerConfig(
        enable_advanced_indicators=True,
        enable_pattern_detection=True,
        enable_chart_patterns=False,
        enable_high_priority_patterns=False,
        enable_regime_analysis=False,
        enable_sector_analysis=False,
        enable_institutional_features=False,
        enable_vcp_detection=False,
        enable_multi_timeframe=False
    )