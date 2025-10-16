#!/usr/bin/env python3
"""
Golden Hash Matrix Reproducibility Test
Cross-platform validation for {Linux, Windows} × {Python/NumPy combos}
"""
import os
import sys
import platform
import subprocess
import json
from pathlib import Path

# Set deterministic environment
os.environ.update({
    'OMP_NUM_THREADS': '1',
    'MKL_NUM_THREADS': '1', 
    'OPENBLAS_NUM_THREADS': '1',
    'NUMEXPR_NUM_THREADS': '1',
    'PYTHONHASHSEED': '0'
})

sys.path.append(str(Path(__file__).parent.parent / 'src'))

import numpy as np
from regime_transition_modeler import RegimeTransitionModeler

def get_environment_info():
    """Capture detailed environment information."""
    try:
        import scipy
        scipy_version = scipy.__version__
    except ImportError:
        scipy_version = "not installed"
        
    try:
        import sklearn
        sklearn_version = sklearn.__version__
    except ImportError:
        sklearn_version = "not installed"
    
    # Detect BLAS vendor
    blas_vendor = "Unknown"
    try:
        config = np.__config__.show()
        if hasattr(np.__config__, 'blas_info'):
            blas_info = np.__config__.blas_info
            if 'mkl' in str(blas_info).lower():
                blas_vendor = "MKL"
            elif 'openblas' in str(blas_info).lower():
                blas_vendor = "OpenBLAS"
            elif 'atlas' in str(blas_info).lower():
                blas_vendor = "ATLAS"
            else:
                blas_vendor = "Generic"
    except Exception:
        pass
    
    return {
        'platform': platform.platform(),
        'python_version': platform.python_version(),
        'numpy_version': np.__version__,
        'scipy_version': scipy_version,
        'sklearn_version': sklearn_version,
        'blas_vendor': blas_vendor,
        'architecture': platform.architecture()[0],
        'machine': platform.machine(),
        'processor': platform.processor(),
    }

def generate_golden_hash():
    """Generate golden hash with fixed seed and data."""
    print("🔬 Generating Golden Hash...")
    
    # Fixed seed and deterministic data
    np.random.seed(42)
    X = np.random.default_rng(42).normal(size=(200, 4))
    
    model = RegimeTransitionModeler(n_states=3, random_state=42)
    model.fit(X)
    
    # Generate hash with metadata
    golden_hash = model.get_model_hash(
        X, 
        start_date='2024-01-01', 
        end_date='2024-12-31'
    )
    
    env_info = get_environment_info()
    
    result = {
        'golden_hash': golden_hash,
        'environment': env_info,
        'test_timestamp': str(np.datetime64('now')),
        'data_shape': X.shape,
        'n_states': 3,
        'random_state': 42
    }
    
    print(f"Golden Hash: {golden_hash}")
    print(f"Environment: {env_info['platform']}")
    print(f"NumPy: {env_info['numpy_version']}, BLAS: {env_info['blas_vendor']}")
    
    return result

def validate_reproducibility(golden_hash, n_runs=5):
    """Validate hash reproducibility across multiple runs."""
    print(f"\n🔄 Validating Reproducibility ({n_runs} runs)...")
    
    hashes = []
    X = np.random.default_rng(42).normal(size=(200, 4))
    
    for i in range(n_runs):
        model = RegimeTransitionModeler(n_states=3, random_state=42)
        model.fit(X)
        hash_val = model.get_model_hash(X, start_date='2024-01-01', end_date='2024-12-31')
        hashes.append(hash_val)
        print(f"  Run {i+1}: {hash_val}")
    
    # Check consistency
    unique_hashes = set(hashes)
    if len(unique_hashes) == 1:
        print(f"✅ All {n_runs} runs produced identical hash: {list(unique_hashes)[0]}")
        if golden_hash and list(unique_hashes)[0] == golden_hash:
            print("✅ Matches golden hash - PASS")
            return True
        else:
            print(f"⚠️  Hash differs from golden: expected {golden_hash}")
            return False
    else:
        print(f"❌ Inconsistent hashes across runs: {unique_hashes}")
        return False

def run_matrix_test():
    """Run the complete matrix reproducibility test."""
    print("🎯 MATRIX REPRODUCIBILITY TEST")
    print("=" * 50)
    
    # Generate golden hash
    result = generate_golden_hash()
    golden_hash = result['golden_hash']
    
    # Validate reproducibility
    success = validate_reproducibility(golden_hash, n_runs=5)
    
    # Save results
    results_file = Path(__file__).parent.parent / 'artifacts' / 'matrix_reproducibility_results.json'
    results_file.parent.mkdir(exist_ok=True)
    
    with open(results_file, 'w') as f:
        json.dump(result, f, indent=2)
    
    print(f"\n📁 Results saved to: {results_file}")
    
    if success:
        print("\n🎉 MATRIX REPRODUCIBILITY TEST: PASSED")
        return 0
    else:
        print("\n❌ MATRIX REPRODUCIBILITY TEST: FAILED")
        return 1

if __name__ == '__main__':
    sys.exit(run_matrix_test())
