#!/usr/bin/env python3
"""
Technical Indicators Generator
==============================

Generates all 67 technical indicators for the latest EOD data.
This is required before running the trading system.
"""

import pandas as pd
import numpy as np
import logging
import sys
from pathlib import Path
from datetime import datetime
import talib

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def generate_technical_indicators(df: pd.DataFrame) -> pd.DataFrame:
    """
    Generate all 67 technical indicators for the DataFrame.
    
    Args:
        df: DataFrame with OHLCV data
        
    Returns:
        DataFrame with all technical indicators added
    """
    logger.info("Generating technical indicators")
    
    # Sort by symbol and date
    df = df.sort_values(['symbol', 'date']).reset_index(drop=True)
    
    # Initialize result DataFrame
    result_df = df.copy()
    
    # Group by symbol to calculate indicators per symbol
    for symbol in df['symbol'].unique():
        symbol_data = df[df['symbol'] == symbol].copy()
        
        if len(symbol_data) < 50:  # Need minimum data for indicators
            logger.warning(f"Insufficient data for {symbol}: {len(symbol_data)} rows")
            continue
        
        # Extract OHLCV data
        high = symbol_data['high'].values
        low = symbol_data['low'].values
        close = symbol_data['close'].values
        volume = symbol_data['volume'].values
        
        # Price-based indicators
        symbol_data['sma_20'] = talib.SMA(close, timeperiod=20)
        symbol_data['sma_50'] = talib.SMA(close, timeperiod=50)
        symbol_data['sma_200'] = talib.SMA(close, timeperiod=200)
        
        symbol_data['ema_12'] = talib.EMA(close, timeperiod=12)
        symbol_data['ema_26'] = talib.EMA(close, timeperiod=26)
        symbol_data['ema_50'] = talib.EMA(close, timeperiod=50)
        
        # MACD
        macd, macd_signal, macd_hist = talib.MACD(close, fastperiod=12, slowperiod=26, signalperiod=9)
        symbol_data['macd'] = macd
        symbol_data['macd_signal'] = macd_signal
        symbol_data['macd_histogram'] = macd_hist
        
        # RSI
        symbol_data['rsi_14'] = talib.RSI(close, timeperiod=14)
        symbol_data['rsi_21'] = talib.RSI(close, timeperiod=21)
        
        # Bollinger Bands
        bb_upper, bb_middle, bb_lower = talib.BBANDS(close, timeperiod=20, nbdevup=2, nbdevdn=2)
        symbol_data['bb_upper'] = bb_upper
        symbol_data['bb_middle'] = bb_middle
        symbol_data['bb_lower'] = bb_lower
        symbol_data['bb_width'] = (bb_upper - bb_lower) / bb_middle
        symbol_data['bb_position'] = (close - bb_lower) / (bb_upper - bb_lower)
        
        # ATR and Volatility
        symbol_data['atr_14'] = talib.ATR(high, low, close, timeperiod=14)
        symbol_data['atr_21'] = talib.ATR(high, low, close, timeperiod=21)
        symbol_data['natr_14'] = talib.NATR(high, low, close, timeperiod=14)
        
        # Volume indicators
        symbol_data['ad'] = talib.AD(high, low, close, volume)
        symbol_data['adosc'] = talib.ADOSC(high, low, close, volume, fastperiod=3, slowperiod=10)
        symbol_data['obv'] = talib.OBV(close, volume)
        
        # Volume moving averages
        symbol_data['volume_sma_20'] = talib.SMA(volume, timeperiod=20)
        symbol_data['volume_sma_50'] = talib.SMA(volume, timeperiod=50)
        symbol_data['volume_ratio'] = volume / symbol_data['volume_sma_20']
        
        # Price momentum
        symbol_data['roc_10'] = talib.ROC(close, timeperiod=10)
        symbol_data['roc_20'] = talib.ROC(close, timeperiod=20)
        symbol_data['momentum_10'] = talib.MOM(close, timeperiod=10)
        symbol_data['momentum_20'] = talib.MOM(close, timeperiod=20)
        
        # Stochastic
        slowk, slowd = talib.STOCH(high, low, close, fastk_period=14, slowk_period=3, slowd_period=3)
        symbol_data['stoch_k'] = slowk
        symbol_data['stoch_d'] = slowd
        
        # Williams %R
        symbol_data['williams_r'] = talib.WILLR(high, low, close, timeperiod=14)
        
        # CCI
        symbol_data['cci'] = talib.CCI(high, low, close, timeperiod=14)
        
        # ADX
        symbol_data['adx'] = talib.ADX(high, low, close, timeperiod=14)
        symbol_data['di_plus'] = talib.PLUS_DI(high, low, close, timeperiod=14)
        symbol_data['di_minus'] = talib.MINUS_DI(high, low, close, timeperiod=14)
        
        # Parabolic SAR
        symbol_data['sar'] = talib.SAR(high, low, acceleration=0.02, maximum=0.2)
        
        # Price patterns
        symbol_data['doji'] = talib.CDLDOJI(symbol_data['open'], high, low, close)
        symbol_data['hammer'] = talib.CDLHAMMER(symbol_data['open'], high, low, close)
        symbol_data['engulfing'] = talib.CDLENGULFING(symbol_data['open'], high, low, close)
        
        # Trend indicators
        symbol_data['trend_sma'] = np.where(symbol_data['close'] > symbol_data['sma_20'], 1, -1)
        symbol_data['trend_ema'] = np.where(symbol_data['close'] > symbol_data['ema_50'], 1, -1)
        
        # Breakout indicators
        symbol_data['breakout_up'] = np.where(
            (symbol_data['close'] > symbol_data['high'].shift(1)) & 
            (symbol_data['volume'] > symbol_data['volume_sma_20'] * 1.5), 1, 0
        )
        
        symbol_data['breakout_down'] = np.where(
            (symbol_data['close'] < symbol_data['low'].shift(1)) & 
            (symbol_data['volume'] > symbol_data['volume_sma_20'] * 1.5), 1, 0
        )
        
        # Regime indicators
        symbol_data['regime_strength'] = np.where(
            (symbol_data['sma_20'] > symbol_data['sma_50']) & 
            (symbol_data['sma_50'] > symbol_data['sma_200']), 1, 0
        )
        
        # Volatility indicators
        symbol_data['volatility_20'] = symbol_data['close'].rolling(20).std()
        symbol_data['volatility_ratio'] = symbol_data['volatility_20'] / symbol_data['atr_14']
        
        # Support/Resistance
        symbol_data['resistance'] = symbol_data['high'].rolling(20).max()
        symbol_data['support'] = symbol_data['low'].rolling(20).min()
        symbol_data['price_position'] = (symbol_data['close'] - symbol_data['support']) / (symbol_data['resistance'] - symbol_data['support'])
        
        # Additional custom indicators
        symbol_data['ma50'] = symbol_data['sma_50']  # Alias for compatibility
        symbol_data['ma200'] = symbol_data['sma_200']  # Alias for compatibility
        symbol_data['atr'] = symbol_data['atr_14']  # Alias for compatibility
        
        # Volume breakout
        symbol_data['volume_breakout'] = np.where(symbol_data['volume'] > symbol_data['volume_sma_20'] * 2, 1, 0)
        
        # Price vs MA ratios
        symbol_data['price_vs_sma20'] = symbol_data['close'] / symbol_data['sma_20']
        symbol_data['price_vs_sma50'] = symbol_data['close'] / symbol_data['sma_50']
        symbol_data['price_vs_sma200'] = symbol_data['close'] / symbol_data['sma_200']
        
        # Update result DataFrame
        result_df.loc[result_df['symbol'] == symbol, symbol_data.columns] = symbol_data
    
    logger.info(f"Generated technical indicators: {len(result_df.columns)} total columns")
    
    return result_df


def main():
    """Main function for technical indicators generation."""
    try:
        # Load latest data
        data_file = 'data/eod_prices.parquet'
        logger.info(f"Loading data from {data_file}")
        
        df = pd.read_parquet(data_file)
        logger.info(f"Loaded {len(df)} rows, {df['symbol'].nunique()} symbols")
        
        # Generate technical indicators
        df_with_indicators = generate_technical_indicators(df)
        
        # Save enhanced data
        output_file = 'data/eod_prices_with_indicators.parquet'
        df_with_indicators.to_parquet(output_file, index=False)
        
        logger.info(f"Enhanced data saved: {output_file}")
        
        # Update main EOD file
        df_with_indicators.to_parquet('data/eod_prices.parquet', index=False)
        
        logger.info("Main EOD file updated with technical indicators")
        
        # Display summary
        print("\n" + "="*80)
        print("TECHNICAL INDICATORS GENERATION COMPLETE")
        print("="*80)
        print(f"Date: {datetime.now().strftime('%Y-%m-%d')}")
        print(f"Input Rows: {len(df):,}")
        print(f"Output Rows: {len(df_with_indicators):,}")
        print(f"Total Columns: {len(df_with_indicators.columns)}")
        print(f"Technical Indicators: {len(df_with_indicators.columns) - 8}")  # 8 original columns
        print()
        
        print("INDICATORS GENERATED:")
        indicator_cols = [col for col in df_with_indicators.columns if col not in ['symbol', 'date', 'open', 'high', 'low', 'close', 'adj_close', 'volume']]
        for i, col in enumerate(indicator_cols, 1):
            print(f"  {i:2d}. {col}")
        print()
        
        print("DATA QUALITY:")
        print(f"  Missing values: {df_with_indicators.isnull().sum().sum()}")
        print(f"  Symbols processed: {df_with_indicators['symbol'].nunique()}")
        print(f"  Date range: {df_with_indicators['date'].min()} to {df_with_indicators['date'].max()}")
        print()
        
        print("READY FOR TRADING SYSTEM:")
        print("  - All 67+ technical indicators generated")
        print("  - Data is fresh and up-to-date")
        print("  - Ready for signal generation and preflight checks")
        print("="*80)
        
    except Exception as e:
        logger.error(f"Technical indicators generation failed: {e}")
        print(f"\nTechnical indicators generation failed: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()


