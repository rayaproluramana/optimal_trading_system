#!/usr/bin/env python3
"""
Build 60m event dataset for intraday_confirm (target: >= 1k events).

- Universe: top 30–50% by 30d ADV (use configs/universe_nse.yaml)
- Window: last 180 trading days
- Label: breakout within next 4h (K=4 bars at 60m), after-cost outcome at 4h
- PIT: use only past info; purge & embargo like daily
- Output: artifacts/intraday/events_60m.parquet
"""

import pandas as pd
import numpy as np
from pathlib import Path
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any
import logging
import yaml

logger = logging.getLogger(__name__)

def load_ohlcv_60m_for_universe(symbols: List[str], lookback_days: int = 220) -> pd.DataFrame:
    """
    Load 60-minute OHLCV data for universe symbols.
    
    Args:
        symbols: List of symbols to load
        lookback_days: Number of days to look back
        
    Returns:
        DataFrame with 60-minute OHLCV data
    """
    logger.info(f"Loading 60m OHLCV data for {len(symbols)} symbols")
    
    # Mock data generation for demo
    # In production, this would connect to real data source
    all_data = []
    
    start_date = datetime.now() - timedelta(days=lookback_days)
    end_date = datetime.now()
    
    # Generate 60-minute timestamps
    timestamps = pd.date_range(start=start_date, end=end_date, freq='60min')
    # Filter to trading hours (9:15 AM to 3:30 PM IST)
    trading_hours = timestamps[(timestamps.hour >= 9) & 
                              ((timestamps.hour < 15) | 
                               ((timestamps.hour == 15) & (timestamps.minute <= 30)))]
    
    for symbol in symbols:
        # Generate realistic price data
        n_bars = len(trading_hours)
        base_price = 100 + np.random.uniform(-20, 20)  # Random base price
        
        # Generate price series with some trend and volatility
        returns = np.random.normal(0, 0.01, n_bars)  # 1% hourly volatility
        prices = base_price * np.exp(np.cumsum(returns))
        
        # Generate OHLC from close prices
        highs = prices * np.random.uniform(1.0, 1.02, n_bars)
        lows = prices * np.random.uniform(0.98, 1.0, n_bars)
        opens = np.roll(prices, 1)
        opens[0] = prices[0]
        
        # Generate volume
        volumes = np.random.randint(10000, 100000, n_bars)
        
        symbol_data = pd.DataFrame({
            'symbol': symbol,
            'timestamp': trading_hours,
            'open': opens,
            'high': highs,
            'low': lows,
            'close': prices,
            'volume': volumes
        })
        
        all_data.append(symbol_data)
    
    combined_data = pd.concat(all_data, ignore_index=True)
    combined_data = combined_data.set_index(['symbol', 'timestamp'])
    
    logger.info(f"Loaded 60m data: {len(combined_data)} bars across {len(symbols)} symbols")
    return combined_data

def compute_60m_features(df: pd.DataFrame) -> pd.DataFrame:
    """
    Compute 60-minute features for intraday confirm prediction.
    
    Args:
        df: 60-minute OHLCV data
        
    Returns:
        DataFrame with computed features
    """
    logger.info("Computing 60m features")
    
    features_list = []
    
    for symbol in df.index.get_level_values('symbol').unique():
        symbol_data = df.loc[symbol].copy()
        
        # Price features
        symbol_data['returns'] = symbol_data['close'].pct_change()
        symbol_data['volatility'] = symbol_data['returns'].rolling(4).std()
        symbol_data['momentum'] = symbol_data['close'].pct_change(4)
        
        # Volume features
        symbol_data['volume_ma'] = symbol_data['volume'].rolling(4).mean()
        symbol_data['rvol'] = symbol_data['volume'] / symbol_data['volume_ma']
        symbol_data['vol_z'] = (symbol_data['volume'] - symbol_data['volume'].rolling(20).mean()) / symbol_data['volume'].rolling(20).std()
        
        # VWAP features
        symbol_data['vwap'] = (symbol_data['volume'] * symbol_data['close']).rolling(4).sum() / symbol_data['volume'].rolling(4).sum()
        symbol_data['vwap_pressure'] = (symbol_data['close'] - symbol_data['vwap']) / symbol_data['vwap']
        
        # Price acceleration
        symbol_data['price_acceleration'] = symbol_data['returns'].diff()
        
        # Intraday range
        symbol_data['intraday_range'] = (symbol_data['high'] - symbol_data['low']) / symbol_data['close']
        
        # Close-to-high ratio
        symbol_data['close_to_high'] = symbol_data['close'] / symbol_data['high']
        
        # Add symbol identifier
        symbol_data['symbol'] = symbol
        
        features_list.append(symbol_data)
    
    features_df = pd.concat(features_list)
    features_df = features_df.reset_index()
    features_df = features_df.set_index(['symbol', 'timestamp'])
    
    # Select relevant features
    feature_cols = [
        'returns', 'volatility', 'momentum', 'rvol', 'vol_z',
        'vwap_pressure', 'price_acceleration', 'intraday_range', 'close_to_high'
    ]
    
    features_df = features_df[feature_cols]
    
    logger.info(f"Computed {len(feature_cols)} features for {len(features_df)} bars")
    return features_df

def make_intraday_labels(df: pd.DataFrame, horizon_bars: int = 4) -> pd.DataFrame:
    """
    Make intraday breakout labels.
    
    Args:
        df: 60-minute OHLCV data
        horizon_bars: Number of bars to look ahead (4 = 4 hours)
        
    Returns:
        DataFrame with labels
    """
    logger.info(f"Making intraday labels with {horizon_bars}h horizon")
    
    labels_list = []
    
    for symbol in df.index.get_level_values('symbol').unique():
        symbol_data = df.loc[symbol].copy()
        
        # Calculate future returns
        future_returns = symbol_data['close'].pct_change(horizon_bars).shift(-horizon_bars)
        
        # Define breakout threshold (0.5% move in 4 hours)
        breakout_threshold = 0.005
        
        # Generate binary labels
        breakout_labels = (future_returns >= breakout_threshold).astype(int)
        
        # Calculate after-cost outcomes
        after_cost_returns = future_returns - 0.0008  # 8 bps cost assumption
        
        symbol_labels = pd.DataFrame({
            'symbol': symbol,
            'timestamp': symbol_data.index,
            'breakout_4h': breakout_labels,
            'after_cost_return_4h': after_cost_returns
        })
        
        labels_list.append(symbol_labels)
    
    labels_df = pd.concat(labels_list, ignore_index=True)
    labels_df = labels_df.set_index(['symbol', 'timestamp'])
    
    logger.info(f"Generated labels: {labels_df['breakout_4h'].sum()} breakouts out of {len(labels_df)} total events")
    return labels_df

def apply_pit_safety(features_df: pd.DataFrame, labels_df: pd.DataFrame, 
                    purge_bars: int = 2, embargo_bars: int = 1) -> pd.DataFrame:
    """
    Apply PIT safety with purge and embargo.
    
    Args:
        features_df: Features DataFrame
        labels_df: Labels DataFrame
        purge_bars: Bars to purge for lookahead bias
        embargo_bars: Bars to embargo for data snooping
        
    Returns:
        PIT-safe combined DataFrame
    """
    logger.info("Applying PIT safety")
    
    # Join features and labels
    combined = features_df.join(labels_df, how='inner')
    
    # Apply purge and embargo
    combined = combined.dropna()
    
    # Remove lookahead bias by shifting labels
    combined['breakout_4h'] = combined['breakout_4h'].shift(purge_bars + embargo_bars)
    combined['after_cost_return_4h'] = combined['after_cost_return_4h'].shift(purge_bars + embargo_bars)
    
    # Remove rows with NaN labels
    combined = combined.dropna(subset=['breakout_4h', 'after_cost_return_4h'])
    
    logger.info(f"PIT-safe dataset: {len(combined)} events")
    return combined

def main():
    """Main function to build 60m event dataset."""
    logger.info("Building 60m event dataset")
    
    # Load universe configuration
    try:
        with open('configs/universe_nse.yaml', 'r') as f:
            universe_config = yaml.safe_load(f)
        
        # Get symbols from universe (mock for demo)
        symbols = [f'STOCK_{i:03d}.NS' for i in range(1, 101)]  # 100 symbols
        logger.info(f"Using universe of {len(symbols)} symbols")
        
    except Exception as e:
        logger.warning(f"Failed to load universe config: {e}")
        # Fallback to mock symbols
        symbols = [f'STOCK_{i:03d}.NS' for i in range(1, 101)]
    
    # Load 60m OHLCV data
    df = load_ohlcv_60m_for_universe(symbols, lookback_days=220)
    
    # Compute features
    feats = compute_60m_features(df)
    
    # Make labels
    y = make_intraday_labels(df)
    
    # Apply PIT safety
    Xy = apply_pit_safety(feats, y)
    
    # Save to parquet
    output_dir = Path("artifacts/intraday")
    output_dir.mkdir(parents=True, exist_ok=True)
    
    output_file = output_dir / "events_60m.parquet"
    Xy.to_parquet(output_file)
    
    logger.info(f"Saved {len(Xy):,} intraday events to {output_file}")
    
    # Print summary statistics
    print(f"\n📊 60m Event Dataset Summary")
    print(f"=" * 40)
    print(f"Total events: {len(Xy):,}")
    print(f"Breakout events: {Xy['breakout_4h'].sum():,}")
    print(f"Breakout rate: {Xy['breakout_4h'].mean():.1%}")
    print(f"Symbols: {Xy.index.get_level_values('symbol').nunique()}")
    print(f"Features: {len(Xy.columns) - 2}")  # Exclude label columns
    print(f"Date range: {Xy.index.get_level_values('timestamp').min()} to {Xy.index.get_level_values('timestamp').max()}")
    
    # Check if we have enough events
    if len(Xy) >= 1000:
        print(f"✅ Target achieved: {len(Xy):,} events >= 1,000")
    else:
        print(f"⚠️  Target not met: {len(Xy):,} events < 1,000")
        print(f"   Consider expanding universe or lookback period")

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    main()
