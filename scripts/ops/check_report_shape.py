#!/usr/bin/env python3
"""
Gate-Doctor acceptance script - checks report shape matches expected fields.
"""

import json
import sys


def check_report_shape(report_path: str) -> bool:
    """Check that report has all required fields for Gate Doctor."""
    try:
        with open(report_path, "r") as f:
            d = json.load(f)
    except Exception as e:
        print(f"Error loading report: {e}")
        return False
    
    # Check PnL section
    assert "pnl" in d, "Missing 'pnl' section"
    pnl_keys = ("n_days", "gross_ir", "net_ir", "max_drawdown")
    for k in pnl_keys:
        assert k in d["pnl"], f"Missing 'pnl.{k}'"
    
    # Check slippage section
    assert "sections" in d, "Missing 'sections'"
    assert "slippage" in d["sections"], "Missing 'sections.slippage'"
    sl = d["sections"]["slippage"]
    assert "metrics" in sl, "Missing 'sections.slippage.metrics'"
    assert "alerts" in sl, "Missing 'sections.slippage.alerts'"
    
    # Check trace section
    assert "trace" in d, "Missing 'trace'"
    assert "slippage_bps" in d["trace"], "Missing 'trace.slippage_bps'"
    
    # Check gates section
    assert "gates" in d, "Missing 'gates'"
    assert "costs" in d["gates"], "Missing 'gates.costs'"
    assert "slippage_data_sufficient" in d["gates"]["costs"], "Missing 'gates.costs.slippage_data_sufficient'"
    
    # Check meta section
    assert "meta" in d, "Missing 'meta'"
    assert "ensemble_features" in d["meta"], "Missing 'meta.ensemble_features'"
    
    # Check diagnostics section
    assert "diagnostics" in d, "Missing 'diagnostics'"
    assert "sizing" in d["diagnostics"], "Missing 'diagnostics.sizing'"
    
    return True


def main():
    if len(sys.argv) != 2:
        print("Usage: python check_report_shape.py <report.json>")
        return 1
    
    report_path = sys.argv[1]
    
    try:
        if check_report_shape(report_path):
            print("shape OK")
            return 0
        else:
            print("shape FAIL")
            return 1
    except AssertionError as e:
        print(f"shape FAIL: {e}")
        return 1
    except Exception as e:
        print(f"shape FAIL: {e}")
        return 1


if __name__ == "__main__":
    exit(main())

