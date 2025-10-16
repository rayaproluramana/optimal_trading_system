import pandas as pd

# Load the trades and check what symbols we have
trades_df = pd.read_parquet("../reports/trades.parquet")
trade_symbols = set(trades_df['symbol'].unique())
print('Trade symbols:', sorted(trade_symbols))

# Check what symbols we have in the market data
# Let's simulate what the market_data would look like
print('\n=== SIMULATING MARKET DATA ===')
# Create sample market data for the symbols we have
market_data = {}
for symbol in trade_symbols:
    dates = pd.date_range('2024-01-01', '2024-12-31', freq='D')
    df = pd.DataFrame({
        'Close': [100.0 + hash(symbol) % 50 for _ in dates],
        'Open': [100.0 + hash(symbol) % 50 for _ in dates],
        'High': [100.0 + hash(symbol) % 50 for _ in dates],
        'Low': [100.0 + hash(symbol) % 50 for _ in dates],
        'Volume': [1000000 for _ in dates]
    }, index=dates)
    market_data[symbol] = df
    print(f'{symbol}: {len(df)} rows, Close range: {df["Close"].min():.2f} to {df["Close"].max():.2f}')

# Now test the price data creation logic
print('\n=== TESTING PRICE DATA CREATION ===')
price_data = []
for symbol, df in market_data.items():
    symbol_prices = df[['Close']].copy()
    symbol_prices['symbol'] = symbol
    symbol_prices['date'] = symbol_prices.index
    symbol_prices = symbol_prices.reset_index(drop=True)
    symbol_prices = symbol_prices.rename(columns={'Close': 'adj_close'})
    price_data.append(symbol_prices)

if price_data:
    prices_df = pd.concat(price_data, ignore_index=True)
    print(f'Created prices DataFrame with {len(prices_df)} rows')
    print('Price data columns:', prices_df.columns.tolist())
    print('Price data sample:')
    print(prices_df.head())
    print('Price data symbols:', sorted(prices_df['symbol'].unique()))
else:
    print('No price data available')

# Test the equity curve builder with this simulated data
print('\n=== TESTING EQUITY CURVE BUILDER ===')
from src.backtest.equity_curve_builder import compute_equity_curve, ECConfig

# Create config
config = ECConfig(
    initial_cash=1000000.0,
    price_col='adj_close'
)

# Test with simulated data
try:
    equity, positions = compute_equity_curve(trades_df, prices_df, config)
    print(f'Equity curve length: {len(equity)}')
    print(f'Equity curve range: {equity.min():.2f} to {equity.max():.2f}')
    print(f'Equity curve sample:')
    print(equity.head())
    print(equity.tail())
except Exception as e:
    print(f'Error in equity curve builder: {e}')
    import traceback
    traceback.print_exc()
