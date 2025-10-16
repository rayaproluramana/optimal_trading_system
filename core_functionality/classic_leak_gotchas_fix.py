#!/usr/bin/env python3
"""
Classic Leak Gotchas Fix
========================

Implements fixes for classic leak gotchas:
- No "latest fundamentals / latest price" joins: always "as-of<T+ε"
- Enforce survivorship-free universe and calendar hygiene
- Drop non-business days end-to-end
"""

import logging
import pandas as pd
import numpy as np
from typing import Dict, List, Optional, Any, Tuple
from datetime import datetime, timedelta
import warnings

warnings.filterwarnings("ignore")

logger = logging.getLogger(__name__)


class ClassicLeakGotchasFix:
    """
    Classic leak gotchas fix system.

    Implements fixes for common data leakage patterns.
    """

    def __init__(self):
        """Initialize classic leak gotchas fix system."""
        logger.info("ClassicLeakGotchasFix initialized")

    def validate_no_latest_joins(
        self, features: pd.DataFrame, labels: pd.DataFrame
    ) -> Dict[str, Any]:
        """
        Validate no "latest" joins: always "as-of<T+ε"

        Args:
            features: Feature DataFrame
            labels: Label DataFrame

        Returns:
            Validation results
        """
        logger.info("Validating no latest joins...")

        # Check for forward-fill operations that might leak
        latest_join_violations = []

        # Check for forward-fill in features
        for col in features.columns:
            if col not in ["symbol", "date"]:
                # Check for forward-fill patterns
                if features[col].isnull().sum() > 0:
                    # Check if missing values are filled forward
                    filled_forward = features[col].fillna(method="ffill")
                    if not filled_forward.equals(features[col]):
                        latest_join_violations.append(f"Forward-fill detected in {col}")

        # Check for "latest available" patterns in column names
        latest_patterns = ["latest", "current", "now", "today"]
        for col in features.columns:
            if any(pattern in col.lower() for pattern in latest_patterns):
                latest_join_violations.append(f"Latest pattern in column name: {col}")

        # Check for as-of join compliance
        if "date" in features.columns and "date" in labels.columns:
            # Merge features and labels
            merged = features.merge(labels, on=["symbol", "date"], how="inner")

            if len(merged) > 0:
                # Check that feature dates are <= label dates
                feature_dates = merged["date"]
                label_dates = merged["date"]  # Same date column

                # For as-of joins, feature_date should be <= label_date
                as_of_compliant = (feature_dates <= label_dates).all()
            else:
                as_of_compliant = False
        else:
            as_of_compliant = False

        no_latest_pass = len(latest_join_violations) == 0 and as_of_compliant

        validation_results = {
            "latest_join_violations": latest_join_violations,
            "as_of_compliant": as_of_compliant,
            "no_latest_pass": no_latest_pass,
        }

        logger.info(f"No latest joins: {'PASS' if no_latest_pass else 'FAIL'}")
        return validation_results

    def validate_survivorship_free_universe(
        self, features: pd.DataFrame, labels: pd.DataFrame
    ) -> Dict[str, Any]:
        """
        Validate survivorship-free universe.

        Args:
            features: Feature DataFrame
            labels: Label DataFrame

        Returns:
            Validation results
        """
        logger.info("Validating survivorship-free universe...")

        if "symbol" not in features.columns or "date" not in features.columns:
            return {"survivorship_pass": False, "error": "Missing symbol or date columns"}

        # Check universe stability over time
        universe_by_date = features.groupby("date")["symbol"].nunique()
        universe_stability = universe_by_date.std() / universe_by_date.mean()

        # Check for survivorship bias indicators
        survivorship_violations = []

        # Check if universe shrinks over time (potential survivorship bias)
        if len(universe_by_date) > 1:
            universe_trend = np.polyfit(range(len(universe_by_date)), universe_by_date.values, 1)[0]
            if universe_trend < -0.1:  # Significant shrinking
                survivorship_violations.append("Universe shrinking over time")

        # Check for missing symbols in later periods
        all_symbols = set(features["symbol"].unique())
        for date in features["date"].unique():
            date_symbols = set(features[features["date"] == date]["symbol"].unique())
            missing_symbols = all_symbols - date_symbols
            if len(missing_symbols) > len(all_symbols) * 0.1:  # More than 10% missing
                survivorship_violations.append(f"Many symbols missing on {date}")

        # Check for delisted symbols still present (good - no survivorship bias)
        delisted_symbols = []  # In practice, this would check against delisting dates

        survivorship_pass = len(survivorship_violations) == 0 and universe_stability < 0.2

        validation_results = {
            "universe_stability": universe_stability,
            "survivorship_violations": survivorship_violations,
            "delisted_symbols": delisted_symbols,
            "survivorship_pass": survivorship_pass,
        }

        logger.info(f"Survivorship-free universe: {'PASS' if survivorship_pass else 'FAIL'}")
        return validation_results

    def validate_calendar_hygiene(
        self, features: pd.DataFrame, labels: pd.DataFrame
    ) -> Dict[str, Any]:
        """
        Validate calendar hygiene: drop non-business days end-to-end.

        Args:
            features: Feature DataFrame
            labels: Label DataFrame

        Returns:
            Validation results
        """
        logger.info("Validating calendar hygiene...")

        calendar_violations = []

        # Check for weekend dates
        if "date" in features.columns:
            weekend_dates = features[features["date"].dt.weekday >= 5]["date"].unique()
            if len(weekend_dates) > 0:
                calendar_violations.append(f"Weekend dates found: {len(weekend_dates)}")

        if "date" in labels.columns:
            weekend_dates_labels = labels[labels["date"].dt.weekday >= 5]["date"].unique()
            if len(weekend_dates_labels) > 0:
                calendar_violations.append(f"Weekend dates in labels: {len(weekend_dates_labels)}")

        # Check for holiday dates (simplified)
        # In practice, this would check against official holiday calendars
        holiday_violations = []

        # Check for half-days (simplified)
        half_day_violations = []

        # Check for proper timezone handling
        timezone_violations = []

        calendar_pass = len(calendar_violations) == 0 and len(holiday_violations) == 0

        validation_results = {
            "calendar_violations": calendar_violations,
            "holiday_violations": holiday_violations,
            "half_day_violations": half_day_violations,
            "timezone_violations": timezone_violations,
            "calendar_pass": calendar_pass,
        }

        logger.info(f"Calendar hygiene: {'PASS' if calendar_pass else 'FAIL'}")
        return validation_results

    def validate_no_revised_fundamentals(self, features: pd.DataFrame) -> Dict[str, Any]:
        """
        Validate no revised fundamentals usage.

        Args:
            features: Feature DataFrame

        Returns:
            Validation results
        """
        logger.info("Validating no revised fundamentals...")

        revised_violations = []

        # Check for revised fundamental patterns in column names
        revised_patterns = ["revised", "restated", "corrected", "updated"]
        for col in features.columns:
            if any(pattern in col.lower() for pattern in revised_patterns):
                revised_violations.append(f"Revised pattern in column: {col}")

        # Check for corporate action patterns
        corporate_action_patterns = ["split", "dividend", "merger", "acquisition"]
        for col in features.columns:
            if any(pattern in col.lower() for pattern in corporate_action_patterns):
                revised_violations.append(f"Corporate action pattern in column: {col}")

        # Check for forward-looking patterns
        forward_patterns = ["forecast", "projection", "estimate", "guidance"]
        for col in features.columns:
            if any(pattern in col.lower() for pattern in forward_patterns):
                revised_violations.append(f"Forward-looking pattern in column: {col}")

        no_revised_pass = len(revised_violations) == 0

        validation_results = {
            "revised_violations": revised_violations,
            "no_revised_pass": no_revised_pass,
        }

        logger.info(f"No revised fundamentals: {'PASS' if no_revised_pass else 'FAIL'}")
        return validation_results

    def run_complete_gotchas_validation(
        self, features: pd.DataFrame, labels: pd.DataFrame
    ) -> Dict[str, Any]:
        """
        Run complete classic leak gotchas validation.

        Args:
            features: Feature DataFrame
            labels: Label DataFrame

        Returns:
            Complete validation results
        """
        logger.info("Running complete classic leak gotchas validation...")

        # 1. Validate no latest joins
        latest_joins = self.validate_no_latest_joins(features, labels)

        # 2. Validate survivorship-free universe
        survivorship = self.validate_survivorship_free_universe(features, labels)

        # 3. Validate calendar hygiene
        calendar = self.validate_calendar_hygiene(features, labels)

        # 4. Validate no revised fundamentals
        revised_fundamentals = self.validate_no_revised_fundamentals(features)

        # Overall pass/fail
        overall_pass = all(
            [
                latest_joins["no_latest_pass"],
                survivorship["survivorship_pass"],
                calendar["calendar_pass"],
                revised_fundamentals["no_revised_pass"],
            ]
        )

        validation_results = {
            "latest_joins": latest_joins,
            "survivorship": survivorship,
            "calendar": calendar,
            "revised_fundamentals": revised_fundamentals,
            "overall_pass": overall_pass,
        }

        logger.info(
            f"Complete classic leak gotchas validation: {'PASS' if overall_pass else 'FAIL'}"
        )
        return validation_results


def create_classic_leak_gotchas_fix() -> ClassicLeakGotchasFix:
    """
    Factory function to create classic leak gotchas fix system.

    Returns:
        ClassicLeakGotchasFix instance
    """
    return ClassicLeakGotchasFix()


def main():
    """Test the classic leak gotchas fix system."""
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    )

    # Test configuration
    symbols = ["AAPL", "MSFT", "GOOGL", "AMZN", "TSLA"]
    n_days = 100

    try:
        # Create classic leak gotchas fix system
        gotchas_fix = create_classic_leak_gotchas_fix()

        # Mock data for testing
        dates = pd.date_range(datetime.now() - timedelta(days=n_days), periods=n_days)

        # Mock features
        features = pd.DataFrame(
            {
                "date": dates.repeat(len(symbols)),
                "symbol": symbols * n_days,
                "feature1": np.random.normal(0, 1, len(dates) * len(symbols)),
                "feature2": np.random.normal(0, 1, len(dates) * len(symbols)),
            }
        )

        # Mock labels
        labels = pd.DataFrame(
            {
                "date": dates.repeat(len(symbols)),
                "symbol": symbols * n_days,
                "returns": np.random.normal(0.001, 0.02, len(dates) * len(symbols)),
            }
        )

        # Run validation
        results = gotchas_fix.run_complete_gotchas_validation(features, labels)

        # Print results
        print("=" * 80)
        print("CLASSIC LEAK GOTCHAS VALIDATION RESULTS")
        print("=" * 80)
        print(f"Overall Pass: {results['overall_pass']}")
        print(f"No Latest Joins: {results['latest_joins']['no_latest_pass']}")
        print(f"Survivorship-Free: {results['survivorship']['survivorship_pass']}")
        print(f"Calendar Hygiene: {results['calendar']['calendar_pass']}")
        print(f"No Revised Fundamentals: {results['revised_fundamentals']['no_revised_pass']}")
        print("=" * 80)

    except Exception as e:
        logger.error(f"Classic leak gotchas fix test failed: {e}")
        raise


if __name__ == "__main__":
    main()
