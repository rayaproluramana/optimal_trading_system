# core_functionality/vcp_pattern.py
import pandas as pd
import numpy as np
import logging
from typing import Dict, Any, List, Tuple, Optional
from datetime import datetime

logger = logging.getLogger(__name__)

class VCPPatternDetector:
    """Volatility Contraction Pattern (VCP) detection for explosive breakouts."""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.vcp_params = config.get("vcp_pattern", {}).get("parameters", {
            "trend_ma_long": 150,  # Long-term trend MA
            "trend_ma_medium": 200,  # Medium-term trend MA
            "min_pullbacks": 2,  # Minimum number of pullbacks
            "max_pullbacks": 4,  # Maximum number of pullbacks
            "min_contraction": 0.6,  # Minimum contraction ratio
            "volume_dryup_threshold": 0.5,  # Volume dry-up threshold
            "breakout_volume_threshold": 1.5,  # Breakout volume threshold
            "tight_range_threshold": 0.15  # Tight range threshold (15%)
        })
    
    def detect_stage2_uptrend(self, df: pd.DataFrame) -> bool:
        """
        Check if stock is in Stage 2 uptrend (above key moving averages).
        
        Args:
            df: DataFrame with OHLCV data
            
        Returns:
            True if in Stage 2 uptrend
        """
        if len(df) < self.vcp_params["trend_ma_long"]:
            return False
            
        # Calculate moving averages
        ma_long = df['close'].rolling(self.vcp_params["trend_ma_long"]).mean()
        ma_medium = df['close'].rolling(self.vcp_params["trend_ma_medium"]).mean()
        
        # Check if price is above both MAs
        current_price = df['close'].iloc[-1]
        current_ma_long = ma_long.iloc[-1]
        current_ma_medium = ma_medium.iloc[-1]
        
        # Also check if MAs are rising
        ma_long_slope = ma_long.pct_change(20).iloc[-1] if len(ma_long) > 20 else 0
        ma_medium_slope = ma_medium.pct_change(20).iloc[-1] if len(ma_medium) > 20 else 0
        
        stage2_uptrend = (
            current_price > current_ma_long and 
            current_price > current_ma_medium and
            ma_long_slope > 0 and
            ma_medium_slope > 0
        )
        
        return stage2_uptrend
    
    def identify_pullbacks(self, df: pd.DataFrame, lookback_days: int = 100) -> List[Dict[str, Any]]:
        """
        Identify pullbacks in the recent price action.
        
        Args:
            df: DataFrame with OHLCV data
            lookback_days: Number of days to look back
            
        Returns:
            List of pullback dictionaries
        """
        if len(df) < lookback_days:
            lookback_days = len(df)
            
        recent_data = df.tail(lookback_days).copy()
        
        # Find local highs and lows
        highs = recent_data['high'].rolling(5, center=True).max() == recent_data['high']
        lows = recent_data['low'].rolling(5, center=True).min() == recent_data['low']
        
        # Identify pullbacks (high -> low sequences)
        pullbacks = []
        in_pullback = False
        pullback_start = None
        
        for i in range(len(recent_data)):
            if highs.iloc[i] and not in_pullback:
                pullback_start = i
                in_pullback = True
            elif lows.iloc[i] and in_pullback and pullback_start is not None:
                # Calculate pullback depth
                start_price = recent_data['high'].iloc[pullback_start]
                end_price = recent_data['low'].iloc[i]
                depth = (start_price - end_price) / start_price
                
                pullbacks.append({
                    'start_idx': pullback_start,
                    'end_idx': i,
                    'start_price': start_price,
                    'end_price': end_price,
                    'depth': depth,
                    'start_date': recent_data['date'].iloc[pullback_start],
                    'end_date': recent_data['date'].iloc[i]
                })
                
                in_pullback = False
                pullback_start = None
        
        return pullbacks
    
    def check_volatility_contraction(self, pullbacks: List[Dict[str, Any]]) -> bool:
        """
        Check if pullbacks show volatility contraction pattern.
        
        Args:
            pullbacks: List of pullback dictionaries
            
        Returns:
            True if volatility is contracting
        """
        if len(pullbacks) < self.vcp_params["min_pullbacks"]:
            return False
            
        # Take the most recent pullbacks
        recent_pullbacks = pullbacks[-self.vcp_params["max_pullbacks"]:]
        
        if len(recent_pullbacks) < self.vcp_params["min_pullbacks"]:
            return False
        
        # Check if each pullback is shallower than the previous one
        depths = [pb['depth'] for pb in recent_pullbacks]
        
        # Calculate contraction ratio
        contraction_ratios = []
        for i in range(1, len(depths)):
            if depths[i-1] > 0:
                ratio = depths[i] / depths[i-1]
                contraction_ratios.append(ratio)
        
        # Check if contraction is sufficient
        avg_contraction = np.mean(contraction_ratios) if contraction_ratios else 1.0
        sufficient_contraction = avg_contraction <= self.vcp_params["min_contraction"]
        
        return sufficient_contraction
    
    def check_volume_dryup(self, df: pd.DataFrame, pullbacks: List[Dict[str, Any]]) -> bool:
        """
        Check if volume dried up during the final contraction.
        
        Args:
            df: DataFrame with OHLCV data
            pullbacks: List of pullback dictionaries
            
        Returns:
            True if volume dried up
        """
        if not pullbacks or 'volume' not in df.columns:
            return True  # Assume volume dry-up if no data
            
        # Get the most recent pullback
        latest_pullback = pullbacks[-1]
        
        # Calculate average volume during pullback
        pullback_data = df.iloc[latest_pullback['start_idx']:latest_pullback['end_idx']+1]
        pullback_volume = pullback_data['volume'].mean()
        
        # Calculate average volume before pullback
        pre_pullback_data = df.iloc[max(0, latest_pullback['start_idx']-20):latest_pullback['start_idx']]
        pre_pullback_volume = pre_pullback_data['volume'].mean()
        
        # Check if volume dried up
        volume_ratio = pullback_volume / pre_pullback_volume if pre_pullback_volume > 0 else 1.0
        volume_dryup = volume_ratio <= self.vcp_params["volume_dryup_threshold"]
        
        return volume_dryup
    
    def check_tight_range(self, df: pd.DataFrame, lookback_days: int = 20) -> bool:
        """
        Check if stock is in a tight trading range.
        
        Args:
            df: DataFrame with OHLCV data
            lookback_days: Number of days to check
            
        Returns:
            True if in tight range
        """
        if len(df) < lookback_days:
            return False
            
        recent_data = df.tail(lookback_days)
        
        # Calculate range as percentage of price
        high_price = recent_data['high'].max()
        low_price = recent_data['low'].min()
        current_price = recent_data['close'].iloc[-1]
        
        range_pct = (high_price - low_price) / current_price
        tight_range = range_pct <= self.vcp_params["tight_range_threshold"]
        
        return tight_range
    
    def detect_breakout_signal(self, df: pd.DataFrame) -> Dict[str, Any]:
        """
        Detect VCP breakout signal.
        
        Args:
            df: DataFrame with OHLCV data
            
        Returns:
            Dictionary with breakout signal details
        """
        # Safety nets: normalize case locally and enforce OHLCV contract
        df = df.rename(columns=str.lower)
        
        # Enforce minimal OHLCV contract, early
        for col in ("open", "high", "low", "close", "volume"):
            if col not in df.columns:
                raise KeyError(f"Missing '{col}'")
        
        # Accept either datetime index or 'date' column
        if "date" not in df.columns:
            if isinstance(df.index, pd.DatetimeIndex):
                df = df.reset_index().rename(columns={"index": "date"})
            else:
                raise KeyError("'date' column is required for VCP detection")
        df["date"] = pd.to_datetime(df["date"], utc=True, errors="raise")
        signal = {
            "vcp_detected": False,
            "breakout_signal": False,
            "confidence": 0.0,
            "entry_price": 0.0,
            "stop_loss": 0.0,
            "target_price": 0.0,
            "details": {}
        }
        
        try:
            # Check Stage 2 uptrend
            stage2_uptrend = self.detect_stage2_uptrend(df)
            if not stage2_uptrend:
                return signal
                
            signal["details"]["stage2_uptrend"] = True
            
            # Identify pullbacks
            pullbacks = self.identify_pullbacks(df)
            if len(pullbacks) < self.vcp_params["min_pullbacks"]:
                return signal
                
            signal["details"]["pullbacks_count"] = len(pullbacks)
            
            # Check volatility contraction
            volatility_contraction = self.check_volatility_contraction(pullbacks)
            if not volatility_contraction:
                return signal
                
            signal["details"]["volatility_contraction"] = True
            
            # Check volume dry-up
            volume_dryup = self.check_volume_dryup(df, pullbacks)
            if not volume_dryup:
                return signal
                
            signal["details"]["volume_dryup"] = True
            
            # Check tight range
            tight_range = self.check_tight_range(df)
            if not tight_range:
                return signal
                
            signal["details"]["tight_range"] = True
            
            # VCP pattern detected
            signal["vcp_detected"] = True
            
            # Check for breakout
            current_price = df['close'].iloc[-1]
            recent_high = df['high'].rolling(20).max().iloc[-1]
            
            # Breakout on high volume
            recent_volume = df['volume'].rolling(5).mean().iloc[-1]
            avg_volume = df['volume'].rolling(20).mean().iloc[-1]
            volume_surge = recent_volume / avg_volume if avg_volume > 0 else 1.0
            
            breakout_detected = (
                current_price > recent_high and 
                volume_surge >= self.vcp_params["breakout_volume_threshold"]
            )
            
            if breakout_detected:
                signal["breakout_signal"] = True
                signal["entry_price"] = current_price
                
                # Calculate stop loss (below recent low)
                recent_low = df['low'].rolling(20).min().iloc[-1]
                signal["stop_loss"] = recent_low * 0.98  # 2% below recent low
                
                # Calculate target (risk-reward ratio of 3:1)
                risk = current_price - signal["stop_loss"]
                signal["target_price"] = current_price + (risk * 3)
                
                # Calculate confidence
                confidence_factors = [
                    stage2_uptrend,
                    len(pullbacks) >= self.vcp_params["min_pullbacks"],
                    volatility_contraction,
                    volume_dryup,
                    tight_range,
                    volume_surge >= self.vcp_params["breakout_volume_threshold"]
                ]
                
                signal["confidence"] = sum(confidence_factors) / len(confidence_factors)
                
                signal["details"]["volume_surge"] = volume_surge
                signal["details"]["recent_high"] = recent_high
                signal["details"]["recent_low"] = recent_low
                
        except Exception as e:
            logger.error(f"VCP detection failed: {e}")
            
        return signal
    
    def apply_vcp_filter(self, signals: pd.DataFrame, price_data: Dict[str, pd.DataFrame]) -> pd.DataFrame:
        """
        Apply VCP pattern filter to trading signals.
        
        Args:
            signals: DataFrame with trading signals
            price_data: Dictionary of symbol -> price DataFrame
            
        Returns:
            Filtered signals DataFrame with VCP analysis
        """
        if signals.empty:
            return signals
            
        filtered_signals = signals.copy()
        
        # Add VCP analysis columns
        filtered_signals["vcp_detected"] = False
        filtered_signals["vcp_breakout"] = False
        filtered_signals["vcp_confidence"] = 0.0
        filtered_signals["vcp_entry_price"] = 0.0
        filtered_signals["vcp_stop_loss"] = 0.0
        filtered_signals["vcp_target_price"] = 0.0
        
        # Analyze each symbol
        for idx, row in filtered_signals.iterrows():
            symbol = row['symbol']
            
            if symbol in price_data and not price_data[symbol].empty:
                try:
                    vcp_signal = self.detect_breakout_signal(price_data[symbol])
                    
                    filtered_signals.at[idx, "vcp_detected"] = vcp_signal["vcp_detected"]
                    filtered_signals.at[idx, "vcp_breakout"] = vcp_signal["breakout_signal"]
                    filtered_signals.at[idx, "vcp_confidence"] = vcp_signal["confidence"]
                    filtered_signals.at[idx, "vcp_entry_price"] = vcp_signal["entry_price"]
                    filtered_signals.at[idx, "vcp_stop_loss"] = vcp_signal["stop_loss"]
                    filtered_signals.at[idx, "vcp_target_price"] = vcp_signal["target_price"]
                    
                except Exception as e:
                    logger.warning(f"VCP analysis failed for {symbol}: {e}")
        
        # Filter for VCP signals only if configured
        vcp_only = self.config.get("vcp_pattern", {}).get("vcp_only", False)
        if vcp_only:
            filtered_signals = filtered_signals[filtered_signals["vcp_detected"] == True]
            logger.info(f"VCP filter applied: {len(filtered_signals)} signals remain")
        
        return filtered_signals



