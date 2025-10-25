#!/usr/bin/env python3
"""
Guardrail Calibration Test
==========================

Quick test to validate the improved guardrail logic.
"""

import sys
sys.path.append('.')

from core.guardrail_engine import GuardrailEngine

def test_guardrail_calibration():
    """Test the improved guardrail logic with various scenarios."""
    
    print("GUARDRAIL CALIBRATION TEST")
    print("=" * 50)
    
    engine = GuardrailEngine()
    
    # Test scenarios
    test_cases = [
        {
            "name": "Perfect Day (CONTINUE)",
            "snapshot": {"nan_passers": 0, "latest_trading_day": "2025-10-22"},
            "kpis": {
                "pass_rate_pct": 8.0,
                "ir20d_neg_consec": 0,
                "realized_vol": 0.12,  # 12% in decimal
                "gross": 0.6,
                "offside_ok": True,
                "cost_bps": 30
            },
            "candidates": {"count": 5, "tier_a_count": 2},
            "breadth_state": "chop",
            "trace_meta": {"fresh_days": 1, "coverage_pct": 100}
        },
        {
            "name": "Vol Slightly High (CONTINUE - ≤1 YELLOW)",
            "snapshot": {"nan_passers": 0, "latest_trading_day": "2025-10-22"},
            "kpis": {
                "pass_rate_pct": 8.0,
                "ir20d_neg_consec": 0,
                "realized_vol": 0.18,  # 18% - slightly above band
                "gross": 0.6,
                "offside_ok": True,
                "cost_bps": 30
            },
            "candidates": {"count": 5, "tier_a_count": 2},
            "breadth_state": "chop",
            "trace_meta": {"fresh_days": 1, "coverage_pct": 100}
        },
        {
            "name": "Multiple Issues (MONITOR - >1 YELLOW)",
            "snapshot": {"nan_passers": 0, "latest_trading_day": "2025-10-22"},
            "kpis": {
                "pass_rate_pct": 3.0,  # Low pass rate
                "ir20d_neg_consec": 0,
                "realized_vol": 0.20,  # High vol
                "gross": 0.6,
                "offside_ok": True,
                "cost_bps": 50  # High costs
            },
            "candidates": {"count": 2, "tier_a_count": 1},
            "breadth_state": "chop",
            "trace_meta": {"fresh_days": 1, "coverage_pct": 100}
        },
        {
            "name": "IR20D Only Failure (MONITOR - debounced)",
            "snapshot": {"nan_passers": 0, "latest_trading_day": "2025-10-22"},
            "kpis": {
                "pass_rate_pct": 8.0,
                "ir20d_neg_consec": 3,  # IR20D failure
                "realized_vol": 0.12,
                "gross": 0.6,
                "offside_ok": True,
                "cost_bps": 30
            },
            "candidates": {"count": 5, "tier_a_count": 2},
            "breadth_state": "chop",
            "trace_meta": {"fresh_days": 1, "coverage_pct": 100}
        },
        {
            "name": "IR20D + Other Failure (PAUSE)",
            "snapshot": {"nan_passers": 0, "latest_trading_day": "2025-10-22"},
            "kpis": {
                "pass_rate_pct": 8.0,
                "ir20d_neg_consec": 3,  # IR20D failure
                "realized_vol": 0.12,
                "gross": 1.2,  # Gross violation
                "offside_ok": True,
                "cost_bps": 30
            },
            "candidates": {"count": 5, "tier_a_count": 2},
            "breadth_state": "chop",
            "trace_meta": {"fresh_days": 1, "coverage_pct": 100}
        },
        {
            "name": "Risk-off State (MONITOR)",
            "snapshot": {"nan_passers": 0, "latest_trading_day": "2025-10-22"},
            "kpis": {
                "pass_rate_pct": 8.0,
                "ir20d_neg_consec": 0,
                "realized_vol": 0.12,
                "gross": 0.6,
                "offside_ok": True,
                "cost_bps": 30
            },
            "candidates": {"count": 5, "tier_a_count": 2},
            "breadth_state": "risk_off",  # Risk-off state
            "trace_meta": {"fresh_days": 1, "coverage_pct": 100}
        }
    ]
    
    for i, test_case in enumerate(test_cases, 1):
        print(f"\nTest {i}: {test_case['name']}")
        print("-" * 40)
        
        result = engine.run(
            test_case["snapshot"],
            test_case["kpis"],
            test_case["candidates"],
            test_case["breadth_state"],
            test_case["trace_meta"]
        )
        
        print(f"Decision: {result.decision}")
        print(f"Reasons: {len(result.reasons)}")
        for reason in result.reasons:
            print(f"  - {reason}")
        
        # Expected results
        expected = {
            "Perfect Day (CONTINUE)": "CONTINUE",
            "Vol Slightly High (CONTINUE - ≤1 YELLOW)": "CONTINUE",
            "Multiple Issues (MONITOR - >1 YELLOW)": "MONITOR",
            "IR20D Only Failure (MONITOR - debounced)": "MONITOR",
            "IR20D + Other Failure (PAUSE)": "PAUSE",
            "Risk-off State (MONITOR)": "MONITOR"
        }
        
        expected_decision = expected[test_case["name"]]
        status = "✓" if result.decision == expected_decision else "✗"
        print(f"Expected: {expected_decision} {status}")
    
    print("\n" + "=" * 50)
    print("CALIBRATION TEST COMPLETE")
    print("=" * 50)

if __name__ == "__main__":
    test_guardrail_calibration()


