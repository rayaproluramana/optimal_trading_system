"""
Persistent Gap-Fill with Atomic Writes

Implements atomic persistence of gap-filled data with change logging.
"""

import pandas as pd
import os
import shutil
import json
from typing import Dict, Any, Optional, Tuple
from datetime import datetime
import logging

logger = logging.getLogger(__name__)


class PersistentGapFill:
    """
    Handles persistent storage of gap-filled data with atomic writes and change logging.
    """
    
    def __init__(self, data_dir: str = "data_cache", changelog_file: str = "gap_fill_changelog.json"):
        self.data_dir = data_dir
        self.changelog_file = os.path.join(data_dir, changelog_file)
        self._ensure_data_dir()
        self._load_changelog()
    
    def _ensure_data_dir(self):
        """Ensure data directory exists."""
        os.makedirs(self.data_dir, exist_ok=True)
    
    def _load_changelog(self) -> Dict[str, Any]:
        """Load change log from disk."""
        if os.path.exists(self.changelog_file):
            try:
                with open(self.changelog_file, 'r') as f:
                    return json.load(f)
            except Exception as e:
                logger.warning(f"Failed to load changelog: {e}")
        return {"changes": [], "last_updated": None}
    
    def _save_changelog(self, changelog: Dict[str, Any]):
        """Save change log to disk."""
        try:
            changelog["last_updated"] = datetime.now().isoformat()
            with open(self.changelog_file, 'w') as f:
                json.dump(changelog, f, indent=2)
        except Exception as e:
            logger.error(f"Failed to save changelog: {e}")
    
    def _get_symbol_file(self, symbol: str) -> str:
        """Get file path for symbol data."""
        return os.path.join(self.data_dir, f"{symbol}.parquet")
    
    def _get_temp_file(self, symbol: str) -> str:
        """Get temporary file path for atomic write."""
        return os.path.join(self.data_dir, f"{symbol}.tmp.parquet")
    
    def load_symbol_data(self, symbol: str) -> Optional[pd.DataFrame]:
        """
        Load existing symbol data from persistent storage.
        
        Args:
            symbol: Symbol to load
            
        Returns:
            DataFrame with symbol data or None if not found
        """
        file_path = self._get_symbol_file(symbol)
        if os.path.exists(file_path):
            try:
                df = pd.read_parquet(file_path)
                logger.info(f"Loaded {len(df)} bars for {symbol} from cache")
                return df
            except Exception as e:
                logger.warning(f"Failed to load cached data for {symbol}: {e}")
        return None
    
    def save_symbol_data(self, symbol: str, df: pd.DataFrame, 
                        last_before: Optional[pd.Timestamp] = None,
                        bars_added: int = 0) -> bool:
        """
        Atomically save symbol data with change logging.
        
        Args:
            symbol: Symbol name
            df: DataFrame to save
            last_before: Last timestamp before gap-fill
            bars_added: Number of bars added
            
        Returns:
            True if successful, False otherwise
        """
        if df.empty:
            logger.warning(f"Attempting to save empty DataFrame for {symbol}")
            return False
        
        temp_file = self._get_temp_file(symbol)
        final_file = self._get_symbol_file(symbol)
        
        try:
            # Write to temporary file
            df.to_parquet(temp_file, index=True)
            
            # Force filesystem sync
            if hasattr(os, 'sync'):
                os.sync()
            
            # Atomic rename
            shutil.move(temp_file, final_file)
            
            # Log the change
            changelog = self._load_changelog()
            last_after = df.index.max() if isinstance(df.index, pd.DatetimeIndex) else df['date'].max()
            
            change_entry = {
                "timestamp": datetime.now().isoformat(),
                "symbol": symbol,
                "last_before": last_before.isoformat() if last_before else None,
                "last_after": last_after.isoformat() if pd.notna(last_after) else None,
                "bars_added": bars_added,
                "total_bars": len(df)
            }
            
            changelog["changes"].append(change_entry)
            
            # Keep only last 100 changes to prevent file bloat
            if len(changelog["changes"]) > 100:
                changelog["changes"] = changelog["changes"][-100:]
            
            self._save_changelog(changelog)
            
            logger.info(f"Atomically saved {len(df)} bars for {symbol} (added {bars_added})")
            return True
            
        except Exception as e:
            logger.error(f"Failed to save data for {symbol}: {e}")
            # Clean up temp file if it exists
            if os.path.exists(temp_file):
                try:
                    os.remove(temp_file)
                except:
                    pass
            return False
    
    def get_changelog_summary(self, last_n: int = 10) -> Dict[str, Any]:
        """
        Get summary of recent changes.
        
        Args:
            last_n: Number of recent changes to include
            
        Returns:
            Dictionary with change summary
        """
        changelog = self._load_changelog()
        recent_changes = changelog["changes"][-last_n:] if changelog["changes"] else []
        
        summary = {
            "total_changes": len(changelog["changes"]),
            "recent_changes": recent_changes,
            "last_updated": changelog.get("last_updated"),
            "symbols_updated": len(set(change["symbol"] for change in changelog["changes"])),
            "total_bars_added": sum(change["bars_added"] for change in changelog["changes"])
        }
        
        return summary
    
    def cleanup_old_temp_files(self):
        """Clean up any leftover temporary files."""
        try:
            for file in os.listdir(self.data_dir):
                if file.endswith('.tmp.parquet'):
                    temp_path = os.path.join(self.data_dir, file)
                    os.remove(temp_path)
                    logger.info(f"Cleaned up temp file: {file}")
        except Exception as e:
            logger.warning(f"Failed to cleanup temp files: {e}")


def persist_gap_fill(df_symbol: pd.DataFrame, symbol: str, fetch_func, 
                    persistent_store: PersistentGapFill,
                    max_days: int = 10) -> pd.DataFrame:
    """
    Enhanced gap-fill with persistent storage.
    
    Args:
        df_symbol: Existing symbol data
        symbol: Symbol name
        fetch_func: Function to fetch new data
        persistent_store: Persistent storage instance
        max_days: Maximum days to fetch
        
    Returns:
        DataFrame with gap-filled data
    """
    if df_symbol is None or df_symbol.empty:
        return df_symbol
    
    # Ensure UTC datetime handling
    if isinstance(df_symbol.index, pd.DatetimeIndex):
        df_symbol = df_symbol.copy()
        if df_symbol.index.tz is None:
            df_symbol.index = df_symbol.index.tz_localize("UTC")
        else:
            df_symbol.index = df_symbol.index.tz_convert("UTC")
        last_dt = df_symbol.index.max()
    else:
        # Handle column-based date
        df_symbol = df_symbol.copy()
        df_symbol["date"] = pd.to_datetime(df_symbol["date"], utc=True, errors="coerce")
        df_symbol = df_symbol.dropna(subset=["date"]).sort_values("date")
        last_dt = df_symbol["date"].max()
    
    # Calculate gap to fill
    now_ist = pd.Timestamp.now(tz="Asia/Kolkata")
    market_closed_today = now_ist.hour >= 16 or (now_ist.hour == 15 and now_ist.minute >= 40)
    target_ist = now_ist.normalize() if not market_closed_today else now_ist
    end_utc = target_ist.tz_convert("UTC")
    
    start_utc = (last_dt + pd.Timedelta(days=1)).normalize().tz_convert("UTC")
    
    if (end_utc - start_utc).days <= 0:
        return df_symbol  # up to date
    
    if (end_utc - start_utc).days > max_days:
        end_utc = start_utc + pd.Timedelta(days=max_days)
    
    try:
        # Fetch new data
        add = fetch_func(symbol, start_utc, end_utc)
        
        if add is None or add.empty:
            return df_symbol
        
        # Process fetched data
        add["date"] = pd.to_datetime(add["date"], utc=True, errors="coerce")
        add = add.dropna(subset=["date"]).sort_values("date")
        
        # Combine data
        if isinstance(df_symbol.index, pd.DatetimeIndex):
            add_df = add.set_index("date")
            out = pd.concat([df_symbol, add_df]).drop_duplicates().sort_index()
        else:
            out = (
                pd.concat([df_symbol, add], ignore_index=True)
                .drop_duplicates(subset=["date"])
                .sort_values("date")
            )
        
        # Persist the updated data
        bars_added = len(add)
        persistent_store.save_symbol_data(symbol, out, last_before=last_dt, bars_added=bars_added)
        
        logger.info(f"Gap-filled {symbol}: added {bars_added} bars, total now {len(out)}")
        return out
        
    except Exception as e:
        logger.warning(f"Failed to gap-fill {symbol}: {e}")
        return df_symbol



