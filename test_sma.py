import pandas as pd
import numpy as np
import talib
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Load a small sample
df = pd.read_parquet('data/eod_prices.parquet')
symbol_data = df[df['symbol'] == 'ABBOTINDIA.NS'].copy()
print(f'Loaded {len(symbol_data)} rows for ABBOTINDIA.NS')
print(f'Close price range: {symbol_data["close"].min():.2f} to {symbol_data["close"].max():.2f}')

# Calculate SMA
sma_20 = talib.SMA(symbol_data['close'].values.astype(np.float64), timeperiod=20)
print(f'SMA 20: min={np.nanmin(sma_20):.3f}, max={np.nanmax(sma_20):.3f}, non_null={np.sum(~np.isnan(sma_20))}')

# Check if close > sma_20
close_gt_sma20 = (symbol_data['close'] > pd.Series(sma_20, index=symbol_data.index)).astype(int)
print(f'Close > SMA20: min={close_gt_sma20.min()}, max={close_gt_sma20.max()}, sum={close_gt_sma20.sum()}')

# Test regime strength calculation
sma_50 = talib.SMA(symbol_data['close'].values.astype(np.float64), timeperiod=50)
sma_200 = talib.SMA(symbol_data['close'].values.astype(np.float64), timeperiod=200)

regime_strength = (
    (symbol_data['close'] > pd.Series(sma_20, index=symbol_data.index)).astype(int) * 0.3 +
    (symbol_data['close'] > pd.Series(sma_50, index=symbol_data.index)).astype(int) * 0.4 +
    (symbol_data['close'] > pd.Series(sma_200, index=symbol_data.index)).astype(int) * 0.3
)
print(f'Regime strength: min={regime_strength.min():.3f}, max={regime_strength.max():.3f}, non_null={regime_strength.notna().sum()}')


