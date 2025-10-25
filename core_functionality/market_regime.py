# core_functionality/market_regime.py
import pandas as pd
import numpy as np
import logging
from typing import Dict, Any, Tuple, Optional
from datetime import datetime, timedelta

logger = logging.getLogger(__name__)

class MarketRegimeDetector:
    """Market regime and breadth analysis for strategic context."""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.breadth_thresholds = config.get("market_regime", {}).get("breadth_thresholds", {
            "breadth_thrust_min": 0.65,  # Minimum breadth for risk-on
            "advance_decline_min": 0.55,  # Minimum A/D ratio
            "volume_thrust_min": 1.5,  # Minimum volume surge
            "regime_lookback": 20  # Days to look back for regime
        })
    
    def calculate_breadth_thrust(self, market_data: pd.DataFrame) -> pd.Series:
        """
        Calculate Zweig Breadth Thrust indicator.
        
        Args:
            market_data: DataFrame with columns ['date', 'advances', 'declines', 'total_issues']
            
        Returns:
            Series with breadth thrust values
        """
        if market_data.empty:
            return pd.Series(dtype=float)
            
        # Calculate advance/decline ratio
        ad_ratio = market_data['advances'] / (market_data['advances'] + market_data['declines'])
        
        # Calculate 10-day exponential moving average of A/D ratio
        breadth_thrust = ad_ratio.ewm(span=10).mean()
        
        return breadth_thrust
    
    def calculate_advance_decline_line(self, market_data: pd.DataFrame) -> pd.Series:
        """
        Calculate Advance-Decline Line.
        
        Args:
            market_data: DataFrame with columns ['date', 'advances', 'declines']
            
        Returns:
            Series with A/D line values
        """
        if market_data.empty:
            return pd.Series(dtype=float)
            
        # Calculate net advances (advances - declines)
        net_advances = market_data['advances'] - market_data['declines']
        
        # Calculate cumulative A/D line
        ad_line = net_advances.cumsum()
        
        return ad_line
    
    def detect_market_regime(self, market_data: pd.DataFrame) -> Dict[str, Any]:
        """
        Detect current market regime based on breadth and momentum.
        
        Args:
            market_data: DataFrame with market-wide data
            
        Returns:
            Dictionary with regime analysis
        """
        if market_data.empty:
            return {
                "regime": "unknown",
                "confidence": 0.0,
                "breadth_thrust": 0.0,
                "ad_line_slope": 0.0,
                "volume_thrust": 0.0,
                "risk_on": False
            }
        
        # Calculate breadth indicators
        breadth_thrust = self.calculate_breadth_thrust(market_data)
        ad_line = self.calculate_advance_decline_line(market_data)
        
        # Calculate slopes
        ad_line_slope = ad_line.pct_change(5).iloc[-1] if len(ad_line) > 5 else 0.0
        
        # Calculate volume thrust (if volume data available)
        volume_thrust = 1.0
        if 'volume' in market_data.columns:
            recent_volume = market_data['volume'].rolling(5).mean().iloc[-1]
            avg_volume = market_data['volume'].rolling(20).mean().iloc[-1]
            volume_thrust = recent_volume / avg_volume if avg_volume > 0 else 1.0
        
        # Determine regime
        current_breadth = breadth_thrust.iloc[-1] if not breadth_thrust.empty else 0.0
        
        # Risk-on conditions
        breadth_ok = current_breadth >= self.breadth_thresholds["breadth_thrust_min"]
        ad_slope_ok = ad_line_slope >= 0.0
        volume_ok = volume_thrust >= self.breadth_thresholds["volume_thrust_min"]
        
        risk_on = breadth_ok and ad_slope_ok and volume_ok
        
        # Determine regime
        if risk_on:
            regime = "risk_on"
            confidence = min(1.0, (current_breadth + ad_line_slope + volume_thrust) / 3)
        elif current_breadth < 0.35:
            regime = "risk_off"
            confidence = 1.0 - current_breadth
        else:
            regime = "neutral"
            confidence = 0.5
        
        return {
            "regime": regime,
            "confidence": confidence,
            "breadth_thrust": current_breadth,
            "ad_line_slope": ad_line_slope,
            "volume_thrust": volume_thrust,
            "risk_on": risk_on,
            "timestamp": datetime.now().isoformat()
        }
    
    def apply_regime_filter(self, signals: pd.DataFrame, regime_data: Dict[str, Any]) -> pd.DataFrame:
        """
        Apply market regime filter to trading signals.
        
        Args:
            signals: DataFrame with trading signals
            regime_data: Market regime analysis
            
        Returns:
            Filtered signals DataFrame
        """
        if signals.empty:
            return signals
            
        filtered_signals = signals.copy()
        
        # Add regime context
        filtered_signals["market_regime"] = regime_data["regime"]
        filtered_signals["regime_confidence"] = regime_data["confidence"]
        
        # Apply regime-based filtering
        if regime_data["regime"] == "risk_off":
            # In risk-off mode, only allow defensive signals or reduce position sizes
            if "signal_strength" in filtered_signals.columns:
                filtered_signals["signal_strength"] *= 0.3  # Reduce signal strength
            logger.info("Risk-off regime detected - reducing signal strength")
            
        elif regime_data["regime"] == "risk_on":
            # In risk-on mode, enhance bullish signals
            if "signal_strength" in filtered_signals.columns:
                filtered_signals["signal_strength"] *= 1.2  # Enhance signal strength
            logger.info("Risk-on regime detected - enhancing signal strength")
        
        return filtered_signals


class BreadthDataLoader:
    """Load market breadth data for regime analysis."""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        
    def load_market_breadth_data(self, symbols: list, start_date: datetime, end_date: datetime) -> pd.DataFrame:
        """
        Load market breadth data (advances, declines, volume).
        
        Args:
            symbols: List of symbols to analyze
            start_date: Start date for analysis
            end_date: End date for analysis
            
        Returns:
            DataFrame with market breadth data
        """
        # This is a simplified implementation
        # In production, you would load actual market breadth data
        
        # For now, simulate breadth data based on individual stock performance
        try:
            # Load individual stock data
            from core_functionality.data_loader import load_price_data
            
            all_data = []
            for symbol in symbols[:50]:  # Limit to first 50 for breadth calculation
                try:
                    data = load_price_data(symbol, start_date, end_date)
                    if not data.empty:
                        data['symbol'] = symbol
                        all_data.append(data)
                except Exception as e:
                    logger.warning(f"Failed to load data for {symbol}: {e}")
                    continue
            
            if not all_data:
                return pd.DataFrame()
                
            combined_data = pd.concat(all_data, ignore_index=True)
            
            # Calculate daily advances/declines
            daily_stats = []
            for date in combined_data['date'].unique():
                day_data = combined_data[combined_data['date'] == date]
                
                advances = (day_data['returns'] > 0).sum()
                declines = (day_data['returns'] < 0).sum()
                total_issues = len(day_data)
                total_volume = day_data['volume'].sum() if 'volume' in day_data.columns else 0
                
                daily_stats.append({
                    'date': date,
                    'advances': advances,
                    'declines': declines,
                    'total_issues': total_issues,
                    'volume': total_volume
                })
            
            breadth_data = pd.DataFrame(daily_stats)
            breadth_data = breadth_data.sort_values('date').reset_index(drop=True)
            
            logger.info(f"Loaded breadth data: {len(breadth_data)} days, {len(symbols)} symbols")
            return breadth_data
            
        except Exception as e:
            logger.error(f"Failed to load market breadth data: {e}")
            return pd.DataFrame()



