"""
Sector-relative signal pipeline to prevent sector cancellation.

This module implements:
1. Winsorization per date
2. Sector-relative z-scoring
3. Sector demeaning
4. Hierarchical portfolio construction with sector quotas
"""

import numpy as np
import pandas as pd
from scipy.stats import spearmanr
import logging
import json
from pathlib import Path

logger = logging.getLogger(__name__)


def rolling_ic(
    feature_wide: pd.DataFrame, fwdret_wide: pd.DataFrame, window: int = 60
) -> pd.Series:
    """
    Calculate rolling mean IC per feature (compute per date cross-section).

    Args:
        feature_wide: DataFrame with index=ticker, columns=dates
        fwdret_wide: DataFrame with index=ticker, columns=dates (forward returns)
        window: Rolling window for IC calculation

    Returns:
        Series of rolling mean ICs
    """
    ics = []
    cols = feature_wide.columns.intersection(fwdret_wide.columns)

    for dt in cols:
        s = feature_wide[dt]
        r = fwdret_wide[dt].reindex(s.index)
        m = s.notna() & r.notna()

        if m.sum() >= 10:
            try:
                ic, _ = spearmanr(s[m], r[m])
                if not np.isnan(ic):
                    ics.append((dt, ic))
            except Exception:
                continue

    ser = pd.Series(dict(ics)).sort_index()
    return ser.rolling(window).mean()


def sign_latch(
    feature_wide: pd.DataFrame,
    fwdret_wide: pd.DataFrame,
    window: int = 60,
    neg_thresh: float = -0.01,
    min_days: int = 20,
) -> pd.Series:
    """
    Returns a per-feature sign (+1/-1) based on rolling IC.
    Flip to -1 only if rolling IC < neg_thresh for >= min_days in the last window (hysteresis).

    Args:
        feature_wide: DataFrame with index=ticker, columns=dates
        fwdret_wide: DataFrame with index=ticker, columns=dates (forward returns)
        window: Rolling window for IC calculation
        neg_thresh: Negative threshold for IC
        min_days: Minimum days below threshold to flip sign

    Returns:
        Series of latched signs per feature
    """
    signs = {}

    # Handle different DataFrame structures
    if isinstance(feature_wide.index, pd.MultiIndex):
        # MultiIndex case: features on first level, tickers on second level
        for feat in feature_wide.index.get_level_values(0).unique():
            fw = feature_wide.loc[feat]  # wide over dates
            ric = rolling_ic(fw, fwdret_wide, window=window)
            neg = ric[ric < neg_thresh]
            signs[feat] = -1 if len(neg) >= min_days else +1
    else:
        # Single index case: feature_wide is already in the correct format (symbols x dates)
        # This is the expected format for our use case
        ric = rolling_ic(feature_wide, fwdret_wide, window=window)
        neg = ric[ric < neg_thresh]
        # Use the feature name from the function call context or a default
        feature_name = getattr(feature_wide, "name", "single_feature")
        signs[feature_name] = -1 if len(neg) >= min_days else +1

    return pd.Series(signs, name="latched_sign")


def apply_sign_latching(
    raw_features_wide: pd.DataFrame,
    fwdret_wide: pd.DataFrame,
    window: int = 60,
    neg_thresh: float = -0.01,
    min_days: int = 20,
    persist_path: str = "sign_latch_results.json",
) -> tuple[pd.DataFrame, dict]:
    """
    Apply sign latching to features before composite aggregation.

    Args:
        raw_features_wide: DataFrame with raw features (index=ticker, columns=dates)
        fwdret_wide: DataFrame with forward returns (index=ticker, columns=dates)
        window: Rolling window for IC calculation
        neg_thresh: Negative threshold for IC
        min_days: Minimum days below threshold to flip sign
        persist_path: Path to persist sign latching results

    Returns:
        Tuple of (sign_latched_features, sign_latch_info)
    """
    logger.info("Applying sign latching to features...")

    # Calculate latched signs
    latched_signs = sign_latch(raw_features_wide, fwdret_wide, window, neg_thresh, min_days)

    # Apply signs to features
    sign_latched_features = raw_features_wide.copy()

    # Handle different DataFrame structures for sign application
    if isinstance(raw_features_wide.index, pd.MultiIndex):
        # MultiIndex case: apply signs per feature
        for feat in raw_features_wide.index.get_level_values(0).unique():
            if feat in latched_signs.index:
                sign = latched_signs[feat]
                sign_latched_features.loc[feat] = sign_latched_features.loc[feat] * sign
    else:
        # Single index case: apply sign to the single feature
        # This is the expected format for our use case (symbols x dates)
        if len(latched_signs) > 0:
            # Use the first (and likely only) sign
            sign = latched_signs.iloc[0]
            sign_latched_features = sign_latched_features * sign

    # Prepare sign latching info for logging and persistence
    flipped_features = latched_signs[latched_signs == -1].index.tolist()
    sign_latch_info = {
        "total_features": len(latched_signs),
        "flipped_features": flipped_features,
        "flip_count": len(flipped_features),
        "flip_percentage": len(flipped_features) / len(latched_signs) * 100,
        "parameters": {"window": window, "neg_thresh": neg_thresh, "min_days": min_days},
        "latched_signs": latched_signs.to_dict(),
    }

    # Log results
    logger.info(
        f"Sign latching results: {sign_latch_info['flip_count']}/{sign_latch_info['total_features']} features flipped"
    )
    if flipped_features:
        logger.info(f"Flipped features: {flipped_features}")

    # Persist results to JSON
    try:
        persist_path = Path(persist_path)
        persist_path.parent.mkdir(parents=True, exist_ok=True)
        with open(persist_path, "w") as f:
            json.dump(sign_latch_info, f, indent=2, default=str)
        logger.info(f"Sign latching results persisted to: {persist_path}")
    except Exception as e:
        logger.warning(f"Failed to persist sign latching results: {e}")

    return sign_latched_features, sign_latch_info


def winsorize_per_date(sig: pd.DataFrame, lower: float = 0.01, upper: float = 0.99) -> pd.DataFrame:
    """
    Winsorize signals per date to handle outliers.

    Args:
        sig: DataFrame with index=ticker, columns=dates (wide format)
        lower: Lower percentile for winsorization
        upper: Upper percentile for winsorization

    Returns:
        Winsorized DataFrame
    """
    if not isinstance(sig.columns, pd.DatetimeIndex):
        raise ValueError("Expect wide date columns for winsorize_per_date")

    def winsorize_column(col):
        lo, hi = col.quantile(lower), col.quantile(upper)
        return col.clip(lo, hi)

    return sig.apply(winsorize_column, axis=0)


def zscore_by_group(sig: pd.DataFrame, sectors: pd.Series) -> pd.DataFrame:
    """
    Calculate sector-relative z-scores per date.

    Args:
        sig: DataFrame with index=ticker, columns=dates
        sectors: Series with index=ticker -> sector string

    Returns:
        DataFrame with sector-relative z-scores
    """
    S = sig.copy()
    sectors = sectors.reindex(sig.index)

    for dt in S.columns:

        def sector_zscore(group):
            if len(group) < 2:
                # For single-symbol sectors, use global z-score instead of sector-relative
                # This prevents all signals from becoming zero
                global_mean = S[dt].mean()
                global_std = S[dt].std(ddof=1)
                if global_std < 1e-12:
                    return pd.Series(0.0, index=group.index)
                return (group - global_mean) / global_std
            std = group.std(ddof=1)
            if std < 1e-12:
                return pd.Series(0.0, index=group.index)
            return (group - group.mean()) / std

        S[dt] = S[dt].groupby(sectors).transform(sector_zscore)

    return S


def sector_demean(sig: pd.DataFrame, sectors: pd.Series) -> pd.DataFrame:
    """
    Remove sector means from signals per date.

    Args:
        sig: DataFrame with index=ticker, columns=dates
        sectors: Series with index=ticker -> sector string

    Returns:
        DataFrame with sector means removed
    """
    S = sig.copy()
    sectors = sectors.reindex(sig.index)

    for dt in S.columns:
        S[dt] = S[dt] - S[dt].groupby(sectors).transform("mean")

    return S


def sector_relative_signal(raw_signal_wide: pd.DataFrame, sectors: pd.Series) -> pd.DataFrame:
    """
    Create sector-relative signals: winsorize → sector z-score → global re-standardize.

    Args:
        raw_signal_wide: DataFrame with index=ticker, columns=dates
        sectors: Series with index=ticker -> sector string

    Returns:
        Sector-relative signal DataFrame
    """
    logger.info("Building sector-relative signals...")

    # Step 1: 1%/99% winsorization per date
    W = winsorize_per_date(raw_signal_wide, 0.01, 0.99)
    logger.info(f"Winsorized signals: {W.shape}")

    # Step 2: Sector-relative z-scoring (sector-neutral ranking)
    Z = zscore_by_group(W, sectors)
    logger.info(f"Sector z-scored signals: {Z.shape}")

    # Step 3: Global re-standardization for unit variance per date
    def global_standardize(col):
        std = col.std(ddof=1)
        if std < 1e-12:
            return col
        return (col - col.mean()) / std

    Z = Z.apply(global_standardize, axis=0)
    logger.info(f"Global standardized signals: {Z.shape}")

    return Z


def ic_sector_relative(
    sig_wide: pd.DataFrame, fwd_ret_wide: pd.DataFrame, sectors: pd.Series
) -> pd.Series:
    """
    Calculate sector-relative IC (size-weighted average of per-sector ICs).

    Args:
        sig_wide: Signal DataFrame with index=ticker, columns=dates
        fwd_ret_wide: Forward returns DataFrame with index=ticker, columns=dates
        sectors: Series with index=ticker -> sector string

    Returns:
        Series of daily sector-relative ICs
    """
    ics = []
    common_dates = sig_wide.columns.intersection(fwd_ret_wide.columns)
    sectors = sectors.reindex(sig_wide.index)

    for dt in common_dates:
        s = sig_wide[dt].dropna()
        r = fwd_ret_wide[dt].reindex(s.index).dropna()
        s = s.reindex(r.index)

        if len(s) < 10:  # Need minimum observations
            continue

        # Per-sector spearman IC then size-weighted average
        by = sectors.reindex(r.index)
        vals, wts = [], []

        for sec, idx in by.groupby(by).groups.items():
            if len(idx) < 5:  # Small groups are noisy
                continue
            try:
                ic, _ = spearmanr(s.loc[idx], r.loc[idx])
                if not np.isnan(ic):
                    vals.append(ic)
                    wts.append(len(idx))
            except Exception:
                continue

        if wts:
            ics.append(np.average(vals, weights=wts))
        else:
            ics.append(np.nan)

    return pd.Series(ics, index=common_dates)


def soft_rank_weights(z: pd.Series, p: float = 1.0) -> pd.Series:
    """
    Map z-scores to [-1,1] weights with power, avoiding hard cuts.

    Args:
        z: Series of z-scores
        p: Power parameter for weight transformation

    Returns:
        Series of soft rank weights
    """
    r = z.rank(method="first", na_option="keep")
    u = (r - 0.5) / (len(r.dropna()))
    w = np.sign(u - 0.5) * np.abs(u - 0.5) ** p
    w = w.fillna(0.0)

    # Normalize to unit sum of absolute weights
    abs_sum = w.abs().sum()
    if abs_sum > 1e-12:
        w = w / abs_sum

    return w


def hierarchical_sector_weights(
    z_wide: pd.DataFrame,
    sectors: pd.Series,
    target_gross: float = 1.0,
    per_name_cap: float = 0.05,
    cluster_cap: float = 0.25,
    min_names_per_sector: int = 3,
    top_bottom_pct: float | None = None,
    p: float = 1.0,
) -> pd.DataFrame:
    """
    Build hierarchical portfolio weights: sector quotas → soft within-sector weights.

    Args:
        z_wide: Signal DataFrame with index=ticker, columns=dates
        sectors: Series with index=ticker -> sector string
        target_gross: Target gross exposure
        per_name_cap: Maximum weight per name
        cluster_cap: Maximum weight per sector
        min_names_per_sector: Minimum names required per sector
        top_bottom_pct: Optional soft selection within sector (e.g., 0.25 for top/bottom 25%)
        p: Power parameter for soft rank weights

    Returns:
        Weight matrix (tickers x dates)
    """
    logger.info(
        f"Building hierarchical sector weights: target_gross={target_gross}, "
        f"per_name_cap={per_name_cap}, cluster_cap={cluster_cap}"
    )

    W = pd.DataFrame(0.0, index=z_wide.index, columns=z_wide.columns)
    sectors = sectors.reindex(z_wide.index)
    sector_list = sorted(sectors.dropna().unique().tolist())

    # Equal-budget allocation by sector, capped
    sec_quota = min(cluster_cap, 1.0 / max(1, len(sector_list)))
    logger.info(f"Sector quota: {sec_quota:.3f} for {len(sector_list)} sectors")

    for dt in z_wide.columns:
        zt = z_wide[dt].dropna()
        if zt.empty:
            continue

        daily_weights = {}

        for sec in sector_list:
            names = zt.index[sectors == sec]
            if len(names) < min_names_per_sector:
                continue

            z_sec = zt.loc[names]

            # Optional soft selection within sector
            if top_bottom_pct:
                k = max(min_names_per_sector, int(len(z_sec) * top_bottom_pct))
                longs = z_sec.nlargest(k).index
                shorts = z_sec.nsmallest(k).index
                keep = longs.union(shorts)
                z_sec = z_sec.reindex(keep)

            # Soft rank weights within sector
            w_sec = soft_rank_weights(z_sec, p=p)

            # Apply per-name cap
            w_sec = w_sec.clip(-per_name_cap, per_name_cap)

            # Scale by sector quota
            if w_sec.abs().sum() > 0:
                w_sec = (sec_quota * target_gross) * (w_sec / w_sec.abs().sum())
                daily_weights.update(w_sec.to_dict())

        # Store daily weights
        for name, weight in daily_weights.items():
            W.loc[name, dt] = weight

        # Final normalization: enforce gross = target_gross
        gross = W[dt].abs().sum()
        if gross > 0:
            W[dt] = (target_gross / gross) * W[dt]

    logger.info(f"Hierarchical weights built: {W.shape}")
    return W


def calculate_exposure_summary(weights: pd.DataFrame) -> dict:
    """
    Calculate exposure summary statistics.

    Args:
        weights: Weight matrix (tickers x dates)

    Returns:
        Dictionary with exposure statistics
    """
    gross_exposure = weights.abs().sum(axis=0)
    active_names = (weights.abs() > 1e-6).sum(axis=0)

    return {
        "avg_gross": float(gross_exposure.mean()),
        "avg_names": float(active_names.mean()),
        "zero_gross_days": int((gross_exposure < 1e-6).sum()),
        "min_gross": float(gross_exposure.min()),
        "max_gross": float(gross_exposure.max()),
        "min_names": int(active_names.min()),
        "max_names": int(active_names.max()),
    }


def log_exposure_guardrails(weights: pd.DataFrame, target_gross: float = 1.0, min_names: int = 20):
    """
    Log exposure guardrails and flag problematic days.

    Args:
        weights: Weight matrix (tickers x dates)
        target_gross: Target gross exposure
        min_names: Minimum required active names
    """
    gross_exposure = weights.abs().sum(axis=0)
    active_names = (weights.abs() > 1e-6).sum(axis=0)

    low_gross_days = gross_exposure < 0.2 * target_gross
    low_names_days = active_names < min_names

    if low_gross_days.any():
        logger.warning(f"Low gross exposure days: {low_gross_days.sum()}")
        logger.warning(f"Low gross dates: {gross_exposure[low_gross_days].index.tolist()}")

    if low_names_days.any():
        logger.warning(f"Low active names days: {low_names_days.sum()}")
        logger.warning(f"Low names dates: {active_names[low_names_days].index.tolist()}")

    # Check for persistent issues
    if low_gross_days.sum() > len(gross_exposure) * 0.1:  # More than 10% of days
        logger.error(
            f"Persistent low gross exposure: {low_gross_days.sum()}/{len(gross_exposure)} days"
        )

    if low_names_days.sum() > len(active_names) * 0.1:  # More than 10% of days
        logger.error(
            f"Persistent low active names: {low_names_days.sum()}/{len(active_names)} days"
        )
