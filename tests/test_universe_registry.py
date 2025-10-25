"""
Unit tests for the universe registry module.
"""
import pandas as pd
import pytest
from pathlib import Path
from unittest.mock import patch, mock_open
from core_functionality.universe_registry import load_universe, to_provider_symbol, UNIVERSES_DIR


def test_to_provider_symbol():
    """Test symbol normalization function."""
    # Basic normalization
    assert to_provider_symbol("RELIANCE", ".NS") == "RELIANCE.NS"
    assert to_provider_symbol("TCS", ".NS") == "TCS.NS"
    
    # Already has suffix
    assert to_provider_symbol("RELIANCE.NS", ".NS") == "RELIANCE.NS"
    assert to_provider_symbol("TCS.NS", ".NS") == "TCS.NS"
    
    # Empty suffix
    assert to_provider_symbol("RELIANCE", "") == "RELIANCE"
    assert to_provider_symbol("RELIANCE.NS", "") == "RELIANCE.NS"
    
    # Whitespace handling
    assert to_provider_symbol("  RELIANCE  ", ".NS") == "RELIANCE.NS"
    assert to_provider_symbol("tcs", ".NS") == "TCS.NS"


def test_static_universe_loads():
    """Test loading static universe files."""
    # Create a temporary CSV file
    test_csv = UNIVERSES_DIR / "test_universe.latest.csv"
    UNIVERSES_DIR.mkdir(parents=True, exist_ok=True)
    
    test_data = pd.DataFrame({
        "symbol": ["RELIANCE", "TCS", "HDFCBANK", "INFY", "WIPRO"]
    })
    test_data.to_csv(test_csv, index=False)
    
    try:
        # Mock the universe files to include our test universe
        test_config = {
            "test_universe": {
                "pit": UNIVERSES_DIR / "test_universe.membership.parquet",
                "static": test_csv
            }
        }
        
        with patch('core_functionality.universe_registry.UNIVERSE_FILES', test_config):
            # Test loading without suffix
            symbols = load_universe("test_universe", normalize_suffix="")
            assert len(symbols) == 5
            assert "RELIANCE" in symbols
            assert "TCS" in symbols
            
            # Test loading with suffix
            symbols_with_suffix = load_universe("test_universe", normalize_suffix=".NS")
            assert len(symbols_with_suffix) == 5
            assert "RELIANCE.NS" in symbols_with_suffix
            assert "TCS.NS" in symbols_with_suffix
            
            # Test sorting
            assert symbols == sorted(symbols)
            assert symbols_with_suffix == sorted(symbols_with_suffix)
        
    finally:
        # Cleanup
        if test_csv.exists():
            test_csv.unlink()


def test_pit_filters_by_date(tmp_path, monkeypatch):
    """Test PIT (Point-in-Time) filtering by date."""
    # Create a temporary PIT parquet file
    test_pit = tmp_path / "test_universe.membership.parquet"
    
    # Create PIT data with membership changes
    pit_data = pd.DataFrame({
        "date": [
            "2023-01-01", "2023-01-01", "2023-01-01",  # Initial members
            "2023-06-01", "2023-06-01",  # RELIANCE exits, NEWSTOCK enters
            "2023-12-01", "2023-12-01"   # TCS exits, ANOTHER enters
        ],
        "symbol": [
            "RELIANCE", "TCS", "HDFCBANK",  # Initial
            "RELIANCE", "NEWSTOCK",  # June changes
            "TCS", "ANOTHER"  # December changes
        ],
        "in": [
            True, True, True,  # Initial members
            False, True,  # RELIANCE exits, NEWSTOCK enters
            False, True   # TCS exits, ANOTHER enters
        ]
    })
    
    # Convert dates to datetime
    pit_data["date"] = pd.to_datetime(pit_data["date"]).dt.tz_localize("UTC")
    pit_data.to_parquet(test_pit)
    
    # Mock the universe files to point to our test file
    test_config = {
        "test_universe": {
            "pit": test_pit,
            "static": tmp_path / "nonexistent.csv"
        }
    }
    
    with patch('core_functionality.universe_registry.UNIVERSE_FILES', test_config):
        # Test loading as of January 2023 (initial members)
        symbols_jan = load_universe("test_universe", 
                                   asof=pd.Timestamp("2023-01-15", tz="UTC"),
                                   normalize_suffix="")
        assert len(symbols_jan) == 3
        assert "RELIANCE" in symbols_jan
        assert "TCS" in symbols_jan
        assert "HDFCBANK" in symbols_jan
        
        # Test loading as of July 2023 (after June changes)
        symbols_july = load_universe("test_universe", 
                                   asof=pd.Timestamp("2023-07-15", tz="UTC"),
                                   normalize_suffix="")
        assert len(symbols_july) == 3
        assert "TCS" in symbols_july  # Still in
        assert "HDFCBANK" in symbols_july  # Still in
        assert "NEWSTOCK" in symbols_july  # New member
        assert "RELIANCE" not in symbols_july  # Exited
        
        # Test loading as of December 2023 (after December changes)
        symbols_dec = load_universe("test_universe", 
                                  asof=pd.Timestamp("2023-12-15", tz="UTC"),
                                  normalize_suffix="")
        assert len(symbols_dec) == 3
        assert "HDFCBANK" in symbols_dec  # Still in
        assert "NEWSTOCK" in symbols_dec  # Still in
        assert "ANOTHER" in symbols_dec  # New member
        assert "TCS" not in symbols_dec  # Exited
        assert "RELIANCE" not in symbols_dec  # Still out


def test_fallback_to_static():
    """Test fallback to static file when PIT file doesn't exist."""
    # Create a static file
    test_static = UNIVERSES_DIR / "fallback_test.latest.csv"
    UNIVERSES_DIR.mkdir(parents=True, exist_ok=True)
    
    test_data = pd.DataFrame({
        "symbol": ["STATIC1", "STATIC2", "STATIC3"]
    })
    test_data.to_csv(test_static, index=False)
    
    try:
        # Mock universe files with non-existent PIT file
        test_config = {
            "fallback_test": {
                "pit": UNIVERSES_DIR / "nonexistent.membership.parquet",
                "static": test_static
            }
        }
        
        with patch('core_functionality.universe_registry.UNIVERSE_FILES', test_config):
            symbols = load_universe("fallback_test", 
                                  asof=pd.Timestamp("2023-01-01", tz="UTC"),
                                  normalize_suffix="")
            assert len(symbols) == 3
            assert "STATIC1" in symbols
            assert "STATIC2" in symbols
            assert "STATIC3" in symbols
            
    finally:
        # Cleanup
        if test_static.exists():
            test_static.unlink()


def test_unknown_universe():
    """Test error handling for unknown universe."""
    with pytest.raises(ValueError, match="Unknown universe: nonexistent"):
        load_universe("nonexistent")


def test_no_files_found():
    """Test error handling when no universe files exist."""
    test_config = {
        "empty_universe": {
            "pit": UNIVERSES_DIR / "nonexistent.membership.parquet",
            "static": UNIVERSES_DIR / "nonexistent.latest.csv"
        }
    }
    
    with patch('core_functionality.universe_registry.UNIVERSE_FILES', test_config):
        with pytest.raises(FileNotFoundError, match="No universe file found"):
            load_universe("empty_universe")


def test_pit_loading_error_fallback():
    """Test fallback to static when PIT loading fails."""
    # Create a static file
    test_static = UNIVERSES_DIR / "error_fallback.latest.csv"
    UNIVERSES_DIR.mkdir(parents=True, exist_ok=True)
    
    test_data = pd.DataFrame({
        "symbol": ["FALLBACK1", "FALLBACK2"]
    })
    test_data.to_csv(test_static, index=False)
    
    try:
        # Create a corrupted PIT file (empty)
        test_pit = UNIVERSES_DIR / "error_fallback.membership.parquet"
        test_pit.write_bytes(b"corrupted data")
        
        test_config = {
            "error_fallback": {
                "pit": test_pit,
                "static": test_static
            }
        }
        
        with patch('core_functionality.universe_registry.UNIVERSE_FILES', test_config):
            symbols = load_universe("error_fallback", 
                                  asof=pd.Timestamp("2023-01-01", tz="UTC"),
                                  normalize_suffix="")
            assert len(symbols) == 2
            assert "FALLBACK1" in symbols
            assert "FALLBACK2" in symbols
            
    finally:
        # Cleanup
        if test_static.exists():
            test_static.unlink()
        if test_pit.exists():
            test_pit.unlink()


if __name__ == "__main__":
    pytest.main([__file__])
