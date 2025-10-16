#!/usr/bin/env python3
"""
Config Consistency Guard - Fail if any service runs a different SHA.

This ensures all services are running with the same configuration.
"""

from __future__ import annotations
import os
import json
import sys
import hashlib
import pathlib
import datetime as dt

CFG = pathlib.Path("config/config.yaml")
SHA = hashlib.sha256(CFG.read_bytes()).hexdigest()

def main():
    expected = os.environ.get("CONFIG_SHA_EXPECTED", SHA)
    found = os.environ.get("CONFIG_SHA", "")
    ok = (found == expected)
    
    report = {
        "ts": dt.datetime.utcnow().isoformat() + "Z",
        "expected": expected,
        "found": found,
        "match": ok
    }
    
    out = pathlib.Path("outputs/runbook/CONFIG_GUARD.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2))
    
    if not ok:
        print(f"[CONFIG_GUARD] mismatch: expected {expected}, found {found}", file=sys.stderr)
        sys.exit(1)
    
    print(f"[CONFIG_GUARD] OK {found}")

if __name__ == "__main__":
    main()




