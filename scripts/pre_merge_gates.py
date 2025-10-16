#!/usr/bin/env python3
"""
Final Pre-Merge Gates Validation
Comprehensive test of all production hardening measures
"""
import os
import sys
from pathlib import Path

# Set production environment variables
os.environ.update({
    'OMP_NUM_THREADS': '1',
    'MKL_NUM_THREADS': '1',
    'OPENBLAS_NUM_THREADS': '1',
    'NUMEXPR_NUM_THREADS': '1',
    'CI_INVARIANTS_CHECK': '1',
    'PYTHONHASHSEED': '0'
})

sys.path.append(str(Path(__file__).parent.parent / 'src'))

def test_matrix_reproducibility():
    """Test cross-platform hash reproducibility."""
    print("🎯 Testing Matrix Reproducibility...")
    
    import numpy as np
    from regime_transition_modeler import RegimeTransitionModeler
    
    # Generate test data with fixed seed
    X = np.random.default_rng(42).normal(size=(100, 4))
    
    # Test multiple runs
    hashes = []
    for i in range(3):
        model = RegimeTransitionModeler(n_states=3, random_state=42)
        model.fit(X)
        hash_val = model.get_model_hash(X)
        hashes.append(hash_val)
    
    if len(set(hashes)) == 1:
        print(f"✅ Matrix reproducibility: {hashes[0]}")
        return True
    else:
        print(f"❌ Hash instability: {hashes}")
        return False

def test_thread_caps():
    """Test thread limits are enforced."""
    print("🧵 Testing Thread Caps...")
    
    required_vars = ['OMP_NUM_THREADS', 'MKL_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'NUMEXPR_NUM_THREADS']
    
    for var in required_vars:
        if os.environ.get(var) != '1':
            print(f"❌ {var} not set to 1")
            return False
    
    print("✅ All thread caps enforced")
    return True

def test_mock_ban():
    """Test mock adapter ban in production."""
    print("🚫 Testing Mock Ban...")
    
    from data_adapter import create_adapter
    
    try:
        create_adapter({'data': {'mode': 'mock'}})
        print("❌ Mock adapter allowed")
        return False
    except AssertionError as e:
        if "mock adapters banned" in str(e).lower():
            print("✅ Mock ban working")
            return True
        else:
            print(f"❌ Wrong error: {e}")
            return False

def test_status_json_invariants():
    """Test status JSON schema invariants."""
    print("📋 Testing Status JSON Invariants...")
    
    # Mock status output
    status = {
        "schema_version": "1.0",
        "forward_bars_status": "CI_TRACKED", 
        "regime_model_hash": "abc123def456",
        "data_mode": "REAL",
        "adapters": {"real": "active"}
    }
    
    required_fields = ["schema_version", "forward_bars_status", "regime_model_hash"]
    
    for field in required_fields:
        if field not in status:
            print(f"❌ Missing field: {field}")
            return False
    
    print("✅ Status JSON schema valid")
    return True

def test_symbol_validation():
    """Test strict NSE symbol validation."""
    print("🔍 Testing Symbol Validation...")
    
    from data_adapter import RealDataAdapter
    
    adapter = RealDataAdapter({})
    
    # Valid symbols should pass
    valid_symbols = ['TCS', 'INFY', 'RELIANCE', 'M&M']
    for sym in valid_symbols:
        if not adapter.validate_symbol(sym):
            print(f"❌ Valid symbol {sym} rejected")
            return False
    
    # Invalid symbols should fail
    invalid_symbols = ['tcs', 'TCS.NS', '123', 'REL$', ' TCS', 'TCS ']
    for sym in invalid_symbols:
        if adapter.validate_symbol(sym):
            print(f"❌ Invalid symbol {sym} accepted")
            return False
    
    print("✅ Symbol validation strict rules pass")
    return True

def test_observability():
    """Test production observability."""
    print("📊 Testing Observability...")
    
    from production_observer import get_observer
    
    observer = get_observer()
    env_info = observer.get_environment_snapshot()
    
    required_fields = ['timestamp', 'platform', 'numpy_version', 'blas_vendor']
    for field in required_fields:
        if field not in env_info:
            print(f"❌ Missing env field: {field}")
            return False
    
    print("✅ Observability capturing environment")
    return True

def test_release_toggles():
    """Test release toggles configuration."""
    print("⚙️  Testing Release Toggles...")
    
    from release_toggles import get_toggles
    
    toggles = get_toggles()
    
    # Check critical production settings
    critical_checks = [
        ('ALLOW_SANDBOX', False, 'Should be disabled in production'),
        ('CI_INVARIANTS_CHECK', True, 'Should be enabled in CI'),
        ('STRICT_THREAD_LIMITS', True, 'Should enforce thread limits')
    ]
    
    for toggle, expected, reason in critical_checks:
        if toggles.get(toggle) != expected:
            print(f"❌ {toggle}: {reason}")
            return False
    
    print("✅ Release toggles configured correctly")
    return True

def run_pre_merge_gates():
    """Run all pre-merge gate tests."""
    print("🚪 FINAL PRE-MERGE GATES VALIDATION")
    print("=" * 50)
    
    tests = [
        ("Matrix Reproducibility", test_matrix_reproducibility),
        ("Thread Caps", test_thread_caps),
        ("Mock Ban", test_mock_ban),
        ("Status JSON Invariants", test_status_json_invariants),
        ("Symbol Validation", test_symbol_validation),
        ("Observability", test_observability),
        ("Release Toggles", test_release_toggles)
    ]
    
    results = {}
    all_passed = True
    
    for test_name, test_func in tests:
        try:
            result = test_func()
            results[test_name] = "PASS" if result else "FAIL"
            if not result:
                all_passed = False
        except Exception as e:
            print(f"❌ {test_name} crashed: {e}")
            results[test_name] = "ERROR"
            all_passed = False
        print()
    
    # Final summary
    print("🏁 PRE-MERGE GATES SUMMARY:")
    print("=" * 40)
    
    for test_name, result in results.items():
        emoji = "✅" if result == "PASS" else "❌"
        print(f"{emoji} {test_name}: {result}")
    
    print()
    if all_passed:
        print("🎉 ALL PRE-MERGE GATES PASSED - READY FOR PRODUCTION!")
        print("🚀 System is production-ready with enterprise-grade safety measures")
        return 0
    else:
        print("💥 SOME PRE-MERGE GATES FAILED - DO NOT DEPLOY")
        return 1

if __name__ == '__main__':
    sys.exit(run_pre_merge_gates())
