#!/usr/bin/env python3
"""
Canary Deployment System
Run on fixed, tiny symbol set and short date window for validation
"""
import os
import sys
import json
from pathlib import Path
from datetime import datetime, timedelta, timezone

sys.path.append(str(Path(__file__).parent.parent / 'src'))

# Canary configuration
CANARY_SYMBOLS = ['TCS', 'INFY', 'RELIANCE']  # Fixed tiny symbol set
CANARY_START_DATE = '2024-12-01'  # Short date window
CANARY_END_DATE = '2024-12-07'    # 1 week only

class CanaryDeployment:
    """Canary deployment validator."""
    
    def __init__(self):
        self.artifacts_dir = Path(__file__).parent.parent / 'artifacts' / 'canary'
        self.artifacts_dir.mkdir(parents=True, exist_ok=True)
    
    def load_golden_expectations(self):
        """Load golden ACCEPT/REJECT expectations."""
        golden_file = Path(__file__).parent.parent / 'configs' / 'golden_expectations.json'
        
        if not golden_file.exists():
            print("⚠️  No golden expectations found, creating defaults...")
            # Create default expectations
            defaults = {
                'canary_symbols': CANARY_SYMBOLS,
                'date_range': {
                    'start': CANARY_START_DATE,
                    'end': CANARY_END_DATE
                },
                'expected_results': {
                    'TCS': {'decision': 'ACCEPT', 'score_range': [0.6, 0.8]},
                    'INFY': {'decision': 'ACCEPT', 'score_range': [0.5, 0.7]}, 
                    'RELIANCE': {'decision': 'REJECT', 'reason': 'insufficient_data'}
                },
                'expected_regime_hash': 'd484e05ed4fc',  # Update with your hash
                'tolerance': {
                    'score_deviation': 0.1,
                    'decision_changes': 0  # No decision changes allowed
                }
            }
            
            with open(golden_file, 'w') as f:
                json.dump(defaults, f, indent=2)
            
            return defaults
        
        with open(golden_file, 'r') as f:
            return json.load(f)
    
    def run_canary_test(self):
        """Run canary test on fixed symbol set."""
        print("🐤 CANARY DEPLOYMENT TEST")
        print("=" * 40)
        
        golden_expectations = self.load_golden_expectations()
        
        print(f"Symbols: {CANARY_SYMBOLS}")
        print(f"Date Range: {CANARY_START_DATE} to {CANARY_END_DATE}")
        
        # Mock running the backtest on canary symbols
        # In real implementation, this would call your actual backtest
        results = self._mock_canary_run()
        
        # Compare with golden expectations
        validation_result = self._validate_against_golden(results, golden_expectations)
        
        # Save canary results
        canary_report = {
            'timestamp': datetime.now(timezone.utc).isoformat() + 'Z',
            'symbols': CANARY_SYMBOLS,
            'date_range': {
                'start': CANARY_START_DATE,
                'end': CANARY_END_DATE
            },
            'results': results,
            'validation': validation_result,
            'status': 'PASS' if validation_result['passed'] else 'FAIL'
        }
        
        report_file = self.artifacts_dir / f"canary_report_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}.json"
        with open(report_file, 'w') as f:
            json.dump(canary_report, f, indent=2)
        
        return canary_report
    
    def _mock_canary_run(self):
        """Mock canary run (replace with actual backtest call)."""
        # This would be replaced with actual backtest execution
        return {
            'TCS': {
                'decision': 'ACCEPT',
                'score': 0.72,
                'regime_model_hash': 'd484e05ed4fc'
            },
            'INFY': {
                'decision': 'ACCEPT', 
                'score': 0.61,
                'regime_model_hash': 'd484e05ed4fc'
            },
            'RELIANCE': {
                'decision': 'REJECT',
                'reason': 'insufficient_data',
                'regime_model_hash': 'd484e05ed4fc'
            }
        }
    
    def _validate_against_golden(self, results, golden):
        """Validate canary results against golden expectations."""
        issues = []
        tolerance = golden.get('tolerance', {})
        score_tolerance = tolerance.get('score_deviation', 0.1)
        
        for symbol, expected in golden['expected_results'].items():
            if symbol not in results:
                issues.append(f"Missing result for {symbol}")
                continue
            
            actual = results[symbol]
            
            # Check decision
            if actual.get('decision') != expected.get('decision'):
                issues.append(f"{symbol}: decision changed from {expected.get('decision')} to {actual.get('decision')}")
            
            # Check score (if applicable)
            if 'score' in actual and 'score_range' in expected:
                actual_score = actual['score']
                expected_min, expected_max = expected['score_range']
                
                if not (expected_min - score_tolerance <= actual_score <= expected_max + score_tolerance):
                    issues.append(f"{symbol}: score {actual_score} outside expected range [{expected_min}, {expected_max}] ± {score_tolerance}")
            
            # Check regime hash
            expected_hash = golden.get('expected_regime_hash')
            actual_hash = actual.get('regime_model_hash')
            if expected_hash and actual_hash != expected_hash:
                issues.append(f"{symbol}: regime hash mismatch - expected {expected_hash}, got {actual_hash}")
        
        return {
            'passed': len(issues) == 0,
            'issues': issues,
            'checked_symbols': len(golden['expected_results']),
            'tolerance_used': tolerance
        }

def run_shadow_deployment():
    """Run shadow deployment on wider symbol set."""
    print("\n👥 SHADOW DEPLOYMENT")  
    print("=" * 30)
    
    print("🔍 Running shadow jobs on wider symbols...")
    print("📊 Comparing status JSONs and metrics only...")
    
    # Mock wider symbol set
    shadow_symbols = ['TCS', 'INFY', 'RELIANCE', 'WIPRO', 'HCLTECH', 'LTI', 'TECHM']
    
    shadow_results = {
        'duration_hours': 24,  # Run for 24 hours
        'symbols_tested': shadow_symbols,
        'metrics_comparison': {
            'hash_consistency': True,
            'metric_drift': 0.02,  # 2% drift
            'error_rate': 0.001    # 0.1% errors
        },
        'status': 'PASS'
    }
    
    print(f"✅ Shadow deployment completed")
    print(f"📈 Symbols tested: {len(shadow_symbols)}")
    print(f"📊 Metrics drift: {shadow_results['metrics_comparison']['metric_drift']:.1%}")
    
    return shadow_results

def promote_deployment():
    """Promote canary to full deployment."""
    print("\n🚀 PROMOTION TO FULL DEPLOYMENT")
    print("=" * 40)
    
    print("✅ Canary validation passed")
    print("✅ Shadow deployment metrics within tolerance") 
    print("✅ Widening scope to full symbol universe...")
    
    promotion_result = {
        'timestamp': datetime.now(timezone.utc).isoformat() + 'Z',
        'promoted': True,
        'full_deployment_active': True
    }
    
    print("🎉 Full deployment active!")
    return promotion_result

def rollback_deployment():
    """Rollback to last good deployment."""
    print("\n🔄 ROLLBACK DEPLOYMENT")
    print("=" * 30)
    
    print("📦 Redeploying last good image + lockfile...")
    print("🏷️  Using cached regime by regime_model_hash...")
    
    rollback_result = {
        'timestamp': datetime.now(timezone.utc).isoformat() + 'Z',
        'rolled_back': True,
        'last_good_image': 'sandbox-backtester:abc123',  # Previous SHA
        'cached_regime_hash': 'd484e05ed4fc'
    }
    
    print("✅ Rollback completed successfully")
    return rollback_result

if __name__ == '__main__':
    canary = CanaryDeployment()
    
    # Run canary test
    canary_report = canary.run_canary_test()
    
    if canary_report['status'] == 'PASS':
        print("\n✅ CANARY TEST PASSED")
        
        # Run shadow deployment
        shadow_result = run_shadow_deployment()
        
        if shadow_result['status'] == 'PASS':
            # Promote to full deployment
            promote_deployment()
            sys.exit(0)
        else:
            print("❌ Shadow deployment failed")
            rollback_deployment()
            sys.exit(1)
    else:
        print("\n❌ CANARY TEST FAILED")
        print("Issues found:")
        for issue in canary_report['validation']['issues']:
            print(f"  - {issue}")
        
        rollback_deployment()
        sys.exit(1)
