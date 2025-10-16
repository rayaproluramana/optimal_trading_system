#!/usr/bin/env python3
"""
Auto-Refactor Cross-Validation Tool
==================================

Detects banned CV usage and generates exact replacement code.

Usage:
    python tools/auto_refactor_crossval.py
"""

import ast
import pathlib
import re
import sys
from typing import List, Dict, Any, Tuple
import logging

logger = logging.getLogger(__name__)


class CVRefactorDetector(ast.NodeVisitor):
    """Detects CV usage and generates replacement code."""
    
    def __init__(self):
        self.violations = []
        self.current_file = None
        self.banned_cv_classes = {
            'TimeSeriesSplit', 'KFold', 'StratifiedKFold', 
            'GroupKFold', 'LeaveOneOut', 'LeavePOut'
        }
        self.banned_cv_functions = {
            'cross_val_score', 'cross_validate', 'validation_curve'
        }
        self.allowed_files = {
            'purged_cv_utility.py',
            'test_cv_enforcement.py',
            'test_cv_enforcement_strict.py',
            'cv_utils.py'  # Will be deleted
        }
    
    def visit_ImportFrom(self, node):
        """Check from-import statements."""
        if node.module == 'sklearn.model_selection':
            for alias in node.names:
                if alias.name in self.banned_cv_classes or alias.name in self.banned_cv_functions:
                    self.violations.append({
                        'file': str(self.current_file),
                        'line': node.lineno,
                        'type': 'import',
                        'violation': f"Import of banned CV: {alias.name}",
                        'replacement': self._generate_import_replacement(alias.name)
                    })
    
    def visit_Call(self, node):
        """Check function calls for banned CV usage."""
        if isinstance(node.func, ast.Name):
            if node.func.id in self.banned_cv_functions:
                self.violations.append({
                    'file': str(self.current_file),
                    'line': node.lineno,
                    'type': 'call',
                    'violation': f"Call to banned CV function: {node.func.id}",
                    'replacement': self._generate_call_replacement(node)
                })
        
        # Check for instantiation of banned CV classes
        if isinstance(node.func, ast.Name) and node.func.id in self.banned_cv_classes:
            self.violations.append({
                'file': str(self.current_file),
                'line': node.lineno,
                'type': 'instantiation',
                'violation': f"Instantiation of banned CV class: {node.func.id}",
                'replacement': self._generate_instantiation_replacement(node)
            })
    
    def _generate_import_replacement(self, banned_name: str) -> str:
        """Generate replacement for banned imports."""
        return f"# REMOVE: from sklearn.model_selection import {banned_name}\n" + \
               f"# REPLACE WITH: from core_functionality.purged_cv_utility import PurgedCVTrainer"
    
    def _generate_call_replacement(self, node: ast.Call) -> str:
        """Generate replacement for banned function calls."""
        if node.func.id == 'cross_val_score':
            return self._generate_cross_val_score_replacement(node)
        return f"# REPLACE {node.func.id} with PurgedCVTrainer.cross_val_predict()"
    
    def _generate_instantiation_replacement(self, node: ast.Call) -> str:
        """Generate replacement for banned class instantiation."""
        return f"# REMOVE: {node.func.id}(...)\n" + \
               f"# REPLACE WITH: PurgedCVTrainer(embargo_days=1, n_splits=5)"
    
    def _generate_cross_val_score_replacement(self, node: ast.Call) -> str:
        """Generate specific replacement for cross_val_score."""
        template = """
# REPLACE THIS:
# cv_scores = cross_val_score(model, X, y, cv=5, scoring='r2')

# WITH THIS:
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from core_functionality.purged_cv_utility import PurgedCVTrainer

# Create pipeline with scaler and model
pipe = make_pipeline(StandardScaler(with_mean=False), model)

# Use PurgedCVTrainer for OOF predictions
trainer = PurgedCVTrainer(embargo_days=1, n_splits=5)
oof_predictions, models = trainer.cross_val_predict(X, y, dates, pipe)

# Compute the same metric on OOF predictions
from sklearn.metrics import r2_score
cv_score = r2_score(y, oof_predictions)
"""
        return template
    
    def scan_file(self, file_path: pathlib.Path) -> List[Dict[str, Any]]:
        """Scan a single file for CV violations."""
        self.current_file = file_path
        
        # Skip allowed files
        if file_path.name in self.allowed_files:
            return []
        
        try:
            content = file_path.read_text(encoding='utf-8')
            tree = ast.parse(content)
            self.visit(tree)
            return self.violations.copy()
        except SyntaxError as e:
            logger.warning(f"Syntax error in {file_path}: {e}")
            return []
        except Exception as e:
            logger.warning(f"Error scanning {file_path}: {e}")
            return []
    
    def scan_directory(self, directory_path: pathlib.Path) -> List[Dict[str, Any]]:
        """Scan all Python files in directory for CV violations."""
        all_violations = []
        
        for file_path in directory_path.rglob("*.py"):
            violations = self.scan_file(file_path)
            all_violations.extend(violations)
        
        return all_violations


def generate_refactor_report(violations: List[Dict[str, Any]]) -> str:
    """Generate a detailed refactor report."""
    if not violations:
        return "SUCCESS: No CV violations found!"
    
    report = []
    report.append("CV REFACTOR REPORT")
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
            report.append(f"  Line {violation['line']}: {violation['violation']}")
            report.append(f"  REPLACEMENT:")
            for line in violation['replacement'].split('\n'):
                report.append(f"    {line}")
            report.append("")
    
    report.append("SUMMARY:")
    report.append(f"  Total violations: {len(violations)}")
    report.append(f"  Files affected: {len(by_file)}")
    report.append("")
    report.append("REFACTOR STEPS:")
    report.append("  1. Replace imports with PurgedCVTrainer")
    report.append("  2. Wrap models in Pipeline with StandardScaler")
    report.append("  3. Use PurgedCVTrainer.cross_val_predict() for OOF predictions")
    report.append("  4. Compute metrics on OOF predictions")
    report.append("  5. Delete models/cv_utils.py after migration")
    
    return "\n".join(report)


def main():
    """Main function."""
    print("CV Auto-Refactor Tool")
    print("=" * 30)
    print("")
    
    detector = CVRefactorDetector()
    
    # Scan core_functionality directory
    print("Scanning core_functionality...")
    core_violations = detector.scan_directory(pathlib.Path("core_functionality"))
    
    # Scan models directory
    print("Scanning models...")
    models_violations = detector.scan_directory(pathlib.Path("models"))
    
    all_violations = core_violations + models_violations
    
    # Generate report
    report = generate_refactor_report(all_violations)
    print(report)
    
    if all_violations:
        print("\n" + "=" * 50)
        print("NEXT STEPS:")
        print("1. Use the replacements above to refactor each file")
        print("2. Run: pytest tests/test_cv_enforcement_strict.py")
        print("3. Repeat until all tests pass")
        return 1
    else:
        print("\nAll CV usage is compliant!")
        return 0


if __name__ == "__main__":
    sys.exit(main())
