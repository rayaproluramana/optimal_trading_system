#!/usr/bin/env python3
"""
Production Regression Tests
Run minimal regression tests to ensure system stability.
"""

import sys
import os
import logging

# Add the current directory to Python path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from core_functionality.production_monitors import run_regression_tests

# Configure logging
logging.basicConfig(
    level=logging.INFO, 
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)

def main():
    """Run regression tests and report results."""
    print("=" * 60)
    print("PRODUCTION REGRESSION TESTS")
    print("=" * 60)
    
    try:
        results = run_regression_tests()
        
        print(f"\nTest Results: {results['tests_passed']}/{results['tests_total']} passed")
        print(f"Overall Status: {'PASSED' if results['overall_passed'] else 'FAILED'}")
        
        if "details" in results:
            print("\nTest Details:")
            for test_name, passed in results["details"].items():
                status = "✓" if passed else "✗"
                print(f"  {status} {test_name}")
        
        if "error" in results:
            print(f"\nError: {results['error']}")
            
        print(f"\nTimestamp: {results['timestamp']}")
        
        # Exit with appropriate code
        sys.exit(0 if results["overall_passed"] else 1)
        
    except Exception as e:
        print(f"Regression tests failed with exception: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()



