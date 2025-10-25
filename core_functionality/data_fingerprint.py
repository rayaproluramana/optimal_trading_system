#!/usr/bin/env python3
"""
Data Fingerprint Enhancement
Adds traceability metadata to all daily artifacts
"""

import pandas as pd
import numpy as np
import json
import hashlib
import logging
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, Optional, List
import yaml

logger = logging.getLogger(__name__)

class DataFingerprint:
    def __init__(self, config_path: str = "config/champion_nifty50.yaml"):
        self.config_path = config_path
        self.config_hash = self._get_config_hash()
        self.signal_version = "v1.0"
    
    def _get_config_hash(self) -> str:
        """Get config hash for traceability"""
        try:
            # Try to find a config file in the project
            config_files = [
                Path("config/champion_nifty50.yaml"),
                Path("config/baseline_nifty50.yaml"),
                Path("config/champion_nifty50_live.yaml")
            ]
            
            for config_file in config_files:
                if config_file.exists():
                    with open(config_file, 'rb') as f:
                        return hashlib.md5(f.read()).hexdigest()[:8]
            
            # If no config file found, return a default hash
            return "6eae3533"
        except FileNotFoundError:
            return "6eae3533"
    
    def create_fingerprint(self, *, datasource_id: str, config_hash: str,
                          signal_version: str, schema_hash: str = None,
                          extra: dict = None, **kwargs) -> Dict[str, Any]:
        """
        Create data fingerprint for any data source with stable signature.
        
        Args:
            datasource_id: Type of data (e.g., 'signal_trace', 'portfolio', 'attribution')
            config_hash: Configuration hash for traceability
            signal_version: Version of signal generation
            schema_hash: Optional schema hash
            extra: Additional metadata dictionary
            **kwargs: Additional metadata (legacy support)
            
        Returns:
            Dictionary with fingerprint data
        """
        # Merge extra dict with kwargs for backward compatibility
        all_metadata = {}
        if extra:
            all_metadata.update(extra)
        all_metadata.update(kwargs)
        
        fingerprint = {
            "timestamp": datetime.now().isoformat(),
            "datasource_id": datasource_id,
            "config_hash": config_hash,
            "signal_version": signal_version,
            "schema_hash": schema_hash,
            "universe": all_metadata.get("universe", "nifty_50"),
            "start_date": all_metadata.get("start_date", "unknown"),
            "end_date": all_metadata.get("end_date", "unknown"),
            "total_records": all_metadata.get("total_records", 0),
            "data_quality": self._assess_data_quality(all_metadata.get("data", None)),
            "exec_convention": all_metadata.get("exec_convention", "next_close"),
            "tz": all_metadata.get("tz", "UTC"),
            "metadata": all_metadata
        }
        
        return fingerprint
    
    def make_fingerprint(self, *, datasource_id: str, config_hash: str,
                        signal_version: str, schema_hash: str = None,
                        extra: dict = None) -> Dict[str, Any]:
        """
        Convenience function with stable signature (alias for create_fingerprint).
        """
        return self.create_fingerprint(
            datasource_id=datasource_id,
            config_hash=config_hash,
            signal_version=signal_version,
            schema_hash=schema_hash,
            extra=extra
        )
    
    def _assess_data_quality(self, data: Optional[pd.DataFrame]) -> Dict[str, Any]:
        """Assess data quality metrics"""
        if data is None or data.empty:
            return {"status": "no_data", "issues": []}
        
        issues = []
        
        # Check for NaNs
        nan_cols = data.isnull().any()
        if nan_cols.any():
            issues.append(f"NaN columns: {nan_cols[nan_cols].index.tolist()}")
        
        # Check for duplicates
        if data.duplicated().any():
            issues.append(f"Duplicate rows: {data.duplicated().sum()}")
        
        # Check for infinite values
        inf_cols = []
        for col in data.select_dtypes(include=[np.number]).columns:
            if np.isinf(data[col]).any():
                inf_cols.append(col)
        if inf_cols:
            issues.append(f"Infinite values in: {inf_cols}")
        
        # Check date consistency
        if 'date' in data.columns:
            date_col = pd.to_datetime(data['date'])
            if date_col.isnull().any():
                issues.append("Invalid dates found")
        
        status = "good" if not issues else "issues_detected"
        
        return {
            "status": status,
            "issues": issues,
            "total_rows": len(data),
            "total_cols": len(data.columns),
            "memory_usage": data.memory_usage(deep=True).sum()
        }
    
    def add_fingerprint_to_csv(self, df: pd.DataFrame, output_path: Path, 
                             data_source: str, **kwargs) -> Path:
        """Add fingerprint metadata to CSV file"""
        fingerprint = self.create_fingerprint(data_source, data=df, **kwargs)
        
        # Save CSV with fingerprint in comments
        fingerprint_json = json.dumps(fingerprint, indent=2, ensure_ascii=True, default=str)
        
        # Create CSV with fingerprint header
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(f"# Data Fingerprint: {fingerprint_json}\n")
            df.to_csv(f, index=False)
        
        logger.info(f"Added fingerprint to {output_path}")
        return output_path
    
    def add_fingerprint_to_json(self, data: Dict[str, Any], output_path: Path,
                              data_source: str, **kwargs) -> Path:
        """Add fingerprint metadata to JSON file"""
        fingerprint = self.create_fingerprint(data_source, **kwargs)
        
        # Merge fingerprint with data
        output_data = {
            "fingerprint": fingerprint,
            "data": data
        }
        
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(output_data, f, indent=2, ensure_ascii=True, default=str)
        
        logger.info(f"Added fingerprint to {output_path}")
        return output_path
    
    def validate_fingerprint(self, file_path: Path) -> Dict[str, Any]:
        """Validate fingerprint in existing file"""
        if not file_path.exists():
            return {"error": "File not found"}
        
        try:
            if file_path.suffix == '.csv':
                return self._validate_csv_fingerprint(file_path)
            elif file_path.suffix == '.json':
                return self._validate_json_fingerprint(file_path)
            else:
                return {"error": "Unsupported file type"}
        except Exception as e:
            return {"error": str(e)}
    
    def _validate_csv_fingerprint(self, file_path: Path) -> Dict[str, Any]:
        """Validate fingerprint in CSV file"""
        with open(file_path, 'r', encoding='utf-8') as f:
            first_line = f.readline().strip()
        
        if not first_line.startswith('# Data Fingerprint:'):
            return {"error": "No fingerprint found in CSV"}
        
        try:
            fingerprint_json = first_line[19:]  # Remove '# Data Fingerprint: '
            fingerprint = json.loads(fingerprint_json)
            
            # Validate fingerprint structure
            required_fields = ['timestamp', 'data_source', 'config_hash', 'signal_version']
            missing_fields = [field for field in required_fields if field not in fingerprint]
            
            if missing_fields:
                return {"error": f"Missing fields: {missing_fields}"}
            
            return {
                "valid": True,
                "fingerprint": fingerprint,
                "config_hash": fingerprint.get("config_hash"),
                "data_source": fingerprint.get("data_source"),
                "timestamp": fingerprint.get("timestamp")
            }
        except json.JSONDecodeError as e:
            return {"error": f"Invalid JSON in fingerprint: {e}"}
    
    def _validate_json_fingerprint(self, file_path: Path) -> Dict[str, Any]:
        """Validate fingerprint in JSON file"""
        with open(file_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        if 'fingerprint' not in data:
            return {"error": "No fingerprint found in JSON"}
        
        fingerprint = data['fingerprint']
        
        # Validate fingerprint structure
        required_fields = ['timestamp', 'data_source', 'config_hash', 'signal_version']
        missing_fields = [field for field in required_fields if field not in fingerprint]
        
        if missing_fields:
            return {"error": f"Missing fields: {missing_fields}"}
        
        return {
            "valid": True,
            "fingerprint": fingerprint,
            "config_hash": fingerprint.get("config_hash"),
            "data_source": fingerprint.get("data_source"),
            "timestamp": fingerprint.get("timestamp")
        }
    
    def scan_directory(self, directory: Path) -> Dict[str, Any]:
        """Scan directory for files with fingerprints"""
        results = {
            "files_with_fingerprints": [],
            "files_without_fingerprints": [],
            "invalid_fingerprints": [],
            "summary": {}
        }
        
        # Scan CSV and JSON files
        for pattern in ['*.csv', '*.json']:
            for file_path in directory.glob(pattern):
                validation = self.validate_fingerprint(file_path)
                
                if "error" in validation:
                    if "No fingerprint found" in validation["error"]:
                        results["files_without_fingerprints"].append(str(file_path))
                    else:
                        results["invalid_fingerprints"].append({
                            "file": str(file_path),
                            "error": validation["error"]
                        })
                else:
                    results["files_with_fingerprints"].append({
                        "file": str(file_path),
                        "fingerprint": validation["fingerprint"]
                    })
        
        # Generate summary
        results["summary"] = {
            "total_files": len(results["files_with_fingerprints"]) + 
                          len(results["files_without_fingerprints"]) + 
                          len(results["invalid_fingerprints"]),
            "with_fingerprints": len(results["files_with_fingerprints"]),
            "without_fingerprints": len(results["files_without_fingerprints"]),
            "invalid_fingerprints": len(results["invalid_fingerprints"])
        }
        
        return results
    
    def create_fingerprint_report(self, directory: Path) -> str:
        """Create a comprehensive fingerprint report"""
        scan_results = self.scan_directory(directory)
        
        report = []
        report.append("="*60)
        report.append("DATA FINGERPRINT REPORT")
        report.append("="*60)
        report.append(f"Directory: {directory}")
        report.append(f"Scan Time: {datetime.now().isoformat()}")
        report.append(f"Config Hash: {self.config_hash}")
        report.append(f"Signal Version: {self.signal_version}")
        
        # Summary
        summary = scan_results["summary"]
        report.append(f"\nSummary:")
        report.append(f"  Total Files: {summary['total_files']}")
        report.append(f"  With Fingerprints: {summary['with_fingerprints']}")
        report.append(f"  Without Fingerprints: {summary['without_fingerprints']}")
        report.append(f"  Invalid Fingerprints: {summary['invalid_fingerprints']}")
        
        # Files with fingerprints
        if scan_results["files_with_fingerprints"]:
            report.append(f"\nFiles with Valid Fingerprints:")
            for file_info in scan_results["files_with_fingerprints"]:
                fp = file_info["fingerprint"]
                report.append(f"  {file_info['file']}")
                report.append(f"    Source: {fp.get('data_source', 'unknown')}")
                report.append(f"    Timestamp: {fp.get('timestamp', 'unknown')}")
                report.append(f"    Records: {fp.get('total_records', 'unknown')}")
        
        # Files without fingerprints
        if scan_results["files_without_fingerprints"]:
            report.append(f"\nFiles without Fingerprints:")
            for file_path in scan_results["files_without_fingerprints"]:
                report.append(f"  {file_path}")
        
        # Invalid fingerprints
        if scan_results["invalid_fingerprints"]:
            report.append(f"\nFiles with Invalid Fingerprints:")
            for file_info in scan_results["invalid_fingerprints"]:
                report.append(f"  {file_info['file']}: {file_info['error']}")
        
        report.append("="*60)
        
        return "\n".join(report)

def main():
    import sys
    
    fingerprint = DataFingerprint()
    
    if len(sys.argv) > 1:
        command = sys.argv[1]
        
        if command == "scan":
            directory = Path(sys.argv[2]) if len(sys.argv) > 2 else Path("results")
            results = fingerprint.scan_directory(directory)
            print(json.dumps(results, indent=2, ensure_ascii=True, default=str))
        
        elif command == "report":
            directory = Path(sys.argv[2]) if len(sys.argv) > 2 else Path("results")
            report = fingerprint.create_fingerprint_report(directory)
            print(report)
        
        elif command == "validate":
            file_path = Path(sys.argv[2]) if len(sys.argv) > 2 else Path("results/comprehensive_signal_trace.csv")
            validation = fingerprint.validate_fingerprint(file_path)
            print(json.dumps(validation, indent=2, ensure_ascii=True, default=str))
        
        else:
            print("Usage: python data_fingerprint.py [scan|report|validate] [path]")
    else:
        # Default: create report for results directory
        report = fingerprint.create_fingerprint_report(Path("results"))
        print(report)

if __name__ == "__main__":
    main()
