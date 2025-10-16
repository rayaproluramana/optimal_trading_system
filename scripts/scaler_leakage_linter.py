#!/usr/bin/env python3
"""
Scaler Leakage Linter
=====================

Static analysis script to detect scaler instantiation outside of Pipeline.
This prevents the most common form of data leakage in ML models.

Usage:
    python scripts/scaler_leakage_linter.py [path]
    
Examples:
    python scripts/scaler_leakage_linter.py core_functionality/
    python scripts/scaler_leakage_linter.py models/
    python scripts/scaler_leakage_linter.py  # scans entire repo
"""

import os
import re
import sys
import argparse
from pathlib import Path
from typing import List, Tuple, Dict


class ScalerLeakageLinter:
    """Detects scaler instantiation outside of Pipeline."""
    
    # Scaler classes that must be wrapped in Pipeline
    SCALER_CLASSES = [
        'StandardScaler',
        'MinMaxScaler', 
        'RobustScaler',
        'MaxAbsScaler',
        'QuantileTransformer',
        'PowerTransformer',
        'Normalizer'
    ]
    
    # Pipeline classes that are acceptable
    PIPELINE_CLASSES = [
        'Pipeline',
        'ColumnTransformer',
        'FeatureUnion',
        'TransformedTargetRegressor'
    ]
    
    def __init__(self, root_path: str = "."):
        self.root_path = Path(root_path)
        self.violations: List[Dict] = []
        
    def scan_file(self, file_path: Path) -> List[Dict]:
        """Scan a single Python file for scaler violations."""
        violations = []
        
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read()
                lines = content.split('\n')
        except Exception as e:
            print(f"Warning: Could not read {file_path}: {e}")
            return violations
            
        for i, line in enumerate(lines, 1):
            # Skip comments and docstrings
            stripped = line.strip()
            if stripped.startswith('#') or stripped.startswith('"""') or stripped.startswith("'''"):
                continue
                
            # Check for scaler instantiation
            for scaler_class in self.SCALER_CLASSES:
                # Pattern: scaler = StandardScaler() or self.scaler = StandardScaler()
                pattern = rf'(\w+)\s*=\s*{scaler_class}\s*\('
                match = re.search(pattern, line)
                
                if match:
                    # Check if this is inside a Pipeline
                    if not self._is_inside_pipeline(lines, i-1):
                        violations.append({
                            'file': str(file_path),
                            'line': i,
                            'content': line.strip(),
                            'scaler_class': scaler_class,
                            'variable': match.group(1),
                            'severity': 'ERROR'
                        })
                        
        return violations
    
    def _is_inside_pipeline(self, lines: List[str], line_index: int) -> bool:
        """Check if the scaler instantiation is inside a Pipeline."""
        # Look backwards for Pipeline context
        for i in range(max(0, line_index - 10), line_index):
            line = lines[i].strip()
            
            # Check for Pipeline instantiation
            for pipeline_class in self.PIPELINE_CLASSES:
                if f'{pipeline_class}(' in line:
                    return True
                    
            # Check for Pipeline steps
            if 'Pipeline([' in line or 'steps=' in line:
                return True
                
        return False
    
    def scan_directory(self, directory: Path) -> List[Dict]:
        """Scan all Python files in a directory recursively."""
        all_violations = []
        
        for py_file in directory.rglob("*.py"):
            # Skip __pycache__ and .git directories
            if '__pycache__' in str(py_file) or '.git' in str(py_file):
                continue
                
            violations = self.scan_file(py_file)
            all_violations.extend(violations)
            
        return all_violations
    
    def generate_report(self, violations: List[Dict]) -> str:
        """Generate a detailed report of violations."""
        if not violations:
            return "SUCCESS: No scaler leakage violations found!"
            
        report = []
        report.append("SCALER LEAKAGE VIOLATIONS DETECTED")
        report.append("=" * 50)
        report.append("")
        
        # Group by file
        by_file = {}
        for violation in violations:
            file_path = violation['file']
            if file_path not in by_file:
                by_file[file_path] = []
            by_file[file_path].append(violation)
            
        for file_path, file_violations in by_file.items():
            report.append(f"FILE: {file_path}")
            report.append("-" * len(file_path))
            
            for violation in file_violations:
                report.append(f"  Line {violation['line']}: {violation['content']}")
                report.append(f"  WARNING: {violation['scaler_class']} instantiated outside Pipeline")
                report.append(f"  FIX: Wrap in Pipeline([('scaler', {violation['scaler_class']}())])")
                report.append("")
                
        report.append("SUMMARY:")
        report.append(f"  Total violations: {len(violations)}")
        report.append(f"  Files affected: {len(by_file)}")
        report.append("")
        report.append("RECOMMENDED FIXES:")
        report.append("  1. Wrap all scalers in sklearn.pipeline.Pipeline")
        report.append("  2. Use fit_transform() and transform() within CV loops")
        report.append("  3. Never fit scalers on full dataset before CV")
        
        return "\n".join(report)
    
    def run(self, target_path: str = None) -> int:
        """Run the linter and return exit code."""
        if target_path:
            target = Path(target_path)
        else:
            target = self.root_path
            
        if not target.exists():
            print(f"Error: Path {target} does not exist")
            return 1
            
        print(f"Scanning for scaler leakage in: {target}")
        print("")
        
        if target.is_file():
            violations = self.scan_file(target)
        else:
            violations = self.scan_directory(target)
            
        report = self.generate_report(violations)
        print(report)
        
        # Return non-zero exit code if violations found
        return 1 if violations else 0


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description="Detect scaler instantiation outside of Pipeline",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python scripts/scaler_leakage_linter.py                    # Scan entire repo
  python scripts/scaler_leakage_linter.py core_functionality/ # Scan specific directory
  python scripts/scaler_leakage_linter.py models/risk_veto.py # Scan specific file
        """
    )
    
    parser.add_argument(
        'path',
        nargs='?',
        default='.',
        help='Path to scan (file or directory, defaults to current directory)'
    )
    
    args = parser.parse_args()
    
    linter = ScalerLeakageLinter()
    exit_code = linter.run(args.path)
    
    sys.exit(exit_code)


if __name__ == "__main__":
    main()
