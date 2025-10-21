# core_functionality/chart_patterns.py
import pandas as pd
import numpy as np
import logging
from typing import Dict, Any, List, Tuple, Optional
from datetime import datetime
from scipy.signal import find_peaks

logger = logging.getLogger(__name__)

def _pos(df: pd.DataFrame, ts) -> int:
    """Convert a Timestamp label to integer position."""
    loc = df.index.get_loc(ts)
    return loc if isinstance(loc, int) else int(loc.start)  # handle slices if any

def _slice_by_pos(df: pd.DataFrame, start_pos: int, end_pos: int):
    """Slice DataFrame by integer positions."""
    i, j = sorted((max(0, start_pos), min(len(df), end_pos)))
    return df.iloc[i:j]

class ChartPatternDetector:
    """Advanced chart pattern detection for institutional-grade analysis."""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.pattern_params = config.get("chart_patterns", {}).get("parameters", {
            "cup_handle_min_days": 20,
            "cup_handle_max_days": 65,
            "cup_depth_min": 0.12,
            "cup_depth_max": 0.33,
            "handle_depth_min": 0.03,
            "handle_depth_max": 0.12,
            "double_top_min_days": 10,
            "double_top_max_days": 40,
            "double_top_tolerance": 0.02,
            "triangle_min_days": 10,
            "triangle_max_days": 30,
            "flag_min_days": 5,
            "flag_max_days": 15,
            "flag_retracement_max": 0.5
        })
    
    def _bars_between(self, df: pd.DataFrame, i1: Any, i2: Any) -> int:
        """
        Calculate the number of bars between two indices.
        
        Args:
            df: DataFrame with datetime index
            i1: First index (can be index value or position)
            i2: Second index (can be index value or position)
            
        Returns:
            Number of bars between the indices
        """
        try:
            # Handle both index values and positions
            if isinstance(i1, (int, np.integer)):
                pos1 = i1
            else:
                pos1 = df.index.get_loc(i1)
                
            if isinstance(i2, (int, np.integer)):
                pos2 = i2
            else:
                pos2 = df.index.get_loc(i2)
            
            return int(pos2 - pos1)
        except Exception as e:
            logger.warning(f"Error calculating bars between {i1} and {i2}: {e}")
            return 0

    def detect_cup_and_handle(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Detect Cup and Handle pattern - classic continuation pattern.
        
        Args:
            df: DataFrame with OHLCV data
            
        Returns:
            DataFrame with cup and handle signals
        """
        if df.empty or len(df) < self.pattern_params["cup_handle_min_days"]:
            return df
        
        result = df.copy()
        result['cup_handle'] = 0
        result['cup_handle_stage'] = 'none'
        
        try:
            # Find local highs and lows
            highs = result['high'].rolling(5, center=True).max() == result['high']
            lows = result['low'].rolling(5, center=True).min() == result['low']
            
            high_indices = result[highs].index.tolist()
            low_indices = result[lows].index.tolist()
            
            # Look for cup pattern
            for i in range(len(high_indices) - 2):
                left_high_idx = high_indices[i]
                cup_bottom_idx = None
                right_high_idx = None
                
                # Find cup bottom (lowest point between left and right highs)
                for low_idx in low_indices:
                    if left_high_idx < low_idx < high_indices[i + 1]:
                        if cup_bottom_idx is None or result.loc[low_idx, 'low'] < result.loc[cup_bottom_idx, 'low']:
                            cup_bottom_idx = low_idx
                
                if cup_bottom_idx is None:
                    continue
                
                right_high_idx = high_indices[i + 1]
                
                # Calculate cup metrics
                left_high_price = result.loc[left_high_idx, 'high']
                cup_bottom_price = result.loc[cup_bottom_idx, 'low']
                right_high_price = result.loc[right_high_idx, 'high']
                
                cup_depth = (left_high_price - cup_bottom_price) / left_high_price
                # Calculate cup width in bars
                cup_width = self._bars_between(df, left_high_idx, right_high_idx)
                
                # Check cup validity
                if (self.pattern_params["cup_handle_min_days"] <= cup_width <= self.pattern_params["cup_handle_max_days"] and
                    self.pattern_params["cup_depth_min"] <= cup_depth <= self.pattern_params["cup_depth_max"]):
                    
                    # Look for handle pattern
                    handle_start_idx = right_high_idx
                    handle_end_idx = None
                    
                    # Find handle end (next significant low)
                    for j in range(i + 1, len(high_indices)):
                        if high_indices[j] > handle_start_idx:
                            handle_end_idx = high_indices[j]
                            break
                    
                    if handle_end_idx is None:
                        handle_end_idx = len(result) - 1
                    
                    # Calculate handle metrics
                    handle_start_price = result.loc[handle_start_idx, 'high']
                    handle_low_price = result.loc[handle_start_idx:handle_end_idx, 'low'].min()
                    handle_depth = (handle_start_price - handle_low_price) / handle_start_price
                    handle_width = self._bars_between(df, handle_start_idx, handle_end_idx)
                    
                    # Check handle validity
                    if (self.pattern_params["handle_depth_min"] <= handle_depth <= self.pattern_params["handle_depth_max"] and
                        handle_width <= self.pattern_params["cup_handle_max_days"]):
                        
                        # Mark cup and handle pattern
                        result.loc[left_high_idx:handle_end_idx, 'cup_handle'] = 1
                        result.loc[left_high_idx:cup_bottom_idx, 'cup_handle_stage'] = 'cup_left'
                        result.loc[cup_bottom_idx:right_high_idx, 'cup_handle_stage'] = 'cup_right'
                        result.loc[right_high_idx:handle_end_idx, 'cup_handle_stage'] = 'handle'
                        
                        # Calculate pattern strength
                        pattern_strength = (
                            (1 - cup_depth) * 0.4 +  # Deeper cups are stronger
                            (1 - handle_depth) * 0.3 +  # Shallower handles are stronger
                            min(1.0, cup_width / 30) * 0.3  # Optimal width
                        )
                        
                        result.loc[handle_end_idx, 'cup_handle_strength'] = pattern_strength
                        
        except Exception as e:
            logger.warning(f"Cup and handle detection failed: {e}")
        
        return result
    
    def detect_double_top_bottom(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Detect Double Top and Double Bottom patterns.
        
        Args:
            df: DataFrame with OHLCV data
            
        Returns:
            DataFrame with double top/bottom signals
        """
        if df.empty or len(df) < self.pattern_params["double_top_min_days"]:
            return df
        
        result = df.copy()
        result['double_top'] = 0
        result['double_bottom'] = 0
        result['double_pattern_strength'] = 0.0
        
        try:
            # Find local highs and lows
            highs = result['high'].rolling(5, center=True).max() == result['high']
            lows = result['low'].rolling(5, center=True).min() == result['low']
            
            high_indices = result[highs].index.tolist()
            low_indices = result[lows].index.tolist()
            
            # Detect double tops
            for i in range(len(high_indices) - 1):
                for j in range(i + 1, len(high_indices)):
                    first_high_idx = high_indices[i]
                    second_high_idx = high_indices[j]
                    
                    first_high_price = result.loc[first_high_idx, 'high']
                    second_high_price = result.loc[second_high_idx, 'high']
                    
                    # Check price similarity
                    price_diff = abs(first_high_price - second_high_price) / first_high_price
                    
                    # Check time separation in bars
                    time_diff = self._bars_between(df, first_high_idx, second_high_idx)
                    
                    if (price_diff <= self.pattern_params["double_top_tolerance"] and
                        self.pattern_params["double_top_min_days"] <= time_diff <= self.pattern_params["double_top_max_days"]):
                        
                        # Find the low between the two highs
                        between_lows = [idx for idx in low_indices if first_high_idx < idx < second_high_idx]
                        if between_lows:
                            lowest_low_idx = min(between_lows, key=lambda x: result.loc[x, 'low'])
                            lowest_low_price = result.loc[lowest_low_idx, 'low']
                            
                            # Calculate pattern strength
                            pattern_strength = (
                                (1 - price_diff) * 0.5 +  # Price similarity
                                min(1.0, time_diff / 20) * 0.3 +  # Time separation
                                (lowest_low_price / first_high_price) * 0.2  # Depth
                            )
                            
                            result.loc[first_high_idx:second_high_idx, 'double_top'] = 1
                            result.loc[second_high_idx, 'double_pattern_strength'] = pattern_strength
            
            # Detect double bottoms
            for i in range(len(low_indices) - 1):
                for j in range(i + 1, len(low_indices)):
                    first_low_idx = low_indices[i]
                    second_low_idx = low_indices[j]
                    
                    first_low_price = result.loc[first_low_idx, 'low']
                    second_low_price = result.loc[second_low_idx, 'low']
                    
                    # Check price similarity
                    price_diff = abs(first_low_price - second_low_price) / first_low_price
                    
                    # Check time separation in bars
                    time_diff = self._bars_between(df, first_low_idx, second_low_idx)
                    
                    if (price_diff <= self.pattern_params["double_top_tolerance"] and
                        self.pattern_params["double_top_min_days"] <= time_diff <= self.pattern_params["double_top_max_days"]):
                        
                        # Find the high between the two lows
                        between_highs = [idx for idx in high_indices if first_low_idx < idx < second_low_idx]
                        if between_highs:
                            highest_high_idx = max(between_highs, key=lambda x: result.loc[x, 'high'])
                            highest_high_price = result.loc[highest_high_idx, 'high']
                            
                            # Calculate pattern strength
                            pattern_strength = (
                                (1 - price_diff) * 0.5 +  # Price similarity
                                min(1.0, time_diff / 20) * 0.3 +  # Time separation
                                (first_low_price / highest_high_price) * 0.2  # Depth
                            )
                            
                            result.loc[first_low_idx:second_low_idx, 'double_bottom'] = 1
                            result.loc[second_low_idx, 'double_pattern_strength'] = pattern_strength
                            
        except Exception as e:
            logger.warning(f"Double top/bottom detection failed: {e}")
        
        return result
    
    def detect_triangles(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Detect Triangle patterns (Ascending, Descending, Symmetrical).
        
        Args:
            df: DataFrame with OHLCV data
            
        Returns:
            DataFrame with triangle signals
        """
        if df.empty or len(df) < self.pattern_params["triangle_min_days"]:
            return df
        
        result = df.copy()
        result['triangle_type'] = 'none'
        result['triangle_strength'] = 0.0
        
        try:
            # Find local highs and lows
            highs = result['high'].rolling(5, center=True).max() == result['high']
            lows = result['low'].rolling(5, center=True).min() == result['low']
            
            high_indices = result[highs].index.tolist()
            low_indices = result[lows].index.tolist()
            
            # Look for triangle patterns
            for i in range(len(high_indices) - 2):
                for j in range(len(low_indices) - 2):
                    # Get triangle points
                    high1_idx = high_indices[i]
                    low1_idx = low_indices[j]
                    
                    if low1_idx <= high1_idx:
                        continue
                    
                    # Find next high and low
                    high2_idx = None
                    low2_idx = None
                    
                    for k in range(i + 1, len(high_indices)):
                        if high_indices[k] > low1_idx:
                            high2_idx = high_indices[k]
                            break
                    
                    for k in range(j + 1, len(low_indices)):
                        if low_indices[k] > high1_idx:
                            low2_idx = low_indices[k]
                            break
                    
                    if high2_idx is None or low2_idx is None:
                        continue
                    
                    # Calculate triangle metrics
                    high1_price = result.loc[high1_idx, 'high']
                    low1_price = result.loc[low1_idx, 'low']
                    high2_price = result.loc[high2_idx, 'high']
                    low2_price = result.loc[low2_idx, 'low']
                    
                    # Check pattern validity in bars
                    pattern_width = self._bars_between(df, min(high1_idx, low1_idx), max(high2_idx, low2_idx))
                    
                    if (self.pattern_params["triangle_min_days"] <= pattern_width <= self.pattern_params["triangle_max_days"]):
                        
                        # Determine triangle type using bar counts
                        high_bars = self._bars_between(df, high1_idx, high2_idx)
                        low_bars = self._bars_between(df, low1_idx, low2_idx)
                        
                        high_slope = (high2_price - high1_price) / high_bars if high_bars > 0 else 0
                        low_slope = (low2_price - low1_price) / low_bars if low_bars > 0 else 0
                        
                        triangle_type = 'none'
                        pattern_strength = 0.0
                        
                        # Ascending triangle (flat top, rising bottom)
                        if abs(high_slope) < 0.001 and low_slope > 0.001:
                            triangle_type = 'ascending'
                            pattern_strength = min(1.0, low_slope * 100)
                        
                        # Descending triangle (falling top, flat bottom)
                        elif high_slope < -0.001 and abs(low_slope) < 0.001:
                            triangle_type = 'descending'
                            pattern_strength = min(1.0, abs(high_slope) * 100)
                        
                        # Symmetrical triangle (converging lines)
                        elif high_slope < -0.001 and low_slope > 0.001:
                            triangle_type = 'symmetrical'
                            pattern_strength = min(1.0, (abs(high_slope) + low_slope) * 50)
                        
                        if triangle_type != 'none':
                            start_idx = min(high1_idx, low1_idx)
                            end_idx = max(high2_idx, low2_idx)
                            
                            result.loc[start_idx:end_idx, 'triangle_type'] = triangle_type
                            result.loc[end_idx, 'triangle_strength'] = pattern_strength
                            
        except Exception as e:
            logger.warning(f"Triangle detection failed: {e}")
        
        return result
    
    def detect_flags_pennants(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Detect Flag and Pennant patterns - short-term continuation patterns.
        
        Args:
            df: DataFrame with OHLCV data
            
        Returns:
            DataFrame with flag/pennant signals
        """
        if df.empty or len(df) < self.pattern_params["flag_min_days"]:
            return df
        
        result = df.copy()
        result['flag_pattern'] = 0
        result['pennant_pattern'] = 0
        result['flag_pennant_strength'] = 0.0
        
        try:
            # Find significant moves (flagpoles)
            # Get flag_retracement_max with safe fallback
            flag_retracement_max = self.pattern_params.get("flag_retracement_max", 0.5)
            
            # Find significant moves (flagpoles)
            price_change = result['close'].pct_change(5)
            significant_moves = abs(price_change) > 0.05  # 5% move
            
            move_indices = result[significant_moves].index.tolist()
            
            for i in range(len(move_indices) - 1):
                move_start_idx = move_indices[i]
                move_end_idx = move_indices[i + 1]
                
                # Check if this is a significant move
                move_price_change = (result.loc[move_end_idx, 'close'] - result.loc[move_start_idx, 'close']) / result.loc[move_start_idx, 'close']
                
                if abs(move_price_change) < 0.05:
                    continue
                
                # Look for consolidation after the move
                consolidation_start_pos = _pos(result, move_end_idx)
                consolidation_end_pos = None
                
                # Find end of consolidation (next significant move or end of data)
                for j in range(i + 1, len(move_indices)):
                    if move_indices[j] > move_end_idx:
                        consolidation_end_pos = _pos(result, move_indices[j])
                        break
                
                if consolidation_end_pos is None:
                    consolidation_end_pos = len(result) - 1
                
                consolidation_width = self._bars_between(df, consolidation_start_pos, consolidation_end_pos)
                
                if (self.pattern_params["flag_min_days"] <= consolidation_width <= self.pattern_params["flag_max_days"]):
                    
                    # Analyze consolidation pattern using iloc for integer positions
                    consolidation_data = _slice_by_pos(result, consolidation_start_pos, consolidation_end_pos + 1)
                    
                    # Calculate retracement
                    move_high = result.loc[move_start_idx:move_end_idx, 'high'].max()
                    move_low = result.loc[move_start_idx:move_end_idx, 'low'].min()
                    consolidation_high = consolidation_data['high'].max()
                    consolidation_low = consolidation_data['low'].min()
                    
                    if move_price_change > 0:  # Bullish move
                        retracement = (move_high - consolidation_low) / (move_high - move_low)
                        
                        if retracement <= flag_retracement_max:
                            # Initialize pattern strength
                            pattern_strength = 0.0
                            
                            # Check if it's a flag (parallel lines) or pennant (converging lines)
                            high_slope = consolidation_data['high'].rolling(3).mean().diff().mean()
                            low_slope = consolidation_data['low'].rolling(3).mean().diff().mean()
                            
                            if abs(high_slope) < 0.001 and abs(low_slope) < 0.001:
                                # Flag pattern
                                flag_col_idx = result.columns.get_loc('flag_pattern')
                                for pos in range(consolidation_start_pos, consolidation_end_pos + 1):
                                    result.iloc[pos, flag_col_idx] = 1
                                pattern_strength = 1 - retracement
                            elif high_slope < -0.001 and low_slope > 0.001:
                                # Pennant pattern
                                pennant_col_idx = result.columns.get_loc('pennant_pattern')
                                for pos in range(consolidation_start_pos, consolidation_end_pos + 1):
                                    result.iloc[pos, pennant_col_idx] = 1
                                pattern_strength = 1 - retracement
                            
                            result.iloc[consolidation_end_pos, result.columns.get_loc('flag_pennant_strength')] = pattern_strength
                    
                    else:  # Bearish move
                        retracement = (consolidation_high - move_low) / (move_high - move_low)
                        
                        if retracement <= flag_retracement_max:
                            # Initialize pattern strength
                            pattern_strength = 0.0
                            
                            # Check if it's a flag or pennant
                            high_slope = consolidation_data['high'].rolling(3).mean().diff().mean()
                            low_slope = consolidation_data['low'].rolling(3).mean().diff().mean()
                            
                            if abs(high_slope) < 0.001 and abs(low_slope) < 0.001:
                                # Flag pattern
                                flag_col_idx = result.columns.get_loc('flag_pattern')
                                for pos in range(consolidation_start_pos, consolidation_end_pos + 1):
                                    result.iloc[pos, flag_col_idx] = 1
                                pattern_strength = 1 - retracement
                            elif high_slope < -0.001 and low_slope > 0.001:
                                # Pennant pattern
                                pennant_col_idx = result.columns.get_loc('pennant_pattern')
                                for pos in range(consolidation_start_pos, consolidation_end_pos + 1):
                                    result.iloc[pos, pennant_col_idx] = 1
                                pattern_strength = 1 - retracement
                            
                            result.iloc[consolidation_end_pos, result.columns.get_loc('flag_pennant_strength')] = pattern_strength
                            
        except Exception as e:
            logger.warning(f"Flag/pennant detection failed: {e}")
        
        return result
    
    def detect_advanced_candlestick_patterns(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Detect advanced candlestick patterns.
        
        Args:
            df: DataFrame with OHLCV data
            
        Returns:
            DataFrame with advanced candlestick signals
        """
        if df.empty or len(df) < 3:
            return df
        
        result = df.copy()
        
        # Initialize pattern columns
        result['morning_star'] = 0
        result['evening_star'] = 0
        result['three_white_soldiers'] = 0
        result['three_black_crows'] = 0
        result['harami_bullish'] = 0
        result['harami_bearish'] = 0
        
        try:
            # Calculate candle metrics
            result['body_size'] = abs(result['close'] - result['open'])
            result['upper_shadow'] = result['high'] - result[['open', 'close']].max(axis=1)
            result['lower_shadow'] = result[['open', 'close']].min(axis=1) - result['low']
            result['total_range'] = result['high'] - result['low']
            
            # Body and shadow ratios
            result['body_ratio'] = result['body_size'] / result['total_range']
            result['upper_shadow_ratio'] = result['upper_shadow'] / result['total_range']
            result['lower_shadow_ratio'] = result['lower_shadow'] / result['total_range']
            
            # Detect Morning Star (3-candle bullish reversal)
            for i in range(2, len(result)):
                # First candle: bearish
                if (result.iloc[i-2]['close'] < result.iloc[i-2]['open'] and
                    result.iloc[i-2]['body_ratio'] > 0.6):
                    
                    # Second candle: small body (star)
                    if (result.iloc[i-1]['body_ratio'] < 0.3 and
                        result.iloc[i-1]['total_range'] < result.iloc[i-2]['total_range'] * 0.8):
                        
                        # Third candle: bullish
                        if (result.iloc[i]['close'] > result.iloc[i]['open'] and
                            result.iloc[i]['body_ratio'] > 0.6 and
                            result.iloc[i]['close'] > (result.iloc[i-2]['open'] + result.iloc[i-2]['close']) / 2):
                            
                            result.iloc[i, result.columns.get_loc('morning_star')] = 1
            
            # Detect Evening Star (3-candle bearish reversal)
            for i in range(2, len(result)):
                # First candle: bullish
                if (result.iloc[i-2]['close'] > result.iloc[i-2]['open'] and
                    result.iloc[i-2]['body_ratio'] > 0.6):
                    
                    # Second candle: small body (star)
                    if (result.iloc[i-1]['body_ratio'] < 0.3 and
                        result.iloc[i-1]['total_range'] < result.iloc[i-2]['total_range'] * 0.8):
                        
                        # Third candle: bearish
                        if (result.iloc[i]['close'] < result.iloc[i]['open'] and
                            result.iloc[i]['body_ratio'] > 0.6 and
                            result.iloc[i]['close'] < (result.iloc[i-2]['open'] + result.iloc[i-2]['close']) / 2):
                            
                            result.iloc[i, result.columns.get_loc('evening_star')] = 1
            
            # Detect Three White Soldiers (3 consecutive bullish candles)
            for i in range(2, len(result)):
                if (result.iloc[i-2]['close'] > result.iloc[i-2]['open'] and
                    result.iloc[i-1]['close'] > result.iloc[i-1]['open'] and
                    result.iloc[i]['close'] > result.iloc[i]['open'] and
                    result.iloc[i-2]['body_ratio'] > 0.6 and
                    result.iloc[i-1]['body_ratio'] > 0.6 and
                    result.iloc[i]['body_ratio'] > 0.6 and
                    result.iloc[i-1]['open'] > result.iloc[i-2]['close'] and
                    result.iloc[i]['open'] > result.iloc[i-1]['close']):
                    
                    result.iloc[i, result.columns.get_loc('three_white_soldiers')] = 1
            
            # Detect Three Black Crows (3 consecutive bearish candles)
            for i in range(2, len(result)):
                if (result.iloc[i-2]['close'] < result.iloc[i-2]['open'] and
                    result.iloc[i-1]['close'] < result.iloc[i-1]['open'] and
                    result.iloc[i]['close'] < result.iloc[i]['open'] and
                    result.iloc[i-2]['body_ratio'] > 0.6 and
                    result.iloc[i-1]['body_ratio'] > 0.6 and
                    result.iloc[i]['body_ratio'] > 0.6 and
                    result.iloc[i-1]['open'] < result.iloc[i-2]['close'] and
                    result.iloc[i]['open'] < result.iloc[i-1]['close']):
                    
                    result.iloc[i, result.columns.get_loc('three_black_crows')] = 1
            
            # Detect Harami patterns (inside bars)
            for i in range(1, len(result)):
                # Bullish Harami
                if (result.iloc[i-1]['close'] < result.iloc[i-1]['open'] and  # Previous bearish
                    result.iloc[i]['close'] > result.iloc[i]['open'] and  # Current bullish
                    result.iloc[i]['high'] < result.iloc[i-1]['high'] and  # Inside high
                    result.iloc[i]['low'] > result.iloc[i-1]['low']):  # Inside low
                    
                    result.iloc[i, result.columns.get_loc('harami_bullish')] = 1
                
                # Bearish Harami
                if (result.iloc[i-1]['close'] > result.iloc[i-1]['open'] and  # Previous bullish
                    result.iloc[i]['close'] < result.iloc[i]['open'] and  # Current bearish
                    result.iloc[i]['high'] < result.iloc[i-1]['high'] and  # Inside high
                    result.iloc[i]['low'] > result.iloc[i-1]['low']):  # Inside low
                    
                    result.iloc[i, result.columns.get_loc('harami_bearish')] = 1
            
            # Clean up intermediate columns
            result = result.drop(columns=['body_size', 'upper_shadow', 'lower_shadow', 'total_range',
                                        'body_ratio', 'upper_shadow_ratio', 'lower_shadow_ratio'])
            
        except Exception as e:
            logger.warning(f"Advanced candlestick pattern detection failed: {e}")
        
        return result
    
    def calculate_all_chart_patterns(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Calculate all chart patterns.
        
        Args:
            df: DataFrame with OHLCV data
            
        Returns:
            DataFrame with all chart patterns
        """
        if df.empty:
            return df
        
        result = df.copy()
        
        try:
            # Calculate all patterns
            result = self.detect_cup_and_handle(result)
            result = self.detect_double_top_bottom(result)
            result = self.detect_triangles(result)
            result = self.detect_flags_pennants(result)
            result = self.detect_advanced_candlestick_patterns(result)
            
            logger.info(f"Calculated chart patterns: {len(result.columns)} columns")
            
        except Exception as e:
            logger.error(f"Failed to calculate chart patterns: {e}")
        
        return result



