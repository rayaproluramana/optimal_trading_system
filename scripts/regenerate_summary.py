#!/usr/bin/env python3
"""
Regenerate Runbook Summary
=========================

Simple script to regenerate the runbook summary with correct status parsing.
"""

import json
from pathlib import Path

def regenerate_summary():
    """Regenerate the runbook summary with correct status parsing."""
    
    # Read the results file
    results_file = Path("runbook_results/runbook_results.json")
    if not results_file.exists():
        print("Results file not found!")
        return
    
    with open(results_file, 'r') as f:
        results = json.load(f)
    
    # Generate corrected summary
    summary = f"""
RUNBOOK EXECUTION SUMMARY
=========================

Generated: {results.get('timestamp', 'Unknown')}
Overall Status: {results.get('overall_status', 'UNKNOWN')}

TEST RESULTS:
"""
    
    tests = results.get('tests', {})
    for test_name, test_result in tests.items():
        # Check for overall_status first, then analysis, then status
        if 'overall_status' in test_result:
            status = test_result['overall_status']
        elif 'analysis' in test_result:
            status = test_result['analysis'].get('overall_status', 'UNKNOWN')
        else:
            status = test_result.get('status', 'UNKNOWN')
        summary += f"  {test_name.replace('_', ' ').title()}: {status}\n"
    
    summary += "\nOVERALL ASSESSMENT:\n"
    assessment = results.get('overall_assessment', {})
    if assessment:
        test_summary = assessment.get('test_summary', {})
        summary += f"  Total Tests: {test_summary.get('total_tests', 0)}\n"
        summary += f"  Passed: {test_summary.get('passed', 0)}\n"
        summary += f"  Yellow: {test_summary.get('yellow', 0)}\n"
        summary += f"  Failed: {test_summary.get('failed', 0)}\n"
    else:
        # Calculate from individual test results
        statuses = []
        for test_name, test_result in tests.items():
            if 'overall_status' in test_result:
                statuses.append(test_result['overall_status'])
            elif 'analysis' in test_result:
                statuses.append(test_result['analysis'].get('overall_status', 'UNKNOWN'))
            else:
                statuses.append(test_result.get('status', 'UNKNOWN'))
        
        passed = sum(1 for s in statuses if s == 'PASS')
        yellow = sum(1 for s in statuses if s == 'YELLOW')
        failed = sum(1 for s in statuses if s == 'FAIL')
        
        summary += f"  Total Tests: {len(statuses)}\n"
        summary += f"  Passed: {passed}\n"
        summary += f"  Yellow: {yellow}\n"
        summary += f"  Failed: {failed}\n"
    
    summary += "\nRECOMMENDATIONS:\n"
    recommendations = assessment.get('recommendations', [])
    for i, rec in enumerate(recommendations, 1):
        summary += f"  {i}. {rec}\n"
    
    # Write the corrected summary
    summary_file = Path("runbook_results/runbook_summary.txt")
    with open(summary_file, 'w') as f:
        f.write(summary)
    
    print("Summary regenerated successfully!")
    print(summary)

if __name__ == "__main__":
    regenerate_summary()

