#!/usr/bin/env python3
"""
Release Freeze Lock - Block edits after freeze.

This prevents configuration changes after a release has been frozen.
"""

from __future__ import annotations
import json
import sys
import pathlib
import hashlib

LOCK = pathlib.Path("dist/RELEASE_LOCK.json")  # created on release cut

def main():
    if not LOCK.exists():
        print("[FREEZE] no lock present; skipping")
        return
    
    lock = json.loads(LOCK.read_text())
    cfg_sha_now = hashlib.sha256(pathlib.Path("config/config.yaml").read_bytes()).hexdigest()
    
    if cfg_sha_now != lock.get("config_sha"):
        print("[FREEZE] config.yaml changed after release lock!", file=sys.stderr)
        sys.exit(1)
    
    print("[FREEZE] OK")

if __name__ == "__main__":
    main()




