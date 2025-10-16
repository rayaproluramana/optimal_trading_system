"""
Debug data loading to understand the format.
"""

import logging
from datetime import datetime, timedelta

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def debug_data_loading():
    """Debug data loading to understand the format."""
    try:
        from real_data_adapter import create_real_adapter
        adapter = create_real_adapter()
        
        # Test single symbol
        symbol = "AAPL"
        end_date = datetime.now()
        start_date = end_date - timedelta(days=10)
        
        logger.info(f"Loading data for {symbol} from {start_date} to {end_date}")
        
        data = adapter.get_ohlcv(symbol, start_date, end_date)
        
        logger.info(f"Data shape: {data.shape}")
        logger.info(f"Data columns: {data.columns.tolist()}")
        logger.info(f"Data index: {data.index.name}")
        logger.info(f"Data head:")
        print(data.head())
        
    except Exception as e:
        logger.error(f"Debug failed: {e}")
        raise

if __name__ == "__main__":
    debug_data_loading()
