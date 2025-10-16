#!/usr/bin/env python3
"""
Dependency integrity checker with version pinning and hashes
"""
import hashlib
import importlib
import sys
from datetime import datetime, timezone
from pathlib import Path

def get_dependency_versions():
    """Get versions of critical dependencies."""
    dependencies = {}
    
    # Core scientific libraries
    critical_deps = [
        'numpy', 'scipy', 'sklearn', 'pandas', 
        'yfinance', 'requests', 'pytz'
    ]
    
    for dep in critical_deps:
        try:
            module = importlib.import_module(dep)
            version = getattr(module, '__version__', 'unknown')
            dependencies[dep] = version
        except ImportError:
            dependencies[dep] = 'not_installed'
    
    # Python version
    dependencies['python'] = f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"
    
    # BLAS vendor detection
    try:
        import numpy as np
        config = str(np.__config__.show())
        if 'mkl' in config.lower():
            blas_vendor = "MKL"
        elif 'openblas' in config.lower():
            blas_vendor = "OpenBLAS" 
        elif 'atlas' in config.lower():
            blas_vendor = "ATLAS"
        else:
            blas_vendor = "Generic"
        dependencies['blas_vendor'] = blas_vendor
    except Exception:
        dependencies['blas_vendor'] = "Unknown"
    
    return dependencies

def generate_dependency_hash(dependencies):
    """Generate hash of dependency versions for integrity checking."""
    # Sort for reproducible hash
    sorted_deps = sorted(dependencies.items())
    dep_string = '|'.join([f"{k}:{v}" for k, v in sorted_deps])
    return hashlib.sha256(dep_string.encode()).hexdigest()[:12]

def check_dependency_integrity():
    """Check that dependencies match expected versions."""
    current_deps = get_dependency_versions()
    
    # Expected versions (from requirements.lock)
    expected_versions = {
        'numpy': '2.3.2',
        'scipy': '1.14.1', 
        'sklearn': '1.5.2',
        'pandas': '2.2.2',
        'python': '3.12'  # Major.minor only
    }
    
    issues = []
    
    for dep, expected in expected_versions.items():
        current = current_deps.get(dep, 'missing')
        if dep == 'python':
            # Check major.minor only
            current_version = '.'.join(current.split('.')[:2])
            if current_version != expected:
                issues.append(f"{dep}: expected {expected}.x, got {current}")
        else:
            if current != expected and current != 'not_installed':
                issues.append(f"{dep}: expected {expected}, got {current}")
    
    return current_deps, issues

def create_dependency_report():
    """Create comprehensive dependency report."""
    dependencies, issues = check_dependency_integrity()
    dep_hash = generate_dependency_hash(dependencies)
    
    report = {
        'timestamp': datetime.now(timezone.utc).isoformat() + 'Z',
        'dependency_hash': dep_hash,
        'dependencies': dependencies,
        'integrity_issues': issues,
        'status': 'FAIL' if issues else 'PASS'
    }
    
    # Save report
    report_file = Path(__file__).parent.parent / 'artifacts' / 'dependency_report.json'
    report_file.parent.mkdir(exist_ok=True)
    
    import json
    with open(report_file, 'w') as f:
        json.dump(report, f, indent=2)
    
    return report

if __name__ == '__main__':
    report = create_dependency_report()
    
    print("📦 DEPENDENCY INTEGRITY CHECK")
    print("=" * 40)
    print(f"Dependency Hash: {report['dependency_hash']}")
    print(f"Status: {report['status']}")
    
    if report['integrity_issues']:
        print("\n⚠️  INTEGRITY ISSUES:")
        for issue in report['integrity_issues']:
            print(f"  ❌ {issue}")
        sys.exit(1)
    else:
        print("✅ All dependencies match expected versions")
        sys.exit(0)
