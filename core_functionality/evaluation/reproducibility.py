"""
Reproducibility Block for Backtesting
=====================================

This module provides comprehensive reproducibility tracking including:
- Git SHA and commit information
- Configuration hashing
- Data snapshot identification
- Environment details
- Random seed tracking
- Full CLI command logging
"""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import platform
import datetime
from typing import Dict, Any, Optional, List
import pandas as pd
import numpy as np

def get_git_info() -> Dict[str, str]:
    """
    Get git repository information.
    
    Returns:
        Dictionary with git information
    """
    try:
        # Get current commit SHA
        commit_sha = subprocess.check_output(
            ['git', 'rev-parse', 'HEAD'], 
            stderr=subprocess.DEVNULL
        ).decode('utf-8').strip()
        
        # Get branch name
        branch = subprocess.check_output(
            ['git', 'rev-parse', '--abbrev-ref', 'HEAD'],
            stderr=subprocess.DEVNULL
        ).decode('utf-8').strip()
        
        # Get commit message
        commit_msg = subprocess.check_output(
            ['git', 'log', '-1', '--pretty=%s'],
            stderr=subprocess.DEVNULL
        ).decode('utf-8').strip()
        
        # Check if working directory is clean
        status = subprocess.check_output(
            ['git', 'status', '--porcelain'],
            stderr=subprocess.DEVNULL
        ).decode('utf-8').strip()
        
        is_clean = len(status) == 0
        
        return {
            "commit_sha": commit_sha,
            "branch": branch,
            "commit_message": commit_msg,
            "working_directory_clean": is_clean,
            "uncommitted_changes": status if not is_clean else ""
        }
        
    except (subprocess.CalledProcessError, FileNotFoundError):
        return {
            "commit_sha": "unknown",
            "branch": "unknown", 
            "commit_message": "unknown",
            "working_directory_clean": False,
            "uncommitted_changes": "git not available"
        }

def get_environment_info() -> Dict[str, str]:
    """
    Get environment information.
    
    Returns:
        Dictionary with environment details
    """
    return {
        "python_version": sys.version,
        "python_executable": sys.executable,
        "platform": platform.platform(),
        "architecture": platform.architecture()[0],
        "processor": platform.processor(),
        "pandas_version": pd.__version__,
        "numpy_version": np.__version__,
        "pytz_version": getattr(__import__('pytz'), '__version__', 'unknown'),
        "scipy_version": getattr(__import__('scipy'), '__version__', 'unknown')
    }

def hash_config(config_dict: Dict[str, Any]) -> str:
    """
    Create a hash of the configuration for reproducibility.
    
    Args:
        config_dict: Configuration dictionary
        
    Returns:
        MD5 hash of the configuration
    """
    # Convert to JSON string for hashing
    config_str = json.dumps(config_dict, sort_keys=True, default=str)
    return hashlib.md5(config_str.encode()).hexdigest()

def get_data_snapshot_info(data_paths: List[str]) -> Dict[str, Any]:
    """
    Get information about data snapshots.
    
    Args:
        data_paths: List of data file paths
        
    Returns:
        Dictionary with data snapshot information
    """
    snapshot_info = {}
    
    for path in data_paths:
        try:
            # Get file modification time
            import os
            mtime = os.path.getmtime(path)
            mtime_str = datetime.datetime.fromtimestamp(mtime).isoformat()
            
            # Get file size
            size = os.path.getsize(path)
            
            # Get file hash (first 1MB)
            with open(path, 'rb') as f:
                content = f.read(min(1024*1024, size))  # First 1MB
                file_hash = hashlib.md5(content).hexdigest()
            
            snapshot_info[path] = {
                "modification_time": mtime_str,
                "size_bytes": size,
                "hash_first_1mb": file_hash
            }
            
        except (OSError, IOError):
            snapshot_info[path] = {
                "modification_time": "unknown",
                "size_bytes": 0,
                "hash_first_1mb": "unknown"
            }
    
    return snapshot_info

def create_reproducibility_block(args: Any, 
                                config_dict: Dict[str, Any],
                                data_paths: Optional[List[str]] = None,
                                random_seed: Optional[int] = None) -> Dict[str, Any]:
    """
    Create comprehensive reproducibility block.
    
    Args:
        args: Command line arguments
        config_dict: Configuration dictionary
        data_paths: List of data file paths
        random_seed: Random seed used
        
    Returns:
        Dictionary with reproducibility information
    """
    
    # Get current timestamp
    start_time = datetime.datetime.now()
    
    # Get git information
    git_info = get_git_info()
    
    # Get environment information
    env_info = get_environment_info()
    
    # Hash configuration
    config_hash = hash_config(config_dict)
    
    # Get data snapshot info
    data_info = get_data_snapshot_info(data_paths or [])
    
    # Get CLI command
    cli_command = " ".join(sys.argv)
    
    return {
        "reproducibility_id": f"{git_info['commit_sha'][:8]}_{config_hash[:8]}_{start_time.strftime('%Y%m%d_%H%M%S')}",
        "timestamp": {
            "start_time": start_time.isoformat(),
            "timezone": str(datetime.datetime.now().astimezone().tzinfo)
        },
        "git": git_info,
        "environment": env_info,
        "configuration": {
            "hash": config_hash,
            "full_config": config_dict
        },
        "data_snapshots": data_info,
        "cli_command": cli_command,
        "random_seed": random_seed,
        "args": vars(args) if hasattr(args, '__dict__') else str(args)
    }

def print_reproducibility_block(repro_info: Dict[str, Any]) -> None:
    """
    Print formatted reproducibility block.
    
    Args:
        repro_info: Reproducibility information dictionary
    """
    
    print("=" * 80)
    print("REPRODUCIBILITY BLOCK")
    print("=" * 80)
    
    print(f"Reproducibility ID: {repro_info['reproducibility_id']}")
    print(f"Start Time: {repro_info['timestamp']['start_time']}")
    print(f"Timezone: {repro_info['timestamp']['timezone']}")
    print()
    
    print("GIT INFORMATION")
    print(f"Commit SHA: {repro_info['git']['commit_sha']}")
    print(f"Branch: {repro_info['git']['branch']}")
    print(f"Commit Message: {repro_info['git']['commit_message']}")
    print(f"Working Directory Clean: {repro_info['git']['working_directory_clean']}")
    if not repro_info['git']['working_directory_clean']:
        print(f"Uncommitted Changes: {repro_info['git']['uncommitted_changes']}")
    print()
    
    print("ENVIRONMENT")
    print(f"Python Version: {repro_info['environment']['python_version']}")
    print(f"Platform: {repro_info['environment']['platform']}")
    print(f"Pandas Version: {repro_info['environment']['pandas_version']}")
    print(f"Numpy Version: {repro_info['environment']['numpy_version']}")
    print()
    
    print("CONFIGURATION")
    print(f"Config Hash: {repro_info['configuration']['hash']}")
    print()
    
    print("DATA SNAPSHOTS")
    for path, info in repro_info['data_snapshots'].items():
        print(f"{path}:")
        print(f"  Modified: {info['modification_time']}")
        print(f"  Size: {info['size_bytes']:,} bytes")
        print(f"  Hash: {info['hash_first_1mb']}")
    print()
    
    print("EXECUTION")
    print(f"CLI Command: {repro_info['cli_command']}")
    if repro_info['random_seed'] is not None:
        print(f"Random Seed: {repro_info['random_seed']}")
    print()
    
    print("=" * 80)

def save_reproducibility_info(repro_info: Dict[str, Any], 
                            output_path: str) -> None:
    """
    Save reproducibility information to file.
    
    Args:
        repro_info: Reproducibility information dictionary
        output_path: Path to save the information
    """
    
    # Add end timestamp
    repro_info['timestamp']['end_time'] = datetime.datetime.now().isoformat()
    
    # Save as JSON
    with open(output_path, 'w') as f:
        json.dump(repro_info, f, indent=2, default=str)
    
    print(f"Reproducibility information saved to: {output_path}")

def validate_reproducibility(repro_info: Dict[str, Any]) -> List[str]:
    """
    Validate reproducibility information for potential issues.
    
    Args:
        repro_info: Reproducibility information dictionary
        
    Returns:
        List of validation warnings/issues
    """
    
    warnings = []
    
    # Check git status
    if not repro_info['git']['working_directory_clean']:
        warnings.append("Working directory has uncommitted changes")
    
    # Check data snapshots
    for path, info in repro_info['data_snapshots'].items():
        if info['modification_time'] == 'unknown':
            warnings.append(f"Could not access data file: {path}")
    
    # Check random seed
    if repro_info['random_seed'] is None:
        warnings.append("No random seed specified - results may not be reproducible")
    
    # Check configuration hash
    if repro_info['configuration']['hash'] == 'unknown':
        warnings.append("Could not hash configuration")
    
    return warnings
