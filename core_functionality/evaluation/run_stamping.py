"""
Run stamping for reproducibility and audit trails.

This module provides functions to stamp each backtest run with
commit hash, config hash, data hash, and RNG seed for full reproducibility.
"""

import hashlib
import json
import subprocess
import os
import pandas as pd
from typing import Dict, Any, Optional
import logging

logger = logging.getLogger(__name__)

def sha_hash(obj: Any) -> str:
    """Generate SHA256 hash of an object."""
    try:
        if isinstance(obj, dict):
            # Sort keys for consistent hashing
            obj_str = json.dumps(obj, sort_keys=True, default=str)
        else:
            obj_str = str(obj)
        return hashlib.sha256(obj_str.encode()).hexdigest()[:12]
    except Exception as e:
        logger.warning(f"Hash generation failed: {e}")
        return "unknown"

def get_git_commit() -> str:
    """Get current git commit hash."""
    try:
        result = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"],
            capture_output=True,
            text=True,
            timeout=5
        )
        if result.returncode == 0:
            return result.stdout.strip()
        else:
            return "dirty"
    except Exception:
        return "no-git"

def get_config_hash(config: Dict[str, Any]) -> str:
    """Generate hash of configuration parameters."""
    # Remove non-deterministic fields
    clean_config = config.copy()
    for key in ["timestamp", "run_id", "random_seed"]:
        clean_config.pop(key, None)
    
    return sha_hash(clean_config)

def get_data_hash(price_panel: pd.DataFrame) -> str:
    """Generate hash of price data for reproducibility checking."""
    try:
        # Hash each column's data
        column_hashes = {}
        for col in price_panel.columns:
            # Use pandas hash_array for efficient hashing
            col_data = price_panel[col].fillna(0).values
            column_hashes[col] = int(pd.util.hash_array(col_data))
        
        return sha_hash(column_hashes)
    except Exception as e:
        logger.warning(f"Data hash generation failed: {e}")
        return "unknown"

def get_rng_seed() -> str:
    """Get current RNG seed."""
    seed = os.environ.get("PYTHONHASHSEED", "unset")
    if seed == "unset":
        # Try to get numpy random state
        try:
            import numpy as np
            state = np.random.get_state()
            seed = str(hash(str(state[1][:5])))  # Hash first few values
        except Exception:
            seed = "unknown"
    return seed

def create_run_stamp(config: Dict[str, Any], price_panel: Optional[pd.DataFrame] = None) -> Dict[str, str]:
    """
    Create a comprehensive run stamp for reproducibility.
    
    Args:
        config: Configuration dictionary
        price_panel: Price data panel (optional)
        
    Returns:
        Dictionary with stamp information
    """
    stamp = {
        "commit": get_git_commit(),
        "config_hash": get_config_hash(config),
        "data_hash": get_data_hash(price_panel) if price_panel is not None else "no-data",
        "rng_seed": get_rng_seed(),
        "timestamp": pd.Timestamp.now(tz="UTC").isoformat(),
        "python_version": f"{os.sys.version_info.major}.{os.sys.version_info.minor}.{os.sys.version_info.micro}"
    }
    
    return stamp

def print_run_stamp(stamp: Dict[str, str]) -> None:
    """Print run stamp in a formatted way."""
    logger.info("=" * 60)
    logger.info("RUN STAMP (REPRODUCIBILITY)")
    logger.info("=" * 60)
    logger.info(f"Commit:     {stamp['commit']}")
    logger.info(f"Config:     {stamp['config_hash']}")
    logger.info(f"Data:       {stamp['data_hash']}")
    logger.info(f"RNG Seed:   {stamp['rng_seed']}")
    logger.info(f"Python:    {stamp['python_version']}")
    logger.info(f"Timestamp: {stamp['timestamp']}")
    logger.info("=" * 60)

def save_run_stamp(stamp: Dict[str, str], filepath: str) -> None:
    """Save run stamp to file."""
    try:
        with open(filepath, 'w') as f:
            json.dump(stamp, f, indent=2)
        logger.info(f"Run stamp saved to {filepath}")
    except Exception as e:
        logger.error(f"Failed to save run stamp: {e}")

def load_run_stamp(filepath: str) -> Optional[Dict[str, str]]:
    """Load run stamp from file."""
    try:
        with open(filepath, 'r') as f:
            return json.load(f)
    except Exception as e:
        logger.warning(f"Failed to load run stamp: {e}")
        return None

def compare_run_stamps(stamp1: Dict[str, str], stamp2: Dict[str, str]) -> Dict[str, bool]:
    """
    Compare two run stamps to identify differences.
    
    Args:
        stamp1: First run stamp
        stamp2: Second run stamp
        
    Returns:
        Dictionary indicating which fields match
    """
    comparison = {}
    for key in stamp1:
        if key in stamp2:
            comparison[key] = stamp1[key] == stamp2[key]
        else:
            comparison[key] = False
    
    return comparison

def validate_reproducibility(stamp: Dict[str, str], expected_stamp: Optional[Dict[str, str]] = None) -> bool:
    """
    Validate that a run is reproducible.
    
    Args:
        stamp: Current run stamp
        expected_stamp: Expected stamp (if None, checks for deterministic fields)
        
    Returns:
        True if reproducible, False otherwise
    """
    if expected_stamp is None:
        # Check that deterministic fields are present
        required_fields = ["commit", "config_hash", "data_hash"]
        return all(field in stamp and stamp[field] != "unknown" for field in required_fields)
    
    # Compare with expected stamp
    comparison = compare_run_stamps(stamp, expected_stamp)
    
    # Critical fields must match
    critical_fields = ["commit", "config_hash", "data_hash"]
    return all(comparison.get(field, False) for field in critical_fields)

# Example usage and testing
def test_run_stamping():
    """Test run stamping functionality."""
    
    # Sample config
    config = {
        "start_date": "2023-01-01",
        "end_date": "2023-06-30",
        "universe": "nifty_50",
        "max_symbols": 10,
        "cost_bps": 5.0
    }
    
    # Sample price data
    dates = pd.date_range("2023-01-01", periods=100, freq="B")
    symbols = ["AAPL", "GOOGL", "MSFT"]
    price_panel = pd.DataFrame(
        np.random.randn(len(dates), len(symbols)),
        index=dates,
        columns=symbols
    )
    
    # Create stamp
    stamp = create_run_stamp(config, price_panel)
    
    # Print stamp
    print_run_stamp(stamp)
    
    # Test reproducibility
    is_reproducible = validate_reproducibility(stamp)
    print(f"Reproducible: {is_reproducible}")
    
    # Test comparison
    stamp2 = create_run_stamp(config, price_panel)
    comparison = compare_run_stamps(stamp, stamp2)
    print(f"Comparison: {comparison}")
    
    print("✅ Run stamping tests completed")

if __name__ == "__main__":
    test_run_stamping()

