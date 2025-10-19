from __future__ import annotations
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Optional, Literal
import pandas as pd

DataSourceType = Literal["csv_drop","vendor_api","broker_api"]

@dataclass
class DataSourceConfig:
    type: DataSourceType
    id: str
    tz: str
    # optional blocks
    csv_drop: Optional[dict] = None
    vendor_api: Optional[dict] = None
    broker_api: Optional[dict] = None

class LiveFeedAdapter:
    """Minimal, testable adapter. Returns a normalized DataFrame with the required schema."""

    def __init__(self, cfg: DataSourceConfig, schema_cols: list[str], date_col: str, symbol_col: str):
        self.cfg = cfg
        self.schema_cols = schema_cols
        self.date_col = date_col
        self.symbol_col = symbol_col

    @classmethod
    def from_config(cls, cfg: dict) -> "LiveFeedAdapter":
        ds = cfg["datasource"]
        schema = cfg["schema"]
        return cls(
            DataSourceConfig(
                type=ds["type"],
                id=ds["id"],
                tz=ds.get(ds["type"], {}).get("tz", "UTC"),
                csv_drop=ds.get("csv_drop"),
                vendor_api=ds.get("vendor_api"),
                broker_api=ds.get("broker_api"),
            ),
            schema_cols=schema["columns"],
            date_col=schema["date_col"],
            symbol_col=schema["symbol_col"],
        )

    def fetch_eod_for_date(self, date_str: str) -> pd.DataFrame:
        """Fetch EOD bars for a single trading date; return normalized df with required columns."""
        if self.cfg.type == "csv_drop":
            return self._from_csv_drop(date_str)
        elif self.cfg.type == "vendor_api":
            return self._from_vendor_api(date_str)
        elif self.cfg.type == "broker_api":
            return self._from_broker_api(date_str)
        else:
            raise ValueError(f"Unknown datasource type: {self.cfg.type}")

    def _from_csv_drop(self, date_str: str) -> pd.DataFrame:
        spec = self.cfg.csv_drop
        watch = Path(spec["watch_dir"])
        fname = spec["file_pattern"].format(date=date_str)
        fpath = watch / fname
        if not fpath.exists():
            raise FileNotFoundError(f"Live CSV not found: {fpath}")
        df = pd.read_csv(fpath)
        # Normalize/validate
        missing = [c for c in self.schema_cols if c not in df.columns]
        if missing:
            raise ValueError(f"Missing columns in live CSV: {missing}")
        df = df[self.schema_cols].copy()
        # force dtypes
        df[self.symbol_col] = df[self.symbol_col].astype(str)
        df[self.date_col] = pd.to_datetime(df[self.date_col], utc=True, errors="coerce")
        num_cols = [c for c in ["open","high","low","close","adj_close","volume"] if c in df.columns]
        for c in num_cols:
            df[c] = pd.to_numeric(df[c], errors="coerce")
        # canonicalize NSE tickers to .NS once here if needed
        df[self.symbol_col] = df[self.symbol_col].str.upper().str.replace(".NS","",regex=False) + ".NS"
        return df

    def _from_vendor_api(self, date_str: str) -> pd.DataFrame:
        """Fetch EOD bars from vendor API; return normalized df with required columns."""
        import os
        import requests
        
        spec = self.cfg.vendor_api
        provider = spec["provider"]
        api_key = os.getenv(spec["api_key_env"])
        
        if not api_key:
            raise ValueError(f"API key not found in environment variable: {spec['api_key_env']}")
        
        # Mock implementation - replace with actual vendor API calls
        # This is a template for common vendor API patterns
        
        if provider == "your_vendor_name":
            # Example API call structure
            url = f"https://api.{provider}.com/v1/eod"
            headers = {"Authorization": f"Bearer {api_key}"}
            params = {
                "date": date_str,
                "symbols": "NIFTY_50",  # or specific symbol list
                "format": "json"
            }
            
            try:
                response = requests.get(url, headers=headers, params=params, timeout=30)
                response.raise_for_status()
                data = response.json()
                
                # Convert vendor response to our schema
                df = pd.DataFrame(data["bars"])
                
                # Normalize column names to our schema
                column_mapping = {
                    "ticker": "symbol",
                    "timestamp": "date", 
                    "o": "open",
                    "h": "high",
                    "l": "low",
                    "c": "close",
                    "adj_close": "adj_close",
                    "v": "volume"
                }
                
                df = df.rename(columns=column_mapping)
                
            except requests.RequestException as e:
                raise ConnectionError(f"Vendor API request failed: {e}")
            except KeyError as e:
                raise ValueError(f"Unexpected vendor API response format: {e}")
        else:
            raise NotImplementedError(f"Vendor provider '{provider}' not implemented")
        
        # Apply same normalization as CSV
        return self._normalize_dataframe(df)

    def _from_broker_api(self, date_str: str) -> pd.DataFrame:
        """Fetch EOD bars from broker API; return normalized df with required columns."""
        import os
        import requests
        
        spec = self.cfg.broker_api
        base_url = os.getenv(spec["base_url_env"])
        token = os.getenv(spec["token_env"])
        
        if not base_url or not token:
            raise ValueError(f"Broker API credentials not found in environment variables")
        
        # Mock implementation - replace with actual broker API calls
        url = f"{base_url}/api/v1/market-data/eod"
        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json"
        }
        payload = {
            "date": date_str,
            "symbols": "NIFTY_50",  # or specific symbol list
            "include_adjusted": True
        }
        
        try:
            response = requests.post(url, headers=headers, json=payload, timeout=30)
            response.raise_for_status()
            data = response.json()
            
            # Convert broker response to our schema
            df = pd.DataFrame(data["market_data"])
            
            # Normalize column names to our schema
            column_mapping = {
                "instrument": "symbol",
                "trade_date": "date",
                "open_price": "open",
                "high_price": "high", 
                "low_price": "low",
                "close_price": "close",
                "adjusted_close": "adj_close",
                "volume": "volume"
            }
            
            df = df.rename(columns=column_mapping)
            
        except requests.RequestException as e:
            raise ConnectionError(f"Broker API request failed: {e}")
        except KeyError as e:
            raise ValueError(f"Unexpected broker API response format: {e}")
        
        # Apply same normalization as CSV
        return self._normalize_dataframe(df)

    def _normalize_dataframe(self, df: pd.DataFrame) -> pd.DataFrame:
        """Normalize any DataFrame to our required schema."""
        # Ensure required columns exist
        missing = [c for c in self.schema_cols if c not in df.columns]
        if missing:
            raise ValueError(f"Missing columns in API response: {missing}")
        
        df = df[self.schema_cols].copy()
        
        # Force dtypes
        df[self.symbol_col] = df[self.symbol_col].astype(str)
        df[self.date_col] = pd.to_datetime(df[self.date_col], utc=True, errors="coerce")
        
        num_cols = [c for c in ["open","high","low","close","adj_close","volume"] if c in df.columns]
        for c in num_cols:
            df[c] = pd.to_numeric(df[c], errors="coerce")
        
        # Canonicalize NSE tickers to .NS
        df[self.symbol_col] = df[self.symbol_col].str.upper().str.replace(".NS","",regex=False) + ".NS"
        
        return df
