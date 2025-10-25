#!/usr/bin/env python3
"""
Enhanced Archive System
======================

Includes SHA256 for each artifact + RUN_INDEX.json with retention labels.
Compresses logs.ndjson to .ndjson.gz and maintains 1-year retention.
"""

import hashlib
import json
import logging
import gzip
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, List, Optional

logger = logging.getLogger(__name__)


class EnhancedArchiveSystem:
    """Enhanced archive system with SHA256 and retention management."""
    
    def __init__(self, pilot_tag: str):
        """Initialize with pilot tag."""
        self.pilot_tag = pilot_tag
        self.archive_dir = Path("artifacts/pilot/phase1/archive")
        self.archive_dir.mkdir(parents=True, exist_ok=True)
        
        logger.info(f"Enhanced Archive System initialized for {pilot_tag}")
    
    def archive_daily_artifacts(self, date: str, artifacts: Dict[str, Any]) -> Dict[str, Any]:
        """
        Archive daily artifacts with SHA256 and retention labels.
        
        Args:
            date: Trading date (YYYY-MM-DD)
            artifacts: Dictionary of artifacts to archive
            
        Returns:
            Archive results with SHA256 hashes
        """
        logger.info(f"📦 Archiving daily artifacts for {date}")
        
        run_id = f"{self.pilot_tag}_{date}"
        run_dir = self.archive_dir / run_id
        run_dir.mkdir(parents=True, exist_ok=True)
        
        archive_results = {
            "run_id": run_id,
            "date": date,
            "pilot_tag": self.pilot_tag,
            "archived_at": datetime.now().isoformat(),
            "artifacts": {},
            "run_index": {
                "run_id": run_id,
                "date": date,
                "pilot_tag": self.pilot_tag,
                "archived_at": datetime.now().isoformat(),
                "retention_policy": "1_year",
                "artifacts": []
            }
        }
        
        # Required artifacts
        required_artifacts = [
            "manifest.json",
            "metrics.json", 
            "tripwire.json",
            "capacity_curve.csv",
            "cost_sweep.csv",
            "logs.ndjson"
        ]
        
        for artifact_name in required_artifacts:
            try:
                if artifact_name in artifacts:
                    artifact_data = artifacts[artifact_name]
                    artifact_path = run_dir / artifact_name
                    
                    # Save artifact
                    if artifact_name.endswith('.json'):
                        with open(artifact_path, 'w') as f:
                            json.dump(artifact_data, f, indent=2)
                    elif artifact_name.endswith('.csv'):
                        artifact_data.to_csv(artifact_path, index=False)
                    elif artifact_name.endswith('.ndjson'):
                        # Compress logs to .ndjson.gz
                        compressed_path = artifact_path.with_suffix('.ndjson.gz')
                        with gzip.open(compressed_path, 'wt') as f:
                            for line in artifact_data:
                                f.write(line + '\n')
                        artifact_path = compressed_path
                        artifact_name = artifact_name.replace('.ndjson', '.ndjson.gz')
                    
                    # Calculate SHA256
                    sha256_hash = self._calculate_sha256(artifact_path)
                    
                    # Get file size
                    file_size = artifact_path.stat().st_size
                    
                    # Archive result
                    archive_results["artifacts"][artifact_name] = {
                        "path": str(artifact_path),
                        "sha256": sha256_hash,
                        "size_bytes": file_size,
                        "archived_at": datetime.now().isoformat(),
                        "retention_policy": "1_year"
                    }
                    
                    # Add to run index
                    archive_results["run_index"]["artifacts"].append({
                        "name": artifact_name,
                        "path": str(artifact_path),
                        "sha256": sha256_hash,
                        "size_bytes": file_size,
                        "retention_policy": "1_year"
                    })
                    
                    logger.info(f"✅ Archived {artifact_name}: {sha256_hash[:16]}... ({file_size} bytes)")
                    
                else:
                    logger.warning(f"⚠️ Missing required artifact: {artifact_name}")
                    archive_results["artifacts"][artifact_name] = {
                        "status": "missing",
                        "error": "Required artifact not provided"
                    }
                    
            except Exception as e:
                logger.error(f"❌ Failed to archive {artifact_name}: {e}")
                archive_results["artifacts"][artifact_name] = {
                    "status": "error",
                    "error": str(e)
                }
        
        # Save RUN_INDEX.json
        run_index_path = run_dir / "RUN_INDEX.json"
        with open(run_index_path, 'w') as f:
            json.dump(archive_results["run_index"], f, indent=2)
        
        # Calculate overall archive hash
        archive_results["archive_sha256"] = self._calculate_sha256(run_index_path)
        
        # Save archive results
        results_path = run_dir / "archive_results.json"
        with open(results_path, 'w') as f:
            json.dump(archive_results, f, indent=2)
        
        logger.info(f"📊 Archive completed: {run_id}")
        logger.info(f"📁 Archive directory: {run_dir}")
        logger.info(f"🔐 Archive SHA256: {archive_results['archive_sha256'][:16]}...")
        
        return archive_results
    
    def _calculate_sha256(self, file_path: Path) -> str:
        """Calculate SHA256 hash of a file."""
        try:
            hash_sha256 = hashlib.sha256()
            with open(file_path, "rb") as f:
                for chunk in iter(lambda: f.read(4096), b""):
                    hash_sha256.update(chunk)
            return hash_sha256.hexdigest()
        except Exception as e:
            logger.error(f"Failed to calculate SHA256 for {file_path}: {e}")
            return "error"
    
    def verify_archive_integrity(self, run_id: str) -> Dict[str, Any]:
        """Verify archive integrity using SHA256 hashes."""
        logger.info(f"🔍 Verifying archive integrity for {run_id}")
        
        run_dir = self.archive_dir / run_id
        if not run_dir.exists():
            return {
                "status": "error",
                "message": f"Archive directory not found: {run_dir}"
            }
        
        run_index_path = run_dir / "RUN_INDEX.json"
        if not run_index_path.exists():
            return {
                "status": "error", 
                "message": f"RUN_INDEX.json not found: {run_index_path}"
            }
        
        try:
            with open(run_index_path, 'r') as f:
                run_index = json.load(f)
            
            verification_results = {
                "run_id": run_id,
                "verified_at": datetime.now().isoformat(),
                "status": "pass",
                "artifacts": {},
                "issues": []
            }
            
            for artifact_info in run_index["artifacts"]:
                artifact_name = artifact_info["name"]
                artifact_path = Path(artifact_info["path"])
                expected_sha256 = artifact_info["sha256"]
                
                if artifact_path.exists():
                    actual_sha256 = self._calculate_sha256(artifact_path)
                    
                    if actual_sha256 == expected_sha256:
                        verification_results["artifacts"][artifact_name] = {
                            "status": "pass",
                            "sha256_match": True
                        }
                    else:
                        verification_results["artifacts"][artifact_name] = {
                            "status": "fail",
                            "sha256_match": False,
                            "expected": expected_sha256,
                            "actual": actual_sha256
                        }
                        verification_results["issues"].append({
                            "type": "sha256_mismatch",
                            "artifact": artifact_name,
                            "message": f"SHA256 mismatch for {artifact_name}"
                        })
                        verification_results["status"] = "fail"
                else:
                    verification_results["artifacts"][artifact_name] = {
                        "status": "missing",
                        "sha256_match": False
                    }
                    verification_results["issues"].append({
                        "type": "missing_file",
                        "artifact": artifact_name,
                        "message": f"Artifact file missing: {artifact_name}"
                    })
                    verification_results["status"] = "fail"
            
            logger.info(f"✅ Archive verification completed: {verification_results['status']}")
            return verification_results
            
        except Exception as e:
            logger.error(f"Archive verification failed: {e}")
            return {
                "status": "error",
                "message": str(e)
            }
    
    def list_archives(self) -> List[Dict[str, Any]]:
        """List all archived runs."""
        archives = []
        
        for run_dir in self.archive_dir.iterdir():
            if run_dir.is_dir():
                run_index_path = run_dir / "RUN_INDEX.json"
                if run_index_path.exists():
                    try:
                        with open(run_index_path, 'r') as f:
                            run_index = json.load(f)
                        archives.append(run_index)
                    except Exception as e:
                        logger.warning(f"Failed to read RUN_INDEX for {run_dir.name}: {e}")
        
        return sorted(archives, key=lambda x: x["date"], reverse=True)


def main():
    """Test the enhanced archive system."""
    archive_system = EnhancedArchiveSystem("pilot-20251017")
    
    # Create sample artifacts
    sample_artifacts = {
        "manifest.json": {
            "run_id": "pilot-20251017_2025-10-17",
            "timestamp": datetime.now().isoformat(),
            "git_sha": "abc123"
        },
        "metrics.json": {
            "sharpe_ratio": 1.2,
            "information_ratio": 0.5,
            "max_drawdown": 0.08
        },
        "tripwire.json": {
            "placebo": {"passed": True, "pvalue": 0.1},
            "extra_lag": {"passed": True, "degradation": 0.05},
            "jackknife": {"passed": True, "cv": 0.15}
        },
        "capacity_curve.csv": None,  # Would be actual DataFrame
        "cost_sweep.csv": None,      # Would be actual DataFrame
        "logs.ndjson": ["log line 1", "log line 2", "log line 3"]
    }
    
    # Archive artifacts
    results = archive_system.archive_daily_artifacts("2025-10-17", sample_artifacts)
    
    print(f"Archive Status: {results['run_id']}")
    print(f"Artifacts Archived: {len(results['artifacts'])}")
    print(f"Archive SHA256: {results['archive_sha256'][:16]}...")


if __name__ == "__main__":
    main()


















