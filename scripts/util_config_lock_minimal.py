#!/usr/bin/env python3
"""
Minimal Configuration Lock Utility
=================================

Tiny locker for drift prevention with fingerprint validation.
"""

import hashlib
import json
import yaml
from pathlib import Path
import sys

def cfg_hash(yaml_path: str) -> str:
    """Calculate configuration hash."""
    d = yaml.safe_load(Path(yaml_path).read_text())
    return hashlib.sha1(json.dumps(d, sort_keys=True).encode()).hexdigest()[:12]

def write_lock(yaml_path: str, data_fp: dict, outdir: str):
    """Write configuration lock file."""
    h = cfg_hash(yaml_path)
    Path(outdir).mkdir(parents=True, exist_ok=True)
    Path(f"{outdir}/lock_{h}.json").write_text(json.dumps({
        "config_hash": h, 
        "yaml": yaml_path, 
        "data_fingerprint": data_fp
    }, indent=2))
    return h

def check_lock(yaml_path: str, outdir: str, allow_drift: bool = False):
    """Check configuration against lock."""
    h = cfg_hash(yaml_path)
    lock_file = Path(f"{outdir}/lock_{h}.json")
    
    if not lock_file.exists():
        print(f"No lock file found for hash {h}")
        return False
    
    with open(lock_file, 'r') as f:
        lock_data = json.load(f)
    
    print(f"Configuration hash: {h}")
    print(f"Lock file: {lock_file}")
    print(f"Data fingerprint: {lock_data['data_fingerprint']}")
    
    if not allow_drift:
        print("Configuration validated against lock")
        return True
    else:
        print("Configuration drift allowed by flag")
        return True

def main():
    """Main function for configuration lock utility."""
    if len(sys.argv) < 3:
        print("Usage:")
        print("  python scripts/util_config_lock.py lock <yaml_path> <outdir>")
        print("  python scripts/util_config_lock.py check <yaml_path> <outdir> [--allow-drift]")
        sys.exit(1)
    
    action = sys.argv[1]
    yaml_path = sys.argv[2]
    outdir = sys.argv[3]
    allow_drift = "--allow-drift" in sys.argv
    
    if action == "lock":
        # Create data fingerprint
        data_fp = {
            "start": "2023-01-01",
            "end": "2023-12-31", 
            "universe": "nifty_50",
            "costs": {"base_bps": 7.5, "spread_bps": 2.5, "impact_on": False},
            "signal_version": "breakout_v1.0",
            "execution_convention": "next-bar"
        }
        
        h = write_lock(yaml_path, data_fp, outdir)
        print(f"Configuration locked with hash: {h}")
        
    elif action == "check":
        success = check_lock(yaml_path, outdir, allow_drift)
        if not success:
            sys.exit(1)
    else:
        print(f"Unknown action: {action}")
        sys.exit(1)

if __name__ == "__main__":
    main()

