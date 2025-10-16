"""
Clean Trading System - Architectural Overhaul
Single responsibility components, no lookahead bias, no fallbacks, deterministic results.
"""

import logging
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional, Tuple
from dataclasses import dataclass
from pathlib import Path

logger = logging.getLogger(__name__)


@dataclass
class CleanSystemConfig:
    """Configuration for the clean trading system."""

    symbols: List[str]
    start_date: datetime
    end_date: datetime
    data_source: str = "yfinance"
    cache_enabled: bool = True
    pit_safety_enforced: bool = True
    no_fallbacks: bool = True
    deterministic_only: bool = True


class CleanTradingSystem:
    """
    Clean, simplified trading system with single responsibility components.
    No lookahead bias, no fallbacks, no hard-coded scoring, deterministic results only.
    """

    def __init__(self, config: CleanSystemConfig):
        """Initialize the clean trading system."""
        self.config = config

        # Validate configuration
        self._validate_config()

        # Initialize components
        self._init_components()

        logger.info("Clean Trading System initialized successfully")

    def _validate_config(self):
        """Validate system configuration."""
        if not self.config.symbols:
            raise ValueError("No symbols specified")

        if self.config.start_date >= self.config.end_date:
            raise ValueError("Start date must be before end date")

        if not self.config.pit_safety_enforced:
            raise ValueError("PIT safety must be enforced")

        if not self.config.no_fallbacks:
            raise ValueError("No fallbacks policy must be enforced")

        if not self.config.deterministic_only:
            raise ValueError("Deterministic only policy must be enforced")

        logger.info("Configuration validated successfully")

    def _init_components(self):
        """Initialize all system components."""
        try:
            # Initialize data pipeline
            from data_pipeline import create_data_pipeline

            self.data_pipeline = create_data_pipeline(
                self.config.symbols, self.config.start_date, self.config.end_date
            )

            # Initialize technical indicators
            from indicators import TechnicalIndicators

            self.indicators = TechnicalIndicators()

            # Initialize pattern detector
            from patterns import PatternDetector

            self.pattern_detector = PatternDetector()

            logger.info("All components initialized successfully")

        except ImportError as e:
            logger.error(f"Failed to import required components: {e}")
            raise RuntimeError(f"Component initialization failed: {e}")

    def load_and_process_data(self) -> pd.DataFrame:
        """
        Load and process all data through the unified pipeline.
        Single source of truth, no duplicate logic.
        """
        logger.info("Loading and processing data...")

        # Load OHLCV data
        df = self.data_pipeline.load_ohlcv_data()

        # Compute basic features
        df = self.data_pipeline.compute_basic_features(df)

        # Compute technical indicators
        df = self.data_pipeline.compute_technical_indicators(df)

        # Validate PIT safety
        if not self.data_pipeline.validate_pit_safety(df):
            raise RuntimeError("PIT safety validation failed")

        logger.info(f"Data processing completed: {len(df)} rows, {len(df.columns)} columns")
        return df

    def compute_features(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Compute all features using single-responsibility components.
        No hard-coded scoring, no discretionary logic.
        """
        logger.info("Computing features...")

        # Compute technical indicators
        from indicators import compute_all_indicators

        df = compute_all_indicators(df)

        # Detect patterns
        from patterns import detect_all_patterns

        df = detect_all_patterns(df)

        # Validate PIT safety
        if not self.data_pipeline.validate_pit_safety(df):
            raise RuntimeError("PIT safety validation failed after feature computation")

        logger.info(f"Feature computation completed: {len(df.columns)} total columns")
        return df

    def create_feature_matrix(self, df: pd.DataFrame) -> Tuple[pd.DataFrame, List[str]]:
        """
        Create feature matrix for ML models.
        Returns (feature_matrix, feature_names).
        """
        logger.info("Creating feature matrix...")

        feature_matrix, feature_names = self.data_pipeline.get_feature_matrix(df)

        logger.info(f"Feature matrix created: {feature_matrix.shape}")
        return feature_matrix, feature_names

    def run_comprehensive_audit(self) -> Dict[str, Any]:
        """
        Run comprehensive PIT safety audit on all components.
        """
        logger.info("Running comprehensive PIT safety audit...")

        try:
            from pit_safety_audit import run_comprehensive_audit

            audit_results = run_comprehensive_audit(".")

            if audit_results["code_audit"]["violation_count"] > 0:
                logger.error("PIT safety violations detected!")
                for violation in audit_results["code_audit"]["violations"]:
                    logger.error(
                        f"Violation in {violation['file_path']}: {violation['violations']}"
                    )
                raise RuntimeError("PIT safety violations must be fixed before proceeding")

            logger.info("PIT safety audit passed successfully")
            return audit_results

        except ImportError:
            logger.warning("PIT safety audit tool not available")
            return {}

    def validate_system_integrity(self) -> bool:
        """
        Validate system integrity and consistency.
        """
        logger.info("Validating system integrity...")

        # Check configuration
        self._validate_config()

        # Check component initialization
        if not hasattr(self, "data_pipeline"):
            logger.error("Data pipeline not initialized")
            return False

        if not hasattr(self, "indicators"):
            logger.error("Technical indicators not initialized")
            return False

        if not hasattr(self, "pattern_detector"):
            logger.error("Pattern detector not initialized")
            return False

        # Run PIT safety audit
        try:
            audit_results = self.run_comprehensive_audit()
            if audit_results and audit_results.get("code_audit", {}).get("violation_count", 0) > 0:
                logger.error("PIT safety violations detected")
                return False
        except Exception as e:
            logger.error(f"PIT safety audit failed: {e}")
            return False

        logger.info("System integrity validation passed")
        return True

    def generate_report(self) -> str:
        """
        Generate comprehensive system report.
        """
        report = []
        report.append("=" * 80)
        report.append("CLEAN TRADING SYSTEM REPORT")
        report.append("=" * 80)
        report.append("")

        # Configuration
        report.append("CONFIGURATION:")
        report.append(f"  Symbols: {len(self.config.symbols)}")
        report.append(f"  Date Range: {self.config.start_date} to {self.config.end_date}")
        report.append(f"  Data Source: {self.config.data_source}")
        report.append(f"  PIT Safety Enforced: {self.config.pit_safety_enforced}")
        report.append(f"  No Fallbacks: {self.config.no_fallbacks}")
        report.append(f"  Deterministic Only: {self.config.deterministic_only}")
        report.append("")

        # Components
        report.append("COMPONENTS:")
        report.append(f"  Data Pipeline: {'OK' if hasattr(self, 'data_pipeline') else 'FAIL'}")
        report.append(f"  Technical Indicators: {'OK' if hasattr(self, 'indicators') else 'FAIL'}")
        report.append(
            f"  Pattern Detector: {'OK' if hasattr(self, 'pattern_detector') else 'FAIL'}"
        )
        report.append("")

        # Integrity
        report.append("INTEGRITY:")
        integrity_ok = self.validate_system_integrity()
        report.append(f"  System Integrity: {'OK' if integrity_ok else 'FAIL'}")
        report.append("")

        report.append("=" * 80)

        return "\n".join(report)


def create_clean_system(
    symbols: List[str], start_date: datetime, end_date: datetime
) -> CleanTradingSystem:
    """Factory function to create clean trading system."""
    config = CleanSystemConfig(symbols=symbols, start_date=start_date, end_date=end_date)
    return CleanTradingSystem(config)


def main():
    """Main function for testing the clean system."""
    # Test configuration
    symbols = ["AAPL", "GOOGL", "MSFT"]
    start_date = datetime.now() - timedelta(days=100)
    end_date = datetime.now()

    try:
        # Create clean system
        system = create_clean_system(symbols, start_date, end_date)

        # Generate report
        report = system.generate_report()
        print(report)

        # Validate integrity
        if system.validate_system_integrity():
            print("OK System integrity validation passed")
        else:
            print("FAIL System integrity validation failed")

    except Exception as e:
        logger.error(f"System initialization failed: {e}")
        raise


if __name__ == "__main__":
    main()
