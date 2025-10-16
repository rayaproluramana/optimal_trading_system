#!/usr/bin/env python3
"""
Strip Emojis from Logs (Sturdy Version)
=======================================

Strip emojis from log output to avoid Windows console issues.
Sturdy version that handles encoding edge cases.

Usage:
    your_cmd 2>&1 | python scripts/strip_emojis_from_logs.py
"""

import sys
import re

# Sturdy emoji regex pattern
EMOJI = re.compile(r"[\U0001F300-\U0001FAFF\U00002700-\U000027BF]+")

def _clean(s: bytes) -> str:
    """Clean bytes to string with fallback encoding."""
    try:
        return s.decode("utf-8", errors="ignore")
    except Exception:
        return s.decode("latin-1", errors="ignore")

def main():
    """Main entry point - process stdin and strip emojis."""
    try:
        for bline in sys.stdin.buffer:
            line = _clean(bline)
            sys.stdout.write(EMOJI.sub("", line))
            sys.stdout.flush()
    except Exception:
        # Fallback to regular stdin processing
        for line in sys.stdin:
            sys.stdout.write(EMOJI.sub("", line))
            sys.stdout.flush()

if __name__ == "__main__":
    main()
