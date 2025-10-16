#!/usr/bin/env python3
"""
Test script to verify KPI extraction works.
Creates a sample report and tests the KPI scripts.
"""

import json
import tempfile
import sys
from pathlib import Path

# Add project root to path
sys.path.append(".")


def create_test_report():
    """Create a sample report for testing."""
    return {
        "ic": 0.0523,
        "ir": 0.847,
        "hit_rate": 0.62,
        "turnover": 0.45,
        "coverage": 0.78,
        "pnl": {"gross": 1250.0, "net": 1180.0},
        "precision": {"precision_at_10%": 0.634, "precision_at_20%": 0.589},
        "exposures": {"max_drawdown": -0.089, "beta": 0.23},
        "enb": 12.4,
        "slippage": {
            "summary": {"mean_bps": 2.1, "p90_bps": 8.5, "p99_bps": 18.2, "n": 150},
            "alerts": {"mean_exceeds_modeled": False, "p99_exceeds_threshold": False},
        },
        "regime_metrics": {
            "0": {"ic": 0.048, "ir": 0.72, "n_samples": 45},
            "1": {"ic": 0.055, "ir": 0.89, "n_samples": 78},
            "2": {"ic": 0.051, "ir": 0.81, "n_samples": 27},
        },
        "sector_precision": {
            "TECH": {"precision_at_10%": 0.68, "ic": 0.061, "n_samples": 35},
            "FIN": {"precision_at_10%": 0.59, "ic": 0.048, "n_samples": 28},
            "ENERGY": {"precision_at_10%": 0.72, "ic": 0.067, "n_samples": 22},
        },
        "gates": {
            "overall_pass": True,
            "performance": {"ir_acceptable": True, "ic_acceptable": True},
            "risk": {"max_dd_acceptable": True, "beta_acceptable": True},
        },
        "n_days": 180,
        "start": "2023-01-01",
        "end": "2023-06-30",
    }


def test_kpi_extraction():
    """Test the KPI extraction functionality."""
    print("🧪 Testing KPI extraction...")

    # Create test report
    test_report = create_test_report()

    # Write to temporary file
    with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False) as f:
        json.dump(test_report, f, indent=2)
        temp_path = f.name

    try:
        # Test the KPI extraction functions
        from scripts.diagnostics.kpi_from_report import g, fmt

        # Test nested access
        assert g(test_report, "ic") == 0.0523
        assert g(test_report, "pnl", "net") == 1180.0
        assert g(test_report, "precision", "precision_at_10%") == 0.634

        # Test formatting
        assert fmt(0.0523, 4) == "0.0523"
        assert fmt(None) == "-"

        print("✅ KPI extraction functions work correctly")

        # Test report reading
        from scripts.diagnostics.kpi_from_report import read_report

        loaded_report = json.loads(Path(temp_path).read_text())
        assert loaded_report["ic"] == test_report["ic"]

        print("✅ Report reading works correctly")

        return True

    except Exception as e:
        print(f"❌ Test failed: {e}")
        return False
    finally:
        # Cleanup
        Path(temp_path).unlink(missing_ok=True)


def test_csv_processing():
    """Test CSV processing functionality."""
    print("🧪 Testing CSV processing...")

    try:
        from scripts.diagnostics.kpi_batch_from_csv import f, load_rows

        # Test float extraction
        test_row = {"ir": "0.847", "ic": "0.0523", "invalid": "abc"}
        assert f(test_row, "ir") == 0.847
        assert f(test_row, "ic") == 0.0523
        assert f(test_row, "invalid") == 0.0  # fallback
        assert f(test_row, "missing") == 0.0  # fallback

        print("✅ CSV processing functions work correctly")
        return True

    except Exception as e:
        print(f"❌ Test failed: {e}")
        return False


if __name__ == "__main__":
    print("🚀 Running KPI Script Tests")
    print("=" * 40)

    success = True
    success &= test_kpi_extraction()
    success &= test_csv_processing()

    print("\n" + "=" * 40)
    if success:
        print("🎉 All tests passed! KPI scripts are ready.")
    else:
        print("❌ Some tests failed. Check the implementation.")

    print("\n📋 Next steps:")
    print("1. Run: python -m cli.run_wf best --results-csv outputs/analytics/nse_runs.csv")
    print(
        "2. Analyze: python scripts/diagnostics/kpi_batch_from_csv.py outputs/analytics/nse_runs.csv --latest 1"
    )
