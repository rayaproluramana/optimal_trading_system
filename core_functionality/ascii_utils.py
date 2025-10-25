#!/usr/bin/env python3
"""
ASCII-Only Utilities
===================

Utilities for ensuring ASCII-only output in logs and JSON files
to prevent Unicode encoding issues in regime testing.
"""

import os
import unicodedata
import json
from pathlib import Path
from typing import Any, Dict


def ensure_ascii_logging() -> bool:
    """Check if ASCII-only logging is enabled."""
    return os.getenv("ASCII_LOGS", "1") == "1"


def logmsg(s: str) -> str:
    """Convert Unicode characters to ASCII for logging."""
    if ensure_ascii_logging():
        # Normalize Unicode and convert to ASCII
        s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    return s


def write_json_ascii(file_path: str, data: Any, indent: int = 2) -> None:
    """Write JSON with ASCII-only encoding."""
    Path(file_path).write_text(
        json.dumps(data, ensure_ascii=True, indent=indent), 
        encoding="utf-8"
    )


def read_file_utf8(file_path: str) -> str:
    """Read file with UTF-8 encoding and error handling."""
    return Path(file_path).read_text(encoding="utf-8", errors="replace")


def safe_json_dumps(data: Any, indent: int = 2) -> str:
    """Safe JSON dumps with ASCII-only encoding."""
    return json.dumps(data, ensure_ascii=True, indent=indent)

