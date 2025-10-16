#!/usr/bin/env python3
"""
Consolidation Migration Script
=============================

This script migrates the codebase from redundant files to unified modules while
maintaining backward compatibility through import aliases.

Migration Plan:
1. Create unified modules (already done)
2. Create import aliases for backward compatibility
3. Update configuration files
4. Test functionality
5. Remove redundant files (optional)
"""

import os
import sys
import shutil
from pathlib import Path
from typing import Dict, List, Tuple
import logging

# Add project root to path
sys.path.append(str(Path(__file__).resolve().parent.parent))

logger = logging.getLogger(__name__)

# Migration mapping: old_file -> new_file
MIGRATION_MAPPING = {
    # Training system consolidation
    'unified_trainer.py': 'training/unified_training_system.py',
    'unified_trainer_fixed.py': 'training/unified_training_system.py',
    'src/training_pipeline.py': 'training/unified_training_system.py',
    
    # Feature engineering consolidation
    'src/feature_builder.py': 'src/unified_feature_engineering.py',
    'src/strict_feature_builder.py': 'src/unified_feature_engineering.py',
    'src/utils/features.py': 'src/unified_feature_engineering.py',
    
    # Technical indicators consolidation
    'src/technical_indicators.py': 'src/unified_technical_indicators.py',
    'src/screener_bridge.py': 'src/unified_technical_indicators.py',
    'src/sandbox_screener.py': 'src/unified_technical_indicators.py',
    
    # Ensemble system consolidation
    'predictors/ensemble_predictor.py': 'models/unified_ensemble_system.py',
    'models/ensemble.py': 'models/unified_ensemble_system.py',
    'models/weighted_ensemble.py': 'models/unified_ensemble_system.py',
    'src/sandbox_ensemble_predictor.py': 'models/unified_ensemble_system.py',
    
    # Feature importance consolidation
    'attribution/rolling_feature_importance.py': 'attribution/unified_feature_importance.py',
    'monitoring/rolling_feature_importance.py': 'attribution/unified_feature_importance.py',
}

# Import alias mapping: old_import -> new_import
IMPORT_ALIAS_MAPPING = {
    # Training system
    'from training.unified_training_system import': 'from training.unified_training_system import',
    'from training.unified_training_system import': 'from training.unified_training_system import',
    'from training.unified_training_system import': 'from training.unified_training_system import',
    
    # Feature engineering
    'from src.unified_feature_engineering import': 'from src.unified_feature_engineering import',
    'from src.unified_feature_engineering import': 'from src.unified_feature_engineering import',
    'from src.unified_feature_engineering import': 'from src.unified_feature_engineering import',
    
    # Technical indicators
    'from src.unified_technical_indicators import': 'from src.unified_technical_indicators import',
    'from src.unified_technical_indicators import': 'from src.unified_technical_indicators import',
    'from src.unified_technical_indicators import': 'from src.unified_technical_indicators import',
    
    # Ensemble system
    'from models.unified_ensemble_system import': 'from models.unified_ensemble_system import',
    'from models.unified_ensemble_system import': 'from models.unified_ensemble_system import',
    'from models.unified_ensemble_system import': 'from models.unified_ensemble_system import',
    'from models.unified_ensemble_system import': 'from models.unified_ensemble_system import',
    
    # Feature importance
    'from attribution.unified_feature_importance import': 'from attribution.unified_feature_importance import',
    'from attribution.unified_feature_importance import': 'from attribution.unified_feature_importance import',
}

# Class alias mapping: old_class -> new_class
CLASS_ALIAS_MAPPING = {
    # Training system
    'UnifiedTrainingSystem': 'UnifiedTrainingSystem',
    'UnifiedTrainingSystem': 'UnifiedTrainingSystem',
    
    # Feature engineering
    'UnifiedFeatureBuilder': 'UnifiedFeatureBuilder',
    'collect_feature_names': 'collect_feature_names',
    'build_feature_vector': 'build_feature_vector',
    
    # Technical indicators
    'UnifiedTechnicalIndicators': 'UnifiedUnifiedTechnicalIndicators',
    'calculate_basic_indicators': 'calculate_basic_indicators',
    
    # Ensemble system
    'UnifiedEnsembleSystem': 'UnifiedEnsembleSystem',
    'UnifiedEnsembleSystem': 'UnifiedEnsembleSystem',
    'UnifiedEnsembleSystem': 'UnifiedEnsembleSystem',
    
    # Feature importance
    'UnifiedFeatureImportance': 'UnifiedFeatureImportance',
    'UnifiedFeatureImportance': 'UnifiedFeatureImportance',
}


class ConsolidationMigrator:
    """Handles migration from redundant files to unified modules."""
    
    def __init__(self, project_root: str = "."):
        """Initialize migrator.
        
        Args:
            project_root: Root directory of the project
        """
        self.project_root = Path(project_root)
        self.backup_dir = self.project_root / "backup_before_consolidation"
        self.migration_log = []
        
        logger.info(f"Initialized ConsolidationMigrator for {self.project_root}")
    
    def create_backup(self) -> bool:
        """Create backup of original files before migration."""
        try:
            if self.backup_dir.exists():
                shutil.rmtree(self.backup_dir)
            
            self.backup_dir.mkdir(parents=True, exist_ok=True)
            
            # Backup files that will be migrated
            for old_file in MIGRATION_MAPPING.keys():
                old_path = self.project_root / old_file
                if old_path.exists():
                    backup_path = self.backup_dir / old_file
                    backup_path.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(old_path, backup_path)
                    logger.info(f"Backed up {old_file}")
            
            logger.info(f"✅ Backup created at {self.backup_dir}")
            return True
            
        except Exception as e:
            logger.error(f"❌ Backup creation failed: {e}")
            return False
    
    def create_import_aliases(self) -> bool:
        """Create import alias files for backward compatibility."""
        try:
            alias_dir = self.project_root / "aliases"
            alias_dir.mkdir(exist_ok=True)
            
            # Create alias files for each old module
            for old_file, new_file in MIGRATION_MAPPING.items():
                old_path = Path(old_file)
                alias_file = alias_dir / f"{old_path.stem}_alias.py"
                
                # Generate alias content
                alias_content = self._generate_alias_content(old_file, new_file)
                
                with open(alias_file, 'w') as f:
                    f.write(alias_content)
                
                logger.info(f"Created alias file: {alias_file}")
            
            logger.info("✅ Import aliases created")
            return True
            
        except Exception as e:
            logger.error(f"❌ Import alias creation failed: {e}")
            return False
    
    def _generate_alias_content(self, old_file: str, new_file: str) -> str:
        """Generate alias file content."""
        old_path = Path(old_file)
        new_path = Path(new_file)
        
        # Convert to module path
        new_module = str(new_path).replace('/', '.').replace('\\', '.').replace('.py', '')
        
        # Get class mappings for this file
        relevant_classes = []
        for old_class, new_class in CLASS_ALIAS_MAPPING.items():
            if old_class in old_path.stem or old_path.stem in old_class.lower():
                relevant_classes.append((old_class, new_class))
        
        # Generate alias content
        content = f'''"""
Backward compatibility alias for {old_file}
Migrated to: {new_file}
"""

# Import from new unified module
                # Import specific functions instead of wildcard
                try:
                    module = importlib.import_module(new_module)
                    # Import commonly used functions/classes
                    if hasattr(module, 'main'):
                        globals()['main'] = module.main
                    if hasattr(module, 'run'):
                        globals()['run'] = module.run
                except ImportError as e:

# Class aliases for backward compatibility
'''
        
        for old_class, new_class in relevant_classes:
            content += f"{old_class} = {new_class}\n"
        
        content += f'''
# Log migration
import logging
logger = logging.getLogger(__name__)
logger.info("Using backward compatibility alias for {old_file} -> {new_file}")
'''
        
        return content
    
    def update_imports(self) -> bool:
        """Update import statements in Python files."""
        try:
            updated_files = []
            
            # Find all Python files
            python_files = list(self.project_root.rglob("*.py"))
            
            for py_file in python_files:
                if self._should_skip_file(py_file):
                    continue
                
                try:
                    with open(py_file, 'r', encoding='utf-8') as f:
                        content = f.read()
                    
                    original_content = content
                    
                    # Update import statements
                    for old_import, new_import in IMPORT_ALIAS_MAPPING.items():
                        if old_import in content:
                            content = content.replace(old_import, new_import)
                            logger.info(f"Updated import in {py_file}: {old_import} -> {new_import}")
                    
                    # Update class references
                    for old_class, new_class in CLASS_ALIAS_MAPPING.items():
                        if old_class in content:
                            content = content.replace(old_class, new_class)
                            logger.info(f"Updated class reference in {py_file}: {old_class} -> {new_class}")
                    
                    # Write back if changed
                    if content != original_content:
                        with open(py_file, 'w', encoding='utf-8') as f:
                            f.write(content)
                        updated_files.append(py_file)
                        
                except Exception as e:
                    logger.warning(f"Failed to update {py_file}: {e}")
                    continue
            
            logger.info(f"✅ Updated {len(updated_files)} files")
            return True
            
        except Exception as e:
            logger.error(f"❌ Import update failed: {e}")
            return False
    
    def _should_skip_file(self, file_path: Path) -> bool:
        """Check if file should be skipped during migration."""
        skip_patterns = [
            '.venv',
            'venv',
            '__pycache__',
            '.git',
            'node_modules',
            'backup_before_consolidation',
            'aliases',
            'unified_training_system.py',
            'unified_feature_engineering.py',
            'unified_technical_indicators.py',
            'unified_ensemble_system.py',
            'unified_feature_importance.py'
        ]
        
        file_str = str(file_path)
        return any(pattern in file_str for pattern in skip_patterns)
    
    def update_config_files(self) -> bool:
        """Update configuration files to reference new modules."""
        try:
            config_files = list(self.project_root.rglob("*.yaml")) + list(self.project_root.rglob("*.yml"))
            
            for config_file in config_files:
                if self._should_skip_file(config_file):
                    continue
                
                try:
                    with open(config_file, 'r', encoding='utf-8') as f:
                        content = f.read()
                    
                    original_content = content
                    
                    # Update module references in config files
                    for old_file, new_file in MIGRATION_MAPPING.items():
                        if old_file in content:
                            content = content.replace(old_file, new_file)
                            logger.info(f"Updated config reference in {config_file}: {old_file} -> {new_file}")
                    
                    # Write back if changed
                    if content != original_content:
                        with open(config_file, 'w', encoding='utf-8') as f:
                            f.write(content)
                        
                except Exception as e:
                    logger.warning(f"Failed to update config {config_file}: {e}")
                    continue
            
            logger.info("✅ Configuration files updated")
            return True
            
        except Exception as e:
            logger.error(f"❌ Config update failed: {e}")
            return False
    
    def validate_migration(self) -> bool:
        """Validate that migration was successful."""
        try:
            validation_errors = []
            
            # Check that unified modules exist
            for new_file in MIGRATION_MAPPING.values():
                new_path = self.project_root / new_file
                if not new_path.exists():
                    validation_errors.append(f"Missing unified module: {new_file}")
            
            # Check that alias files exist
            alias_dir = self.project_root / "aliases"
            if alias_dir.exists():
                for old_file in MIGRATION_MAPPING.keys():
                    old_path = Path(old_file)
                    alias_file = alias_dir / f"{old_path.stem}_alias.py"
                    if not alias_file.exists():
                        validation_errors.append(f"Missing alias file: {alias_file}")
            
            if validation_errors:
                logger.error("❌ Migration validation failed:")
                for error in validation_errors:
                    logger.error(f"  - {error}")
                return False
            else:
                logger.info("✅ Migration validation passed")
                return True
                
        except Exception as e:
            logger.error(f"❌ Migration validation failed: {e}")
            return False
    
    def generate_migration_report(self) -> str:
        """Generate migration report."""
        report = f"""
# Consolidation Migration Report

## Migration Summary
- **Total files migrated**: {len(MIGRATION_MAPPING)}
- **Backup location**: {self.backup_dir}
- **Alias files created**: {len(MIGRATION_MAPPING)}

## File Migrations
"""
        
        for old_file, new_file in MIGRATION_MAPPING.items():
            report += f"- `{old_file}` → `{new_file}`\n"
        
        report += f"""
## Import Aliases Created
"""
        
        for old_import, new_import in IMPORT_ALIAS_MAPPING.items():
            report += f"- `{old_import}` → `{new_import}`\n"
        
        report += f"""
## Class Aliases Created
"""
        
        for old_class, new_class in CLASS_ALIAS_MAPPING.items():
            report += f"- `{old_class}` → `{new_class}`\n"
        
        report += f"""
## Next Steps
1. Test the unified modules
2. Update documentation
3. Remove redundant files (optional)
4. Update CI/CD pipelines

## Rollback Instructions
If rollback is needed:
1. Restore files from backup: `{self.backup_dir}`
2. Remove alias files: `rm -rf aliases/`
3. Revert import changes
"""
        
        return report
    
    def run_migration(self) -> bool:
        """Run the complete migration process."""
        logger.info("🚀 Starting consolidation migration")
        
        try:
            # Step 1: Create backup
            if not self.create_backup():
                return False
            
            # Step 2: Create import aliases
            if not self.create_import_aliases():
                return False
            
            # Step 3: Update imports
            if not self.update_imports():
                return False
            
            # Step 4: Update config files
            if not self.update_config_files():
                return False
            
            # Step 5: Validate migration
            if not self.validate_migration():
                return False
            
            # Step 6: Generate report
            report = self.generate_migration_report()
            report_path = self.project_root / "CONSOLIDATION_MIGRATION_REPORT.md"
            with open(report_path, 'w') as f:
                f.write(report)
            
            logger.info("✅ Consolidation migration completed successfully")
            logger.info(f"📄 Migration report saved to: {report_path}")
            
            return True
            
        except Exception as e:
            logger.error(f"❌ Migration failed: {e}")
            return False


def main():
    """Main entry point for consolidation migration."""
    import argparse
    
    parser = argparse.ArgumentParser(description='Consolidation Migration Script')
    parser.add_argument('--project-root', type=str, default='.',
                       help='Project root directory')
    parser.add_argument('--dry-run', action='store_true',
                       help='Show what would be migrated without making changes')
    parser.add_argument('--backup-only', action='store_true',
                       help='Only create backup, do not migrate')
    
    args = parser.parse_args()
    
    # Setup logging
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    
    # Initialize migrator
    migrator = ConsolidationMigrator(args.project_root)
    
    if args.dry_run:
        print("🔍 Dry run mode - showing what would be migrated:")
        print(f"Files to migrate: {len(MIGRATION_MAPPING)}")
        for old_file, new_file in MIGRATION_MAPPING.items():
            print(f"  {old_file} → {new_file}")
        return 0
    
    if args.backup_only:
        success = migrator.create_backup()
        return 0 if success else 1
    
    # Run full migration
    success = migrator.run_migration()
    return 0 if success else 1


if __name__ == "__main__":
    exit(main())














