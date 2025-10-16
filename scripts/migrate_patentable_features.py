#!/usr/bin/env python3
"""
Patentable Features Migration Script
====================================

This script helps migrate from multiple patentable feature implementations to the unified version.
It identifies and removes duplicate files while preserving important functionality.

Usage:
    python scripts/migrate_patentable_features.py --dry-run  # Preview changes
    python scripts/migrate_patentable_features.py --execute  # Apply changes
"""

import argparse
import logging
import shutil
from pathlib import Path
from typing import List, Dict, Any
import sys

# Add project root to path
sys.path.append(str(Path(__file__).resolve().parent.parent))

from features.unified_patentable import compute_patentable_features, PatentableConfig

# Setup logging
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)


class PatentableFeaturesMigrator:
    """Handles migration from multiple patentable feature implementations to unified version."""

    def __init__(self, dry_run: bool = True):
        self.dry_run = dry_run
        self.project_root = Path(__file__).resolve().parent.parent

        # Files to remove (duplicates/conflicts)
        self.files_to_remove = [
            "features/patented.py",  # Replaced by unified version
            "alphas/patent/adapters.py",  # Functionality merged
            "alphas/patent/registry.py",  # Functionality merged
            "alphas/patent/__init__.py",  # Functionality merged
        ]

        # Files to update (imports)
        self.files_to_update = [
            "features/registry.py",
            "src/unified_feature_engineering.py",
            "backtest/engine.py",
            "config/train.yaml",
            "config/train_cost_optimized.yaml",
            "config/train_with_screener.yaml",
        ]

        # Import mappings (old -> new)
        self.import_mappings = {
            "from features.patented import": "from features.unified_patentable import",
            "from alphas.patent.adapters import": "from features.unified_patentable import",
            "from alphas.patent.registry import": "from features.unified_patentable import",
        }

        # Function mappings (old -> new)
        self.function_mappings = {
            "regime_state_v2": "regime_state_v2",
            "squeeze_score_v1": "squeeze_score_v1",
            "shock_resilience_v1": "shock_resilience_v1",
            "meta_learning_v1": "meta_learning_v1",
            "alpha_decay_surface_v1": "alpha_decay_surface_v1",
            "counterfactual_explainer_v1": "counterfactual_explainer_v1",
            "latent_regime_blender_v1": "latent_regime_blender_v1",
            "portfolio_aware_predictor_v1": "portfolio_aware_predictor_v1",
        }

    def analyze_current_state(self) -> Dict[str, Any]:
        """Analyze current patentable feature implementations."""
        logger.info("🔍 Analyzing current patentable feature implementations...")

        analysis = {"files_found": [], "imports_found": [], "conflicts": [], "recommendations": []}

        # Find all patentable feature related files
        patterns = [
            "**/patented.py",
            "**/patent/**/*.py",
            "**/*regime*.py",
            "**/*meta_learning*.py",
            "**/*alpha_decay*.py",
            "**/*shock_resilience*.py",
            "**/*shap*.py",
            "**/*counterfactual*.py",
        ]

        for pattern in patterns:
            for file_path in self.project_root.glob(pattern):
                analysis["files_found"].append(str(file_path.relative_to(self.project_root)))

        # Find import statements
        for file_path in self.project_root.rglob("*.py"):
            try:
                content = file_path.read_text(encoding="utf-8")
                for old_import in self.import_mappings.keys():
                    if old_import in content:
                        analysis["imports_found"].append(
                            {
                                "file": str(file_path.relative_to(self.project_root)),
                                "import": old_import,
                            }
                        )
            except Exception as e:
                logger.debug(f"Could not read {file_path}: {e}")

        # Identify conflicts
        if len(analysis["files_found"]) > 1:
            analysis["conflicts"].append("Multiple patentable feature implementations found")

        if len(analysis["imports_found"]) > 0:
            analysis["conflicts"].append("Multiple import paths in use")

        # Generate recommendations
        analysis["recommendations"] = [
            "Use features/unified_patentable.py as the single source of truth",
            "Remove duplicate implementations to avoid confusion",
            "Update all imports to use the unified version",
            "Test the unified implementation before removing old files",
        ]

        return analysis

    def remove_duplicate_files(self) -> List[str]:
        """Remove duplicate patentable feature files."""
        logger.info("🗑️ Removing duplicate patentable feature files...")

        removed_files = []

        for file_path in self.files_to_remove:
            full_path = self.project_root / file_path

            if full_path.exists():
                if self.dry_run:
                    logger.info(f"  [DRY RUN] Would remove: {file_path}")
                else:
                    try:
                        # Backup before removal
                        backup_path = full_path.with_suffix(f"{full_path.suffix}.backup")
                        shutil.copy2(full_path, backup_path)
                        logger.info(f"  📦 Backed up to: {backup_path}")

                        # Remove file
                        full_path.unlink()
                        logger.info(f"  ✅ Removed: {file_path}")

                    except Exception as e:
                        logger.error(f"  ❌ Failed to remove {file_path}: {e}")
                        continue

                removed_files.append(file_path)
            else:
                logger.debug(f"  File not found: {file_path}")

        return removed_files

    def update_imports(self) -> List[str]:
        """Update import statements in files."""
        logger.info("🔄 Updating import statements...")

        updated_files = []

        for file_path in self.files_to_update:
            full_path = self.project_root / file_path

            if not full_path.exists():
                logger.debug(f"  File not found: {file_path}")
                continue

            try:
                content = full_path.read_text(encoding="utf-8")
                original_content = content

                # Apply import mappings
                for old_import, new_import in self.import_mappings.items():
                    if old_import in content:
                        content = content.replace(old_import, new_import)
                        logger.info(
                            f"  🔄 Updated import in {file_path}: {old_import} -> {new_import}"
                        )

                # Apply function mappings
                for old_func, new_func in self.function_mappings.items():
                    if old_func in content and new_func != old_func:
                        content = content.replace(old_func, new_func)
                        logger.info(
                            f"  🔄 Updated function in {file_path}: {old_func} -> {new_func}"
                        )

                # Write back if changed
                if content != original_content:
                    if self.dry_run:
                        logger.info(f"  [DRY RUN] Would update: {file_path}")
                    else:
                        # Backup before update
                        backup_path = full_path.with_suffix(f"{full_path.suffix}.backup")
                        shutil.copy2(full_path, backup_path)

                        # Write updated content
                        full_path.write_text(content, encoding="utf-8")
                        logger.info(f"  ✅ Updated: {file_path}")

                    updated_files.append(file_path)

            except Exception as e:
                logger.error(f"  ❌ Failed to update {file_path}: {e}")

        return updated_files

    def create_migration_summary(
        self, analysis: Dict[str, Any], removed_files: List[str], updated_files: List[str]
    ) -> str:
        """Create a summary of the migration."""

        summary = f"""
# Patentable Features Migration Summary

## Analysis Results
- Files found: {len(analysis["files_found"])}
- Import statements found: {len(analysis["imports_found"])}
- Conflicts identified: {len(analysis["conflicts"])}

## Actions {"(DRY RUN)" if self.dry_run else "(EXECUTED)"}
- Files removed: {len(removed_files)}
- Files updated: {len(updated_files)}

## Files Removed
{chr(10).join(f"- {f}" for f in removed_files)}

## Files Updated
{chr(10).join(f"- {f}" for f in updated_files)}

## Next Steps
1. Test the unified patentable features implementation
2. Update any remaining import statements manually
3. Remove backup files once testing is complete
4. Update documentation to reference the unified implementation

## Unified Patentable Features Usage
```python
from features.unified_patentable import compute_patentable_features, PatentableConfig

# Compute all patentable features
config = PatentableConfig()
features = compute_patentable_features(df, config)

# Individual features
from features.unified_patentable import alpha_decay_surface_v1, meta_learning_v1
alpha_decay = alpha_decay_surface_v1(df)
meta_score = meta_learning_v1(df)
```

## Available Features
- Alpha Decay Surface v1
- Meta Learning v1
- Regime State v2
- Sectoral Regime v1
- Shock Resilience v1
- SHAP Integration v1
- Counterfactual Explainer v1
- Latent Regime Blender v1
- Portfolio-Aware Predictor v1
- Squeeze Score v1
"""
        return summary

    def run_migration(self) -> bool:
        """Run the complete migration process."""
        logger.info("🚀 Starting patentable features migration...")

        try:
            # Analyze current state
            analysis = self.analyze_current_state()

            # Remove duplicate files
            removed_files = self.remove_duplicate_files()

            # Update imports
            updated_files = self.update_imports()

            # Create summary
            summary = self.create_migration_summary(analysis, removed_files, updated_files)

            # Save summary
            summary_file = self.project_root / "PATENTABLE_FEATURES_MIGRATION_SUMMARY.md"
            summary_file.write_text(summary)
            logger.info(f"📄 Migration summary saved to: {summary_file}")

            # Print summary
            print(summary)

            logger.info("✅ Patentable features migration completed successfully!")
            return True

        except Exception as e:
            logger.error(f"❌ Migration failed: {e}")
            return False


def main():
    """Main function."""
    parser = argparse.ArgumentParser(description="Patentable Features Migration Script")
    parser.add_argument(
        "--dry-run", action="store_true", help="Preview changes without applying them"
    )
    parser.add_argument("--execute", action="store_true", help="Apply the migration changes")

    args = parser.parse_args()

    if not args.dry_run and not args.execute:
        parser.error("Please specify either --dry-run or --execute")

    dry_run = args.dry_run

    migrator = PatentableFeaturesMigrator(dry_run=dry_run)
    success = migrator.run_migration()

    if success:
        print(f"\nMigration {'preview' if dry_run else 'execution'} completed successfully!")
        if dry_run:
            print("Run with --execute to apply the changes.")
    else:
        print("\nMigration failed!")
        sys.exit(1)


if __name__ == "__main__":
    main()
