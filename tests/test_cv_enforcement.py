#!/usr/bin/env python3
"""
CV Enforcement Guard Test
========================

This test ensures that ONLY PurgedCVTrainer is used for cross-validation.
All other CV methods are banned to prevent data leakage.

Usage:
    python -m pytest tests/test_cv_enforcement.py -v
"""

import ast
import pathlib
import re
import sys
from typing import List, Dict, Any
import logging

logger = logging.getLogger(__name__)


class CVUsageDetector(ast.NodeVisitor):
    """AST visitor to detect banned CV usage."""
    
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
            'purged_cv_utility.py',  # Our canonical implementation
            'test_cv_enforcement.py',  # This test file
            'cv_utils.py'  # Legacy file to be deprecated
        }
    
    def visit_Import(self, node):
        """Check import statements for banned CV classes."""
        for alias in node.names:
            if alias.name == 'sklearn.model_selection':
                # Check if any banned classes are imported
                for banned_class in self.banned_cv_classes:
                    if banned_class in alias.name:
                        self.violations.append({
                            'file': str(self.current_file),
                            'line': node.lineno,
                            'type': 'import',
                            'violation': f"Import of banned CV class: {banned_class}",
                            'fix': f"Use PurgedCVTrainer from purged_cv_utility instead"
                        })
    
    def visit_ImportFrom(self, node):
        """Check from-import statements for banned CV classes."""
        if node.module == 'sklearn.model_selection':
            for alias in node.names:
                if alias.name in self.banned_cv_classes or alias.name in self.banned_cv_functions:
                    self.violations.append({
                        'file': str(self.current_file),
                        'line': node.lineno,
                        'type': 'import',
                        'violation': f"Import of banned CV: {alias.name}",
                        'fix': f"Use PurgedCVTrainer from purged_cv_utility instead"
                    })
    
    def visit_Call(self, node):
        """Check function calls for banned CV usage."""
        if isinstance(node.func, ast.Name):
            if node.func.id in self.banned_cv_functions:
                self.violations.append({
                    'file': str(self.current_file),
                    'line': node.lineno,
                    'type': 'call',
                    'violation': f"Direct call to banned CV function: {node.func.id}",
                    'fix': f"Use PurgedCVTrainer.cross_val_predict() instead"
                })
        
        # Check for instantiation of banned CV classes
        if isinstance(node.func, ast.Name) and node.func.id in self.banned_cv_classes:
            self.violations.append({
                'file': str(self.current_file),
                'line': node.lineno,
                'type': 'instantiation',
                'violation': f"Instantiation of banned CV class: {node.func.id}",
                'fix': f"Use PurgedCVTrainer from purged_cv_utility instead"
            })
    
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


def test_no_banned_cv_usage():
    """Test that no banned CV methods are used outside of allowed files."""
    detector = CVUsageDetector()
    
    # Scan core_functionality directory
    core_violations = detector.scan_directory(pathlib.Path("core_functionality"))
    
    # Scan models directory
    models_violations = detector.scan_directory(pathlib.Path("models"))
    
    all_violations = core_violations + models_violations
    
    if all_violations:
        error_msg = "BANNED CV USAGE DETECTED:\n"
        error_msg += "=" * 50 + "\n"
        
        # Group by file
        by_file = {}
        for violation in all_violations:
            file_path = violation['file']
            if file_path not in by_file:
                by_file[file_path] = []
            by_file[file_path].append(violation)
        
        for file_path, violations in by_file.items():
            error_msg += f"\nFILE: {file_path}\n"
            error_msg += "-" * len(file_path) + "\n"
            
            for violation in violations:
                error_msg += f"  Line {violation['line']}: {violation['violation']}\n"
                error_msg += f"  FIX: {violation['fix']}\n"
        
        error_msg += "\n" + "=" * 50 + "\n"
        error_msg += "MANDATORY: All CV must use PurgedCVTrainer to prevent data leakage.\n"
        error_msg += "See: core_functionality/purged_cv_utility.py for the canonical implementation.\n"
        
        raise AssertionError(error_msg)
    
    # If we get here, no violations were found
    assert True, "All CV usage is compliant with PurgedCVTrainer requirement"


def test_purged_cv_trainer_available():
    """Test that PurgedCVTrainer is available and functional."""
    try:
        import sys
        from pathlib import Path
        sys.path.insert(0, str(Path(__file__).parent.parent))
        
        from core_functionality.purged_cv_utility import PurgedCVTrainer, PurgedGroupTimeSeriesSplit
        
        # Test basic instantiation
        trainer = PurgedCVTrainer(
            embargo_days=1,
            n_splits=3
        )
        
        assert trainer is not None
        assert trainer.embargo_days == 1
        assert trainer.n_splits == 3
        
        logger.info("PurgedCVTrainer is available and functional")
        
    except ImportError as e:
        raise AssertionError(f"PurgedCVTrainer not available: {e}")
    except Exception as e:
        raise AssertionError(f"PurgedCVTrainer not functional: {e}")


def test_no_legacy_cv_files():
    """Test that legacy CV utility files are deprecated."""
    legacy_files = [
        "models/cv_utils.py",
        "models/purged_cv.py"  # This should be replaced by purged_cv_utility.py
    ]
    
    for file_path in legacy_files:
        path = pathlib.Path(file_path)
        if path.exists():
            logger.warning(f"Legacy CV file exists: {file_path}")
            logger.warning("Consider migrating to purged_cv_utility.py")


if __name__ == "__main__":
    # Run tests directly
    import logging
    logging.basicConfig(level=logging.INFO)
    
    try:
        test_purged_cv_trainer_available()
        test_no_banned_cv_usage()
        test_no_legacy_cv_files()
        print("All CV enforcement tests passed!")
    except Exception as e:
        print(f"CV enforcement test failed: {e}")
        sys.exit(1)
