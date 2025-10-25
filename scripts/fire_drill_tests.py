#!/usr/bin/env python3
"""
Guardrail Fire Drill Tests
===========================

MONITOR and PAUSE fire drills to verify system behavior.
"""

import sys
sys.path.append('.')

import json
import tempfile
import shutil
from pathlib import Path
from core.guardrail_engine import GuardrailEngine

def backup_and_restore_policy():
    """Context manager to backup and restore policy file."""
    class PolicyBackup:
        def __init__(self):
            self.policy_path = Path("config/guards_policy.yaml")
            self.backup_path = None
        
        def __enter__(self):
            if self.policy_path.exists():
                self.backup_path = tempfile.mktemp(suffix='.yaml')
                shutil.copy2(self.policy_path, self.backup_path)
            return self
        
        def __exit__(self, exc_type, exc_val, exc_tb):
            if self.backup_path and Path(self.backup_path).exists():
                shutil.copy2(self.backup_path, self.policy_path)
                Path(self.backup_path).unlink()
    
    return PolicyBackup()

def run_monitor_fire_drill():
    """MONITOR fire drill: temporarily set vol_band_high to current vol - 10 bps."""
    print("MONITOR FIRE DRILL")
    print("=" * 30)
    
    with backup_and_restore_policy() as backup:
        try:
            # Read current policy
            with open("config/guards_policy.yaml", 'r') as f:
                policy_content = f.read()
            
            # Modify vol band to trigger MONITOR
            modified_content = policy_content.replace(
                "realized_vol_target: [0.09, 0.17]",
                "realized_vol_target: [0.09, 0.10]"  # Tighten upper bound to trigger MONITOR
            )
            
            # Write modified policy
            with open("config/guards_policy.yaml", 'w') as f:
                f.write(modified_content)
            
            # Test with allow_drift=True
            engine = GuardrailEngine(allow_drift=True)
            
            # Run test with vol above new band + low pass rate to trigger >1 YELLOW
            result = engine.run(
                {'nan_passers': 0, 'latest_trading_day': '2025-10-22'},
                {'pass_rate_pct': 3.0, 'ir20d_neg_consec': 0, 'realized_vol': 0.12, 'gross': 0.6, 'offside_ok': True, 'cost_bps': 30},
                {'count': 2, 'tier_a_count': 1},
                'chop',
                {'fresh_days': 1, 'coverage_pct': 100}
            )
            
            print(f"Decision: {result.decision}")
            print(f"Reasons: {len(result.reasons)}")
            for reason in result.reasons:
                print(f"  - {reason}")
            
            # Verify MONITOR behavior
            if result.decision == "MONITOR":
                print("[PASS] MONITOR fire drill successful - decision -> MONITOR")
                if any("vol out of band" in r for r in result.reasons):
                    print("[PASS] Vol out of band warning logged")
                else:
                    print("[WARN] Expected vol warning not found")
            else:
                print(f"[FAIL] MONITOR fire drill failed - expected MONITOR, got {result.decision}")
            
            return result.decision == "MONITOR"
            
        except Exception as e:
            print(f"[FAIL] MONITOR fire drill error: {e}")
            return False

def run_pause_fire_drill():
    """PAUSE fire drill: set ir20d threshold low and inject second RED."""
    print("\nPAUSE FIRE DRILL")
    print("=" * 30)
    
    with backup_and_restore_policy() as backup:
        try:
            # Read current policy
            with open("config/guards_policy.yaml", 'r') as f:
                policy_content = f.read()
            
            # Modify IR20D threshold to be more sensitive
            modified_content = policy_content.replace(
                "ir20d_consecutive: 3",
                "ir20d_consecutive: 1"  # More sensitive threshold
            )
            
            # Write modified policy
            with open("config/guards_policy.yaml", 'w') as f:
                f.write(modified_content)
            
            # Test with allow_drift=True
            engine = GuardrailEngine(allow_drift=True)
            
            # Run test with IR20D failure + other failure (gross violation)
            result = engine.run(
                {'nan_passers': 0, 'latest_trading_day': '2025-10-22'},
                {'pass_rate_pct': 8.0, 'ir20d_neg_consec': 1, 'realized_vol': 0.12, 'gross': 1.2, 'offside_ok': True, 'cost_bps': 30},
                {'count': 5, 'tier_a_count': 2},
                'risk_off',  # Risk-off state as second RED
                {'fresh_days': 1, 'coverage_pct': 100}
            )
            
            print(f"Decision: {result.decision}")
            print(f"Reasons: {len(result.reasons)}")
            for reason in result.reasons:
                print(f"  - {reason}")
            
            # Verify PAUSE behavior
            if result.decision == "PAUSE":
                print("[PASS] PAUSE fire drill successful - decision -> PAUSE")
                fail_count = sum(1 for r in result.reasons if r.startswith("FAIL"))
                if fail_count >= 2:
                    print("[PASS] Multiple failures detected (IR20D + other)")
                else:
                    print("[WARN] Expected multiple failures not found")
            else:
                print(f"[FAIL] PAUSE fire drill failed - expected PAUSE, got {result.decision}")
            
            return result.decision == "PAUSE"
            
        except Exception as e:
            print(f"[FAIL] PAUSE fire drill error: {e}")
            return False

def main():
    """Run both fire drills."""
    print("GUARDRAIL FIRE DRILL TESTS")
    print("=" * 50)
    print("Testing MONITOR and PAUSE behaviors...")
    
    # Run MONITOR fire drill
    monitor_success = run_monitor_fire_drill()
    
    # Run PAUSE fire drill
    pause_success = run_pause_fire_drill()
    
    # Summary
    print(f"\nFIRE DRILL SUMMARY:")
    print("=" * 30)
    print(f"MONITOR Drill: {'[PASS]' if monitor_success else '[FAIL]'}")
    print(f"PAUSE Drill: {'[PASS]' if pause_success else '[FAIL]'}")
    
    if monitor_success and pause_success:
        print(f"\nOVERALL: [PASS] - All fire drills successful")
        print("Guardrail system behaving correctly")
    else:
        print(f"\nOVERALL: [FAIL] - Some fire drills failed")
        print("Review guardrail logic and retest")

if __name__ == "__main__":
    main()
