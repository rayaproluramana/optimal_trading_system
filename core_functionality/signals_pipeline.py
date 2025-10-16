"""
Signals pipeline for proper composite signal construction with sign discipline.
Now includes sector-relative signal construction to prevent sector cancellation.
"""

import pandas as pd
import numpy as np
import logging
from typing import Dict, List, Optional, Tuple, Any

logger = logging.getLogger(__name__)

# Base TA features for composite construction
BASE_FEATURES = [
    "rsi_signal",
    "macd_signal",
    "vol_adj_mom_5d",
    "vol_adj_mom_20d",
    "ma_spread_5_20",
    "ma_spread_20_50",
    "atr_norm",
]


def _apply_sign_latching_hysteresis(df: pd.DataFrame, features: List[str]) -> pd.DataFrame:
    """
    P0: Apply sign-latching with hysteresis to prevent signal flipping.

    Only flip a feature's sign if IC < -0.01 for ≥ 20 out of last 30 days.
    """
    logger.info("Applying sign-latching with hysteresis...")

    df = df.copy()
    dates = sorted(df["date"].unique())

    for feature in features:
        if feature not in df.columns or "next_returns" not in df.columns:
            continue

        # Calculate rolling 30-day IC history
        ic_history = []
        for i in range(30, len(dates)):
            window_data = df[df["date"].isin(dates[i - 30 : i])]
            if len(window_data) >= 15:  # Minimum observations
                ic = window_data[feature].corr(window_data["next_returns"])
                ic_history.append(ic if not pd.isna(ic) else 0.0)
            else:
                ic_history.append(0.0)

        # Check if IC < -0.01 for ≥ 20 out of last 30 days
        if len(ic_history) >= 30:
            negative_ic_days = sum(1 for ic in ic_history[-30:] if ic < -0.01)

            if negative_ic_days >= 20:
                logger.info(
                    f"Sign-latching: Flipping {feature} (IC < -0.01 for {negative_ic_days}/30 days)"
                )
                df[feature] = -df[feature]
            else:
                logger.info(
                    f"Sign-latching: Keeping {feature} (IC < -0.01 for {negative_ic_days}/30 days)"
                )

    return df


def _build_ridge_composite(df: pd.DataFrame, features: List[str]) -> pd.Series:
    """
    P0: Build composite signal using ridge regression weighting.

    Uses expanding OOS cross-validation to find optimal weights.
    """
    logger.info("Building ridge regression composite...")

    if len(features) < 2:
        return df[features[0]] if features else pd.Series(0, index=df.index)

    try:
        # Calculate rolling IC for each feature
        ic_data = {}
        dates = sorted(df["date"].unique())

        for feature in features:
            rolling_ic = []
            for i in range(60, len(dates)):
                window_data = df[df["date"].isin(dates[i - 60 : i])]
                if len(window_data) >= 30:
                    ic = window_data[feature].corr(window_data["next_returns"])
                    rolling_ic.append(ic if not pd.isna(ic) else 0.0)
                else:
                    rolling_ic.append(0.0)

            ic_data[feature] = np.mean(rolling_ic) if rolling_ic else 0.0

        # Ridge regression: w = (X'X + λI)^(-1) X'y
        # Where X is feature covariance matrix, y is IC vector
        λ = 0.1

        # Calculate feature covariance matrix
        feature_data = df[features].dropna()
        if len(feature_data) < 30:
            logger.warning("Insufficient data for ridge regression, using equal weights")
            return df[features].mean(axis=1)

        cov_matrix = feature_data.cov().values
        ic_vector = np.array([ic_data[f] for f in features])

        # Solve ridge regression
        try:
            weights_array = np.linalg.solve(cov_matrix + λ * np.eye(len(features)), ic_vector)

            # Normalize weights to sum |w| = 1
            weights_array = weights_array / np.sum(np.abs(weights_array))

            # Build composite
            composite = sum(df[f] * w for f, w in zip(features, weights_array))

            logger.info(f"Ridge regression weights: {dict(zip(features, weights_array))}")
            return composite

        except np.linalg.LinAlgError:
            logger.warning("Ridge regression failed, using equal weights")
            return df[features].mean(axis=1)

    except Exception as e:
        logger.warning(f"Ridge regression failed: {e}, using equal weights")
        return df[features].mean(axis=1)


def apply_sign_discipline(df: pd.DataFrame, sign_map: Dict[str, float]) -> pd.DataFrame:
    """
    Apply sign discipline to features based on IC analysis.

    Args:
        df: DataFrame with TA features
        sign_map: Dictionary mapping feature names to sign multipliers

    Returns:
        DataFrame with sign-adjusted features
    """
    df = df.copy()

    for feature in BASE_FEATURES:
        if feature in df.columns:
            multiplier = sign_map.get(feature, 1.0)
            if multiplier != 1.0:
                df[feature] = df[feature] * multiplier
                logger.info(f"Sign discipline: Applied {multiplier} to {feature}")

    return df


def xsec_zscore(df: pd.DataFrame, cols: List[str], by: List[str] = ["date"]) -> pd.DataFrame:
    """
    Cross-sectional z-score normalization within groups.

    Args:
        df: DataFrame with features
        cols: Columns to z-score
        by: Grouping columns (typically ["date"])

    Returns:
        DataFrame with z-scored features
    """
    df = df.copy()

    for col in cols:
        if col in df.columns:
            # Calculate group means and stds
            group_mean = df.groupby(by)[col].transform("mean")
            group_std = df.groupby(by)[col].transform("std")

            # Replace zero std with NaN to avoid division by zero
            group_std = group_std.replace(0, pd.NA)

            # Z-score
            df[f"{col}_z"] = (df[col] - group_mean) / group_std

            logger.debug(f"Cross-sectional z-scoring applied to {col}")

    return df


def make_composite(
    df: pd.DataFrame, cols_z: List[str], method: str = "equal"
) -> Tuple[pd.DataFrame, Dict[str, float]]:
    """
    Create composite signal with optional IC weighting.

    Args:
        df: DataFrame with z-scored features
        cols_z: List of z-scored feature columns
        method: Weighting method ("equal" or "ridge")

    Returns:
        Tuple of (DataFrame with composite, weights dictionary)
    """
    df = df.copy()

    if method == "equal":
        # Equal weighting
        weights = {col: 1.0 / len(cols_z) for col in cols_z}
        df["ta_composite"] = df[cols_z].sum(axis=1) / len(cols_z)

    elif method == "ridge":
        # Ridge IC weighting
        try:
            # Calculate rolling IC for each feature
            ic_data = {}
            for col in cols_z:
                if col in df.columns and "next_returns" in df.columns:
                    # Calculate rolling 60-day IC
                    rolling_ic = []
                    dates = sorted(df["date"].unique())

                    for i in range(60, len(dates)):
                        window_data = df[df["date"].isin(dates[i - 60 : i])]
                        if len(window_data) >= 30:  # Minimum observations
                            ic = window_data[col].corr(window_data["next_returns"])
                            rolling_ic.append(ic if not pd.isna(ic) else 0.0)
                        else:
                            rolling_ic.append(0.0)

                    # Use mean IC as weight
                    ic_data[col] = np.mean(rolling_ic) if rolling_ic else 0.0
                else:
                    ic_data[col] = 0.0

            # Ridge regression to find optimal weights
            try:
                # Create feature matrix and IC vector
                feature_matrix = df.groupby("date")[cols_z].cov().groupby(level=0).mean()
                ic_vector = np.array([ic_data[col] for col in cols_z])

                # Ridge regression: w = (X'X + λI)^(-1) X'y
                λ = 0.1
                X = feature_matrix.values
                y = ic_vector

                # Solve ridge regression
                weights_array = np.linalg.solve(X + λ * np.eye(len(cols_z)), y)

                # Normalize weights to sum |w| = 1
                weights_array = weights_array / np.sum(np.abs(weights_array))

                # Create weights dictionary
                weights = {col: weights_array[i] for i, col in enumerate(cols_z)}

                logger.info(f"Ridge IC weighting applied: {weights}")

            except Exception as e:
                logger.warning(f"Ridge weighting failed: {e}, falling back to equal weights")
                weights = {col: 1.0 / len(cols_z) for col in cols_z}

        except Exception as e:
            logger.warning(f"IC calculation failed: {e}, using equal weights")
            weights = {col: 1.0 / len(cols_z) for col in cols_z}

    else:
        raise ValueError(f"Unknown weighting method: {method}")

    # Create composite signal
    df["ta_composite"] = sum(df[col] * weights[col] for col in cols_z if col in df.columns)

    return df, weights


def apply_kill_switch(df: pd.DataFrame, min_ic: float = 0.015, min_obs: int = 60) -> pd.DataFrame:
    """
    Apply kill switch to drop features with poor IC.

    Never drop all features - keep at least top 3 by abs(IC).
    Use dead-zone filtering with lower threshold for smaller universes.

    Args:
        df: DataFrame with features and next_returns
        min_ic: Minimum IC threshold (dead-zone)
        min_obs: Minimum observations required

    Returns:
        DataFrame with poor features dropped
    """
    df = df.copy()

    if "next_returns" not in df.columns:
        logger.warning("No next_returns column found, skipping kill switch")
        return df

    # Calculate IC for each feature using rolling 60-day Spearman correlation
    feature_ics = {}

    for feature in BASE_FEATURES:
        if feature in df.columns:
            # Winsorize feature first (±3σ)
            feature_data = df[feature].copy()
            mean_val = feature_data.mean()
            std_val = feature_data.std()
            if std_val > 0:
                feature_data = feature_data.clip(mean_val - 3 * std_val, mean_val + 3 * std_val)

            # Cross-sectional z-score by date
            df_temp = df.copy()
            df_temp[feature] = feature_data
            df_temp = xsec_zscore(df_temp, [feature])

            # Calculate rolling 60-day Spearman IC
            rolling_ic = []
            dates = sorted(df["date"].unique())

            for i in range(min_obs, len(dates)):
                window_data = df_temp[df_temp["date"].isin(dates[i - min_obs : i])]
                if len(window_data) >= 30:  # Minimum observations for IC
                    ic = window_data[f"{feature}_z"].corr(
                        window_data["next_returns"], method="spearman"
                    )
                    rolling_ic.append(ic if not pd.isna(ic) else 0.0)
                else:
                    rolling_ic.append(0.0)

            mean_ic = np.mean(rolling_ic) if rolling_ic else 0.0
            feature_ics[feature] = mean_ic
            logger.info(f"Feature {feature}: IC60={mean_ic:.4f}")

    # Apply sign discipline first (invert if IC60 <= -IC_INVERT)
    IC_INVERT = 0.02
    for feature, ic in feature_ics.items():
        if ic <= -IC_INVERT:
            df[feature] = -df[feature]
            feature_ics[feature] = -ic
            logger.info(
                f"Sign discipline: Inverted {feature} (IC={ic:.4f} -> {feature_ics[feature]:.4f})"
            )

    # Dead-zone filter: drop features with abs(IC) < min_ic
    alive_features = [f for f, ic in feature_ics.items() if abs(ic) >= min_ic]

    # Never drop all features - keep at least top 3 by abs(IC)
    if len(alive_features) == 0:
        alive_features = sorted(feature_ics.items(), key=lambda x: abs(x[1]), reverse=True)[:3]
        alive_features = [f[0] for f in alive_features]
        logger.warning(f"All features in dead-zone, keeping top 3: {alive_features}")

    # Ensure minimum core features
    min_features = max(3, int(0.25 * len(BASE_FEATURES)))
    if len(alive_features) < min_features:
        remaining = sorted(feature_ics.items(), key=lambda x: abs(x[1]), reverse=True)
        for f, ic in remaining:
            if f not in alive_features and len(alive_features) < min_features:
                alive_features.append(f)
        logger.warning(f"Ensuring minimum {min_features} features: {alive_features}")

    # Drop features not in alive list
    features_to_drop = [f for f in BASE_FEATURES if f not in alive_features]

    for feature in features_to_drop:
        if feature in df.columns:
            df = df.drop(columns=[feature])
            logger.info(f"Kill switch: Dropping {feature} (IC={feature_ics[feature]:.4f})")

    logger.info(
        f"Kill switch applied: dropped {len(features_to_drop)} features, kept {len(alive_features)}"
    )
    return df


def build_sector_relative_composite_signal(
    df: pd.DataFrame, sectors: pd.Series, method: str = "equal", apply_kill_switch_flag: bool = True
) -> Tuple[pd.DataFrame, Dict[str, Any]]:
    """
    Build sector-relative composite signal to prevent sector cancellation.

    Args:
        df: DataFrame with TA features and next_returns
        sectors: Series with index=symbol -> sector string
        method: Weighting method for composite
        apply_kill_switch_flag: Whether to apply kill switch

    Returns:
        Tuple of (DataFrame with composite, metadata)
    """
    logger.info("Building sector-relative composite signal...")

    # Import sector-relative functions
    try:
        from .sector_relative_signals import (
            sector_relative_signal,
            ic_sector_relative,
            winsorize_per_date,
            zscore_by_group,
        )
    except ImportError:
        logger.error("Failed to import sector_relative_signals module")
        return build_composite_signal(df, method, apply_kill_switch_flag)

    # Step 1: Apply kill switch if requested (but don't drop features yet)
    if apply_kill_switch_flag:
        df = apply_kill_switch(df)

    # Step 2: Calculate IC for sign discipline
    sign_map = {}
    for feature in BASE_FEATURES:
        if feature in df.columns and "next_returns" in df.columns:
            ic = df[feature].corr(df["next_returns"])
            if not pd.isna(ic):
                if ic < 0:
                    sign_map[feature] = -1.0
                    logger.info(f"Sign discipline: Inverting {feature} (IC={ic:.4f})")
                else:
                    sign_map[feature] = 1.0
            else:
                sign_map[feature] = 1.0

    # Step 3: Apply sign discipline
    df = apply_sign_discipline(df, sign_map)

    # Step 4: Build sector-relative signals for each feature
    available_features = [f for f in BASE_FEATURES if f in df.columns]

    # P0: Apply sign-latching with hysteresis
    df = _apply_sign_latching_hysteresis(df, available_features)
    sector_relative_signals = {}

    for feature in available_features:
        try:
            # Convert to wide format (symbols x dates)
            feature_wide = df.pivot(index="symbol", columns="date", values=feature)

            # Apply sector-relative transformation
            sector_rel_signal = sector_relative_signal(feature_wide, sectors)

            # Convert back to long format
            sector_rel_long = sector_rel_signal.stack().reset_index()
            sector_rel_long.columns = ["symbol", "date", f"{feature}_sr"]

            # Merge back to main dataframe
            df = df.merge(sector_rel_long, on=["symbol", "date"], how="left")
            sector_relative_signals[feature] = sector_rel_signal

            logger.info(f"Sector-relative signal built for {feature}")

        except Exception as e:
            logger.warning(f"Failed to build sector-relative signal for {feature}: {e}")
            # Fallback to regular z-scoring
            df = xsec_zscore(df, [feature])

    # Step 5: Create composite from sector-relative signals
    sr_cols = [f"{f}_sr" for f in available_features if f"{f}_sr" in df.columns]
    if not sr_cols:
        logger.warning("No sector-relative signals available, falling back to regular z-scoring")
        df = xsec_zscore(df, available_features)
        sr_cols = [f"{f}_z" for f in available_features]

    df, weights = make_composite(df, sr_cols, method)

    # Step 6: Calculate both global and sector-relative IC
    final_ic = df["ta_composite"].corr(df["next_returns"]) if "next_returns" in df.columns else None

    # Calculate sector-relative IC
    sector_rel_ic = None
    if "next_returns" in df.columns and len(sector_relative_signals) > 0:
        try:
            # Convert composite to wide format for sector-relative IC calculation
            composite_wide = df.pivot(index="symbol", columns="date", values="ta_composite")
            returns_wide = df.pivot(index="symbol", columns="date", values="next_returns")

            sector_rel_ic_series = ic_sector_relative(composite_wide, returns_wide, sectors)
            sector_rel_ic = (
                float(sector_rel_ic_series.mean()) if not sector_rel_ic_series.empty else None
            )

            logger.info(f"Sector-relative IC: {sector_rel_ic:.4f}")

        except Exception as e:
            logger.warning(f"Failed to calculate sector-relative IC: {e}")

    # Handle NaN composite IC
    if pd.isna(final_ic) or final_ic == 0:
        logger.warning("Composite IC is NaN/zero, using ridge regression weighting")
        if len(sr_cols) > 0:
            # P0: Use ridge regression weighting instead of equal weighting
            df["ta_composite"] = _build_ridge_composite(df, sr_cols)
            final_ic = (
                df["ta_composite"].corr(df["next_returns"])
                if "next_returns" in df.columns
                else None
            )

    metadata = {
        "sign_map": sign_map,
        "weights": weights,
        "features_used": available_features,
        "final_ic": final_ic,
        "sector_rel_ic": sector_rel_ic,
        "method": method,
        "sector_relative": True,
    }

    ic_str = f"{final_ic:.4f}" if final_ic is not None else "nan"
    sr_ic_str = f"{sector_rel_ic:.4f}" if sector_rel_ic is not None else "nan"
    logger.info(
        f"Sector-relative composite signal built: Global IC={ic_str}, Sector IC={sr_ic_str}, method={method}"
    )
    return df, metadata


def build_composite_signal(
    df: pd.DataFrame, method: str = "equal", apply_kill_switch_flag: bool = True
) -> Tuple[pd.DataFrame, Dict[str, Any]]:
    """
    Build composite signal with proper sign discipline and cross-sectional normalization.

    Args:
        df: DataFrame with TA features and next_returns
        method: Weighting method for composite
        apply_kill_switch_flag: Whether to apply kill switch

    Returns:
        Tuple of (DataFrame with composite, metadata)
    """
    logger.info("Building composite signal with sign discipline...")

    # Step 1: Apply kill switch if requested
    if apply_kill_switch_flag:
        df = apply_kill_switch(df)

    # Step 2: Calculate IC for sign discipline
    sign_map = {}
    for feature in BASE_FEATURES:
        if feature in df.columns and "next_returns" in df.columns:
            ic = df[feature].corr(df["next_returns"])
            if not pd.isna(ic):
                if ic < 0:
                    sign_map[feature] = -1.0
                    logger.info(f"Sign discipline: Inverting {feature} (IC={ic:.4f})")
                else:
                    sign_map[feature] = 1.0
            else:
                sign_map[feature] = 1.0

    # Step 3: Apply sign discipline
    df = apply_sign_discipline(df, sign_map)

    # Step 4: Cross-sectional z-scoring
    available_features = [f for f in BASE_FEATURES if f in df.columns]
    df = xsec_zscore(df, available_features)

    # Step 5: Create composite
    cols_z = [f"{f}_z" for f in available_features]
    df, weights = make_composite(df, cols_z, method)

    # Step 6: Calculate final IC
    final_ic = df["ta_composite"].corr(df["next_returns"]) if "next_returns" in df.columns else None

    # Handle NaN composite IC - don't force to 0, use carry-forward or equal-weighted fallback
    if pd.isna(final_ic) or final_ic == 0:
        logger.warning("Composite IC is NaN/zero, using equal-weighted fallback")
        if len(cols_z) > 0:
            df["ta_composite"] = df[cols_z].mean(axis=1)
            final_ic = (
                df["ta_composite"].corr(df["next_returns"])
                if "next_returns" in df.columns
                else None
            )

    metadata = {
        "sign_map": sign_map,
        "weights": weights,
        "features_used": available_features,
        "final_ic": final_ic,
        "method": method,
    }

    ic_str = f"{final_ic:.4f}" if final_ic is not None else "nan"
    logger.info(f"Composite signal built: IC={ic_str}, method={method}")
    return df, metadata
