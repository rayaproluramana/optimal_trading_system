#!/usr/bin/env python3
"""
Guardrail Retention & Archiving System
=======================================

Gzip daily snapshots + decision JSONs; keep 90 days hot, archive the rest.
"""

import sys
sys.path.append('.')

import json
import gzip
import shutil
from pathlib import Path
from datetime import datetime, timedelta
import logging

logger = logging.getLogger(__name__)

def compress_file(file_path, compressed_path):
    """Compress a file using gzip."""
    try:
        with open(file_path, 'rb') as f_in:
            with gzip.open(compressed_path, 'wb') as f_out:
                shutil.copyfileobj(f_in, f_out)
        return True
    except Exception as e:
        logger.error(f"Error compressing {file_path}: {e}")
        return False

def archive_old_files():
    """Archive files older than 90 days."""
    results_dir = Path("results")
    archive_dir = Path("archive")
    
    if not results_dir.exists():
        logger.info("No results directory found")
        return
    
    # Create archive directory
    archive_dir.mkdir(exist_ok=True)
    
    # Calculate cutoff date (90 days ago)
    cutoff_date = datetime.now() - timedelta(days=90)
    
    # Files to archive
    file_patterns = [
        "daily_snapshot_*.json",
        "guardrail_decision_*.json",
        "daily_kpis_*.json",
        "next_day_candidates_*.csv",
        "fill_discrepancies_*.csv",
        "sector_exposure_daily_*.csv"
    ]
    
    archived_count = 0
    compressed_count = 0
    
    for pattern in file_patterns:
        for file_path in results_dir.glob(pattern):
            try:
                # Check file modification time
                file_mtime = datetime.fromtimestamp(file_path.stat().st_mtime)
                
                if file_mtime < cutoff_date:
                    # Create archive subdirectory by year-month
                    archive_subdir = archive_dir / file_mtime.strftime("%Y-%m")
                    archive_subdir.mkdir(exist_ok=True)
                    
                    # Compress and move to archive
                    compressed_name = f"{file_path.stem}.gz"
                    compressed_path = archive_subdir / compressed_name
                    
                    if compress_file(file_path, compressed_path):
                        file_path.unlink()  # Remove original
                        archived_count += 1
                        compressed_count += 1
                        logger.info(f"Archived: {file_path.name} -> {compressed_path}")
                    else:
                        logger.error(f"Failed to compress: {file_path.name}")
                        
            except Exception as e:
                logger.error(f"Error processing {file_path}: {e}")
    
    logger.info(f"Archiving complete: {archived_count} files archived, {compressed_count} compressed")
    return archived_count, compressed_count

def compress_recent_files():
    """Compress recent files (last 7 days) for efficiency."""
    results_dir = Path("results")
    
    if not results_dir.exists():
        return
    
    # Calculate cutoff date (7 days ago)
    cutoff_date = datetime.now() - timedelta(days=7)
    
    # Files to compress
    file_patterns = [
        "daily_snapshot_*.json",
        "guardrail_decision_*.json",
        "daily_kpis_*.json"
    ]
    
    compressed_count = 0
    
    for pattern in file_patterns:
        for file_path in results_dir.glob(pattern):
            try:
                # Check file modification time
                file_mtime = datetime.fromtimestamp(file_path.stat().st_mtime)
                
                if cutoff_date <= file_mtime < datetime.now() - timedelta(days=1):
                    # Compress but keep in results directory
                    compressed_path = file_path.with_suffix(file_path.suffix + '.gz')
                    
                    if not compressed_path.exists():
                        if compress_file(file_path, compressed_path):
                            file_path.unlink()  # Remove original
                            compressed_count += 1
                            logger.info(f"Compressed: {file_path.name} -> {compressed_path.name}")
                        
            except Exception as e:
                logger.error(f"Error compressing {file_path}: {e}")
    
    logger.info(f"Compression complete: {compressed_count} files compressed")
    return compressed_count

def cleanup_old_archives():
    """Clean up archives older than 1 year."""
    archive_dir = Path("archive")
    
    if not archive_dir.exists():
        return
    
    # Calculate cutoff date (1 year ago)
    cutoff_date = datetime.now() - timedelta(days=365)
    
    cleaned_count = 0
    
    for archive_file in archive_dir.rglob("*.gz"):
        try:
            file_mtime = datetime.fromtimestamp(archive_file.stat().st_mtime)
            
            if file_mtime < cutoff_date:
                archive_file.unlink()
                cleaned_count += 1
                logger.info(f"Cleaned up old archive: {archive_file}")
                
        except Exception as e:
            logger.error(f"Error cleaning up {archive_file}: {e}")
    
    logger.info(f"Cleanup complete: {cleaned_count} old archives removed")
    return cleaned_count

def get_retention_stats():
    """Get retention statistics."""
    results_dir = Path("results")
    archive_dir = Path("archive")
    
    stats = {
        'results_files': 0,
        'results_size_mb': 0,
        'archive_files': 0,
        'archive_size_mb': 0,
        'compressed_files': 0
    }
    
    # Count results files
    if results_dir.exists():
        for file_path in results_dir.iterdir():
            if file_path.is_file():
                stats['results_files'] += 1
                stats['results_size_mb'] += file_path.stat().st_size / (1024 * 1024)
                
                if file_path.suffix == '.gz':
                    stats['compressed_files'] += 1
    
    # Count archive files
    if archive_dir.exists():
        for file_path in archive_dir.rglob("*.gz"):
            stats['archive_files'] += 1
            stats['archive_size_mb'] += file_path.stat().st_size / (1024 * 1024)
    
    return stats

def main():
    """Main retention and archiving process."""
    print("GUARDRAIL RETENTION & ARCHIVING")
    print("=" * 40)
    
    # Get initial stats
    initial_stats = get_retention_stats()
    print(f"\nINITIAL STATS:")
    print(f"Results files: {initial_stats['results_files']} ({initial_stats['results_size_mb']:.1f} MB)")
    print(f"Compressed files: {initial_stats['compressed_files']}")
    print(f"Archive files: {initial_stats['archive_files']} ({initial_stats['archive_size_mb']:.1f} MB)")
    
    # Compress recent files
    print(f"\nCompressing recent files...")
    compressed_count = compress_recent_files()
    
    # Archive old files
    print(f"\nArchiving old files (>90 days)...")
    archived_count, archived_compressed = archive_old_files()
    
    # Cleanup old archives
    print(f"\nCleaning up old archives (>1 year)...")
    cleaned_count = cleanup_old_archives()
    
    # Get final stats
    final_stats = get_retention_stats()
    print(f"\nFINAL STATS:")
    print(f"Results files: {final_stats['results_files']} ({final_stats['results_size_mb']:.1f} MB)")
    print(f"Compressed files: {final_stats['compressed_files']}")
    print(f"Archive files: {final_stats['archive_files']} ({final_stats['archive_size_mb']:.1f} MB)")
    
    print(f"\nSUMMARY:")
    print(f"Files compressed: {compressed_count}")
    print(f"Files archived: {archived_count}")
    print(f"Old archives cleaned: {cleaned_count}")
    
    print(f"\nRetention policy: 90 days hot, 1 year archived, rest deleted")

if __name__ == "__main__":
    main()


