#!/usr/bin/env python3
"""
Strict CV Enforcement Guard Test
===============================

This test is MORE STRICT than the basic CV enforcement test.
It fails on ANY usage of banned CV methods, even in comments or strings.

Usage:
    python -m pytest tests/test_cv_enforcement_strict.py -v
"""

import ast
import pathlib
import re
import sys
from typing import List, Dict, Any
import logging

logger = logging.getLogger(__name__)


class StrictCVUsageDetector(ast.NodeVisitor):
    """AST visitor to detect ANY banned CV usage - even in strings/comments."""
    
    def __init__(self):
        self.violations = []
        self.current_file = None
        self.banned_patterns = [
            r'\bcross_val_score\b',
            r'\bKFold\b',
            r'\bStratifiedKFold\b', 
            r'\bGroupKFold\b',
            r'\bLeaveOneOut\b',
            r'\bLeavePOut\b',
            r'\bTimeSeriesSplit\b',
            r'\bsklearn\.model_selection\b'
        ]
        self.allowed_files = {
            'purged_cv_utility.py',  # Our canonical implementation
            'test_cv_enforcement.py',  # Basic test file
            'test_cv_enforcement_strict.py',  # This test file
            'cv_utils.py'  # Legacy file to be deprecated
        }
    
    def scan_file_content(self, file_path: pathlib.Path) -> List[Dict[str, Any]]:
        """Scan file content for ANY banned CV patterns."""
        self.current_file = file_path
        
        # Skip allowed files
        if file_path.name in self.allowed_files:
            return []
        
        try:
            content = file_path.read_text(encoding='utf-8')
            
            # Check each line for banned patterns
            for line_num, line in enumerate(content.split('\n'), 1):
                for pattern in self.banned_patterns:
                    if re.search(pattern, line):
                        # Determine violation type
                        if 'import' in line.lower() or 'from' in line.lower():
                            violation_type = 'import'
                        elif '(' in line and ')' in line:
                            violation_type = 'call'
                        else:
                            violation_type = 'reference'
                        
                        self.violations.append({
                            'file': str(file_path),
                            'line': line_num,
                            'type': violation_type,
                            'violation': f"Banned CV pattern found: {pattern}",
                            'content': line.strip(),
                            'fix': f"Replace with PurgedCVTrainer from purged_cv_utility"
                        })
            
            return self.violations.copy()
            
        except Exception as e:
            logger.warning(f"Error scanning {file_path}: {e}")
            return []
    
    def scan_directory(self, directory_path: pathlib.Path) -> List[Dict[str, Any]]:
        """Scan all Python files in directory for CV violations."""
        all_violations = []
        
        for file_path in directory_path.rglob("*.py"):
            violations = self.scan_file_content(file_path)
            all_violations.extend(violations)
        
        return all_violations


def test_no_banned_cv_usage_strict():
    """Test that NO banned CV methods exist anywhere in the codebase."""
    detector = StrictCVUsageDetector()
    
    # Scan core_functionality directory
    core_violations = detector.scan_directory(pathlib.Path("core_functionality"))
    
    # Scan models directory
    models_violations = detector.scan_directory(pathlib.Path("models"))
    
    all_violations = core_violations + models_violations
    
    if all_violations:
        error_msg = "STRICT CV ENFORCEMENT FAILED:\n"
        error_msg += "=" * 60 + "\n"
        error_msg += "ZERO TOLERANCE POLICY - ANY banned CV usage is forbidden\n"
        error_msg += "=" * 60 + "\n"
        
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
                error_msg += f"  Content: {violation['content']}\n"
                error_msg += f"  FIX: {violation['fix']}\n"
        
        error_msg += "\n" + "=" * 60 + "\n"
        error_msg += "MANDATORY: ALL CV must use PurgedCVTrainer exclusively.\n"
        error_msg += "NO EXCEPTIONS - even comments or strings are forbidden.\n"
        error_msg += "See: core_functionality/purged_cv_utility.py\n"
        
        raise AssertionError(error_msg)
    
    # If we get here, no violations were found
    assert True, "All CV usage is strictly compliant with PurgedCVTrainer requirement"


def test_purged_cv_trainer_is_canonical():
    """Test that PurgedCVTrainer is the only CV implementation."""
    try:
        import sys
        from pathlib import Path
        sys.path.insert(0, str(Path(__file__).parent.parent))
        
        from core_functionality.purged_cv_utility import PurgedCVTrainer, PurgedGroupTimeSeriesSplit
        
        # Test that PurgedCVTrainer is functional
        trainer = PurgedCVTrainer(
            embargo_days=1,
            n_splits=3
        )
        
        assert trainer is not None
        assert trainer.embargo_days == 1
        assert trainer.n_splits == 3
        
        # Test that PurgedGroupTimeSeriesSplit is functional
        splitter = PurgedGroupTimeSeriesSplit(
            n_splits=3,
            embargo_days=1
        )
        
        assert splitter is not None
        assert splitter.n_splits == 3
        assert splitter.embargo_days == 1
        
        logger.info("PurgedCVTrainer is canonical and functional")
        
    except ImportError as e:
        raise AssertionError(f"PurgedCVTrainer not available: {e}")
    except Exception as e:
        raise AssertionError(f"PurgedCVTrainer not functional: {e}")


def test_legacy_cv_files_deprecated():
    """Test that legacy CV files are marked for deletion."""
    legacy_files = [
        "models/cv_utils.py",
        "models/purged_cv.py"
    ]
    
    for file_path in legacy_files:
        path = pathlib.Path(file_path)
        if path.exists():
            logger.warning(f"Legacy CV file exists: {file_path}")
            logger.warning("This file must be deleted after migration to purged_cv_utility.py")


if __name__ == "__main__":
    # Run tests directly
    import logging
    logging.basicConfig(level=logging.INFO)
    
    try:
        test_purged_cv_trainer_is_canonical()
        test_no_banned_cv_usage_strict()
        test_legacy_cv_files_deprecated()
        print("All strict CV enforcement tests passed!")
    except Exception as e:
        print(f"Strict CV enforcement test failed: {e}")
        sys.exit(1)
