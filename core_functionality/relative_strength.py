"""
Relative Strength Analysis Module

This module provides comprehensive relative strength analysis including:
- Individual stock relative strength vs benchmarks
- Sector rotation analysis
- Momentum signals and rankings
- Benchmark data loading and management

Integrates with existing RS implementations in the unified screener.
"""

import pandas as pd
import numpy as np
import logging
from typing import Dict, Any, List, Tuple, Optional
from datetime import datetime, timedelta
import yfinance as yf

logger = logging.getLogger(__name__)

class BenchmarkDataLoader:
    """Loads and manages benchmark data for relative strength analysis."""
    
    def __init__(self, config: dict):
        self.config = config
        self.cache = {}
        self.benchmark_symbols = {
            'NIFTY_50': '^NSEI',
            'NIFTY_BANK': '^NSEBANK', 
            'NIFTY_IT': '^CNXIT',
            'NIFTY_MIDCAP': '^CNXMID',
            'NIFTY_SMALLCAP': '^CNXSMALLCAP',
            'SENSEX': '^BSESN'
        }
    
    def load_benchmark_data(self, start_date: str, end_date: str, 
                          benchmark_symbols: List[str] = None) -> pd.DataFrame:
        """
        Load benchmark data for the specified date range.
        
        Args:
            start_date: Start date in YYYY-MM-DD format
            end_date: End date in YYYY-MM-DD format
            benchmark_symbols: List of benchmark symbols to load
            
        Returns:
            DataFrame with benchmark data
        """
        if benchmark_symbols is None:
            benchmark_symbols = ['NIFTY_50']
        
        benchmark_data = {}
        
        for symbol in benchmark_symbols:
            try:
                yf_symbol = self.benchmark_symbols.get(symbol, symbol)
                
                # Check cache first
                cache_key = f"{symbol}_{start_date}_{end_date}"
                if cache_key in self.cache:
                    benchmark_data[symbol] = self.cache[cache_key]
                    continue
                
                # Load from yfinance
                ticker = yf.Ticker(yf_symbol)
                hist = ticker.history(start=start_date, end=end_date)
                
                if hist.empty:
                    logger.warning(f"No data found for benchmark {symbol}")
                    continue
                
                # Clean and format data
                hist = hist.reset_index()
                hist['Date'] = pd.to_datetime(hist['Date'])
                hist = hist.set_index('Date')
                
                # Store in cache
                self.cache[cache_key] = hist
                benchmark_data[symbol] = hist
                
                logger.info(f"Loaded {len(hist)} days of data for {symbol}")
                
            except Exception as e:
                logger.error(f"Failed to load benchmark data for {symbol}: {e}")
                continue
        
        if not benchmark_data:
            logger.error("No benchmark data loaded")
            return pd.DataFrame()
        
        # Combine all benchmarks into single DataFrame
        combined_data = pd.DataFrame()
        for symbol, data in benchmark_data.items():
            if not combined_data.empty:
                combined_data = combined_data.join(data[['Close']].rename(columns={'Close': symbol}), how='outer')
            else:
                combined_data = data[['Close']].rename(columns={'Close': symbol})
        
        return combined_data

class RelativeStrengthAnalyzer:
    """Analyzes relative strength of stocks vs benchmarks and sectors."""
    
    def __init__(self, config: dict):
        self.config = config
        self.benchmark_loader = BenchmarkDataLoader(config)
        
        # Default parameters - matching unified screener
        self.lookback_periods = config.get('lookback_periods', [5, 10, 20, 50, 100])
        self.min_periods = config.get('min_periods', 20)
        self.benchmark_symbols = config.get('benchmark_symbols', ['NIFTY_50'])
        self.rsrs_lookback = config.get('rsrs_lookback', 252)
    
    def rs_percentile(self, df: pd.DataFrame, asof_idx: int, price_col: str = "close", lookback: int = 63) -> float:
        """
        Simple RS proxy: % off lookback low vs lookback range.
        Returns value in [0, 1] where 1.0 = at lookback high.
        
        This matches the implementation in core_functionality/signals/momentum_buy.py
        """
        start = max(0, asof_idx - lookback + 1)
        win = df.iloc[start:asof_idx+1]
        low = float(win[price_col].min())
        high = float(win[price_col].max())
        px = float(win[price_col].iloc[-1])
        if not all(np.isfinite([low, high, px])) or high <= low:
            return 0.0
        return (px - low) / (high - low)  # 0..1
    
    def calculate_relative_strength(self, stock_returns: pd.Series, 
                                 benchmark_returns: pd.Series) -> pd.Series:
        """
        Calculate relative strength ratio.
        
        Args:
            stock_returns: Stock price returns
            benchmark_returns: Benchmark returns
            
        Returns:
            Relative strength ratio series
        """
        # Align dates
        aligned_data = pd.DataFrame({
            'stock': stock_returns,
            'benchmark': benchmark_returns
        }).dropna()
        
        if aligned_data.empty:
            return pd.Series(dtype=float)
        
        # Calculate cumulative returns
        stock_cumret = (1 + aligned_data['stock']).cumprod()
        benchmark_cumret = (1 + aligned_data['benchmark']).cumprod()
        
        # Relative strength ratio
        rs_ratio = stock_cumret / benchmark_cumret
        
        return rs_ratio
    
    def calculate_rs_percentile(self, rs_ratio: pd.Series, 
                              lookback: int = 252) -> pd.Series:
        """
        Calculate relative strength percentile ranking.
        
        Args:
            rs_ratio: Relative strength ratio series
            lookback: Lookback period for percentile calculation
            
        Returns:
            RS percentile series
        """
        if rs_ratio.empty:
            return pd.Series(dtype=float)
        
        rs_percentile = rs_ratio.rolling(window=lookback, min_periods=self.min_periods).rank(pct=True)
        return rs_percentile
    
    def analyze_relative_strength(self, stock_data: Dict[str, pd.DataFrame], 
                                benchmark_data: pd.DataFrame,
                                start_date: str = None, 
                                end_date: str = None) -> Dict[str, Any]:
        """
        Comprehensive relative strength analysis.
        
        Args:
            stock_data: Dictionary of stock data by symbol
            benchmark_data: Benchmark data DataFrame
            start_date: Analysis start date
            end_date: Analysis end date
            
        Returns:
            Dictionary with RS analysis results
        """
        logger.info("Starting relative strength analysis...")
        
        results = {
            'relative_strength': {},
            'sector_rotation': {},
            'momentum_signals': {},
            'rankings': {}
        }
        
        if benchmark_data.empty:
            logger.warning("No benchmark data available for RS analysis")
            return results
        
        # Get benchmark returns
        benchmark_returns = benchmark_data.pct_change().dropna()
        
        # Analyze each stock
        rs_data = {}
        for symbol, data in stock_data.items():
            try:
                if 'close' not in data.columns:
                    logger.warning(f"No close price data for {symbol}")
                    continue
                
                # Calculate stock returns
                stock_returns = data['close'].pct_change().dropna()
                
                # Align with benchmark
                aligned_benchmark = benchmark_returns.iloc[:, 0]  # Use first benchmark
                common_dates = stock_returns.index.intersection(aligned_benchmark.index)
                
                if len(common_dates) < self.min_periods:
                    logger.warning(f"Insufficient data for {symbol}")
                    continue
                
                stock_aligned = stock_returns.loc[common_dates]
                benchmark_aligned = aligned_benchmark.loc[common_dates]
                
                # Calculate RS ratio
                rs_ratio = self.calculate_relative_strength(stock_aligned, benchmark_aligned)
                
                if rs_ratio.empty:
                    continue
                
                # Calculate RS percentiles for different periods
                rs_percentiles = {}
                for period in self.lookback_periods:
                    rs_percentiles[f'rs_pct_{period}d'] = self.calculate_rs_percentile(rs_ratio, period)
                
                # Store results
                rs_data[symbol] = {
                    'rs_ratio': rs_ratio,
                    'rs_percentiles': rs_percentiles,
                    'stock_returns': stock_aligned,
                    'benchmark_returns': benchmark_aligned
                }
                
                logger.debug(f"Analyzed RS for {symbol}")
                
            except Exception as e:
                logger.error(f"Error analyzing RS for {symbol}: {e}")
                continue
        
        # Calculate momentum signals
        momentum_signals = self._calculate_momentum_signals(rs_data)
        
        # Calculate sector rotation (if sector data available)
        sector_rotation = self._calculate_sector_rotation(rs_data)
        
        # Generate rankings
        rankings = self._generate_rankings(rs_data)
        
        results.update({
            'relative_strength': rs_data,
            'momentum_signals': momentum_signals,
            'sector_rotation': sector_rotation,
            'rankings': rankings
        })
        
        logger.info(f"RS analysis completed for {len(rs_data)} stocks")
        return results
    
    def _calculate_momentum_signals(self, rs_data: Dict[str, Any]) -> Dict[str, Any]:
        """Calculate momentum signals from RS data."""
        momentum_signals = {}
        
        for symbol, data in rs_data.items():
            try:
                rs_ratio = data['rs_ratio']
                if rs_ratio.empty:
                    continue
                
                # Current RS ratio
                current_rs = rs_ratio.iloc[-1] if not rs_ratio.empty else np.nan
                
                # RS trend (slope over last 20 days)
                if len(rs_ratio) >= 20:
                    rs_trend = np.polyfit(range(20), rs_ratio.tail(20).values, 1)[0]
                else:
                    rs_trend = np.nan
                
                # RS momentum (rate of change)
                if len(rs_ratio) >= 10:
                    rs_momentum = (rs_ratio.iloc[-1] / rs_ratio.iloc[-10] - 1) * 100
                else:
                    rs_momentum = np.nan
                
                # RS percentile signals
                rs_percentiles = data['rs_percentiles']
                current_percentiles = {}
                for period_key, percentile_series in rs_percentiles.items():
                    if not percentile_series.empty:
                        current_percentiles[period_key] = percentile_series.iloc[-1]
                
                momentum_signals[symbol] = {
                    'current_rs': current_rs,
                    'rs_trend': rs_trend,
                    'rs_momentum': rs_momentum,
                    'rs_percentiles': current_percentiles,
                    'signal_strength': self._calculate_signal_strength(current_rs, rs_trend, rs_momentum)
                }
                
            except Exception as e:
                logger.error(f"Error calculating momentum signals for {symbol}: {e}")
                continue
        
        return momentum_signals
    
    def _calculate_signal_strength(self, current_rs: float, rs_trend: float, 
                                 rs_momentum: float) -> str:
        """Calculate overall signal strength."""
        if pd.isna(current_rs) or pd.isna(rs_trend) or pd.isna(rs_momentum):
            return "NEUTRAL"
        
        # Strong positive signals
        if current_rs > 1.1 and rs_trend > 0 and rs_momentum > 5:
            return "STRONG_BUY"
        elif current_rs > 1.05 and rs_trend > 0 and rs_momentum > 2:
            return "BUY"
        
        # Strong negative signals
        elif current_rs < 0.9 and rs_trend < 0 and rs_momentum < -5:
            return "STRONG_SELL"
        elif current_rs < 0.95 and rs_trend < 0 and rs_momentum < -2:
            return "SELL"
        
        # Neutral signals
        else:
            return "NEUTRAL"
    
    def _calculate_sector_rotation(self, rs_data: Dict[str, Any]) -> Dict[str, Any]:
        """Calculate sector rotation analysis."""
        # This would require sector mapping data
        # For now, return empty dict
        return {}
    
    def _generate_rankings(self, rs_data: Dict[str, Any]) -> Dict[str, Any]:
        """Generate RS-based rankings."""
        rankings = {}
        
        # Current RS rankings
        current_rs_values = {}
        for symbol, data in rs_data.items():
            rs_ratio = data['rs_ratio']
            if not rs_ratio.empty:
                current_rs_values[symbol] = rs_ratio.iloc[-1]
        
        if current_rs_values:
            sorted_rs = sorted(current_rs_values.items(), key=lambda x: x[1], reverse=True)
            rankings['current_rs'] = {symbol: rank+1 for rank, (symbol, _) in enumerate(sorted_rs)}
        
        return rankings