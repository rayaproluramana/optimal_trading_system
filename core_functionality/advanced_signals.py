#!/usr/bin/env python3
"""
Advanced Signal Components
==========================

Drop-in signals for transforming "stable but wrong" -> "stable and right"
Implements surgical signal improvements for 2024 market conditions.

Signals implemented:
1. Z-Breakout × Relative Strength (trend-friendly)
2. Squeeze-and-Release (BB/Keltner)
3. VCP/Contraction Quality (Minervini-style)
4. Anchored VWAP Flip
5. Momentum 12-1 (cross-sectional backbone)
6. Mean-Reversion RSI2 overlay (short-hold)
"""

import logging
import pandas as pd
import numpy as np
from typing import Dict, List, Optional, Tuple, Any
import warnings
from scipy import stats

warnings.filterwarnings("ignore")
logger = logging.getLogger(__name__)


class AdvancedSignalGenerator:
    """Generate advanced trading signals for improved edge detection."""
    
    def __init__(self, lookback_days: int = 252):
        """
        Initialize the advanced signal generator.
        
        Args:
            lookback_days: Lookback period for calculations
        """
        self.lookback_days = lookback_days
        logger.info(f"AdvancedSignalGenerator initialized with {lookback_days} day lookback")
    
    def calculate_z_breakout_rs(self, df: pd.DataFrame, sector_data: Optional[pd.DataFrame] = None) -> pd.Series:
        """
        Calculate Z-Breakout × Relative Strength signal (trend-friendly).
        
        z_breakout = (Close − DonchianHigh(20)) / ATR(20)
        rs_sector = rank(Close / SectorIndex, 100d) or rank of 100-day return vs sector
        Signal = z_breakout * rs_sector
        
        Args:
            df: DataFrame with OHLCV data
            sector_data: Optional sector index data for relative strength
            
        Returns:
            Series with Z-Breakout × RS signal
        """
        logger.info("Calculating Z-Breakout × Relative Strength signal")
        
        try:
            # Calculate Donchian High (20-day)
            donchian_high = df['high'].rolling(20).max()
            
            # Calculate ATR(20)
            high_low = df['high'] - df['low']
            high_close = np.abs(df['high'] - df['close'].shift(1))
            low_close = np.abs(df['low'] - df['close'].shift(1))
            true_range = np.maximum(high_low, np.maximum(high_close, low_close))
            atr_20 = true_range.rolling(20).mean()
            
            # Calculate Z-Breakout
            z_breakout = (df['close'] - donchian_high) / atr_20
            
            # Calculate Relative Strength
            if sector_data is not None and 'close' in sector_data.columns:
                # Use sector index for relative strength
                rs_ratio = df['close'] / sector_data['close']
                rs_sector = rs_ratio.rolling(100).rank(pct=True)
            else:
                # Use 100-day return rank as proxy
                returns_100d = df['close'].pct_change(100)
                rs_sector = returns_100d.rolling(100).rank(pct=True)
            
            # Combine signals
            signal = z_breakout * rs_sector
            
            logger.info(f"Z-Breakout × RS signal calculated: mean={signal.mean():.3f}, std={signal.std():.3f}")
            return signal
            
        except Exception as e:
            logger.error(f"Error calculating Z-Breakout × RS signal: {e}")
            return pd.Series(index=df.index, dtype=float)
    
    def calculate_squeeze_release(self, df: pd.DataFrame) -> pd.Series:
        """
        Calculate Squeeze-and-Release signal (BB/Keltner).
        
        bb_width_pct = pct_rank(BollingerWidth(20))
        Trigger when bb_width_pct ≤ 20% AND Close > DonchianHigh(20)
        Score = z_breakout + 0.5 * pct_rank(Up/Down Volume Ratio, 20d)
        
        Args:
            df: DataFrame with OHLCV data
            
        Returns:
            Series with Squeeze-and-Release signal
        """
        logger.info("Calculating Squeeze-and-Release signal")
        
        try:
            # Calculate Bollinger Bands
            bb_mean = df['close'].rolling(20).mean()
            bb_std = df['close'].rolling(20).std()
            bb_upper = bb_mean + (2 * bb_std)
            bb_lower = bb_mean - (2 * bb_std)
            bb_width = bb_upper - bb_lower
            
            # Calculate Bollinger Width percentile rank
            bb_width_pct = bb_width.rolling(100).rank(pct=True)
            
            # Calculate Donchian High
            donchian_high = df['high'].rolling(20).max()
            
            # Calculate ATR for z_breakout
            high_low = df['high'] - df['low']
            high_close = np.abs(df['high'] - df['close'].shift(1))
            low_close = np.abs(df['low'] - df['close'].shift(1))
            true_range = np.maximum(high_low, np.maximum(high_close, low_close))
            atr_20 = true_range.rolling(20).mean()
            z_breakout = (df['close'] - donchian_high) / atr_20
            
            # Calculate Up/Down Volume Ratio
            price_change = df['close'].diff()
            up_volume = df['volume'].where(price_change > 0, 0)
            down_volume = df['volume'].where(price_change < 0, 0)
            up_down_ratio = up_volume.rolling(20).sum() / (down_volume.rolling(20).sum() + 1e-8)
            up_down_ratio_pct = up_down_ratio.rolling(100).rank(pct=True)
            
            # Squeeze condition: bb_width_pct ≤ 20% AND Close > DonchianHigh(20)
            squeeze_condition = (bb_width_pct <= 0.20) & (df['close'] > donchian_high)
            
            # Calculate signal
            signal = z_breakout + 0.5 * up_down_ratio_pct
            signal = signal.where(squeeze_condition, 0)
            
            logger.info(f"Squeeze-and-Release signal calculated: mean={signal.mean():.3f}, std={signal.std():.3f}")
            return signal
            
        except Exception as e:
            logger.error(f"Error calculating Squeeze-and-Release signal: {e}")
            return pd.Series(index=df.index, dtype=float)
    
    def calculate_vcp_contraction(self, df: pd.DataFrame) -> pd.Series:
        """
        Calculate VCP/Contraction Quality signal (Minervini-style).
        
        Compute last N contractions: ctr = stdev(10) rolling lows
        contraction_ratio = stdev(10) / stdev(50)
        base_length = bars since 20-day high
        pivot_tightness = stdev(5) / ATR(20) near the pivot
        Score = w1*(1−contraction_ratio) + w2*pivot_tightness^-1 + w3*base_length_z
        
        Args:
            df: DataFrame with OHLCV data
            
        Returns:
            Series with VCP/Contraction Quality signal
        """
        logger.info("Calculating VCP/Contraction Quality signal")
        
        try:
            # Calculate rolling standard deviations
            stdev_10 = df['close'].rolling(10).std()
            stdev_50 = df['close'].rolling(50).std()
            
            # Calculate contraction ratio
            contraction_ratio = stdev_10 / (stdev_50 + 1e-8)
            
            # Calculate base length (bars since 20-day high)
            rolling_max = df['high'].rolling(20).max()
            base_length = (df['high'] == rolling_max).groupby((df['high'] != rolling_max).cumsum()).cumsum()
            
            # Calculate ATR for pivot tightness
            high_low = df['high'] - df['low']
            high_close = np.abs(df['high'] - df['close'].shift(1))
            low_close = np.abs(df['low'] - df['close'].shift(1))
            true_range = np.maximum(high_low, np.maximum(high_close, low_close))
            atr_20 = true_range.rolling(20).mean()
            
            # Calculate pivot tightness
            stdev_5 = df['close'].rolling(5).std()
            pivot_tightness = stdev_5 / (atr_20 + 1e-8)
            
            # Calculate base length z-score
            base_length_z = (base_length - base_length.rolling(100).mean()) / (base_length.rolling(100).std() + 1e-8)
            
            # Combine components with weights
            w1, w2, w3 = 0.4, 0.3, 0.3
            signal = (w1 * (1 - contraction_ratio) + 
                     w2 * (1 / (pivot_tightness + 1e-8)) + 
                     w3 * base_length_z)
            
            logger.info(f"VCP/Contraction Quality signal calculated: mean={signal.mean():.3f}, std={signal.std():.3f}")
            return signal
            
        except Exception as e:
            logger.error(f"Error calculating VCP/Contraction Quality signal: {e}")
            return pd.Series(index=df.index, dtype=float)
    
    def calculate_avwap_flip(self, df: pd.DataFrame, anchor_date: Optional[str] = None) -> pd.Series:
        """
        Calculate Anchored VWAP Flip signal.
        
        Anchor to YTD low (or last swing low)
        Signal when Close > AVWAP(anchor) and slope(AVWAP) > 0
        Score = distance_to_AVWAP / ATR(20) × rs_sector
        
        Args:
            df: DataFrame with OHLCV data
            anchor_date: Optional anchor date (defaults to YTD low)
            
        Returns:
            Series with Anchored VWAP Flip signal
        """
        logger.info("Calculating Anchored VWAP Flip signal")
        
        try:
            # Find anchor point (YTD low or provided date)
            if anchor_date:
                anchor_idx = df.index.get_loc(anchor_date)
            else:
                # Use YTD low
                ytd_low_idx = df['low'].idxmin()
                anchor_idx = df.index.get_loc(ytd_low_idx)
            
            # Calculate Anchored VWAP
            typical_price = (df['high'] + df['low'] + df['close']) / 3
            vwap_numerator = (typical_price * df['volume']).iloc[anchor_idx:].cumsum()
            vwap_denominator = df['volume'].iloc[anchor_idx:].cumsum()
            avwap = vwap_numerator / (vwap_denominator + 1e-8)
            
            # Pad with NaN for periods before anchor
            avwap = pd.Series(index=df.index, dtype=float)
            avwap.iloc[anchor_idx:] = vwap_numerator / (vwap_denominator + 1e-8)
            
            # Calculate AVWAP slope
            avwap_slope = avwap.diff(5)  # 5-day slope
            
            # Calculate distance to AVWAP
            distance_to_avwap = (df['close'] - avwap) / avwap
            
            # Calculate ATR for normalization
            high_low = df['high'] - df['low']
            high_close = np.abs(df['high'] - df['close'].shift(1))
            low_close = np.abs(df['low'] - df['close'].shift(1))
            true_range = np.maximum(high_low, np.maximum(high_close, low_close))
            atr_20 = true_range.rolling(20).mean()
            
            # Calculate signal
            signal = (distance_to_avwap / (atr_20 + 1e-8)) * (avwap_slope > 0).astype(float)
            signal = signal.where(df['close'] > avwap, 0)
            
            logger.info(f"Anchored VWAP Flip signal calculated: mean={signal.mean():.3f}, std={signal.std():.3f}")
            return signal
            
        except Exception as e:
            logger.error(f"Error calculating Anchored VWAP Flip signal: {e}")
            return pd.Series(index=df.index, dtype=float)
    
    def calculate_momentum_12_1(self, df: pd.DataFrame) -> pd.Series:
        """
        Calculate Momentum 12-1 signal (cross-sectional backbone).
        
        mom_12_1 = Return(252) − Return(21) (skip-month)
        
        Args:
            df: DataFrame with OHLCV data
            
        Returns:
            Series with Momentum 12-1 signal
        """
        logger.info("Calculating Momentum 12-1 signal")
        
        try:
            # Calculate 252-day return (12 months)
            return_252d = df['close'].pct_change(252)
            
            # Calculate 21-day return (skip-month)
            return_21d = df['close'].pct_change(21)
            
            # Calculate momentum signal
            signal = return_252d - return_21d
            
            logger.info(f"Momentum 12-1 signal calculated: mean={signal.mean():.3f}, std={signal.std():.3f}")
            return signal
            
        except Exception as e:
            logger.error(f"Error calculating Momentum 12-1 signal: {e}")
            return pd.Series(index=df.index, dtype=float)
    
    def calculate_rsi2_overlay(self, df: pd.DataFrame) -> pd.Series:
        """
        Calculate Mean-Reversion RSI2 overlay signal (short-hold).
        
        Gate: Close > SMA(200) (uptrend only)
        Buy when RSI(2) < 5 or z_ret_1d < −2
        Exit on RSI(2)>70 or T=3
        
        Args:
            df: DataFrame with OHLCV data
            
        Returns:
            Series with RSI2 overlay signal
        """
        logger.info("Calculating RSI2 overlay signal")
        
        try:
            # Calculate SMA(200) for trend filter
            sma_200 = df['close'].rolling(200).mean()
            
            # Calculate RSI(2)
            delta = df['close'].diff()
            gain = delta.where(delta > 0, 0).rolling(2).mean()
            loss = (-delta.where(delta < 0, 0)).rolling(2).mean()
            rs = gain / (loss + 1e-8)
            rsi_2 = 100 - (100 / (1 + rs))
            
            # Calculate 1-day return z-score
            return_1d = df['close'].pct_change(1)
            z_ret_1d = (return_1d - return_1d.rolling(100).mean()) / (return_1d.rolling(100).std() + 1e-8)
            
            # Calculate signal
            uptrend_condition = df['close'] > sma_200
            buy_condition = (rsi_2 < 5) | (z_ret_1d < -2)
            
            signal = (buy_condition & uptrend_condition).astype(float)
            
            logger.info(f"RSI2 overlay signal calculated: mean={signal.mean():.3f}, std={signal.std():.3f}")
            return signal
            
        except Exception as e:
            logger.error(f"Error calculating RSI2 overlay signal: {e}")
            return pd.Series(index=df.index, dtype=float)
    
    def calculate_composite_signal(self, df: pd.DataFrame, 
                                 sector_data: Optional[pd.DataFrame] = None,
                                 weights: Optional[Dict[str, float]] = None) -> pd.Series:
        """
        Calculate composite signal combining multiple components.
        
        Default composite: 0.4*(ZBreakout×RS) + 0.3*Squeeze + 0.3*Mom_12_1
        
        Args:
            df: DataFrame with OHLCV data
            sector_data: Optional sector index data
            weights: Optional weights for signal components
            
        Returns:
            Series with composite signal
        """
        logger.info("Calculating composite signal")
        
        if weights is None:
            weights = {
                'z_breakout_rs': 0.4,
                'squeeze_release': 0.3,
                'momentum_12_1': 0.3
            }
        
        try:
            # Calculate individual signals
            signals = {}
            
            if 'z_breakout_rs' in weights:
                signals['z_breakout_rs'] = self.calculate_z_breakout_rs(df, sector_data)
            
            if 'squeeze_release' in weights:
                signals['squeeze_release'] = self.calculate_squeeze_release(df)
            
            if 'momentum_12_1' in weights:
                signals['momentum_12_1'] = self.calculate_momentum_12_1(df)
            
            if 'vcp_contraction' in weights:
                signals['vcp_contraction'] = self.calculate_vcp_contraction(df)
            
            if 'avwap_flip' in weights:
                signals['avwap_flip'] = self.calculate_avwap_flip(df)
            
            if 'rsi2_overlay' in weights:
                signals['rsi2_overlay'] = self.calculate_rsi2_overlay(df)
            
            # Combine signals with weights
            composite = pd.Series(0.0, index=df.index)
            total_weight = 0.0
            
            for signal_name, weight in weights.items():
                if signal_name in signals:
                    # Normalize signal to z-score
                    signal = signals[signal_name]
                    signal_z = (signal - signal.rolling(100).mean()) / (signal.rolling(100).std() + 1e-8)
                    composite += weight * signal_z
                    total_weight += weight
            
            # Normalize by total weight
            if total_weight > 0:
                composite = composite / total_weight
            
            logger.info(f"Composite signal calculated: mean={composite.mean():.3f}, std={composite.std():.3f}")
            return composite
            
        except Exception as e:
            logger.error(f"Error calculating composite signal: {e}")
            return pd.Series(index=df.index, dtype=float)


def generate_advanced_signals(df: pd.DataFrame, 
                            sector_data: Optional[pd.DataFrame] = None,
                            signal_types: Optional[List[str]] = None) -> pd.DataFrame:
    """
    Generate advanced signals for a DataFrame.
    
    Args:
        df: DataFrame with OHLCV data
        sector_data: Optional sector index data
        signal_types: List of signal types to generate
        
    Returns:
        DataFrame with advanced signals
    """
    if signal_types is None:
        signal_types = ['z_breakout_rs', 'squeeze_release', 'momentum_12_1']
    
    generator = AdvancedSignalGenerator()
    signals_df = df.copy()
    
    for signal_type in signal_types:
        try:
            if signal_type == 'z_breakout_rs':
                signals_df[f'signal_{signal_type}'] = generator.calculate_z_breakout_rs(df, sector_data)
            elif signal_type == 'squeeze_release':
                signals_df[f'signal_{signal_type}'] = generator.calculate_squeeze_release(df)
            elif signal_type == 'vcp_contraction':
                signals_df[f'signal_{signal_type}'] = generator.calculate_vcp_contraction(df)
            elif signal_type == 'avwap_flip':
                signals_df[f'signal_{signal_type}'] = generator.calculate_avwap_flip(df)
            elif signal_type == 'momentum_12_1':
                signals_df[f'signal_{signal_type}'] = generator.calculate_momentum_12_1(df)
            elif signal_type == 'rsi2_overlay':
                signals_df[f'signal_{signal_type}'] = generator.calculate_rsi2_overlay(df)
            else:
                logger.warning(f"Unknown signal type: {signal_type}")
        except Exception as e:
            logger.error(f"Error generating {signal_type} signal: {e}")
            signals_df[f'signal_{signal_type}'] = 0.0
    
    # Generate composite signal
    try:
        signals_df['composite_signal'] = generator.calculate_composite_signal(df, sector_data)
    except Exception as e:
        logger.error(f"Error generating composite signal: {e}")
        signals_df['composite_signal'] = 0.0
    
    logger.info(f"Generated {len(signal_types)} advanced signals")
    return signals_df


if __name__ == "__main__":
    # Test the advanced signal generator
    import yfinance as yf
    
    # Download sample data
    ticker = "AAPL"
    data = yf.download(ticker, start="2023-01-01", end="2024-12-31")
    
    # Generate signals
    signals = generate_advanced_signals(data)
    
    print("Advanced signals generated successfully!")
    print(f"Signal columns: {[col for col in signals.columns if col.startswith('signal_') or col == 'composite_signal']}")
