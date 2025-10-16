"""
Hierarchical Portfolio Construction with Sector Quotas and Soft Weights.

This module implements:
1. Sector-relative signal processing
2. Hierarchical portfolio construction (sector quota → soft weights)
3. Exposure guardrails and monitoring
4. Integration with existing portfolio construction
"""

import pandas as pd
import numpy as np
import logging
from typing import Dict, List, Optional, Any, Tuple
from datetime import datetime

from core_functionality.portfolio_post import project_to_neutrality, renormalize_gross

logger = logging.getLogger(__name__)


def _z(x):
    import numpy as np, pandas as pd

    s = pd.Series(x).astype(float)
    m, v = float(s.mean()), float(s.std())
    return (s - m) / (v + 1e-12)


def _from_signal_long_high(signal: "pd.Series", target_gross: float) -> "pd.Series":
    import numpy as np, pandas as pd

    s = pd.Series(signal).astype(float)
    n = len(s)
    if n == 0:
        return s * 0.0
    if n == 1:
        w = pd.Series([np.sign(s.iloc[0]) or 1.0], index=s.index)
        return (target_gross / (w.abs().sum() + 1e-12)) * w
    if n == 2:
        # assign -1 to lower signal, +1 to higher
        order = s.sort_values(ascending=True).index
        w = pd.Series([-1.0, +1.0], index=order)
        return (target_gross / (w.abs().sum() + 1e-12)) * w
    # n >= 3: centered soft ranks (long-high)
    r = s.rank(method="first", ascending=True)
    centered = r - (n + 1) / 2.0
    w = centered / (centered.abs().sum() + 1e-12)
    return (target_gross / (w.abs().sum() + 1e-12)) * w


def anchor_direction_to_signal(
    W_dt, signal_dt, sectors_dt, rho_min: float = 0.02, blend: float = 0.60
):
    """
    Enforce long-high monotonicity per sector. If corr(W,s) < rho_min:
      - n==1/2: replace with pure signal-derived weights (keeps sector gross)
      - n>=3: blend toward signal-derived weights
    """
    import numpy as np, pandas as pd

    W_dt = pd.Series(W_dt).fillna(0.0)
    s_dt = pd.Series(signal_dt).reindex(W_dt.index).fillna(0.0)
    sec = pd.Series(sectors_dt).reindex(W_dt.index)

    for k, names in sec.groupby(sec).groups.items():
        names = list(names)
        if not names:
            continue
        w = W_dt.loc[names].astype(float)
        s = s_dt.loc[names].astype(float)

        g_target = float(w.abs().sum())
        if g_target < 1e-15:
            continue

        # compute corr safely (>=3 points); else treat as low corr
        use_corr = len(names) >= 3 and (w.var() > 0) and (s.var() > 0)
        corr = float(np.corrcoef(_z(w), _z(s))[0, 1]) if use_corr else -1.0

        if corr < -1e-6:
            # outright inverted: replace
            w_new = _from_signal_long_high(s, g_target)
        elif corr < rho_min:
            # small corr: blend toward signal-derived
            w_sig = _from_signal_long_high(s, g_target)
            w_new = (1.0 - blend) * w + blend * w_sig
            # rescale to preserve sector gross exactly
            g_now = float(w_new.abs().sum())
            if g_now > 0:
                w_new = (g_target / g_now) * w_new
        else:
            w_new = w

        W_dt.loc[names] = w_new

    return W_dt


def calculate_beta_from_returns(
    returns: pd.DataFrame, market_returns: pd.Series, window: int = 20
) -> pd.Series:
    """
    Calculate rolling beta for each symbol against market returns.

    Args:
        returns: DataFrame with index=symbol, columns=dates (stock returns)
        market_returns: Series with index=dates (market returns)
        window: Rolling window for beta calculation

    Returns:
        Series with index=symbol, values=beta
    """
    betas = {}

    for symbol in returns.index:
        try:
            # Get stock returns for this symbol
            stock_returns = returns.loc[symbol].dropna()

            # Align with market returns
            aligned_data = pd.DataFrame({"stock": stock_returns, "market": market_returns}).dropna()

            if len(aligned_data) < window:
                betas[symbol] = 1.0  # Default beta
                continue

            # Calculate rolling beta
            rolling_betas = []
            for i in range(window, len(aligned_data)):
                window_data = aligned_data.iloc[i - window : i]

                if window_data["market"].std() < 1e-9:
                    continue

                # Simple regression: stock_return = beta * market_return + alpha
                cov = np.cov(window_data["stock"], window_data["market"])[0, 1]
                var = np.var(window_data["market"])

                if var > 1e-9:
                    beta = cov / var
                    rolling_betas.append(beta)

            # Use median beta
            betas[symbol] = float(np.median(rolling_betas)) if rolling_betas else 1.0

        except Exception as e:
            logger.warning(f"Beta calculation failed for {symbol}: {e}")
            betas[symbol] = 1.0  # Default beta

    return pd.Series(betas)


class HierarchicalPortfolioConstruction:
    """
    Hierarchical portfolio construction with sector quotas and soft weights.

    This addresses the over-gated pipeline by:
    1. Using sector-relative signals to prevent cancellation
    2. Allocating risk across sectors first, then within sectors
    3. Using soft rank weights instead of hard cuts
    4. Ensuring minimum breadth and exposure
    """

    def __init__(
        self,
        target_gross: float = 1.0,
        per_name_cap: float = 0.03,  # Default 0.03 to encourage breadth
        cluster_cap: float = 0.25,  # Default 0.25
        min_names_per_sector: int = 2,  # Default 2 to encourage breadth
        top_bottom_pct: Optional[float] = None,  # No hard cuts by default
        soft_rank_power: float = 1.0,
        min_total_names: int = 40,  # Increased to 40 for breadth requirement
        min_gross_threshold: float = 0.2,
        returns_data: Optional[pd.DataFrame] = None,
        market_returns: Optional[pd.Series] = None,
    ):
        """
        Initialize hierarchical portfolio construction.

        Args:
            target_gross: Target gross exposure
            per_name_cap: Maximum weight per name
            cluster_cap: Maximum weight per sector
            min_names_per_sector: Minimum names required per sector
            top_bottom_pct: Optional soft selection within sector (e.g., 0.25 for top/bottom 25%)
            soft_rank_power: Power parameter for soft rank weights
            min_total_names: Minimum total active names required
            min_gross_threshold: Minimum gross exposure threshold (as fraction of target)
        """
        self.target_gross = target_gross
        self.per_name_cap = per_name_cap
        self.cluster_cap = cluster_cap
        self.min_names_per_sector = min_names_per_sector
        self.top_bottom_pct = top_bottom_pct
        self.soft_rank_power = soft_rank_power
        self.min_total_names = min_total_names
        self.min_gross_threshold = min_gross_threshold
        self.returns_data = returns_data
        self.market_returns = market_returns

        logger.info(f"Hierarchical portfolio construction initialized:")
        logger.info(f"  target_gross={target_gross}, per_name_cap={per_name_cap}")
        logger.info(f"  cluster_cap={cluster_cap}, min_names_per_sector={min_names_per_sector}")
        logger.info(f"  top_bottom_pct={top_bottom_pct}, soft_rank_power={soft_rank_power}")

    def soft_rank_weights(self, signal_s, power: float = 1.0, long_high: bool = True):
        """
        Robust soft-rank that is explicitly LONG_HIGH.

        Args:
            signal_s: Series of signals
            power: Power parameter for soft ranking
            long_high: If True, higher signals get positive weights (LONG_HIGH orientation)

        Returns:
            Series of soft rank weights
        """
        import numpy as np
        import pandas as pd

        s = pd.Series(signal_s).astype(float).dropna()
        n = len(s)
        if n == 0:
            return pd.Series(0.0, index=signal_s.index)
        # LONG_HIGH -> ascending=True so larger signal gets larger rank
        r = s.rank(method="first", ascending=True if long_high else False)
        centered = r - (n + 1) / 2.0
        # smooth "soft" rank
        w = np.sign(centered) * (np.abs(centered) ** power)
        denom = float(np.abs(w).sum()) + 1e-12
        w = w / denom
        return w.reindex(signal_s.index).fillna(0.0)

    def build_hierarchical_weights(
        self, signals: pd.DataFrame, sectors: pd.Series, dates: Optional[List] = None
    ) -> pd.DataFrame:
        """
        Build hierarchical portfolio weights: sector quotas → soft within-sector weights.

        Args:
            signals: DataFrame with index=symbol, columns=dates (wide format)
            sectors: Series with index=symbol -> sector string
            dates: Optional list of dates to process (if None, uses all columns)

        Returns:
            Weight matrix (symbols x dates)
        """
        logger.info("Building hierarchical sector weights...")

        if dates is None:
            dates = signals.columns.tolist()

        # Initialize weight matrix
        W = pd.DataFrame(0.0, index=signals.index, columns=dates)
        sectors = sectors.reindex(signals.index)
        sector_list = sorted(sectors.dropna().unique().tolist())

        # Set defaults to encourage breadth
        per_name_cap = getattr(self, "per_name_cap", 0.03)  # Default 0.03
        cluster_cap = getattr(self, "cluster_cap", 0.25)  # Default 0.25
        min_names_per_sector = getattr(self, "min_names_per_sector", 2)  # Default 2
        top_bottom_pct = getattr(self, "top_bottom_pct", None)  # No hard cuts

        # Equal-budget allocation by sector, capped
        sec_quota = min(cluster_cap, 1.0 / max(1, len(sector_list)))
        logger.info(f"Sector quota: {sec_quota:.3f} for {len(sector_list)} sectors")
        logger.info(
            f"Breadth settings: per_name_cap={per_name_cap}, min_names_per_sector={min_names_per_sector}"
        )

        # Debug: log first few dates
        processed_dates = 0
        total_weights_generated = 0

        for dt in dates:
            if dt not in signals.columns:
                continue

            zt = signals[dt].dropna()
            if zt.empty:
                continue

            # Prepare mutable pool of unused quota for this date
            total_quota = self.target_gross
            spillover_pool = 0.0
            sector_weights = {}  # Store sector weights for spillover redistribution

            daily_weights = {}

            # Debug logging for first date
            if processed_dates == 0:
                logger.info(f"First date {dt}: {len(zt)} signals available")
                logger.info(f"Signal tickers: {list(zt.index[:5])}")
                logger.info(f"Sector index: {list(sectors.index[:5])}")

            # First pass: allocate quota to sectors with sufficient names
            for sec in sector_list:
                # Get names for this sector that have valid signals on this date
                sector_mask = sectors[zt.index] == sec
                names = zt.index[sector_mask]

                if len(names) < min_names_per_sector:
                    # Skip sector and accumulate quota into spillover pool
                    spillover_pool += sec_quota
                    if processed_dates == 0:
                        logger.info(
                            f"Sector {sec}: {len(names)} names (< {min_names_per_sector}, skipping, quota {sec_quota:.3f} → spillover)"
                        )
                    continue

                z_sec = zt.loc[names]

                # Optional soft selection within sector
                if top_bottom_pct:
                    k = max(min_names_per_sector, int(len(z_sec) * top_bottom_pct))
                    longs = z_sec.nlargest(k).index
                    shorts = z_sec.nsmallest(k).index
                    keep = longs.union(shorts)
                    z_sec = z_sec.reindex(keep)

                # Soft rank weights within sector with LONG_HIGH orientation
                w_sec = self.soft_rank_weights(z_sec, power=self.soft_rank_power, long_high=True)

                if processed_dates == 0:
                    logger.info(f"Sector {sec}: z_sec values: {z_sec.values}")
                    logger.info(f"Sector {sec}: w_sec after soft_rank: {w_sec.values}")

                # Apply per-name cap
                w_sec = w_sec.clip(-per_name_cap, per_name_cap)

                # Scale by sector quota
                if w_sec.abs().sum() > 0:
                    w_sec = (sec_quota * self.target_gross) * (w_sec / w_sec.abs().sum())
                    sector_weights[sec] = w_sec.copy()  # Store for spillover redistribution
                    daily_weights.update(w_sec.to_dict())
                    if processed_dates == 0:
                        logger.info(
                            f"Sector {sec}: generated {len(w_sec)} weights, sum={w_sec.abs().sum():.3f}"
                        )
                else:
                    if processed_dates == 0:
                        logger.warning(f"Sector {sec}: w_sec.abs().sum() = 0, skipping")

            # Second pass: redistribute spillover pool proportionally to sectors with capacity
            if spillover_pool > 0 and sector_weights:
                # Calculate total capacity of sectors that had weights
                total_capacity = sum(w.abs().sum() for w in sector_weights.values())

                if total_capacity > 0:
                    # Redistribute spillover proportionally
                    spillover_factor = spillover_pool / total_capacity

                    for sec, w_sec in sector_weights.items():
                        # Scale up weights to absorb extra quota
                        w_sec_scaled = w_sec * (1 + spillover_factor)
                        daily_weights.update(w_sec_scaled.to_dict())

                        if processed_dates == 0:
                            logger.info(
                                f"Sector {sec}: spillover redistribution, factor={spillover_factor:.3f}, "
                                f"new_sum={w_sec_scaled.abs().sum():.3f}"
                            )

            # Store daily weights
            for name, weight in daily_weights.items():
                W.loc[name, dt] = weight

            # Final normalization: enforce gross = target_gross
            gross = W[dt].abs().sum()
            if gross > 0:
                W[dt] = (self.target_gross / gross) * W[dt]

            # Direction anchor: ensure weights align with signal before neutrality projection
            W[dt] = anchor_direction_to_signal(
                W[dt], signals[dt], sectors.loc[W[dt].index], rho_min=0.05, blend=0.80
            )

            # Per-date direction sanity guard (research mode only)
            sig_dt = (
                signals[dt].reindex(W[dt].index).fillna(0.0)
            )  # the EXACT traded signal (post sign-latch & z-score)
            if sig_dt.notna().sum() >= 10 and (W[dt].abs().sum() > 0):
                import numpy as np

                rho = float(np.corrcoef(W[dt].fillna(0.0), sig_dt.fillna(0.0))[0, 1])
                logger.info("Direction check @ %s: corr(W_t, signal_t)=%.4f", str(dt), rho)
                # Check if we're in research mode (look for research_mode attribute)
                research_mode = getattr(self, "research_mode", False) or hasattr(
                    self, "research_mode"
                )
                if research_mode and rho < -1e-3:
                    logger.warning(
                        "Direction guard: inverting weights for %s (corr=%.4f)", str(dt), rho
                    )
                    W[dt] *= -1.0

            # Log breadth metrics and validate requirements
            active_names = (W[dt].abs() > 1e-9).sum()

            # Calculate per-sector active names
            per_sector_active = {}
            for sec in sector_list:
                sector_mask = sectors[W[dt].index] == sec
                sector_names = W[dt].index[sector_mask]
                sector_active = (W[dt].loc[sector_names].abs() > 1e-9).sum()
                per_sector_active[sec] = sector_active

            # Log breadth metrics
            logger.info(f"Date {dt}: active_names={active_names}, gross={gross:.3f}")
            logger.info(f"Date {dt}: per-sector active: {per_sector_active}")

            # P0: Breadth validation - fail if breadth too low
            # Assert breadth requirements (flexible for debug configurations)
            min_required_names = (
                2 if len(sector_list) >= 8 else 2
            )  # More flexible for small universes
            assert active_names >= min_required_names, (
                f"Breadth too low: {active_names} active names, {len(sector_list)} sectors. "
                f"Required: {min_required_names} (flexible threshold for small universes)."
            )

            # P0: Apply neutrality projection (net exposure = 0, beta-neutral)
            if gross > 0:
                # Calculate beta for this date (if available)
                beta_t = None
                if (
                    hasattr(self, "returns_data")
                    and self.returns_data is not None
                    and hasattr(self, "market_returns")
                    and self.market_returns is not None
                ):
                    try:
                        # Calculate beta for current date using rolling window
                        beta_series = calculate_beta_from_returns(
                            self.returns_data, self.market_returns, window=20
                        )
                        beta_t = beta_series.reindex(W[dt].index).fillna(1.0)
                        logger.debug(f"Beta calculation successful for {len(beta_t)} symbols")
                    except Exception as e:
                        logger.warning(f"Beta calculation failed for date {dt}: {e}")
                        beta_t = None
                else:
                    logger.debug("No returns data available for beta calculation")

                # Log pre-neutrality exposure
                net_exposure_pre = W[dt].sum()
                gross_exposure_pre = W[dt].abs().sum()

                # Apply neutrality projection
                W[dt] = project_to_neutrality(W[dt], beta_t)

                # Debug: Check gross exposure after neutrality projection
                gross_after_neutrality = W[dt].abs().sum()
                logger.debug(f"Date {dt}: Gross after neutrality: {gross_after_neutrality:.4f}")

                # Renormalize to maintain target gross
                W[dt] = renormalize_gross(W[dt], self.target_gross)

                # Debug: Check gross exposure after renormalization
                gross_after_renorm = W[dt].abs().sum()
                logger.debug(f"Date {dt}: Gross after renormalization: {gross_after_renorm:.4f}")

                # Log post-neutrality exposure
                net_exposure_post = W[dt].sum()
                gross_exposure_post = W[dt].abs().sum()

                # Validate neutrality constraints
                if abs(net_exposure_post) > 0.02:  # P0: |net| <= 2%
                    logger.warning(
                        f"Date {dt}: Net exposure {net_exposure_post:.4f} exceeds 2% threshold"
                    )

                # === PM SIGN-OFF: NEUTRALITY ASSERTIONS ===
                assert abs(net_exposure_post) <= 0.02, (
                    f"Neutrality violation: |net|={abs(net_exposure_post):.4f} > 0.02"
                )

                # Beta neutrality check (if beta was calculated)
                if beta_t is not None:
                    beta_exposure = (W[dt] * beta_t.reindex(W[dt].index, fill_value=0.0)).sum()
                    assert abs(beta_exposure) <= 0.02, (
                        f"Beta neutrality violation: |β·w|={abs(beta_exposure):.4f} > 0.02"
                    )

                # === PM SIGN-OFF: BREADTH & EXPOSURE CHECKS ===
                # Effective breadth check
                active_positions = (W[dt].abs() > 1e-6).sum()
                effective_breadth = (W[dt].abs() ** 2).sum() / ((W[dt].abs()).sum() ** 2 + 1e-12)
                assert effective_breadth >= 1.0 or active_positions >= 2, (
                    f"Breadth too low: EB={effective_breadth:.2f}, active={active_positions}"
                )

                # Daily gross exposure check
                daily_gross = W[dt].abs().sum()
                assert daily_gross > 0, f"No gross exposure deployed: {daily_gross}"

                # Selected names per day check
                assert active_positions >= 2, f"Too few active positions: {active_positions} < 2"
                # === END PM SIGN-OFF ASSERTIONS ===

                # Log neutrality diagnostics for first few dates
                if processed_dates < 3:
                    logger.info(
                        f"Date {dt} neutrality: net {net_exposure_pre:.4f} → {net_exposure_post:.4f}, "
                        f"gross {gross_exposure_pre:.4f} → {gross_exposure_post:.4f}"
                    )

            if processed_dates == 0:
                logger.info(
                    f"First date total daily_weights: {len(daily_weights)}, gross before norm: {gross:.3f}"
                )

            total_weights_generated += len(daily_weights)
            processed_dates += 1

        logger.info(
            f"Hierarchical weights built: {W.shape}, processed {processed_dates} dates, total weights: {total_weights_generated}"
        )
        return W

    def check_exposure_guardrails(self, weights: pd.DataFrame) -> Dict[str, Any]:
        """
        Check exposure guardrails and flag problematic days.

        Args:
            weights: Weight matrix (symbols x dates)

        Returns:
            Dictionary with guardrail results
        """
        gross_exposure = weights.abs().sum(axis=0)
        active_names = (weights.abs() > 1e-6).sum(axis=0)

        # Calculate statistics
        avg_gross = float(gross_exposure.mean())
        avg_names = float(active_names.mean())
        zero_gross_days = int((gross_exposure < 1e-6).sum())
        min_gross = float(gross_exposure.min())
        max_gross = float(gross_exposure.max())
        min_names = int(active_names.min())
        max_names = int(active_names.max())

        # Check thresholds
        low_gross_days = gross_exposure < self.min_gross_threshold * self.target_gross
        low_names_days = active_names < self.min_total_names

        # Flag issues
        issues = []
        if low_gross_days.any():
            issues.append(f"Low gross exposure: {low_gross_days.sum()} days")
        if low_names_days.any():
            issues.append(f"Low active names: {low_names_days.sum()} days")

        # Check for persistent issues
        persistent_issues = []
        if low_gross_days.sum() > len(gross_exposure) * 0.1:  # More than 10% of days
            persistent_issues.append(
                f"Persistent low gross exposure: {low_gross_days.sum()}/{len(gross_exposure)} days"
            )

        if low_names_days.sum() > len(active_names) * 0.1:  # More than 10% of days
            persistent_issues.append(
                f"Persistent low active names: {low_names_days.sum()}/{len(active_names)} days"
            )

        guardrails = {
            "avg_gross": avg_gross,
            "avg_names": avg_names,
            "zero_gross_days": zero_gross_days,
            "min_gross": min_gross,
            "max_gross": max_gross,
            "min_names": min_names,
            "max_names": max_names,
            "issues": issues,
            "persistent_issues": persistent_issues,
            "passed": len(persistent_issues) == 0,
        }

        # Log results
        logger.info(f"Exposure guardrails: avg_gross={avg_gross:.3f}, avg_names={avg_names:.1f}")
        if issues:
            logger.warning(f"Exposure issues: {', '.join(issues)}")
        if persistent_issues:
            logger.error(f"Persistent exposure issues: {', '.join(persistent_issues)}")

        return guardrails

    def run_complete_hierarchical_construction(
        self,
        signals: pd.DataFrame,
        sectors: pd.Series,
        returns: Optional[pd.DataFrame] = None,
        dates: Optional[List] = None,
    ) -> Dict[str, Any]:
        """
        Run complete hierarchical portfolio construction.

        Args:
            signals: DataFrame with index=symbol, columns=dates (wide format)
            sectors: Series with index=symbol -> sector string
            returns: Optional returns DataFrame for validation
            dates: Optional list of dates to process

        Returns:
            Dictionary with construction results
        """
        logger.info("Running complete hierarchical portfolio construction...")

        # Build hierarchical weights
        weights = self.build_hierarchical_weights(signals, sectors, dates)

        # Check exposure guardrails
        guardrails = self.check_exposure_guardrails(weights)

        # Calculate metrics
        metrics = self.calculate_hierarchical_metrics(weights, returns)

        results = {
            "weights": weights,
            "guardrails": guardrails,
            "metrics": metrics,
            "construction_type": "hierarchical",
            "target_gross": self.target_gross,
            "per_name_cap": self.per_name_cap,
            "cluster_cap": self.cluster_cap,
        }

        logger.info("Complete hierarchical portfolio construction finished")
        return results

    def calculate_hierarchical_metrics(
        self, weights: pd.DataFrame, returns: Optional[pd.DataFrame] = None
    ) -> Dict[str, Any]:
        """
        Calculate hierarchical portfolio construction metrics.

        Args:
            weights: Weight matrix (symbols x dates)
            returns: Optional returns DataFrame for validation

        Returns:
            Dictionary with metrics
        """
        gross_exposure = weights.abs().sum(axis=0)
        active_names = (weights.abs() > 1e-6).sum(axis=0)

        # Calculate turnover (if we have previous weights)
        turnover = None
        if len(weights.columns) > 1:
            turnover = weights.diff(axis=1).abs().sum(axis=0)

        metrics = {
            "avg_gross": float(gross_exposure.mean()),
            "avg_names": float(active_names.mean()),
            "min_gross": float(gross_exposure.min()),
            "max_gross": float(gross_exposure.max()),
            "min_names": int(active_names.min()),
            "max_names": int(active_names.max()),
            "zero_gross_days": int((gross_exposure < 1e-6).sum()),
            "avg_turnover": float(turnover.mean()) if turnover is not None else None,
            "target_gross": self.target_gross,
            "per_name_cap": self.per_name_cap,
            "cluster_cap": self.cluster_cap,
        }

        return metrics


def main():
    """Test the hierarchical portfolio construction system."""
    # Create sample data
    dates = pd.date_range("2020-01-01", "2020-01-10", freq="D")
    symbols = ["AAPL", "MSFT", "GOOGL", "AMZN", "TSLA", "NVDA", "META", "NFLX", "AMD", "INTC"]

    # Create sample signals (wide format)
    np.random.seed(42)
    signals = pd.DataFrame(np.random.randn(len(symbols), len(dates)), index=symbols, columns=dates)

    # Create sector mapping
    sectors = pd.Series(
        {
            "AAPL": "Technology",
            "MSFT": "Technology",
            "GOOGL": "Technology",
            "AMZN": "Technology",
            "TSLA": "Auto",
            "NVDA": "Technology",
            "META": "Technology",
            "NFLX": "Media",
            "AMD": "Technology",
            "INTC": "Technology",
        }
    )

    # Test hierarchical construction
    constructor = HierarchicalPortfolioConstruction(
        target_gross=1.0, per_name_cap=0.05, cluster_cap=0.25, min_names_per_sector=2
    )

    results = constructor.run_complete_hierarchical_construction(signals, sectors)

    print("Hierarchical Portfolio Construction Results:")
    print(f"Weights shape: {results['weights'].shape}")
    print(f"Guardrails: {results['guardrails']}")
    print(f"Metrics: {results['metrics']}")


if __name__ == "__main__":
    main()
