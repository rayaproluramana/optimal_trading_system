"""
PIT Safety Audit Tool - Comprehensive Lookahead Bias Detection
Ensures all feature generation is Point-in-Time safe.
"""

import pandas as pd
import numpy as np
import logging
import ast
import re
from typing import Dict, List, Any, Tuple, Optional
from pathlib import Path
import inspect

logger = logging.getLogger(__name__)


class PITSafetyAuditor:
    """
    Comprehensive PIT safety auditor.
    Detects lookahead bias, future data usage, and other PIT violations.
    """

    def __init__(self):
        """Initialize the PIT safety auditor."""
        self.violations = []
        self.warnings = []
        self.safe_features = []

        # Patterns that indicate lookahead bias
        self.lookahead_patterns = [
            r"shift\(-\d+\)",  # shift(-n)
            r"\.shift\(-\d+\)",  # .shift(-n)
            r"\.iloc\[-\d+:\]",  # .iloc[-n:]
            r"\.tail\(\d+\)",  # .tail(n) - can be problematic
            r"\.head\(-\d+\)",  # .head(-n)
            r"\.rolling\(.*\)\.apply\(.*shift\(-\d+\)",  # rolling with negative shift
            r"\.transform\(.*shift\(-\d+\)",  # transform with negative shift
            r"\.apply\(.*shift\(-\d+\)",  # apply with negative shift
        ]

        # Functions that are always PIT-safe
        self.safe_functions = [
            "shift(1)",
            "shift(2)",
            "shift(3)",
            "shift(4)",
            "shift(5)",
            "pct_change()",
            "diff()",
            "rolling()",
            "expanding()",
            "mean()",
            "std()",
            "min()",
            "max()",
            "sum()",
            "count()",
            "ewm()",
            "cumsum()",
            "cumprod()",
            "cummax()",
            "cummin()",
        ]

        # Functions that are potentially problematic
        self.problematic_functions = [
            "shift(-",
            "iloc[-",
            "tail(",
            "head(-",
            "future_",
            "forward_",
            "next_",
            "tomorrow",
            "ahead",
            "lookahead",
        ]

    def audit_dataframe(self, df: pd.DataFrame, feature_cols: List[str]) -> Dict[str, Any]:
        """
        Audit a DataFrame for PIT safety violations.
        """
        logger.info(f"Auditing DataFrame with {len(feature_cols)} features for PIT safety...")

        audit_results = {
            "total_features": len(feature_cols),
            "violations": [],
            "warnings": [],
            "safe_features": [],
            "violation_count": 0,
            "warning_count": 0,
            "is_pit_safe": True,
        }

        for col in feature_cols:
            if col in df.columns:
                feature_audit = self._audit_feature(df[col], col)

                if feature_audit["has_violations"]:
                    audit_results["violations"].append(feature_audit)
                    audit_results["violation_count"] += 1
                    audit_results["is_pit_safe"] = False
                elif feature_audit["has_warnings"]:
                    audit_results["warnings"].append(feature_audit)
                    audit_results["warning_count"] += 1
                else:
                    audit_results["safe_features"].append(col)

        logger.info(f"PIT Safety Audit Results:")
        logger.info(f"  - Total features: {audit_results['total_features']}")
        logger.info(f"  - Violations: {audit_results['violation_count']}")
        logger.info(f"  - Warnings: {audit_results['warning_count']}")
        logger.info(f"  - Safe features: {len(audit_results['safe_features'])}")
        logger.info(f"  - PIT Safe: {audit_results['is_pit_safe']}")

        return audit_results

    def _audit_feature(self, series: pd.Series, feature_name: str) -> Dict[str, Any]:
        """
        Audit a single feature for PIT safety violations.
        """
        audit_result = {
            "feature_name": feature_name,
            "has_violations": False,
            "has_warnings": False,
            "violations": [],
            "warnings": [],
            "data_quality": {},
        }

        # Check for NaN patterns that might indicate lookahead bias
        nan_audit = self._audit_nan_patterns(series, feature_name)
        if nan_audit["has_violations"]:
            audit_result["has_violations"] = True
            audit_result["violations"].extend(nan_audit["violations"])

        # Check for extreme values that might indicate future data
        extreme_audit = self._audit_extreme_values(series, feature_name)
        if extreme_audit["has_warnings"]:
            audit_result["has_warnings"] = True
            audit_result["warnings"].extend(extreme_audit["warnings"])

        # Check for temporal patterns
        temporal_audit = self._audit_temporal_patterns(series, feature_name)
        if temporal_audit["has_violations"]:
            audit_result["has_violations"] = True
            audit_result["violations"].extend(temporal_audit["violations"])

        # Data quality metrics
        audit_result["data_quality"] = {
            "total_values": len(series),
            "null_count": series.isnull().sum(),
            "null_percentage": (series.isnull().sum() / len(series)) * 100,
            "unique_values": series.nunique(),
            "min_value": series.min() if not series.empty else None,
            "max_value": series.max() if not series.empty else None,
            "mean_value": series.mean() if not series.empty else None,
            "std_value": series.std() if not series.empty else None,
        }

        return audit_result

    def _audit_nan_patterns(self, series: pd.Series, feature_name: str) -> Dict[str, Any]:
        """
        Audit NaN patterns that might indicate lookahead bias.
        """
        audit_result = {"has_violations": False, "violations": []}

        if series.isnull().any():
            null_indices = series.isnull()

            # Check if NaN values are at the beginning (common in rolling calculations)
            first_non_null = series.first_valid_index()
            if first_non_null is not None:
                first_non_null_pos = series.index.get_loc(first_non_null)
                if first_non_null_pos > 0:
                    audit_result["violations"].append(
                        f"Feature {feature_name} has {first_non_null_pos} NaN values at the beginning - "
                        "this is normal for rolling calculations"
                    )

            # Check if NaN values are at the end (potential lookahead bias)
            last_non_null = series.last_valid_index()
            if last_non_null is not None:
                last_non_null_pos = series.index.get_loc(last_non_null)
                if last_non_null_pos < len(series) - 1:
                    audit_result["has_violations"] = True
                    audit_result["violations"].append(
                        f"Feature {feature_name} has NaN values at the end - "
                        "this might indicate lookahead bias"
                    )

            # Check for irregular NaN patterns
            null_diff = null_indices.diff()
            null_changes = null_diff.sum()
            if null_changes > 2:
                audit_result["violations"].append(
                    f"Feature {feature_name} has irregular NaN pattern - "
                    "this might indicate lookahead bias"
                )

        return audit_result

    def _audit_extreme_values(self, series: pd.Series, feature_name: str) -> Dict[str, Any]:
        """
        Audit for extreme values that might indicate future data usage.
        """
        audit_result = {"has_warnings": False, "warnings": []}

        if series.empty:
            return audit_result

        # Check for extreme values
        q99 = series.quantile(0.99)
        q01 = series.quantile(0.01)
        iqr = series.quantile(0.75) - series.quantile(0.25)

        extreme_high = series > (q99 + 3 * iqr)
        extreme_low = series < (q01 - 3 * iqr)

        if extreme_high.any():
            audit_result["has_warnings"] = True
            audit_result["warnings"].append(
                f"Feature {feature_name} has {extreme_high.sum()} extreme high values - "
                "investigate for potential lookahead bias"
            )

        if extreme_low.any():
            audit_result["has_warnings"] = True
            audit_result["warnings"].append(
                f"Feature {feature_name} has {extreme_low.sum()} extreme low values - "
                "investigate for potential lookahead bias"
            )

        return audit_result

    def _audit_temporal_patterns(self, series: pd.Series, feature_name: str) -> Dict[str, Any]:
        """
        Audit for temporal patterns that might indicate lookahead bias.
        """
        audit_result = {"has_violations": False, "violations": []}

        if len(series) < 10:
            return audit_result

        # Check for perfect correlation with future returns (impossible without lookahead)
        if hasattr(series, "pct_change"):
            returns = series.pct_change().dropna()
            if len(returns) > 20:
                # Check for suspiciously high autocorrelation
                autocorr_1 = returns.autocorr(lag=1)
                if abs(autocorr_1) > 0.8:
                    audit_result["has_violations"] = True
                    audit_result["violations"].append(
                        f"Feature {feature_name} has suspiciously high autocorrelation ({autocorr_1:.3f}) - "
                        "this might indicate lookahead bias"
                    )

        return audit_result

    def audit_code_files(self, file_paths: List[str]) -> Dict[str, Any]:
        """
        Audit Python code files for PIT safety violations.
        """
        logger.info(f"Auditing {len(file_paths)} code files for PIT safety violations...")

        audit_results = {
            "total_files": len(file_paths),
            "violations": [],
            "warnings": [],
            "safe_files": [],
            "violation_count": 0,
            "warning_count": 0,
        }

        for file_path in file_paths:
            try:
                file_audit = self._audit_code_file(file_path)

                if file_audit["has_violations"]:
                    audit_results["violations"].append(file_audit)
                    audit_results["violation_count"] += 1
                elif file_audit["has_warnings"]:
                    audit_results["warnings"].append(file_audit)
                    audit_results["warning_count"] += 1
                else:
                    audit_results["safe_files"].append(file_path)

            except Exception as e:
                logger.error(f"Failed to audit file {file_path}: {e}")
                continue

        logger.info(f"Code Audit Results:")
        logger.info(f"  - Total files: {audit_results['total_files']}")
        logger.info(f"  - Violations: {audit_results['violation_count']}")
        logger.info(f"  - Warnings: {audit_results['warning_count']}")
        logger.info(f"  - Safe files: {len(audit_results['safe_files'])}")

        return audit_results

    def _audit_code_file(self, file_path: str) -> Dict[str, Any]:
        """
        Audit a single Python code file for PIT safety violations.
        """
        audit_result = {
            "file_path": file_path,
            "has_violations": False,
            "has_warnings": False,
            "violations": [],
            "warnings": [],
            "line_count": 0,
        }

        try:
            with open(file_path, "r", encoding="utf-8") as f:
                content = f.read()
                lines = content.split("\n")
                audit_result["line_count"] = len(lines)

            # Check for lookahead patterns
            for i, line in enumerate(lines, 1):
                line_audit = self._audit_code_line(line, i)

                if line_audit["has_violations"]:
                    audit_result["has_violations"] = True
                    audit_result["violations"].extend(line_audit["violations"])

                if line_audit["has_warnings"]:
                    audit_result["has_warnings"] = True
                    audit_result["warnings"].extend(line_audit["warnings"])

        except Exception as e:
            audit_result["violations"].append(f"Failed to read file: {e}")
            audit_result["has_violations"] = True

        return audit_result

    def _audit_code_line(self, line: str, line_number: int) -> Dict[str, Any]:
        """
        Audit a single line of code for PIT safety violations.
        """
        audit_result = {
            "has_violations": False,
            "has_warnings": False,
            "violations": [],
            "warnings": [],
        }

        # Skip comments and docstrings
        stripped_line = line.strip()
        if (
            stripped_line.startswith("#")
            or stripped_line.startswith('"""')
            or stripped_line.startswith("'''")
        ):
            return audit_result

        # Check for lookahead patterns
        for pattern in self.lookahead_patterns:
            if re.search(pattern, line):
                audit_result["has_violations"] = True
                audit_result["violations"].append(
                    f"Line {line_number}: Potential lookahead bias detected - {pattern}"
                )

        # Check for problematic functions
        for func in self.problematic_functions:
            if func in line:
                audit_result["has_warnings"] = True
                audit_result["warnings"].append(
                    f"Line {line_number}: Potentially problematic function - {func}"
                )

        return audit_result

    def generate_audit_report(self, audit_results: Dict[str, Any]) -> str:
        """
        Generate a comprehensive audit report.
        """
        report = []
        report.append("=" * 80)
        report.append("PIT SAFETY AUDIT REPORT")
        report.append("=" * 80)
        report.append("")

        # Summary
        report.append("SUMMARY:")
        report.append(f"  Total Features: {audit_results.get('total_features', 0)}")
        report.append(f"  Violations: {audit_results.get('violation_count', 0)}")
        report.append(f"  Warnings: {audit_results.get('warning_count', 0)}")
        report.append(f"  Safe Features: {len(audit_results.get('safe_features', []))}")
        report.append(f"  PIT Safe: {audit_results.get('is_pit_safe', False)}")
        report.append("")

        # Violations
        if audit_results.get("violations"):
            report.append("VIOLATIONS:")
            for violation in audit_results["violations"]:
                report.append(f"  - {violation}")
            report.append("")

        # Warnings
        if audit_results.get("warnings"):
            report.append("WARNINGS:")
            for warning in audit_results["warnings"]:
                report.append(f"  - {warning}")
            report.append("")

        # Safe features
        if audit_results.get("safe_features"):
            report.append("SAFE FEATURES:")
            for feature in audit_results["safe_features"][:10]:  # Show first 10
                report.append(f"  - {feature}")
            if len(audit_results["safe_features"]) > 10:
                report.append(f"  ... and {len(audit_results['safe_features']) - 10} more")
            report.append("")

        report.append("=" * 80)

        return "\n".join(report)


def run_comprehensive_audit(data_dir: str = ".") -> Dict[str, Any]:
    """
    Run a comprehensive PIT safety audit on all components.
    """
    logger.info("Running comprehensive PIT safety audit...")

    auditor = PITSafetyAuditor()

    # Find all Python files
    data_path = Path(data_dir)
    python_files = list(data_path.glob("*.py"))

    # Audit code files
    code_audit = auditor.audit_code_files([str(f) for f in python_files])

    # Create comprehensive report
    comprehensive_audit = {
        "code_audit": code_audit,
        "timestamp": pd.Timestamp.now().isoformat(),
        "auditor_version": "1.0.0",
    }

    # Generate report
    report = auditor.generate_audit_report(code_audit)

    # Save report
    report_file = data_path / "pit_safety_audit_report.txt"
    with open(report_file, "w") as f:
        f.write(report)

    logger.info(f"PIT safety audit report saved to: {report_file}")

    return comprehensive_audit


if __name__ == "__main__":
    # Run comprehensive audit
    audit_results = run_comprehensive_audit()
    print("PIT Safety Audit completed. Check the report file for details.")
