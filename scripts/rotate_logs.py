#!/usr/bin/env python3
"""
Rotate Logs
===========

Size-based log rotation.

Usage:
    python scripts/rotate_logs.py
"""

import argparse
import logging
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import List

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


class LogRotator:
    """Log rotator."""
    
    def __init__(self, log_dirs: List[str], max_size_mb: int = 100, keep_rotations: int = 5):
        """Initialize log rotator."""
        self.log_dirs = [Path(d) for d in log_dirs]
        self.max_size_bytes = max_size_mb * 1024 * 1024
        self.keep_rotations = keep_rotations
        
        logger.info(f"Log rotator initialized")
        logger.info(f"Log directories: {self.log_dirs}")
        logger.info(f"Max size: {max_size_mb} MB")
        logger.info(f"Keep rotations: {keep_rotations}")
    
    def rotate_logs(self) -> bool:
        """Rotate logs in all directories."""
        logger.info("Starting log rotation...")
        
        all_success = True
        
        for log_dir in self.log_dirs:
            if not log_dir.exists():
                logger.warning(f"⚠️ Log directory does not exist: {log_dir}")
                continue
            
            logger.info(f"Rotating logs in: {log_dir}")
            
            try:
                success = self._rotate_directory(log_dir)
                if not success:
                    all_success = False
                    
            except Exception as e:
                logger.error(f"❌ Error rotating logs in {log_dir}: {e}")
                all_success = False
        
        if all_success:
            logger.info("🎉 Log rotation completed successfully")
        else:
            logger.error("❌ Log rotation completed with errors")
        
        return all_success
    
    def _rotate_directory(self, log_dir: Path) -> bool:
        """Rotate logs in a specific directory."""
        try:
            # Find all log files
            log_files = []
            for pattern in ["*.log", "*.out", "*.err"]:
                log_files.extend(log_dir.glob(pattern))
            
            if not log_files:
                logger.info(f"No log files found in {log_dir}")
                return True
            
            rotated_count = 0
            
            for log_file in log_files:
                if self._should_rotate(log_file):
                    if self._rotate_file(log_file):
                        rotated_count += 1
                    else:
                        return False
            
            if rotated_count > 0:
                logger.info(f"Rotated {rotated_count} files in {log_dir}")
            
            return True
            
        except Exception as e:
            logger.error(f"Error rotating directory {log_dir}: {e}")
            return False
    
    def _should_rotate(self, log_file: Path) -> bool:
        """Check if a log file should be rotated."""
        try:
            file_size = log_file.stat().st_size
            return file_size > self.max_size_bytes
        except Exception:
            return False
    
    def _rotate_file(self, log_file: Path) -> bool:
        """Rotate a single log file."""
        try:
            # Create rotated filename with timestamp
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            rotated_name = f"{log_file.stem}_{timestamp}{log_file.suffix}"
            rotated_path = log_file.parent / rotated_name
            
            # Move current file to rotated name
            log_file.rename(rotated_path)
            logger.info(f"Rotated: {log_file.name} -> {rotated_name}")
            
            # Cleanup old rotations
            self._cleanup_old_rotations(log_file)
            
            return True
            
        except Exception as e:
            logger.error(f"Error rotating file {log_file}: {e}")
            return False
    
    def _cleanup_old_rotations(self, original_file: Path) -> None:
        """Cleanup old rotated files."""
        try:
            # Find all rotated files for this log
            pattern = f"{original_file.stem}_*{original_file.suffix}"
            rotated_files = list(original_file.parent.glob(pattern))
            
            # Sort by modification time (newest first)
            rotated_files.sort(key=lambda f: f.stat().st_mtime, reverse=True)
            
            # Keep only the specified number of rotations
            files_to_delete = rotated_files[self.keep_rotations:]
            
            for file_to_delete in files_to_delete:
                file_to_delete.unlink()
                logger.info(f"Cleaned up old rotation: {file_to_delete.name}")
                
        except Exception as e:
            logger.error(f"Error cleaning up old rotations for {original_file}: {e}")
    
    def get_rotation_summary(self) -> dict:
        """Get rotation summary."""
        summary = {
            "timestamp": datetime.now().isoformat(),
            "max_size_mb": self.max_size_bytes // (1024 * 1024),
            "keep_rotations": self.keep_rotations,
            "directories": {}
        }
        
        for log_dir in self.log_dirs:
            if not log_dir.exists():
                summary["directories"][str(log_dir)] = {"status": "not_found"}
                continue
            
            try:
                log_files = []
                for pattern in ["*.log", "*.out", "*.err"]:
                    for log_file in log_dir.glob(pattern):
                        file_size = log_file.stat().st_size
                        log_files.append({
                            "name": log_file.name,
                            "size_mb": file_size / (1024 * 1024),
                            "needs_rotation": file_size > self.max_size_bytes
                        })
                
                summary["directories"][str(log_dir)] = {
                    "status": "found",
                    "log_files": log_files
                }
                
            except Exception as e:
                summary["directories"][str(log_dir)] = {
                    "status": "error",
                    "error": str(e)
                }
        
        return summary


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(description="Rotate Logs")
    parser.add_argument("--log-dirs", nargs="+", default=["logs"], help="Log directories to rotate")
    parser.add_argument("--max-size-mb", type=int, default=100, help="Maximum log file size in MB")
    parser.add_argument("--keep-rotations", type=int, default=5, help="Number of rotations to keep")
    parser.add_argument("--summary", action="store_true", help="Print rotation summary")
    
    args = parser.parse_args()
    
    try:
        rotator = LogRotator(args.log_dirs, args.max_size_mb, args.keep_rotations)
        
        if args.summary:
            summary = rotator.get_rotation_summary()
            print("\n" + "="*60)
            print("LOG ROTATION SUMMARY")
            print("="*60)
            print(f"Timestamp: {summary['timestamp']}")
            print(f"Max Size: {summary['max_size_mb']} MB")
            print(f"Keep Rotations: {summary['keep_rotations']}")
            print("\nDirectories:")
            for dir_path, info in summary["directories"].items():
                print(f"  {dir_path}: {info['status']}")
                if info["status"] == "found" and info["log_files"]:
                    for log_file in info["log_files"]:
                        needs_rotation = " (needs rotation)" if log_file["needs_rotation"] else ""
                        print(f"    {log_file['name']}: {log_file['size_mb']:.1f} MB{needs_rotation}")
        
        success = rotator.rotate_logs()
        
        if success:
            logger.info("✅ Log rotation PASSED")
            sys.exit(0)
        else:
            logger.error("❌ Log rotation FAILED")
            sys.exit(1)
            
    except Exception as e:
        logger.error(f"Log rotation failed: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
