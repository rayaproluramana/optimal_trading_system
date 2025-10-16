#!/usr/bin/env python3
"""
Robust Subprocess UTF-8 Wrapper
===============================

Handle Windows/cp1252 encoding issues in subprocess calls.
"""

import subprocess
import logging
from typing import List, Any, Optional

logger = logging.getLogger(__name__)


def run_utf8(cmd: List[str], **kwargs) -> subprocess.CompletedProcess:
    """
    Run subprocess with robust UTF-8 encoding handling.
    
    Args:
        cmd: Command to run as list of strings
        **kwargs: Additional arguments for subprocess.run
        
    Returns:
        CompletedProcess result
        
    Raises:
        subprocess.CalledProcessError: If command fails
    """
    # Prefer UTF-8; gracefully degrade if needed
    try:
        return subprocess.run(
            cmd, 
            check=True, 
            capture_output=True, 
            text=True, 
            encoding="utf-8", 
            **kwargs
        )
    except UnicodeDecodeError as e:
        logger.warning(f"UTF-8 decode error, falling back to latin-1: {e}")
        return subprocess.run(
            cmd, 
            check=True, 
            capture_output=True, 
            text=True, 
            encoding="latin-1", 
            errors="ignore", 
            **kwargs
        )


def run_utf8_no_check(cmd: List[str], **kwargs) -> subprocess.CompletedProcess:
    """
    Run subprocess with robust UTF-8 encoding handling (no check=True).
    
    Args:
        cmd: Command to run as list of strings
        **kwargs: Additional arguments for subprocess.run
        
    Returns:
        CompletedProcess result (doesn't raise on non-zero exit)
    """
    # Prefer UTF-8; gracefully degrade if needed
    try:
        return subprocess.run(
            cmd, 
            capture_output=True, 
            text=True, 
            encoding="utf-8", 
            **kwargs
        )
    except UnicodeDecodeError as e:
        logger.warning(f"UTF-8 decode error, falling back to latin-1: {e}")
        return subprocess.run(
            cmd, 
            capture_output=True, 
            text=True, 
            encoding="latin-1", 
            errors="ignore", 
            **kwargs
        )


def run_with_emoji_strip(cmd: List[str], **kwargs) -> subprocess.CompletedProcess:
    """
    Run command and strip emojis from output (Windows compatibility).
    
    Args:
        cmd: Command to run as list of strings
        **kwargs: Additional arguments for subprocess.run
        
    Returns:
        CompletedProcess result with emoji-stripped output
    """
    import sys
    import os
    
    # Set up emoji stripping pipeline
    try:
        # Run command with emoji stripping
        process = subprocess.Popen(
            cmd + ["2>&1", "|", "python", "scripts/strip_emojis_from_logs.py"],
            shell=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            **kwargs
        )
        
        stdout, stderr = process.communicate()
        
        return subprocess.CompletedProcess(
            args=cmd,
            returncode=process.returncode,
            stdout=stdout,
            stderr=stderr
        )
        
    except Exception as e:
        logger.warning(f"Emoji stripping failed, falling back to regular run: {e}")
        return run_utf8_no_check(cmd, **kwargs)
