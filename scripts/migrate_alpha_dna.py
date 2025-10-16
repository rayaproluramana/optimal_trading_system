#!/usr/bin/env python3
"""
Alpha DNA Migration Script
=========================

This script helps migrate from multiple alpha_dna implementations to the unified version.
It identifies and removes duplicate files while preserving important functionality.

Usage:
    python scripts/migrate_alpha_dna.py --dry-run  # Preview changes
    python scripts/migrate_alpha_dna.py --execute  # Apply changes
"""

import argparse
import logging
import shutil
from pathlib import Path
from typing import List, Dict, Any
import sys

# Add project root to path
sys.path.append(str(Path(__file__).resolve().parent.parent))

from features.unified_alpha_dna import compute_alpha_dna_features, AlphaDNAConfig

# Setup logging
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)


class AlphaDNAMigrator:
    """Handles migration from multiple alpha_dna implementations to unified version."""

    def __init__(self, dry_run: bool = True):
        self.dry_run = dry_run
        self.project_root = Path(__file__).resolve().parent.parent

        # Files to remove (duplicates/conflicts)
        self.files_to_remove = [
            "src/features/alpha_dna.py",  # Replaced by unified version
            "alphas/features/alpha_dna_v2.py",  # Functionality merged
            "features/dna_feature.py",  # Basic implementation replaced
            "generate_alpha_dna.py",  # Functionality moved to unified
            "create_alpha_dna_data.py",  # Functionality moved to unified
        ]

        # Files to update (imports)
        self.files_to_update = [
            "src/unified_feature_engineering.py",
            "backtest/engine.py",
            "config/train.yaml",
            "config/train_cost_optimized.yaml",
            "config/train_with_screener.yaml",
        ]

        # Import mappings (old -> new)
        self.import_mappings = {
            "from src.features.alpha_dna import": "from features.unified_alpha_dna import",
            "from alphas.features.alpha_dna_v2 import": "from features.unified_alpha_dna import",
            "from features.dna_feature import": "from features.unified_alpha_dna import",
            "from features.patented import alpha_dna_v1": "from features.unified_alpha_dna import alpha_dna_v1",
        }

    def analyze_current_state(self) -> Dict[str, Any]:
        """Analyze current alpha_dna implementations."""
        logger.info("🔍 Analyzing current Alpha DNA implementations...")

        analysis = {"files_found": [], "imports_found": [], "conflicts": [], "recommendations": []}

        # Find all alpha_dna related files
        for pattern in ["**/alpha_dna*.py", "**/dna_feature.py", "**/generate_alpha_dna.py"]:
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
            analysis["conflicts"].append("Multiple alpha_dna implementations found")

        if len(analysis["imports_found"]) > 0:
            analysis["conflicts"].append("Multiple import paths in use")

        # Generate recommendations
        analysis["recommendations"] = [
            "Use features/unified_alpha_dna.py as the single source of truth",
            "Remove duplicate implementations to avoid confusion",
            "Update all imports to use the unified version",
            "Test the unified implementation before removing old files",
        ]

        return analysis

    def remove_duplicate_files(self) -> List[str]:
        """Remove duplicate alpha_dna files."""
        logger.info("🗑️ Removing duplicate Alpha DNA files...")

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
# Alpha DNA Migration Summary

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
1. Test the unified Alpha DNA implementation
2. Update any remaining import statements manually
3. Remove backup files once testing is complete
4. Update documentation to reference the unified implementation

## Unified Alpha DNA Usage
```python
from features.unified_alpha_dna import compute_alpha_dna_features, AlphaDNAFilter

# Compute features
features = compute_alpha_dna_features(df)

# DNT filtering
filter = AlphaDNAFilter()
dnt_list = filter.get_dnt_list_for_date('2024-01-15')
```
"""
        return summary

    def run_migration(self) -> bool:
        """Run the complete migration process."""
        logger.info("🚀 Starting Alpha DNA migration...")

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
            summary_file = self.project_root / "ALPHA_DNA_MIGRATION_SUMMARY.md"
            summary_file.write_text(summary)
            logger.info(f"📄 Migration summary saved to: {summary_file}")

            # Print summary
            print(summary)

            logger.info("✅ Alpha DNA migration completed successfully!")
            return True

        except Exception as e:
            logger.error(f"❌ Migration failed: {e}")
            return False


def main():
    """Main function."""
    parser = argparse.ArgumentParser(description="Alpha DNA Migration Script")
    parser.add_argument(
        "--dry-run", action="store_true", help="Preview changes without applying them"
    )
    parser.add_argument("--execute", action="store_true", help="Apply the migration changes")

    args = parser.parse_args()

    if not args.dry_run and not args.execute:
        parser.error("Please specify either --dry-run or --execute")

    dry_run = args.dry_run

    migrator = AlphaDNAMigrator(dry_run=dry_run)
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
