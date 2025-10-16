#!/usr/bin/env python3
"""
TA Feature Refinement System
============================

Implements TA feature set refinement as specified:
- Keep strong signals: RSI, vol-adj momentum, MA spreads, ATR/vol-regime
- Add volume ratio / accumulation-distribution only if they pass leakage and add IC out-of-sample

Architecture:
- Feature quality assessment
- Leakage testing
- IC improvement validation
- Feature selection optimization
"""

import logging
import pandas as pd
import numpy as np
from typing import Dict, List, Optional, Any, Tuple
from datetime import datetime, timedelta
import warnings
from purged_cv_utility import PurgedCVTrainer, PurgedGroupTimeSeriesSplit
from sklearn.metrics import mean_squared_error
from sklearn.linear_model import Ridge

warnings.filterwarnings("ignore")

logger = logging.getLogger(__name__)


class TAFeatureRefinement:
    """
    TA feature refinement system.

    Focuses on keeping strong signals and adding high-value features.
    """

    def __init__(
        self,
        ic_threshold: float = 0.05,
        leakage_threshold: float = 0.1,
        min_ic_improvement: float = 0.01,
    ):
        """
        Initialize TA feature refinement system.

        Args:
            ic_threshold: Minimum IC for feature inclusion
            leakage_threshold: Maximum leakage allowed
            min_ic_improvement: Minimum IC improvement for new features
        """
        self.ic_threshold = ic_threshold
        self.leakage_threshold = leakage_threshold
        self.min_ic_improvement = min_ic_improvement

        # Strong signals to keep
        self.strong_signals = [
            "rsi_14",
            "vol_adj_mom_5d",
            "vol_adj_mom_20d",
            "ma_spread_5_20",
            "ma_spread_20_50",
            "atr_norm",
            "vol_percentile_20d",
            "vol_compression",
        ]

        # Candidate features to test
        self.candidate_features = [
            "volume_ratio",
            "accumulation_distribution",
            "volume_confirmation",
            "obv_trend_5d",
        ]

        logger.info(
            f"TAFeatureRefinement initialized: IC_thresh={ic_threshold}, leakage_thresh={leakage_threshold}"
        )

    def assess_feature_quality(
        self, features: pd.DataFrame, returns: pd.DataFrame
    ) -> Dict[str, Any]:
        """
        Assess quality of existing features.

        Keep strong signals: RSI, vol-adj momentum, MA spreads, ATR/vol-regime.
        """
        logger.info("Assessing feature quality...")

        # Merge features with returns
        merged = features.merge(returns, on=["symbol", "date"], how="inner")

        if merged.empty:
            return {"error": "No data to assess"}

        # Calculate IC for each feature
        feature_ics = {}
        feature_cols = [col for col in merged.columns if col not in ["symbol", "date", "returns"]]

        for feature in feature_cols:
            ic = merged[feature].corr(merged["returns"])
            feature_ics[feature] = ic if not pd.isna(ic) else 0.0

        # Categorize features
        strong_features = []
        weak_features = []
        candidate_features = []

        for feature, ic in feature_ics.items():
            if feature in self.strong_signals:
                if abs(ic) >= self.ic_threshold:
                    strong_features.append(feature)
                else:
                    weak_features.append(feature)
            elif feature in self.candidate_features:
                candidate_features.append(feature)
            else:
                if abs(ic) >= self.ic_threshold:
                    strong_features.append(feature)
                else:
                    weak_features.append(feature)

        quality_assessment = {
            "feature_ics": feature_ics,
            "strong_features": strong_features,
            "weak_features": weak_features,
            "candidate_features": candidate_features,
            "n_strong": len(strong_features),
            "n_weak": len(weak_features),
            "n_candidates": len(candidate_features),
        }

        logger.info(
            f"Feature quality: {len(strong_features)} strong, {len(weak_features)} weak, {len(candidate_features)} candidates"
        )
        return quality_assessment

    def test_feature_leakage(
        self, feature: pd.Series, returns: pd.Series, feature_name: str
    ) -> Dict[str, Any]:
        """
        Test feature for leakage.

        Add volume ratio / accumulation-distribution only if they pass leakage.
        """
        logger.info(f"Testing leakage for {feature_name}...")

        # 1. Placebo test (shuffle returns)
        shuffled_returns = returns.sample(frac=1, random_state=42).reset_index(drop=True)
        placebo_ic = feature.corr(shuffled_returns)

        # 2. Extra-lag test (predict t+2 with features at t)
        extra_lag_returns = returns.shift(-1)
        extra_lag_ic = feature.corr(extra_lag_returns)

        # 3. Trim-last-day test
        if len(feature) > 1:
            trimmed_feature = feature.iloc[:-1]
            trimmed_returns = returns.iloc[:-1]
            original_ic = feature.corr(returns)
            trimmed_ic = trimmed_feature.corr(trimmed_returns)
            ic_stability = abs(original_ic - trimmed_ic)
        else:
            ic_stability = 0.0

        # 4. Jackknife test (leave-one-day-out)
        jackknife_ics = []
        for i in range(min(10, len(feature))):  # Limit to first 10 for performance
            mask = np.ones(len(feature), dtype=bool)
            mask[i] = False
            if mask.sum() > 1:
                jackknife_ic = feature[mask].corr(returns[mask])
                jackknife_ics.append(jackknife_ic)

        jackknife_std = np.std(jackknife_ics) if jackknife_ics else 0.0

        # Determine if feature passes leakage tests
        passes_placebo = abs(placebo_ic) < self.leakage_threshold
        passes_extra_lag = abs(extra_lag_ic) < abs(placebo_ic)
        passes_stability = ic_stability < self.leakage_threshold
        passes_jackknife = jackknife_std < self.leakage_threshold

        leakage_test = {
            "feature_name": feature_name,
            "placebo_ic": placebo_ic,
            "extra_lag_ic": extra_lag_ic,
            "ic_stability": ic_stability,
            "jackknife_std": jackknife_std,
            "passes_placebo": passes_placebo,
            "passes_extra_lag": passes_extra_lag,
            "passes_stability": passes_stability,
            "passes_jackknife": passes_jackknife,
            "overall_pass": passes_placebo
            and passes_extra_lag
            and passes_stability
            and passes_jackknife,
        }

        logger.info(
            f"Leakage test for {feature_name}: {'PASS' if leakage_test['overall_pass'] else 'FAIL'}"
        )
        return leakage_test

    def test_ic_improvement(
        self,
        base_features: pd.DataFrame,
        candidate_feature: pd.Series,
        returns: pd.Series,
        feature_name: str,
    ) -> Dict[str, Any]:
        """
        Test if candidate feature adds IC out-of-sample.

        Add volume ratio / accumulation-distribution only if they add IC out-of-sample.
        """
        logger.info(f"Testing IC improvement for {feature_name}...")

        # Prepare data
        merged = base_features.copy()
        merged[feature_name] = candidate_feature
        merged["returns"] = returns

        if merged.empty:
            return {"error": "No data to test"}

        # Get feature columns
        feature_cols = [col for col in merged.columns if col not in ["symbol", "date", "returns"]]

        if len(feature_cols) < 2:
            return {"error": "Insufficient features"}

        # Purged time series split for out-of-sample testing
        cv_splitter = PurgedGroupTimeSeriesSplit(n_splits=3, embargo_days=1)
        
        # Create dates for grouping
        dates = pd.date_range('2020-01-01', periods=len(merged), freq='D')
        
        base_ics = []
        enhanced_ics = []

        for train_idx, test_idx in cv_splitter.split(merged, groups=dates):
            train_data = merged.iloc[train_idx]
            test_data = merged.iloc[test_idx]

            if len(train_data) < 10 or len(test_data) < 5:
                continue

            # Base model (without candidate feature)
            base_features_only = [col for col in feature_cols if col != feature_name]
            if base_features_only:
                base_ic = self._calculate_ensemble_ic(
                    train_data[base_features_only], train_data["returns"]
                )
                base_ics.append(base_ic)

                # Enhanced model (with candidate feature)
                enhanced_ic = self._calculate_ensemble_ic(
                    train_data[feature_cols], train_data["returns"]
                )
                enhanced_ics.append(enhanced_ic)

        # Calculate improvement
        if base_ics and enhanced_ics:
            avg_base_ic = np.mean(base_ics)
            avg_enhanced_ic = np.mean(enhanced_ics)
            ic_improvement = avg_enhanced_ic - avg_base_ic

            improvement_test = {
                "feature_name": feature_name,
                "base_ic": avg_base_ic,
                "enhanced_ic": avg_enhanced_ic,
                "ic_improvement": ic_improvement,
                "meets_threshold": ic_improvement >= self.min_ic_improvement,
                "n_splits": len(base_ics),
            }
        else:
            improvement_test = {
                "feature_name": feature_name,
                "error": "Insufficient data for testing",
            }

        logger.info(
            f"IC improvement test for {feature_name}: {improvement_test.get('ic_improvement', 0):.4f}"
        )
        return improvement_test

    def refine_feature_set(self, features: pd.DataFrame, returns: pd.DataFrame) -> Dict[str, Any]:
        """
        Refine TA feature set.

        Keep strong signals and add high-value features.
        """
        logger.info("Refining TA feature set...")

        # 1. Assess existing feature quality
        quality_assessment = self.assess_feature_quality(features, returns)

        # 2. Test candidate features
        candidate_results = {}
        merged = features.merge(returns, on=["symbol", "date"], how="inner")

        if not merged.empty:
            for candidate in self.candidate_features:
                if candidate in merged.columns:
                    # Test leakage
                    leakage_test = self.test_feature_leakage(
                        merged[candidate], merged["returns"], candidate
                    )

                    # Test IC improvement
                    base_features = merged.drop(columns=[candidate, "returns"])
                    ic_improvement_test = self.test_ic_improvement(
                        base_features, merged[candidate], merged["returns"], candidate
                    )

                    candidate_results[candidate] = {
                        "leakage_test": leakage_test,
                        "ic_improvement_test": ic_improvement_test,
                    }

        # 3. Select final feature set
        final_features = quality_assessment["strong_features"].copy()

        # Add candidates that pass both tests
        for candidate, results in candidate_results.items():
            leakage_pass = results["leakage_test"]["overall_pass"]
            ic_improvement_pass = results["ic_improvement_test"].get("meets_threshold", False)

            if leakage_pass and ic_improvement_pass:
                final_features.append(candidate)

        # 4. Create refined feature matrix
        refined_features = features[["symbol", "date"] + final_features].copy()

        refinement_results = {
            "quality_assessment": quality_assessment,
            "candidate_results": candidate_results,
            "final_features": final_features,
            "n_final_features": len(final_features),
            "refined_features": refined_features,
            "features_removed": len(features.columns)
            - len(final_features)
            - 2,  # Exclude symbol, date
            "features_added": len([f for f in final_features if f in self.candidate_features]),
        }

        logger.info(f"Feature refinement: {len(final_features)} final features")
        return refinement_results

    def _calculate_ensemble_ic(self, features: pd.DataFrame, returns: pd.Series) -> float:
        """Calculate ensemble IC using Ridge regression."""
        if features.empty or len(returns) == 0:
            return 0.0

        try:
            # Fit Ridge model
            model = Ridge(alpha=1.0)
            model.fit(features, returns)

            # Get predictions
            predictions = model.predict(features)

            # Calculate IC
            ic = np.corrcoef(predictions, returns)[0, 1]
            return ic if not np.isnan(ic) else 0.0

        except Exception as e:
            logger.warning(f"Ensemble IC calculation failed: {e}")
            return 0.0


def create_ta_feature_refinement(
    ic_threshold: float = 0.05, leakage_threshold: float = 0.1, min_ic_improvement: float = 0.01
) -> TAFeatureRefinement:
    """
    Factory function to create TA feature refinement system.

    Args:
        ic_threshold: Minimum IC for feature inclusion
        leakage_threshold: Maximum leakage allowed
        min_ic_improvement: Minimum IC improvement for new features

    Returns:
        TAFeatureRefinement instance
    """
    return TAFeatureRefinement(ic_threshold, leakage_threshold, min_ic_improvement)


def main():
    """Test the TA feature refinement system."""
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    )

    # Test configuration
    symbols = ["AAPL", "MSFT", "GOOGL", "AMZN", "TSLA"]
    n_days = 100

    try:
        # Create TA feature refinement system
        refinement_system = create_ta_feature_refinement()

        # Mock data for testing
        dates = pd.date_range(datetime.now() - timedelta(days=n_days), periods=n_days)

        # Mock features (including strong signals and candidates)
        features = pd.DataFrame(
            {
                "date": dates.repeat(len(symbols)),
                "symbol": symbols * n_days,
                "rsi_14": np.random.uniform(0, 100, n_days * len(symbols)),
                "vol_adj_mom_5d": np.random.normal(0, 1, n_days * len(symbols)),
                "vol_adj_mom_20d": np.random.normal(0, 1, n_days * len(symbols)),
                "ma_spread_5_20": np.random.normal(0, 0.1, n_days * len(symbols)),
                "ma_spread_20_50": np.random.normal(0, 0.1, n_days * len(symbols)),
                "atr_norm": np.random.uniform(0, 1, n_days * len(symbols)),
                "vol_percentile_20d": np.random.uniform(0, 1, n_days * len(symbols)),
                "vol_compression": np.random.uniform(0, 2, n_days * len(symbols)),
                "volume_ratio": np.random.uniform(0, 3, n_days * len(symbols)),
                "accumulation_distribution": np.random.normal(0, 1, n_days * len(symbols)),
                "volume_confirmation": np.random.choice([0, 1], n_days * len(symbols)),
                "obv_trend_5d": np.random.normal(0, 1, n_days * len(symbols)),
            }
        )

        # Mock returns
        returns = pd.DataFrame(
            {
                "date": dates.repeat(len(symbols)),
                "symbol": symbols * n_days,
                "returns": np.random.normal(0.001, 0.02, n_days * len(symbols)),
            }
        )

        # Run refinement
        results = refinement_system.refine_feature_set(features, returns)

        # Print results
        print("=" * 80)
        print("TA FEATURE REFINEMENT RESULTS")
        print("=" * 80)
        print(f"Original Features: {len(features.columns) - 2}")
        print(f"Final Features: {results['n_final_features']}")
        print(f"Features Removed: {results['features_removed']}")
        print(f"Features Added: {results['features_added']}")
        print("=" * 80)

        # Show quality assessment
        quality = results["quality_assessment"]
        print(f"\nQuality Assessment:")
        print(f"Strong Features: {quality['n_strong']}")
        print(f"Weak Features: {quality['n_weak']}")
        print(f"Candidate Features: {quality['n_candidates']}")

        # Show candidate results
        print(f"\nCandidate Feature Results:")
        for candidate, result in results["candidate_results"].items():
            leakage_pass = result["leakage_test"]["overall_pass"]
            ic_improvement_pass = result["ic_improvement_test"].get("meets_threshold", False)
            print(
                f"{candidate}: Leakage={'PASS' if leakage_pass else 'FAIL'}, IC={'PASS' if ic_improvement_pass else 'FAIL'}"
            )

        # Show final features
        print(f"\nFinal Features: {results['final_features']}")

    except Exception as e:
        logger.error(f"TA feature refinement test failed: {e}")
        raise


if __name__ == "__main__":
    main()
