"""
Yahoo Finance NSE Provider

Adapter for fetching NSE stock data from Yahoo Finance.
"""

import pandas as pd

SUFFIX = ".NS"  # NSE symbols on yfinance


def map_to_provider_symbol(sym: str) -> str:
    """
    Map NSE symbol to Yahoo Finance format.
    
    Args:
        sym: NSE symbol (e.g., "RELIANCE")
        
    Returns:
        Yahoo Finance symbol (e.g., "RELIANCE.NS")
    """
    if sym.endswith(SUFFIX):
        return sym
    return f"{sym}{SUFFIX}"


def fetch_eod(symbol: str, start_utc: pd.Timestamp, end_utc: pd.Timestamp) -> pd.DataFrame:
    """
    Fetch end-of-day data from Yahoo Finance.
    
    Args:
        symbol: NSE symbol
        start_utc: Start date (UTC)
        end_utc: End date (UTC)
        
    Returns:
        DataFrame with columns: ['date','open','high','low','close','volume'] in UTC
    """
    try:
        import yfinance as yf  # optional dep; if missing, caller should catch ImportError
    except ImportError:
        raise ImportError("yfinance not installed. Install with: pip install yfinance")

    s = map_to_provider_symbol(symbol)
    
    # yfinance expects dates (naive), daily interval
    start_date = start_utc.tz_convert("UTC").date()
    # add one day because yf end is exclusive
    end_date = (end_utc.tz_convert("UTC") + pd.Timedelta(days=1)).date()

    df = yf.download(
        s, start=start_date, end=end_date, interval="1d",
        auto_adjust=False, progress=False, threads=False
    )
    
    if df is None or df.empty:
        return pd.DataFrame(columns=["date","open","high","low","close","volume"])

    # Normalize column names
    df = df.rename(columns={
        "Open":"open","High":"high","Low":"low","Close":"close","Adj Close":"adj_close","Volume":"volume"
    })
    df = df[["open","high","low","close","volume"]].copy()
    
    # yfinance index is naive date; set to UTC midnight for the session
    df.index = pd.to_datetime(df.index).tz_localize("UTC")
    df = df.reset_index().rename(columns={"index":"date", "Date":"date"})
    
    # Handle MultiIndex columns if present
    if isinstance(df.columns, pd.MultiIndex):
        # Flatten MultiIndex columns
        df.columns = [col[0] if col[0] else col[1] for col in df.columns]
    
    return df


def test_connection(symbol: str = "RELIANCE") -> bool:
    """
    Test if Yahoo Finance connection works.
    
    Args:
        symbol: Symbol to test
        
    Returns:
        True if connection works, False otherwise
    """
    try:
        import yfinance as yf
        test_symbol = map_to_provider_symbol(symbol)
        # Try to fetch just today's data
        df = yf.download(test_symbol, period="1d", progress=False)
        return not df.empty
    except Exception:
        return False
