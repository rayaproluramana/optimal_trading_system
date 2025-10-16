#!/usr/bin/env python3
"""
Cleanup Redundant Files Script
Removes old redundant files after validation period for unified modules.
"""

import os
import sys
import shutil
from pathlib import Path
import logging
from datetime import datetime

# Setup logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class RedundantFileCleaner:
    """Clean up redundant files after unified modules validation."""
    
    def __init__(self, dry_run=True):
        self.project_root = Path(__file__).parent.parent
        self.dry_run = dry_run
        self.backup_dir = self.project_root / "backup_before_consolidation"
        
        # Files that have been replaced by unified modules
        self.redundant_files = [
            # Original files replaced by unified modules
            "src/feature_builder.py",
            "src/strict_feature_builder.py", 
            "src/technical_indicators.py",
            "src/sandbox_ensemble_predictor.py",
            "predictors/ensemble_predictor.py",
            "attribution/rolling_feature_importance.py",
            "monitoring/rolling_feature_importance.py",
            "features/monthly_feature_builder.py",
            
            # Training files (if they exist)
            "unified_trainer.py",
            "unified_trainer_fixed.py",
            "training/unified_trainer.py",
            "src/training_pipeline.py",
            
            # Test files for old modules
            "tests/test_enhanced_ensemble.py",
            "tests/test_sandbox_ensemble.py",
        ]
        
        # Directories that might be redundant
        self.redundant_dirs = [
            # Keep these for now - they might contain other useful files
            # "features/",
            # "monitoring/",
        ]
    
    def check_file_exists(self, file_path):
        """Check if a file exists and is accessible."""
        full_path = self.project_root / file_path
        return full_path.exists() and full_path.is_file()
    
    def backup_file(self, file_path):
        """Create a backup of a file before deletion."""
        source_path = self.project_root / file_path
        backup_path = self.backup_dir / file_path
        
        if not self.dry_run:
            # Create backup directory structure
            backup_path.parent.mkdir(parents=True, exist_ok=True)
            
            # Copy file to backup
            shutil.copy2(source_path, backup_path)
            logger.info(f"📦 Backed up: {file_path} -> {backup_path}")
        else:
            logger.info(f"📦 Would backup: {file_path} -> {backup_path}")
    
    def remove_file(self, file_path):
        """Remove a file (with backup)."""
        full_path = self.project_root / file_path
        
        if not full_path.exists():
            logger.warning(f"⚠️  File not found: {file_path}")
            return False
        
        # Create backup first
        self.backup_file(file_path)
        
        if not self.dry_run:
            full_path.unlink()
            logger.info(f"🗑️  Removed: {file_path}")
        else:
            logger.info(f"🗑️  Would remove: {file_path}")
        
        return True
    
    def check_dependencies(self, file_path):
        """Check if a file is still referenced by other files."""
        full_path = self.project_root / file_path
        if not full_path.exists():
            return []
        
        # Read file content
        try:
            with open(full_path, 'r', encoding='utf-8') as f:
                content = f.read()
        except Exception as e:
            logger.error(f"❌ Error reading {file_path}: {e}")
            return []
        
        # Find files that import this module
        dependencies = []
        module_name = file_path.replace('/', '.').replace('.py', '')
        
        # Search for imports in Python files
        for py_file in self.project_root.rglob("*.py"):
            if py_file == full_path:
                continue
                
            try:
                with open(py_file, 'r', encoding='utf-8') as f:
                    file_content = f.read()
                
                # Check for various import patterns
                import_patterns = [
                    f"from {module_name}",
                    f"import {module_name}",
                    f"'{module_name}'",
                    f'"{module_name}"',
                ]
                
                for pattern in import_patterns:
                    if pattern in file_content:
                        rel_path = py_file.relative_to(self.project_root)
                        dependencies.append(str(rel_path))
                        break
                        
            except Exception as e:
                logger.warning(f"⚠️  Error checking {py_file}: {e}")
        
        return dependencies
    
    def analyze_redundant_files(self):
        """Analyze which files can be safely removed."""
        logger.info("🔍 Analyzing redundant files...")
        
        analysis = {
            "safe_to_remove": [],
            "has_dependencies": [],
            "not_found": [],
            "errors": []
        }
        
        for file_path in self.redundant_files:
            if not self.check_file_exists(file_path):
                analysis["not_found"].append(file_path)
                continue
            
            # Check for dependencies
            dependencies = self.check_dependencies(file_path)
            
            if dependencies:
                analysis["has_dependencies"].append({
                    "file": file_path,
                    "dependencies": dependencies
                })
                logger.warning(f"⚠️  {file_path} has dependencies: {dependencies}")
            else:
                analysis["safe_to_remove"].append(file_path)
                logger.info(f"✅ {file_path} is safe to remove")
        
        return analysis
    
    def generate_cleanup_plan(self, analysis):
        """Generate a cleanup plan based on analysis."""
        logger.info("📋 Generating cleanup plan...")
        
        plan = {
            "timestamp": datetime.utcnow().isoformat(),
            "dry_run": self.dry_run,
            "summary": {
                "total_files": len(self.redundant_files),
                "safe_to_remove": len(analysis["safe_to_remove"]),
                "has_dependencies": len(analysis["has_dependencies"]),
                "not_found": len(analysis["not_found"])
            },
            "actions": {
                "remove": analysis["safe_to_remove"],
                "review": analysis["has_dependencies"],
                "skip": analysis["not_found"]
            }
        }
        
        return plan
    
    def execute_cleanup(self, plan):
        """Execute the cleanup plan."""
        logger.info("🚀 Executing cleanup plan...")
        
        removed_count = 0
        for file_path in plan["actions"]["remove"]:
            if self.remove_file(file_path):
                removed_count += 1
        
        logger.info(f"✅ Cleanup completed. Removed {removed_count} files.")
        
        if plan["actions"]["review"]:
            logger.warning("⚠️  Files with dependencies need manual review:")
            for item in plan["actions"]["review"]:
                logger.warning(f"  - {item['file']} (dependencies: {item['dependencies']})")
        
        return removed_count
    
    def save_cleanup_report(self, plan, removed_count):
        """Save cleanup report to file."""
        report_path = self.project_root / "artifacts" / "cleanup_report.json"
        report_path.parent.mkdir(exist_ok=True)
        
        report = {
            **plan,
            "execution": {
                "removed_count": removed_count,
                "executed_at": datetime.utcnow().isoformat()
            }
        }
        
        import json
        with open(report_path, "w") as f:
            json.dump(report, f, indent=2)
        
        logger.info(f"📄 Cleanup report saved to: {report_path}")
    
    def run_cleanup(self):
        """Run the complete cleanup process."""
        logger.info("🧹 Starting redundant files cleanup...")
        
        if self.dry_run:
            logger.info("🔍 DRY RUN MODE - No files will be actually removed")
        
        # Analyze files
        analysis = self.analyze_redundant_files()
        
        # Generate plan
        plan = self.generate_cleanup_plan(analysis)
        
        # Execute cleanup
        removed_count = self.execute_cleanup(plan)
        
        # Save report
        self.save_cleanup_report(plan, removed_count)
        
        # Print summary
        print("\n" + "="*60)
        print("REDUNDANT FILES CLEANUP SUMMARY")
        print("="*60)
        print(f"Mode: {'DRY RUN' if self.dry_run else 'LIVE'}")
        print(f"Total files analyzed: {plan['summary']['total_files']}")
        print(f"Safe to remove: {plan['summary']['safe_to_remove']}")
        print(f"Has dependencies: {plan['summary']['has_dependencies']}")
        print(f"Not found: {plan['summary']['not_found']}")
        print(f"Files removed: {removed_count}")
        print("="*60)
        
        return plan

def main():
    """Main entry point."""
    import argparse
    
    parser = argparse.ArgumentParser(description="Clean up redundant files after unified modules validation")
    parser.add_argument("--live", action="store_true", help="Actually remove files (default is dry run)")
    parser.add_argument("--force", action="store_true", help="Force removal even if dependencies exist")
    
    args = parser.parse_args()
    
    cleaner = RedundantFileCleaner(dry_run=not args.live)
    plan = cleaner.run_cleanup()
    
    if plan["summary"]["has_dependencies"] > 0 and not args.force:
        print("\n⚠️  Some files have dependencies and were not removed.")
        print("Use --force to remove them anyway, or manually review dependencies.")
        sys.exit(1)
    
    sys.exit(0)

if __name__ == "__main__":
    main()














