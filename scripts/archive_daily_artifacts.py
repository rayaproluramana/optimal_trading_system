#!/usr/bin/env python3
"""
Archive Daily Artifacts
========================

Zips artifacts for archival (wire to S3 in your runner).

Usage:
    python scripts/archive_daily_artifacts.py --run-id <id> --artifact-dir <dir>
"""

import argparse
import json
import logging
import shutil
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Optional

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


class ArtifactArchiver:
    """Artifact archiver."""
    
    def __init__(self, run_id: str, artifact_dir: str):
        """Initialize artifact archiver."""
        self.run_id = run_id
        self.artifact_dir = Path(artifact_dir)
        self.archive_dir = Path("artifacts") / "archives"
        self.archive_dir.mkdir(parents=True, exist_ok=True)
        
        logger.info(f"Artifact archiver initialized for run: {run_id}")
        logger.info(f"Artifact directory: {self.artifact_dir}")
    
    def archive_artifacts(self) -> bool:
        """Archive artifacts for the run."""
        logger.info("Starting artifact archival...")
        
        if not self.artifact_dir.exists():
            logger.error(f"❌ Artifact directory does not exist: {self.artifact_dir}")
            return False
        
        try:
            # Create archive filename
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            archive_filename = f"{self.run_id}_{timestamp}.zip"
            archive_path = self.archive_dir / archive_filename
            
            logger.info(f"Creating archive: {archive_path}")
            
            # Create zip archive
            shutil.make_archive(
                str(archive_path.with_suffix('')),
                'zip',
                str(self.artifact_dir)
            )
            
            # Verify archive was created
            if archive_path.exists():
                archive_size = archive_path.stat().st_size
                logger.info(f"✅ Archive created successfully: {archive_path}")
                logger.info(f"Archive size: {archive_size:,} bytes")
                
                # Create archive manifest
                self._create_archive_manifest(archive_path, archive_size)
                
                return True
            else:
                logger.error(f"❌ Archive creation failed: {archive_path}")
                return False
                
        except Exception as e:
            logger.error(f"❌ Archive creation failed with exception: {e}")
            return False
    
    def _create_archive_manifest(self, archive_path: Path, archive_size: int) -> None:
        """Create archive manifest."""
        try:
            manifest = {
                "run_id": self.run_id,
                "archive_path": str(archive_path),
                "archive_size": archive_size,
                "created_at": datetime.now().isoformat(),
                "artifact_dir": str(self.artifact_dir),
                "files_included": self._get_files_list()
            }
            
            manifest_path = archive_path.with_suffix('.manifest.json')
            with open(manifest_path, 'w') as f:
                json.dump(manifest, f, indent=2)
            
            logger.info(f"Archive manifest created: {manifest_path}")
            
        except Exception as e:
            logger.error(f"Failed to create archive manifest: {e}")
    
    def _get_files_list(self) -> list:
        """Get list of files in artifact directory."""
        try:
            files = []
            for file_path in self.artifact_dir.rglob("*"):
                if file_path.is_file():
                    files.append({
                        "path": str(file_path.relative_to(self.artifact_dir)),
                        "size": file_path.stat().st_size,
                        "modified": datetime.fromtimestamp(file_path.stat().st_mtime).isoformat()
                    })
            return files
        except Exception as e:
            logger.error(f"Failed to get files list: {e}")
            return []
    
    def cleanup_old_archives(self, keep_days: int = 30) -> None:
        """Cleanup old archives."""
        try:
            cutoff_time = time.time() - (keep_days * 24 * 3600)
            cleaned_count = 0
            
            for archive_file in self.archive_dir.glob("*.zip"):
                if archive_file.stat().st_mtime < cutoff_time:
                    archive_file.unlink()
                    # Also remove manifest if it exists
                    manifest_file = archive_file.with_suffix('.manifest.json')
                    if manifest_file.exists():
                        manifest_file.unlink()
                    cleaned_count += 1
            
            if cleaned_count > 0:
                logger.info(f"Cleaned up {cleaned_count} old archives")
            
        except Exception as e:
            logger.error(f"Failed to cleanup old archives: {e}")
    
    def list_archives(self) -> None:
        """List available archives."""
        try:
            archives = list(self.archive_dir.glob("*.zip"))
            
            if not archives:
                logger.info("No archives found")
                return
            
            logger.info(f"Found {len(archives)} archives:")
            for archive in sorted(archives, key=lambda f: f.stat().st_mtime, reverse=True):
                size = archive.stat().st_size
                modified = datetime.fromtimestamp(archive.stat().st_mtime)
                logger.info(f"  {archive.name} ({size:,} bytes, {modified.strftime('%Y-%m-%d %H:%M:%S')})")
                
        except Exception as e:
            logger.error(f"Failed to list archives: {e}")


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(description="Archive Daily Artifacts")
    parser.add_argument("--run-id", required=True, help="Run ID")
    parser.add_argument("--artifact-dir", required=True, help="Artifact directory")
    parser.add_argument("--cleanup", type=int, help="Cleanup archives older than N days")
    parser.add_argument("--list", action="store_true", help="List available archives")
    
    args = parser.parse_args()
    
    try:
        archiver = ArtifactArchiver(args.run_id, args.artifact_dir)
        
        if args.list:
            archiver.list_archives()
            sys.exit(0)
        
        if args.cleanup:
            archiver.cleanup_old_archives(args.cleanup)
        
        success = archiver.archive_artifacts()
        
        if success:
            logger.info("🎉 Artifact archival completed successfully")
            sys.exit(0)
        else:
            logger.error("❌ Artifact archival failed")
            sys.exit(1)
            
    except Exception as e:
        logger.error(f"Artifact archival failed: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
