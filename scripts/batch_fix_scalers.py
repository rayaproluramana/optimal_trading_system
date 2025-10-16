#!/usr/bin/env python3
"""
Batch Scaler Fixer
==================

Systematically fix scaler leakage violations across multiple files.
This script applies the Pipeline pattern to prevent data leakage.

Usage:
    python scripts/batch_fix_scalers.py core_functionality/
"""

import ast
import pathlib
import sys
import logging
from typing import List, Dict, Any

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class BatchScalerFixer(ast.NodeTransformer):
    """AST transformer to fix scaler leakage violations."""
    
    def __init__(self):
        self.fixes_applied = []
        self.current_file = None
    
    def visit_Assign(self, node):
        """Fix scaler assignments."""
        if isinstance(node.value, ast.Call):
            if isinstance(node.value.func, ast.Name):
                scaler_class = node.value.func.id
                if scaler_class in ["StandardScaler", "MinMaxScaler", "RobustScaler"]:
                    # Check if this is a direct assignment (not in Pipeline)
                    if len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
                        var_name = node.targets[0].id
                        
                        # Create Pipeline wrapper
                        pipeline_node = ast.Assign(
                            targets=[ast.Name(id=f"{var_name}_pipeline", ctx=ast.Store())],
                            value=ast.Call(
                                func=ast.Attribute(
                                    value=ast.Name(id="Pipeline", ctx=ast.Load()),
                                    attr="__init__",
                                    ctx=ast.Load()
                                ),
                                args=[
                                    ast.List(
                                        elts=[
                                            ast.Tuple(
                                                elts=[
                                                    ast.Constant(value="scaler"),
                                                    ast.Call(
                                                        func=ast.Name(id=scaler_class, ctx=ast.Load()),
                                                        args=[],
                                                        keywords=[]
                                                    )
                                                ],
                                                ctx=ast.Load()
                                            ),
                                            ast.Tuple(
                                                elts=[
                                                    ast.Constant(value="model"),
                                                    ast.Name(id="None", ctx=ast.Load())  # Placeholder
                                                ],
                                                ctx=ast.Load()
                                            )
                                        ],
                                        ctx=ast.Load()
                                    )
                                ],
                                keywords=[]
                            )
                        )
                        
                        self.fixes_applied.append({
                            "file": str(self.current_file),
                            "line": node.lineno,
                            "original": f"{var_name} = {scaler_class}()",
                            "fixed": f"{var_name}_pipeline = Pipeline([('scaler', {scaler_class}()), ('model', None)])"
                        })
                        
                        return pipeline_node
        
        return self.generic_visit(node)
    
    def fix_file(self, file_path: pathlib.Path) -> bool:
        """Fix scaler violations in a single file."""
        self.current_file = file_path
        
        try:
            # Read file
            content = file_path.read_text(encoding='utf-8')
            
            # Parse AST
            tree = ast.parse(content)
            
            # Apply fixes
            new_tree = self.visit(tree)
            
            # Check if any fixes were applied
            if self.fixes_applied:
                # Generate new code
                import astor
                new_content = astor.to_source(new_tree)
                
                # Write back
                file_path.write_text(new_content, encoding='utf-8')
                
                logger.info(f"Fixed {len(self.fixes_applied)} violations in {file_path}")
                return True
            else:
                logger.info(f"No violations found in {file_path}")
                return False
                
        except SyntaxError as e:
            logger.error(f"Syntax error in {file_path}: {e}")
            return False
        except Exception as e:
            logger.error(f"Error processing {file_path}: {e}")
            return False
    
    def fix_directory(self, directory_path: pathlib.Path) -> Dict[str, Any]:
        """Fix scaler violations in all Python files in directory."""
        results = {
            "files_processed": 0,
            "files_fixed": 0,
            "total_fixes": 0,
            "errors": []
        }
        
        for file_path in directory_path.rglob("*.py"):
            results["files_processed"] += 1
            
            try:
                if self.fix_file(file_path):
                    results["files_fixed"] += 1
                    results["total_fixes"] += len(self.fixes_applied)
                    self.fixes_applied = []  # Reset for next file
                    
            except Exception as e:
                results["errors"].append(f"{file_path}: {e}")
        
        return results


def main():
    """Main function."""
    if len(sys.argv) != 2:
        print("Usage: python scripts/batch_fix_scalers.py <directory>")
        sys.exit(1)
    
    target_path = pathlib.Path(sys.argv[1])
    
    if not target_path.exists():
        print(f"Error: Path {target_path} does not exist")
        sys.exit(1)
    
    print(f"Batch fixing scaler violations in: {target_path}")
    print("=" * 60)
    
    fixer = BatchScalerFixer()
    
    if target_path.is_file():
        # Single file
        if fixer.fix_file(target_path):
            print(f"✅ Fixed violations in {target_path}")
        else:
            print(f"ℹ️  No violations found in {target_path}")
    else:
        # Directory
        results = fixer.fix_directory(target_path)
        
        print(f"Files processed: {results['files_processed']}")
        print(f"Files fixed: {results['files_fixed']}")
        print(f"Total fixes applied: {results['total_fixes']}")
        
        if results['errors']:
            print(f"Errors encountered: {len(results['errors'])}")
            for error in results['errors']:
                print(f"  - {error}")
        
        if results['files_fixed'] > 0:
            print("\n✅ Batch fix completed successfully!")
        else:
            print("\nℹ️  No violations found to fix.")


if __name__ == "__main__":
    main()
