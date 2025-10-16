#!/usr/bin/env python3
"""
Auto-fixer for Scaler Leakage
=============================

AST-based transformer to automatically fix scaler leakage violations.
This tool identifies and fixes direct scaler usage outside of Pipeline.

Usage:
    python tools/auto_fix_scalers.py [path]
    
Examples:
    python tools/auto_fix_scalers.py core_functionality/
    python tools/auto_fix_scalers.py models/
"""

import ast
import pathlib
import sys
import re
from typing import List, Tuple, Optional


class WrapScalerInPipeline(ast.NodeTransformer):
    """AST transformer to wrap scalers in Pipeline."""
    
    def __init__(self, source_code: str):
        self.source_code = source_code
        self.lines = source_code.split('\n')
        self.modifications = []
        
    def visit_Assign(self, node):
        """Visit assignment nodes to detect scaler instantiation."""
        # Get the source line
        if hasattr(node, 'lineno') and node.lineno <= len(self.lines):
            line = self.lines[node.lineno - 1]
            
            # Check for scaler instantiation patterns
            scaler_patterns = [
                r'(\w+)\s*=\s*(StandardScaler|MinMaxScaler|RobustScaler|MaxAbsScaler)\s*\(',
                r'self\.(\w+)\s*=\s*(StandardScaler|MinMaxScaler|RobustScaler|MaxAbsScaler)\s*\('
            ]
            
            for pattern in scaler_patterns:
                match = re.search(pattern, line)
                if match:
                    var_name = match.group(1)
                    scaler_class = match.group(2)
                    
                    # Check if already in Pipeline
                    if 'Pipeline' not in line and 'pipeline' not in line.lower():
                        self.modifications.append({
                            'line_num': node.lineno,
                            'line': line,
                            'var_name': var_name,
                            'scaler_class': scaler_class,
                            'node': node
                        })
        
        return node


def fix_file(file_path: pathlib.Path) -> Tuple[bool, List[str]]:
    """
    Fix scaler leakage in a single file.
    
    Returns:
        Tuple of (was_modified, warnings)
    """
    try:
        source_code = file_path.read_text(encoding='utf-8')
    except Exception as e:
        return False, [f"Could not read {file_path}: {e}"]
    
    # Parse AST
    try:
        tree = ast.parse(source_code)
    except SyntaxError as e:
        return False, [f"Syntax error in {file_path}: {e}"]
    
    # Transform AST
    transformer = WrapScalerInPipeline(source_code)
    transformer.visit(tree)
    
    if not transformer.modifications:
        return False, []
    
    warnings = []
    modified_lines = []
    
    # Process modifications
    for mod in transformer.modifications:
        line_num = mod['line_num']
        line = mod['line']
        var_name = mod['var_name']
        scaler_class = mod['scaler_class']
        
        # Create Pipeline replacement
        if line.strip().startswith('self.'):
            # Instance variable
            new_line = f"        self.{var_name}_pipeline = Pipeline([('scaler', {scaler_class}())])"
        else:
            # Local variable
            new_line = f"        {var_name}_pipeline = Pipeline([('scaler', {scaler_class}())])"
        
        modified_lines.append((line_num, line, new_line))
        
        warnings.append(f"Line {line_num}: {line.strip()}")
    
    # Apply modifications (reverse order to maintain line numbers)
    lines = source_code.split('\n')
    for line_num, old_line, new_line in reversed(modified_lines):
        lines[line_num - 1] = new_line
    
    # Write back if modifications were made
    if modified_lines:
        try:
            file_path.write_text('\n'.join(lines), encoding='utf-8')
            return True, warnings
        except Exception as e:
            return False, [f"Could not write {file_path}: {e}"]
    
    return False, warnings


def scan_directory(directory: pathlib.Path) -> Tuple[List[str], List[str]]:
    """
    Scan directory for scaler violations.
    
    Returns:
        Tuple of (fixed_files, error_files)
    """
    fixed_files = []
    error_files = []
    
    for py_file in directory.rglob("*.py"):
        # Skip __pycache__ and .git directories
        if '__pycache__' in str(py_file) or '.git' in str(py_file):
            continue
            
        was_modified, warnings = fix_file(py_file)
        
        if warnings:
            if was_modified:
                fixed_files.append(str(py_file))
                print(f"FIXED: {py_file}")
                for warning in warnings:
                    print(f"  {warning}")
            else:
                error_files.append(str(py_file))
                print(f"ERROR: {py_file}")
                for warning in warnings:
                    print(f"  {warning}")
    
    return fixed_files, error_files


def main():
    """Main entry point."""
    if len(sys.argv) > 1:
        target_path = pathlib.Path(sys.argv[1])
    else:
        target_path = pathlib.Path(".")
    
    if not target_path.exists():
        print(f"Error: Path {target_path} does not exist")
        sys.exit(1)
    
    print(f"Auto-fixing scaler leakage in: {target_path}")
    print("")
    
    if target_path.is_file():
        was_modified, warnings = fix_file(target_path)
        if warnings:
            if was_modified:
                print(f"FIXED: {target_path}")
            else:
                print(f"ERROR: {target_path}")
            for warning in warnings:
                print(f"  {warning}")
        else:
            print(f"OK: {target_path}")
    else:
        fixed_files, error_files = scan_directory(target_path)
        
        print("")
        print("SUMMARY:")
        print(f"  Files fixed: {len(fixed_files)}")
        print(f"  Files with errors: {len(error_files)}")
        
        if error_files:
            print("")
            print("ERRORS:")
            for error_file in error_files:
                print(f"  {error_file}")
        
        # Exit with error code if any files had issues
        sys.exit(1 if error_files else 0)


if __name__ == "__main__":
    main()
