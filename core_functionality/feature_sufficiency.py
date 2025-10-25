"""
Feature sufficiency checks to prevent using features that require more data than available.
"""

import logging

logger = logging.getLogger(__name__)

# Maps each feature to minimum bars required
REQUIRED_BARS = {
    "rsi_14": 14, 
    "atr_14": 14, 
    "sma_20": 20, 
    "sma_50": 50,
    "ema_5_13_cross_signal": 13, 
    "ema_13_21_cross_signal": 21, 
    "ema_21_50_cross_signal": 50,
    "bollinger_position": 20, 
    "macd": 26,  # typical MACD slow = 26
    "volatility_20d": 20,
    "momentum_20d": 20,
    "returns_20d": 20,
    "volume_sma_20": 20,
    "price_position_20d": 20,
    "price_position_5d": 5,
    "volatility_5d": 5,
    "momentum_5d": 5,
    "returns_5d": 5,
    "sma_5": 5,
    "returns_1d": 1,
    "momentum_1d": 1,
    # Add others as needed...
}


def drop_insufficient_features(df, date_col="date"):
    """
    Drop features that require more bars than available in the dataset.
    
    Args:
        df: DataFrame with features
        date_col: Name of the date column
        
    Returns:
        Tuple of (filtered_df, min_bars, dropped_features)
    """
    # How many bars per symbol
    bars_per_symbol = df.groupby("symbol")[date_col].nunique()
    min_bars = int(bars_per_symbol.min()) if len(bars_per_symbol) else 0
    
    # Find usable features
    usable = [c for c in df.columns
              if c not in REQUIRED_BARS or REQUIRED_BARS[c] <= min_bars]
    
    # Keep core keys + usable features
    core = {"symbol", date_col}
    keep = list(core.union(usable))
    
    # Find dropped features
    dropped = [f for f, need in REQUIRED_BARS.items() 
               if f in df.columns and need > min_bars]
    
    logger.info(f"Feature sufficiency: min_bars={min_bars}, dropped_for_insufficient_lookback={dropped}")
    
    return df[keep], min_bars, dropped


















