#!/usr/bin/env python3
"""
Inspect execution audit and blocklist effects
"""
import json
import pandas as pd
from pathlib import Path
import yaml

def main():
    # Load execution audit
    audit_path = Path("reports/execution_audit.json")
    if not audit_path.exists():
        print("❌ No execution audit found at reports/execution_audit.json")
        return
    
    with open(audit_path) as f:
        audit = json.load(f)
    
    print("=== EXECUTION AUDIT SUMMARY ===")
    print(f"Accepted: {audit.get('accepted', 0)}")
    print(f"Rejected: {audit.get('rejected', 0)}")
    
    reasons = audit.get('reasons', {})
    if reasons:
        print("\n=== REJECTION REASONS ===")
        for reason, count in sorted(reasons.items(), key=lambda x: x[1], reverse=True):
            print(f"{reason}: {count}")
    
    # Show sample rejections
    samples = audit.get('rejected_samples', [])
    if samples:
        print(f"\n=== SAMPLE REJECTIONS (first {min(10, len(samples))}) ===")
        for i, sample in enumerate(samples[:10]):
            print(f"{i+1}. {sample.get('symbol', 'N/A')} - {sample.get('reason', 'N/A')} - conf: {sample.get('confidence', 'N/A')}")
    
    # Check blocklist
    blocklist_path = Path("configs/blocked_symbols.yaml")
    if blocklist_path.exists():
        with open(blocklist_path) as f:
            blocklist_data = yaml.safe_load(f)
        blocked_symbols = blocklist_data.get('blocked', [])
        print(f"\n=== BLOCKLIST CONFIG ===")
        print(f"Blocked symbols: {len(blocked_symbols)}")
        print(f"Symbols: {blocked_symbols}")
    else:
        print("\n❌ No blocklist configuration found")

if __name__ == "__main__":
    main()