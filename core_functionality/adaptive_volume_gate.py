#!/usr/bin/env python3
"""
Adaptive Volume Gate for Chop Market Recovery
Per-symbol volume thresholds that adapt to recent activity levels
"""

import pandas as pd
import numpy as np
import logging
from typing import Dict, Any, Optional, Tuple
from pathlib import Path

logger = logging.getLogger(__name__)

class AdaptiveVolumeGate:
    def __init__(self, lookback_sessions: int = 60, percentile: float = 0.60):
        self.lookback_sessions = lookback_sessions
        self.percentile = percentile
        self.volume_thresholds = {}
    
    def calculate_adaptive_thresholds(self, market_data_dict: Dict[str, pd.DataFrame]) -> Dict[str, float]:
        """
        Calculate adaptive volume thresholds per symbol.
        
        Args:
            market_data_dict: Dictionary of symbol -> DataFrame with volume data
            
        Returns:
            Dictionary of symbol -> adaptive volume threshold
        """
        logger.info(f"Calculating adaptive volume thresholds (lookback={self.lookback_sessions}, percentile={self.percentile})")
        
        thresholds = {}
        
        for symbol, df in market_data_dict.items():
            if 'volume' not in df.columns:
                logger.warning(f"No volume column for {symbol}, using default threshold 1.5")
                thresholds[symbol] = 1.5
                continue
            
            # Calculate rolling percentile of volume over lookback period
            volume_percentile = df['volume'].rolling(
                self.lookback_sessions, 
                min_periods=max(10, self.lookback_sessions // 4)
            ).quantile(self.percentile)
            
            # Use the most recent value, shifted by 1 to avoid look-ahead bias
            recent_threshold = volume_percentile.shift(1).iloc[-1]
            
            # Apply guardrails
            if pd.isna(recent_threshold):
                # Fallback to median if insufficient data
                recent_threshold = df['volume'].median()
            
            # Clamp between reasonable bounds
            recent_threshold = max(0.5, min(3.0, recent_threshold))
            
            thresholds[symbol] = recent_threshold
            
            logger.debug(f"{symbol}: adaptive threshold = {recent_threshold:.3f}")
        
        self.volume_thresholds = thresholds
        return thresholds
    
    def apply_adaptive_gate(self, signals_df: pd.DataFrame, 
                           market_data_dict: Dict[str, pd.DataFrame]) -> pd.DataFrame:
        """
        Apply adaptive volume gate to signals.
        
        Args:
            signals_df: DataFrame with signals
            market_data_dict: Dictionary of symbol -> DataFrame with volume data
            
        Returns:
            DataFrame with adaptive volume gate applied
        """
        if signals_df.empty:
            return signals_df
        
        # Calculate thresholds if not already done
        if not self.volume_thresholds:
            self.calculate_adaptive_thresholds(market_data_dict)
        
        # Apply adaptive gate
        signals_df = signals_df.copy()
        
        # Initialize gate column
        signals_df['gate_adaptive_volume'] = False
        
        for symbol in signals_df['symbol'].unique():
            symbol_mask = signals_df['symbol'] == symbol
            symbol_signals = signals_df[symbol_mask]
            
            if symbol not in self.volume_thresholds:
                logger.warning(f"No threshold for {symbol}, skipping adaptive gate")
                continue
            
            threshold = self.volume_thresholds[symbol]
            
            # Apply gate: volume_multiple >= threshold
            volume_gate_mask = symbol_signals['volume_multiple'] >= threshold
            signals_df.loc[symbol_mask, 'gate_adaptive_volume'] = volume_gate_mask
            
            logger.debug(f"{symbol}: {volume_gate_mask.sum()}/{len(symbol_signals)} signals passed adaptive volume gate (threshold={threshold:.3f})")
        
        return signals_df
    
    def get_volume_statistics(self, market_data_dict: Dict[str, pd.DataFrame]) -> Dict[str, Any]:
        """Get volume statistics for analysis"""
        stats = {
            "symbol_stats": {},
            "overall_stats": {}
        }
        
        all_volume_multiples = []
        
        for symbol, df in market_data_dict.items():
            if 'volume_multiple' not in df.columns:
                continue
            
            vol_multiples = df['volume_multiple'].dropna()
            if vol_multiples.empty:
                continue
            
            symbol_stats = {
                "mean": vol_multiples.mean(),
                "median": vol_multiples.median(),
                "std": vol_multiples.std(),
                "percentile_60": vol_multiples.quantile(0.60),
                "percentile_80": vol_multiples.quantile(0.80),
                "above_1_5": (vol_multiples >= 1.5).sum(),
                "above_2_0": (vol_multiples >= 2.0).sum(),
                "total_signals": len(vol_multiples)
            }
            
            stats["symbol_stats"][symbol] = symbol_stats
            all_volume_multiples.extend(vol_multiples.tolist())
        
        if all_volume_multiples:
            all_vol_array = np.array(all_volume_multiples)
            stats["overall_stats"] = {
                "mean": all_vol_array.mean(),
                "median": np.median(all_vol_array),
                "std": all_vol_array.std(),
                "percentile_60": np.percentile(all_vol_array, 60),
                "percentile_80": np.percentile(all_vol_array, 80),
                "above_1_5": (all_vol_array >= 1.5).sum(),
                "above_2_0": (all_vol_array >= 2.0).sum(),
                "total_signals": len(all_vol_array)
            }
        
        return stats
    
    def analyze_gate_impact(self, signals_df: pd.DataFrame) -> Dict[str, Any]:
        """Analyze impact of adaptive volume gate"""
        if signals_df.empty:
            return {"error": "No signals to analyze"}
        
        # Count signals before and after adaptive gate
        total_signals = len(signals_df)
        passed_adaptive = signals_df['gate_adaptive_volume'].sum()
        
        # Compare with other gates
        passed_breakout = signals_df.get('gate_breakout', pd.Series([False] * len(signals_df))).sum()
        passed_regime = signals_df.get('gate_regime', pd.Series([False] * len(signals_df))).sum()
        
        # Analyze by symbol
        symbol_analysis = {}
        for symbol in signals_df['symbol'].unique():
            symbol_mask = signals_df['symbol'] == symbol
            symbol_signals = signals_df[symbol_mask]
            
            symbol_analysis[symbol] = {
                "total": len(symbol_signals),
                "passed_adaptive": symbol_signals['gate_adaptive_volume'].sum(),
                "pass_rate_adaptive": symbol_signals['gate_adaptive_volume'].mean(),
                "threshold_used": self.volume_thresholds.get(symbol, "N/A")
            }
        
        return {
            "total_signals": total_signals,
            "passed_adaptive": passed_adaptive,
            "pass_rate_adaptive": passed_adaptive / total_signals if total_signals > 0 else 0,
            "comparison": {
                "passed_breakout": passed_breakout,
                "passed_regime": passed_regime,
                "passed_adaptive": passed_adaptive
            },
            "symbol_analysis": symbol_analysis,
            "thresholds_used": self.volume_thresholds
        }
    
    def create_chop_recovery_config(self, base_config: Dict[str, Any]) -> Dict[str, Any]:
        """Create configuration for chop market recovery"""
        recovery_config = base_config.copy()
        
        # Enable adaptive volume gate
        recovery_config["gates"]["adaptive_volume"] = {
            "enabled": True,
            "lookback_sessions": self.lookback_sessions,
            "percentile": self.percentile,
            "fallback_threshold": 1.5
        }
        
        # Adjust other parameters for chop markets
        recovery_config["gates"]["breakout"]["min_breakout_score"] = 0.25  # Lower threshold
        recovery_config["gates"]["breakout"]["near_breakout_band"] = 0.30  # Wider band
        recovery_config["gates"]["breakout"]["quantile_trickle"] = 0.50  # More trickle
        
        # Ensure breadth floor
        recovery_config["portfolio"]["breadth_floor"] = 1
        recovery_config["portfolio"]["top_k_cap"] = max(3, recovery_config["portfolio"].get("top_k_cap", 5))
        
        logger.info("Created chop recovery configuration with adaptive volume gate")
        return recovery_config

def test_adaptive_volume_gate():
    """Test the adaptive volume gate functionality"""
    import yfinance as yf
    
    # Download test data
    symbols = ["AAPL", "MSFT", "GOOGL"]
    market_data = {}
    
    for symbol in symbols:
        data = yf.download(symbol, start="2023-01-01", end="2024-01-01", progress=False)
        if not data.empty:
            # Handle multi-level columns
            if isinstance(data.columns, pd.MultiIndex):
                data.columns = [col[0].lower() for col in data.columns]
            else:
                data.columns = [col.lower() for col in data.columns]
            
            # Calculate volume multiple
            vol_ref = data['volume'].rolling(60, min_periods=30).median().shift(1)
            data['volume_multiple'] = data['volume'] / vol_ref
            data['volume_multiple'] = data['volume_multiple'].clip(0.01, 10.0).fillna(1.0)
            
            market_data[symbol] = data
    
    # Create test signals
    test_signals = []
    for symbol, df in market_data.items():
        for i in range(0, len(df), 10):  # Every 10th day
            test_signals.append({
                'symbol': symbol,
                'date': df.index[i],
                'volume_multiple': df['volume_multiple'].iloc[i],
                'breakout_up_score': np.random.random(),
                'regime_strength': np.random.random()
            })
    
    signals_df = pd.DataFrame(test_signals)
    
    # Test adaptive volume gate
    adaptive_gate = AdaptiveVolumeGate(lookback_sessions=60, percentile=0.60)
    
    # Calculate thresholds
    thresholds = adaptive_gate.calculate_adaptive_thresholds(market_data)
    print("Adaptive Volume Thresholds:")
    for symbol, threshold in thresholds.items():
        print(f"  {symbol}: {threshold:.3f}")
    
    # Apply gate
    signals_with_gate = adaptive_gate.apply_adaptive_gate(signals_df, market_data)
    
    # Analyze impact
    impact = adaptive_gate.analyze_gate_impact(signals_with_gate)
    print(f"\nGate Impact Analysis:")
    print(f"  Total signals: {impact['total_signals']}")
    print(f"  Passed adaptive: {impact['passed_adaptive']}")
    print(f"  Pass rate: {impact['pass_rate_adaptive']:.1%}")
    
    # Get volume statistics
    stats = adaptive_gate.get_volume_statistics(market_data)
    print(f"\nVolume Statistics:")
    print(f"  Overall mean: {stats['overall_stats']['mean']:.3f}")
    print(f"  Overall 60th percentile: {stats['overall_stats']['percentile_60']:.3f}")
    print(f"  Above 1.5x: {stats['overall_stats']['above_1_5']}/{stats['overall_stats']['total_signals']}")

if __name__ == "__main__":
    test_adaptive_volume_gate()
