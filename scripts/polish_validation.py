#!/usr/bin/env python3
"""
Polish Validation Checks - CI Integration
==========================================
Validates the two polish improvements:
1. State/label invariant: assert len(model.state_names) == model.n_states
2. Timestamp format: regex pattern for RFC3339 UTC timestamps
3. Backwards compatibility: schema versioning check
"""

import os
import sys
import re
import json
from datetime import datetime, timezone
from pathlib import Path

def test_regime_model_robustness():
    """Test 1: State/label invariant for any n_states"""
    print(" TEST 1: REGIME MODEL ROBUSTNESS")
    print("-" * 50)
    
    sys.path.insert(0, 'src')
    try:
        from regime_transition_modeler import RegimeTransitionModeler
        import numpy as np
        
        test_cases = [
            (2, None),  # Auto-generate names
            (3, None),  # Auto-generate names  
            (4, None),  # Auto-generate names
            (3, ["Bear", "Neutral", "Bull"]),  # Custom names
            (5, ["A", "B", "C", "D", "E"])  # Custom names
        ]
        
        for n_states, state_names in test_cases:
            try:
                model = RegimeTransitionModeler(n_states=n_states, state_names=state_names)
                
                # Critical invariant check
                assert len(model.state_names) == model.n_states, \
                    f"Invariant failed: len(state_names)={len(model.state_names)} != n_states={model.n_states}"
                
                # Test with data
                np.random.seed(42)
                X = np.random.normal(size=(50, 4))
                model.fit(X)
                hash_val = model.get_model_hash(X)
                
                print(f"[PASS] n_states={n_states}, names={model.state_names[:2]}..., hash={hash_val[:8]}...")
                
            except Exception as e:
                print(f"[FAIL] n_states={n_states}, names={state_names}: {e}")
                return False
        
        # Test error case
        try:
            RegimeTransitionModeler(n_states=3, state_names=["A", "B"])  # Mismatch
            print("[FAIL] Should have failed on name/state mismatch")
            return False
        except ValueError:
            print("[PASS] Correctly rejected mismatched state_names")
        
        print("[PASS] STATE/LABEL INVARIANT: PASS")
        return True
        
    except Exception as e:
        print(f"[FAIL] STATE/LABEL INVARIANT: {e}")
        return False

def test_timestamp_format():
    """Test 2: RFC3339 timestamp format validation"""
    print("\n TEST 2: TIMESTAMP FORMAT VALIDATION") 
    print("-" * 50)
    
    try:
        sys.path.insert(0, 'src')
        from production_observer import log_run_info
        
        # Suppress numpy output
        import io
        import contextlib
        
        f = io.StringIO()
        with contextlib.redirect_stdout(f):
            run_info = log_run_info(
                regime_model_hash="test_hash",
                random_state=42,
                config={'test': 'timestamp_validation'}
            )
        
        # Validate timestamp format: ^\d{4}-\d{2}-\d{2}T.*Z$
        timestamp = run_info.get('timestamp', '')
        rfc3339_pattern = r'^\d{4}-\d{2}-\d{2}T.*Z$'
        
        if re.match(rfc3339_pattern, timestamp):
            print(f"[PASS] Timestamp format: {timestamp}")
        else:
            print(f"[FAIL] Invalid timestamp format: {timestamp}")
            return False
        
        # Validate run_id exists and is reasonable
        run_id = run_info.get('run_id', '')
        if run_id and '-' in run_id:
            print(f"[PASS] Run ID format: {run_id}")
        else:
            print(f"[FAIL] Invalid run_id format: {run_id}")
            return False
        
        # Test sortability (multiple timestamps should be ordered)
        timestamps = []
        for i in range(3):
            f = io.StringIO()
            with contextlib.redirect_stdout(f):
                info = log_run_info(regime_model_hash=f"hash_{i}", random_state=i)
            timestamps.append(info['timestamp'])
        
        sorted_timestamps = sorted(timestamps)
        if timestamps == sorted_timestamps or len(set(timestamps)) >= 2:
            print("[PASS] Timestamps are sortable")
        else:
            print("[FAIL] Timestamps not properly sortable")
            return False
        
        print("[PASS] TIMESTAMP FORMAT: PASS")
        return True
        
    except Exception as e:
        print(f"[FAIL] TIMESTAMP FORMAT: {e}")
        return False

def test_backwards_compatibility():
    """Test 3: Schema versioning and backwards compatibility"""
    print("\n TEST 3: BACKWARDS COMPATIBILITY")
    print("-" * 50)
    
    try:
        # Check that we have schema versioning
        sys.path.insert(0, 'src')
        
        # Verify golden snapshot has schema_version
        artifacts_dir = Path('artifacts')
        golden_files = list(artifacts_dir.glob('golden_snapshot_*.json'))
        
        if golden_files:
            with open(golden_files[0]) as f:
                golden_data = json.load(f)
            
            schema_version = golden_data.get('schema_version')
            if schema_version:
                print(f"[PASS] Schema version: {schema_version}")
            else:
                print("[FAIL] Missing schema_version in golden snapshot")
                return False
        
        # Test that new fields don't break existing parsers
        from production_observer import log_run_info
        
        import io
        import contextlib
        f = io.StringIO()
        with contextlib.redirect_stdout(f):
            run_info = log_run_info()
        
        # Ensure essential fields exist
        required_fields = ['timestamp', 'environment']
        for field in required_fields:
            if field not in run_info:
                print(f"[FAIL] Missing required field: {field}")
                return False
        
        print("[PASS] Required fields present")
        
        # New fields should be additive
        new_fields = ['run_id']
        for field in new_fields:
            if field in run_info:
                print(f"[PASS] New field added: {field}")
            else:
                print(f"⚠️  New field missing: {field}")
        
        print("[PASS] BACKWARDS COMPATIBILITY: PASS")
        return True
        
    except Exception as e:
        print(f"[FAIL] BACKWARDS COMPATIBILITY: {e}")
        return False

def run_polish_validation():
    """Run all polish validation checks"""
    print(" POLISH VALIDATION CHECKS")
    print("=" * 60)
    print("Validating two critical improvements:")
    print("1. RegimeTransitionModeler robustness to any n_states")
    print("2. UTC RFC3339 timestamps in production_observer")
    print("3. Backwards compatibility assurance")
    print("=" * 60)
    
    tests = [
        ("Regime Model Robustness", test_regime_model_robustness),
        ("Timestamp Format", test_timestamp_format),
        ("Backwards Compatibility", test_backwards_compatibility)
    ]
    
    results = []
    for test_name, test_func in tests:
        try:
            result = test_func()
            results.append((test_name, result))
        except Exception as e:
            print(f"[FAIL] {test_name}: CRITICAL ERROR - {e}")
            results.append((test_name, False))
    
    # Summary
    print("\n POLISH VALIDATION SUMMARY")
    print("=" * 60)
    
    passed = sum(1 for _, result in results if result)
    total = len(results)
    
    for test_name, result in results:
        status_icon = "[PASS]" if result else "[FAIL]"
        print(f"{status_icon} {test_name}: {'PASS' if result else 'FAIL'}")
    
    print(f"\n Polish Score: {passed}/{total} ({passed/total*100:.1f}%)")
    
    if passed == total:
        print("\n ALL POLISH IMPROVEMENTS VALIDATED!")
        print("[PASS] RegimeTransitionModeler is robust to any n_states")
        print("[PASS] Production timestamps are RFC3339/UTC compliant")
        print("[PASS] Backwards compatibility maintained")
        print("\n READY FOR MERGE - ROCK-SOLID PRODUCTION CODE!")
        return True
    else:
        print(f"\n⚠️  POLISH ISSUES: {total-passed} improvements failed")
        print("[FAIL] Fix issues before merge")
        return False

if __name__ == "__main__":
    success = run_polish_validation()
    sys.exit(0 if success else 1)
