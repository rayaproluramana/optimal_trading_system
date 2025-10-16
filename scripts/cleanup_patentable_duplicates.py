#!/usr/bin/env python3
"""
Comprehensive Patentable Features Cleanup Script
=================================================

This script removes ALL remaining duplicate implementations of patentable features
across the entire codebase to ensure we have a single, unified system.

It will:
1. Remove backup files from previous migrations
2. Remove duplicate implementations in different folders
3. Update any remaining import statements
4. Clean up orphaned files and directories
5. Verify the unified system is working correctly

Usage:
    python scripts/cleanup_patentable_duplicates.py --dry-run  # Preview changes
    python scripts/cleanup_patentable_duplicates.py --execute  # Apply changes
"""

import argparse
import logging
import shutil
from pathlib import Path
from typing import List, Dict, Any
import sys

# Add project root to path
sys.path.append(str(Path(__file__).resolve().parent.parent))

# Setup logging
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)


class PatentableFeaturesCleanup:
    """Handles comprehensive cleanup of all patentable feature duplicates."""

    def __init__(self, dry_run: bool = True):
        self.dry_run = dry_run
        self.project_root = Path(__file__).resolve().parent.parent

        # Backup files to remove
        self.backup_files_to_remove = [
            "features/patented.py.backup",
            "alphas/patent/adapters.py.backup",
            "alphas/patent/registry.py.backup",
            "alphas/patent/__init__.py.backup",
            "src/unified_feature_engineering.py.backup",
            "backtest/engine.py.backup",
        ]

        # Duplicate implementations to remove
        self.duplicate_files_to_remove = [
            # Regime detection duplicates
            "alphas/regime/sector_hmm.py",
            "alphas/regime/sector_index.py",
            "alphas/regime/hmm.py",
            "src/regimes/sector_regime_detector.py",
            "regimes/regime_detector.py",
            # Meta learning duplicates
            "alphas/ensembles/meta.py",
            "training/stacked_meta.py",
            "training/stacked_meta.py.backup",
            # Shock resilience duplicates
            "src/shock_resilience_scorer.py",
            # Other patentable feature duplicates
            "alphas/patent/",  # Entire directory
            "features/patented.py.backup",
            # Test files with duplicates
            "tests/test_patented_features_point_in_time.py",
            "tests/unit/test_sector_regime.py",
            "tests/unit/test_shap_meta.py",
        ]

        # Files to update (imports)
        self.files_to_update = [
            "src/unified_feature_engineering.py",
            "backtest/engine.py",
            "backtest/cross_sectional_backtester.py",
            "config/train.yaml",
            "config/train_cost_optimized.yaml",
            "config/train_with_screener.yaml",
            "features/screener_features.py",
            "tools/trade_audit.py",
        ]

        # Import mappings (old -> new)
        self.import_mappings = {
            "from features.patented import": "from features.unified_patentable import",
            "from alphas.patent.adapters import": "from features.unified_patentable import",
            "from alphas.patent.registry import": "from features.unified_patentable import",
            "from alphas.regime.sector_hmm import": "from features.unified_patentable import",
            "from alphas.regime.sector_index import": "from features.unified_patentable import",
            "from alphas.regime.hmm import": "from features.unified_patentable import",
            "from src.regimes.sector_regime_detector import": "from features.unified_patentable import",
            "from regimes.regime_detector import": "from features.unified_patentable import",
            "from alphas.ensembles.meta import": "from features.unified_patentable import",
            "from training.stacked_meta import": "from features.unified_patentable import",
            "from src.shock_resilience_scorer import": "from features.unified_patentable import",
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
            "sectoral_regime_v1": "sectoral_regime_v1",
            "shap_integration_v1": "shap_integration_v1",
        }

    def analyze_current_state(self) -> Dict[str, Any]:
        """Analyze current patentable feature implementations."""
        logger.info("🔍 Analyzing current patentable feature implementations...")

        analysis = {"files_found": [], "imports_found": [], "conflicts": [], "recommendations": []}

        # Find all patentable feature related files
        patterns = [
            "**/patented*.py",
            "**/patent/**/*.py",
            "**/regime*.py",
            "**/meta*.py",
            "**/alpha_decay*.py",
            "**/shock_resilience*.py",
            "**/shap*.py",
            "**/counterfactual*.py",
            "**/*.backup",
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
            "Remove all duplicate implementations to avoid confusion",
            "Update all imports to use the unified version",
            "Remove backup files from previous migrations",
            "Clean up orphaned directories",
        ]

        return analysis

    def remove_backup_files(self) -> List[str]:
        """Remove backup files from previous migrations."""
        logger.info("🗑️ Removing backup files...")

        removed_files = []

        for file_path in self.backup_files_to_remove:
            full_path = self.project_root / file_path

            if full_path.exists():
                if self.dry_run:
                    logger.info(f"  [DRY RUN] Would remove backup: {file_path}")
                else:
                    try:
                        full_path.unlink()
                        logger.info(f"  ✅ Removed backup: {file_path}")

                    except Exception as e:
                        logger.error(f"  ❌ Failed to remove backup {file_path}: {e}")
                        continue

                removed_files.append(file_path)
            else:
                logger.debug(f"  Backup file not found: {file_path}")

        return removed_files

    def remove_duplicate_files(self) -> List[str]:
        """Remove duplicate patentable feature files."""
        logger.info("🗑️ Removing duplicate patentable feature files...")

        removed_files = []

        for file_path in self.duplicate_files_to_remove:
            full_path = self.project_root / file_path

            if full_path.exists():
                if self.dry_run:
                    logger.info(f"  [DRY RUN] Would remove duplicate: {file_path}")
                else:
                    try:
                        if full_path.is_dir():
                            shutil.rmtree(full_path)
                            logger.info(f"  ✅ Removed directory: {file_path}")
                        else:
                            full_path.unlink()
                            logger.info(f"  ✅ Removed file: {file_path}")

                    except Exception as e:
                        logger.error(f"  ❌ Failed to remove {file_path}: {e}")
                        continue

                removed_files.append(file_path)
            else:
                logger.debug(f"  Duplicate file not found: {file_path}")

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
                        # Write updated content
                        full_path.write_text(content, encoding="utf-8")
                        logger.info(f"  ✅ Updated: {file_path}")

                    updated_files.append(file_path)

            except Exception as e:
                logger.error(f"  ❌ Failed to update {file_path}: {e}")

        return updated_files

    def clean_empty_directories(self) -> List[str]:
        """Clean up empty directories."""
        logger.info("🧹 Cleaning up empty directories...")

        cleaned_dirs = []

        # Directories that might be empty after cleanup
        potential_empty_dirs = [
            "alphas/patent",
            "alphas/regime",
            "src/regimes",
            "regimes",
        ]

        for dir_path in potential_empty_dirs:
            full_path = self.project_root / dir_path

            if full_path.exists() and full_path.is_dir():
                try:
                    # Check if directory is empty
                    if not any(full_path.iterdir()):
                        if self.dry_run:
                            logger.info(f"  [DRY RUN] Would remove empty directory: {dir_path}")
                        else:
                            full_path.rmdir()
                            logger.info(f"  ✅ Removed empty directory: {dir_path}")

                        cleaned_dirs.append(dir_path)
                    else:
                        logger.debug(f"  Directory not empty: {dir_path}")

                except Exception as e:
                    logger.error(f"  ❌ Failed to remove directory {dir_path}: {e}")

        return cleaned_dirs

    def verify_unified_system(self) -> bool:
        """Verify the unified system is working correctly."""
        logger.info("✅ Verifying unified patentable features system...")

        try:
            # Test imports
            from features.unified_patentable import (
                compute_patentable_features,
                alpha_decay_surface_v1,
                meta_learning_v1,
                regime_state_v2,
                PatentableConfig,
            )

            # Test registry integration
            from features.registry import REGISTRY, PATENTABLE_FEATURES_AVAILABLE

            if not PATENTABLE_FEATURES_AVAILABLE:
                logger.error("❌ Patentable features not available in registry")
                return False

            # Count registered features
            patentable_count = len(
                [
                    k
                    for k in REGISTRY.keys()
                    if any(
                        keyword in k
                        for keyword in ["regime", "meta", "alpha_decay", "shock", "squeeze"]
                    )
                ]
            )

            logger.info(
                f"✅ Unified system verified: {patentable_count} patentable features registered"
            )
            return True

        except Exception as e:
            logger.error(f"❌ Unified system verification failed: {e}")
            return False

    def create_cleanup_summary(
        self,
        analysis: Dict[str, Any],
        removed_backups: List[str],
        removed_duplicates: List[str],
        updated_files: List[str],
        cleaned_dirs: List[str],
    ) -> str:
        """Create a summary of the cleanup."""

        summary = f"""
# Patentable Features Cleanup Summary

## Analysis Results
- Files found: {len(analysis["files_found"])}
- Import statements found: {len(analysis["imports_found"])}
- Conflicts identified: {len(analysis["conflicts"])}

## Actions {"(DRY RUN)" if self.dry_run else "(EXECUTED)"}
- Backup files removed: {len(removed_backups)}
- Duplicate files removed: {len(removed_duplicates)}
- Files updated: {len(updated_files)}
- Empty directories cleaned: {len(cleaned_dirs)}

## Backup Files Removed
{chr(10).join(f"- {f}" for f in removed_backups)}

## Duplicate Files Removed
{chr(10).join(f"- {f}" for f in removed_duplicates)}

## Files Updated
{chr(10).join(f"- {f}" for f in updated_files)}

## Empty Directories Cleaned
{chr(10).join(f"- {f}" for f in cleaned_dirs)}

## Next Steps
1. Test the unified patentable features implementation
2. Update any remaining import statements manually
3. Verify all functionality works correctly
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

    def run_cleanup(self) -> bool:
        """Run the complete cleanup process."""
        logger.info("🚀 Starting comprehensive patentable features cleanup...")

        try:
            # Analyze current state
            analysis = self.analyze_current_state()

            # Remove backup files
            removed_backups = self.remove_backup_files()

            # Remove duplicate files
            removed_duplicates = self.remove_duplicate_files()

            # Update imports
            updated_files = self.update_imports()

            # Clean empty directories
            cleaned_dirs = self.clean_empty_directories()

            # Verify unified system
            system_verified = self.verify_unified_system()

            # Create summary
            summary = self.create_cleanup_summary(
                analysis, removed_backups, removed_duplicates, updated_files, cleaned_dirs
            )

            # Save summary
            summary_file = self.project_root / "PATENTABLE_FEATURES_CLEANUP_SUMMARY.md"
            summary_file.write_text(summary)
            logger.info(f"📄 Cleanup summary saved to: {summary_file}")

            # Print summary
            print(summary)

            if system_verified:
                logger.info("✅ Comprehensive patentable features cleanup completed successfully!")
                return True
            else:
                logger.error("❌ Cleanup completed but system verification failed!")
                return False

        except Exception as e:
            logger.error(f"❌ Cleanup failed: {e}")
            return False


def main():
    """Main function."""
    parser = argparse.ArgumentParser(description="Patentable Features Cleanup Script")
    parser.add_argument(
        "--dry-run", action="store_true", help="Preview changes without applying them"
    )
    parser.add_argument("--execute", action="store_true", help="Apply the cleanup changes")

    args = parser.parse_args()

    if not args.dry_run and not args.execute:
        parser.error("Please specify either --dry-run or --execute")

    dry_run = args.dry_run

    cleanup = PatentableFeaturesCleanup(dry_run=dry_run)
    success = cleanup.run_cleanup()

    if success:
        print(f"\nCleanup {'preview' if dry_run else 'execution'} completed successfully!")
        if dry_run:
            print("Run with --execute to apply the changes.")
    else:
        print("\nCleanup failed!")
        sys.exit(1)


if __name__ == "__main__":
    main()
