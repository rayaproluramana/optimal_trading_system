#!/usr/bin/env python3
"""
Print Config SHA - Generates SHA256 hash of canonical configuration.

Used in runbooks and audit trails to ensure configuration traceability.
"""

import hashlib
import sys
from pathlib import Path
import yaml


def get_config_sha(config_path: str = "config/config.yaml") -> str:
    """Generate SHA256 hash of the configuration file."""
    config_file = Path(config_path)
    
    if not config_file.exists():
        print(f"ERROR: Configuration file not found: {config_path}", file=sys.stderr)
        sys.exit(1)
    
    try:
        # Read file content
        with open(config_file, 'rb') as f:
            content = f.read()
        
        # Generate SHA256 hash
        sha256_hash = hashlib.sha256(content).hexdigest()
        
        return sha256_hash
        
    except Exception as e:
        print(f"ERROR: Failed to read configuration file: {e}", file=sys.stderr)
        sys.exit(1)


def validate_config(config_path: str = "config/config.yaml") -> bool:
    """Validate that the configuration file is valid YAML."""
    try:
        with open(config_path, 'r') as f:
            yaml.safe_load(f)
        return True
    except yaml.YAMLError as e:
        print(f"ERROR: Invalid YAML in configuration file: {e}", file=sys.stderr)
        return False
    except Exception as e:
        print(f"ERROR: Failed to validate configuration: {e}", file=sys.stderr)
        return False


def main():
    """Main function to print config SHA."""
    import argparse
    
    parser = argparse.ArgumentParser(description="Print SHA256 hash of configuration file")
    parser.add_argument("--config", default="config/config.yaml", 
                       help="Path to configuration file")
    parser.add_argument("--validate", action="store_true",
                       help="Validate configuration before printing SHA")
    parser.add_argument("--short", action="store_true",
                       help="Print short SHA (first 8 characters)")
    
    args = parser.parse_args()
    
    # Validate if requested
    if args.validate:
        if not validate_config(args.config):
            sys.exit(1)
    
    # Get and print SHA
    try:
        sha = get_config_sha(args.config)
        
        if args.short:
            print(sha[:8])
        else:
            print(sha)
            
    except Exception as e:
        print(f"ERROR: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()




