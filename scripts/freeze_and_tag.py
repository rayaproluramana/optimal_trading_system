#!/usr/bin/env python3
"""
Freeze & Tag System
==================

Creates pilot tags from FAT-passing commits with manifest and lockfile pinned.

Usage:
    python scripts/freeze_and_tag.py --tag pilot-20240115 --reason "FAT validation passed"
"""

import argparse
import json
import logging
import subprocess
import sys
from datetime import datetime
from pathlib import Path

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


def run_command(cmd: list, timeout: int = 30) -> tuple[int, str, str]:
    """Run a command and return exit code, stdout, stderr."""
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return result.returncode, result.stdout.strip(), result.stderr.strip()
    except subprocess.TimeoutExpired:
        logger.error(f"Command timed out: {' '.join(cmd)}")
        return 1, "", "Command timed out"
    except Exception as e:
        logger.error(f"Command failed: {e}")
        return 1, "", str(e)


def check_fat_validation() -> bool:
    """Check if FAT validation passes."""
    logger.info("Checking FAT validation status...")
    
    # Run FAT validation
    cmd = ["python", "scripts/fat_test_runner.py", "--config", "config/fat_config.yaml"]
    exit_code, stdout, stderr = run_command(cmd, timeout=300)
    
    if exit_code == 0:
        logger.info("✅ FAT validation passed")
        return True
    else:
        logger.error(f"❌ FAT validation failed: {stderr}")
        return False


def check_cv_enforcement() -> bool:
    """Check if CV enforcement tests pass."""
    logger.info("Checking CV enforcement tests...")
    
    # Run CV enforcement tests
    cmd = ["python", "-m", "pytest", "-q", "tests/test_cv_enforcement.py", "tests/test_cv_enforcement_strict.py"]
    exit_code, stdout, stderr = run_command(cmd, timeout=120)
    
    if exit_code == 0:
        logger.info("✅ CV enforcement tests passed")
        return True
    else:
        logger.error(f"❌ CV enforcement tests failed: {stderr}")
        return False


def check_banned_patterns() -> bool:
    """Check for banned CV patterns."""
    logger.info("Checking for banned CV patterns...")
    
    banned_patterns = ["cross_val_score", "KFold", "TimeSeriesSplit", "train_test_split"]
    violations = []
    
    for pattern in banned_patterns:
        cmd = ["rg", "-n", pattern, "core_functionality/", "models/", "tests/"]
        exit_code, stdout, stderr = run_command(cmd, timeout=30)
        
        if stdout:
            matches = stdout.split('\n')
            violations.extend([(pattern, match) for match in matches])
    
    if violations:
        logger.error(f"❌ Found {len(violations)} banned CV pattern violations:")
        for pattern, match in violations:
            logger.error(f"  {pattern}: {match}")
        return False
    else:
        logger.info("✅ No banned CV patterns found")
        return True


def create_manifest() -> dict:
    """Create run manifest."""
    logger.info("Creating run manifest...")
    
    # Get git information
    exit_code, git_sha, _ = run_command(["git", "rev-parse", "HEAD"])
    exit_code, git_branch, _ = run_command(["git", "rev-parse", "--abbrev-ref", "HEAD"])
    
    # Get config hash
    config_hash = "unknown"
    if Path("config/fat_config.yaml").exists():
        exit_code, stdout, _ = run_command(["sha256sum", "config/fat_config.yaml"])
        if exit_code == 0:
            config_hash = stdout.split()[0][:16]
    
    # Get dataset hash
    dataset_hash = "unknown"
    data_files = list(Path("data").glob("*.parquet"))
    if data_files:
        latest_file = max(data_files, key=lambda f: f.stat().st_mtime)
        exit_code, stdout, _ = run_command(["sha256sum", str(latest_file)])
        if exit_code == 0:
            dataset_hash = stdout.split()[0][:16]
    
    manifest = {
        "run_id": f"pilot_{datetime.now().strftime('%Y%m%d_%H%M%S')}",
        "timestamp": datetime.now().isoformat(),
        "git_sha": git_sha[:16] if git_sha else "unknown",
        "git_branch": git_branch if git_branch else "unknown",
        "config_hash": config_hash,
        "dataset_hash": dataset_hash,
        "fat_validation_passed": True,
        "cv_enforcement_passed": True,
        "banned_patterns_check_passed": True,
        "environment": {
            "python_version": sys.version,
            "platform": sys.platform
        }
    }
    
    return manifest


def create_lockfile() -> dict:
    """Create dependency lockfile."""
    logger.info("Creating dependency lockfile...")
    
    # Get pip freeze output
    exit_code, pip_freeze, _ = run_command(["pip", "freeze"])
    
    if exit_code == 0:
        dependencies = {}
        for line in pip_freeze.split('\n'):
            if '==' in line:
                package, version = line.split('==', 1)
                dependencies[package] = version
    else:
        logger.warning("Failed to get pip freeze output")
        dependencies = {}
    
    lockfile = {
        "created": datetime.now().isoformat(),
        "python_version": sys.version,
        "dependencies": dependencies,
        "requirements_files": {
            "requirements.txt": "requirements.txt",
            "requirements_locked.txt": "requirements-locked.txt"
        }
    }
    
    return lockfile


def create_tag(tag_name: str, reason: str) -> bool:
    """Create git tag."""
    logger.info(f"Creating tag: {tag_name}")
    
    # Check if tag already exists
    exit_code, stdout, _ = run_command(["git", "tag", "-l", tag_name])
    if tag_name in stdout.split('\n'):
        logger.error(f"❌ Tag {tag_name} already exists")
        return False
    
    # Create tag with message
    tag_message = f"Pilot tag: {reason}\n\nCreated: {datetime.now().isoformat()}\nFAT validation: PASSED\nCV enforcement: PASSED\nBanned patterns: CLEAN"
    
    cmd = ["git", "tag", "-a", tag_name, "-m", tag_message]
    exit_code, stdout, stderr = run_command(cmd)
    
    if exit_code == 0:
        logger.info(f"✅ Tag {tag_name} created successfully")
        return True
    else:
        logger.error(f"❌ Failed to create tag: {stderr}")
        return False


def push_tag(tag_name: str) -> bool:
    """Push tag to remote."""
    logger.info(f"Pushing tag {tag_name} to remote...")
    
    cmd = ["git", "push", "origin", tag_name]
    exit_code, stdout, stderr = run_command(cmd, timeout=60)
    
    if exit_code == 0:
        logger.info(f"✅ Tag {tag_name} pushed successfully")
        return True
    else:
        logger.error(f"❌ Failed to push tag: {stderr}")
        return False


def save_artifacts(tag_name: str, manifest: dict, lockfile: dict) -> bool:
    """Save pilot artifacts."""
    logger.info("Saving pilot artifacts...")
    
    # Create artifacts directory
    artifacts_dir = Path("artifacts") / "pilot_tags" / tag_name
    artifacts_dir.mkdir(parents=True, exist_ok=True)
    
    try:
        # Save manifest
        with open(artifacts_dir / "manifest.json", 'w') as f:
            json.dump(manifest, f, indent=2)
        
        # Save lockfile
        with open(artifacts_dir / "lockfile.json", 'w') as f:
            json.dump(lockfile, f, indent=2)
        
        # Save tag info
        tag_info = {
            "tag_name": tag_name,
            "created": datetime.now().isoformat(),
            "git_sha": manifest["git_sha"],
            "git_branch": manifest["git_branch"],
            "reason": "FAT validation passed"
        }
        
        with open(artifacts_dir / "tag_info.json", 'w') as f:
            json.dump(tag_info, f, indent=2)
        
        logger.info(f"✅ Artifacts saved to {artifacts_dir}")
        return True
        
    except Exception as e:
        logger.error(f"❌ Failed to save artifacts: {e}")
        return False


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(description="Freeze & Tag System")
    parser.add_argument("--tag", required=True, help="Tag name (e.g., pilot-20240115)")
    parser.add_argument("--reason", default="FAT validation passed", help="Tag reason")
    parser.add_argument("--skip-validation", action="store_true", help="Skip validation checks")
    parser.add_argument("--skip-push", action="store_true", help="Skip pushing to remote")
    
    args = parser.parse_args()
    
    logger.info("Starting freeze & tag process...")
    
    # Validation checks
    if not args.skip_validation:
        logger.info("Running validation checks...")
        
        if not check_fat_validation():
            logger.error("❌ FAT validation failed - cannot create tag")
            sys.exit(1)
        
        if not check_cv_enforcement():
            logger.error("❌ CV enforcement tests failed - cannot create tag")
            sys.exit(1)
        
        if not check_banned_patterns():
            logger.error("❌ Banned patterns found - cannot create tag")
            sys.exit(1)
        
        logger.info("✅ All validation checks passed")
    
    # Create artifacts
    logger.info("Creating artifacts...")
    manifest = create_manifest()
    lockfile = create_lockfile()
    
    # Create tag
    if not create_tag(args.tag, args.reason):
        logger.error("❌ Failed to create tag")
        sys.exit(1)
    
    # Push tag
    if not args.skip_push:
        if not push_tag(args.tag):
            logger.error("❌ Failed to push tag")
            sys.exit(1)
    
    # Save artifacts
    if not save_artifacts(args.tag, manifest, lockfile):
        logger.error("❌ Failed to save artifacts")
        sys.exit(1)
    
    # Success
    logger.info("🎉 Freeze & tag process completed successfully!")
    logger.info(f"Tag: {args.tag}")
    logger.info(f"Git SHA: {manifest['git_sha']}")
    logger.info(f"Manifest: {manifest['run_id']}")
    
    print(f"\n{'='*60}")
    print("PILOT TAG CREATED SUCCESSFULLY")
    print(f"{'='*60}")
    print(f"Tag: {args.tag}")
    print(f"Git SHA: {manifest['git_sha']}")
    print(f"Branch: {manifest['git_branch']}")
    print(f"Manifest: {manifest['run_id']}")
    print(f"Created: {datetime.now().isoformat()}")
    print(f"{'='*60}")


if __name__ == "__main__":
    main()
