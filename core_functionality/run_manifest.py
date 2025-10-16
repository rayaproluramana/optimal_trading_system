#!/usr/bin/env python3
"""
Run Manifest System
==================

Non-negotiable production requirement for reproducibility.
Every run must emit a manifest with exact environment details.

Usage:
    from core_functionality.run_manifest import write_manifest, validate_manifest
    
    # Write manifest at start of run
    write_manifest("artifacts/run_manifest.json", config_hash, data_paths)
    
    # Validate manifest hasn't changed during run
    validate_manifest("artifacts/run_manifest.json")
"""

import hashlib
import json
import os
import platform
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Any, Optional
import logging

logger = logging.getLogger(__name__)


def get_git_sha() -> str:
    """Get current Git SHA."""
    try:
        return subprocess.getoutput("git rev-parse HEAD").strip()
    except Exception as e:
        logger.warning(f"Could not get Git SHA: {e}")
        return "unknown"


def get_git_status() -> str:
    """Get Git status (clean/dirty)."""
    try:
        status = subprocess.getoutput("git status --porcelain").strip()
        return "clean" if not status else "dirty"
    except Exception as e:
        logger.warning(f"Could not get Git status: {e}")
        return "unknown"


def dataset_hash(paths: List[str]) -> str:
    """Calculate hash of dataset files."""
    h = hashlib.sha256()
    
    for path in sorted(paths):
        if os.path.exists(path):
            try:
                with open(path, "rb") as f:
                    # Read in chunks to handle large files
                    while chunk := f.read(8192):
                        h.update(chunk)
            except Exception as e:
                logger.warning(f"Could not hash {path}: {e}")
                h.update(f"error:{path}".encode())
        else:
            logger.warning(f"Dataset path does not exist: {path}")
            h.update(f"missing:{path}".encode())
    
    return h.hexdigest()


def get_environment_info() -> Dict[str, str]:
    """Get environment information."""
    return {
        "python_version": platform.python_version(),
        "python_implementation": platform.python_implementation(),
        "platform": platform.platform(),
        "architecture": platform.architecture()[0],
        "machine": platform.machine(),
        "processor": platform.processor(),
        "hostname": platform.node(),
        "user": os.getenv("USER", os.getenv("USERNAME", "unknown")),
        "working_directory": os.getcwd(),
    }


def get_dependency_info() -> Dict[str, str]:
    """Get dependency information."""
    try:
        # Try pip freeze first
        pip_output = subprocess.getoutput("pip freeze")
        if pip_output and not pip_output.startswith("ERROR"):
            return {"pip_freeze": pip_output}
    except Exception:
        pass
    
    try:
        # Fallback to pip list
        pip_list = subprocess.getoutput("pip list --format=freeze")
        if pip_list and not pip_list.startswith("ERROR"):
            return {"pip_list": pip_list}
    except Exception:
        pass
    
    # Last resort - read requirements.txt
    try:
        with open("requirements.txt", "r") as f:
            return {"requirements_txt": f.read()}
    except Exception:
        pass
    
    return {"dependencies": "unknown"}


def write_manifest(output_path: str, 
                  config_hash: str, 
                  data_paths: List[str],
                  run_id: Optional[str] = None,
                  additional_info: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """
    Write run manifest to file.
    
    Args:
        output_path: Path to write manifest file
        config_hash: Hash of configuration files
        data_paths: List of data file paths
        run_id: Optional run identifier
        additional_info: Additional information to include
        
    Returns:
        Dictionary containing manifest data
    """
    logger.info(f"Writing run manifest to: {output_path}")
    
    # Ensure output directory exists
    output_dir = Path(output_path).parent
    output_dir.mkdir(parents=True, exist_ok=True)
    
    # Generate run ID if not provided
    if run_id is None:
        timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
        run_id = f"run_{timestamp}"
    
    # Collect all manifest data
    manifest = {
        "run_id": run_id,
        "timestamp": datetime.utcnow().isoformat() + "Z",
        "git": {
            "sha": get_git_sha(),
            "status": get_git_status(),
            "branch": subprocess.getoutput("git branch --show-current").strip() or "unknown"
        },
        "environment": get_environment_info(),
        "dependencies": get_dependency_info(),
        "data": {
            "paths": data_paths,
            "hash": dataset_hash(data_paths)
        },
        "config": {
            "hash": config_hash
        },
        "seeds": {
            "numpy": os.getenv("NUMPY_SEED", ""),
            "random": os.getenv("RANDOM_SEED", ""),
            "python": os.getenv("PYTHONHASHSEED", "")
        },
        "system": {
            "cpu_count": os.cpu_count(),
            "memory_gb": _get_memory_info(),
            "disk_space_gb": _get_disk_space()
        }
    }
    
    # Add additional info if provided
    if additional_info:
        manifest["additional"] = additional_info
    
    # Write to file
    try:
        with open(output_path, "w") as f:
            json.dump(manifest, f, indent=2, sort_keys=True)
        
        logger.info(f"Manifest written successfully: {output_path}")
        
    except Exception as e:
        logger.error(f"Failed to write manifest: {e}")
        raise
    
    return manifest


def validate_manifest(manifest_path: str) -> bool:
    """
    Validate that manifest hasn't changed during run.
    
    Args:
        manifest_path: Path to manifest file
        
    Returns:
        True if manifest is valid, False otherwise
        
    Raises:
        RuntimeError: If manifest validation fails
    """
    if not os.path.exists(manifest_path):
        raise RuntimeError(f"Manifest file not found: {manifest_path}")
    
    try:
        with open(manifest_path, "r") as f:
            manifest = json.load(f)
        
        # Check Git status hasn't changed
        current_git_status = get_git_status()
        if manifest["git"]["status"] != current_git_status:
            raise RuntimeError(f"Git status changed from {manifest['git']['status']} to {current_git_status}")
        
        # Check Git SHA hasn't changed
        current_git_sha = get_git_sha()
        if manifest["git"]["sha"] != current_git_sha:
            raise RuntimeError(f"Git SHA changed from {manifest['git']['sha']} to {current_git_sha}")
        
        # Check data files haven't changed
        current_data_hash = dataset_hash(manifest["data"]["paths"])
        if manifest["data"]["hash"] != current_data_hash:
            raise RuntimeError("Dataset files have changed during run")
        
        logger.info("Manifest validation passed")
        return True
        
    except Exception as e:
        logger.error(f"Manifest validation failed: {e}")
        raise RuntimeError(f"Manifest validation failed: {e}")


def _get_memory_info() -> float:
    """Get available memory in GB."""
    try:
        import psutil
        return round(psutil.virtual_memory().total / (1024**3), 2)
    except ImportError:
        return 0.0


def _get_disk_space() -> float:
    """Get available disk space in GB."""
    try:
        import shutil
        total, used, free = shutil.disk_usage(".")
        return round(free / (1024**3), 2)
    except Exception:
        return 0.0


def create_config_hash(config_paths: List[str]) -> str:
    """
    Create hash of configuration files.
    
    Args:
        config_paths: List of configuration file paths
        
    Returns:
        Hash of configuration files
    """
    h = hashlib.sha256()
    
    for path in sorted(config_paths):
        if os.path.exists(path):
            try:
                with open(path, "rb") as f:
                    h.update(f.read())
            except Exception as e:
                logger.warning(f"Could not hash config {path}: {e}")
                h.update(f"error:{path}".encode())
        else:
            logger.warning(f"Config path does not exist: {path}")
            h.update(f"missing:{path}".encode())
    
    return h.hexdigest()


# Example usage
if __name__ == "__main__":
    # Example: Create manifest for a backtest run
    config_paths = ["config/trading_config.yaml", "config/model.py"]
    data_paths = ["data/prices.parquet", "data/returns.parquet"]
    
    config_hash = create_config_hash(config_paths)
    
    manifest = write_manifest(
        output_path="artifacts/run_manifest.json",
        config_hash=config_hash,
        data_paths=data_paths,
        additional_info={
            "run_type": "backtest",
            "start_date": "2023-01-01",
            "end_date": "2023-12-31",
            "symbols": ["AAPL", "MSFT", "GOOGL"]
        }
    )
    
    print("Manifest created:")
    print(json.dumps(manifest, indent=2))
    
    # Validate manifest
    try:
        validate_manifest("artifacts/run_manifest.json")
        print("Manifest validation passed")
    except Exception as e:
        print(f"Manifest validation failed: {e}")
